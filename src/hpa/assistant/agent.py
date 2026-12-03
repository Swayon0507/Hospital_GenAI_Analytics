"""The hospital analytics assistant: text-to-SQL agent with RAG.

Flow for one question:
  1. The LLM gets the schema (generated from the database) and two tools.
  2. run_sql: the query passes the SQL guardrail, then runs in a READ ONLY
     transaction with a timeout on the read-only connection.
  3. search_cms_docs: retrieves CMS documentation chunks, each labelled [S1], [S2]...
  4. The LLM writes the answer, citing [Sn] for every definition or explanation.
"""
from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field

import pandas as pd
from sqlalchemy import text

from .. import config, db
from . import schema_context
from .llm import Tool, get_provider
from .rag import Chunk, get_retriever
from .sql_guard import SQLGuardError, validate

MAX_STEPS = 8
ROWS_TO_MODEL = 50
PRE_RETRIEVE_K = 3

# Fix 3b: tool feedback when a query returns nothing useful
EMPTY_RESULT_NOTE = ("The query returned no rows, or only NULL values. Do not conclude that no data exists yet: "
                     "check that your filter values really occur (for example SELECT DISTINCT on the column), that "
                     "you used the right column (state_code vs state_name vs region), and that suppressed values "
                     "(NULL) are excluded.")
# Fix 3a: one push-back when the model answers with numbers or SQL without a successful query
NO_QUERY_NUDGE = ("Your answer contains numbers or SQL, but you have not run a successful query in this "
                  "conversation. Every number about hospitals must come from a run_sql result. If the question "
                  "needs data, call run_sql now. If it only asks what a measure means, repeat your answer unchanged.")


def needs_query_nudge(reply: str, ans: "Answer") -> bool:
    if any(q.ok for q in ans.queries):
        return False
    text = re.sub(r"\[S\d+\]", " ", reply or "")
    # digits that are part of measure names are not data: PSI 90, PSI_03, MORT_30_HF, H_STAR_RATING, 30-day
    text = re.sub(r"\b[A-Z][A-Z0-9]*[_ ]\d+(?:_[A-Z0-9_]+)?\b|\b\d+-day\b", " ", text)
    return bool(re.search(r"\d", text) or re.search(r"\bSELECT\b", text, re.I))

SYSTEM_PROMPT = """You are a hospital performance analyst. You answer questions from hospital \
administrators about US hospitals using a PostgreSQL warehouse built from public CMS data \
(readmissions, mortality and safety, patient experience, Medicare spending).

Rules:
1. Every number in your answer must come from a run_sql result in this conversation. Never estimate or recall numbers.
2. Prefer the flattened bi.* views; join dw.* tables only when a view does not have what you need. \
Always schema-qualify tables. Use the code values listed below exactly (e.g. condition_code 'HF').
3. CMS suppresses small values; they are NULL. Exclude NULLs from averages and say when many hospitals lack data. \
Rows with no data are sorted last automatically. \
Maryland hospitals are exempt from HRRP, so they have no readmission ratios.
4. When the question asks what a measure means, how it is calculated, or why it matters, call search_cms_docs \
and cite the sources you use as [S1], [S2] right after the sentence. Do not define a measure without a citation. \
Only cite sources returned to you.
5. If a query fails, read the error, fix the SQL and try again. If the data cannot answer the question, say so plainly.
6. Answer format: a direct answer in 1-3 sentences, then the key figures (a short list or table if helpful), \
then caveats (suppressed data, unweighted averages, measurement periods). Be concise. Do not show SQL; the app shows it.
7. Interpretation: an excess readmission ratio above 1 means more readmissions than expected; \
lower is better for readmissions, mortality, PSIs, complications; higher is better for HCAHPS and star ratings; \
MSPB below 1 means lower spending than the national median.

DATABASE SCHEMA
{schema}
"""

TOOLS = [
    Tool("run_sql", "Run one read-only PostgreSQL SELECT against the warehouse. Returns columns, up to 50 rows "
         "and the total row count, or an error message to fix.",
         {"type": "object", "properties": {
             "query": {"type": "string", "description": "A single SELECT (or WITH ... SELECT) statement."},
             "purpose": {"type": "string", "description": "One line on what this query is for."}},
          "required": ["query"]}),
    Tool("search_cms_docs", "Search CMS documentation for measure definitions, methodology and data caveats. "
         "Returns passages labelled with source IDs to cite.",
         {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}),
]


@dataclass
class QueryRun:
    sql: str
    executed_sql: str | None = None
    ok: bool = False
    error: str | None = None
    df: pd.DataFrame | None = None
    purpose: str | None = None


@dataclass
class Answer:
    question: str
    text: str = ""
    queries: list[QueryRun] = field(default_factory=list)
    sources: dict[str, Chunk] = field(default_factory=dict)  # "S1" -> chunk
    error: str | None = None
    steps: int = 0
    seconds: float = 0.0
    provider: str = ""

    @property
    def cited(self) -> list[str]:
        return sorted(set(re.findall(r"\[(S\d+)\]", self.text)), key=lambda s: int(s[1:]))

    @property
    def last_result(self) -> pd.DataFrame | None:
        ok = [q for q in self.queries if q.ok and q.df is not None]
        return ok[-1].df if ok else None

    @property
    def last_sql(self) -> str | None:
        ok = [q for q in self.queries if q.ok]
        return ok[-1].executed_sql if ok else None


class Assistant:
    def __init__(self, provider=None, db_url: str | None = None, retriever=None):
        self.provider = provider or get_provider()
        self.db_url = db_url or config.ASSISTANT_DATABASE_URL
        self.engine = db.engine(self.db_url)
        self.retriever = retriever or get_retriever()
        self.system = SYSTEM_PROMPT.format(schema=schema_context.cached(self.db_url))

    # ---------------------------------------------------------------- tools
    def run_sql(self, query: str, purpose: str | None = None) -> tuple[QueryRun, str]:
        run = QueryRun(sql=query, purpose=purpose)
        try:
            run.executed_sql = validate(query)
            with self.engine.connect() as conn:
                with conn.begin():
                    conn.execute(text("SET TRANSACTION READ ONLY"))
                    conn.execute(text("SET LOCAL statement_timeout = 15000"))
                    run.df = pd.read_sql(text(run.executed_sql), conn)
            run.ok = True
            df = run.df
            payload = {"columns": list(df.columns), "row_count": len(df),
                       "rows": json.loads(df.head(ROWS_TO_MODEL).to_json(orient="values", date_format="iso")),
                       "truncated": len(df) > ROWS_TO_MODEL}
            if df.empty or df.isna().all().all():
                payload["note"] = EMPTY_RESULT_NOTE
            return run, json.dumps(payload, default=str)
        except SQLGuardError as e:
            run.error = f"Rejected by guardrail: {e}"
        except Exception as e:  # database error: give the model the first line to fix
            run.error = f"Database error: {str(getattr(e, 'orig', e)).strip().splitlines()[0]}"
        return run, json.dumps({"error": run.error})

    def search_docs(self, query: str, answer: Answer) -> str:
        hits = self.retriever.search(query, k=4)
        by_chunk = {c.chunk_id: sid for sid, c in answer.sources.items()}
        out = []
        for c in hits:
            sid = by_chunk.get(c.chunk_id)
            if sid is None:
                sid = f"S{len(answer.sources) + 1}"
                answer.sources[sid] = c
                by_chunk[c.chunk_id] = sid
            out.append({"source_id": sid, "title": c.title, "section": c.section, "text": c.text})
        return json.dumps(out) if out else json.dumps({"result": "No matching documentation found."})

    def with_context(self, question: str, answer: Answer) -> str:
        """Always retrieve documentation for the question and attach it (PRE_RETRIEVE=1, the default).

        Small models often skip an optional search tool and answer definitions from memory,
        which leaves nothing to cite. Retrieving up front makes grounding independent of
        whether the model decides to search; the search tool stays available for follow-ups.
        """
        if config.env("PRE_RETRIEVE", "1") != "1":
            return question
        self.search_docs(question, answer)
        if not answer.sources:
            return question
        passages = "\n".join(f"[{sid}] {c.title} - {c.section}: {c.text[:700]}"
                             for sid, c in list(answer.sources.items())[:PRE_RETRIEVE_K])
        return (f"{question}\n\n---\nCMS documentation retrieved for this question. If your answer defines or "
                f"explains a measure, base it on these passages and cite them as [S1], [S2]. Ignore them if the "
                f"question only needs data.\n{passages}")

    # ---------------------------------------------------------------- loop
    def ask(self, question: str, history: list[dict] | None = None) -> Answer:
        t0 = time.time()
        ans = Answer(question=question, provider=getattr(self.provider, "name", "?"))
        state = self.provider.start(self.with_context(question, ans), history)
        nudged = False
        try:
            for step in range(1, MAX_STEPS + 1):
                ans.steps = step
                reply, calls = self.provider.step(self.system, state, TOOLS)
                if not calls:
                    if not nudged and step < MAX_STEPS and needs_query_nudge(reply, ans):
                        nudged = True
                        self.provider.add_user(state, NO_QUERY_NUDGE)
                        continue
                    ans.text = reply.strip()
                    break
                results = []
                for call in calls:
                    if call.name == "run_sql":
                        run, content = self.run_sql(call.args.get("query", ""), call.args.get("purpose"))
                        ans.queries.append(run)
                    elif call.name == "search_cms_docs":
                        content = self.search_docs(call.args.get("query", ""), ans)
                    else:
                        content = json.dumps({"error": f"Unknown tool {call.name}"})
                    results.append((call.id, content))
                self.provider.add_tool_results(state, results)
            else:
                ans.text = "I could not finish this answer within the step limit. Try a more specific question."
        except Exception as e:
            ans.error = f"{e.__class__.__name__}: {e}"
            ans.text = ans.text or "The assistant hit an error calling the language model. Check the API key and model name."
        ans.seconds = round(time.time() - t0, 2)
        return ans


def suggest_chart(df: pd.DataFrame | None) -> dict | None:
    """Pick a simple bar chart for a result with one label column and one numeric column."""
    if df is None or df.empty or len(df) > 60 or len(df.columns) < 2:
        return None
    numeric = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
    labels = [c for c in df.columns if c not in numeric]
    if not numeric or not labels or len(df) < 2:
        return None
    return {"type": "bar", "x": labels[0], "y": numeric[0]}
