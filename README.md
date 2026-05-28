# 🤖 E-commerce IA — Agente de Dados com Bot Telegram

> **Este projeto faz parte de um ecossistema completo de dados para e-commerce.**
>
> O agente de IA consome os **Data Marts Gold** produzidos pela **E-commerce Data Platform**, permitindo que diretores façam perguntas em linguagem natural sobre vendas, clientes e pricing via Telegram.
>
> Diferente do dashboard tradicional, este projeto adiciona uma camada de **IA generativa com tool use**, onde o modelo consulta o banco PostgreSQL em tempo real para responder perguntas executivas.
>
> **Projetos relacionados:**
>
> * **Data Platform (engenharia de dados):** https://github.com/Jpmelof2/projeto-ecommerce-data-platform
> * **Analytics Dashboard (visualização executiva):** https://github.com/Jpmelof2/projeto-ecommerce-dashboard

Agente de inteligência artificial que conecta os **Data Marts Gold** de um e-commerce ao Telegram, permitindo consultas em linguagem natural, relatórios executivos automáticos e análises em tempo real via Claude API com **tool use**.

Este projeto é a evolução natural do [E-commerce Analytics Dashboard](https://github.com/Jpmelof2/projeto-ecommerce-dashboard): enquanto o dashboard exige que o usuário navegue por páginas, o agente responde qualquer pergunta diretamente no Telegram — executando queries SQL dinamicamente conforme necessário.

## 📌 Problema de Negócio

Diretores precisam de dados todos os dias, mas nem sempre têm tempo para abrir dashboards. Este agente resolve isso:

- **Pergunta no Telegram** → o sistema consulta o banco e responde em segundos
- **`/relatorio`** → relatório executivo completo gerado por IA para 3 diretores
- **Agendamento** → relatório enviado automaticamente às 8h sem intervenção humana

## 📱 Demonstração

```
Usuário: Qual foi a receita dos últimos 7 dias?

Agente:  A receita total dos últimos 7 dias (05/01 a 11/01/2026)
         foi de R$ 226.539,00.
         O melhor dia foi terça-feira com R$ 37.772.
         Domingo foi o pior dia: R$ 28.213 (-23% vs média).

─────────────────────────────────────────

Usuário: Quais produtos estão mais caros que todos os concorrentes?

Agente:  Encontrei 35 produtos com esse perfil.
         Os mais críticos são da categoria Tênis — todos com
         preços 100% acima da concorrência e receita de R$ 0,00.
         Exemplo: Tênis Puma Suede — R$ 404,50 (concorrência: R$ 202,25)

─────────────────────────────────────────

Usuário: /relatorio

Agente:  🚨 RESUMO EXECUTIVO
         ⚠️ Receita em queda de 27% nos últimos 3 dias
         ⚠️ 35 produtos com preços 100% acima da concorrência — R$ 0 em vendas
         ⚠️ 49 clientes VIP concentram 99% da receita

         ## 1. COMERCIAL
         Receita semanal: R$ 226.539 | Ticket médio: R$ 321
         Melhor dia: Terça (R$ 37.772) | Pior: Domingo (R$ 28.213)
         Ação sugerida: campanha flash segunda/terça para reverter queda...

         ## 2. CUSTOMER SUCCESS
         49 VIPs = R$ 964.412 (99% da receita total)
         Risco: perda de 5 VIPs = -R$ 98.410/mês
         Ação sugerida: programa de retenção Platinum para top 10 VIPs...

         ## 3. PRICING
         35 tênis a 100% acima da concorrência = R$ 161.375 bloqueados
         Ação sugerida: redução imediata de 45-50% nos preços críticos...
```

## ✨ Principais Funcionalidades

- **Chat livre** — qualquer pergunta sobre o e-commerce respondida em tempo real
- **Relatório executivo** — análise completa para 3 diretores com insights acionáveis
- **Tool use dinâmico** — o modelo decide quais queries SQL executar por conta própria
- **Dois modos de operação** — interativo (bot) ou standalone (cron/agendamento)
- **Auto-registro do CHAT_ID** — na primeira interação, o ID é salvo automaticamente
- **Segurança** — apenas `SELECT` e `WITH` são permitidos; queries destrutivas rejeitadas

## 🔄 Fluxo de Funcionamento

```
1. Usuário envia mensagem no Telegram
        │
        ▼
2. bot.py recebe e encaminha para agente.chat()
        │
        ▼
3. Claude API interpreta a intenção da pergunta
        │
        ▼
4. Tool Use: Claude decide quais queries SQL executar
        │
        ▼
5. db.py valida (apenas SELECT/WITH) e executa no PostgreSQL
        │
        ▼
6. Claude recebe os dados e gera resposta contextualizada em português
        │
        ▼
7. Resposta enviada ao Telegram (split automático se > 4096 chars)
```

## 🏗️ Arquitetura

```
Supabase (PostgreSQL) — Data Marts Gold
    │
    ├── public_gold_sales.vendas_temporais
    ├── public_gold_cs.clientes_segmentacao
    └── public_gold_pricing.precos_competitividade
            │
            ▼
    db.py
    └── execute_query(sql) → valida SELECT/WITH → retorna DataFrame
            │
            ▼
    agente.py
    ├── chat(pergunta)        → Claude + tool use → resposta em português
    ├── gerar_relatorio()     → 4 queries fixas → Claude → Markdown
    └── enviar_telegram()     → API HTTP direta (sem bot rodando)
            │
            ▼
    bot.py (assíncrono — python-telegram-bot v22)
    ├── /start      → boas-vindas + registro automático do CHAT_ID no .env
    ├── /relatorio  → gera e entrega relatório completo
    └── texto livre → encaminha para chat() com tool use
```

### Dois modos de operação

| Modo | Comando | Bot necessário? | Caso de uso |
|---|---|---|---|
| Interativo | `uv run python bot.py` | Sim | Chat + relatório sob demanda |
| Standalone | `uv run python agente.py` | Não | Relatório automático via cron |

## 🛠️ Tecnologias

| Tecnologia | Uso |
|---|---|
| Python 3.11 | Linguagem principal |
| Anthropic SDK | Claude API com tool use |
| python-telegram-bot v22 | Bot assíncrono (asyncio) |
| SQLAlchemy + psycopg2 | Conexão e execução no PostgreSQL |
| Pandas + tabulate | Serialização de DataFrames para o Claude |
| python-dotenv | Gerenciamento de variáveis de ambiente |
| uv | Gerenciamento de ambiente e dependências |

## 📁 Estrutura do Projeto

```
ProjetoEcommerceAgenteIA/
│
├── db.py            # Engine SQLAlchemy + execute_query() com validação SQL
├── agente.py        # chat() + gerar_relatorio() + enviar_telegram()
├── bot.py           # Handlers async + salvar_chat_id() + polling
│
├── .env.example     # Template de variáveis de ambiente
├── requirements.txt
├── pyproject.toml
│
├── .llm/
│   ├── database.md  # Dicionário dos 3 Data Marts Gold
│   └── prd.md       # Product Requirements Document
│
└── tests/
    ├── test_chat.py  # 4 cenários: receita, VIPs, pricing, SQL inválido
    └── test_bot.py   # Chunking, auto-registro CHAT_ID, handlers
```

## 🚀 Como Executar

### Pré-requisitos
- Python 3.11+
- Data Marts Gold criados no Supabase (ver [projeto do dashboard](https://github.com/Jpmelof2/projeto-ecommerce-dashboard))
- Token do bot Telegram via @BotFather
- Chave da API Anthropic em console.anthropic.com
- uv instalado (`pip install uv`)

### Instalação

```bash
git clone https://github.com/Jpmelof2/ProjetoEcommerceAgenteIA.git
cd ProjetoEcommerceAgenteIA
uv sync
cp .env.example .env
# Edite o .env com suas credenciais
```

### Configuração do `.env`

```env
TELEGRAM=seu-token-do-botfather
POSTGRES_URL=postgresql://user:senha@host:5432/postgres
ANTHROPIC_API_KEY=sk-ant-sua-chave
CHAT_ID=                          # preenchido automaticamente pelo bot
```

### Modo interativo

```bash
uv run python bot.py
# Abra o Telegram, envie /start para o bot
```

### Modo standalone (relatório automático)

```bash
uv run python agente.py
```

### Agendamento diário (Linux/Mac)

```bash
# Relatório às 8h da manhã
0 8 * * * cd /caminho/do/projeto && uv run python agente.py >> /tmp/agente.log 2>&1
```

### Testes

```bash
uv run python db.py                  # Conexão + 3 tabelas gold + query inválida
uv run python tests/test_chat.py     # Chat com tool use (4 cenários)
uv run python tests/test_bot.py      # Handlers, chunking, auto-registro CHAT_ID
```

## 🔒 Segurança

- Apenas `SELECT` e `WITH` são aceitos — qualquer outra operação é rejeitada antes de chegar ao banco
- Credenciais armazenadas exclusivamente no `.env` (nunca commitado)
- Loop de tool use limitado a 10 iterações por pergunta

## 💡 O que Aprendi

- **Tool use com LLMs**: como permitir que um modelo de linguagem decida dinamicamente quais ferramentas (queries SQL) executar
- **Bots assíncronos**: desenvolvimento com python-telegram-bot v22 usando asyncio
- **Integração IA + banco de dados**: pipeline completo de pergunta → SQL → dados → resposta contextualizada
- **Arquitetura de agentes**: separação entre camada de dados (db.py), lógica de IA (agente.py) e interface (bot.py)
- **Dois modos de operação**: mesmo sistema funcionando de forma interativa ou autônoma via agendamento

## 🔗 Projetos Relacionados

Este projeto consome os Data Marts criados no:

👉 [E-commerce Analytics Dashboard](https://github.com/Jpmelof2/projeto-ecommerce-dashboard) — Pipeline completo com dbt e arquitetura Medalhão

## 👤 Autor

**João Paulo Melo**

[![LinkedIn](https://img.shields.io/badge/LinkedIn-0077B5?style=for-the-badge&logo=linkedin&logoColor=white)](https://www.linkedin.com/in/joao-paulo-melo-46333827b/)
[![GitHub](https://img.shields.io/badge/GitHub-100000?style=for-the-badge&logo=github&logoColor=white)](https://github.com/Jpmelof2)