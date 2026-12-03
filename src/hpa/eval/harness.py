"""Evaluation harness for the assistant.

    python -m hpa.eval.harness                      # real LLM (LLM_PROVIDER)
    python -m hpa.eval.harness --provider oracle    # harness self-check: gold SQL as the "assistant"
    python -m hpa.eval.harness --only q01,q33 --judge

Metrics per question
  correct            data questions: assistant result matches the gold SQL result
                     definition questions: all keyword groups present + a valid citation
  citations_valid    every [Sn] in the answer refers to a passage that was actually retrieved
  ungrounded_numbers numbers in the answer that appear in no query result, cited passage or the question
  retrieval_hit      definition questions: a gold source was among the retrieved passages
  judge_unsupported  (--judge) claims an LLM judge finds unsupported by the cited passages

Outputs: eval/results/<run>/results.csv, results.json and report.md
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import re
import sys
from dataclasses import asdict, dataclass, field
from decimal import Decimal

import pandas as pd
import yaml
from sqlalchemy import text

from .. import config, db

NUM_RE = re.compile(r"(?<![\w\[])-?\d[\d,]*(?:\.\d+)?%?")


# ---------------------------------------------------------------- comparison helpers
def _num(v):
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return None
    if isinstance(v, (int, float, Decimal)) and not isinstance(v, bool):
        return float(v)
    try:
        return float(str(v).replace(",", "").rstrip("%"))
    except ValueError:
        return None


def close(a: float, b: float) -> bool:
    """Equal within display rounding: 1% relative or 0.006 absolute (e.g. 3.0 vs 3.00, 1.0214 vs 1.02)."""
    return abs(a - b) <= max(0.01 * abs(b), 0.006)


def _norm_text(v) -> str:
    return re.sub(r"\s+", " ", str(v).strip().lower())


def all_numbers(df: pd.DataFrame | None) -> list[float]:
    if df is None:
        return []
    out = []
    for v in df.to_numpy().ravel():
        n = _num(v)
        if n is not None:
            out.append(n)
    return out


def compare(gold: pd.DataFrame, pred: pd.DataFrame | None, match: str, key_columns: list[str] | None) -> tuple[bool, str]:
    if pred is None or pred.empty:
        return (gold.empty, "assistant returned no result" if not gold.empty else "both empty")
    if gold.empty:
        return False, "gold result is empty but assistant returned rows"

    if match == "scalar":
        g = gold.iloc[0, 0]
        gn = _num(g)
        if gn is None:
            ok = any(_norm_text(v) == _norm_text(g) for v in pred.to_numpy().ravel())
        else:
            # scalar answers are small; also accept a percentage written as a fraction or vice versa
            ok = any(close(p, gn) or close(p * 100, gn) or close(p, gn * 100) for p in all_numbers(pred.head(20)))
        return ok, f"gold={g}"

    if match in ("set", "ordered"):
        keys = key_columns or [gold.columns[0]]
        for k in keys:
            gvals = [_norm_text(v) for v in gold[k]]
            for col in pred.columns:
                pvals = [_norm_text(v) for v in pred[col]]
                if match == "set" and set(pvals) == set(gvals):
                    return True, f"matched {k} on assistant column {col}"
                if match == "ordered" and pvals[: len(gvals)] == gvals and len(pvals) == len(gvals):
                    return True, f"matched {k} in order on assistant column {col}"
        return False, f"gold {keys[0]}={list(gold[keys[0]])}"

    if match == "values":
        pnums = all_numbers(pred)
        gnums = [n for n in (_num(v) for v in gold.select_dtypes(include="number").to_numpy().ravel()) if n is not None]
        # ignore small integer grouping keys such as star rating 1 / 5
        gnums = [n for n in gnums if not (float(n).is_integer() and abs(n) <= 5)] or gnums
        missing = [g for g in gnums if not any(close(p, g) for p in pnums)]
        return not missing, ("all gold values found" if not missing else f"missing gold values {missing}")
    raise ValueError(f"unknown match type {match}")


def numbers_in(text_: str) -> list[str]:
    cleaned = re.sub(r"\[S\d+\]", " ", text_ or "")
    return NUM_RE.findall(cleaned)


def ungrounded_numbers(answer_text: str, question: str, dfs: list[pd.DataFrame], passages: list[str]) -> list[str]:
    pool = [n for d in dfs for n in all_numbers(d)]
    ref_text = question + " " + " ".join(passages)
    bad = []
    for tok in numbers_in(answer_text):
        n = _num(tok)
        if n is None:
            continue
        if float(n).is_integer() and 0 <= n <= 10:   # structural numbers: "top 5", "1-5 stars"
            continue
        if 1990 <= n <= 2035 and float(n).is_integer():  # years
            continue
        if tok.rstrip("%") in ref_text:
            continue
        if any(close(p, n) or close(p * 100, n) for p in pool):
            continue
        bad.append(tok)
    return bad


def keywords_present(answer_text: str, groups: list[str]) -> tuple[bool, list[str]]:
    low = (answer_text or "").lower()
    missing = [g for g in groups if not any(alt.lower() in low for alt in g.split("|"))]
    return not missing, missing


# ---------------------------------------------------------------- oracle provider (harness self-check)
def oracle_provider(questions: list[dict]):
    """Plays a perfect assistant: runs the gold SQL, or quotes the top retrieved passage.
    It checks that the harness scores a correct assistant as correct; it says nothing about the LLM."""
    from ..assistant.llm import ScriptedProvider

    by_q = {q["question"]: q for q in questions}

    def script(question):
        q = by_q.get(question) or by_q[question.split("\n\n---\n")[0]]  # strip attached documentation
        if q.get("gold_sql"):
            return [[("run_sql", {"query": q["gold_sql"]})], "Here is the result from the warehouse."]
        return [[("search_cms_docs", {"query": question})], "__QUOTE_TOP_SOURCE__"]

    return ScriptedProvider(script, name="oracle")


# ---------------------------------------------------------------- judge (optional)
JUDGE_PROMPT = """You check whether an answer is supported by its sources.
List each factual claim in the ANSWER about definitions, methods or rules (ignore numbers from data queries).
For each claim say SUPPORTED if the cited SOURCES state it, otherwise UNSUPPORTED.
Reply with JSON only: {{"claims": [{{"claim": "...", "verdict": "SUPPORTED|UNSUPPORTED"}}]}}

SOURCES:
{sources}

ANSWER:
{answer}"""


def judge(provider, answer_text: str, sources: dict) -> int | None:
    if not sources:
        return None
    src = "\n\n".join(f"[{sid}] {c.title} - {c.section}: {c.text}" for sid, c in sources.items())
    state = provider.start(JUDGE_PROMPT.format(sources=src, answer=answer_text))
    reply, _ = provider.step("You are a careful fact checker. Reply with JSON only.", state, [])
    try:
        data = json.loads(reply[reply.find("{"): reply.rfind("}") + 1])
        return sum(1 for c in data.get("claims", []) if c.get("verdict", "").upper() == "UNSUPPORTED")
    except Exception:
        return None


# ---------------------------------------------------------------- runner
@dataclass
class QResult:
    id: str
    category: str
    question: str
    correct: bool
    detail: str
    answer: str
    assistant_sql: str | None
    gold_sql: str | None
    queries_run: int
    query_errors: int
    failed_queries: list[str] = field(default_factory=list)
    citations: list[str] = field(default_factory=list)
    citations_valid: bool = True
    ungrounded_numbers: list[str] = field(default_factory=list)
    retrieval_hit: bool | None = None
    judge_unsupported: int | None = None
    seconds: float = 0.0
    error: str | None = None


def load_questions() -> list[dict]:
    with open(config.EVAL_DIR / "questions.yaml") as f:
        return yaml.safe_load(f)["questions"]


def evaluate(assistant, questions: list[dict], use_judge: bool = False, judge_provider=None) -> list[QResult]:
    gold_engine = db.engine(config.DATABASE_URL)
    results = []
    for q in questions:
        ans = assistant.ask(q["question"])
        if ans.text == "__QUOTE_TOP_SOURCE__":  # oracle definition answers
            top = [s for s in ("S1", "S2") if s in ans.sources]
            ans.text = " ".join(f"{ans.sources[s].text} [{s}]" for s in top) or "No source found."
        dfs = [r.df for r in ans.queries if r.ok and r.df is not None]
        cited = ans.cited
        valid = all(c in ans.sources for c in cited)
        passages = [ans.sources[c].text for c in cited if c in ans.sources]
        res = QResult(
            id=q["id"], category=q["category"], question=q["question"], correct=False, detail="",
            answer=ans.text, assistant_sql=ans.last_sql, gold_sql=q.get("gold_sql"),
            queries_run=len(ans.queries), query_errors=sum(1 for r in ans.queries if not r.ok),
            failed_queries=[f"{r.error}\n{r.sql}" for r in ans.queries if not r.ok],
            citations=cited, citations_valid=valid,
            ungrounded_numbers=ungrounded_numbers(ans.text, q["question"], dfs, passages),
            seconds=ans.seconds, error=ans.error,
        )
        if q.get("gold_sql"):
            with gold_engine.connect() as c:
                gold = pd.read_sql(text(q["gold_sql"]), c)
            res.correct, res.detail = compare(gold, ans.last_result, q.get("match", "scalar"), q.get("key_columns"))
        else:
            kw_ok, missing = keywords_present(ans.text, q.get("keywords", []))
            retrieved = {c.chunk_id for c in ans.sources.values()}
            res.retrieval_hit = bool(retrieved & set(q.get("gold_sources", [])))
            res.correct = kw_ok and bool(cited) and valid
            res.detail = "; ".join(filter(None, [
                f"missing keywords {missing}" if missing else "",
                "no citation" if not cited else "", "invalid citation" if not valid else "",
                "gold source not retrieved" if not res.retrieval_hit else ""])) or "ok"
        if use_judge and judge_provider is not None:
            res.judge_unsupported = judge(judge_provider, ans.text, {c: ans.sources[c] for c in cited if c in ans.sources})
        mark = "PASS" if res.correct else "FAIL"
        print(f"  {q['id']} [{q['category']:<11}] {mark}  {res.detail[:90]}")
        results.append(res)
    return results


def write_outputs(results: list[QResult], provider_name: str, run_dir=None) -> str:
    run = dt.datetime.now().strftime("%Y%m%d_%H%M%S") + f"_{provider_name}"
    out = run_dir or (config.EVAL_DIR / "results" / run)
    out.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame([asdict(r) for r in results])
    df.to_csv(out / "results.csv", index=False)
    (out / "results.json").write_text(json.dumps([asdict(r) for r in results], indent=2, default=str))

    n = len(df)
    data = df[df.gold_sql.notna()]
    defs = df[df.gold_sql.isna()]
    src = config.env("HPA_DATA_SOURCE", config.DATA_SOURCE)
    by_cat = df.groupby("category").agg(questions=("id", "count"), correct=("correct", "sum"))
    by_cat["accuracy"] = (100 * by_cat.correct / by_cat.questions).round(1)
    judged = df.judge_unsupported.dropna()
    lines = [
        f"# Assistant evaluation report — {provider_name}", "",
        f"Run `{run}` · data source **{src}** · {n} questions", "",
    ]
    if provider_name in ("oracle", "scripted"):
        lines += ["> This run used the oracle provider, which answers with the gold SQL. It verifies the harness "
                  "itself; it is **not** a measure of the LLM assistant.", ""]
    if src == "fixtures":
        lines += ["> The warehouse holds synthetic fixture data, so numbers are not real CMS results.", ""]
    lines += [
        "## Summary", "",
        "| Metric | Value |", "|---|---|",
        f"| Overall accuracy | **{df.correct.mean() * 100:.1f}%** ({int(df.correct.sum())}/{n}) |",
        f"| Data-question accuracy (vs gold SQL) | {data.correct.mean() * 100:.1f}% ({int(data.correct.sum())}/{len(data)}) |",
        f"| Definition-question accuracy | {defs.correct.mean() * 100:.1f}% ({int(defs.correct.sum())}/{len(defs)}) |",
        f"| Definition answers with ≥1 valid citation | {int(((defs.citations.str.len() > 0) & defs.citations_valid).sum())}/{len(defs)} |",
        f"| Gold source retrieved (definitions) | {int(defs.retrieval_hit.fillna(False).sum())}/{len(defs)} |",
        f"| Answers with invalid citations | {int((~df.citations_valid).sum())} |",
        f"| Ungrounded numbers (total across answers) | {int(df.ungrounded_numbers.str.len().sum())} |",
        f"| Unsupported claims (LLM judge) | {int(judged.sum()) if len(judged) else 'not run'} |",
        f"| Queries rejected or failed | {int(df.query_errors.sum())} |",
        f"| Median seconds per question | {df.seconds.median():.1f} |", "",
        "## Accuracy by category", "", "| Category | Questions | Correct | Accuracy |", "|---|---|---|---|",
    ]
    for cat, r in by_cat.iterrows():
        lines.append(f"| {cat} | {int(r.questions)} | {int(r.correct)} | {r.accuracy}% |")
    fails = df[~df.correct]
    lines += ["", f"## Failures ({len(fails)})", ""]
    if fails.empty:
        lines.append("None.")
    for _, r in fails.iterrows():
        lines += [f"### {r.id} — {r.question}", f"- Category: {r.category}", f"- Why it failed: {r.detail}"]
        if r.assistant_sql:
            lines += ["- Assistant SQL (last successful):", "```sql", str(r.assistant_sql), "```"]
        if r.queries_run == 0:
            lines += ["- The assistant ran no SQL query."]
        for fq in list(r.failed_queries)[:3]:
            err, _, sql = str(fq).partition("\n")
            lines += [f"- Failed query: {err}", "```sql", sql, "```"]
        if isinstance(r.gold_sql, str):
            lines += ["- Gold SQL:", "```sql", r.gold_sql.strip(), "```"]
        lines += [f"- Answer: {str(r.answer)[:600]}", "- Diagnosis and fix: _fill in_", ""]
    (out / "report.md").write_text("\n".join(lines) + "\n")
    return str(out / "report.md")


def main(argv=None) -> int:
    from ..assistant.agent import Assistant

    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--provider", help="anthropic | openai | oracle (default: LLM_PROVIDER)")
    p.add_argument("--only", help="comma-separated question IDs")
    p.add_argument("--judge", action="store_true", help="also run the LLM grounding judge")
    args = p.parse_args(argv)

    questions = load_questions()
    if args.only:
        keep = set(args.only.split(","))
        questions = [q for q in questions if q["id"] in keep]
    if args.provider == "oracle":
        provider = oracle_provider(load_questions())
    else:
        from ..assistant.llm import get_provider

        provider = get_provider(args.provider)
    assistant = Assistant(provider=provider)
    judge_provider = None
    if args.judge:
        from ..assistant.llm import get_provider

        judge_provider = get_provider(None if args.provider == "oracle" else args.provider)
    print(f"Evaluating {len(questions)} questions with provider {provider.name} ...")
    results = evaluate(assistant, questions, args.judge, judge_provider)
    path = write_outputs(results, provider.name)
    acc = sum(r.correct for r in results) / len(results) * 100
    print(f"Accuracy {acc:.1f}% -> {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
