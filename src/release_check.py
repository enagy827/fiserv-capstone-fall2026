"""
Phase 4, Strategy 2 check: is there anything to trade in ETFs on PCE release days? (spec section 5)

    python src/release_check.py --market-dir data/market/2026-10-08

Strategy 2 would take a position at the close before each PCE release and exit at the close on release day, betting
that the release moves rates and consumer ETFs in the direction of the surprise. Before building it, this script asks
the two questions it rests on, for core PCE (the series Kalshi prices):
  1. Do ETFs move with the TRUE surprise (actual first release minus Kalshi's expectation the day before)?
     If not, no forecast can make money from release-day moves.
  2. Does OUR day-19 signal (final model minus Kalshi's expectation on day 19) line up with the true surprise?

Release dates are the Kalshi market close times (contracts close a few minutes before the 8:30 ET release).
Writes reports/tables/p4_08_release_day.csv (one row per release) and p4_09_release_corr.csv.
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
import trading as T                                              # noqa: E402

ASSETS = ["TLT", "IEF", "SHY", "SPY", "XRT", "XLY-XLP"]
WINDOW = ("2024-11-01", "2026-07-01")                           # target months with Kalshi quotes on the trade date


def kalshi_implied_asof(mk, q, asof, max_age_days=5):
    """Kalshi-implied expected print for each target month, from the latest quotes on or before asof[t]."""
    out = {}
    for t, g in q.groupby("tm"):
        if t not in asof:
            continue
        g = g[(g.date <= asof[t]) & (g.date >= asof[t] - pd.Timedelta(days=max_age_days))]
        g = g.sort_values("date").groupby("k").tail(1)
        if len(g) >= 2:
            bid = g.set_index("k").yes_bid.to_frame(t).T
            ask = g.set_index("k").yes_ask.to_frame(t).T
            out[t] = MD.implied_mean(bid, ask).iloc[0]
    return pd.Series(out, dtype=float)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=str(ROOT))
    ap.add_argument("--market-dir", required=True)
    a = ap.parse_args(argv)
    root, md = Path(a.root), Path(a.market_dir)
    tab = root / "reports" / "tables"
    mk = pd.read_csv(md / "kalshi_KXPCECORE_markets.csv")
    mk["tm"], mk["k"] = MD.target_month_of(mk), MD.strike_of(mk)
    q = pd.read_csv(md / "kalshi_KXPCECORE_quotes.csv", parse_dates=["date"]).merge(mk[["ticker", "tm", "k"]], on="ticker")
    px = pd.read_csv(md / "etf_prices.csv", parse_dates=["Date"], index_col="Date").sort_index()

    release = pd.to_datetime(mk.close_time, utc=True, format="ISO8601").dt.tz_convert("America/New_York").groupby(mk.tm).min()
    release = release[(release.index >= WINDOW[0]) & (release.index <= WINDOW[1])]
    rel_day = {t: d.tz_localize(None).normalize() for t, d in release.items()}

    pre = kalshi_implied_asof(mk, q, {t: d - pd.Timedelta(days=1) for t, d in rel_day.items()})
    d19 = kalshi_implied_asof(mk, q, {t: MD.trade_date(t, "day19") for t in rel_day})
    preds = T.load_predictions(tab)
    y = T.series(preds, "day19", "pcepilfe", T.MEAN_ARM)[1]
    spec = T.arm_specs(tab, "day19", "pcepilfe")["main"]
    mu = T.series(preds, "day19", "pcepilfe", spec)[0]

    r = px.pct_change(fill_method=None)
    r["XLY-XLP"] = r["XLY"] - r["XLP"]
    rows = []
    for t, d in rel_day.items():
        i = r.index.searchsorted(d)                           # release-day close vs the previous close
        rows.append({"target_month": t.date(), "release_et": release[t].strftime("%Y-%m-%d %H:%M"),
                     "actual": y.get(t, np.nan), "kalshi_day_before": pre.get(t, np.nan),
                     "kalshi_day19": d19.get(t, np.nan), "our_forecast_day19": mu.get(t, np.nan),
                     **{f"ret_{c}": r[c].iloc[i] for c in ASSETS}})
    D = pd.DataFrame(rows)
    D["true_surprise"] = D.actual - D.kalshi_day_before
    D["our_signal"] = D.our_forecast_day19 - D.kalshi_day19

    normal = r.loc[WINDOW[0]:pd.Timestamp(WINDOW[1]) + pd.DateOffset(months=2)]
    corr = []
    for c in ASSETS:
        rs, ps = stats.spearmanr(D.true_surprise, D[f"ret_{c}"], nan_policy="omit")
        rf, pf = stats.spearmanr(D.our_signal, D[f"ret_{c}"], nan_policy="omit")
        corr.append({"asset": c, "releases": int(D[f"ret_{c}"].notna().sum()),
                     "release_day_abs_move_vs_all_days": D[f"ret_{c}"].abs().mean() / normal[c].abs().mean(),
                     "rank_corr_true_surprise": rs, "p_true_surprise": ps,
                     "rank_corr_our_signal": rf, "p_our_signal": pf})
    C = pd.DataFrame(corr)
    rs, ps = stats.spearmanr(D.our_signal, D.true_surprise, nan_policy="omit")
    C = pd.concat([C, pd.DataFrame([{"asset": "(our signal vs true surprise)", "releases": len(D),
                                     "rank_corr_true_surprise": rs, "p_true_surprise": ps}])], ignore_index=True)
    for d, name in [(D, "p4_08_release_day"), (C, "p4_09_release_corr")]:
        d = d.copy()
        num = d.select_dtypes("number").columns
        d[num] = d[num].round(4)
        d.to_csv(tab / f"{name}.csv", index=False)
    print(f"{len(D)} releases; true surprise sd {D.true_surprise.std():.3f} pp")
    print(C.round(2).to_string(index=False))


if __name__ == "__main__":
    main()
