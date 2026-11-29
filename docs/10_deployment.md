# Deploying the assistant (live demo link)

The Streamlit app needs two things online: a PostgreSQL database with the warehouse, and the app itself.

## 1. Hosted database
Use a hosted PostgreSQL service with a free tier (for example Neon or Supabase; check their current limits).
The warehouse is small, well under 100 MB.

```bash
# Build locally, then copy the dw, bi and audit schemas to the hosted database
pg_dump "$LOCAL_URL" --schema=dw --schema=bi --schema=audit --no-owner -f warehouse.sql
psql "$HOSTED_URL" -f warehouse.sql
# Create the read-only role there (a long random password)
DATABASE_URL="$HOSTED_URL_SQLALCHEMY" python -m hpa.pipeline reader --password "<random>"
```
Staging is not needed online. Some hosted services restrict `ALTER ROLE ... SET`; if so, the assistant's
per-query `SET TRANSACTION READ ONLY` and the parser guardrail still apply.

## 2. Hugging Face Spaces
1. Create a Space with the **Docker** SDK.
2. Push this repository to it (it includes the `Dockerfile`).
3. Under **Settings > Variables and secrets** add as *secrets*: `ASSISTANT_DATABASE_URL` (the read-only user),
   `DATABASE_URL` (the same read-only URL is fine for the app), `ANTHROPIC_API_KEY` (or the OpenAI key and `LLM_PROVIDER=openai`).
   Add as a *variable*: `RAG_BACKEND=bm25`, which avoids downloading an embedding model on every cold start.
4. The Space builds and serves the app on port 7860.

## 3. Protect your API budget
A public link lets anyone spend your API credit. Do at least one of:
- set a monthly spending limit in the LLM provider's console;
- make the Space private and share it with the advisor and the committee only;
- pause the Space after grading.

Never commit `.env` or keys; `.gitignore` excludes `.env`.
