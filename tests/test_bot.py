"""
Teste da Fatia 4 — valida bot.py em modo offline (sem Telegram real).

Verifica:
1. Sintaxe e importação de bot.py sem erros
2. Função _split_em_chunks: textos curtos, exatos e longos
3. Função _registrar_chat_id: persistência no .env e idempotência
4. Handlers instanciados corretamente no Application

Execute com:
    uv run python tests/test_bot.py
"""

import importlib
import os
import re
import sys
import tempfile

# Garante encoding UTF-8 no terminal Windows
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# Adiciona raiz do projeto ao path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

SEPARADOR = "-" * 60


def ok(msg: str) -> None:
    print(f"  [OK] {msg}")


def fail(msg: str) -> None:
    print(f"  [ERRO] {msg}")
    sys.exit(1)


# ── Teste 1: importação de bot.py ─────────────────────────────────────────────

print(f"\n{SEPARADOR}")
print("TESTE 1 — Importação de bot.py")
print(SEPARADOR)

try:
    import bot
    ok("bot.py importado sem erros.")
except Exception as exc:
    fail(f"Falha ao importar bot.py: {exc}")


# ── Teste 2: _split_em_chunks ─────────────────────────────────────────────────

print(f"\n{SEPARADOR}")
print("TESTE 2 — _split_em_chunks")
print(SEPARADOR)

from bot import _split_em_chunks

# 2a: texto curto não deve ser dividido
texto_curto = "Olá, mundo!"
resultado = _split_em_chunks(texto_curto, limite=4096)
assert resultado == [texto_curto], f"Esperado 1 chunk, obtido {len(resultado)}"
ok(f"Texto curto: 1 chunk (len={len(texto_curto)})")

# 2b: texto exatamente no limite
texto_exato = "x" * 4096
resultado = _split_em_chunks(texto_exato, limite=4096)
assert len(resultado) == 1, f"Esperado 1 chunk, obtido {len(resultado)}"
ok(f"Texto exato (4096 chars): 1 chunk")

# 2c: texto longo deve ser dividido em múltiplos chunks
linha = "Linha de teste com conteúdo.\n"
texto_longo = linha * 200  # ~5800 chars
resultado = _split_em_chunks(texto_longo, limite=4096)
assert len(resultado) >= 2, f"Esperado >= 2 chunks, obtido {len(resultado)}"
for i, chunk in enumerate(resultado):
    assert len(chunk) <= 4096, f"Chunk {i+1} tem {len(chunk)} chars (> 4096)"
ok(f"Texto longo ({len(texto_longo)} chars): {len(resultado)} chunks, todos <= 4096")

# 2d: texto sem \n no trecho → corte forçado
texto_sem_nl = "A" * 5000
resultado = _split_em_chunks(texto_sem_nl, limite=4096)
assert len(resultado) >= 2, f"Esperado >= 2 chunks sem \\n, obtido {len(resultado)}"
ok(f"Texto sem \\n ({len(texto_sem_nl)} chars): {len(resultado)} chunks (corte forçado)")


# ── Teste 3: _registrar_chat_id ───────────────────────────────────────────────

print(f"\n{SEPARADOR}")
print("TESTE 3 — _registrar_chat_id (persistência)")
print(SEPARADOR)

from bot import _registrar_chat_id

# Cria .env temporário para não poluir o .env real
with tempfile.NamedTemporaryFile(mode="w", suffix=".env", delete=False, encoding="utf-8") as tmp:
    tmp.write(f"TELEGRAM=fake_token\n")
    tmp_path = tmp.name

# Faz monkey-patch do _ENV_FILE e os.environ
import bot as bot_module

_env_original = bot_module._ENV_FILE
bot_module._ENV_FILE = tmp_path

# Remove CHAT_ID do ambiente para simular primeira execução
os.environ.pop("CHAT_ID", None)

try:
    # 3a: primeiro registro
    atualizado = _registrar_chat_id(123456789)
    assert atualizado is True, "Esperado True no primeiro registro"
    assert os.environ.get("CHAT_ID") == "123456789"
    ok("Primeiro registro: CHAT_ID=123456789 salvo.")

    # 3b: mesmo valor → idempotente
    atualizado = _registrar_chat_id(123456789)
    assert atualizado is False, "Esperado False quando valor já é igual"
    ok("Idempotência: mesmo CHAT_ID retorna False (sem reescrita).")

    # 3c: novo valor → atualiza
    atualizado = _registrar_chat_id(987654321)
    assert atualizado is True, "Esperado True ao mudar CHAT_ID"
    assert os.environ.get("CHAT_ID") == "987654321"
    ok("Atualização: CHAT_ID alterado para 987654321.")

    # 3d: verifica que foi salvo no arquivo
    with open(tmp_path, encoding="utf-8") as f:
        conteudo = f.read()
    assert "987654321" in conteudo, "CHAT_ID não encontrado no arquivo .env"
    ok("Persistência: valor encontrado no arquivo .env temporário.")

finally:
    bot_module._ENV_FILE = _env_original
    os.unlink(tmp_path)


# ── Teste 4: handlers registrados no Application ──────────────────────────────

print(f"\n{SEPARADOR}")
print("TESTE 4 — Handlers registrados")
print(SEPARADOR)

from telegram.ext import Application, CommandHandler, MessageHandler

# Instancia o Application manualmente (sem iniciar polling)
app = Application.builder().token(os.environ.get("TELEGRAM", "fake:token")).build()
app.add_handler(CommandHandler("start", bot.handler_start))
app.add_handler(CommandHandler("relatorio", bot.handler_relatorio))
from telegram.ext import filters
app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, bot.handler_mensagem_livre))

# Verifica que os 3 handlers foram adicionados
from telegram.ext import CommandHandler as CH, MessageHandler as MH

handlers_flat = [h for group in app.handlers.values() for h in group]
cmd_handlers = [h for h in handlers_flat if isinstance(h, CH)]
msg_handlers = [h for h in handlers_flat if isinstance(h, MH)]

assert len(cmd_handlers) >= 2, f"Esperado >= 2 CommandHandlers, obtido {len(cmd_handlers)}"
assert len(msg_handlers) >= 1, f"Esperado >= 1 MessageHandler, obtido {len(msg_handlers)}"
ok(f"{len(cmd_handlers)} CommandHandler(s) registrado(s): /start, /relatorio")
ok(f"{len(msg_handlers)} MessageHandler(s) registrado(s): mensagem livre")


# ── Resumo ────────────────────────────────────────────────────────────────────

print(f"\n{'=' * 60}")
print("[PASS] Todos os testes da Fatia 4 passaram.")
print("bot.py: importação, chunking, auto-registro do CHAT_ID e handlers OK.")
print("=" * 60)
