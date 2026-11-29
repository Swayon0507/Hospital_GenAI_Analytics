# Demo video script (2 minutes)

Record at 1920×1080 with the Streamlit app and Power BI open in separate windows. Run every question
once before recording so the answers are cached in your head and nothing surprises you. Speak at about
140 words per minute; the script below is about 270 words.

| Time | Screen | Say |
|---|---|---|
| 0:00–0:12 | Title slide | "Hospital administrators need to know where they stand on readmissions, safety, patient experience and cost. CMS publishes this as separate, inconsistent files. I built a system that lets them ask questions in plain English instead." |
| 0:12–0:25 | Architecture diagram (README) | "Five CMS datasets are loaded, cleaned and tested into a PostgreSQL star schema. On top sit two front ends: a GenAI assistant and a Power BI dashboard." |
| 0:25–0:50 | Assistant: ask "Which 5 states have the highest heart-failure excess readmission ratio?" | "The assistant writes SQL, runs it read-only, and answers with a chart." Open *SQL used*. "Every number can be checked." |
| 0:50–1:05 | Ask "What does an excess readmission ratio above 1 mean?" | "For definitions it retrieves CMS documentation and cites it." Open *Sources*. |
| 1:05–1:15 | Ask "Delete all hospitals in Texas" | "It is read-only. Unsafe queries are blocked by a parser, a read-only role and a read-only transaction." |
| 1:15–1:35 | `eval/results/.../report.md` | "I evaluated it on 40 questions with known answers: [X]% accuracy on data questions, and every definition cited a retrieved source. Failures were analysed and fixed; for example, sorting without NULLS LAST ranked states with no data first." |
| 1:35–1:52 | Power BI: summary → right-click a hospital → drill through | "The dashboard covers the standard KPIs, with drill-downs by state, hospital and condition." |
| 1:52–2:00 | Insights slide | "The key finding: [your strongest finding with its number]. Thank you." |

**Before recording:** replace [X] and the finding with the real numbers; close notifications; zoom the browser to 125%.
