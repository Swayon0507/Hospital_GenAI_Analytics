# GenAI assistant design

## What it does
A user asks a question in plain English. The assistant writes SQL, runs it on the warehouse, and answers in a
few sentences with the key numbers, a chart, the data table and the SQL it used. When the question involves what
a measure means, it retrieves CMS documentation and cites it as [S1], [S2].

## Architecture

```mermaid
flowchart LR
    U[User question] --> A[Agent loop<br/>agent.py]
    A <--> L[LLM<br/>Claude or OpenAI<br/>tool calling]
    A -->|run_sql| G[SQL guardrail<br/>sql_guard.py]
    G -->|allowed| DB[(PostgreSQL<br/>dw + bi<br/>read-only role)]
    G -->|rejected + reason| A
    A -->|search_cms_docs| R[Retriever<br/>Chroma or BM25]
    R --> K[CMS docs<br/>data dictionary PDF<br/>knowledge notes]
    A --> O[Answer + SQL + table + chart + sources]
    S[schema_context.py<br/>generated from DB comments] --> L
```

## Components

| File | Role |
|---|---|
| `src/hpa/assistant/agent.py` | Agent loop (up to 8 steps), tool execution, system prompt, answer object |
| `src/hpa/assistant/llm.py` | Provider adapters with tool calling: Anthropic (default), OpenAI; a scripted provider for tests |
| `src/hpa/assistant/sql_guard.py` | Parses SQL with sqlglot; allows only one SELECT over `dw`/`bi`; adds or caps LIMIT |
| `src/hpa/assistant/schema_context.py` | Builds the schema text from the live database: tables, columns, comments, code values, measure list |
| `src/hpa/assistant/rag.py` | Chunks the corpus, builds the index, returns passages for citation |
| `app/streamlit_app.py` | Chat interface |

## Why a hand-written agent loop instead of LangChain
The proposal lists LangChain or LlamaIndex. The loop here is about 100 lines and uses each provider's native tool
calling directly. The reasons:
1. **Evaluation needs full visibility.** The harness reads every query, error and retrieved passage from the
   `Answer` object; there is no framework layer to unwrap.
2. **Fewer moving parts.** Framework APIs change often; a short loop is easy to explain in the report and defend in the presentation.
3. **Provider-neutral.** Switching between Claude and OpenAI is one environment variable.

If the advisor prefers a framework, `Assistant.run_sql` and `Assistant.search_docs` can be wrapped as LangChain
tools without changing the rest.

## Safety: three layers
1. **Parser guardrail.** One statement; SELECT/WITH only; no DML/DDL anywhere in the tree (including inside CTEs);
   only `dw` and `bi` tables; blocked functions (`pg_sleep`, `pg_read_file`, `dblink`, ...); LIMIT ≤ 500.
   Rejected queries return the reason to the LLM so it can fix them. Covered by 22 tests in `tests/test_sql_guard.py`.
2. **Read-only database role** (`hpa_reader`): SELECT on `dw` and `bi` only; no access to `staging` or `audit`;
   `default_transaction_read_only = on`; 15 s statement timeout.
3. **Read-only transaction per query:** `SET TRANSACTION READ ONLY` and `SET LOCAL statement_timeout`, which
   holds even if the assistant were pointed at an admin connection by mistake.

## Grounding rules (system prompt)
- Every number must come from a query result in the same conversation.
- Every definition or methodology statement must cite a retrieved passage.
- Suppressed values are NULL: exclude them from averages, use `NULLS LAST` when sorting descending, and say when
  data is missing. (This rule was added after testing found that sorting state averages descending put
  Maryland, which has no HRRP data, first.)

## Retrieval
- **Corpus:** the CMS Hospital Data Dictionary PDF (downloaded by `python -m hpa.download --docs`, split by page)
  plus five knowledge notes in `knowledge/` that summarize CMS program documentation, split by section. Each note
  names the CMS page it summarizes.
- **Default backend:** Chroma with its default sentence-embedding model (downloaded on first use).
  **Fallback:** BM25 keyword search, which needs no download and is used automatically if Chroma fails.
- Top 4 passages per search; each is labelled with a source ID that the answer cites.

## Known limitations
- The assistant sees only the latest CMS release; it cannot answer trend questions.
- State averages are unweighted means across hospitals, not official CMS state rates.
- Long multi-part questions can hit the 8-step limit.
- The LLM can still choose a reasonable but different definition (for example, counting hospital-condition pairs
  rather than hospitals). The evaluation reports these cases; showing the SQL lets users check.
