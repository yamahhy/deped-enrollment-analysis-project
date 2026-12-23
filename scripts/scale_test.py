"""
scale_test.py - the "10x data" test from Module 4, as a repeatable script.

"""
import argparse
import sys
import tempfile
import time
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src import acquire, analyze, clean, database, figures, quality  # noqa: E402

ID_OFFSET = 10_000_000         # real school ids are 100000-1404066, so copies never collide


def peak_memory_mb():
    """Peak memory of this process in MB. Windows: needs `pip install psutil`. Linux/macOS: built in."""
    if sys.platform == "win32":
        try:
            import psutil
            return psutil.Process().memory_info().peak_wset / 1e6
        except ImportError:
            return float("nan")
    import resource
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss     # KB on Linux, bytes on macOS
    return peak / 1e6 if sys.platform == "darwin" else peak / 1e3


def scale_frames(frames, factor):
    """{year: df} -> {year: df x factor}, shifting school_id so every copy is a 'different' school."""
    scaled = {}
    for year, df in frames.items():
        copies = []
        for k in range(factor):
            copy = df.copy()
            copy["school_id"] = copy["school_id"] + k * ID_OFFSET
            copies.append(copy)
        scaled[year] = pd.concat(copies, ignore_index=True)
    return scaled


def main():
    """Run the pipeline on factor-times the data, print the time and memory of each stage, and check the totals scale exactly."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--factor", type=int, default=10)
    factor = parser.parse_args().factor

    timings, t0 = {}, time.perf_counter()

    def stage(name, since):
        """Print and store the time since 'since' for one stage; return the new start time."""
        timings[name] = round(time.perf_counter() - since, 1)
        print(f"  {name:<22}{timings[name]:>7.1f} s   peak memory {peak_memory_mb():>7,.0f} MB", flush=True)
        return time.perf_counter()

    print(f"Scale test x{factor}")
    t = time.perf_counter()
    # baseline answers from the real data (small) to compare against.
    # clean() empties the frames it is given, so every use gets a fresh load.
    base = clean.clean(acquire.fetch_all())
    base_rows = len(base)
    base_total = base.groupby("school_year")["total_enrollment"].sum()
    del base
    t = stage("baseline (real data)", t)

    frames = acquire.fetch_all()
    t = stage("load real files", t)

    frames = scale_frames(frames, factor)
    t = stage("make scaled data", t)

    df = clean.clean(frames)
    del frames
    t = stage("clean", t)
    clean.validate(df)
    t = stage("validate", t)

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        quality.run(df, out_dir=tmp / "quality")
        t = stage("quality report", t)
        con = database.build(df, tmp / "scaled.db")
        t = stage("database", t)
        results = analyze.run(con)
        con.close()
        t = stage("analyze (SQL)", t)
        figures.make_all(results, tmp / "figures")
        t = stage("figures", t)

    total = round(time.perf_counter() - t0, 1)
    scaled_total = df.groupby("school_year")["total_enrollment"].sum()
    exact = (scaled_total.round() == (base_total * factor).round()).all()
    print(f"\nrows: {len(df):,} (real data: {base_rows:,}, x{len(df) / base_rows:.1f})")
    print(f"enrollment totals are exactly x{factor}: {exact}")
    print(f"TOTAL TIME: {total} s | peak memory: {peak_memory_mb():,.0f} MB")
    if not exact:
        sys.exit("totals did not scale exactly - something in the pipeline depends on the data size")


if __name__ == "__main__":
    main()
