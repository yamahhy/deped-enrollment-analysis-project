"""run_all.py - one command that rebuilds every table, figure and quality report from the raw files.
"""
import logging
import sys
from pathlib import Path

from src import acquire, analyze, clean, database, figures, quality

ROOT = Path(__file__).resolve().parent


def main():
    """Run the pipeline once: acquire, clean, validate, quality report, database, SQL analysis, figures."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    if sys.version_info >= (3, 14):
        logging.warning("Python %d.%d is not supported: the pinned numpy 2.2.6 supports Python 3.10 to 3.13, "
                        "and results can differ (for example 341 instead of 361 big-jump flags). "
                        "Use Python 3.10 to 3.13. tests/test_real_data_counts.py checks the counts.",
                        *sys.version_info[:2])
    raw = acquire.fetch_all()                          # 1 reads data/raw, writes a dated manifest
    df, report = clean.clean_with_report(raw)          # 2 transform
    clean.validate(df)                                 # 3 raises an error if any check fails

    (ROOT / "data" / "processed").mkdir(parents=True, exist_ok=True)
    (ROOT / "reports").mkdir(exist_ok=True)
    df.to_csv(ROOT / "data" / "processed" / "enrollment_clean.csv.gz", index=False, encoding="utf-8")
    report.to_csv(ROOT / "reports" / "data_quality_report.csv", index=False)

    result = quality.run(df)                           # 4 EXTENSION: data-quality monitoring
    for w in result["warnings"]:
        logging.warning(w)

    con = database.build(df)                           # 5 db/enrollment.db, rebuilt from nothing
    results = analyze.run(con)
    analyze.save(results, ROOT / "reports" / "tables")
    con.close()

    figures.make_all(results)                          # at most 6 figures -> reports/figures
    print("done. figures in reports/figures, tables in reports/tables, quality report in reports/quality")


if __name__ == "__main__":
    main()
