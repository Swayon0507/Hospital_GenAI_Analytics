"""Builds the schema description the LLM sees.

It is generated from the live database: table and view names, column types,
and the COMMENTs written in sql/*.sql, plus the allowed values of the
low-cardinality code columns and the full measure list. Keeping it generated
means the prompt can never drift from the real schema.
"""
from __future__ import annotations

from functools import lru_cache

from sqlalchemy import text
from sqlalchemy.engine import Engine

CODE_COLUMNS = [
    ("dw.dim_condition", "condition_code"),
    ("dw.dim_hospital", "hospital_type"),
    ("dw.dim_hospital", "ownership_group"),
    ("dw.dim_state", "region"),
    ("dw.fact_outcome", "compared_to_national"),
    ("dw.dim_measure", "measure_family"),
]


def build(eng: Engine) -> str:
    out: list[str] = []
    with eng.connect() as c:
        rels = c.execute(text("""
            SELECT n.nspname, cl.relname, cl.relkind, obj_description(cl.oid) AS cmt
            FROM pg_class cl JOIN pg_namespace n ON n.oid = cl.relnamespace
            WHERE n.nspname IN ('bi', 'dw') AND cl.relkind IN ('r', 'v')
            ORDER BY n.nspname, cl.relkind DESC, cl.relname""")).all()
        for schema, rel, kind, cmt in rels:
            cols = c.execute(text("""
                SELECT a.attname, format_type(a.atttypid, a.atttypmod), col_description(a.attrelid, a.attnum)
                FROM pg_attribute a
                WHERE a.attrelid = (:q)::regclass AND a.attnum > 0 AND NOT a.attisdropped
                ORDER BY a.attnum"""), {"q": f"{schema}.{rel}"}).all()
            kind_s = "VIEW" if kind == "v" else "TABLE"
            out.append(f"\n{kind_s} {schema}.{rel}" + (f"  -- {cmt}" if cmt else ""))
            for name, typ, ccmt in cols:
                out.append(f"  {name} {typ}" + (f"  -- {ccmt}" if ccmt else ""))

        out.append("\nALLOWED VALUES OF CODE COLUMNS")
        for tbl, col in CODE_COLUMNS:
            vals = c.execute(text(f"SELECT DISTINCT {col} FROM {tbl} WHERE {col} IS NOT NULL ORDER BY 1")).scalars().all()
            out.append(f"  {tbl}.{col}: " + ", ".join(map(str, vals)))

        missing = c.execute(text("""SELECT measure_id FROM dw.fact_outcome GROUP BY 1
                                     HAVING count(*) FILTER (WHERE compared_to_national NOT IN ('Not Available')) = 0
                                     ORDER BY 1""")).scalars().all()
        if missing:
            out.append("\nDATA COVERAGE")
            out.append("  For these measures CMS published no national comparison, so compared_to_national is "
                       "'Not Available' for every hospital. Their score column IS available: answer with score, and do "
                       "NOT filter on compared_to_national for them (that removes every row). If asked whether a "
                       "hospital is better or worse than national on them, say the comparison is not published: "
                       + ", ".join(missing))

        out.append("\nMEASURES (dw.dim_measure: measure_id | family | condition | higher_is_better | name)")
        for row in c.execute(text("""SELECT measure_id, measure_family, coalesce(condition_code, '-'),
                                        higher_is_better, measure_name FROM dw.dim_measure ORDER BY 2, 1""")):
            out.append("  " + " | ".join(map(str, row)))
    return "\n".join(out)


@lru_cache
def cached(url: str) -> str:
    from .. import db

    return build(db.engine(url))
