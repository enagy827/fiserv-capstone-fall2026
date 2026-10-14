"""
Phase 1, step 11: generate the data dictionary and the data quality report from the files the pipeline produced.

Reads   data/interim/*, data/processed/*, data/fred_raw/<latest>/manifest.csv
Writes  docs/data_dictionary.md   every table and column: meaning, unit, source, lag, publication delay
        docs/quality_report.md    coverage, blanks, placeholders, outliers, revisions, validation results, limitations

Run from the project folder:   python src/build_docs.py        (after build_features.py and validate.py)
Every number in these documents is read from the data, so rerun this after any rebuild instead of editing by hand.
The hand-written parts are the column descriptions in this file and the "known limitations" text.
"""
import re
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from build_monthly_national import latest_dir

ROOT = Path(__file__).resolve().parents[1]


def md_table(df, floatfmt=None):
    df = df.copy()
    cols = list(df.columns)
    def cell(v):
        if isinstance(v, float):
            if np.isnan(v):
                return ""
            return f"{v:,.{floatfmt}f}" if floatfmt is not None else (f"{v:,.0f}" if float(v).is_integer() else f"{v:,.3f}")
        return str(v).replace("|", "/").replace("\n", " ")
    out = ["| " + " | ".join(cols) + " |", "|" + "|".join("---" for _ in cols) + "|"]
    out += ["| " + " | ".join(cell(v) for v in row) + " |" for row in df.itertuples(index=False)]
    return "\n".join(out)


# ------------------------------------------------------------------ hand-written column descriptions
MEASURE = {"sales": "Small Business Index sales", "txn": "Small Business Index transactions",
           "realsales": "Small Business Index sales, inflation-adjusted ('Real Sales')"}
KIND = {"idx": ("index level (January 2019 = about 100 at national level)", "index points"),
        "mom": ("month-over-month % change", "percent"), "yoy": ("year-over-year % change", "percent")}
ADJ = {"sa": "seasonally adjusted", "nsa": "not seasonally adjusted"}


def describe_fsbi(col):
    _, m, k, a = col.split("_")
    return f"{MEASURE[m]}, {KIND[k][0]}, {ADJ[a]}", KIND[k][1]


PANEL_COLS = {
    "series_id": "series key: geo code | sector code | sub-sector code, for example 35620|44-45|ALL (metros use the CBSA code, states the postal code)",
    "date": "first day of the reference month",
    "geo_id": "integer id of the geography (see dim_geo.csv)",
    "industry_id": "integer id of the sector / sub-sector (see dim_industry.csv)",
    "geo_type": "national, state or metro",
    "level": "total (all sectors), sector (NAICS 2) or subsector (NAICS 3)",
    "row_status": "observed = present in the FSBI file; gap = month missing inside the series' life, added as a blank row",
    "geo_code": "US, postal code (states) or CBSA code (metros)",
    "sector_code": "NAICS 2 sector code or ALL",
    "subsector_code": "NAICS 3 sub-sector code or ALL",
    "is_duplicate_series": "True for sub-sector series that are exact copies of their sector series (kept, not deleted)",
    "flag_outlier_z": "True if MoM is more than 5 robust SDs from the series' own median (a flag, not a fix; many are real pandemic moves)",
    "flag_extreme_abs": "True if |MoM| > 25 or |YoY| > 50 percentage points (a flag, not a fix)",
    "in_pandemic_window": "True for March 2020 to June 2022",
}
OTHER_TABLES = {
    "quarterly_gdp.csv": [
        ("quarter_start", "first day of the quarter"), ("gdpc1", "real GDP, billions of chained 2017 dollars, seasonally adjusted annual rate; CURRENT (revised) value"),
        ("quarter_end", "last day of the quarter"), ("available_date_assumed", "quarter end + 30 days (used only if no vintage file exists)"),
        ("available_date", "date the first estimate of that quarter appeared in FRED's archive (ALFRED)"),
        ("basis", "observed_first_release or assumed")],
    "release_calendar.csv": [
        ("series_id", "FSBI or a FRED series id"), ("ref_period", "reference month"),
        ("available_date", "date that month's value first became public"), ("basis", "observed_first_release (from FRED's archive), same_release_as_PCE, or assumed (a fixed lag)"),
        ("lag_days", "available_date minus month end, in days")],
    "release_lag_summary.csv": [("series_id", "series"), ("basis", "how the date was set"), ("n", "months"), ("min / median / max", "lag in days after month end")],
    "data_quality_log.csv": [("column", "column in monthly_national.csv"), ("date", "reference month"),
                             ("issue", "placeholder_zero_set_to_missing | missing_in_source | not_yet_published")],
    "fsbi_series_catalog.csv": [
        ("series_id ... level, is_duplicate_series", "same meaning as in fsbi_panel"), ("n_months", "observed months"), ("first_month, last_month", "first and last observed month"),
        ("sales_mom_sd", "standard deviation of the SA sales MoM, a noise measure"), ("gap_months_inside", "months missing between first and last month"),
        ("months_before_start, months_after_end", "months of the 92-month grid before the series starts / after it ends"), ("coverage_pct", "n_months as % of 92"),
        ("n_outlier_rows", "rows flagged by either outlier flag"), ("usable_full", "True if all 92 months present and not a duplicate")],
    "dim_geo.csv": [("geo_id", "integer id"), ("geo, geo_code, geo_name, geo_type", "label, code, full name and type of the geography")],
    "dim_industry.csv": [("industry_id", "integer id"), ("sector, sector_code, subsector, subsector_code, level", "NAICS names and codes; level = total, sector or subsector")],
    "panel_quality_summary.csv": [("item", "name of a fix or flag"), ("count", "number of rows or series affected")],
}


def main():
    interim, processed, docs = ROOT / "data" / "interim", ROOT / "data" / "processed", ROOT / "docs"
    docs.mkdir(exist_ok=True)
    fred_dir = latest_dir(ROOT / "data" / "fred_raw")
    fsbi_dir = latest_dir(ROOT / "data", "FSBI_*")
    manifest = pd.read_csv(fred_dir / "manifest.csv").set_index("series_id")
    nat = pd.read_csv(interim / "monthly_national.csv", parse_dates=["date"]).set_index("date")
    summ = pd.read_csv(interim / "release_lag_summary.csv")
    log = pd.read_csv(interim / "data_quality_log.csv")
    psum = pd.read_csv(interim / "panel_quality_summary.csv")
    cat = pd.read_csv(interim / "fsbi_series_catalog.csv")
    gdp = pd.read_csv(interim / "quarterly_gdp.csv")
    fdict = pd.read_csv(processed / "feature_dictionary.csv")
    valid = pd.read_csv(processed / "validation_report.csv") if (processed / "validation_report.csv").exists() else None
    tabs = {p.stem: pd.read_csv(p, parse_dates=["date"]).set_index("date") for p in sorted(processed.glob("features_*_day*.csv"))}
    today = date.today().isoformat()
    lag = summ.set_index("series_id")

    def lag_text(sid):
        if sid == "GDPC1":
            g = pd.to_datetime(gdp["available_date"]).sub(pd.to_datetime(gdp["quarter_end"])).dt.days.dropna()
            return f"{g.median():.0f} days after quarter end (range {g.min():.0f}-{g.max():.0f}), {gdp['basis'].iloc[0].replace('_', ' ')}"
        if sid not in lag.index:
            return ""
        r = lag.loc[[sid]].iloc[0]
        if r["min"] == r["max"]:
            return f"{r['median']:.0f} day{'s' if r['median'] != 1 else ''} (fixed), {r['basis'].replace('_', ' ')}"
        return f"{r['median']:.0f} days (range {r['min']:.0f}-{r['max']:.0f}), {r['basis'].replace('_', ' ')}"

    # ================================================================= data dictionary
    D = [f"# Data dictionary\n\nGenerated {today} by `src/build_docs.py` from the files in `data/`. FSBI source folder: `{fsbi_dir.name}`; FRED pull: `{fred_dir.name}`.\n",
         "## Conventions\n",
         "- **Dates** are the first day of the reference month (2019-01-01 means January 2019). Quarterly GDP uses the first day of the quarter.\n"
         "- **Blank means missing**, never zero. Every blank in the national table is listed in `data_quality_log.csv`. Nothing is forward-filled.\n"
         "- **Growth rates** are percent changes (1.5 means 1.5%), even though Fiserv's dictionary calls them 'unit change'.\n"
         "- **Column naming:** `fsbi_<measure>_<idx|mom|yoy>_<sa|nsa>` for Fiserv data (measure: sales, txn, realsales). FRED series keep their FRED id in lower case.\n"
         "- **Feature naming:** `_l<k>` = value k months earlier than the target month t, as known on the forecast date; `_ma<w>` = trailing w-month mean ending month t; `_chg<w>` = change over w months; `y_` = target (never a feature); `_latest` = from today's revised data, `_first` = as first published.\n"
         "- **Publication delay** = days from the end of the reference month until the value is public. It decides which month a feature may use on a given forecast date.\n"]

    D.append("## 1. Sources, units and publication timing\n")
    rows = [{"series": "FSBI (all measures)", "description": "Fiserv Small Business Index, national and by state / metro / sector", "units": "index (Jan 2019 = ~100) and %",
             "adjustment": "SA and NSA both provided", "last month": f"{nat.index.max():%Y-%m}", "publication delay": "1st of the following month (confirmed by Fiserv, Sep 25, 2026); real-index timing unconfirmed"}]
    for sid, r in manifest.iterrows():
        rows.append({"series": sid, "description": r["fred_title"], "units": r["units"], "adjustment": r["seasonal_adjustment"],
                     "last month": (f"{pd.Timestamp(r['last_date']):%Y}-Q{pd.Timestamp(r['last_date']).quarter}" if r["frequency"] != "Monthly" else str(r["last_date"])[:7]),
                     "publication delay": lag_text(sid)})
    D.append(md_table(pd.DataFrame(rows)) + "\n")
    D.append("Where the basis is 'observed first release', the date is the first time FRED's archive (ALFRED) shows a value for that month. 'confirmed_by_fiserv' is FSBI's release on the 1st, as Fiserv told us on Sep 25, 2026. 'assumed' means a typical lag set in `src/build_monthly_national.py`.\n")

    D.append("## 2. `data/interim/monthly_national.csv`\n\nOne row per month, January 2019 to August 2026 (92 rows). US, all sectors, plus the monthly FRED series. Current (latest revised) values; use the vintage files or the feature tables for real-time values.\n")
    rows = []
    for c in nat.columns:
        if c.startswith("fsbi_"):
            d, u = describe_fsbi(c)
            rows.append({"column": c, "description": d, "unit": u, "source": "Fiserv FSBI download (US / ALL / ALL)",
                         "publication delay": "1st of following month (confirmed)" + ("; timing of real index unconfirmed" if "real" in c else "")})
        else:
            sid = c.upper()
            rows.append({"column": c, "description": manifest.loc[sid, "fred_title"], "unit": manifest.loc[sid, "units"], "source": f"FRED {sid}",
                         "publication delay": lag_text(sid)})
    D.append(md_table(pd.DataFrame(rows)) + "\n")

    D.append("## 3. Other interim tables\n")
    for name, cols in OTHER_TABLES.items():
        D.append(f"### `{name}`\n")
        D.append(md_table(pd.DataFrame(cols, columns=["column", "meaning"])) + "\n")

    n_obs = int(cat.n_months.sum()); n_gap = int(psum.set_index("item").loc["gap_rows_added_inside_series", "count"])
    D.append(f"## 4. `data/interim/fsbi_panel.csv.gz` (and `.parquet` if pyarrow is installed)\n\nLong format, one row per series per month: {n_obs + n_gap:,} rows ({n_obs:,} observed plus {n_gap:,} explicit gap rows), {len(cat):,} series (US, 50 states and 10 metros, by sector and sub-sector where they exist).\n")
    rows = [{"column": c, "meaning": d} for c, d in PANEL_COLS.items()]
    rows.insert(10, {"column": "fsbi_<measure>_<idx|mom|yoy>_<sa|nsa>", "meaning": "18 measure columns with the same meaning as in monthly_national.csv; placeholder zeros (each series' first-month MoM and all 2019 YoY) are blank"})
    D.append(md_table(pd.DataFrame(rows)) + "\n")

    D.append("## 5. Feature tables (`data/processed/`)\n")
    D.append("`features_cpi_day05.csv` is one row per target month t with the forecast made on the 5th of the next month; targets are CPI and core CPI. `features_pce_day19.csv` is the same with the forecast made on the 19th; targets are PCE, PCEPI and core PCE. `fsbi_panel_features.csv.gz` (in `data/interim/`) holds the FSBI feature set for every series. Columns are in `feature_dictionary.csv`, reproduced below.\n")
    D.append("Flags: **leakage_risk** high = may contain CPI for month t, which is not public at the origin (real-sales and implied-price features for month t, day-5 table only); **sa_revision_risk** yes = built from a seasonally adjusted FSBI series whose history is rewritten when seasonal factors are re-estimated; **use_in_baseline** = no for high-leakage features; **share_nonblank** = share of months with a value (from month 16 on).\n")
    fam = fdict[~fdict.family.isin(["target", "id"])].groupby(["table", "family"]).size().reset_index(name="columns")
    D.append("### Feature families\n\n" + md_table(fam) + "\n")
    for t in list(tabs) + ["fsbi_panel_features"]:
        d = fdict[fdict.table == t][["column", "family", "description", "timing_rule", "leakage_risk", "sa_revision_risk", "use_in_baseline", "share_nonblank"]]
        D.append(f"### Columns of `{t}`\n\n" + md_table(d, floatfmt=2) + "\n")
    (docs / "data_dictionary.md").write_text("\n".join(D), encoding="utf-8")

    # ================================================================= quality report
    Q = [f"# Data quality report\n\nGenerated {today} by `src/build_docs.py`. All numbers come from the files in `data/`.\n"]
    mon = manifest[manifest.frequency == "Monthly"]
    last = pd.to_datetime(mon["last_date"])
    common, stops = last.min(), ", ".join(last[last == last.min()].index)
    Q.append("## 1. Coverage\n")
    nser = len(cat)
    Q.append(f"- National monthly table: {len(nat)} months, {nat.index.min():%b %Y} to {nat.index.max():%b %Y}; {nat.shape[1]} columns.\n"
             f"- FSBI panel: {nser:,} series; {int(cat.usable_full.sum()):,} are full length (92 months) and not duplicates, which is the cleanest set for modeling.\n"
             f"- FRED: {len(manifest)} series pulled on {fred_dir.name[:10]}; latest month common to all monthly series is {common:%B %Y} (the series that stop there are {stops}).\n"
             f"- GDP: {len(gdp)} quarters.\n"
             "- NAICS 6 industry detail is only a US-only sample for April to September 2025 (not in the dataset).\n")

    Q.append("## 2. Validation\n")
    if valid is not None:
        n = valid.result.value_counts().to_dict()
        Q.append(f"`src/validate.py`: **{n.get('PASS', 0)} checks passed, {n.get('FAIL', 0)} failed**, {n.get('SKIP', 0)} skipped. Full list in `data/processed/validation_report.csv`. Areas: keys, coverage, blanks, growth-rate recompute, comparison with the raw files, feature dictionary, secrets, scaling self-test.\n")
        by = valid[valid.result.isin(["PASS", "FAIL", "SKIP"])].groupby(["area", "result"]).size().unstack(fill_value=0).reset_index()
        Q.append(md_table(by) + "\n")
        Q.append("The web spot check (5 values per series against the FSBI and FRED sites) needs a person: use `data/processed/spot_check_sample.csv`. **Status: not yet done by hand.**\n")
    else:
        Q.append("Run `python src/validate.py` first.\n")

    Q.append("## 3. Missing values and placeholders\n")
    Q.append(md_table(log.groupby("issue").size().reset_index(name="cells")) + "\n")
    Q.append("- **placeholder_zero_set_to_missing:** Fiserv reports 0.0 where a growth rate cannot exist yet (all of 2019 YoY; the first month's MoM). These were set to blank.\n"
             "- **missing_in_source:** October 2025 is blank in FRED for CPI, core CPI and unemployment (no BLS release during the federal shutdown). Left blank and flagged. FSBI has a value for that month, and its real index shows one too, which suggests Fiserv filled the CPI gap itself (to confirm with Fiserv).\n"
             "- **not_yet_published:** August 2026 for PCE and its components and consumer sentiment.\n")
    Q.append("Granular panel:\n\n" + md_table(psum) + "\n")

    Q.append("## 4. Panel structure\n")
    n_gap = int((cat.gap_months_inside > 0).sum()); n_late = int((cat.months_before_start > 0).sum()); n_early = int((cat.months_after_end > 0).sum())
    Q.append(f"The panel is sparse: of {nser:,} series, {int((cat.n_months == 92).sum()):,} have all 92 months, {n_late} start after January 2019, {n_early} end before August 2026 and {n_gap} have months missing in the middle. Gaps are shown as explicit blank rows (`row_status = gap`). {int(cat.is_duplicate_series.sum())} sub-sector series are exact copies of their sector series and are flagged, not removed.\n")

    Q.append("## 5. Outliers\n")
    g = psum.set_index("item")["count"]
    Q.append(f"Flags mark unusual values, not confirmed errors, and no value was changed. The robust-z rule flags {int(g['flag_outlier_z_rows']):,} rows and the absolute rule {int(g['flag_extreme_abs_rows']):,}, but most fall in the pandemic window (z rule: {int(g['flag_outlier_z_rows_inside_pandemic_window']):,} inside vs {int(g['flag_outlier_z_rows_outside_pandemic_window']):,} outside; absolute rule: {int(g['flag_extreme_abs_rows_inside_pandemic_window']):,} vs {int(g['flag_extreme_abs_rows_outside_pandemic_window']):,}). Those are mostly real movements and base effects. Phase 2 decides the treatment.\n")

    Q.append("## 6. Publication timing and revisions\n")
    Q.append(md_table(summ) + "\n")
    Q.append("The longest lags (PCE, unemployment, retail sales) coincide with government shutdowns, for example autumn 2025.\n")
    pce_t = [t for t in tabs if "pce" in t][0]; cpi_t = [t for t in tabs if "cpi" in t][0]
    rev = []
    for t in (cpi_t, pce_t):
        for s in [c[2:-len("_mom_latest")] for c in tabs[t].columns if c.startswith("y_") and c.endswith("_mom_latest")]:
            d = (tabs[t][f"y_{s}_mom_first"] - tabs[t][f"y_{s}_mom_latest"]).abs().dropna()
            rev.append({"series": s.upper(), "months": len(d), "median abs revision (pp)": d.median(), "share of months revised by more than 0.05 pp": (d > 0.05).mean(), "largest (pp)": d.max()})
    Q.append("Revisions to the monthly % change (first published vs today's value):\n\n" + md_table(pd.DataFrame(rev), floatfmt=3) + "\n")
    Q.append("Because targets are revised, the modeling target has to be chosen deliberately: first release (what a live forecast is scored on) or latest data. Both are provided.\n")

    Q.append("## 7. The FSBI real index is deflated with CPI\n")
    gap_yoy = (nat["fsbi_sales_idx_sa"] / nat["fsbi_realsales_idx_sa"] * 100).pct_change(12, fill_method=None) * 100 - nat["cpiaucsl"].pct_change(12, fill_method=None) * 100
    gap_p = (nat["fsbi_sales_idx_sa"] / nat["fsbi_realsales_idx_sa"] * 100).pct_change(12, fill_method=None) * 100 - nat["pcepi"].pct_change(12, fill_method=None) * 100
    a, b = gap_yoy.dropna(), gap_p.dropna()
    Q.append(f"The implied price index (nominal / real x 100) has YoY within {a.abs().max():.2f} pp of CPI (all items, SA) in all {len(a)} months (mean gap {a.mean():+.3f} pp), but tracks PCEPI much less closely (standard deviation of the gap {b.std():.2f} pp vs {a.std():.2f} pp for CPI). So the real-sales index for month t contains CPI for month t. In the day-5 CPI forecast table those features are flagged `leakage_risk = high` and excluded from the baseline; at day 19 CPI(t) is public and they are redundant with the CPI feature rather than leaking. Confirm with Fiserv when the real index is published and what it uses before CPI is out.\n")

    Q.append("## 8. Feature tables\n")
    rows = []
    for t, df in tabs.items():
        d = fdict[fdict.table == t]
        feats = d[~d.family.isin(["target", "id", "calendar"])]
        base = feats[feats.use_in_baseline == "yes"]
        tg = d[(d.family == "target") & d.column.str.endswith("_latest")].column.iloc[0]
        rows.append({"table": t, "columns": df.shape[1], "features": len(feats), "in baseline": len(base), "flagged high leakage": int((feats.leakage_risk == "high").sum()),
                     "using SA FSBI": int((feats.sa_revision_risk == "yes").sum()),
                     "months with first target": int(df[tg].notna().sum())})
    Q.append(md_table(pd.DataFrame(rows)) + "\n")
    if valid is not None:
        for r in valid[valid.area == "correlation"].itertuples():
            Q.append(f"- {r.check}: {r.detail}")
        Q.append("")
    Q.append("**Roughly 130 to 145 candidate features for about 75 usable months.** The feature set must be cut or regularized in Phase 3, inside cross-validation. Nothing has been dropped in Phase 1.\n")

    Q.append("## 9. Known limitations\n")
    Q.append("1. **Restated history.** Fiserv rebuilt the index in December 2025 (NAICS 6 detail, new bias controls, sharper seasonal adjustment). Our file is the restated history, not what was published in real time. Seasonal adjustment also rewrites history whenever factors are re-estimated. Backtests on SA features may be too optimistic; NSA YoY features are included as a check.\n"
             "2. **Assumed publication lags** remain for consumer sentiment (28), fed funds and the 10-year yield (1). Everything else is measured from FRED's archive. FSBI's release on the 1st of the following month was confirmed by Fiserv on Sep 25, 2026.\n"
             "3. **Short history for the outcomes:** about 75 usable months (April 2020 onward for complete FSBI features), of which 2020 to 2022 are pandemic-distorted.\n"
             "4. **Breadth features are equal-weighted** across the 50 states; no sales weights are available.\n"
             "5. **No NAICS 6 history** beyond a six-month US sample.\n"
             "6. **Real-index timing unconfirmed** (see section 7).\n"
             "7. **Release dates for GDP** follow the archive; later GDP revisions are captured only through the vintage file.\n")
    Q.append("## 10. Questions for Fiserv\n")
    Q.append("1. Is SpendTrend available to us, in what format and for what dates?\n2. When is the real FSBI for a month published, which deflator does it use, and is it revised? What does it use for the latest month before CPI is out, and how was October 2025 filled?\n3. What is the latest month available and the usual publication day?\n4. Any terms of use or citation requirements?\n5. Is the 2006 history extension live, and is NAICS 6 available with full history?\n")
    (docs / "quality_report.md").write_text("\n".join(Q), encoding="utf-8")
    print(f"Wrote {docs / 'data_dictionary.md'} ({sum(len(x) for x in D):,} characters) and {docs / 'quality_report.md'} ({sum(len(x) for x in Q):,} characters)")


if __name__ == "__main__":
    main()
