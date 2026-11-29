# Assistant evaluation plan

## Question
How often does the assistant give a correct answer, and are its explanations grounded in the sources it cites?

## Test set (`eval/questions.yaml`)
40 questions written from the business questions in the requirements document.

| Category | Count | What it tests |
|---|---|---|
| lookup | 6 | Counts and filters on one table |
| aggregation | 6 | Averages, medians, sums, percentages |
| ranking | 8 | Top-k with correct sort direction and NULL handling |
| comparison | 6 | Group comparisons (ownership, star rating, hospital type) |
| multi_fact | 6 | Joins across two fact tables (spending × readmissions, safety × stars) |
| definition | 8 | Measure definitions and methodology, answered from CMS documents with citations |

Every data question has a **gold SQL** query written and checked by hand. Gold answers are computed live from the
same warehouse, so the test set stays valid when the CMS data is refreshed.

## Scoring

**Data questions (32).** The harness compares the result of the assistant's final successful query with the gold result:

| Match type | Correct when |
|---|---|
| scalar | The gold value appears in the assistant's result (within display rounding: 1% or 0.006) |
| set | A gold key column (e.g. `ccn` or `hospital_name`) has the same set of values as some assistant column |
| ordered | As set, and in the same order |
| values | Every numeric value in the gold result appears in the assistant's result |

Comparing result sets, not SQL text, accepts any correct query, whatever its style.

**Definition questions (8).** Correct when every required keyword group is in the answer, at least one [Sn]
citation is present, and every citation refers to a passage that was actually retrieved.

**Grounding metrics (all 40 questions).**
- *Invalid citations:* [Sn] that refer to nothing retrieved.
- *Ungrounded numbers:* numbers in the answer that appear in no query result, cited passage or the question
  (a hallucination detector; small structural numbers and years are ignored).
- *Retrieval hit rate:* the share of definition questions where a gold passage was retrieved.
- *Unsupported claims (optional, `--judge`):* an LLM judge lists each definitional claim and marks it supported
  or unsupported by the cited passages. This is reported separately because LLM judges are themselves imperfect;
  spot-check 10 of its verdicts by hand and report the agreement.

## Validating the harness itself
Before measuring the LLM, the harness must be shown to score correctly:
- `--provider oracle` replays the gold SQL as the "assistant". It must score 40/40 (it does).
- `tests/test_eval_harness.py` checks that a wrong filter, the NULL-ordering bug, an invented number, a fake
  citation and an uncited definition are all scored as failures.

## Procedure
1. Load real CMS data and pass all data-quality checks.
2. `python -m hpa.eval.harness` (uses `LLM_PROVIDER`). Run it 3 times, since LLM output varies even at
   temperature 0; report the mean and range of accuracy.
3. Optionally `--judge` on one run.
4. For every failure, fill in "Diagnosis and fix" in `report.md`. Group failures into: wrong table/column, wrong
   filter value, aggregation definition, NULL handling, sort direction, retrieval miss, citation missing.
5. Make **one** change per failure class (prompt rule, view, column comment, knowledge note), then re-run and
   report before/after accuracy. Do not edit the test set to fit the assistant.
6. Run a second provider (e.g. OpenAI) if budget allows, for a comparison table.

## Reporting
Final report section: summary table (from `report.md`), accuracy by category, the before/after table for fixes,
and 3 worked failure examples (question, wrong SQL, cause, fix).

## Threats to validity
- The author wrote both the questions and the schema, so phrasing may favour the schema. Mitigation: ask a
  classmate to write 10 extra questions blind and report them separately.
- Some questions allow more than one reasonable reading (hospitals vs hospital-condition pairs). Gold SQL picks
  one; disagreements are reviewed by hand and reported, not silently counted as wrong or right.
- 40 questions give a wide confidence interval (±13 points at 80% accuracy). State this.
