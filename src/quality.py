"""
quality.py - EXTENSION: data-quality monitoring.
"""
from datetime import date
from pathlib import Path

import pandas as pd

from src.clean import KEY, enrollment_columns

ROOT = Path(__file__).resolve().parents[1]
QUALITY_DIR = ROOT / "reports" / "quality"

SCHOOLS_CHANGE_WARN_PCT = 5        # warn if the number of listed schools moves more than this
MISSING_JUMP_WARN_PTS = 5          # warn if a column's % missing jumps by more than this (points)
HISTORY_CHANGE_WARN_PCT = 1        # warn if a yearly total moved more than this since the last run


def _pct_missing_in_used_columns(d):
    """% of cells missing, ignoring columns that are blank for the WHOLE year.
    (A column that is 100% blank usually means "this file does not have that field",
    e.g. the 4 new 2025-26 columns in older years, so it is counted separately.)"""
    used = d.loc[:, ~d.isna().all()]
    return used.isna().to_numpy().mean() * 100 if used.shape[1] else 0.0


def year_metrics(df):
    """One row per school year with the main data-quality numbers."""
    enroll = enrollment_columns(df)
    g = df.groupby("school_year")
    out = pd.DataFrame({
        "schools_listed": g.size(),
        "active_schools": g["is_active"].sum(),
        "zero_enrollment_schools": g["total_enrollment"].apply(lambda s: (s == 0).sum()),
        "no_enrollment_reported": g["no_enrollment_reported"].sum(),
        "enrollment_cols_all_blank": g[enroll].apply(lambda d: int(d.isna().all().sum())),
        "pct_cells_missing_in_used_cols": g[enroll].apply(_pct_missing_in_used_columns).round(2),
        "negative_values": g[enroll].apply(lambda d: (d < 0).to_numpy().sum()),
        "flag_big_jump": g["flag_big_jump"].sum(),
        "flag_extreme_sex_ratio": g["flag_extreme_sex_ratio"].sum(),
        "total_enrollment": g["total_enrollment"].sum(),
    })
    out["duplicate_keys"] = df.duplicated(KEY).groupby(df["school_year"]).sum()
    return out


def missing_by_column(df):
    """% missing per column per year, only for columns that are missing somewhere."""
    pct = df.drop(columns="school_year").isna().groupby(df["school_year"]).mean().T * 100
    return pct[(pct > 0).any(axis=1)].round(2).sort_index()


def find_warnings(metrics, missing, history_prev=None):
    """Return a list of plain-English warnings."""
    warnings = []
    years = list(metrics.index)

    for a, b in zip(years[:-1], years[1:]):
        change = (metrics.loc[b, "schools_listed"] / metrics.loc[a, "schools_listed"] - 1) * 100
        if abs(change) > SCHOOLS_CHANGE_WARN_PCT:
            warnings.append(f"Schools listed changed {change:+.1f}% from {a} to {b}.")
        jumped = (missing[b] - missing[a]) > MISSING_JUMP_WARN_PTS
        if jumped.any():
            names = ", ".join(jumped[jumped].index[:4])
            more = f" (+{jumped.sum() - 4} more)" if jumped.sum() > 4 else ""
            warnings.append(f"{jumped.sum()} column(s) became much more missing in {b} vs {a}: {names}{more}.")

    for year, row in metrics.iterrows():
        if row["no_enrollment_reported"] > 0:
            warnings.append(f"{year}: {int(row['no_enrollment_reported'])} school(s) reported no enrollment at all.")
        if row["duplicate_keys"] > 0:
            warnings.append(f"{year}: {int(row['duplicate_keys'])} duplicate school_id + school_year rows.")
        if row["negative_values"] > 0:
            warnings.append(f"{year}: {int(row['negative_values'])} negative enrollment value(s).")

    if history_prev is not None:                       # compare with the previous run
        for year, total in metrics["total_enrollment"].items():
            prev = history_prev.get(year)
            if prev and abs(total / prev - 1) * 100 > HISTORY_CHANGE_WARN_PCT:
                warnings.append(f"{year}: total enrollment changed {(total / prev - 1) * 100:+.1f}% since the previous run.")
    return warnings


def _previous_totals(history_path, today):
    """Yearly totals from the most recent earlier run (None on the first run)."""
    if not history_path.exists():
        return None
    hist = pd.read_csv(history_path)
    hist = hist[hist["run_date"] != today]
    if hist.empty:
        return None
    last = hist[hist["run_date"] == hist["run_date"].max()]
    return dict(zip(last["school_year"], last["total_enrollment"]))


def run(df, out_dir=QUALITY_DIR, today=None):
    """Write the quality report files and return {'metrics', 'missing', 'warnings'}."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    today = today or date.today().isoformat()

    metrics = year_metrics(df)
    missing = missing_by_column(df)
    history_path = out_dir / "quality_history.csv"
    warnings = find_warnings(metrics, missing, _previous_totals(history_path, today))

    metrics.to_csv(out_dir / "quality_by_year.csv")
    missing.to_csv(out_dir / "missing_by_column.csv")

    # history: one row per school year per run date (re-running the same day replaces that day)
    snap = metrics[["schools_listed", "total_enrollment"]].reset_index().assign(run_date=today)
    if history_path.exists():
        old = pd.read_csv(history_path)
        snap = pd.concat([old[old["run_date"] != today], snap], ignore_index=True)
    snap.to_csv(history_path, index=False)

    lines = [f"# Data-quality report ({today})", "",
             f"Rows: {len(df):,} | School years: {metrics.shape[0]} | Warnings: {len(warnings)}", "",
             "## Warnings", ""] + ([f"- {w}" for w in warnings] or ["- None"]) + \
            ["", "## Metrics by school year", "", "```", metrics.T.to_string(), "```", ""]
    (out_dir / "quality_report.md").write_text("\n".join(lines), encoding="utf-8")
    return {"metrics": metrics, "missing": missing, "warnings": warnings}
