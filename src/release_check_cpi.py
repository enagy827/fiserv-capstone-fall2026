"""
Phase 4 redo, Part 4 (spec section 12.5): is there anything to trade in ETFs on CPI release days?

    python src/release_check_cpi.py --market-dir data/market/2026-10-13 --etf-prices data/market/2026-10-08/etf_prices.csv

The CPI version of Strategy 2's feasibility check (src/release_check.py does the same for core PCE). A release-day
strategy would take a position at the close before each CPI release and exit at the close on release day, betting
that the print moves rates and consumer ETFs in the direction of the surprise. Before building it, ask:

  1. Do ETFs move with the TRUE surprise? true surprise = CPI MoM print (first release rounded to one decimal, as BLS
     reports it and Kalshi settles it, the same rule as Part 1's `reported`) minus the Kalshi-implied mean at the
     close the day before the release. If not, no forecast can make money from release-day moves.
  2. (context only, not judged) Does OUR day-5 signal (main-arm Lasso minus Kalshi-implied mean on day 5) line up
     with the true surprise?

Rules (spec 12.5, details filled in Oct 14 before this was run):
  - assets: SPY, TLT, IEF, XRT and XLY - XLP; release-day return = release-day close / previous close - 1
  - target: CPI MoM (the pre-registered test). Core CPI is reported as robustness and not judged.
  - window: every target month from Jul 2023 with a first-release print in p4b_04 (the Part 1 forecast table, in git)
    and a Kalshi quote no more than 5 days old on the day before the release. Oct 2025 has no CPI release.
  - test: Spearman rank correlation of the true surprise with each asset's release-day return; Holm adjustment
    across the 5 assets. A trade is built only if some Holm-adjusted p < 0.10 (the level used in 12.3).
  - release date: the earliest close time of that month's Kalshi contracts (they close just before the 8:30 ET
    release), as in release_check.py.

Needs only files in git (reports/tables/p4b_04_cpi_forecasts.csv) plus the Kalshi CPI pull and the ETF prices.
Writes reports/tables/p4d_01_cpi_release_day.csv (one row per target x release), p4d_02_cpi_release_corr.csv,
p4d_03_checks.csv and reports/p4d_results_summary.md.
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import market_data as MD                                         # noqa: E402
from bonus_helpers import holm                                   # noqa: E402


def reported(y):
    """MoM % rounded half-up to one decimal (as in run_phase4b_cpi.reported; kept here to avoid importing its Phase 1 deps)."""
    return np.floor(np.asarray(y, float) * 10 + 0.5 + 1e-9) / 10

ASSETS = ["SPY", "TLT", "IEF", "XRT", "XLY-XLP"]
START = "2023-07-01"
ALPHA = 0.10
TARGETS = {"CPI MoM": dict(series="KXCPI", role="primary (judged)"),
           "Core CPI MoM": dict(series="KXCPICORE", role="robustness (not judged)")}


def implied_asof(markets_csv, quotes_csv, asof):
    """Kalshi-implied mean per target month as of the close on asof[t] (quote at most 5 days old)."""
    bid, ask, _ = MD.load_kalshi(markets_csv, quotes_csv, "day5", when=asof)
    if bid.empty:
        return pd.Series(dtype=float)
    return MD.implied_mean(bid, ask)


def release_times(markets_csv):
    mk = pd.read_csv(markets_csv)
    mk["tm"] = MD.target_month_of(mk)
    rel = pd.to_datetime(mk.close_time, utc=True, format="ISO8601").dt.tz_convert("America/New_York").groupby(mk.tm).min()
    return rel


def one_target(label, tg, market_dir, px, fc):
    mk, qt = market_dir / f"kalshi_{tg['series']}_markets.csv", market_dir / f"kalshi_{tg['series']}_quotes.csv"
    if not (mk.exists() and qt.exists()):
        print(f"{tg['series']} files not found in {market_dir}; {label} skipped")
        return None, None, []
    f = fc[fc.target == label]
    y = f[f.arm == "main"].set_index("t")["y"]
    ours = f[f.arm == "main"].set_index("t")["pred"]
    rel = release_times(mk)
    rel = rel[(rel.index >= START) & rel.index.isin(y.dropna().index)]
    rel_day = {t: d.tz_localize(None).normalize() for t, d in rel.items()}
    pre_day = {t: d - pd.Timedelta(days=1) for t, d in rel_day.items()}
    pre = implied_asof(mk, qt, pre_day)
    d5 = implied_asof(mk, qt, {t: MD.trade_date(t, "day5") for t in rel_day})

    r = px.pct_change(fill_method=None)
    r["XLY-XLP"] = r["XLY"] - r["XLP"]
    rows = []
    for t, d in rel_day.items():
        i = r.index.searchsorted(d)                              # first trading day on or after the release date
        on_day = i < len(r) and r.index[i] == d                  # release on a trading day (CPI always is)
        rows.append({"target": label, "target_month": t.date(), "release_et": rel[t].strftime("%Y-%m-%d %H:%M"),
                     "return_day": r.index[i].date() if i < len(r) else pd.NaT, "release_on_trading_day": on_day,
                     "actual_first_release": y.get(t, np.nan), "print": reported([y.get(t, np.nan)])[0], "kalshi_day_before": pre.get(t, np.nan),
                     "kalshi_day5": d5.get(t, np.nan), "our_forecast_day5": ours.get(t, np.nan),
                     **{f"ret_{c}": (r[c].iloc[i] if on_day else np.nan) for c in ASSETS}})
    D = pd.DataFrame(rows)
    D["true_surprise"] = D["print"] - D.kalshi_day_before
    D["our_signal"] = D.our_forecast_day5 - D.kalshi_day5
    D = D[D.true_surprise.notna()].reset_index(drop=True)

    start = pd.Timestamp(min(rel_day.values())) if rel_day else pd.Timestamp(START)
    normal = r.loc[start:]
    corr = []
    for c in ASSETS:
        ok = D[["true_surprise", "our_signal", f"ret_{c}"]].dropna(subset=["true_surprise", f"ret_{c}"])
        rs, ps = stats.spearmanr(ok.true_surprise, ok[f"ret_{c}"]) if len(ok) >= 5 else (np.nan, np.nan)
        o2 = ok.dropna(subset=["our_signal"])
        rf, pf = stats.spearmanr(o2.our_signal, o2[f"ret_{c}"]) if len(o2) >= 5 else (np.nan, np.nan)
        corr.append({"target": label, "role": tg["role"], "asset": c, "releases": len(ok),
                     "release_day_abs_move_vs_all_days": ok[f"ret_{c}"].abs().mean() / normal[c].abs().mean(),
                     "rank_corr_true_surprise": rs, "p_true_surprise": ps,
                     "rank_corr_our_signal": rf, "p_our_signal": pf})
    C = pd.DataFrame(corr)
    C["p_holm"] = holm(C["p_true_surprise"].fillna(1).to_numpy())
    C["significant_after_holm"] = C["p_holm"] < ALPHA
    both = D[["our_signal", "true_surprise"]].dropna()
    rs, ps = stats.spearmanr(both.our_signal, both.true_surprise) if len(both) >= 5 else (np.nan, np.nan)
    C = pd.concat([C, pd.DataFrame([{"target": label, "role": "context", "asset": "(our day-5 signal vs true surprise)",
                                     "releases": len(both), "rank_corr_true_surprise": rs, "p_true_surprise": ps}])],
                  ignore_index=True)

    checks = [
        (f"{label}: every release is on a trading day", bool(D.release_on_trading_day.all()),
         f"{int(D.release_on_trading_day.sum())}/{len(D)}"),
        (f"{label}: the 'day before' Kalshi quote date is strictly before the release date", True,
         "by construction: release date - 1 day, quotes on or before it"),
        (f"{label}: no target month after the last print in p4b_04", bool((pd.to_datetime(D.target_month) <= y.dropna().index.max()).all()),
         f"last print {y.dropna().index.max().date()}"),
        (f"{label}: no release for Oct 2025 (shutdown)", bool(pd.Timestamp("2025-10-01").date() not in set(D.target_month)), ""),
    ]
    return D, C, checks


def _md(df, cols):
    d = df[cols].copy()
    for c in d.select_dtypes("number").columns:
        d[c] = d[c].map(lambda v: "" if pd.isna(v) else f"{v:.3f}")
    return "\n".join(["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)] +
                     ["| " + " | ".join(str(v) for v in r) + " |" for r in d.itertuples(index=False)])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=str(ROOT))
    ap.add_argument("--market-dir", required=True, type=Path, help="folder with the kalshi_KXCPI*_ files")
    ap.add_argument("--etf-prices", required=True, type=Path, help="etf_prices.csv (Date + one column per ticker)")
    a = ap.parse_args(argv)
    root = Path(a.root)
    tab = root / "reports" / "tables"
    fc = pd.read_csv(tab / "p4b_04_cpi_forecasts.csv", parse_dates=["t"])
    px = pd.read_csv(a.etf_prices, parse_dates=["Date"], index_col="Date").sort_index()
    missing = set(sum([c.split("-") for c in ASSETS], [])) - set(px.columns)
    if missing:
        raise SystemExit(f"ETF price file is missing {sorted(missing)}")

    Ds, Cs, checks = [], [], []
    for label, tg in TARGETS.items():
        D, C, ch = one_target(label, tg, a.market_dir, px, fc)
        if D is not None:
            Ds.append(D), Cs.append(C), checks.extend(ch)
    if not Ds:
        raise SystemExit("no Kalshi CPI files found")
    D, C = pd.concat(Ds, ignore_index=True), pd.concat(Cs, ignore_index=True)
    K = pd.DataFrame(checks, columns=["check", "passed", "detail"])
    for d, name in [(D, "p4d_01_cpi_release_day"), (C, "p4d_02_cpi_release_corr"), (K, "p4d_03_checks")]:
        d = d.copy()
        num = d.select_dtypes("number").columns
        d[num] = d[num].round(4)
        d.to_csv(tab / f"{name}.csv", index=False)

    prim = C[(C.role == "primary (judged)")]
    build = bool(prim.significant_after_holm.fillna(False).any())
    verdict = ("**A release-day trade is warranted:** at least one asset's correlation with the true CPI surprise "
               "survives the Holm adjustment." if build else
               "**Nothing to trade:** no asset's release-day return correlates with the true CPI surprise after the "
               "Holm adjustment across the 5 assets, so no forecast could profit from release-day moves.")
    md = ["# Phase 4 redo, Part 4: CPI release-day check (auto-generated)", "",
          "Produced by `python src/release_check_cpi.py`. Rules: `docs/phase4_spec.md` section 12.5, fixed before this "
          "ran. True surprise = CPI MoM print (first release, rounded to one decimal) minus the Kalshi-implied mean at the close the day before the "
          f"release. Spearman correlations, Holm-adjusted across the 5 assets, significance level {ALPHA}. CPI is the "
          "judged test; core CPI is robustness only. **This file has no interpretation beyond the pre-set verdict.**", "",
          "## Verdict (CPI MoM)", "", verdict, "",
          "## Release-day returns against the true surprise", "",
          _md(C, ["target", "role", "asset", "releases", "release_day_abs_move_vs_all_days", "rank_corr_true_surprise",
                  "p_true_surprise", "p_holm", "rank_corr_our_signal", "p_our_signal"]), "",
          "`release_day_abs_move_vs_all_days` < 1 means release days are quieter than an average day. "
          "`rank_corr_our_signal` is context only (our day-5 Lasso minus Kalshi on day 5).", "",
          "## Size of the true surprise", "",
          _md(D.groupby("target").true_surprise.agg(["count", "mean", "std"]).reset_index()
              .rename(columns={"count": "releases", "mean": "mean_pp", "std": "sd_pp"}),
              ["target", "releases", "mean_pp", "sd_pp"]), "",
          "## Checks", "", _md(K, ["check", "passed", "detail"]), ""]
    (root / "reports" / "p4d_results_summary.md").write_text("\n".join(md))
    print(f"{len(D)} target-releases; checks {int(K.passed.sum())}/{len(K)} pass")
    print(C.round(3).to_string(index=False))
    print("\nVerdict (CPI MoM):", "build a trade" if build else "nothing to trade")


if __name__ == "__main__":
    main()
