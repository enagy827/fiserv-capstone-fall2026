"""
Download the FRED series used in Phase 1 of the Fiserv capstone.

What it does
  * Pulls each series in SERIES from the FRED API (monthly from --start, GDP quarterly).
  * Writes one CSV per series (date, value). Blank value = FRED reported a missing
    observation (for example CPI for October 2025). Nothing is filled in here.
  * For the PCE, CPI, unemployment, retail sales and GDP series it also writes a *_vintages.csv
    with every published revision (FRED's archive, "ALFRED"), so we can rebuild what was
    known on any past date.
  * Writes manifest.csv (source, units, frequency, retrieval time, row counts).
  * Saves everything to a new dated folder under data/fred_raw/. It will not
    overwrite an existing snapshot unless you pass --force.

Setup
  1. pip install requests            (already included in Anaconda)
  2. Put your key in an environment variable. Never put it in a file in the repo.
       Anaconda Prompt (this window only):   set FRED_API_KEY=your_key_here
       PowerShell (this window only):        $env:FRED_API_KEY="your_key_here"
  3. Run from the project folder:
       python src/acquire_fred.py
     Options:  --start 2019-01-01   --core-only   --no-vintages   --outdir PATH   --force
"""
import argparse
import csv
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

BASE_URL = "https://api.stlouisfed.org/fred"

# (series id, group, description)
SERIES = [
    # Targets
    ("PCE", "target", "Personal consumption expenditures, nominal, SAAR (spending)"),
    ("PCEPI", "target", "PCE chain-type price index"),
    ("PCEPILFE", "target", "PCE price index excluding food and energy (core)"),
    ("CPIAUCSL", "target", "CPI all items, seasonally adjusted"),
    ("CPILFESL", "target", "CPI excluding food and energy (core), seasonally adjusted"),
    # Macro controls named in the Fiserv outline
    ("UNRATE", "macro", "Unemployment rate"),
    ("UMCSENT", "macro", "University of Michigan consumer sentiment"),
    ("RSAFS", "macro", "Advance retail sales: retail trade and food services"),
    ("FEDFUNDS", "macro", "Effective federal funds rate (monthly average)"),
    ("GS10", "macro", "10-year Treasury constant maturity yield (monthly average)"),
    ("GDPC1", "macro", "Real GDP, quarterly"),
    # Optional extras (skipped with --core-only)
    ("PCEDG", "optional", "PCE: durable goods"),
    ("PCEND", "optional", "PCE: nondurable goods"),
    ("PCES", "optional", "PCE: services"),
    ("PCEC96", "optional", "Real PCE (chained 2017 dollars)"),
]

# Series whose full revision history we also want (used to rebuild what was known on any past date).
# FEDFUNDS, GS10 and UMCSENT are left out: they are not revised in any way that matters here.
VINTAGE_SERIES = {"PCE", "PCEPI", "PCEPILFE", "CPIAUCSL", "CPILFESL", "PCEDG", "PCEND", "PCES", "PCEC96",
                  "UNRATE", "RSAFS", "GDPC1"}

PAUSE_SECONDS = 0.3  # be polite to the API


def scrub(text, key):
    """Never let the API key appear in printed messages."""
    return str(text).replace(key, "***") if key else str(text)


def api_get(path, key, **params):
    params = dict(params, api_key=key, file_type="json")
    last_error = "unknown error"
    for attempt in range(4):
        try:
            resp = requests.get(f"{BASE_URL}/{path}", params=params, timeout=30)
        except requests.RequestException as exc:
            last_error = scrub(exc, key)
            time.sleep(2 ** attempt)
            continue
        if resp.status_code == 200:
            return resp.json()
        if resp.status_code in (429, 500, 502, 503, 504):
            last_error = f"HTTP {resp.status_code}"
            time.sleep(2 ** attempt * 2)
            continue
        try:
            message = resp.json().get("error_message", "")
        except ValueError:
            message = ""
        raise RuntimeError(f"HTTP {resp.status_code} from FRED: {scrub(message, key)}")
    raise RuntimeError(f"FRED request failed after retries: {last_error}")


def fetch_observations(series_id, key, start, all_vintages=False):
    params = {"series_id": series_id, "observation_start": start, "limit": 100000}
    if all_vintages:
        params.update(realtime_start="1776-07-04", realtime_end="9999-12-31")
    rows, offset = [], 0
    while True:
        data = api_get("series/observations", key, offset=offset, **params)
        batch = data.get("observations", [])
        rows.extend(batch)
        offset += len(batch)
        if not batch or offset >= int(data.get("count", 0)):
            return rows
        time.sleep(PAUSE_SECONDS)


def clean_value(raw):
    """FRED uses '.' for a missing observation. Keep it blank, never fill it."""
    return "" if raw in (".", "", None) else raw


def write_csv(path, header, rows):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(header)
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--start", default="2019-01-01", help="first observation date (default 2019-01-01)")
    parser.add_argument("--core-only", action="store_true", help="skip the optional series")
    parser.add_argument("--no-vintages", action="store_true", help="skip the revision-history files")
    parser.add_argument("--outdir", help="output folder (default data/fred_raw/<today>)")
    parser.add_argument("--force", action="store_true", help="allow writing into a non-empty folder")
    args = parser.parse_args()

    key = os.environ.get("FRED_API_KEY", "").strip()
    if not key:
        sys.exit("FRED_API_KEY is not set. See the setup steps at the top of this file.")
    if len(key) != 32:
        print("Warning: FRED keys are normally 32 characters; check that yours was copied fully.")

    project_root = Path(__file__).resolve().parents[1]
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    outdir = Path(args.outdir) if args.outdir else project_root / "data" / "fred_raw" / today
    if outdir.exists() and any(outdir.iterdir()) and not args.force:
        sys.exit(f"{outdir} already has files. Raw snapshots are never overwritten; "
                 "use --outdir for a new folder or --force to override.")
    outdir.mkdir(parents=True, exist_ok=True)

    manifest, failures = [], []
    for series_id, group, description in SERIES:
        if args.core_only and group == "optional":
            continue
        try:
            meta = api_get("series", key, series_id=series_id)["seriess"][0]
            obs = fetch_observations(series_id, key, args.start)
            rows = [(o["date"], clean_value(o["value"])) for o in obs]
            write_csv(outdir / f"{series_id}.csv", ["date", "value"], rows)
            n_missing = sum(1 for _, v in rows if v == "")

            n_vintage_rows = ""
            if series_id in VINTAGE_SERIES and not args.no_vintages:
                vobs = fetch_observations(series_id, key, args.start, all_vintages=True)
                vrows = [(o["date"], o["realtime_start"], o["realtime_end"], clean_value(o["value"])) for o in vobs]
                write_csv(outdir / f"{series_id}_vintages.csv",
                          ["date", "realtime_start", "realtime_end", "value"], vrows)
                n_vintage_rows = len(vrows)

            manifest.append({
                "series_id": series_id, "group": group, "description": description,
                "fred_title": meta.get("title", ""), "units": meta.get("units", ""),
                "frequency": meta.get("frequency", ""),
                "seasonal_adjustment": meta.get("seasonal_adjustment", ""),
                "fred_last_updated": meta.get("last_updated", ""),
                "first_date": rows[0][0] if rows else "", "last_date": rows[-1][0] if rows else "",
                "n_obs": len(rows), "n_missing": n_missing, "n_vintage_rows": n_vintage_rows,
                "retrieved_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "source_url": f"https://fred.stlouisfed.org/series/{series_id}",
            })
            print(f"ok    {series_id:9s} {len(rows):4d} obs, {n_missing} missing, last {manifest[-1]['last_date']}")
        except Exception as exc:  # keep going so one bad series does not stop the rest
            failures.append(series_id)
            print(f"FAIL  {series_id:9s} {scrub(exc, key)}")
        time.sleep(PAUSE_SECONDS)

    if manifest:
        write_csv(outdir / "manifest.csv", list(manifest[0].keys()), [list(m.values()) for m in manifest])
    print(f"\nSaved {len(manifest)} series to {outdir}")
    if failures:
        print("Failed: " + ", ".join(failures))
        sys.exit(1)


if __name__ == "__main__":
    main()
