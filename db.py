"""
db.py — Conexão PostgreSQL e executor de queries.

Responsabilidades:
- Cria o engine SQLAlchemy com a URL do Supabase.
- Expõe execute_query(sql) que aceita apenas SELECT/WITH.
- Retorna sempre um pd.DataFrame.
"""

import os

import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

load_dotenv()

# ── Engine ────────────────────────────────────────────────────────────────────

_POSTGRES_URL = os.environ.get("POSTGRES_URL", "")

_engine = create_engine(
    _POSTGRES_URL,
    pool_pre_ping=True,           # descarta conexões mortas antes de usar
    connect_args={"connect_timeout": 10},  # timeout de conexão em segundos
)


# ── Executor de queries ───────────────────────────────────────────────────────

def execute_query(sql: str) -> pd.DataFrame:
    """
    Executa uma query SQL de leitura no banco PostgreSQL.

    Parâmetros
    ----------
    sql : str
        Query SQL. Deve começar com SELECT ou WITH (case-insensitive).

    Retorna
    -------
    pd.DataFrame
        Resultado da query. Pode ser um DataFrame vazio se não houver linhas.

    Lança
    -----
    ValueError
        Se a query não for SELECT nem WITH.
    SQLAlchemyError
        Se houver falha na execução (banco fora do ar, SQL inválido, etc.).
    """
    sql_normalizado = sql.strip()
    sql_upper = sql_normalizado.upper()

    if not (sql_upper.startswith("SELECT") or sql_upper.startswith("WITH")):
        raise ValueError(
            f"Apenas queries SELECT ou WITH são permitidas. "
            f"Query recebida começa com: '{sql_normalizado[:30]}'"
        )

    with _engine.connect() as conn:
        return pd.read_sql(text(sql_normalizado), conn)


# ── Teste de conexão (executado com `python db.py`) ──────────────────────────

if __name__ == "__main__":
    import datetime

    def _log(msg: str) -> None:
        ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        print(f"[{ts}] {msg}")

    _log("Testando conexão com o banco...")

    testes = [
        (
            "Vendas Temporais",
            "SELECT * FROM public_gold_sales.vendas_temporais LIMIT 3",
        ),
        (
            "Segmentação de Clientes",
            "SELECT * FROM public_gold_cs.clientes_segmentacao LIMIT 3",
        ),
        (
            "Preços e Competitividade",
            "SELECT * FROM public_gold_pricing.precos_competitividade LIMIT 3",
        ),
    ]

    todos_ok = True
    for nome, sql in testes:
        _log(f"Consultando {nome}...")
        try:
            df = execute_query(sql)
            if df.empty:
                _log(f"  [AVISO] {nome}: tabela vazia (0 linhas retornadas)")
            else:
                _log(f"  [OK] {nome}: {len(df)} linha(s), {len(df.columns)} coluna(s)")
                print(df.to_string(index=False))
                print()
        except Exception as exc:
            _log(f"  [ERRO] {nome}: {exc}")
            todos_ok = False

    _log("Testando rejeição de query inválida...")
    try:
        execute_query("DELETE FROM public_gold_sales.vendas_temporais")
        _log("  [ERRO] Query invalida NAO foi rejeitada - PROBLEMA!")
        todos_ok = False
    except ValueError as exc:
        _log(f"  [OK] Query invalida rejeitada corretamente: {exc}")

    _log("Testando query WITH...")
    try:
        df = execute_query(
            """
            WITH resumo AS (
                SELECT COUNT(*) AS total
                FROM public_gold_sales.vendas_temporais
            )
            SELECT * FROM resumo
            """
        )
        _log(f"  [OK] Query WITH executada: {df.iloc[0, 0]} registros na tabela")
    except Exception as exc:
        _log(f"  [ERRO] Query WITH falhou: {exc}")
        todos_ok = False

    print()
    if todos_ok:
        _log("[PASS] Todos os testes passaram. Fatia 1 validada.")
    else:
        _log("[FAIL] Um ou mais testes falharam. Verifique os erros acima.")
