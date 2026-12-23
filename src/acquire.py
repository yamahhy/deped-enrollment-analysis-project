"""acquire.py - read the dated raw snapshot and keep its manifest (file names, sizes, SHA-256 hashes).
"""
import hashlib
import json
import logging
from datetime import date
from pathlib import Path

from src.loader import load_all

log = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
MANIFEST_NAME = "snapshot_manifest.json"


def _sha256(path):
    """SHA-256 hash of a file, read in 1 MB blocks."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _file_records(raw_dir):
    """Name, size and SHA-256 of every enrollment_*.csv under raw_dir (the manifest's file list)."""
    files = sorted(Path(raw_dir).rglob("enrollment_*.csv"))
    return [{"name": p.name, "bytes": p.stat().st_size, "sha256": _sha256(p)} for p in files]


def write_manifest(raw_dir, encodings):
    """Create data/raw/snapshot_manifest.json ONLY IF IT DOES NOT EXIST YET.

    The manifest describes the dated raw snapshot (file names, sizes, SHA-256
    hashes, snapshot date). It is written once and then left alone, so running
    the pipeline again never changes anything inside data/raw/ and the snapshot
    date stays the date the data was downloaded. If the manifest already exists,
    the raw files are only checked against it and a warning is logged on a
    mismatch. To record a NEW snapshot, delete the manifest by hand and rerun.
    """
    out = Path(raw_dir) / MANIFEST_NAME
    records = _file_records(raw_dir)

    if out.exists():
        saved = json.loads(out.read_text(encoding="utf-8"))
        if saved.get("files") == records:
            log.info("raw files match %s (snapshot date %s)", MANIFEST_NAME, saved.get("snapshot_date"))
        else:
            log.warning("raw files DO NOT match %s (snapshot %s). The data may have changed since "
                        "the snapshot. Delete the manifest to record a new snapshot.",
                        MANIFEST_NAME, saved.get("snapshot_date"))
        return out

    manifest = {
        "snapshot_date": date.today().isoformat(),
        "files": records,
        "encodings": encodings,
    }
    out.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    log.info("created %s (snapshot date %s)", MANIFEST_NAME, manifest["snapshot_date"])
    return out


def fetch_all(raw_dir=RAW_DIR):
    """Return {school_year: DataFrame}. Raw files are only READ, never changed."""
    try:
        frames, encodings = load_all(raw_dir)
    except FileNotFoundError as err:
        log.error("%s. See README: how to download the DepEd files.", err)
        raise
    for year, df in frames.items():
        log.info("loaded %s: %d rows x %d cols (encoding %s)", year, *df.shape, encodings[year])
    write_manifest(raw_dir, encodings)
    return frames