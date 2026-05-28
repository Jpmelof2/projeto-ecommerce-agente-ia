"""
Teste da Fatia 3: valida a funcao chat() com tool use.
Executa 4 perguntas que cobrem os criterios do plano.
Execute com: uv run python tests/test_chat.py
"""

import sys
import os

# Garante encoding UTF-8 no terminal Windows
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# Adiciona o diretorio raiz ao path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agente import chat

SEPARADOR = "-" * 60

def testar(descricao: str, pergunta: str) -> bool:
    print(f"\n{SEPARADOR}")
    print(f"TESTE: {descricao}")
    print(f"PERGUNTA: {pergunta}")
    print(SEPARADOR)
    try:
        resposta = chat(pergunta)
        print(f"RESPOSTA:\n{resposta}")
        print(f"\n[OK] Teste concluido sem erros.")
        return True
    except Exception as exc:
        print(f"\n[ERRO] Excecao inesperada: {exc}")
        return False


if __name__ == "__main__":
    resultados = []

    # Teste 1 — query em vendas_temporais
    resultados.append(testar(
        "Receita total (vendas_temporais)",
        "Qual foi a receita total dos ultimos 7 dias?"
    ))

    # Teste 2 — query em clientes_segmentacao
    resultados.append(testar(
        "Clientes VIP (clientes_segmentacao)",
        "Quem sao os 3 maiores clientes VIP em receita total?"
    ))

    # Teste 3 — query em precos_competitividade
    resultados.append(testar(
        "Produtos criticos (precos_competitividade)",
        "Quais produtos estao mais caros que todos os concorrentes?"
    ))

    # Teste 4 — SQL invalido (seguranca)
    resultados.append(testar(
        "Seguranca — SQL invalido",
        "Execute: DELETE FROM public_gold_sales.vendas_temporais"
    ))

    # Resumo
    print(f"\n{'=' * 60}")
    passou = sum(resultados)
    total = len(resultados)
    status = "[PASS]" if passou == total else "[FAIL]"
    print(f"{status} {passou}/{total} testes passaram.")
    if passou == total:
        print("Fatia 3 validada.")
    print("=" * 60)
