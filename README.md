# Exploring School Enrollment Patterns in the Philippines Across School Years

MDS202 Final Project: DepEd school-level enrollment, SY 2020-21 to SY 2025-26.
One command rebuilds every table, figure and number in the report from the raw files.

> **Decision-maker and decision:** The DepEd central planning office, which must decide where to focus its limited planning attention (by region, sector and grade level) as recorded enrollment changes.

## Question

**Main question:** How has recorded DepEd enrollment changed from SY 2020-21 to SY 2025-26, and where did the change concentrate?

**Sub-questions:** (1) How does it differ by region? (2) By sector (public vs private)? (3) By grade level (and sex)?

**Extension:** data-quality monitoring (`src/quality.py`): a dated report that warns when coverage or missingness changes sharply.

## Quick start

**Python 3.10 to 3.13** (tested on 3.10 on Windows, 3.12 on Linux, and by peer auditors on 3.10 and 3.13). **Python 3.14 is not supported** because the pinned numpy 2.2.6 has no 3.14 release. From the project root:

```
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python run_all.py                 # about 1 minute
python -m pytest                  # all 39 tests should pass
```

`run_all.py` creates `data/processed/`, `db/`, `reports/figures/`, `reports/tables/` and `reports/quality/`.
These folders can be deleted at any time and are rebuilt from nothing. **Never delete `data/raw/`.**

## Raw data and snapshot

The dated raw snapshot analysed in this project is included in `data/raw/` (six files, `enrollment_2020-21.csv` ... `enrollment_2025-26.csv`), so the exact results can be reproduced. The files are only read, never edited.
The first run writes the manifest; later runs only check it.
**Snapshot date (final run): 2026-12-08.**

To download a fresh copy, use the official DepEd Machine-Ready Files portal, https://www.deped.gov.ph/machine-ready-files/ ,
and place the six enrollment files in `data/raw/` (sub-folders are fine; they are found automatically).
Review the portal's current terms of use and attribution requirements before publishing any derived data.

## How the pipeline works

```
acquire.fetch_all  ->  clean.clean + clean.validate  ->  quality.run  ->  database.build  ->  analyze.run  ->  figures.make_all
 read 6 CSVs           combine, totals, labels,          dated quality     SQLite            SQL queries       6 figures
 + manifest            flags; stop on any failure        report + warnings                   -> CSV tables
```

| File                              | Role                                                                                                         |
| --------------------------------- | ------------------------------------------------------------------------------------------------------------ |
| `src/loader.py`, `src/acquire.py` | Find and read the files (UTF-8, falling back to latin-1), write the manifest                                 |
| `src/clean.py`                    | Harmonize labels, stack the years, compute totals, add flags. `validate()` raises an error if any rule fails |
| `src/quality.py`                  | Extension: missingness, coverage and flag metrics, with warnings                                             |
| `src/database.py`                 | Builds `db/enrollment.db` (the unique index on `school_id` + `school_year` enforces the key)                 |
| `src/analyze.py`                  | The analysis as SQL queries; saves tables to `reports/tables/`                                               |
| `src/figures.py`                  | Six figures; each title states its finding and is computed from the data                                     |
| `tests/`                          | pytest tests for cleaning, validation, SQL tables, quality warnings, figures and the report                  |
| `scripts/scale_test.py`           | The 10x data test (`python scripts/scale_test.py --factor 10`, needs about 8 GB RAM; use `--factor 3` on smaller machines) |
| `scripts/build_report.py`         | Builds `reports/report.pdf` from the generated tables and figures                                            |
| `scripts/barmm_check.py`          | BARMM sensitivity check (see "Is the BARMM growth reliable?")                                                |
| `notebooks/`                      | The exploration behind the pipeline (inspection, integration, cleaning, EDA)                                 |

## Key results (recorded enrollment, see report for method and limits)

- **Overall:** total recorded enrollment rose from 26.2M (SY 2020-21) to a peak of 27.79M (SY 2022-23), then fell each year to 25.94M (SY 2025-26), about 6.7% below the peak.
  The same pattern holds for the 57,316 schools present in all six years (25.7M to 25.1M), so the decline is not only a change in which schools reported.
- **Region:** BARMM grew most (+11.9%) and Region I fell most (-9.5%) since SY 2020-21. Other large declines: Region VIII (-9.0%) and Region II (-7.2%).
  Regions VI, VII and NIR are combined (`region_consistent`) because they exchanged schools; combined they hold 15.1% of enrollment, and Region IV-A is the largest single region (14.7%).
- **Sector:** the public share fell from 86.60% to 85.13% and the private share rose from 12.87% to 14.49%.
  Active private schools fell from 12,849 to 11,833 while active public schools rose from 47,398 to 48,126, so private enrollment grew while private schools became fewer. The records do not say why.
- **Sex:** female students were 49.2% of recorded enrollment in SY 2020-21 and 49.1% in SY 2025-26 (highest in Senior High, 51.0%).
- **Grades (SY 2025-26):** Grade 7 is the largest regular grade (2.23M) and Grade 9 the smallest (1.67M). Following a cohort, Grade 4 in SY 2020-21 (1.85M) is Grade 9 in SY 2025-26 (1.67M). This is observed, not a forecast.

These describe the available records. They do not explain why enrollment changed.

## Is the BARMM growth reliable?

**Short answer:** BARMM is the fastest-growing region in every version of the check below. The geography adjustment does not create the growth. The size of the growth depends on how BARMM is defined, so it is reported with the caveats below.

### Why an adjustment was needed

DepEd's region labels are not stable across years:

- **Cotabato City and Special Geographic Area schools** (192 schools, 107,732 students in SY 2020-21) are listed under Region XII in 2020-21 and under BARMM from 2021-22.
- **Sulu schools** (480 schools, 159,636 students in SY 2025-26) are listed under BARMM until 2024-25 and under Region IX in 2025-26.

With the raw `region` label, schools move in and out of BARMM, so the change reflects the map as well as the students. The `region_consistent` column holds the geography constant: Sulu, Cotabato City and Special Geographic Area schools stay in BARMM in every year (see `src/clean.py`, `add_region_consistent`).

### How the growth changes with each definition (SY 2020-21 to SY 2025-26)

| Version                                                           | 2020-21 | 2025-26   | Change     |
| ----------------------------------------------------------------- | ------- | --------- | ---------- |
| 1. Raw region label (geography changes between years)             | 870,322 | 934,373   | +7.4%      |
| 2. `region_consistent` BARMM (the project's choice)               | 978,054 | 1,094,009 | **+11.9%** |
| 3. `region_consistent` BARMM, Sulu excluded                       | 829,884 | 934,373   | +12.6%     |
| 4. Sulu alone                                                     | 148,170 | 159,636   | +7.7%      |
| 5. `region_consistent` BARMM, same 2,865 schools in all six years | 968,756 | 1,047,747 | +8.2%      |

Reproduce with `python scripts/barmm_check.py` after `python run_all.py` (writes `reports/tables/barmm_sensitivity.csv`).

### How to read it

- **The adjustment does not inflate the result.** Excluding Sulu gives a higher figure (+12.6%), not a lower one. The raw labels give a lower figure (+7.4%), but that figure mixes different sets of schools in the first and last year, so it is not a fair comparison.
- **The ranking holds.** Among the same 2,865 schools, BARMM grows +8.2%; the next region, Region IV-A, grows +2.5%. Philippine Schools Overseas (PSO) shows a higher percentage, but it is not a geographic region, so the regional analysis excludes it.
- **Part of the +11.9% comes from new schools.** BARMM reports 2,913 schools in SY 2020-21 and 2,963 in SY 2025-26. Among schools present in all six years, growth is about +8.2%. Both figures are valid; they answer different questions (total recorded enrollment vs. growth in schools that stayed in the records).
- **Definition:** "BARMM" here keeps Sulu in every year so the comparison follows the same geography. It is not necessarily the current official boundary. In the SY 2025-26 file, Sulu schools are listed under Region IX.

**Wording used in the report:** BARMM grew +11.9% since SY 2020-21 (about +8.2% among schools present in all six years), keeping the same geography in every year.

## Limitations

- **Records, not causes.** Counts are as reported by schools. They show what changed, not why.
- **School IDs can change.** The same-schools check follows 57,316 IDs, so merged or renamed schools drop out.
- **SY 2025-26 is the weakest file.** About 49% of its enrollment cells are blank and 46 schools report nothing at all. Zeros appear to be written as blanks, so this needs confirming with DepEd.
- **Some choices are the analyst's.** The Visayas grouping and the BARMM adjustment are documented decisions. 361 big-jump and 266 unusual sex-ratio school-years are flagged and kept, not deleted.
- **Scope.** The sector analysis compares public and private schools, which together are about 99.5% of recorded enrollment. SUC/LUC and PSO schools are in the data but are not analysed separately.

## Recommendations for the planning office

Overall confidence: **medium**. The direction is consistent across checks, but the causes are unknown.

1. **Verify first (high confidence).** Reconcile the SY 2025-26 totals with other DepEd sources and confirm the 46 schools with blank records.
2. **Plan region by region (medium).** Start with Regions I, VIII and II (declines) and BARMM and IV-A (growth). One national rule would not fit every region.
3. **Investigate the private shift (low).** Private enrollment grew while the number of private schools fell. Check learner movement, closures, mergers and reclassification with other sources.
4. **Use grade sizes as a first aid (medium).** They give a rough view of the grades ahead. These are observed cohorts, not a forecast. Update them with each new file.
5. **Keep the quality report running (high).** It catches structural changes like SY 2025-26 on arrival.

## Data-quality notes

- The 2025-26 file has a different structure: new Strengthened SHS columns, a renamed sector label (`SUCsLUCs`), `Yes/No` instead of `True/False`, and a different encoding.
- Blank and zero are encoded differently across years (in 2025-26 about half the cells in the existing columns are blank, mostly strands a school does not offer).
  Blank counts as 0 inside a subtotal; a school with every column blank keeps a missing total (46 schools in 2025-26).
- Strand-level comparison across all six years is not valid, so the analysis uses grade-level and level totals.
- Unusual values are flagged, never deleted. See `reports/data_quality_report.csv` and `reports/quality/quality_report.md`.
- The pipeline passed a 10x scale test: 3.62M rows ran in 214 seconds with a 7.1 GB peak, and every total scaled exactly.
  `python scripts/scale_test.py --factor 10` peaked at 7.1 GB on the author's laptop and at 4.9 and 6.3 GB on two peer-audit machines (time 42 to 214 seconds).
  On a machine with 8 GB of RAM, close other programs or add swap space, because it can run out of memory. On a smaller machine, use `--factor 3` (about 35 seconds, 3 GB peak).

## Notes for developers

- **Pipeline order:** `acquire` -> `clean` -> `validate` -> `quality` -> `database` -> `analyze` -> `figures`. `validate` stops the run if any rule fails. Fix the data or the rule; do not skip the check.
- **Raw data is read-only.** `data/raw/` is never edited. `acquire.py` records file names, sizes and SHA-256 hashes in `snapshot_manifest.json`.
- **Adding a new school year:** put the file in `data/raw/` with the same name pattern (`enrollment_<SY>.csv`), then run `python run_all.py`. Check `src/loader.py` and `src/clean.py` first. The SY 2025-26 file needed renames (`SUCsLUCs`), `Yes/No` instead of `True/False`, a different encoding and new SHS columns, so expect similar changes.
- **Tunable settings** are at the top of `src/clean.py`: `BIG_JUMP_RATIO`, `BIG_JUMP_MIN_STUDENTS`, `SEX_RATIO_LIMIT`, `SEX_RATIO_MIN_STUDENTS`, and the Visayas and BARMM groupings.
- **Tests:** run `pytest` (39 tests: cleaning rules, validation, SQL tables, quality warnings, figures, report, headline counts on the real data). Add a test whenever you add or change a cleaning rule.
- **Scale check:** rerun `scripts/scale_test.py` after changes to `clean.py` or `database.py`.
- **Rebuilding the report:** run `python scripts/build_report.py` after `run_all.py`, so the report numbers match the generated tables.
- **Next improvements:** confirm how DepEd encodes zeros versus blanks in SY 2025-26; compare enrollment with other DepEd tables; if a dashboard is added, build it from `reports/tables/`, not from the raw files.

## Ethics, licence and privacy

The data is school-level aggregate counts (no individual students), so the results cannot identify any learner.
Regions are compared by percent change and share, so large regions do not dominate. Region labels are the source's, adjusted only through the
documented `region_consistent` column. Rows with unusual values are kept and flagged. The weakness of the SY 2025-26 file is reported openly, not hidden.
The raw snapshot is included for reproducibility; follow the DepEd portal's terms of use and attribution requirements before redistributing or publishing it.

## Reproducibility statement

- Rebuild from nothing: delete `data/processed`, `db` and `reports/figures` (never `data/raw`), then run `pip install -r requirements.txt`, `python run_all.py` and `pytest`.
- Raw data snapshot date: 2026-12-08 (see `data/raw/snapshot_manifest.json`).
- Package versions are pinned in `requirements.txt`. Use Python 3.10 to 3.13. On Python 3.14 with the pinned numpy 2.2.6, a peer auditor got 341 instead of 361 big-jump flags with no error; `run_all.py` now warns on 3.14 and `tests/test_real_data_counts.py` pins the counts. With numpy 2.3.5 on Python 3.14 the counts were correct (361 and 266), but numpy 2.3 needs Python 3.11 or later, so the pin stays at 2.2.6.

## More

- Column definitions: `docs/data_dictionary.md`
- How AI tools were used and checked: `docs/ai_use.md`
- Report for the decision-maker: `reports/report.pdf`