"""BARMM sensitivity check: how much does the BARMM growth depend on the geography choice?

Run after `python run_all.py` (needs data/processed/enrollment_clean.csv.gz).
Writes reports/tables/barmm_sensitivity.csv and prints it.
"""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "data" / "processed" / "enrollment_clean.csv.gz"
OUT = ROOT / "reports" / "tables" / "barmm_sensitivity.csv"
COLS = ["school_id", "school_year", "region", "region_consistent", "province", "total_enrollment"]


def growth(df, mask, label):
    """Total recorded enrollment in the first and last school year for the rows in mask."""
    totals = df[mask].groupby("school_year")["total_enrollment"].sum()
    first, last = totals.iloc[0], totals.iloc[-1]
    return {"version": label, "first_year": totals.index[0], "last_year": totals.index[-1],
            "first": round(first), "last": round(last), "change_pct": round(100 * (last / first - 1), 1)}


def main():
    df = pd.read_csv(CLEAN, usecols=COLS, low_memory=False)
    barmm = df["region_consistent"] == "BARMM"
    years_in_barmm = df[barmm].groupby("school_id")["school_year"].nunique()
    same_schools = years_in_barmm[years_in_barmm == df["school_year"].nunique()].index
    rows = [
        growth(df, df["region"] == "BARMM", "1. Raw region label (geography changes between years)"),
        growth(df, barmm, "2. region_consistent BARMM (the project's choice)"),
        growth(df, barmm & (df["province"] != "SULU"), "3. region_consistent BARMM, Sulu excluded"),
        growth(df, df["province"] == "SULU", "4. Sulu alone"),
        growth(df, barmm & df["school_id"].isin(same_schools),
               f"5. region_consistent BARMM, same {len(same_schools):,} schools in all years"),
    ]
    out = pd.DataFrame(rows)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(OUT, index=False)
    print(out.to_string(index=False))


if __name__ == "__main__":
    main()