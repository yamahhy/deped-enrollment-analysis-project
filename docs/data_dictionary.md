# Data dictionary

Source: DepEd Machine-Ready Files, school-level enrollment, one row per school per school year
(six files, SY 2020-21 to SY 2025-26). After cleaning there are 362,023 rows and 101 columns in `data/processed/enrollment_clean.csv.gz`.
Unit of observation: one school in one school year. Key: `school_id` + `school_year`.

## A. Columns from the source files (definitions from DepEd's own README)

| Column | Type | Meaning | Notes |
|---|---|---|---|
| `school_id` | integer | 6-digit school identifier | Can change between years when schools merge or change offerings (a minority of cases) |
| `school_year` | text | Label such as `2020-21` | Added by `loader.py` from the file name |
| `school_name` | text | Official school name | Double-encoded characters (e.g. `NiÃ±o`) repaired |
| `region` | text | Administrative region as reported that year | Boundaries and names change over time (see `region_consistent`) |
| `division`, `province`, `municipality`, `barangay`, `street_address` | text | Location | |
| `school_district`, `legislative_district` | text | District names | |
| `sector` | text | `Public`, `Private`, `SUC/LUC`, `PSO` | 2025-26 spelling `SUCsLUCs` standardized to `SUC/LUC` |
| `school_management` | text | Management type | Labels harmonized (see section C) |
| `annex_status` | text | Standalone, Mother, Annex/Extension, Mobile | Labels harmonized |
| `offers_es`, `offers_jhs`, `offers_shs` | Yes/No | Whether the school offers that level | `True/False` (2020-25) and `Yes/No` (2025-26) both stored as `Yes/No` |
| `kinder_male`, `kinder_female` | count | Kindergarten students by sex | Blank when not reported |
| `g1_` ... `g10_` + `male`/`female` | count | Students in Grade 1 to Grade 10 by sex | |
| `esng_male`, `esng_female` | count | Elementary non-graded students | Included in the elementary total |
| `jhsng_male`, `jhsng_female` | count | Junior high non-graded students | Included in the JHS total |
| `g11_<strand>_male/female`, `g12_<strand>_male/female` | count | Senior high students by track/strand (ABM, Arts, GAS, HUMSS, Maritime, Sports, STEM, TVL, Unique) | Strands differ across years |
| `g11_sshs_acad_*`, `g11_sshs_techpro_*` | count | Strengthened SHS Academic / Technical-Professional tracks | Only in SY 2025-26 |
| `curricular_offering` | text | Source label "Modified Curricular Offering Classification" | Only in SY 2025-26; not documented in DepEd's README; kept as reported, not used in the analysis |

## B. Columns added by `src/clean.py`

| Column | Type | Rule |
|---|---|---|
| `kinder_male/female`, `elementary_male/female`, `jhs_male/female`, `shs_male/female` | count | Sum of that level's source columns. Elementary = G1-G6 + `esng`; JHS = G7-G10 + `jhsng`; SHS = all G11 and G12 columns. A blank inside a sum counts as 0 |
| `total_male`, `total_female` | count | Sum of the four levels |
| `total_enrollment` | count | `total_male` + `total_female`. **Missing** (not 0) if the school reported nothing |
| `no_enrollment_reported` | True/False | Every enrollment column of that row is blank |
| `is_active` | True/False | `total_enrollment` > 0 |
| `es_total`, `jhs_total`, `shs_total` | count | Level totals (kinder is counted in `es_total`) |
| `region_consistent` | text | `region` with three adjustments: Regions VI + VII + NIR combined as `Visayas (VI+VII+NIR)`; Sulu schools always `BARMM`; Cotabato City and Special Geographic Area schools always `BARMM` |
| `flag_extreme_sex_ratio` | True/False | 100+ students and fewer than 5% or more than 95% of one sex. Likely single-sex schools |
| `flag_big_jump` | True/False | Enrollment at least 3 times larger or smaller than the previous year, in a school with 300+ students in at least one of the two years. May be a merger, split, ID change or reporting error |

Thresholds are named constants at the top of `src/clean.py`.

## C. Cleaning decisions (all in `src/clean.py`, each with a test)
| Issue | Decision |
|---|---|
| 2025-26 file not UTF-8 | Read with latin-1 fallback |
| `SUCsLUCs` vs `SUC/LUC` | One label: `SUC/LUC` |
| `True/False` vs `Yes/No` | One label: `Yes/No` |
| `DepED Managed`, `DOST Managed`, `SUC Managed`, `Other GA Managed` | `DepEd`, `DOST`, `SUC`, `Other GA` |
| Annex labels (e.g. "School with no Annexes") | `Standalone School`, `Mother School`, `Annex/Extension School`, `Mobile School/Center` |
| `Local International School` -> `International School`; `SCHOOL ABROAD` -> `PSO` | Confirmed by tracing the same `school_id` across years |
| Zeros | Kept (valid values); never converted to missing |
| Blank enrollment | Not converted to 0 for a whole school |
| Outliers | Flagged, never deleted |

## D. Database (`db/enrollment.db`)
- `enrollment`: one row per school per year, key columns, location, sector, level totals, flags. Unique index on (`school_id`, `school_year`).
- `grade_enrollment`: totals per school year and grade (`Kinder`, `Grade 1` ... `Grade 12`, `Non-graded`) with `male`, `female`, `students`.
