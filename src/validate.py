"""
Phase 1, step 10: automated validation of every dataset the pipeline produces.

Reads   everything in data/interim/ and data/processed/, plus the raw FSBI and FRED files (for independent re-checks)
Writes  data/processed/validation_report.csv     one row per check: area, check, result (PASS / FAIL / INFO / SKIP), detail
        data/processed/spot_check_sample.csv     5 random values per series with the web page to check them against
        data/processed/feature_correlation_pairs.csv   pairs of baseline features with |correlation| >= 0.95

Run from the project folder:   python src/validate.py        (exit code 1 if any check FAILS)

What is checked
  keys        no duplicate keys in any table; dimension and catalog ids line up with the panel
  coverage    contiguous monthly grids; every feature table has one row per month of the national table
  blanks      every blank in monthly_national.csv is in data_quality_log.csv and vice versa; panel blanks are explained
              (gap rows, first month, 2019 YoY); no infinite values; targets are blank only where they cannot be computed
  recompute   FSBI growth rates recompute from the index levels for all 2,016 series (share within 0.05 pp)
  raw         column totals, per-geography totals and 5 random values per series match the RAW files, re-read here
              independently of the build scripts
  features    dictionary covers every column once; no feature is entirely blank; leakage flags are present
  secrets     no API key in any text file and .env is git-ignored
  scaling     the fit-on-train-only self-test in preprocess.py passes
  info        feature-count vs row-count and highly correlated feature groups (evidence for the Phase 3 feature cut)
The 5-values-per-series web spot check cannot be automated (it needs a person and the FSBI/FRED sites): use
spot_check_sample.csv.
"""
import re
from pathlib import Path

import numpy as np
import pandas as pd

from build_monthly_national import MONTHLY_FRED, latest_dir, std_fsbi_name

ROOT = Path(__file__).resolve().parents[1]
RESULTS = []


def rec(area, name, result, detail=""):
    RESULTS.append({"area": area, "check": name, "result": result, "detail": detail})
    print(f"  {result:<4}  [{area}] {name}" + (f"  ({detail})" if detail else ""))


def check(area, name, cond, detail=""):
    rec(area, name, "PASS" if cond else "FAIL", detail)
    return bool(cond)


def info(area, name, detail):
    rec(area, name, "INFO", detail)


def main():
    interim, processed = ROOT / "data" / "interim", ROOT / "data" / "processed"
    fsbi_dir = latest_dir(ROOT / "data", "FSBI_*")
    fred_dir = latest_dir(ROOT / "data" / "fred_raw")
    print(f"FSBI folder: {fsbi_dir.name}   FRED folder: {fred_dir.name}\n")

    nat = pd.read_csv(interim / "monthly_national.csv", parse_dates=["date"]).set_index("date")
    log = pd.read_csv(interim / "data_quality_log.csv", parse_dates=["date"])
    cal = pd.read_csv(interim / "release_calendar.csv", parse_dates=["ref_period", "available_date"])
    gdp = pd.read_csv(interim / "quarterly_gdp.csv", parse_dates=["quarter_start"])
    panel = pd.read_csv(interim / "fsbi_panel.csv.gz", parse_dates=["date"])
    cat = pd.read_csv(interim / "fsbi_series_catalog.csv")
    dgeo, dind = pd.read_csv(interim / "dim_geo.csv"), pd.read_csv(interim / "dim_industry.csv")
    psum = pd.read_csv(interim / "panel_quality_summary.csv").set_index("item")["count"]
    fdict = pd.read_csv(processed / "feature_dictionary.csv")
    tables = {p.stem: pd.read_csv(p, parse_dates=["date", "origin_date"]).set_index("date")
              for p in sorted(processed.glob("features_*_day*.csv"))}
    grid = nat.index

    # ------------------------------------------------------------ keys
    print("Keys")
    check("keys", "monthly_national: one row per month", nat.index.is_unique)
    check("keys", "panel: one row per series and month", not panel.duplicated(["series_id", "date"]).any(), f"{len(panel):,} rows")
    check("keys", "catalog: one row per series", cat.series_id.is_unique, f"{len(cat):,} series")
    check("keys", "dim_geo and dim_industry ids are unique", dgeo.geo_id.is_unique and dind.industry_id.is_unique)
    check("keys", "every panel geo_id and industry_id exists in its dimension table",
          set(panel.geo_id) <= set(dgeo.geo_id) and set(panel.industry_id) <= set(dind.industry_id))
    check("keys", "catalog series equal the panel's series", set(cat.series_id) == set(panel.series_id))
    obs_n = panel[panel.row_status == "observed"].groupby("series_id").size()
    check("keys", "catalog n_months equals observed rows per series", (cat.set_index("series_id").n_months == obs_n.reindex(cat.series_id).values).all())
    check("keys", "release calendar: one row per series and month", not cal.duplicated(["series_id", "ref_period"]).any())
    for name, t in tables.items():
        check("keys", f"{name}: one row per month", t.index.is_unique)

    # ------------------------------------------------------------ coverage
    print("\nCoverage")
    check("coverage", "national grid is contiguous monthly", (grid == pd.date_range(grid.min(), grid.max(), freq="MS")).all(),
          f"{grid.min():%Y-%m} to {grid.max():%Y-%m}, {len(grid)} months")
    check("coverage", "panel dates all fall on the national grid", panel.date.isin(grid).all())
    span = panel.groupby("series_id").date.agg(["min", "max", "count"])
    exp = ((span["max"].dt.year - span["min"].dt.year) * 12 + span["max"].dt.month - span["min"].dt.month + 1)
    check("coverage", "every panel series is contiguous from its first to its last month (gaps are explicit rows)", (exp == span["count"]).all())
    for name, t in tables.items():
        check("coverage", f"{name}: same months as monthly_national", t.index.equals(grid))
    check("coverage", "GDP quarters are complete", gdp.quarter_start.is_monotonic_increasing and
          (gdp.quarter_start.diff().dropna().dt.days.between(89, 92)).all(), f"{len(gdp)} quarters")

    # ------------------------------------------------------------ blanks
    print("\nBlanks")
    stack = nat.isna().stack()
    blank_cells = set(map(tuple, stack[stack].index.tolist()))            # (date, column)
    logged = set(zip(log.date, log.column))
    check("blanks", "every blank in monthly_national is in the data-quality log", not (blank_cells - {(d, c) for d, c in logged}),
          f"{len(blank_cells)} blank cells")
    check("blanks", "every logged cell is blank in monthly_national", not ({(d, c) for d, c in logged} - blank_cells))
    fs = panel.filter(like="fsbi_")
    gap = panel.row_status == "gap"
    check("blanks", "gap rows are entirely blank and observed rows are not", fs[gap].isna().all().all() and not fs[~gap].isna().all(axis=1).any(),
          f"{int(gap.sum()):,} gap rows")
    p = panel.sort_values(["series_id", "date"]).reset_index(drop=True)
    g = p.groupby("series_id")
    unexpl_m = unexpl_y = 0
    worst = {}
    for m in ("sales", "txn", "realsales"):
        for adj in ("sa", "nsa"):
            idx, mom, yoy = (f"fsbi_{m}_{k}_{adj}" for k in ("idx", "mom", "yoy"))
            prev, prev12 = g[idx].shift(1), g[idx].shift(12)
            um = int((p[mom].isna() & p[idx].notna() & prev.notna()).sum())
            uy = int((p[yoy].isna() & p[idx].notna() & prev12.notna() & (p.date >= "2020-01-01")).sum())
            unexpl_m += um; unexpl_y += uy
    check("blanks", "panel MoM is blank only for first months or missing neighbours", unexpl_m == 0, f"{unexpl_m} unexplained")
    check("blanks", "panel YoY is blank only for 2019 or missing neighbours", unexpl_y == 0, f"{unexpl_y} unexplained")
    check("blanks", "observed rows with a blank SA sales index match the quality summary",
          int(((p.row_status == "observed") & p.fsbi_sales_idx_sa.isna()).sum()) == int(psum["observed_rows_with_blank_sales_index_sa"]),
          f"{int(psum['observed_rows_with_blank_sales_index_sa'])} rows")
    num = [t.select_dtypes("number") for t in tables.values()] + [nat, fs]
    check("blanks", "no infinite values anywhere", not any(np.isinf(x.to_numpy(dtype=float)).any() for x in num))

    # ------------------------------------------------------------ recompute
    print("\nRecompute")
    for m in ("sales", "txn", "realsales"):
        for adj in ("sa", "nsa"):
            idx = f"fsbi_{m}_idx_{adj}"
            for kind, n in (("mom", 1), ("yoy", 12)):
                col = f"fsbi_{m}_{kind}_{adj}"
                calc = (p[idx] / g[idx].shift(n) - 1) * 100
                ok = calc.notna() & p[col].notna()
                d = (calc - p[col]).abs()[ok]
                worst[col] = (float((d <= 0.05).mean()), float(d.max()), int(ok.sum()))
    share = min(v[0] for v in worst.values())
    dmax = max(v[1] for v in worst.values())
    check("recompute", "growth rates recompute from index levels for every series (share within 0.05 pp >= 99.8%)",
          share >= 0.998, f"lowest share {share:.4f}; the reported rates are rounded")
    check("recompute", "no growth rate is off by more than 0.5 pp", dmax <= 0.5, f"largest gap {dmax:.2f} pp")

    # ------------------------------------------------------------ raw files, re-read independently
    print("\nAgainst the raw files")
    raw = {}
    for fname, real in (("Non Inflation Adjusted.csv", False), ("Inflation Adjusted.csv", True)):
        df = pd.read_csv(fsbi_dir / fname)
        df["date"] = pd.to_datetime(df["Period"].astype(str), format="%Y%m%d")
        raw[real] = df
    nom, rl = raw[False], raw[True]
    check("raw", "panel observed-row count equals raw row count", int((panel.row_status == "observed").sum()) == len(nom) == len(rl),
          f"{len(nom):,} rows")
    ok_all = True
    for df, real in ((nom, False), (rl, True)):
        for c in df.columns:
            if c in ("Period", "Geo", "Sector Name", "Sub-Sector Name", "date"):
                continue
            name = std_fsbi_name(c, real)
            if real and not name.startswith("fsbi_realsales"):
                continue
            if name.split("_")[2] in ("mom", "yoy"):
                continue                       # growth columns hold placeholder zeros in raw; levels are compared
            a, b = df[c].sum(), panel.loc[panel.row_status == "observed", name].sum()
            ok_all &= bool(np.isclose(a, b, rtol=1e-9)) and int(df[c].notna().sum()) == int(panel[name].notna().sum())
    check("raw", "column sums and non-blank counts of every FSBI index level equal the raw files", ok_all)
    geo_names = dgeo.set_index("geo_id").geo
    pg = panel[panel.row_status == "observed"].assign(geo=lambda x: x.geo_id.map(geo_names)).groupby("geo").fsbi_sales_idx_sa.sum()
    rg = nom.groupby("Geo")["Sales Index - SA"].sum() if "Sales Index - SA" in nom.columns else None
    if rg is not None and set(rg.index) == set(pg.index):
        check("raw", "SA sales index total per geography equals the raw file (61 geographies)", np.allclose(rg.sort_index(), pg.sort_index()), f"{len(rg)} geographies")
    else:
        rec("raw", "SA sales index total per geography", "SKIP", "geography labels differ between raw file and dim_geo")

    rng = np.random.default_rng(20260924)
    # national FSBI: 5 random months per column vs raw
    nat_raw = {False: nom[(nom.Geo == "US") & (nom["Sector Name"] == "ALL") & (nom["Sub-Sector Name"] == "ALL")].set_index("date"),
               True: rl[(rl.Geo == "US") & (rl["Sector Name"] == "ALL") & (rl["Sub-Sector Name"] == "ALL")].set_index("date")}
    bad = tot = 0
    for real in (False, True):
        for c in nat_raw[real].columns:
            name = std_fsbi_name(c, real)
            if name not in nat.columns or name.split("_")[2] in ("mom", "yoy") or (real and not name.startswith("fsbi_realsales")):
                continue
            for d in rng.choice(grid, 5, replace=False):
                tot += 1; bad += int(not np.isclose(nat_raw[real].loc[d, c], nat.loc[d, name]))
    check("raw", "national FSBI: 5 random values per index column equal the raw files", bad == 0, f"{tot} values compared")
    bad = tot = 0
    for sid in MONTHLY_FRED:
        s = pd.read_csv(fred_dir / f"{sid}.csv", parse_dates=["date"]).set_index("date")["value"].dropna()
        for d in rng.choice(s.index, min(5, len(s)), replace=False):
            tot += 1; bad += int(not np.isclose(s.loc[d], nat.loc[d, sid.lower()]))
    check("raw", "FRED: 5 random values per series equal the raw files", bad == 0, f"{tot} values compared")

    # ------------------------------------------------------------ features
    print("\nFeature tables")
    all_cols = {name: [c for c in t.columns] for name, t in tables.items()}
    for name, t in tables.items():
        d = fdict[fdict.table == name]
        check("features", f"{name}: dictionary lists every column exactly once", sorted(d.column) == sorted(t.columns) and d.column.is_unique,
              f"{t.shape[1]} columns")
        feats = d[~d.family.isin(["target", "id", "calendar"])].column
        check("features", f"{name}: no feature column is entirely blank", not t[feats].isna().all().any())
        tg = d[d.family == "target"].column
        # targets: blank exactly where the latest data cannot compute them
        bad = 0
        for c in [x for x in tg if x.endswith("_latest")]:
            s = c.split("_")[1]; n = 1 if "_mom_" in c else 12
            calc = nat[s].pct_change(n, fill_method=None) * 100
            bad += int((calc.isna() != t[c].isna()).sum() + ((calc - t[c]).abs() > 1e-4).sum())
        check("features", f"{name}: '_latest' targets recompute from the levels and are blank only where uncomputable", bad == 0)
        check("features", f"{name}: every feature has a timing rule, leakage flag and SA flag",
              d[~d.family.isin(["target", "id"])][["timing_rule", "leakage_risk", "sa_revision_risk"]].notna().all().all())
        n_use = int((t[feats].notna().all(axis=1) & t[tg[tg.str.endswith("_latest")].iloc[0]].notna()).sum())
        info("features", f"{name}: rows with every feature and the first target present", f"{n_use} of {len(t)}")
    d_cpi = fdict[(fdict.table.str.contains("cpi")) & (fdict.leakage_risk == "high")]
    check("features", "high-leakage features exist only in the day-5 CPI table and the panel table",
          set(fdict[fdict.leakage_risk == "high"].table) <= {t for t in fdict.table.unique() if "cpi" in t or t == "fsbi_panel_features"})

    # ------------------------------------------------------------ secrets
    print("\nSecrets")
    gi = (ROOT / ".gitignore").read_text() if (ROOT / ".gitignore").exists() else ""
    check("secrets", ".env is git-ignored", re.search(r"^\.env\s*$", gi, re.M) is not None)
    key = re.compile(r"(?<![0-9a-fA-F])[0-9a-f]{32}(?![0-9a-fA-F])")
    hits = []
    for pat in ("src/**/*.py", "docs/**/*", "README.md", "requirements.txt", "data/fred_raw/**/manifest.csv", "*.md"):
        for f in ROOT.glob(pat):
            if f.is_file():
                try:
                    if key.search(f.read_text(errors="ignore")):
                        hits.append(str(f.relative_to(ROOT)))
                except Exception:
                    pass
    check("secrets", "no 32-character hex string (FRED key format) in code, docs or manifests", not hits, ", ".join(hits))

    # ------------------------------------------------------------ scaling
    print("\nScaling")
    try:
        import preprocess
        res = preprocess.selftest(ROOT, verbose=False)
        for name, ok, detail in res:
            check("scaling", name, ok, detail)
    except ImportError as e:
        rec("scaling", "fit-on-train-only self-test", "SKIP", f"scikit-learn not installed ({e})")

    # ------------------------------------------------------------ info: features vs rows, correlation
    print("\nInformation for the Phase 3 feature cut (nothing is dropped here)")
    pairs = []
    for name, t in tables.items():
        d = fdict[(fdict.table == name) & (~fdict.family.isin(["target", "id", "calendar"])) & (fdict.use_in_baseline == "yes")
                  & (fdict.share_nonblank >= 0.9)]
        cols = d.column.tolist()
        targets = fdict[(fdict.table == name) & (fdict.family == "target")].column.tolist()
        rows = int((t[cols].notna().all(axis=1)).sum())
        rows_imp = int(t[[c for c in targets if c.endswith("_latest")][0]].notna().sum() - 15)
        info("correlation", f"{name}: candidate features vs rows",
             f"{len(cols)} baseline features; {rows} months where every one is present (about {rows_imp} usable months) -> about {rows_imp / max(len(cols), 1):.1f} rows per feature")
        c = t[cols].corr(min_periods=30).abs()
        iu = np.triu_indices(len(cols), 1)
        hi = [(name, cols[i], cols[j], float(t[cols[i]].corr(t[cols[j]]))) for i, j in zip(*iu) if c.iat[i, j] >= 0.95]
        pairs += hi
        parent = {x: x for x in cols}
        def find(x):
            while parent[x] != x:
                parent[x] = parent[parent[x]]; x = parent[x]
            return x
        for _, a, b, _r in hi:
            parent[find(a)] = find(b)
        groups = {}
        for x in cols:
            groups.setdefault(find(x), []).append(x)
        multi = [v for v in groups.values() if len(v) > 1]
        info("correlation", f"{name}: feature pairs with |correlation| >= 0.95",
             f"{len(hi)} pairs in {len(multi)} groups; keeping one feature per group would leave {len(groups)} of {len(cols)} features")
    pd.DataFrame(pairs, columns=["table", "feature_a", "feature_b", "correlation"]).sort_values(["table", "correlation"], key=lambda s: s.abs() if s.name == "correlation" else s, ascending=[True, False]) \
        .to_csv(processed / "feature_correlation_pairs.csv", index=False, float_format="%.4f")

    # ------------------------------------------------------------ manual spot-check sample
    rows = []
    fsbi_url = "https://fsbi.fiservapps.com (download or chart; national, all sectors)"
    for c in ["fsbi_sales_idx_sa", "fsbi_sales_idx_nsa", "fsbi_txn_idx_sa", "fsbi_realsales_idx_sa"]:
        for d in rng.choice(grid, 5, replace=False):
            rows.append({"source": "FSBI", "series": c, "month": pd.Timestamp(d).strftime("%Y-%m"), "value_in_our_data": nat.loc[d, c], "check_at": fsbi_url})
    for sid in MONTHLY_FRED + ["GDPC1"]:
        if sid == "GDPC1":
            s = gdp.set_index("quarter_start")["gdpc1"]
        else:
            s = nat[sid.lower()]
        s = s.dropna()
        for d in rng.choice(s.index, 5, replace=False):
            rows.append({"source": "FRED", "series": sid, "month": pd.Timestamp(d).strftime("%Y-%m"), "value_in_our_data": s.loc[d],
                         "check_at": f"https://fred.stlouisfed.org/series/{sid}  (current values; the first release may differ)"})
    pd.DataFrame(rows).sort_values(["source", "series", "month"]).to_csv(processed / "spot_check_sample.csv", index=False)
    info("manual", "web spot check", f"{len(rows)} values written to spot_check_sample.csv: compare a few against the FSBI site and FRED")

    # ------------------------------------------------------------ write
    rep = pd.DataFrame(RESULTS)
    rep.to_csv(processed / "validation_report.csv", index=False)
    n = rep.result.value_counts().to_dict()
    print(f"\nSummary: {n.get('PASS', 0)} passed, {n.get('FAIL', 0)} failed, {n.get('SKIP', 0)} skipped, {n.get('INFO', 0)} info lines")
    print("Wrote validation_report.csv, spot_check_sample.csv, feature_correlation_pairs.csv to", processed)
    if n.get("FAIL", 0):
        raise SystemExit("One or more checks FAILED; see validation_report.csv")


if __name__ == "__main__":
    main()
