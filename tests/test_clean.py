"""Small, specific tests for the rules clean.py depends on."""
import numpy as np
import pandas as pd
import pytest

from src import clean as C


def make_year(year, rows):
    """Tiny fake yearly file. Each row: dict of overrides on top of sensible defaults."""
    base = {"school_id": 1, "school_name": "Test ES", "region": "Region I", "province": "ILOCOS",
            "division": "Div A", "sector": "Public", "school_management": "DepEd",
            "annex_status": "Standalone School", "offers_es": "Yes", "offers_jhs": "No",
            "offers_shs": "No", "kinder_male": 5, "kinder_female": 5, "g1_male": 10,
            "g1_female": 10, "g7_male": 0, "g7_female": 0, "g11_abm_male": np.nan,
            "g11_abm_female": np.nan, "school_year": year}
    return pd.DataFrame([{**base, **r} for r in rows])


def frames(*years_rows):
    return {y: make_year(y, rows) for y, rows in years_rows}


def run(*years_rows):
    return C.clean(frames(*years_rows))


def test_no_duplicate_school_year_rows():
    df = run(("2020-21", [{"school_id": 1}, {"school_id": 2}]), ("2021-22", [{"school_id": 1}]))
    assert not df.duplicated(C.KEY).any()
    assert len(df) == 3                                   # concat keeps every row


def test_sector_label_harmonized():
    df = run(("2020-21", [{"sector": "SUC/LUC"}]), ("2025-26", [{"sector": "SUCsLUCs"}]))
    assert set(df["sector"]) == {"SUC/LUC"}


def test_total_enrollment_adds_all_levels():
    df = run(("2020-21", [{}]))
    assert df.loc[0, "total_enrollment"] == 5 + 5 + 10 + 10


def test_blank_strand_counts_as_zero_but_all_blank_stays_missing():
    df = run(("2020-21", [{}, {"school_id": 2, **{c: np.nan for c in
              ["kinder_male", "kinder_female", "g1_male", "g1_female", "g7_male", "g7_female"]}}]))
    assert df.loc[0, "total_enrollment"] == 30            # blanks in g11 -> 0 in the subtotal
    assert df.loc[1, "no_enrollment_reported"]
    assert np.isnan(df.loc[1, "total_enrollment"])        # nothing reported -> missing, NOT 0


def test_zero_enrollment_is_kept_and_flagged_inactive():
    z = {c: 0 for c in ["kinder_male", "kinder_female", "g1_male", "g1_female"]}
    df = run(("2020-21", [{"school_id": 7, **z}]))
    assert len(df) == 1 and df.loc[0, "total_enrollment"] == 0
    assert not df.loc[0, "is_active"]


def test_yes_no_standardized_from_true_false():
    df = run(("2020-21", [{"offers_es": True, "offers_jhs": False}]),
             ("2025-26", [{"offers_es": "Yes", "offers_jhs": "No"}]))
    assert set(df["offers_es"]) == {"Yes"} and set(df["offers_jhs"]) == {"No"}


def test_renamed_management_labels_merged_back():
    df = run(("2024-25", [{"school_management": "PSO"}]), ("2025-26", [{"school_management": "SCHOOL ABROAD"}]))
    assert set(df["school_management"]) == {"PSO"}


def test_mojibake_repaired():
    assert C.fix_mojibake("NiÃ±o") == "Niño"
    assert C.fix_mojibake("Plain name") == "Plain name"
    assert C.fix_mojibake(np.nan) is np.nan or pd.isna(C.fix_mojibake(np.nan))


def test_visayas_regions_combined_and_sulu_kept_in_barmm():
    df = run(("2020-21", [{"school_id": 1, "region": "Region VI"},
                          {"school_id": 2, "region": "Region IX", "province": "SULU"}]),
             ("2025-26", [{"school_id": 1, "region": "NIR"},
                          {"school_id": 2, "region": "BARMM", "province": "SULU"}]))
    assert set(df.loc[df.school_id == 1, "region_consistent"]) == {C.VISAYAS_LABEL}
    assert set(df.loc[df.school_id == 2, "region_consistent"]) == {"BARMM"}


def test_cotabato_city_schools_in_barmm_all_years():
    df = run(("2020-21", [{"school_id": 9, "region": "Region XII", "division": "Cotabato (Province)"}]),
             ("2021-22", [{"school_id": 9, "region": "BARMM", "division": "Cotabato City"}]))
    assert set(df["region_consistent"]) == {"BARMM"}


def test_big_jump_flagged_but_row_not_deleted():
    df = run(("2020-21", [{"g1_male": 100, "g1_female": 100}]), ("2021-22", [{"g1_male": 1000, "g1_female": 1000}]))
    assert len(df) == 2
    assert df.loc[df.school_year == "2021-22", "flag_big_jump"].all()
    assert not df.loc[df.school_year == "2020-21", "flag_big_jump"].any()

def test_validate_passes_on_clean_data():
    assert C.validate(run(("2020-21", [{"school_id": 1}, {"school_id": 2}]), ("2021-22", [{"school_id": 1}])))

def test_validate_catches_duplicate_keys():
    df = run(("2020-21", [{"school_id": 1}, {"school_id": 2}]))
    df.loc[1, "school_id"] = 1
    with pytest.raises(C.ValidationError, match="duplicate"):
        C.validate(df)

def test_validate_catches_negative_enrollment():
    df = run(("2020-21", [{}]))
    df.loc[0, "g1_male"] = -4
    with pytest.raises(C.ValidationError, match="negative"):
        C.validate(df)

def test_validate_catches_unknown_sector():
    df = run(("2020-21", [{}]))
    df.loc[0, "sector"] = "Mystery"
    with pytest.raises(C.ValidationError, match="sector"):
        C.validate(df)

def test_unassigned_enrollment_column_is_caught():
    f = frames(("2020-21", [{}]))
    f["2020-21"]["g13_male"] = 4                          # a grade the groups don't know about
    with pytest.raises(C.ValidationError, match="missed"):
        C.clean(f)

def test_non_graded_columns_are_included_in_totals():
    f = frames(("2020-21", [{"esng_male": 3, "esng_female": 2, "jhsng_male": 1, "jhsng_female": 1}]))
    df = C.clean(f)
    assert df.loc[0, "total_enrollment"] == 30 + 3 + 2 + 1 + 1

def test_repeated_text_becomes_category_but_names_and_ids_stay_plain():
    df = run(("2020-21", [{"school_id": i, "school_name": f"School {i}"} for i in range(20)]))
    assert str(df["sector"].dtype) == "category"
    assert str(df["region_consistent"].dtype) == "category"
    assert str(df["school_name"].dtype) != "category"
    assert pd.api.types.is_numeric_dtype(df["school_id"])

def test_clean_empties_the_input_frames_to_save_memory():
    f = frames(("2020-21", [{}]), ("2021-22", [{}]))
    C.clean(f)
    assert f == {}                                       # documented behaviour: raw frames are released
