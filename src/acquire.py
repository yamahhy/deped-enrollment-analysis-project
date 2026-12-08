import hashlib
import json
import logging
from datetime import date
from pathlib import Path

from src.loader import load_all

log = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def write_manifest(raw_dir, encodings):
    """Save data/raw/snapshot_manifest.json: file names, sizes, hashes, date read."""
    files = sorted(Path(raw_dir).rglob("enrollment_*.csv"))
    manifest = {
        "snapshot_date": date.today().isoformat(),
        "files": [{"name": p.name, "bytes": p.stat().st_size, "sha256": _sha256(p)} for p in files],
        "encodings": encodings,
    }
    out = Path(raw_dir) / "snapshot_manifest.json"
    out.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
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
