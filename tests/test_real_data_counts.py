"""Pins the headline counts of the real raw snapshot, so a different Python or numpy version cannot
silently change the results. (A peer auditor got 341 big-jump flags instead of 361 on Python 3.14 with numpy 2.2.6.)"""
from pathlib import Path

import pytest

from src import acquire, clean

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"

pytestmark = pytest.mark.skipif(not list(RAW.rglob("enrollment_*.csv")), reason="needs the raw snapshot in data/raw/")


@pytest.fixture(scope="module")
def real_df():
    """The real six files, cleaned (about 6 seconds)."""
    return clean.clean(acquire.fetch_all())


def test_row_count(real_df):
    assert len(real_df) == 362_023


def test_flag_counts_match_the_report(real_df):
    assert int(real_df["flag_big_jump"].sum()) == 361
    assert int(real_df["flag_extreme_sex_ratio"].sum()) == 266


def test_national_totals_match_the_report(real_df):
    totals = real_df.groupby("school_year")["total_enrollment"].sum()
    assert round(totals["2020-21"]) == 26_227_022
    assert round(totals["2025-26"]) == 25_935_863
