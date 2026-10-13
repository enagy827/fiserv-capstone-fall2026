"""
Download the extra FRED series used by the bonus notebook (notebooks/03_bonus_fsbi.py).

Only test 3 (FSBI regions vs regional CPI) needs new data: the four Census-region CPI indexes. They are NOT
seasonally adjusted (BLS publishes regional CPI only NSA), and NSA CPI is never revised, so the current values are also the first-release values and no vintage files are
needed. Regional CPI comes out in the same BLS release as national CPI, so the release calendar for CPIAUCSL
applies to it.

Usage (same key setup as src/acquire_fred.py; never put the key in a file):
    PowerShell:   $env:FRED_API_KEY="your_key_here"
    python src/acquire_bonus.py

Writes a new dated folder data/fred_raw/<today>_bonus/ (raw snapshots are never overwritten).
"""
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
import os

sys.path.insert(0, str(Path(__file__).resolve().parent))
from acquire_fred import PAUSE_SECONDS, api_get, clean_value, fetch_observations, scrub, write_csv  # noqa: E402

SERIES = [
    ("CUUR0100SA0", "CPI-U all items, Northeast, NSA"),
    ("CUUR0200SA0", "CPI-U all items, Midwest, NSA"),
    ("CUUR0300SA0", "CPI-U all items, South, NSA"),
    ("CUUR0400SA0", "CPI-U all items, West, NSA"),
]


def main():
    key = os.environ.get("FRED_API_KEY", "").strip()
    if not key:
        sys.exit("FRED_API_KEY is not set. See the usage notes at the top of this file.")
    root = Path(__file__).resolve().parents[1]
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    outdir = root / "data" / "fred_raw" / f"{today}_bonus"
    if outdir.exists() and any(outdir.iterdir()):
        sys.exit(f"{outdir} already has files. Raw snapshots are never overwritten.")
    outdir.mkdir(parents=True, exist_ok=True)

    manifest = []
    for sid, desc in SERIES:
        try:
            meta = api_get("series", key, series_id=sid)["seriess"][0]
            rows = [(o["date"], clean_value(o["value"])) for o in fetch_observations(sid, key, "2018-01-01")]
            write_csv(outdir / f"{sid}.csv", ["date", "value"], rows)
            manifest.append([sid, desc, meta.get("title", ""), meta.get("seasonal_adjustment", ""),
                             meta.get("last_updated", ""), len(rows), sum(v == "" for _, v in rows),
                             datetime.now(timezone.utc).isoformat(timespec="seconds"),
                             f"https://fred.stlouisfed.org/series/{sid}"])
            print(f"ok    {sid}  {len(rows)} obs, last {rows[-1][0] if rows else '-'}")
        except Exception as exc:
            print(f"FAIL  {sid}  {scrub(exc, key)}")
        time.sleep(PAUSE_SECONDS)
    write_csv(outdir / "manifest.csv", ["series_id", "description", "fred_title", "seasonal_adjustment",
                                        "fred_last_updated", "n_obs", "n_missing", "retrieved_utc", "source_url"],
              manifest)
    print(f"\nSaved {len(manifest)} of {len(SERIES)} series to {outdir}")
    if len(manifest) < len(SERIES):
        sys.exit(1)


if __name__ == "__main__":
    main()
