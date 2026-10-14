"""
Phase 1, step 8: feature engineering (lags, growth rates, moving averages, implied price index).

Reads   data/interim/monthly_national.csv, fsbi_panel.csv.gz, release_calendar.csv, quarterly_gdp.csv
        data/fred_raw/<date>/*_vintages.csv     (revision history; used wherever a vintage file exists)
Writes  data/processed/features_cpi_day05.csv   one row per TARGET month t, forecast made on day 5 of the next month
                                                targets: CPIAUCSL, CPILFESL
        data/processed/features_pce_day19.csv   same, forecast made on day 19 of the next month
                                                targets: PCE, PCEPI, PCEPILFE
        data/processed/feature_dictionary.csv   every column: family, meaning, timing rule, leakage and SA-revision flags
        data/interim/fsbi_panel_features.csv.gz FSBI-derived features for every geography/industry series

Run from the project folder:   python src/build_features.py        (after build_monthly_national.py and build_panel.py)
Options: --cpi-day 5  --pce-day 19  --fred-dir PATH

WHY TWO TABLES
  CPI for month t comes out about 12 days after the month ends (10-24 observed); PCE about 29 days after (20-83).
  One forecast date cannot serve both: on day 5 nothing about month t's prices is known, so the CPI forecast is a
  genuine nowcast, but by day 19 CPI(t) is public and the PCE forecast should use it. So there are two tables, each
  with its own forecast (origin) date and its own targets, and each uses only what was public by that date.

THE TIMING RULE
  A row is one target month t. The forecast is made at ORIGIN = end of month t + N days. A feature may use a value only
  if it was published by then.
    * Any series with a *_vintages.csv file (PCE and CPI families, PCE components, unemployment, retail sales, GDP)
      is read AS PUBLISHED on the origin date, including the revisions known by then. Today's revised numbers are
      never used for features.
    * Series without vintage files (UMCSENT, FEDFUNDS, GS10, and anything whose vintage file is missing) use current
      data plus an ASSUMED release lag (release_calendar.csv). A note is printed when that fallback is used.
    * For each macro series the smallest lag that is available in at least 90% of months is used (a lag that would be
      blank in many months is dropped, so a feature is never available in some months and not in others).
    * Every rolling window is trailing. Nothing is scaled here (do that on training data only).
  Targets are given two ways: from the latest data ("_latest") and as first published ("_first").

TWO FLAGS IN feature_dictionary.csv
  leakage_risk    high = the feature for month t itself may contain CPI(t) (FSBI's "real" index is deflated with CPI;
                  the implied price index tracks CPI YoY within 0.15 pp). That is a leak only in the day-5 CPI table,
                  because CPI(t) is not public yet. In the day-19 table CPI(t) is public, so the same features are
                  merely redundant with the CPI lag-0 feature.
  sa_revision_risk  yes = the feature uses a seasonally adjusted FSBI series. Seasonal adjustment rewrites history
                  every time factors are re-estimated and we only have today's version, so backtests on these features
                  may look better than a live forecast would have. The NSA YoY features are the robustness check.
"""
import argparse
import re
from pathlib import Path

import numpy as np
import pandas as pd

from build_monthly_national import ASSUMED_LAG_DAYS, FOLLOWS_PCE, OBSERVED, latest_dir, month_end

LAGS = (1, 2, 3)
FSBI_MEASURES = ["sales", "realsales", "txn", "implied"]
NSA_MEASURES = ["sales", "txn"]
MIN_SHARE = 0.90          # a lag must be available in this share of months to be used
CONFIGS = [
    {"key": "cpi", "day": "cpi_day", "targets": ["CPIAUCSL", "CPILFESL"], "default_day": 5},
    {"key": "pce", "day": "pce_day", "targets": ["PCE", "PCEPI", "PCEPILFE"], "default_day": 19},
]
DICT_ROWS = []


def reg(table, name, family, desc, timing, risk=None):
    DICT_ROWS.append({"table": table, "column": name, "family": family, "description": desc,
                      "timing_rule": timing, "risk_override": risk})


def pct(a, b):
    return (a / b - 1) * 100 if pd.notna(a) and pd.notna(b) and b != 0 else np.nan


def back(t, k):
    return t - pd.DateOffset(months=k)


# ------------------------------------------------------------------ real-time values
class Source:
    """A FRED series that can be asked: what was the value for period `ref` as of date `as_of`?
    Uses the revision history when a vintage file exists, otherwise current data + the release calendar."""

    def __init__(self, sid, fred_dir, cur, avail):
        self.sid = sid
        f = fred_dir / f"{sid}_vintages.csv"
        self.mode = "vintage" if f.exists() else "current"
        if self.mode == "vintage":
            v = pd.read_csv(f, parse_dates=["date", "realtime_start"])
            v["realtime_end"] = pd.to_datetime(v["realtime_end"].replace("9999-12-31", "2200-01-01"))
            self.rows = {d: list(zip(g.realtime_start, g.realtime_end, g.value)) for d, g in v.groupby("date")}
        else:
            self.cur, self.avail = cur, avail

    def asof(self, ref, as_of):
        if self.mode == "vintage":
            for rs, re_, val in self.rows.get(ref, []):
                if rs <= as_of <= re_:
                    return val
            return np.nan
        a = self.avail.get(ref, pd.NaT)
        return self.cur.get(ref, np.nan) if pd.notna(a) and a <= as_of else np.nan

    def first(self, ref):
        """(date first published with a real number, that number)."""
        if self.mode == "vintage":
            good = [(rs, val) for rs, _, val in self.rows.get(ref, []) if pd.notna(val)]
            return min(good) if good else (pd.NaT, np.nan)
        a = self.avail.get(ref, pd.NaT)
        return (a, self.cur.get(ref, np.nan)) if pd.notna(a) else (pd.NaT, np.nan)

    def available(self, ref):
        return self.first(ref)[0]


# ------------------------------------------------------------------ FSBI-derived features
def add_implied(df, by=None):
    """Implied price index = nominal SA sales index / real SA sales index x 100, with its growth rates."""
    out = df.copy()
    out["fsbi_implied_idx_sa"] = out["fsbi_sales_idx_sa"] / out["fsbi_realsales_idx_sa"] * 100
    for kind, n in (("mom", 1), ("yoy", 12)):
        col = out.groupby(by)["fsbi_implied_idx_sa"] if by else out["fsbi_implied_idx_sa"]
        out[f"fsbi_implied_{kind}_sa"] = col.pct_change(n, fill_method=None) * 100
    return out


def fsbi_features(df, by):
    """Lags 1-3, trailing 3- and 6-month means of MoM and a 3-month change in YoY for each SA measure, plus the
    NSA YoY set (lags, 3-month mean, 3-month change) for sales and transactions. Returns (frame, specs)."""
    g = df.groupby(by) if by else None
    shift = (lambda c, k: g[c].shift(k)) if g is not None else (lambda c, k: df[c].shift(k))
    roll = (lambda c, w: g[c].rolling(w, min_periods=w).mean().reset_index(level=0, drop=True)) if g is not None \
        else (lambda c, w: df[c].rolling(w, min_periods=w).mean())
    out, specs = {}, []
    for m in FSBI_MEASURES:
        for kind in ("mom", "yoy"):
            col = f"fsbi_{m}_{kind}_sa"
            for k in LAGS:
                out[f"{col}_l{k}"] = shift(col, k)
                specs.append((f"{col}_l{k}", "FSBI lag", f"{m} {kind.upper()} % (SA), {k} month(s) earlier",
                              "known at origin (FSBI for month t is published first)"))
        for w in (3, 6):
            col = f"fsbi_{m}_mom_sa"
            out[f"{col}_ma{w}"] = roll(col, w)
            specs.append((f"{col}_ma{w}", "FSBI moving average", f"trailing {w}-month mean of {m} MoM % (SA), ending month t",
                          "trailing window, known at origin"))
        out[f"fsbi_{m}_yoy_sa_chg3"] = df[f"fsbi_{m}_yoy_sa"] - shift(f"fsbi_{m}_yoy_sa", 3)
        specs.append((f"fsbi_{m}_yoy_sa_chg3", "FSBI change", f"{m} YoY % (SA) minus its value 3 months earlier", "trailing, known at origin"))
    for m in NSA_MEASURES:
        col = f"fsbi_{m}_yoy_nsa"
        for k in LAGS:
            out[f"{col}_l{k}"] = shift(col, k)
            specs.append((f"{col}_l{k}", "FSBI NSA lag", f"{m} YoY % (NOT seasonally adjusted), {k} month(s) earlier",
                          "known at origin; unaffected by seasonal-factor revisions"))
        out[f"{col}_ma3"] = roll(col, 3)
        specs.append((f"{col}_ma3", "FSBI NSA moving average", f"trailing 3-month mean of {m} YoY % (NSA), ending month t", "trailing window, known at origin"))
        out[f"{col}_chg3"] = df[col] - shift(col, 3)
        specs.append((f"{col}_chg3", "FSBI NSA change", f"{m} YoY % (NSA) minus its value 3 months earlier", "trailing, known at origin"))
    return pd.DataFrame(out, index=df.index), specs


def leakage_risk(row, cpi_t_known):
    """high = may contain CPI(t), which is not public at the origin (see module docstring)."""
    col, fam = row.column, row.family
    if isinstance(row.risk_override, str):
        return row.risk_override
    if fam == "target":
        return "n/a (target)"
    if fam in ("id", "calendar"):
        return "none"
    if col.startswith("fsbi_") and ("realsales" in col or "implied" in col):
        if row.table == "fsbi_panel_features" or not cpi_t_known[row.table]:
            return "low" if re.search(r"_l[1-9]$", col) else "high"
        return "low"           # CPI(t) is public at this origin: redundant with the CPI lag-0 feature, not a leak
    return "low"


def sa_revision_risk(row):
    if row.family in ("target", "id", "calendar"):
        return "not applicable"
    fsbi_like = row.column.startswith(("fsbi_", "state_", "sec_"))
    return "yes" if fsbi_like and re.search(r"(^|_)sa(_|$)", row.column) else "no"


# ------------------------------------------------------------------ one table
def build_table(cfg, day, ctx):
    nat, grid, cal_i = ctx["nat"], ctx["grid"], ctx["cal_i"]
    src, fred_dir = ctx["src"], ctx["fred_dir"]
    T = f"features_{cfg['key']}_day{day:02d}"
    origin = pd.Series([month_end(t) + pd.Timedelta(days=day) for t in grid], index=grid)
    eval_idx = grid[15:]          # months with enough history for every lag and YoY; used for availability shares
    used = []                      # (column, series, lag k) for the timing check
    feat = pd.DataFrame(index=grid)
    cols = {}

    def add(name, values, family, desc, timing, risk=None, keep=True):
        if keep:
            cols[name] = pd.Series(values, index=grid, dtype=float)
            reg(T, name, family, desc, timing, risk)

    def vals(s, k):
        return pd.Series([src[s].asof(back(t, k), o) for t, o in origin.items()], index=grid)

    def share(series):
        return float(series.loc[eval_idx].notna().mean())

    def pick_k(s, kmax=3):
        for k in range(kmax + 1):
            if share(vals(s, k)) >= MIN_SHARE:
                return k
        return None

    feat["origin_date"] = origin
    feat["month_of_year"] = grid.month
    feat["in_pandemic_window"] = ((grid >= "2020-03-01") & (grid <= "2022-06-01")).astype(int)
    reg(T, "origin_date", "id", f"date the forecast is made: end of month t + {day} days", "definition")
    reg(T, "month_of_year", "calendar", "calendar month of t (1-12); one-hot encode at model time", "known")
    reg(T, "in_pandemic_window", "calendar", "1 if t is between Mar 2020 and Jun 2022", "known")

    # ---- targets
    for s in cfg["targets"]:
        c = s.lower()
        for kind, n in (("mom", 1), ("yoy", 12)):
            add(f"y_{c}_{kind}_latest", nat[c].pct_change(n, fill_method=None) * 100, "target",
                f"{s} {kind.upper()} % change for month t, using the latest (revised) data", "TARGET, not a feature")
        fm, fy = [], []
        for t in grid:
            when, v1 = src[s].first(t)
            if pd.isna(when):
                fm.append(np.nan); fy.append(np.nan); continue
            fm.append(pct(v1, src[s].asof(back(t, 1), when)))
            fy.append(pct(v1, src[s].asof(back(t, 12), when)))
        add(f"y_{c}_mom_first", fm, "target", f"{s} MoM % for month t as first published (previous month as known that day)", "TARGET, not a feature")
        add(f"y_{c}_yoy_first", fy, "target", f"{s} YoY % for month t as first published", "TARGET, not a feature")

    # ---- FSBI at month t + lags / averages (SA and NSA)
    nat_i = ctx["nat_i"]
    for m in FSBI_MEASURES:
        for kind in ("mom", "yoy"):
            c = f"fsbi_{m}_{kind}_sa"
            add(c, nat_i[c], "FSBI",
                f"{m} {kind.upper()} % (SA), national, month t" + (" (implied price index = nominal / real x 100)" if m == "implied" else ""),
                "known at origin (FSBI released on the 1st of the following month, confirmed by Fiserv)" + ("; real-index timing UNCONFIRMED" if m in ("realsales", "implied") else ""))
    for m in NSA_MEASURES:
        c = f"fsbi_{m}_yoy_nsa"
        add(c, nat_i[c], "FSBI NSA", f"{m} YoY % (NOT seasonally adjusted), national, month t", "known at origin (FSBI released on the 1st of the following month, confirmed by Fiserv)")
    for name, ser in ctx["nat_feat"].items():
        cols[name] = ser
    for spec in ctx["nat_specs"]:
        reg(T, *spec)

    # ---- PCE / CPI families: lag k as published at the origin
    dropped = []
    for s in OBSERVED:
        c = s.lower()
        for k in range(0, 4):
            now = vals(s, k)
            mom = pd.Series([pct(now[t], src[s].asof(back(t, k + 1), o)) for t, o in origin.items()], index=grid)
            if share(mom) < MIN_SHARE:
                dropped.append(f"{c}_l{k}")
                continue
            yoy = pd.Series([pct(now[t], src[s].asof(back(t, k + 12), o)) for t, o in origin.items()], index=grid)
            add(f"{c}_mom_l{k}", mom, "PCE/CPI lag", f"{s} MoM % for month t-{k}, as published on the origin date", "real-time vintage")
            add(f"{c}_yoy_l{k}", yoy, "PCE/CPI lag", f"{s} YoY % for month t-{k}, as published on the origin date", "real-time vintage")
            used += [(f"{c}_mom_l{k}", s, k), (f"{c}_yoy_l{k}", s, k)]
    print(f"  {T}: PCE/CPI lags not yet public in >{round((1 - MIN_SHARE) * 100)}% of months, dropped: {', '.join(dropped) or 'none'}")

    # ---- PCE components (same release as PCE): earliest usable lag
    for s in FOLLOWS_PCE:
        k = pick_k(s)
        if k is None:
            continue
        c, now = s.lower(), vals(s, k)
        add(f"{c}_mom_l{k}", [pct(now[t], src[s].asof(back(t, k + 1), o)) for t, o in origin.items()], "PCE component",
            f"{s} MoM % for month t-{k}, as published on the origin date", f"{src[s].mode}; same BEA release as PCE")
        add(f"{c}_yoy_l{k}", [pct(now[t], src[s].asof(back(t, k + 12), o)) for t, o in origin.items()], "PCE component",
            f"{s} YoY % for month t-{k}, as published on the origin date", f"{src[s].mode}; same BEA release as PCE")
        used += [(f"{c}_mom_l{k}", s, k), (f"{c}_yoy_l{k}", s, k)]

    # ---- other macro: earliest lag usable at the origin
    km = {}
    def macro_note(s, k):
        how = "real-time vintages" if src[s].mode == "vintage" else \
            f"current data with ASSUMED release lag of {ASSUMED_LAG_DAYS.get(s, '?')} days"
        return f"{how}; earliest usable lag = {k}"
    for s in ("UNRATE", "UMCSENT", "RSAFS", "FEDFUNDS", "GS10"):
        km[s] = pick_k(s)
        k = km[s]
        if k is None:
            print(f"  {T}: {s} has no usable lag, skipped")
            continue
        c, l0, l1 = s.lower(), vals(s, k), vals(s, k + 1)
        note = macro_note(s, k)
        if s == "UNRATE":
            add(f"unrate_l{k}", l0, "macro", f"unemployment rate, month t-{k}", note)
            add(f"unrate_chg1_l{k}", l0 - l1, "macro", f"1-month change in unemployment rate, month t-{k}", note)
            add(f"unrate_chg3_l{k}", l0 - vals(s, k + 3), "macro", f"3-month change in unemployment rate, month t-{k}", note)
        elif s == "UMCSENT":
            add(f"umcsent_l{k}", l0, "macro", f"consumer sentiment, month t-{k}", note)
            add(f"umcsent_chg1_l{k}", l0 - l1, "macro", f"1-month change in consumer sentiment, month t-{k}", note)
        elif s == "RSAFS":
            add(f"rsafs_mom_l{k}", (l0 / l1 - 1) * 100, "macro", f"retail sales MoM %, month t-{k}", note)
            add(f"rsafs_yoy_l{k}", (l0 / vals(s, k + 12) - 1) * 100, "macro", f"retail sales YoY %, month t-{k}", note)
        else:
            add(f"{c}_l{k}", l0, "macro", f"{s} level, month t-{k}", note)
            add(f"{c}_chg3_l{k}", l0 - vals(s, k + 3), "macro", f"3-month change in {s}, month t-{k}", note)
        used += [(n, s, k) for n in cols if n.startswith(c + "_")]
    if km.get("GS10") is not None and km.get("FEDFUNDS") is not None:
        k = max(km["GS10"], km["FEDFUNDS"])
        add(f"spread_10y_ff_l{k}", vals("GS10", k) - vals("FEDFUNDS", k), "macro", f"10-year Treasury minus fed funds, month t-{k}",
            "current data with assumed release lags")
        used += [(f"spread_10y_ff_l{k}", "GS10", k), (f"spread_10y_ff_l{k}", "FEDFUNDS", k)]

    # ---- GDP: latest quarter published by the origin date, as published then
    g = src["GDPC1"]
    quarters = ctx["gdp"]["quarter_start"].tolist()
    q_avail = {q: g.available(q) for q in quarters}
    qoq, yoyg, age = [], [], []
    for t, o in origin.items():
        ok = [q for q in quarters if pd.notna(q_avail[q]) and q_avail[q] <= o]
        if not ok:
            qoq.append(np.nan); yoyg.append(np.nan); age.append(np.nan); continue
        q = max(ok)
        v0, v1, v4 = g.asof(q, o), g.asof(back(q, 3), o), g.asof(back(q, 12), o)
        qoq.append(((v0 / v1) ** 4 - 1) * 100 if pd.notna(v0) and pd.notna(v1) else np.nan)
        yoyg.append(pct(v0, v4))
        qe = q + pd.offsets.QuarterEnd(0)
        age.append((t.year - qe.year) * 12 + t.month - qe.month)
    gnote = ("real-time vintages (first release + revisions known at the origin)" if g.mode == "vintage"
             else "ASSUMED advance estimate 30 days after quarter end; later revisions NOT modeled")
    grisk = "low" if g.mode == "vintage" else "medium"
    add("gdp_qoq_ann", qoq, "macro (quarterly)", "annualized quarter-on-quarter real GDP growth, latest quarter published by the origin", gnote, grisk)
    add("gdp_yoy", yoyg, "macro (quarterly)", "year-on-year real GDP growth, latest quarter published by the origin", gnote, grisk)
    add("gdp_quarter_age_months", age, "macro (quarterly)", "months between the end of that latest quarter and month t", gnote, grisk)

    # ---- breadth and sector detail (FSBI timing)
    for name, ser in ctx["extra"].items():
        cols[name] = ser.reindex(grid)
    for spec in ctx["extra_specs"]:
        reg(T, *spec)

    feat = pd.concat([feat, pd.DataFrame(cols)], axis=1)
    # record availability share in the dictionary
    for r in DICT_ROWS:
        if r["table"] == T:
            r["share_nonblank"] = round(float(feat[r["column"]].loc[eval_idx].notna().mean()), 3) if r["column"] in feat else np.nan
    cpi_known = share(vals("CPIAUCSL", 0))
    return T, feat, origin, used, cpi_known


# ------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    root = Path(__file__).resolve().parents[1]
    ap.add_argument("--fred-dir")
    ap.add_argument("--cpi-day", type=int, default=5, help="origin day of the next month for the CPI table (default 5)")
    ap.add_argument("--pce-day", type=int, default=19, help="origin day of the next month for the PCE table (default 19)")
    args = ap.parse_args()
    interim, processed = root / "data" / "interim", root / "data" / "processed"
    processed.mkdir(parents=True, exist_ok=True)
    fred_dir = Path(args.fred_dir) if args.fred_dir else latest_dir(root / "data" / "fred_raw")
    print(f"FRED folder: {fred_dir.name}")

    nat = pd.read_csv(interim / "monthly_national.csv", parse_dates=["date"]).set_index("date")
    cal = pd.read_csv(interim / "release_calendar.csv", parse_dates=["ref_period", "available_date"])
    panel = pd.read_csv(interim / "fsbi_panel.csv.gz", parse_dates=["date"])
    gdp = pd.read_csv(interim / "quarterly_gdp.csv", parse_dates=["quarter_start", "quarter_end", "available_date_assumed"])
    grid = nat.index
    cal_i = cal.set_index(["series_id", "ref_period"])["available_date"]

    # sources: vintage files where present, else current data + calendar
    src = {}
    for s in OBSERVED + FOLLOWS_PCE + list(ASSUMED_LAG_DAYS):
        av = cal[cal.series_id == s].set_index("ref_period")["available_date"]
        src[s] = Source(s, fred_dir, nat[s.lower()], av)
    gdp_cur = gdp.set_index("quarter_start")["gdpc1"]
    gdp_av = gdp.set_index("quarter_start")["available_date_assumed"]
    src["GDPC1"] = Source("GDPC1", fred_dir, gdp_cur, gdp_av)
    for s in OBSERVED:
        if src[s].mode != "vintage":
            raise SystemExit(f"{s}_vintages.csv is required (it is the target); rerun acquire_fred.py")
    fallback = [s for s, x in src.items() if x.mode == "current"]
    print("Real-time vintages used for: " + ", ".join(s for s, x in src.items() if x.mode == "vintage"))
    if fallback:
        print("NOTE: current data + assumed release lags used for: " + ", ".join(fallback)
              + "  (rerun acquire_fred.py to pull vintages for the ones that have them available)")

    # shared, table-independent pieces (computed once)
    nat_i = add_implied(nat)
    nat_feat, nat_specs = fsbi_features(nat_i, None)
    extra, extra_specs = {}, []
    st = panel[(panel.geo_type == "state") & (panel.level == "total") & (panel.row_status == "observed")]
    for m in ("sales_yoy_sa", "sales_mom_sa"):
        p = st.pivot(index="date", columns="series_id", values=f"fsbi_{m}")
        for name, ser in (("mean", p.mean(axis=1)), ("std", p.std(axis=1)), ("pos_share", (p > 0).where(p.notna()).mean(axis=1))):
            extra[f"state_{m}_{name}"] = ser
            extra_specs.append((f"state_{m}_{name}", "FSBI breadth", f"{name.replace('_', ' ')} of {m} across the 50 state total series (equal-weighted; no sales weights available)", "known at origin"))
    sec = panel[(panel.geo_code == "US") & (panel.level == "sector") & (panel.row_status == "observed")]
    for m in ("sales_yoy_sa", "sales_mom_sa"):
        p = sec.pivot(index="date", columns="sector_code", values=f"fsbi_{m}")
        for code in p.columns:
            c = f"sec_{code.replace('-', '_')}_{m}"
            extra[c] = p[code]
            extra_specs.append((c, "FSBI sector", f"US sector NAICS {code}: {m} (some sectors have blank months)", "known at origin"))
    ctx = dict(nat=nat, nat_i=nat_i, nat_feat=nat_feat, nat_specs=nat_specs, extra=extra, extra_specs=extra_specs,
               grid=grid, cal_i=cal_i, src=src, fred_dir=fred_dir, gdp=gdp)

    tables, cpi_known = {}, {}
    print("\nBuilding tables")
    for cfg in CONFIGS:
        day = getattr(args, cfg["day"])
        T, feat, origin, used, ck = build_table(cfg, day, ctx)
        tables[T] = (cfg, day, feat, origin, used)
        cpi_known[T] = ck >= 0.95
        print(f"  {T}: origin day {day}, {feat.shape[1]} columns; CPI(t) public at the origin in {ck:.0%} of months")

    # panel features (every geography / industry series), once
    pf_base = panel[["series_id", "date", "is_duplicate_series", "row_status"] + [c for c in panel.columns if c.startswith("fsbi_")]] \
        .sort_values(["series_id", "date"]).reset_index(drop=True)
    pf = add_implied(pf_base, by="series_id")
    pf_feat, pf_specs = fsbi_features(pf, "series_id")
    for spec in pf_specs:
        reg("fsbi_panel_features", *spec)
    pf_out = pd.concat([pf[["series_id", "date", "row_status", "is_duplicate_series", "fsbi_implied_idx_sa", "fsbi_implied_mom_sa", "fsbi_implied_yoy_sa"]], pf_feat], axis=1)
    for c, d in (("fsbi_implied_idx_sa", "implied price index = nominal SA sales index / real SA sales index x 100"),
                 ("fsbi_implied_mom_sa", "MoM % of the implied price index"), ("fsbi_implied_yoy_sa", "YoY % of the implied price index")):
        reg("fsbi_panel_features", c, "FSBI", d, "known at origin; real-index timing UNCONFIRMED")

    # ---------------------------------------------------------------- checks
    print("\nChecks")
    ok = []
    def check(name, cond, detail=""):
        ok.append(bool(cond)); print(f"  {'PASS' if cond else 'FAIL'}  {name}" + (f"  ({detail})" if detail else ""))
    for T, (cfg, day, feat, origin, used) in tables.items():
        print(f" {T}")
        check("one row per month, unique dates", len(feat) == len(grid) and feat.index.is_unique)
        bad = 0
        for col, s, k in used:
            for t, o in origin.items():
                if pd.notna(feat.loc[t, col]):
                    a = cal_i.get((s, back(t, k)), pd.NaT)
                    bad += int(pd.isna(a) or a > o)
        check("no lagged macro/PCE/CPI feature uses a month published after the origin", bad == 0, f"{bad} violations over {len(used)} feature-series pairs")
        for s in cfg["targets"]:
            early = sum(1 for t, o in origin.items() if pd.notna(cal_i.get((s, t), pd.NaT)) and cal_i[(s, t)] <= o)
            check(f"{s} for month t is never public at the origin (targets stay unknown)", early == 0, f"{early} months where it was")
        check("FSBI (month t) is released before every origin date", (grid.to_series().apply(month_end) + pd.Timedelta(days=3) <= origin).all())
        check("FSBI lag features equal the earlier month's value",
              np.allclose(feat["fsbi_sales_mom_sa_l1"].iloc[1:], nat["fsbi_sales_mom_sa"].shift(1).iloc[1:], equal_nan=True))
        check("rolling windows are trailing (first 5 rows of the 6-month mean are blank)", feat["fsbi_sales_mom_sa_ma6"].iloc[:5].isna().all())
        s0 = cfg["targets"][0].lower()
        tgt = feat[f"y_{s0}_mom_latest"].dropna()
        check(f"{cfg['targets'][0]} target recomputes from the levels", np.allclose(tgt, ((nat[s0] / nat[s0].shift(1) - 1) * 100).loc[tgt.index]))
    a = pf[pf.series_id == pf.series_id.iloc[0]]
    check("panel lag matches the previous month within each series",
          np.allclose(pf_feat.loc[a.index, "fsbi_sales_mom_sa_l1"].iloc[1:], a["fsbi_sales_mom_sa"].shift(1).iloc[1:], equal_nan=True))
    Tp = [T for T in tables if "pce" in T][0]
    Tc = [T for T in tables if "cpi" in T][0]
    check("CPI(t) is NOT public at the CPI origin but IS at the PCE origin", not cpi_known[Tc] and cpi_known[Tp])
    print()
    f = tables[Tp][2]
    d = (f["y_pcepi_mom_first"] - f["y_pcepi_mom_latest"]).abs()
    print(f"  info: PCEPI MoM as first published differs from today's value by more than 0.05 pp in {int((d > 0.05).sum())} of {int(d.notna().sum())} months")
    d_yoy = (nat_i["fsbi_implied_yoy_sa"] - nat["cpiaucsl"].pct_change(12, fill_method=None) * 100).dropna()
    print(f"  info: implied FSBI price index YoY vs CPI YoY: mean gap {d_yoy.mean():+.3f} pp, largest {d_yoy.abs().max():.3f} pp over {len(d_yoy)} months")
    for T, (cfg, day, feat, origin, used) in tables.items():
        fc = [c for c in feat.columns if c.startswith("fsbi_")]
        full = feat[fc].notna().all(axis=1)
        xs = [c for c in feat.columns if not c.startswith("y_") and c not in ("origin_date",)]
        complete = feat[xs].notna().all(axis=1)
        print(f"  info: {T}: months with every FSBI feature present {int(full.sum())} ({grid[full].min():%Y-%m} to {grid[full].max():%Y-%m}); "
              f"months with EVERY feature present {int(complete.sum())}")
        for s in cfg["targets"]:
            n = int((full & feat[f"y_{s.lower()}_yoy_latest"].notna() & feat[f"y_{s.lower()}_mom_latest"].notna()).sum())
            print(f"        usable rows with a {s} target: {n}")

    # ---------------------------------------------------------------- write
    for T, (cfg, day, feat, origin, used) in tables.items():
        out = feat.copy(); out.index.name = "date"
        out.to_csv(processed / f"{T}.csv", date_format="%Y-%m-%d", float_format="%.6f")
    dictionary = pd.DataFrame(DICT_ROWS)
    dictionary["leakage_risk"] = [leakage_risk(r, cpi_known) for r in dictionary.itertuples()]
    dictionary["sa_revision_risk"] = [sa_revision_risk(r) for r in dictionary.itertuples()]
    dictionary["use_in_baseline"] = np.where(dictionary["leakage_risk"].isin(["high", "n/a (target)"]), "no", "yes")
    dictionary = dictionary.drop(columns="risk_override")[["table", "column", "family", "description", "timing_rule", "leakage_risk",
                                                    "sa_revision_risk", "use_in_baseline", "share_nonblank"]]
    dictionary.to_csv(processed / "feature_dictionary.csv", index=False)
    pf_out.to_csv(interim / "fsbi_panel_features.csv.gz", index=False, date_format="%Y-%m-%d", float_format="%.4f")
    print("\nFeature counts by table (excluding targets and ids):")
    print(dictionary[~dictionary.family.isin(["target", "id"])].groupby(["table", "leakage_risk"]).size().unstack(fill_value=0).to_string())
    print(f"\nWrote {', '.join(T + '.csv' for T in tables)}, feature_dictionary.csv ({len(dictionary)} entries) and fsbi_panel_features.csv.gz ({len(pf_out):,} rows)")
    if (processed / "features_national.csv").exists():
        print("NOTE: data/processed/features_national.csv is from the old single-origin version; it is superseded and can be deleted.")
    if not all(ok):
        raise SystemExit("One or more checks FAILED; see above.")


if __name__ == "__main__":
    main()
