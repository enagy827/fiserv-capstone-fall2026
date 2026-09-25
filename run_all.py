"""
Rebuild the whole Phase 1 dataset with one command, from the raw files.

    python run_all.py                 rebuild everything from the raw files already in data/
    python run_all.py --refresh-fred  first pull fresh FRED data into a new dated folder (needs FRED_API_KEY set)

Steps, in order (each is also runnable on its own from src/):
  1. acquire_fred.py            (only with --refresh-fred)  FRED series and revision histories -> data/fred_raw/<date>/
  2. build_monthly_national.py  release calendar + national monthly table          -> data/interim/
  3. build_panel.py             cleaned, encoded geography x sector panel          -> data/interim/
  4. build_features.py          two feature tables + feature dictionary            -> data/processed/
  5. validate.py                automated checks, spot-check sample, correlations  -> data/processed/
  6. export_parquet.py          Parquet copies (skipped without pyarrow)
  7. build_docs.py              docs/data_dictionary.md and docs/quality_report.md

The FSBI download itself is manual (fsbi.fiservapps.com/download-data): put the CSVs in data/FSBI_<from>_to_<to>/
plus the "FSBI Data Dictionary.xlsx" in data/. The newest folders are used automatically.
Stops at the first step that fails.
"""
import argparse
import subprocess
import sys
import time
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"


def run(script, *args):
    print(f"\n{'=' * 78}\n{script} {' '.join(args)}\n{'=' * 78}", flush=True)
    t0 = time.time()
    rc = subprocess.run([sys.executable, str(SRC / script), *args], cwd=ROOT).returncode
    if rc != 0:
        raise SystemExit(f"\nSTOPPED: {script} failed (exit code {rc}). Fix it and rerun; earlier steps' outputs are still in data/.")
    print(f"[{script} finished in {time.time() - t0:.0f}s]")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--refresh-fred", action="store_true", help="pull new FRED data first (needs FRED_API_KEY)")
    args = ap.parse_args()
    if not list((ROOT / "data").glob("FSBI_*/*.csv")):
        raise SystemExit("No FSBI files found: expected data/FSBI_<from>_to_<to>/Inflation Adjusted.csv and Non Inflation Adjusted.csv")
    if args.refresh_fred:
        base = date.today().isoformat()
        name = next(n for n in [base] + [base + c for c in "bcdefghij"] if not (ROOT / "data" / "fred_raw" / n).exists())
        run("acquire_fred.py", "--outdir", str(Path("data") / "fred_raw" / name))
    elif not list((ROOT / "data" / "fred_raw").glob("*/PCE.csv")):
        raise SystemExit("No FRED data found in data/fred_raw/. Run:  python run_all.py --refresh-fred  (needs FRED_API_KEY)")
    for script in ("build_monthly_national.py", "build_panel.py", "build_features.py", "validate.py", "export_parquet.py", "build_docs.py"):
        run(script)
    print("\nDONE. Read docs/quality_report.md first; then data/processed/ has the feature tables.")


if __name__ == "__main__":
    main()
