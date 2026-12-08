"""
database.py - build a SQLite database from the clean table, entirely by code.

Two tables:
  enrollment        one row per school per year (the analysis columns only)
  grade_enrollment  totals per school year x grade (small, built from the raw grade columns)

The unique index on (school_id, school_year) makes the DATABASE enforce the same
key that validate() checks in pandas.
"""
import re
import sqlite3
from pathlib import Path

import pandas as pd

from src.clean import KEY, ValidationError, enrollment_columns

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "db" / "enrollment.db"

ENROLLMENT_COLUMNS = [
    "school_id", "school_year", "school_name", "region", "region_consistent", "division",
    "province", "sector", "school_management", "offers_es", "offers_jhs", "offers_shs",
    "no_enrollment_reported", "is_active", "flag_extreme_sex_ratio", "flag_big_jump",
    "kinder_male", "kinder_female", "elementary_male", "elementary_female",
    "jhs_male", "jhs_female", "shs_male", "shs_female",
    "total_male", "total_female", "total_enrollment",
]


def grade_groups(df):
    """{'Kinder': ['kinder'], 'Grade 1': ['g1'], ..., 'Grade 11': [all g11 strands], 'Non-graded': [...]}"""
    base = sorted({re.sub(r"_(male|female)$", "", c) for c in enrollment_columns(df)})
    groups = {"Kinder": ["kinder"]}
    for g in range(1, 11):
        groups[f"Grade {g}"] = [f"g{g}"]
    groups["Grade 11"] = [n for n in base if n.startswith("g11")]
    groups["Grade 12"] = [n for n in base if n.startswith("g12")]
    groups["Non-graded"] = ["esng", "jhsng"]
    return groups


def grade_enrollment(df):
    """Long table: school_year, grade, grade_order, male, female, students."""
    groups = grade_groups(df)
    sums = df.groupby("school_year")[enrollment_columns(df)].sum()
    rows = []
    for year in sums.index:
        for order, (grade, names) in enumerate(groups.items()):
            male = sums.loc[year, [n + "_male" for n in names if n + "_male" in sums.columns]].sum()
            female = sums.loc[year, [n + "_female" for n in names if n + "_female" in sums.columns]].sum()
            rows.append({"school_year": year, "grade": grade, "grade_order": order,
                         "male": male, "female": female, "students": male + female})
    return pd.DataFrame(rows)


def build(df, db_path=DB_PATH):
    """Create the database (fresh every run) and return an open connection."""
    grades = grade_enrollment(df)
    # Safety check from notebook 04: the grades must add up to total_enrollment in every year.
    by_year = grades.groupby("school_year")["students"].sum().round()
    totals = df.groupby("school_year")["total_enrollment"].sum().round()
    if not (by_year == totals).all():
        raise ValidationError("grade totals do not add up to total_enrollment")

    if str(db_path) != ":memory:":
        db_path = Path(db_path)
        db_path.parent.mkdir(parents=True, exist_ok=True)
        db_path.unlink(missing_ok=True)                # rebuild from nothing

    con = sqlite3.connect(db_path)
    table = df[ENROLLMENT_COLUMNS].copy()
    for col in ["no_enrollment_reported", "is_active", "flag_extreme_sex_ratio", "flag_big_jump"]:
        table[col] = table[col].astype(int)
    table.to_sql("enrollment", con, index=False, chunksize=50_000)
    grades.to_sql("grade_enrollment", con, index=False)
    con.execute("CREATE UNIQUE INDEX idx_school_year ON enrollment (school_id, school_year)")
    con.execute("CREATE INDEX idx_region ON enrollment (region_consistent)")
    con.commit()
    return con
