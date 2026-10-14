"""
Phase 1, steps 4-5: release calendar + national monthly table.

Reads   data/FSBI_*/            (the two FSBI CSVs, latest folder)
        data/fred_raw/<date>/   (output of acquire_fred.py, latest folder)
Writes  data/interim/monthly_national.csv   one row per month, FSBI (US, all sectors) + FRED series
        data/interim/quarterly_gdp.csv       GDP kept quarterly (not forward-filled)
        data/interim/release_calendar.csv    when each series' value for each month became available
        data/interim/release_lag_summary.csv typical publication lag per series
        data/interim/data_quality_log.csv    every blank, placeholder or not-yet-published cell

Run from the project folder:   python src/build_monthly_national.py
Options: --fsbi-dir PATH  --fred-dir PATH  --out-dir PATH

How "available date" is decided
  observed  any series with a *_vintages.csv file (PCE and CPI families, PCE components, unemployment,
            retail sales): the first date FRED's archive (ALFRED) shows a real value for that month.
  confirmed_by_fiserv  FSBI: the 1st of the following month (Fiserv, Sep 25, 2026); FSBI_LAG_DAYS below.
  assumed   everything else (and unemployment / retail sales if their vintage files are missing):
            month end + a fixed lag from ASSUMED_LAG_DAYS below. These are typical release timings,
            not measured; edit the numbers if Fiserv or the agencies say otherwise.
The purpose is to stop a model from using a number before it was published.
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

# ---------------------------------------------------------------- assumptions
FSBI_LAG_DAYS = 1                # CONFIRMED by Fiserv (Sep 25, 2026): published on the 1st of the following month.
GDP_LAG_DAYS = 30                # advance estimate, about a month after quarter end
ASSUMED_LAG_DAYS = {             # days after the end of the reference month
    "UNRATE": 7,                 # jobs report, first Friday of the next month
    "RSAFS": 17,                 # advance retail sales, mid next month
    "UMCSENT": 28,               # FRED posted July's value by Aug 28 but had no August value on Sep 24
    "FEDFUNDS": 1,               # monthly average, known at month end
    "GS10": 1,                   # monthly average, known at month end
}
OBSERVED = ["PCE", "PCEPI", "PCEPILFE", "CPIAUCSL", "CPILFESL"]   # targets; dates always come from vintage files
FOLLOWS_PCE = ["PCEDG", "PCEND", "PCES", "PCEC96"]                # same BEA release as PCE (own vintages if present)
MONTHLY_FRED = OBSERVED + FOLLOWS_PCE + list(ASSUMED_LAG_DAYS)
# ----------------------------------------------------------------------------


def month_end(ts):
    return ts + pd.offsets.MonthEnd(0)


def latest_dir(parent, pattern="*"):
    dirs = sorted(p for p in parent.glob(pattern) if p.is_dir())
    if not dirs:
        raise SystemExit(f"No folder matching {pattern} in {parent}")
    return dirs[-1]


def std_fsbi_name(col, real):
    """'Sales MOM % - SA' -> fsbi_sales_mom_sa ; 'Real Sales Index - NSA' -> fsbi_realsales_idx_nsa"""
    c = " ".join(col.split()).lower()
    adj = "nsa" if c.endswith("nsa") else "sa"
    measure = "idx" if "index" in c else "mom" if "mom" in c else "yoy"
    if c.startswith("real"):
        what = "realsales"
    elif "transaction" in c:
        what = "txn"
    else:
        what = "sales"
    return f"fsbi_{what}_{measure}_{adj}"


def load_fsbi_national(fsbi_dir, log):
    frames = []
    for fname, real in (("Non Inflation Adjusted.csv", False), ("Inflation Adjusted.csv", True)):
        df = pd.read_csv(fsbi_dir / fname)
        df["date"] = pd.to_datetime(df["Period"].astype(str), format="%Y%m%d")
        nat = df[(df.Geo == "US") & (df["Sector Name"] == "ALL") & (df["Sub-Sector Name"] == "ALL")].copy()
        if nat["date"].duplicated().any():
            raise SystemExit(f"Duplicate national rows in {fname}")
        keep = {c: std_fsbi_name(c, real) for c in nat.columns
                if c not in ("Period", "Geo", "Sector Name", "Sub-Sector Name", "date")}
        if real:   # the transaction columns are identical in both files; keep the real-sales ones only
            keep = {c: n for c, n in keep.items() if n.startswith("fsbi_realsales")}
        frames.append(nat.set_index("date")[list(keep)].rename(columns=keep))
    fsbi = pd.concat(frames, axis=1).sort_index()

    # 2019 growth rates are placeholder zeros (no prior period); January 2019 MoM likewise.
    for col in fsbi.columns:
        if col.split("_")[2] == "yoy":
            mask = fsbi.index < "2020-01-01"
        elif col.split("_")[2] == "mom":
            mask = fsbi.index == "2019-01-01"
        else:
            continue
        for d in fsbi.index[mask & fsbi[col].notna()]:
            log.append((col, d, "placeholder_zero_set_to_missing"))
        fsbi.loc[mask, col] = np.nan
    return fsbi


def load_fred(fred_dir, grid, log):
    out = {}
    for sid in MONTHLY_FRED:
        s = pd.read_csv(fred_dir / f"{sid}.csv", parse_dates=["date"]).set_index("date")["value"]
        last = s.index.max()
        for d in s.index[s.isna()]:
            log.append((sid.lower(), d, "missing_in_source"))
        s = s.reindex(grid)
        for d in grid[grid > last]:
            log.append((sid.lower(), d, "not_yet_published"))
        out[sid.lower()] = s
    return pd.DataFrame(out)


def first_release_dates(fred_dir, sid):
    """First date each month's value appeared with a real (non-blank) number, from ALFRED vintages."""
    v = pd.read_csv(fred_dir / f"{sid}_vintages.csv", parse_dates=["date", "realtime_start"])
    return v[v["value"].notna()].groupby("date")["realtime_start"].min()


def has_vintage(fred_dir, sid):
    return (fred_dir / f"{sid}_vintages.csv").exists()


def build_calendar(fred_dir, grid, monthly):
    rows = []
    def add(sid, d, avail, basis):
        rows.append({"series_id": sid, "ref_period": d, "available_date": avail, "basis": basis,
                     "lag_days": (avail - month_end(d)).days if pd.notna(avail) else np.nan})
    for d in grid:
        add("FSBI", d, month_end(d) + pd.Timedelta(days=FSBI_LAG_DAYS), "confirmed_by_fiserv")
    pce_first = first_release_dates(fred_dir, "PCE")
    for sid in MONTHLY_FRED:
        if sid in OBSERVED or has_vintage(fred_dir, sid):
            first = first_release_dates(fred_dir, sid)
            for d in grid:
                add(sid, d, first.get(d, pd.NaT), "observed_first_release" if d in first.index else "not_available")
        elif sid in FOLLOWS_PCE:
            for d in grid:
                has = pd.notna(monthly.loc[d, sid.lower()])
                add(sid, d, pce_first.get(d, pd.NaT) if has else pd.NaT, "same_release_as_PCE" if has else "not_available")
        else:
            lag = ASSUMED_LAG_DAYS[sid]
            for d in grid:
                has = pd.notna(monthly.loc[d, sid.lower()])
                add(sid, d, month_end(d) + pd.Timedelta(days=lag) if has else pd.NaT, "assumed" if has else "not_available")
    cal = pd.DataFrame(rows)
    summary = (cal[cal.lag_days.notna()].groupby(["series_id", "basis"])["lag_days"]
               .agg(n="count", min="min", median="median", max="max").reset_index())
    return cal, summary


def run_checks(fsbi, monthly, fred_dir, grid):
    results = []
    def check(name, ok, detail=""):
        results.append(ok)
        print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  ({detail})" if detail else ""))
    check("monthly grid is contiguous and unique",
          grid.is_unique and (grid == pd.date_range(grid.min(), grid.max(), freq="MS")).all(), f"{len(grid)} months")
    # FSBI growth rates recompute from the levels
    for lvl, mom, yoy in (("fsbi_sales_idx_sa", "fsbi_sales_mom_sa", "fsbi_sales_yoy_sa"),
                          ("fsbi_realsales_idx_sa", "fsbi_realsales_mom_sa", "fsbi_realsales_yoy_sa")):
        d1 = (fsbi[lvl].pct_change(fill_method=None) * 100 - fsbi[mom]).abs().max()
        d12 = (fsbi[lvl].pct_change(12, fill_method=None) * 100 - fsbi[yoy]).abs().max()
        check(f"{lvl}: MoM and YoY recompute from levels", d1 < 0.05 and d12 < 0.05, f"max diff {d1:.3f} / {d12:.3f}")
    check("FSBI national has no unexpected blanks",
          int(fsbi.drop(columns=[c for c in fsbi if c.split('_')[2] in ('mom', 'yoy')]).isna().sum().sum()) == 0)
    # FRED files agree with the current (open-ended) vintage
    for sid in [x for x in MONTHLY_FRED if has_vintage(fred_dir, x)]:
        v = pd.read_csv(fred_dir / f"{sid}_vintages.csv", parse_dates=["date"])
        cur = v[v.realtime_end == "9999-12-31"].set_index("date")["value"]
        base = monthly[sid.lower()].dropna()
        both = base.index.intersection(cur.index)
        check(f"{sid}: latest vintage equals saved series", (base.loc[both] - cur.loc[both].astype(float)).abs().max() < 1e-9,
              f"{len(both)} months")
    return all(results)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    root = Path(__file__).resolve().parents[1]
    ap.add_argument("--fsbi-dir")
    ap.add_argument("--fred-dir")
    ap.add_argument("--out-dir")
    args = ap.parse_args()
    fsbi_dir = Path(args.fsbi_dir) if args.fsbi_dir else latest_dir(root / "data", "FSBI_*")
    fred_dir = Path(args.fred_dir) if args.fred_dir else latest_dir(root / "data" / "fred_raw")
    out_dir = Path(args.out_dir) if args.out_dir else root / "data" / "interim"
    out_dir.mkdir(parents=True, exist_ok=True)
    print(f"FSBI folder: {fsbi_dir.name}\nFRED folder: {fred_dir.name}\n")

    log = []
    fsbi = load_fsbi_national(fsbi_dir, log)
    grid = fsbi.index
    fred = load_fred(fred_dir, grid, log)
    monthly = fsbi.join(fred)
    monthly.index.name = "date"

    cal, summary = build_calendar(fred_dir, grid, monthly)

    gdp = pd.read_csv(fred_dir / "GDPC1.csv", parse_dates=["date"]).rename(columns={"date": "quarter_start", "value": "gdpc1"})
    gdp["quarter_end"] = gdp["quarter_start"] + pd.offsets.QuarterEnd(0)
    gdp["available_date_assumed"] = gdp["quarter_end"] + pd.Timedelta(days=GDP_LAG_DAYS)
    if has_vintage(fred_dir, "GDPC1"):
        first_gdp = first_release_dates(fred_dir, "GDPC1")
        gdp["available_date"] = gdp["quarter_start"].map(first_gdp)
        gdp["basis"] = np.where(gdp["available_date"].notna(), "observed_first_release", "not_available")
    else:
        gdp["available_date"], gdp["basis"] = gdp["available_date_assumed"], "assumed"

    ok = run_checks(fsbi, monthly, fred_dir, grid)

    monthly.to_csv(out_dir / "monthly_national.csv")
    gdp.to_csv(out_dir / "quarterly_gdp.csv", index=False)
    cal.to_csv(out_dir / "release_calendar.csv", index=False, date_format="%Y-%m-%d")
    summary.to_csv(out_dir / "release_lag_summary.csv", index=False)
    pd.DataFrame(log, columns=["column", "date", "issue"]).sort_values(["issue", "column", "date"]) \
        .to_csv(out_dir / "data_quality_log.csv", index=False, date_format="%Y-%m-%d")

    print(f"\nWrote 5 files to {out_dir}")
    print(f"monthly_national: {monthly.shape[0]} months x {monthly.shape[1]} columns, "
          f"{grid.min():%Y-%m} to {grid.max():%Y-%m}")
    print("\nTypical publication lag (days after month end):")
    print(summary.to_string(index=False))
    if not ok:
        raise SystemExit("One or more checks FAILED; see above.")


if __name__ == "__main__":
    main()
