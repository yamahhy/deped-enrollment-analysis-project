# AI-use note

## Tools

Claude (Anthropic) in the claude.ai chat interface. No other AI tools.

## What I did myself

- Chose the topic, the DepEd data, the main question and the sub-questions, and wrote the approved proposal.
- Decided where to focus and what to explore. I chose to look at change by region, sector, grade and sex, and I chose which six figures to keep.
- Made the analytical decisions and wrote the reasons for each:
  - Grouping Regions VI, VII and NIR into one combined group (`region_consistent`), because schools moved between them over the years and NIR was newly created in 2024-25.
  - Keeping Sulu and the Cotabato City and Special Geographic Area schools in BARMM for all years, so the regional comparison follows the same schools and geography.
  - Counting a blank as 0 inside a subtotal, but keeping a missing total for schools that left every column blank.
  - Keeping zeros, and flagging unusual values instead of deleting them.
  - Using school-level counts (not individual students) and comparing regions by percent change and share.
  - Using public and private schools for the sector analysis, because together they cover almost all recorded enrollment.
- Chose the decision-maker (DepEd central planning office), the extension (data-quality monitoring), and the recommendations and confidence levels.
- Decided to report the weakness of the SY 2025-26 file openly (about 49% blank cells, 46 schools with no data) and to ask DepEd to confirm it.
- Inspected, integrated, cleaned and explored the six files in notebooks 01-04.
- Ran the pipeline, the tests and the 10x scale test on my own laptop.
- Presented the findings in class.

## What AI helped with

| Task                  | How AI was used                                                                                                                                                                                          |
| --------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Planning              | A day-by-day plan and a list of rubric points to protect                                                                                                                                                 |
| Structure             | Turning my notebooks into the `src/` modules and `run_all.py`                                                                                                                                            |
| Code                  | Drafting code for decisions I had already made. AI did not choose the questions, the groupings, or the focus.                                                                                            |
| Tests                 | Drafting pytest tests and validation rules                                                                                                                                                               |
| SQL and figures       | Drafting `database.py`, `analyze.py`, `figures.py` and `quality.py`                                                                                                                                      |
| Performance           | The 10x scale test script and memory changes (`category` dtype, releasing frames)                                                                                                                        |
| BARMM check           | After my instructor questioned the BARMM growth, AI helped me write `scripts/barmm_check.py` to compare the growth under different definitions (raw labels, adjusted, Sulu excluded, same schools only)  |
| Documentation         | First drafts of the README, data dictionary and report wording, which I then edited                                                                                                                      |
| Pre-submission review | AI checked my project folder against the guide's submission checklist and rubric and listed what was missing. This was a practice review, not a peer audit. |
| Peer-audit response   | Before the peer audits, AI ran a practice reproducibility audit of my project. After I received two peer audits (F. Nunez, 22 Dec 2026; M. A. Soliva, 23 Dec 2026), AI helped me sort the findings, reproduce the Python 3.14 / numpy flag-count difference, draft the fixes, and draft my author response. I reviewed each change and reran the pipeline and tests. |
| Reflection            | I wrote my answers in my own words. AI helped me organize them, expand three answers (2, 5 and 6), and draft a placeholder answer for question 3. I checked that every statement is true for my project. |

## How I checked the AI output

- Ran `python run_all.py` and `pytest` (39 tests passing after the peer-audit fixes; 36 before) from a fresh state, and rebuilt the report from the generated tables.
- Compared the pipeline's results with my notebook results: 362,023 rows, 101 columns, same yearly totals.
- Compared the SQL tables with a separate pandas calculation (trend, same-school set, regions, sector shares).
- Broke a cleaning rule on purpose to confirm a test fails.
- Ran the 10x test: 3,620,230 rows, 214 s, peak 7.1 GB, totals exactly 10x.
- Checked that every figure title matches what its chart shows.
- Checked the BARMM numbers by running `scripts/barmm_check.py` and comparing its output with the table in the README.
- Checked that the numbers in the README, report and slides agree with `reports/tables/`.
- After the peer audits: reran `python run_all.py`, `python scripts/build_report.py` and `pytest`; checked that Python 3.14 with numpy 2.3.5 gives the report's flag counts (361 and 266); and could not build numpy 2.2.6 on Python 3.14 to reproduce the auditor's 341 myself.

## What I can explain

I can explain what each function in `src/` does and why, and change a threshold or filter and rerun it.

## Limits and responsibility

AI output can be wrong or overconfident, so I did not accept anything without running or checking it. Sometimes I changed AI-drafted code or wording not because it was wrong, but to make it clearer or to match my goal. I am responsible for the accuracy, functionality and explanation of all submitted work.
