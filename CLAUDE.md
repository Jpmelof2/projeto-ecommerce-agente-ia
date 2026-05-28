# Projeto Ecommerce IA

## Contexto

Projeto da Imersão de Engenharia de Dados.

Objetivo:
Construir um agente inteligente para e-commerce com Telegram e IA generativa.

Capacidades:
1. Chat livre via Telegram
2. Relatório executivo automatizado
3. Envio automático no Telegram
4. Tool use SQL em tempo real

## Stack

- Python 3.11
- PostgreSQL (Supabase)
- SQLAlchemy
- psycopg2-binary
- Anthropic API (Claude)
- python-telegram-bot v20+
- pandas
- tabulate
- python-dotenv

## Banco de Dados

Usar Data Marts Gold:

- public_gold_sales.vendas_temporais
- public_gold_cs.clientes_segmentacao
- public_gold_pricing.precos_competitividade

Ver:

- .llm/database.md
- .llm/prd.md

## Arquivos do Projeto

- db.py → conexão PostgreSQL + executor de queries
- agente.py → lógica IA + tool use + relatório + envio Telegram
- bot.py → bot Telegram com polling
- requirements.txt → dependências
- .env → credenciais (não commitar)

## Regras

- Não criar features fora do PRD
- Código modular
- Apenas SELECT/WITH no banco
- Não commitar .env
- Priorizar clareza e manutenção
- Código pronto para produção

## Metodologia

1. Explorar
2. Planejar
3. Desenvolver em fatias
4. Validar antes de avançar