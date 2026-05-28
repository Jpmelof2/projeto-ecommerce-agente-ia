"""
agente.py — Logica de IA, geracao de relatorio e envio ao Telegram.

Funcoes exportadas:
- chat(pergunta)         -> str  (Fatia 3)
- gerar_relatorio()      -> str  (Fatia 2)
- enviar_telegram(texto) -> None (Fatia 2)

Modo standalone: python agente.py
  Gera o relatorio, imprime no terminal, salva .md e envia ao Telegram.
"""

import datetime
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

# Força UTF-8 no terminal Windows (Claude pode gerar emojis no relatorio)
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import anthropic
import pandas as pd
from dotenv import load_dotenv

import db

load_dotenv()

# ── Configuracao ──────────────────────────────────────────────────────────────

MODELO = "claude-sonnet-4-5"

_ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
_TELEGRAM_TOKEN    = os.environ.get("TELEGRAM", "")

_cliente_anthropic = anthropic.Anthropic(api_key=_ANTHROPIC_API_KEY)


# ── Logging com timestamp ─────────────────────────────────────────────────────

def _log(msg: str) -> None:
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{ts}] {msg}")


# ── Queries fixas do relatorio (conforme PRD) ─────────────────────────────────

QUERY_VENDAS = """
SELECT data_venda, dia_semana_nome,
    SUM(receita_total)        AS receita,
    SUM(total_vendas)         AS vendas,
    SUM(total_clientes_unicos) AS clientes,
    AVG(ticket_medio)         AS ticket_medio
FROM public_gold_sales.vendas_temporais
GROUP BY data_venda, dia_semana_nome
ORDER BY data_venda DESC
LIMIT 7
"""

QUERY_CLIENTES = """
SELECT segmento_cliente,
    COUNT(*)            AS total_clientes,
    SUM(receita_total)  AS receita_total,
    AVG(ticket_medio)   AS ticket_medio_avg,
    AVG(total_compras)  AS compras_avg
FROM public_gold_cs.clientes_segmentacao
GROUP BY segmento_cliente
ORDER BY receita_total DESC
"""

QUERY_PRICING = """
SELECT classificacao_preco,
    COUNT(*)                            AS total_produtos,
    AVG(diferenca_percentual_vs_media)  AS dif_media_pct,
    SUM(receita_total)                  AS receita_impactada
FROM public_gold_pricing.precos_competitividade
GROUP BY classificacao_preco
ORDER BY total_produtos DESC
"""

QUERY_PRODUTOS_CRITICOS = """
SELECT nome_produto, categoria, nosso_preco,
    preco_medio_concorrentes,
    diferenca_percentual_vs_media,
    receita_total
FROM public_gold_pricing.precos_competitividade
WHERE classificacao_preco = 'MAIS_CARO_QUE_TODOS'
ORDER BY diferenca_percentual_vs_media DESC
LIMIT 10
"""

# ── System prompt do relatorio (conforme PRD) ─────────────────────────────────

_SYSTEM_RELATORIO = """Voce e um analista de dados senior de um e-commerce brasileiro.
Sua funcao e gerar um relatorio executivo diario para 3 diretores.
Cada diretor tem necessidades diferentes:

1. Diretor Comercial: receita, vendas, ticket medio e tendencias.
2. Diretora de Customer Success: segmentacao de clientes, VIPs e riscos.
3. Diretor de Pricing: posicionamento de preco vs concorrencia e alertas.

Regras do relatorio:
- Seja direto e acionavel. Cada insight deve sugerir uma acao.
- Use numeros reais dos dados fornecidos.
- Formate valores monetarios em reais (R$).
- Destaque alertas criticos no inicio.
- O relatorio deve ter no maximo 1 pagina por diretor.
- Use formato Markdown."""


# ── enviar_telegram ───────────────────────────────────────────────────────────

def enviar_telegram(texto: str, chat_id: str = None) -> None:
    """
    Envia texto para o Telegram via API HTTP direta (sem bot rodando).

    - Usa CHAT_ID do .env se chat_id nao for passado.
    - Divide automaticamente em chunks de ate 4096 chars (quebra na ultima \\n).
    - Tenta parse_mode=Markdown; se falhar, reenvia como texto puro.
    """
    _chat_id = chat_id or os.environ.get("CHAT_ID", "")

    if not _chat_id:
        _log("CHAT_ID nao configurado. Rode bot.py primeiro para registrar o chat.")
        return

    if not _TELEGRAM_TOKEN:
        _log("TELEGRAM token nao configurado no .env.")
        return

    base_url = f"https://api.telegram.org/bot{_TELEGRAM_TOKEN}/sendMessage"
    chunks = _split_em_chunks(texto, limite=4096)

    for i, chunk in enumerate(chunks, 1):
        if len(chunks) > 1:
            _log(f"Enviando parte {i}/{len(chunks)} para chat_id={_chat_id}...")
        _enviar_chunk(base_url, _chat_id, chunk)

    _log(f"Mensagem enviada para chat_id={_chat_id}")


def _split_em_chunks(texto: str, limite: int = 4096) -> list[str]:
    """Divide texto em partes de ate `limite` chars, quebrando na ultima \\n."""
    if len(texto) <= limite:
        return [texto]

    partes = []
    while len(texto) > limite:
        corte = texto.rfind("\n", 0, limite)
        if corte == -1:
            corte = limite  # sem \n no trecho: corta forcado
        partes.append(texto[:corte])
        texto = texto[corte:].lstrip("\n")

    if texto:
        partes.append(texto)

    return partes


def _enviar_chunk(base_url: str, chat_id: str, chunk: str) -> None:
    """Envia um chunk com Markdown; faz fallback para texto puro se falhar."""
    for parse_mode in ["Markdown", None]:
        payload = {"chat_id": chat_id, "text": chunk}
        if parse_mode:
            payload["parse_mode"] = parse_mode

        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            base_url,
            data=data,
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                if resp.status == 200:
                    return  # enviado com sucesso
                _log(f"Telegram retornou status {resp.status}. Tentando fallback...")
        except urllib.error.HTTPError as exc:
            if parse_mode:
                _log(f"Markdown falhou ({exc.code}). Reenviando como texto puro...")
            else:
                _log(f"Erro ao enviar para o Telegram: {exc}")
                return
        except Exception as exc:
            _log(f"Erro de rede ao enviar para o Telegram: {exc}")
            return


# ── gerar_relatorio ───────────────────────────────────────────────────────────

def gerar_relatorio() -> str:
    """
    Executa as 4 queries fixas, envia para Claude e retorna o relatorio Markdown.
    Salva o arquivo relatorio_YYYY-MM-DD.md como efeito colateral.

    Retorna string com o relatorio ou mensagem de erro se o banco falhar.
    """
    _log("Iniciando geracao do relatorio...")

    # ── 1. Consultas ao banco ─────────────────────────────────────────────────
    consultas = [
        ("vendas",            QUERY_VENDAS),
        ("clientes",          QUERY_CLIENTES),
        ("pricing",           QUERY_PRICING),
        ("produtos_criticos", QUERY_PRODUTOS_CRITICOS),
    ]

    dados: dict[str, pd.DataFrame] = {}
    for nome, sql in consultas:
        _log(f"Consultando {nome}...")
        try:
            dados[nome] = db.execute_query(sql)
        except Exception as exc:
            _log(f"Erro ao consultar {nome}: {exc}")
            return f"Erro ao acessar o banco de dados ({nome}): {exc}"

    # ── 2. Formata DataFrames como Markdown ───────────────────────────────────
    def _md(df: pd.DataFrame) -> str:
        if df.empty:
            return "_Sem dados disponíveis._"
        return df.to_markdown(index=False)

    user_prompt = f"""Gere o relatorio diario com base nos dados abaixo.

## Dados de Vendas (ultimos 7 dias)
{_md(dados['vendas'])}

## Segmentacao de Clientes
{_md(dados['clientes'])}

## Posicionamento de Precos
{_md(dados['pricing'])}

## Produtos Criticos (mais caros que todos os concorrentes)
{_md(dados['produtos_criticos'])}

Gere o relatorio com 3 secoes:
1. Comercial (para o Diretor Comercial)
2. Customer Success (para a Diretora de CS)
3. Pricing (para o Diretor de Pricing)

Comece com um resumo executivo de 3 linhas antes das secoes."""

    # ── 3. Chama Claude API ───────────────────────────────────────────────────
    _log("Enviando para Claude API...")
    try:
        resposta = _cliente_anthropic.messages.create(
            model=MODELO,
            max_tokens=4000,
            system=_SYSTEM_RELATORIO,
            messages=[{"role": "user", "content": user_prompt}],
        )
        relatorio = resposta.content[0].text
    except Exception as exc:
        _log(f"Claude API indisponivel: {exc}. Salvando dados brutos como fallback.")
        relatorio = _relatorio_fallback(dados)

    # ── 4. Salva arquivo .md ──────────────────────────────────────────────────
    hoje = datetime.date.today().strftime("%Y-%m-%d")
    nome_arquivo = f"relatorio_{hoje}.md"
    try:
        with open(nome_arquivo, "w", encoding="utf-8") as f:
            f.write(relatorio)
        _log(f"Relatorio salvo em: {nome_arquivo}")
    except Exception as exc:
        _log(f"Erro ao salvar arquivo: {exc}")

    return relatorio


def _relatorio_fallback(dados: dict[str, pd.DataFrame]) -> str:
    """Fallback: formata os dados brutos como Markdown sem Claude."""
    hoje = datetime.date.today().strftime("%d/%m/%Y")
    secoes = [f"# Relatorio Diario - E-commerce\nData: {hoje}\n\n_(Gerado sem IA — Claude indisponivel)_\n"]
    titulos = {
        "vendas":            "Vendas (ultimos 7 dias)",
        "clientes":          "Segmentacao de Clientes",
        "pricing":           "Posicionamento de Precos",
        "produtos_criticos": "Produtos Criticos",
    }
    for chave, titulo in titulos.items():
        df = dados.get(chave, pd.DataFrame())
        secoes.append(f"## {titulo}\n{df.to_markdown(index=False) if not df.empty else '_Sem dados._'}\n")
    return "\n".join(secoes)


# ── Tool use — definicao da ferramenta executar_sql ──────────────────────────

_TOOL_EXECUTAR_SQL = {
    "name": "executar_sql",
    "description": "Executa query SQL SELECT no banco PostgreSQL do e-commerce.",
    "input_schema": {
        "type": "object",
        "properties": {
            "sql": {
                "type": "string",
                "description": "Query SQL SELECT para executar.",
            }
        },
        "required": ["sql"],
    },
}

# ── System prompt do chat (com schema das 3 tabelas embutido) ─────────────────

_SYSTEM_CHAT = """Voce e um analista de dados de um e-commerce brasileiro.
Responda perguntas usando os dados do banco PostgreSQL.
Use a ferramenta executar_sql para consultar os dados necessarios.
Formate valores monetarios em R$. Responda em portugues.
Seja conciso e direto.

Schemas disponiveis:

### public_gold_sales.vendas_temporais
Granularidade: por data e hora de venda.
Colunas:
- data_venda (date): Data da venda
- ano_venda (numeric): Ano
- mes_venda (numeric): Mes (1-12)
- dia_venda (numeric): Dia do mes (1-31)
- dia_semana_nome (text): Nome do dia da semana (ex: 'Segunda-feira', 'Domingo')
- hora_venda (numeric): Hora do dia (0-23)
- receita_total (numeric): Valor total faturado no periodo
- quantidade_total (numeric): Quantidade de itens vendidos
- total_vendas (int8): Numero de pedidos/transacoes
- total_clientes_unicos (int8): Clientes unicos que compraram
- ticket_medio (numeric): Ticket medio (receita_total / total_vendas)

### public_gold_cs.clientes_segmentacao
Granularidade: um registro por cliente.
Colunas:
- cliente_id (text): ID unico do cliente
- nome_cliente (text): Nome do cliente
- estado (text): Estado (UF)
- receita_total (numeric): Receita total gerada pelo cliente
- total_compras (int8): Total de compras feitas
- ticket_medio (numeric): Ticket medio do cliente
- primeira_compra (date): Data da primeira compra
- ultima_compra (date): Data da ultima compra
- segmento_cliente (text): Segmento ('VIP', 'TOP_TIER', 'REGULAR')
- ranking_receita (int8): Posicao no ranking de receita

### public_gold_pricing.precos_competitividade
Granularidade: um registro por produto monitorado.
Colunas:
- produto_id (text): ID unico do produto
- nome_produto (text): Nome do produto
- categoria (text): Categoria
- marca (text): Marca
- nosso_preco (numeric): Nosso preco de venda
- preco_medio_concorrentes (numeric): Preco medio dos concorrentes
- preco_minimo_concorrentes (numeric): Menor preco da concorrencia
- preco_maximo_concorrentes (numeric): Maior preco da concorrencia
- total_concorrentes (int8): Quantidade de concorrentes monitorados
- diferenca_percentual_vs_media (numeric): % de diferenca vs media dos concorrentes
- diferenca_percentual_vs_minimo (numeric): % de diferenca vs minimo dos concorrentes
- classificacao_preco (text): 'MAIS_CARO_QUE_TODOS', 'MAIS_BARATO_QUE_TODOS',
  'ACIMA_DA_MEDIA', 'ABAIXO_DA_MEDIA', 'NA_MEDIA'
- receita_total (numeric): Receita total gerada pelo produto
- quantidade_total (numeric): Quantidade vendida do produto"""

_MAX_ITERACOES_TOOL_USE = 10


# ── Helpers do chat ───────────────────────────────────────────────────────────

def _df_para_texto(df: pd.DataFrame, max_linhas: int = 50) -> str:
    """Serializa DataFrame para string legivel pelo Claude. Trunca se > max_linhas."""
    if df.empty:
        return "(resultado vazio — nenhuma linha retornada)"
    if len(df) > max_linhas:
        aviso = f"\n_(resultado truncado: mostrando {max_linhas} de {len(df)} linhas)_"
        return df.head(max_linhas).to_markdown(index=False) + aviso
    return df.to_markdown(index=False)


def _executar_tool(tool_input: dict) -> tuple[str, bool]:
    """
    Executa a tool executar_sql e retorna (resultado_texto, is_error).
    Nunca lanca excecao — erros sao retornados como texto.
    """
    sql = tool_input.get("sql", "").strip()
    if not sql:
        return ("Erro: parametro 'sql' vazio.", True)
    try:
        df = db.execute_query(sql)
        return (_df_para_texto(df), False)
    except ValueError as exc:
        return (f"Erro de validacao SQL: {exc}", True)
    except Exception as exc:
        return (f"Erro ao executar query: {exc}", True)


# ── chat ──────────────────────────────────────────────────────────────────────

def chat(pergunta: str) -> str:
    """
    Responde uma pergunta sobre o e-commerce consultando o banco em tempo real.

    Claude decide quais queries SQL executar via tool use (ferramenta executar_sql).
    Loop limitado a _MAX_ITERACOES_TOOL_USE rounds para evitar loops infinitos.

    Parametros
    ----------
    pergunta : str
        Pergunta em linguagem natural sobre o e-commerce.

    Retorna
    -------
    str
        Resposta em portugues com dados reais do banco.
    """
    messages = [{"role": "user", "content": pergunta}]

    for iteracao in range(_MAX_ITERACOES_TOOL_USE):
        resposta = _cliente_anthropic.messages.create(
            model=MODELO,
            max_tokens=2000,
            system=_SYSTEM_CHAT,
            tools=[_TOOL_EXECUTAR_SQL],
            messages=messages,
        )

        # ── Resposta final (sem tool use) ─────────────────────────────────────
        if resposta.stop_reason == "end_turn":
            for bloco in resposta.content:
                if hasattr(bloco, "text"):
                    return bloco.text
            return "(sem resposta gerada)"

        # ── Claude quer executar tools ────────────────────────────────────────
        if resposta.stop_reason == "tool_use":
            # Adiciona a resposta do assistente ao historico
            messages.append({"role": "assistant", "content": resposta.content})

            # Processa cada tool_use na resposta
            tool_results = []
            for bloco in resposta.content:
                if bloco.type == "tool_use":
                    resultado, is_error = _executar_tool(bloco.input)
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": bloco.id,
                        "content": resultado,
                        "is_error": is_error,
                    })

            # Adiciona resultados das tools ao historico
            messages.append({"role": "user", "content": tool_results})
            continue

        # ── Stop reason inesperado ────────────────────────────────────────────
        break

    return f"Limite de {_MAX_ITERACOES_TOOL_USE} consultas atingido. Tente uma pergunta mais simples."


# ── Modo standalone ───────────────────────────────────────────────────────────

if __name__ == "__main__":
    relatorio = gerar_relatorio()

    print("\n" + "=" * 60)
    print(relatorio)
    print("=" * 60 + "\n")

    chat_id = os.environ.get("CHAT_ID", "")
    if chat_id:
        enviar_telegram(relatorio)
    else:
        _log("CHAT_ID nao configurado. Rode bot.py primeiro e interaja com o bot.")
        _log("Apos o registro, execute novamente: python agente.py")
