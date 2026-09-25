"""
Phase 1, step 11: save the processed tables as Parquet as well as CSV (smaller, faster, keeps dtypes).

Reads   data/processed/features_*_day*.csv, feature_dictionary.csv; data/interim/monthly_national.csv,
        fsbi_panel_features.csv.gz, release_calendar.csv
Writes  the same tables as .parquet next to the CSVs (fsbi_panel.parquet is already written by build_panel.py)

Needs pyarrow (pip install pyarrow). Without it this script prints a note and exits without error: the CSVs are
always the complete deliverable.
Run from the project folder:   python src/export_parquet.py
"""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def main():
    try:
        import pyarrow  # noqa: F401
    except ImportError:
        print("pyarrow is not installed, so no Parquet files were written (pip install pyarrow). The CSV files are complete.")
        return
    interim, processed = ROOT / "data" / "interim", ROOT / "data" / "processed"
    jobs = [interim / "monthly_national.csv", interim / "release_calendar.csv", interim / "fsbi_panel_features.csv.gz",
            processed / "feature_dictionary.csv"] + sorted(processed.glob("features_*_day*.csv"))
    for src in jobs:
        df = pd.read_csv(src)
        for c in df.columns:
            if c in ("date", "origin_date", "ref_period", "available_date"):
                df[c] = pd.to_datetime(df[c])
        dest = src.parent / (src.name.replace(".csv.gz", "").replace(".csv", "") + ".parquet")
        df.to_parquet(dest, index=False)
        print(f"  wrote {dest.relative_to(ROOT)}  ({len(df):,} rows x {df.shape[1]} columns)")


if __name__ == "__main__":
    main()
