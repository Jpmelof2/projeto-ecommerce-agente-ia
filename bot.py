"""
bot.py — Bot Telegram com polling assíncrono (Fatia 4).

Funcionalidades:
- /start        → boas-vindas + auto-registro do CHAT_ID no .env
- /relatorio    → gera e envia o relatório diário via agente.gerar_relatorio()
- mensagem livre → responde via agente.chat() (tool use contra o banco)

Uso:
    uv run python bot.py

O bot fica em loop até Ctrl+C.
"""

import asyncio
import datetime
import os
import re
import sys

from dotenv import load_dotenv, set_key
from telegram import Update
from telegram.constants import ChatAction, ParseMode
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

# Força UTF-8 no terminal Windows
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import agente

load_dotenv()

# ── Configuração ──────────────────────────────────────────────────────────────

_TELEGRAM_TOKEN = os.environ.get("TELEGRAM", "")
_ENV_FILE = os.path.join(os.path.dirname(__file__), ".env")


# ── Logging com timestamp ─────────────────────────────────────────────────────

def _log(msg: str) -> None:
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{ts}] {msg}", flush=True)


# ── Auto-registro do CHAT_ID ──────────────────────────────────────────────────

def _registrar_chat_id(chat_id: int) -> bool:
    """
    Persiste o CHAT_ID no .env e atualiza os.environ em memória.

    Retorna True se o valor foi atualizado (era diferente ou ausente),
    False se já estava registrado com o mesmo valor.
    """
    chat_id_str = str(chat_id)
    atual = os.environ.get("CHAT_ID", "")

    if atual == chat_id_str:
        return False  # sem mudança

    # Atualiza .env em disco (cria a chave se não existir)
    set_key(_ENV_FILE, "CHAT_ID", chat_id_str)
    # Atualiza o processo atual também
    os.environ["CHAT_ID"] = chat_id_str
    _log(f"CHAT_ID registrado/atualizado: {chat_id_str}")
    return True


# ── Helpers de envio ──────────────────────────────────────────────────────────

def _split_em_chunks(texto: str, limite: int = 4096) -> list[str]:
    """Divide texto em partes de até `limite` chars, quebrando na última \\n."""
    if len(texto) <= limite:
        return [texto]

    partes = []
    while len(texto) > limite:
        corte = texto.rfind("\n", 0, limite)
        if corte == -1:
            corte = limite
        partes.append(texto[:corte])
        texto = texto[corte:].lstrip("\n")

    if texto:
        partes.append(texto)

    return partes


async def _enviar_resposta(update: Update, texto: str) -> None:
    """
    Envia texto para o chat, dividindo em chunks se necessário.
    Tenta parse_mode=Markdown; faz fallback para texto puro em caso de erro.
    """
    chunks = _split_em_chunks(texto, limite=4096)

    for i, chunk in enumerate(chunks, 1):
        if len(chunks) > 1:
            _log(f"Enviando parte {i}/{len(chunks)}...")
        for parse_mode in [ParseMode.MARKDOWN, None]:
            try:
                await update.message.reply_text(
                    chunk,
                    parse_mode=parse_mode,
                )
                break  # sucesso — vai para o próximo chunk
            except Exception as exc:
                if parse_mode == ParseMode.MARKDOWN:
                    _log(f"Markdown falhou: {exc}. Tentando texto puro...")
                else:
                    _log(f"Erro ao enviar mensagem: {exc}")
                    break


# ── Handlers ──────────────────────────────────────────────────────────────────

async def handler_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Handler do comando /start.

    - Auto-registra o CHAT_ID no .env
    - Envia mensagem de boas-vindas com instruções de uso
    """
    chat_id = update.effective_chat.id
    usuario = update.effective_user
    nome = usuario.first_name if usuario else "usuário"

    atualizado = _registrar_chat_id(chat_id)
    status_registro = (
        "✅ Seu CHAT_ID foi registrado com sucesso!" if atualizado
        else "ℹ️ Seu CHAT_ID já estava registrado."
    )

    mensagem = (
        f"👋 Olá, {nome}!\n\n"
        f"Sou o *Agente de E-commerce IA*, seu analista de dados pessoal.\n\n"
        f"{status_registro}\n\n"
        f"📋 *Comandos disponíveis:*\n"
        f"• /start — Exibe esta mensagem\n"
        f"• /relatorio — Gera o relatório executivo diário\n\n"
        f"💬 *Mensagens livres:*\n"
        f"Você também pode me fazer perguntas diretamente! Por exemplo:\n"
        f"  › Qual foi a receita dos últimos 7 dias?\n"
        f"  › Quem são os clientes VIP?\n"
        f"  › Quais produtos estão mais caros que a concorrência?\n\n"
        f"🤖 Consulto o banco de dados em tempo real para responder."
    )

    _log(f"/start de chat_id={chat_id} ({nome})")
    await _enviar_resposta(update, mensagem)


async def handler_relatorio(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Handler do comando /relatorio.

    - Envia mensagem de "aguarde" imediatamente
    - Gera o relatório em thread separada (não bloqueia o event loop)
    - Envia o resultado por chunks
    """
    chat_id = update.effective_chat.id
    _log(f"/relatorio solicitado por chat_id={chat_id}")

    # Feedback imediato ao usuário
    await update.message.reply_text(
        "⏳ Gerando o relatório executivo diário...\n"
        "Isso pode levar alguns segundos. Aguarde!"
    )

    # Sinaliza "digitando..." enquanto processa
    await context.bot.send_chat_action(chat_id=chat_id, action=ChatAction.TYPING)

    try:
        # Executa gerar_relatorio() em thread separada para não bloquear o loop
        relatorio = await asyncio.get_event_loop().run_in_executor(
            None, agente.gerar_relatorio
        )
        _log(f"Relatório gerado ({len(relatorio)} chars). Enviando para chat_id={chat_id}...")
        await _enviar_resposta(update, relatorio)
    except Exception as exc:
        _log(f"Erro ao gerar relatório: {exc}")
        await update.message.reply_text(
            f"❌ Erro ao gerar o relatório:\n`{exc}`",
            parse_mode=ParseMode.MARKDOWN,
        )


async def handler_mensagem_livre(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    """
    Handler para mensagens de texto livres (não-comandos).

    - Encaminha a pergunta para agente.chat() com tool use
    - Exibe "digitando..." enquanto processa
    - Responde com o resultado ou mensagem de erro
    """
    pergunta = update.message.text or ""
    chat_id = update.effective_chat.id
    usuario = update.effective_user
    nome = usuario.first_name if usuario else "?"

    _log(f"Mensagem de {nome} (chat_id={chat_id}): {pergunta[:80]!r}")

    if not pergunta.strip():
        await update.message.reply_text("Por favor, envie uma pergunta em texto.")
        return

    # Sinaliza "digitando..."
    await context.bot.send_chat_action(chat_id=chat_id, action=ChatAction.TYPING)

    try:
        # Executa agente.chat() em thread separada
        resposta = await asyncio.get_event_loop().run_in_executor(
            None, agente.chat, pergunta
        )
        _log(f"Resposta gerada ({len(resposta)} chars). Enviando para chat_id={chat_id}...")
        await _enviar_resposta(update, resposta)
    except Exception as exc:
        _log(f"Erro ao processar mensagem: {exc}")
        await update.message.reply_text(
            f"❌ Ocorreu um erro ao processar sua pergunta:\n`{exc}`",
            parse_mode=ParseMode.MARKDOWN,
        )


# ── Erro global do Application ────────────────────────────────────────────────

async def handler_erro(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Loga erros não tratados do python-telegram-bot."""
    _log(f"Erro não tratado pelo PTB: {context.error}")


# ── Entrypoint ────────────────────────────────────────────────────────────────

def main() -> None:
    if not _TELEGRAM_TOKEN:
        _log("ERRO: variável TELEGRAM não configurada no .env. Abortando.")
        sys.exit(1)

    _log("Inicializando bot Telegram...")

    app = (
        Application.builder()
        .token(_TELEGRAM_TOKEN)
        .build()
    )

    # Registra handlers
    app.add_handler(CommandHandler("start", handler_start))
    app.add_handler(CommandHandler("relatorio", handler_relatorio))
    app.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, handler_mensagem_livre)
    )
    app.add_error_handler(handler_erro)

    _log("Bot pronto. Aguardando mensagens (polling)... Ctrl+C para parar.")
    app.run_polling(
        allowed_updates=Update.ALL_TYPES,
        drop_pending_updates=True,   # ignora mensagens acumuladas antes de iniciar
    )


if __name__ == "__main__":
    main()
