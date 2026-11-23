"""
Phase 5 fresh-data check (spec 14.6): paper-trade Strategy 1 (core PCE contracts vs Kalshi) and Strategy 3 (sector
tilt) on target months after Jul 2026, which no model or rule was chosen on. Not a pass/fail test: one or two months.

    python src/phase5_fresh.py --preds data/fresh_2026-11-08/p3_predictions.csv --market-dir data/market/2026-11-08

--preds is a p3_predictions.csv from a Phase 1 + Phase 3 rebuild on newer FSBI and FRED data (made in a separate copy
of the repo so the committed tables stay untouched). The model specs are the committed ones (reports/tables, fixed
rule), so the models are the same; only the data is newer. Writes reports/tables/p5_05_fresh.csv and prints it.
"""
import argparse
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import trading as T                                              # noqa: E402
import sector_tilt as ST                                         # noqa: E402

RULE = "fixed"
LAST_SCORED = pd.Timestamp("2026-07-01")                         # last target month in the Phase 4/5 tables


def tilt_rows(preds, tab, px):
    mean, y = T.series(preds, "day19", "pce", T.MEAN_ARM)
    specs = T.arm_specs(tab, "day19", "pce", RULE)
    new = [t for t in y.dropna().index if t > LAST_SCORED]
    sigs = {arm: T.series(preds, "day19", "pce", specs[arm])[0] - mean for arm in ["main", "FSBI"]}
    sigs["always long (benchmark)"] = pd.Series(1.0, index=new)
    rows = []
    cfg = ST.TiltConfig()
    for pair, (a, b) in ST.PAIRS.items():
        spread = (px[a].pct_change(fill_method=None) - px[b].pct_change(fill_method=None)).fillna(0.0)
        ent = ST.entry_dates(new, px.index)
        for arm, s in sigs.items():
            s = s.reindex(new).dropna()
            _, mon = ST.run_tilt(s, px, pair, cfg, pd.DatetimeIndex(new))         # months with a full holding period
            done = set(mon.t) if len(mon) else set()
            for _, r in mon.iterrows():
                rows.append({"strategy": "S3 sector tilt", "case": pair, "arm": arm, "t": r.t.date(),
                             "forecast_minus_mean": None if arm.startswith("always") else round(float(s[r.t]), 4),
                             "actual_minus_mean": round(float(y[r.t] - mean[r.t]), 4), "side": int(r.side),
                             "entry": r.entry, "exit": r.exit, "return_pct": 100 * r.month_ret, "status": "closed"})
            for t in new:                                                         # still open: mark to the last close
                if t in done or t not in ent.index or t not in s.index:
                    continue
                d0 = ent[t]
                hist = spread.loc[:d0].iloc[-cfg.vol_window:]
                w = min(cfg.target_vol / (hist.std(ddof=1) * np.sqrt(252)), cfg.max_lev)
                side = np.sign(s[t])
                eq = 1 - 2 * cfg.cost_bps / 1e4 * w
                for d in spread.loc[d0:].index[1:]:
                    eq *= 1 + side * w * spread.loc[d]
                rows.append({"strategy": "S3 sector tilt", "case": pair, "arm": arm, "t": t.date(),
                             "forecast_minus_mean": None if arm.startswith("always") else round(float(s[t]), 4),
                             "actual_minus_mean": round(float(y[t] - mean[t]), 4), "side": int(side),
                             "entry": d0.date(), "exit": px.index[-1].date(), "return_pct": 100 * (eq - 1),
                             "status": f"open, marked to {px.index[-1].date()} (stops not applied)"})
    return rows


def contract_rows(preds, tab, market_dir):
    import run_phase4 as R4
    from market_data import load_kalshi
    cfg = T.Config()
    rows = []
    for date in ["day19", "day5"]:
        kal = load_kalshi(str(market_dir / "kalshi_KXPCECORE_markets.csv"),
                          str(market_dir / "kalshi_KXPCECORE_quotes.csv"), date)
        y = T.series(preds, date, "pcepilfe", T.MEAN_ARM)[1]
        fair, bid_ask, strikes, m_mu, outcome = R4.build_markets(preds, date, "pcepilfe", y, cfg, None, kal)["kalshi"]
        specs = T.arm_specs(tab, date, "pcepilfe", RULE)
        events = [t for t in y.dropna().index if t > LAST_SCORED and t in fair.index and fair.loc[t].notna().any()]
        for arm in ["main", "FSBI", "mean"]:
            mu = T.series(preds, date, "pcepilfe", specs[arm])[0]
            sc = T.rolling_scale(mu, y, cfg)
            tr, pa = T.run_contracts(mu, sc, y, fair, strikes, events, cfg, bid_ask, outcome=outcome)
            for t in events:
                trd = tr[tr.t == t] if len(tr) else tr
                rows.append({"strategy": "S1 core PCE contracts vs Kalshi", "case": date, "arm": arm,
                             "t": t.date(), "forecast": round(float(mu[t]), 3), "kalshi_implied": round(float(m_mu[t]), 3)
                             if m_mu is not None and t in m_mu.index else None, "actual": round(float(y[t]), 3),
                             "trade": (f"{trd.side.iloc[0]} >{trd.strike.iloc[0]}% at {trd.price.iloc[0]:.2f}"
                                       if len(trd) else "no trade"),
                             "won": int(trd.won.iloc[0]) if len(trd) else None,
                             "return_pct": float(100 * pa.loc[pa.t == t, "ret"].iloc[0]), "status": "settled"})
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=str(ROOT))
    ap.add_argument("--preds", required=True)
    ap.add_argument("--market-dir", required=True)
    a = ap.parse_args(argv)
    warnings.filterwarnings("ignore", category=RuntimeWarning)
    root = Path(a.root)
    tab = root / "reports" / "tables"
    preds = pd.read_csv(a.preds, parse_dates=["t"])
    preds = preds[preds.vintage == "first"]
    px = pd.read_csv(Path(a.market_dir) / "etf_prices.csv", parse_dates=["Date"], index_col="Date").sort_index()
    rows = contract_rows(preds, tab, Path(a.market_dir)) + tilt_rows(preds, tab, px)
    D = pd.DataFrame(rows)
    D["return_pct"] = D.return_pct.round(3)
    D.to_csv(tab / "p5_05_fresh.csv", index=False)
    pd.set_option("display.width", 250)
    print(D.to_string(index=False))


if __name__ == "__main__":
    main()
