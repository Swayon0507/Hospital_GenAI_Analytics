# Assistant evaluation report — oracle

Run `20261129_090004_oracle` · data source **fixtures** · 40 questions

> This run used the oracle provider, which answers with the gold SQL. It verifies the harness itself; it is **not** a measure of the LLM assistant.

> The warehouse holds synthetic fixture data, so numbers are not real CMS results.

## Summary

| Metric | Value |
|---|---|
| Overall accuracy | **100.0%** (40/40) |
| Data-question accuracy (vs gold SQL) | 100.0% (32/32) |
| Definition-question accuracy | 100.0% (8/8) |
| Definition answers with ≥1 valid citation | 8/8 |
| Gold source retrieved (definitions) | 8/8 |
| Answers with invalid citations | 0 |
| Ungrounded numbers (total across answers) | 0 |
| Unsupported claims (LLM judge) | not run |
| Queries rejected or failed | 0 |
| Median seconds per question | 0.0 |

## Accuracy by category

| Category | Questions | Correct | Accuracy |
|---|---|---|---|
| aggregation | 6 | 6 | 100.0% |
| comparison | 6 | 6 | 100.0% |
| definition | 8 | 8 | 100.0% |
| lookup | 6 | 6 | 100.0% |
| multi_fact | 6 | 6 | 100.0% |
| ranking | 8 | 8 | 100.0% |

## Failures (0)

None.
