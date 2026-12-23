"""
loader.py - functions for loading the DepEd enrollment CSV files.
"""
import re
from pathlib import Path

import pandas as pd


def find_enrollment_files(raw_dir):
    """All enrollment_*.csv files under raw_dir (sub-folders included); error if there are none."""
    files = sorted(Path(raw_dir).rglob("enrollment_*.csv"))
    if not files:
        raise FileNotFoundError(f"No enrollment_*.csv files found in {raw_dir}")
    return files


def get_school_year(path):
    """Read the school year (for example '2020-21') from a file name."""
    match = re.search(r"(\d{4}-\d{2})", Path(path).name)
    if match is None:
        raise ValueError(f"Cannot find a school year in file name: {path}")
    return match.group(1)


def load_year(path):
    """Load ONE yearly file. Returns (dataframe, encoding_used).

    We try UTF-8 first. If the file has special characters (like n with a
    tilde) saved in an older encoding, UTF-8 raises UnicodeDecodeError and
    we fall back to latin-1, which can read any byte.
    """
    try:
        df = pd.read_csv(path, low_memory=False, encoding="utf-8")
        encoding = "utf-8"
    except UnicodeDecodeError:
        df = pd.read_csv(path, low_memory=False, encoding="latin-1")
        encoding = "latin-1"

    df["school_year"] = get_school_year(path)
    return df, encoding


def load_all(raw_dir):
    """Load every yearly file. Returns (dict of dataframes, dict of encodings).

    Keys of the dicts are school-year labels like 2020-21.
    We keep the files SEPARATE on purpose: Step 2 is inspection, and we
    must compare the files before combining them (Step 3).
    """
    frames, encodings = {}, {}
    for path in find_enrollment_files(raw_dir):
        df, enc = load_year(path)
        year = get_school_year(path)
        frames[year] = df
        encodings[year] = enc
    # sort by school year so tables and charts are in chronological order
    frames = dict(sorted(frames.items()))
    encodings = dict(sorted(encodings.items()))
    return frames, encodings
