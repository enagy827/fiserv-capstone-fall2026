"""
Phase 1, steps 6-7: clean and encode the granular FSBI panel (geography x sector x sub-sector).

Reads   data/FSBI_*/                       the two FSBI CSVs (latest folder)
        data/FSBI Data Dictionary.xlsx      names -> codes (optional but recommended)
        data/interim/monthly_national.csv   used only for a cross-check (optional)
Writes  data/interim/fsbi_panel.csv.gz      one row per series per month (long format)
        data/interim/fsbi_series_catalog.csv one row per series: coverage, gaps, duplicates, outliers
        data/interim/dim_geo.csv, dim_industry.csv   integer ids and names for encoding
        data/interim/panel_quality_summary.csv       counts of every fix and flag

Run from the project folder:   python src/build_panel.py

What it does (nothing is deleted or filled in):
  * Sets placeholder zeros to missing: every series' first month of MoM, and all 2019 YoY.
  * Adds explicit rows (row_status = "gap") for months missing INSIDE a series' life, so gaps are visible.
  * Flags sub-sector series that are exact copies of their sector series (is_duplicate_series).
  * Flags extreme growth rates: flag_outlier_z (more than 5 robust SDs from the series' own median)
    and flag_extreme_abs (|MoM| > 25 or |YoY| > 50). Flags only; values are untouched. These mark
    UNUSUAL values, not confirmed errors: many are real (pandemic shock and its base effects, tagged by
    in_pandemic_window) and many sit in small, noisy cells.
  * Encodes geography and industry as integer ids plus codes. One-hot encoding is done at model time.
Categorical encoding note: series ids look like  "35620|44-45|ALL"  (geo code | sector code | sub-sector code).
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from build_monthly_national import std_fsbi_name, latest_dir

OUTLIER_Z = 5.0
EXTREME_MOM, EXTREME_YOY = 25.0, 50.0
GROWTH_SA = ["fsbi_sales_mom_sa", "fsbi_sales_yoy_sa", "fsbi_txn_mom_sa", "fsbi_txn_yoy_sa",
             "fsbi_realsales_mom_sa", "fsbi_realsales_yoy_sa"]


def read_dictionary(data_dir):
    path = data_dir / "FSBI Data Dictionary.xlsx"
    if not path.exists():
        print(f"Warning: {path.name} not found; codes will be blank.")
        return {}, {}, {}, {}
    def sheet(name):
        df = pd.read_excel(path, sheet_name=name, dtype=str)
        df = df.iloc[:, :2].dropna()
        df.columns = ["name", "code"]
        return df
    geo, sec, sub = sheet("Geo"), sheet("Sectors"), sheet("Sub Sectors")
    geo_code_by_name = dict(zip(geo.name, geo.code))            # metros: description -> CBSA code; states: name -> postal
    geo_name_by_code = dict(zip(geo.code, geo.name))            # states: postal code -> state name
    return geo_code_by_name, geo_name_by_code, dict(zip(sec.name, sec.code)), dict(zip(sub.name, sub.code))


def load_source(fsbi_dir):
    frames = []
    for fname, real in (("Non Inflation Adjusted.csv", False), ("Inflation Adjusted.csv", True)):
        df = pd.read_csv(fsbi_dir / fname)
        df["date"] = pd.to_datetime(df["Period"].astype(str), format="%Y%m%d")
        df = df.rename(columns={"Geo": "geo", "Sector Name": "sector", "Sub-Sector Name": "subsector"})
        keep = {c: std_fsbi_name(c, real) for c in df.columns
                if c not in ("Period", "geo", "sector", "subsector", "date")}
        if real:
            keep = {c: n for c, n in keep.items() if n.startswith("fsbi_realsales")}
        frames.append(df.rename(columns=keep)[["date", "geo", "sector", "subsector"] + list(keep.values())])
    merged = frames[0].merge(frames[1], on=["date", "geo", "sector", "subsector"], how="outer", validate="1:1")
    return merged


def add_codes(df, dic, log):
    geo_code_by_name, geo_name_by_code, sec_codes, sub_codes = dic
    def geo_type(g):
        return "national" if g == "US" else "state" if len(g) == 2 else "metro"
    df["geo_type"] = df["geo"].map(geo_type)
    df["geo_code"] = np.where(df["geo_type"] == "metro", df["geo"].map(geo_code_by_name), df["geo"])
    df["geo_name"] = np.where(df["geo_type"] == "state", df["geo"].map(geo_name_by_code),
                              np.where(df["geo_type"] == "national", "United States", df["geo"]))
    df["sector_code"] = df["sector"].map(sec_codes).where(df["sector"] != "ALL", "ALL")
    df["subsector_code"] = df["subsector"].map(sub_codes).where(df["subsector"] != "ALL", "ALL")
    for col, ref in (("geo_code", "geo"), ("sector_code", "sector"), ("subsector_code", "subsector")):
        n_bad = int(df[col].isna().sum())
        if n_bad and dic[0]:
            print(f"Warning: {n_bad} rows have no {col} (names not found in the dictionary).")
            log.append((f"unmapped_{col}", n_bad))
        df[col] = df[col].fillna(df[ref])   # fall back to the name so ids stay unique
    df["level"] = np.where(df["sector"] == "ALL", "total", np.where(df["subsector"] == "ALL", "sector", "subsector"))
    df["series_id"] = df["geo_code"] + "|" + df["sector_code"] + "|" + df["subsector_code"]
    return df


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    root = Path(__file__).resolve().parents[1]
    ap.add_argument("--fsbi-dir")
    ap.add_argument("--out-dir")
    args = ap.parse_args()
    data_dir = root / "data"
    fsbi_dir = Path(args.fsbi_dir) if args.fsbi_dir else latest_dir(data_dir, "FSBI_*")
    out_dir = Path(args.out_dir) if args.out_dir else data_dir / "interim"
    out_dir.mkdir(parents=True, exist_ok=True)
    log = []   # (issue, count)

    df = add_codes(load_source(fsbi_dir), read_dictionary(data_dir), log)
    df = df.sort_values(["series_id", "date"]).reset_index(drop=True)
    n_source_rows = len(df)
    assert not df.duplicated(["series_id", "date"]).any(), "duplicate series/date rows in the source"
    measures = [c for c in df.columns if c.startswith("fsbi_")]
    mom_cols = [c for c in measures if "_mom_" in c]
    yoy_cols = [c for c in measures if "_yoy_" in c]
    idx_cols = [c for c in measures if "_idx_" in c]
    grid_start, grid_end = df["date"].min(), df["date"].max()
    n_grid = (grid_end.year - grid_start.year) * 12 + grid_end.month - grid_start.month + 1

    # ---- 1. placeholder zeros -> missing
    first_row = ~df.duplicated("series_id")
    n_first = int(df.loc[first_row, mom_cols].notna().to_numpy().sum())
    df.loc[first_row, mom_cols] = np.nan
    early = df["date"] < "2020-01-01"
    n_early = int(df.loc[early, yoy_cols].notna().to_numpy().sum())
    df.loc[early, yoy_cols] = np.nan
    log += [("placeholder_mom_first_month_set_missing", n_first), ("placeholder_yoy_2019_set_missing", n_early)]

    # ---- 2. duplicate sub-sector series (exact copies of the sector series)
    parent = df[df["level"] == "sector"][["geo_code", "sector_code", "date"] + idx_cols]
    child = df[df["level"] == "subsector"][["series_id", "geo_code", "sector_code", "date"] + idx_cols]
    m = child.merge(parent, on=["geo_code", "sector_code", "date"], how="left", suffixes=("", "_p"))
    same = np.ones(len(m), dtype=bool)
    for c in idx_cols:
        same &= ((m[c] == m[c + "_p"]) | (m[c].isna() & m[c + "_p"].isna())).to_numpy()
    same &= m[idx_cols[0] + "_p"].notna().to_numpy() | m[idx_cols[0]].isna().to_numpy()
    dup_share = pd.Series(same, index=m["series_id"]).groupby(level=0).mean()
    dup_ids = set(dup_share[dup_share == 1.0].index)
    df["is_duplicate_series"] = df["series_id"].isin(dup_ids)
    log.append(("duplicate_subsector_series", len(dup_ids)))

    # ---- 3. explicit rows for months missing inside a series' life
    rng = df.groupby("series_id")["date"].agg(["min", "max"])
    full = pd.concat([pd.DataFrame({"series_id": sid, "date": pd.date_range(lo, hi, freq="MS")})
                      for sid, (lo, hi) in rng.iterrows()], ignore_index=True)
    attrs = df.drop_duplicates("series_id")[["series_id", "geo", "geo_type", "geo_code", "geo_name", "sector",
                                             "sector_code", "subsector", "subsector_code", "level", "is_duplicate_series"]]
    panel = full.merge(df.drop(columns=[c for c in attrs.columns if c != "series_id"]), on=["series_id", "date"], how="left")
    panel["row_status"] = np.where(panel[idx_cols[0]].isna() & panel[idx_cols[1]].isna(), "gap", "observed")
    panel = panel.merge(attrs, on="series_id", how="left")
    n_gap_rows = int((panel["row_status"] == "gap").sum())
    log.append(("gap_rows_added_inside_series", n_gap_rows))
    # rows that exist in the source but have a blank sales index are still 'observed' rows with a blank
    n_blank_idx = int(((panel["row_status"] == "observed") & panel["fsbi_sales_idx_sa"].isna()).sum())
    log.append(("observed_rows_with_blank_sales_index_sa", n_blank_idx))

    # ---- 4. encoding ids
    dim_geo = attrs[["geo", "geo_code", "geo_name", "geo_type"]].drop_duplicates().sort_values(["geo_type", "geo_code"])
    dim_geo.insert(0, "geo_id", np.arange(1, len(dim_geo) + 1))
    dim_ind = attrs[["sector", "sector_code", "subsector", "subsector_code", "level"]].drop_duplicates() \
        .sort_values(["sector_code", "subsector_code"])
    dim_ind.insert(0, "industry_id", np.arange(1, len(dim_ind) + 1))
    panel = panel.merge(dim_geo[["geo_id", "geo_code"]], on="geo_code", how="left") \
                 .merge(dim_ind[["industry_id", "sector_code", "subsector_code"]], on=["sector_code", "subsector_code"], how="left")

    # ---- 5. outlier flags (flags only)
    panel = panel.sort_values(["series_id", "date"]).reset_index(drop=True)
    g = panel.groupby("series_id")
    z_flag = np.zeros(len(panel), dtype=bool)
    abs_flag = np.zeros(len(panel), dtype=bool)
    for col in GROWTH_SA:
        med = g[col].transform("median")
        dev = (panel[col] - med).abs()
        mad = dev.groupby(panel["series_id"]).transform("median")
        z = (panel[col] - med) / (1.4826 * mad.where(mad > 0))
        z_flag |= (z.abs() > OUTLIER_Z).fillna(False).to_numpy()
        limit = EXTREME_MOM if "_mom_" in col else EXTREME_YOY
        abs_flag |= (panel[col].abs() > limit).fillna(False).to_numpy()
    panel["flag_outlier_z"], panel["flag_extreme_abs"] = z_flag, abs_flag
    # Pandemic shock plus the base effects it left in YoY growth (Mar 2020 - Jun 2022). Real movements, not errors.
    panel["in_pandemic_window"] = panel["date"].between("2020-03-01", "2022-06-01")
    covid = panel["in_pandemic_window"].to_numpy()
    log += [("flag_outlier_z_rows", int(z_flag.sum())), ("flag_extreme_abs_rows", int(abs_flag.sum())),
            ("flag_outlier_z_rows_inside_pandemic_window", int((z_flag & covid).sum())),
            ("flag_outlier_z_rows_outside_pandemic_window", int((z_flag & ~covid).sum())),
            ("flag_extreme_abs_rows_inside_pandemic_window", int((abs_flag & covid).sum())),
            ("flag_extreme_abs_rows_outside_pandemic_window", int((abs_flag & ~covid).sum()))]

    # ---- 6. series catalog
    obs = panel[panel["row_status"] == "observed"]
    cat = attrs.set_index("series_id").join(
        obs.groupby("series_id").agg(n_months=("date", "count"), first_month=("date", "min"), last_month=("date", "max"),
                                     sales_mom_sd=("fsbi_sales_mom_sa", "std")))
    cat["gap_months_inside"] = panel[panel.row_status == "gap"].groupby("series_id").size().reindex(cat.index).fillna(0).astype(int)
    cat["months_before_start"] = ((cat.first_month.dt.year - grid_start.year) * 12 + cat.first_month.dt.month - grid_start.month)
    cat["months_after_end"] = ((grid_end.year - cat.last_month.dt.year) * 12 + grid_end.month - cat.last_month.dt.month)
    cat["coverage_pct"] = (100 * cat["n_months"] / n_grid).round(1)
    cat["n_outlier_rows"] = panel[panel.flag_outlier_z | panel.flag_extreme_abs].groupby("series_id").size() \
        .reindex(cat.index).fillna(0).astype(int)
    cat["usable_full"] = (cat["n_months"] == n_grid) & ~cat["is_duplicate_series"]
    cat = cat.reset_index()
    log += [("series_total", len(cat)), ("series_full_92_months", int((cat.n_months == n_grid).sum())),
            ("series_usable_full_not_duplicate", int(cat.usable_full.sum())),
            ("series_starting_after_first_month", int((cat.months_before_start > 0).sum())),
            ("series_ending_before_last_month", int((cat.months_after_end > 0).sum())),
            ("series_with_gaps_inside", int((cat.gap_months_inside > 0).sum()))]

    # ---- 7. checks
    print("Checks")
    ok = []
    def check(name, cond, detail=""):
        ok.append(bool(cond)); print(f"  {'PASS' if cond else 'FAIL'}  {name}" + (f"  ({detail})" if detail else ""))
    check("no duplicate series/month rows", not panel.duplicated(["series_id", "date"]).any())
    check("all source rows kept", int((panel.row_status == "observed").sum()) == n_source_rows,
          f"{n_source_rows:,} source rows, {n_gap_rows:,} gap rows added")
    check("every series is contiguous month to month",
          (panel.groupby("series_id").size() == cat.set_index("series_id")["n_months"] + cat.set_index("series_id")["gap_months_inside"]).all())
    check("no first-month MoM values remain",
          panel[~panel.duplicated("series_id")][mom_cols].notna().to_numpy().sum() == 0)
    check("no 2019 YoY values remain", panel.loc[panel.date < "2020-01-01", yoy_cols].notna().to_numpy().sum() == 0)
    check("geo ids and industry ids all assigned", panel[["geo_id", "industry_id"]].notna().all().all())
    check("dictionary codes matched every name", not any(k.startswith("unmapped") for k, _ in log))
    nat_path = out_dir / "monthly_national.csv"
    if nat_path.exists():
        nat = pd.read_csv(nat_path, parse_dates=["date"]).set_index("date")
        us = panel[(panel.geo_code == "US") & (panel.level == "total")].set_index("date")
        cols = [c for c in nat.columns if c.startswith("fsbi_")]
        a, b = us[cols].sort_index(), nat[cols].sort_index()
        same_all = ((a - b).abs().fillna(0) < 1e-9).all().all() and (a.isna() == b.isna()).all().all()
        check("US total series matches monthly_national.csv", same_all)
    print(f"\nSeries: {len(cat):,} | full 92 months: {int((cat.n_months == n_grid).sum()):,} | "
          f"duplicates: {len(dup_ids)} | usable (full and not duplicate): {int(cat.usable_full.sum()):,}")

    # ---- 8. write
    cols_front = ["series_id", "date", "geo_id", "industry_id", "geo_type", "level", "row_status",
                  "geo_code", "sector_code", "subsector_code"]
    panel = panel[cols_front + measures + ["is_duplicate_series", "flag_outlier_z", "flag_extreme_abs", "in_pandemic_window"]]
    panel.to_csv(out_dir / "fsbi_panel.csv.gz", index=False, date_format="%Y-%m-%d", float_format="%.4f")
    try:
        panel.to_parquet(out_dir / "fsbi_panel.parquet", index=False)
    except Exception:
        pass   # parquet needs pyarrow; the csv.gz above is always written
    cat.to_csv(out_dir / "fsbi_series_catalog.csv", index=False, date_format="%Y-%m-%d")
    dim_geo.to_csv(out_dir / "dim_geo.csv", index=False)
    dim_ind.to_csv(out_dir / "dim_industry.csv", index=False)
    pd.DataFrame(log, columns=["item", "count"]).to_csv(out_dir / "panel_quality_summary.csv", index=False)
    print(f"\nWrote panel ({len(panel):,} rows x {panel.shape[1]} columns), catalog, dim tables and summary to {out_dir}")
    print(pd.DataFrame(log, columns=["item", "count"]).to_string(index=False))
    if not all(ok):
        raise SystemExit("One or more checks FAILED; see above.")


if __name__ == "__main__":
    main()
