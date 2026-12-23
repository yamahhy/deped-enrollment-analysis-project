"""
clean.py - combine the six yearly DepEd files and clean the result.

This file turns notebooks 02 (integration) and 03 (cleaning) into functions.
Run order inside clean():

    harmonize_frames -> combine -> add_enrollment_totals -> add_region_consistent
    -> standardize_labels -> fix_school_names -> add_school_flags

Then validate() checks the result and RAISES an error if anything is wrong,
so run_all.py stops instead of producing wrong numbers.

Every rule that is a judgement call (a threshold, a mapping) is a named
constant at the top, so it is easy to explain and easy to change.
"""
import re

import numpy as np
import pandas as pd

# --------------------------------------------------------------------------
# Rules and thresholds
# --------------------------------------------------------------------------
KEY = ["school_id", "school_year"]          # one row per school per year

ALLOWED_SECTORS = {"Public", "Private", "SUC/LUC", "PSO"}

SECTOR_RENAMES = {"SUCsLUCs": "SUC/LUC"}    # 2025-26 spelling -> the 5-year spelling
COLUMN_RENAMES = {"Modified Curricular Offering Classification": "curricular_offering"}

# Grade groups. Non-graded columns (esng, jhsng) are INCLUDED so totals are not undercounted.
GRADE_GROUPS = {
    "kinder":     ("kinder_",),
    "elementary": ("g1_", "g2_", "g3_", "g4_", "g5_", "g6_", "esng_"),
    "jhs":        ("g7_", "g8_", "g9_", "g10_", "jhsng_"),
    "shs":        ("g11_", "g12_"),
}
# A raw enrollment column looks like kinder_male, g7_female, esng_male, g11_stem_male ...
ENROLL_COL_PATTERN = re.compile(r"^(kinder|g\d{1,2}|esng|jhsng)_(?:[a-z_]+_)?(male|female)$")

VISAYAS = ["Region VI", "Region VII", "NIR"]   # these three exchanged schools (NIR created 2024-25)
VISAYAS_LABEL = "Visayas (VI+VII+NIR)"
NEW_BARMM_DIVISIONS = ["Cotabato City", "Special Geographic Division"]

YES_NO = {"True": "Yes", "False": "No", "Yes": "Yes", "No": "No"}
MANAGEMENT_MAP = {"DepED Managed": "DepEd", "DOST Managed": "DOST",
                  "SUC Managed": "SUC", "Other GA Managed": "Other GA"}
ANNEX_MAP = {"School with no Annexes": "Standalone School",
             "Mother school": "Mother School",
             "Annex or Extension school(s)": "Annex/Extension School",
             "Mobile School(s)/Center(s)": "Mobile School/Center"}
# Confirmed in notebook 03 by tracing the SAME school_ids across years:
CONFIRMED_RENAMES = {"Local International School": "International School",
                     "SCHOOL ABROAD": "PSO"}

SEX_RATIO_MIN_STUDENTS = 100    # only judge the sex ratio of schools this big
SEX_RATIO_LIMIT = 0.05          # flag if <5% or >95% of one sex
BIG_JUMP_RATIO = 3              # flag a 3x rise or fall between consecutive years
BIG_JUMP_MIN_STUDENTS = 300     # ...in schools with at least this many students

MOJIBAKE_PATTERN = "Ã|Â"        # tell-tale signs of double-encoded text


class ValidationError(Exception):
    """Raised by validate() when the cleaned data breaks a rule."""


class IssueLog:
    """The 'logbook' from notebook 03: one row per problem found and what we did."""

    def __init__(self):
        """Start with an empty log."""
        self.rows = []

    def add(self, area, issue, rows_affected, action):
        """Record one problem: where it is, what it is, how many rows it affects, and what was done."""
        self.rows.append({"area": area, "issue": issue,
                          "rows_affected": int(rows_affected), "action": action})

    def to_frame(self):
        """The log as a DataFrame."""
        return pd.DataFrame(self.rows, columns=["area", "issue", "rows_affected", "action"])


# --------------------------------------------------------------------------
# Step helpers
# --------------------------------------------------------------------------
def enrollment_columns(df):
    """The RAW enrollment columns (male/female counts per grade or strand)."""
    return [c for c in df.columns if ENROLL_COL_PATTERN.match(c)]


def _cols_for(enroll_cols, prefixes, sex):
    """Enrollment columns for one sex whose names start with any of the given prefixes."""
    return [c for c in enroll_cols if c.endswith("_" + sex) and c.startswith(prefixes)]


def harmonize_frames(frames):
    """Fix label/column-name differences in each year BEFORE stacking the files.

    Works IN PLACE (no copy of each file) to keep memory low on big inputs.
    """
    for df in frames.values():
        df.rename(columns=COLUMN_RENAMES, inplace=True)
        df["sector"] = df["sector"].replace(SECTOR_RENAMES)
    return frames


def combine(frames):
    """Stack the yearly files (concat, not merge) and check no rows were lost."""
    expected = sum(len(df) for df in frames.values())
    combined = pd.concat(frames.values(), ignore_index=True)
    if len(combined) != expected:
        raise ValidationError(f"combine lost or added rows: {len(combined)} != {expected}")
    return combined


def check_grade_groups(enroll_cols):
    """Every enrollment column must belong to exactly one grade group."""
    grouped = [c for prefixes in GRADE_GROUPS.values() for sex in ("male", "female")
               for c in _cols_for(enroll_cols, prefixes, sex)]
    if sorted(grouped) != sorted(enroll_cols):
        missed = sorted(set(enroll_cols) - set(grouped))
        raise ValidationError(f"enrollment columns missed or double-counted: {missed}")


def add_enrollment_totals(df, issues=None):
    """Subtotals per level and total_enrollment.

    Blank in a subtotal = 0 (a school without SHS has blank SHS columns).
    But a school with ALL enrollment columns blank keeps total = NaN (not 0).
    """
    enroll_cols = enrollment_columns(df)
    check_grade_groups(enroll_cols)

    df["no_enrollment_reported"] = df[enroll_cols].isna().all(axis=1)

    for level, prefixes in GRADE_GROUPS.items():
        for sex in ("male", "female"):
            df[f"{level}_{sex}"] = df[_cols_for(enroll_cols, prefixes, sex)].sum(axis=1)

    levels = list(GRADE_GROUPS)
    df["total_male"] = df[[f"{lv}_male" for lv in levels]].sum(axis=1)
    df["total_female"] = df[[f"{lv}_female" for lv in levels]].sum(axis=1)
    df["total_enrollment"] = df["total_male"] + df["total_female"]

    none_reported = df["no_enrollment_reported"]
    df.loc[none_reported, ["total_male", "total_female", "total_enrollment"]] = np.nan
    if issues is not None:
        issues.add("Missing data", "Schools with ALL enrollment columns blank",
                   none_reported.sum(), "Kept; flag no_enrollment_reported; totals left as NaN")
    return df


def add_region_consistent(df, issues=None):
    """region_consistent: regions that can be compared across all six years.

    Rule 1: Regions VI + VII + NIR are combined (they exchanged schools).
    Rule 2: Sulu stays in BARMM in every year.
    Rule 3: Cotabato City + Special Geographic Area schools stay in BARMM in every year
            (they were listed under Region XII in 2020-21).
    """
    df["region_consistent"] = df["region"]
    df.loc[df["region"].isin(VISAYAS), "region_consistent"] = VISAYAS_LABEL
    df.loc[df["province"] == "SULU", "region_consistent"] = "BARMM"

    new_barmm_ids = set(df.loc[(df["school_year"] == "2021-22")
                               & df["division"].isin(NEW_BARMM_DIVISIONS), "school_id"])
    mask = df["school_id"].isin(new_barmm_ids) & (df["region_consistent"] == "Region XII")
    df.loc[mask, "region_consistent"] = "BARMM"
    if issues is not None:
        issues.add("Geography", "Cotabato City + Special Geographic Area schools were in "
                   "Region XII in 2020-21, BARMM from 2021-22", mask.sum(),
                   "Added to region_consistent = BARMM for all years")
    return df


def _strip(value):
    """Remove leading and trailing spaces from text; leave other values unchanged."""
    return value.strip() if isinstance(value, str) else value


def standardize_labels(df, issues=None):
    """One label per meaning: True/False -> Yes/No, 'DepED Managed' -> 'DepEd', etc."""
    for col in ["offers_es", "offers_jhs", "offers_shs"]:
        df[col] = df[col].astype(str).map(YES_NO)       # True/False and Yes/No -> Yes/No

    for col in df.select_dtypes(include=["object", "string"]).columns:
        df[col] = df[col].map(_strip)                    # invisible spaces

    df["school_management"] = df["school_management"].replace(MANAGEMENT_MAP)
    df["annex_status"] = df["annex_status"].replace(ANNEX_MAP)
    df["school_management"] = df["school_management"].replace(CONFIRMED_RENAMES)
    if issues is not None:
        issues.add("Categories", "Labels relabeled in 2025-26 (True/False vs Yes/No, 'DepED "
                   "Managed', PSO vs SCHOOL ABROAD, ...)", len(df),
                   "Mapped to one label each; renames confirmed by tracing school_ids")
        issues.add("Categories", "'Local Government' schools disappear after 2022-23",
                   0, "Real reclassification; kept as reported; noted as a limitation")
    return df


def fix_mojibake(text):
    """Repair text like 'NiÃ±o' -> 'Niño'. Leaves it alone if it cannot be repaired."""
    if not isinstance(text, str):
        return text
    try:
        return text.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return text


def fix_school_names(df, issues=None):
    """Repair double-encoded characters in school names and log how many were fixed."""
    bad = df["school_name"].str.contains(MOJIBAKE_PATTERN, na=False)
    df.loc[bad, "school_name"] = df.loc[bad, "school_name"].map(fix_mojibake)
    if issues is not None:
        issues.add("Text", "Double-encoded characters in school names (e.g. NiÃ±o)",
                   bad.sum(), "Repaired with latin-1 -> utf-8 round trip")
    return df


def add_school_flags(df, issues=None):
    """is_active plus level totals plus FLAGS (we flag unusual values, never delete)."""
    # A zero is a valid value, so zeros are kept; is_active just says "has students".
    df["is_active"] = df["total_enrollment"] > 0
    df["es_total"] = df["kinder_male"] + df["kinder_female"] + df["elementary_male"] + df["elementary_female"]
    df["jhs_total"] = df["jhs_male"] + df["jhs_female"]
    df["shs_total"] = df["shs_male"] + df["shs_female"]

    male_share = df["total_male"] / df["total_enrollment"]
    df["flag_extreme_sex_ratio"] = ((df["total_enrollment"] >= SEX_RATIO_MIN_STUDENTS)
                                    & ((male_share < SEX_RATIO_LIMIT) | (male_share > 1 - SEX_RATIO_LIMIT)))

    df["flag_big_jump"] = _big_jump_flags(df)

    if issues is not None:
        issues.add("Zeros", "Schools listed with total enrollment exactly 0",
                   (df["total_enrollment"] == 0).sum(), "Kept; added is_active = total_enrollment > 0")
        issues.add("Outliers", f"Schools with {SEX_RATIO_MIN_STUDENTS}+ students and "
                   f">{int((1 - SEX_RATIO_LIMIT) * 100)}% of one sex",
                   df["flag_extreme_sex_ratio"].sum(), "Flag only; likely single-sex schools")
        issues.add("Outliers", f"Enrollment changed {BIG_JUMP_RATIO}x or more between consecutive years",
                   df["flag_big_jump"].sum(),
                   "Flag only; may be mergers, splits, ID changes or reporting errors")
    return df


def _big_jump_flags(df):
    """True for school-years whose enrollment jumped by BIG_JUMP_RATIO vs the previous year."""
    wide = df.pivot_table(index="school_id", columns="school_year", values="total_enrollment")
    years = list(wide.columns)
    flagged = []
    for a, b in zip(years[:-1], years[1:]):
        pair = wide[[a, b]].dropna()
        pair = pair[(pair[a] >= BIG_JUMP_MIN_STUDENTS) | (pair[b] >= BIG_JUMP_MIN_STUDENTS)]
        ratio = (pair[b] + 1) / (pair[a] + 1)
        flagged += [(sid, b) for sid in pair.index[(ratio > BIG_JUMP_RATIO) | (ratio < 1 / BIG_JUMP_RATIO)]]
    if not flagged:
        return pd.Series(False, index=df.index)
    idx = pd.MultiIndex.from_tuples(flagged, names=KEY)
    return pd.Series(df.set_index(KEY).index.isin(idx), index=df.index)


def compress_text_columns(df, max_unique_share=0.5):
    """Store repeated text (region, sector, division ...) as 'category' to save memory.

    A category column keeps each distinct text once and stores a small code per row.
    Columns that are mostly unique (names, addresses) and the key columns stay as text.
    """
    keep_as_text = {"school_id", "school_year", "school_name"}
    for col in df.columns:
        if col in keep_as_text or pd.api.types.is_numeric_dtype(df[col]) or pd.api.types.is_bool_dtype(df[col]):
            continue
        if df[col].nunique(dropna=True) <= max_unique_share * len(df):
            df[col] = df[col].astype("category")
    return df


# --------------------------------------------------------------------------
# The two public functions
# --------------------------------------------------------------------------
def clean_with_report(frames):
    """Run every cleaning step and return (cleaned DataFrame, issue log as a DataFrame)."""

    if not frames:
        raise ValueError("clean() received no data")
    issues = IssueLog()

    df = combine(harmonize_frames(frames))
    frames.clear()                                  # free the per-year copies
    dup_keys = df.duplicated(KEY).sum()
    issues.add("Duplicates", "Duplicate school_id + school_year rows", dup_keys,
               "None expected; school_id + school_year is the key")

    df = add_enrollment_totals(df, issues)
    df = add_region_consistent(df, issues)
    df = standardize_labels(df, issues)
    df = fix_school_names(df, issues)
    df = add_school_flags(df, issues)
    df = compress_text_columns(df)
    return df, issues.to_frame()

def clean(frames):
    """Clean the six yearly files and return ONE analysis-ready DataFrame."""
    df, _ = clean_with_report(frames)
    return df

def validate(df):
    """Check the cleaned data. Raises ValidationError listing EVERY failed check."""
    problems = []

    def check(ok, message):
        """Record the message if the rule is not satisfied."""
        if not ok:
            problems.append(message)

    required = ["school_id", "school_year", "sector", "region_consistent", "total_enrollment",
                "total_male", "total_female", "no_enrollment_reported", "offers_es"]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValidationError(f"missing required columns: {missing}")

    check(len(df) > 0, "table is empty")
    check(not df.duplicated(KEY).any(), "duplicate school_id + school_year rows")
    check(df["school_year"].astype(str).str.fullmatch(r"\d{4}-\d{2}").all(),
          "school_year labels are not in the form 2020-21")
    check(set(df["sector"].dropna().unique()) <= ALLOWED_SECTORS,
          f"unexpected sector labels: {sorted(set(df['sector'].dropna().unique()) - ALLOWED_SECTORS)}")
    for col in ["offers_es", "offers_jhs", "offers_shs"]:
        if col in df.columns:
            check(set(df[col].dropna().unique()) <= {"Yes", "No"}, f"{col} is not Yes/No")

    enroll_cols = enrollment_columns(df)
    check(len(enroll_cols) > 0, "no enrollment columns found")
    check(not (df[enroll_cols].min().min() < 0), "negative enrollment found")

    ok = df["total_enrollment"].notna()
    check(((df.loc[ok, "total_male"] + df.loc[ok, "total_female"]) == df.loc[ok, "total_enrollment"]).all(),
          "total_male + total_female != total_enrollment")
    if {"es_total", "jhs_total", "shs_total"} <= set(df.columns):
        levels = df.loc[ok, "es_total"] + df.loc[ok, "jhs_total"] + df.loc[ok, "shs_total"]
        check((levels == df.loc[ok, "total_enrollment"]).all(),
              "elementary + JHS + SHS totals do not add up to total_enrollment")
    check(df.loc[df["no_enrollment_reported"], "total_enrollment"].isna().all(),
          "a school that reported nothing has a total (should be missing)")
    check(not df["school_name"].str.contains("Ã", na=False).any(), "damaged text left in school names")

    if problems:
        raise ValidationError("validation failed:\n - " + "\n - ".join(problems))
    return True
