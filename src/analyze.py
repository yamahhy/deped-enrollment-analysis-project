"""analyze.py - the analysis as SQL queries on db/enrollment.db; results are saved as CSV tables.
"""
import json
from pathlib import Path

import pandas as pd

SECTOR_ORDER = ["Public", "Private", "SUC/LUC", "PSO"]
LEVELS = {"Kinder": "kinder", "Elementary": "elementary", "Junior High": "jhs", "Senior High": "shs"}


def _query(con, sql, params=()):
    """Run a SQL query and return the result as a DataFrame."""
    return pd.read_sql_query(sql, con, params=params)

def first_last_years(con):
    """First and last school year found in the database."""
    row = con.execute("SELECT MIN(school_year), MAX(school_year) FROM enrollment").fetchone()
    return row[0], row[1]

def total_trend(con):
    """Q1: total enrollment per year, for all schools and for the SAME schools in every year."""
    sql = """
    WITH panel AS (
        SELECT school_id FROM enrollment GROUP BY school_id
        HAVING COUNT(DISTINCT school_year) = (SELECT COUNT(DISTINCT school_year) FROM enrollment)
    )
    SELECT school_year,
           SUM(total_enrollment) AS all_schools,
           SUM(CASE WHEN school_id IN (SELECT school_id FROM panel) THEN total_enrollment END) AS same_schools
    FROM enrollment GROUP BY school_year ORDER BY school_year
    """
    trend = _query(con, sql).set_index("school_year")
    trend["all_pct_change"] = (trend["all_schools"].pct_change() * 100).round(2)
    trend["same_pct_change"] = (trend["same_schools"].pct_change() * 100).round(2)
    panel_size = con.execute("""SELECT COUNT(*) FROM (SELECT school_id FROM enrollment GROUP BY school_id
        HAVING COUNT(DISTINCT school_year) = (SELECT COUNT(DISTINCT school_year) FROM enrollment))""").fetchone()[0]
    return trend, panel_size

def regional_table(con, first, last):
    """Q2: enrollment by region_consistent, first vs last year, share of national, rank."""
    sql = """
    SELECT region_consistent AS region,
           SUM(CASE WHEN school_year = ? THEN total_enrollment END) AS enroll_first,
           SUM(CASE WHEN school_year = ? THEN total_enrollment END) AS enroll_last
    FROM enrollment WHERE region_consistent <> 'PSO' GROUP BY region_consistent
    """
    table = _query(con, sql, (first, last)).set_index("region")
    national_last = con.execute("SELECT SUM(total_enrollment) FROM enrollment WHERE school_year = ?",
                                (last,)).fetchone()[0]
    table["pct_change"] = (table["enroll_last"] / table["enroll_first"] - 1) * 100
    table["share_of_national_pct"] = table["enroll_last"] / national_last * 100
    table = table.sort_values("enroll_last", ascending=False)
    table["rank"] = range(1, len(table) + 1)
    return table

def sector_tables(con):
    """Q3: enrollment, share (%) and number of ACTIVE schools by sector and year."""
    enroll = _query(con, "SELECT school_year, sector, SUM(total_enrollment) AS students "
                         "FROM enrollment GROUP BY school_year, sector")
    enroll = enroll.pivot(index="school_year", columns="sector", values="students")
    enroll = enroll[[s for s in SECTOR_ORDER if s in enroll.columns]]
    share = (enroll.div(enroll.sum(axis=1), axis=0) * 100).round(2)

    active = _query(con, "SELECT school_year, sector, COUNT(*) AS schools FROM enrollment "
                         "WHERE is_active = 1 GROUP BY school_year, sector")
    active = active.pivot(index="school_year", columns="sector", values="schools")
    active = active[[s for s in SECTOR_ORDER if s in active.columns]]
    return enroll, share, active

def grade_table(con):
    """Q4: students per grade (rows) and school year (columns), in grade order."""
    g = _query(con, "SELECT school_year, grade, grade_order, students FROM grade_enrollment")
    table = g.pivot_table(index=["grade_order", "grade"], columns="school_year", values="students")
    return table.droplevel("grade_order")

def sex_table(con, first, last):
    """Q5: male/female enrollment by level (first and last year) with the female share."""
    rows = []
    for year in (first, last):
        for level, prefix in LEVELS.items():
            m, f = con.execute(f"SELECT SUM({prefix}_male), SUM({prefix}_female) FROM enrollment "
                               "WHERE school_year = ?", (year,)).fetchone()
            rows.append({"school_year": year, "level": level, "male": m, "female": f})
        m, f = con.execute("SELECT SUM(total_male), SUM(total_female) FROM enrollment "
                           "WHERE school_year = ?", (year,)).fetchone()
        rows.append({"school_year": year, "level": "All levels", "male": m, "female": f})
    sex = pd.DataFrame(rows)
    sex["female_share_pct"] = (sex["female"] / (sex["male"] + sex["female"]) * 100).round(2)
    return sex

def run(con):
    """Run every query and return the tables as a dict."""
    first, last = first_last_years(con)
    trend, panel_size = total_trend(con)
    sector_enroll, sector_share, active = sector_tables(con)
    return {
        "first": first, "last": last, "panel_size": panel_size,
        "trend": trend,
        "regions": regional_table(con, first, last),
        "sector_enroll": sector_enroll, "sector_share": sector_share, "active_schools": active,
        "grades": grade_table(con),
        "sex": sex_table(con, first, last),
    }

def save(results, out_dir):
    """Write every table to CSV (these are the numbers the report quotes)."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, table in results.items():
        if isinstance(table, pd.DataFrame):
            table.to_csv(out_dir / f"{name}.csv", index=(name != "sex"))
    summary = {k: results[k] for k in ("first", "last", "panel_size")}
    (out_dir / "summary.json").write_text(json.dumps(summary, default=int, indent=2), encoding="utf-8")
