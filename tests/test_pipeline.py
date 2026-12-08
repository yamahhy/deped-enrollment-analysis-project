"""Tests for database.py, analyze.py and quality.py, using tiny fake data."""
import sqlite3

import numpy as np
import pandas as pd
import pytest

from src import analyze, database, quality
from src import clean as C
from tests.test_clean import frames


def small_df():
    """3 years. School 1 and 2 are in all 3 years; school 3 only in the first two; school 4 is PSO."""
    big = {"g1_male": 50, "g1_female": 50}
    f = frames(
        ("2020-21", [{"school_id": 1, **big}, {"school_id": 2, "sector": "Private", "region": "NCR"},
                     {"school_id": 3, "region": "Region II"},
                     {"school_id": 4, "sector": "PSO", "region": "PSO"}]),
        ("2021-22", [{"school_id": 1, **big}, {"school_id": 2, "sector": "Private", "region": "NCR"},
                     {"school_id": 3, "region": "Region II"},
                     {"school_id": 4, "sector": "PSO", "region": "PSO"}]),
        ("2022-23", [{"school_id": 1, **big}, {"school_id": 2, "sector": "Private", "region": "NCR"},
                     {"school_id": 4, "sector": "PSO", "region": "PSO"}]),
    )
    df = C.clean(f)
    C.validate(df)
    return df


@pytest.fixture
def con():
    connection = database.build(small_df(), ":memory:")
    yield connection
    connection.close()


# ------------------------------ database ------------------------------
def test_database_rejects_duplicate_school_year(con):
    row = con.execute("SELECT * FROM enrollment LIMIT 1").fetchone()
    with pytest.raises(sqlite3.IntegrityError):
        con.execute(f"INSERT INTO enrollment VALUES ({','.join('?' * len(row))})", row)


def test_database_row_count_matches_dataframe(con):
    assert con.execute("SELECT COUNT(*) FROM enrollment").fetchone()[0] == len(small_df())


def test_grade_table_adds_up_to_total_enrollment(con):
    grades = analyze.grade_table(con)
    totals = small_df().groupby("school_year")["total_enrollment"].sum()
    assert np.allclose(grades.sum(), totals)


def test_database_build_fails_if_grades_do_not_add_up():
    df = small_df()
    df.loc[0, "total_enrollment"] += 999                 # break the totals on purpose
    with pytest.raises(C.ValidationError):
        database.build(df, ":memory:")


# ------------------------------ analyze ------------------------------
def test_trend_same_schools_excludes_school_missing_a_year(con):
    trend, panel_size = analyze.total_trend(con)
    assert panel_size == 3                               # schools 1, 2, 4 are in all years; 3 is not
    assert trend.loc["2020-21", "all_schools"] > trend.loc["2020-21", "same_schools"]
    assert trend.loc["2022-23", "all_schools"] == trend.loc["2022-23", "same_schools"]


def test_regional_table_excludes_pso_region_but_share_uses_national_total(con):
    first, last = analyze.first_last_years(con)
    reg = analyze.regional_table(con, first, last)
    assert "PSO" not in reg.index
    assert reg["share_of_national_pct"].sum() < 100      # PSO part is left out of the bars only
    assert list(reg["rank"]) == list(range(1, len(reg) + 1))


def test_sector_shares_add_to_100(con):
    _, share, _ = analyze.sector_tables(con)
    assert np.allclose(share.sum(axis=1), 100, atol=0.05)


def test_run_returns_all_tables(con):
    out = analyze.run(con)
    assert {"trend", "regions", "sector_share", "active_schools", "grades", "sex"} <= set(out)
    assert (out["first"], out["last"]) == ("2020-21", "2022-23")


def test_sex_table_female_share_between_0_and_100(con):
    share = analyze.run(con)["sex"]["female_share_pct"].dropna()   # a level with no students has no share
    assert len(share) > 0 and share.between(0, 100).all()


# ------------------------------ quality (extension) ------------------------------
def test_quality_warns_when_a_school_reports_nothing(tmp_path):
    f = frames(("2020-21", [{"school_id": 1}, {"school_id": 2}]),
               ("2021-22", [{"school_id": 1}, {"school_id": 2, **{c: np.nan for c in
                ["kinder_male", "kinder_female", "g1_male", "g1_female", "g7_male", "g7_female"]}}]))
    result = quality.run(C.clean(f), out_dir=tmp_path, today="2026-01-01")
    assert any("reported no enrollment" in w for w in result["warnings"])
    assert (tmp_path / "quality_report.md").exists()


def test_quality_warns_on_big_change_in_school_count(tmp_path):
    f = frames(("2020-21", [{"school_id": i} for i in range(10)]),
               ("2021-22", [{"school_id": i} for i in range(5)]))        # -50% schools
    result = quality.run(C.clean(f), out_dir=tmp_path, today="2026-01-01")
    assert any("Schools listed changed" in w for w in result["warnings"])


def test_quality_no_warnings_on_stable_data(tmp_path):
    result = quality.run(small_df(), out_dir=tmp_path, today="2026-01-01")
    assert not any("previous run" in w for w in result["warnings"])


def test_quality_compares_with_previous_run_and_same_day_rerun_replaces(tmp_path):
    df = small_df()
    quality.run(df, out_dir=tmp_path, today="2026-01-01")
    changed = df.assign(total_enrollment=df["total_enrollment"] * 1.10)
    result = quality.run(changed, out_dir=tmp_path, today="2026-01-02")
    assert any("since the previous run" in w for w in result["warnings"])

    quality.run(changed, out_dir=tmp_path, today="2026-01-02")             # same day again
    history = pd.read_csv(tmp_path / "quality_history.csv")
    assert history.groupby("run_date").size().max() == df["school_year"].nunique()
