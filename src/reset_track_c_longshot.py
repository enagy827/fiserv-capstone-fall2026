"""
Strategy reset, Track C (docs/strategy_reset_oct28.md): is there a favourite-longshot bias in Kalshi's inflation
contracts, and can it be traded after fees?

    python src/reset_track_c_longshot.py --market-dirs data/market/2026-10-08 data/market/2026-10-13

Rules fixed before running (written Oct 28, before any of these numbers existed):
  - Series: KXCPI, KXCPICORE (Oct 13 pull) and KXPCECORE (Oct 8 pull). Settled contracts only, paid on Kalshi's result.
  - Snapshot (primary): the same trade dates Phase 4 used, so nothing new is chosen here: day 5 of the following month
    for CPI and core CPI, day 19 for core PCE (market_data.trade_date). Quote = latest daily candle on or before the
    snapshot, at most 5 days old (market_data rule). Robustness: snapshots 1, 3 and 10 days before the contract closes.
  - Calibration test: contracts whose YES mid is between 2c and 15c ("longshots"). Gap = win rate - average mid.
    One-sided p from a bootstrap that resamples whole events (series x target month), since contracts in one event
    share one outcome. Same test for favourites (mid 85c to 98c), where the bias predicts gap > 0.
  - Strategy: in every event, buy NO on each longshot (YES bid >= 2c, YES mid <= 15c). Price paid = 1 - YES bid (we
    cross the spread). Kalshi taker fee 0.07 * P * (1 - P) per contract, rounded up to the cent per order. Each event
    gets the same stake (1% of starting equity, split evenly across its longshots); events are taken in release order.
  - Pass (all four): (1) longshot gap < 0 with p < 0.10, pooled over the three series; (2) strategy total return > 0
    after fees with event-bootstrap P(loss) < 0.20; (3) return > 0 in both halves of the sample (split at the median
    event date); (4) return > 0 in at least 2 of the 3 series.
  - This is a market-structure test. FSBI plays no part in it. The FSBI filter (skip a longshot when Track A's price
    signal points toward it) is only run after Track A passes, and is reported as a separate row.

Writes reports/tables/rc_01_contracts.csv (one row per contract x snapshot), rc_02_calibration.csv, rc_03_strategy.csv,
rc_04_trades.csv and reports/rc_results_summary.md. Needs only the Kalshi pulls (team Drive, data/market/...).
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import market_data as MD                                            # noqa: E402

SERIES = {"KXCPI": "day5", "KXCPICORE": "day5", "KXPCECORE": "day19"}
LONG_LO, LONG_HI = 0.02, 0.15          # longshot band (YES mid)
FAV_LO, FAV_HI = 0.85, 0.98            # favourite band
MAX_AGE = 5                            # days, market_data rule
STAKE = 0.01                           # share of starting equity per event
FEE_RATE = 0.07
REPS = 5000
SEED = 20261028
ROBUST_DAYS = [1, 3, 10]               # snapshots this many days before the contract closes


def find_files(dirs, series):
    for d in dirs:
        m, q = Path(d) / f"kalshi_{series}_markets.csv", Path(d) / f"kalshi_{series}_quotes.csv"
        if m.exists() and q.exists():
            return m, q
    return None, None


def snapshot_quotes(mk, q, when):
    """Latest quote per ticker on or before when[ticker] (a Timestamp), at most MAX_AGE days old."""
    q = q.merge(when.rename("snap"), left_on="ticker", right_index=True)
    q = q[(q["date"] <= q["snap"]) & (q["date"] >= q["snap"] - pd.Timedelta(days=MAX_AGE))]
    q = q.sort_values("date").groupby("ticker").tail(1)
    return q[["ticker", "date", "yes_bid", "yes_ask", "snap"]]


def load_series(mfile, qfile, series, date_key):
    mk = pd.read_csv(mfile)
    mk["target_month"] = MD.target_month_of(mk)
    mk["strike"] = MD.strike_of(mk)
    mk["close_time"] = pd.to_datetime(mk["close_time"], format="ISO8601", utc=True).dt.tz_localize(None).dt.normalize()
    mk = mk[mk["result"].isin(["yes", "no"])].copy()
    mk["won_yes"] = (mk["result"] == "yes").astype(int)
    q = pd.read_csv(qfile, parse_dates=["date"])
    for c in ("yes_bid", "yes_ask"):
        if q[c].max() > 1.5:                       # cents -> dollars if the pull stored cents
            q[c] = q[c] / 100.0
    out = []
    snaps = {"primary": mk.set_index("ticker")["target_month"].map(lambda t: MD.trade_date(t, date_key))}
    for k in ROBUST_DAYS:
        snaps[f"close-{k}d"] = mk.set_index("ticker")["close_time"] - pd.Timedelta(days=k)
    for name, when in snaps.items():
        s = snapshot_quotes(mk, q, when)
        s = s.merge(mk[["ticker", "target_month", "strike", "close_time", "won_yes"]], on="ticker")
        s = s[s["date"] < s["close_time"]]         # a quote must come before the market closes
        s["snapshot"] = name
        out.append(s)
    d = pd.concat(out, ignore_index=True)
    d["series"] = series
    d["event"] = series + "|" + d["target_month"].astype(str)
    d["mid"] = (d["yes_bid"] + d["yes_ask"]) / 2
    return d


def fee(p, n):
    """Kalshi taker fee for n contracts at price p, rounded up to the cent (fee schedule assumption, spec 4)."""
    return np.ceil(FEE_RATE * n * p * (1 - p) * 100 - 1e-9) / 100


def event_bootstrap(df, stat, reps=REPS, seed=SEED):
    """Resample whole events with replacement; return the bootstrap distribution of stat(df)."""
    rng = np.random.default_rng(seed)
    groups = [g for _, g in df.groupby("event")]
    vals = np.empty(reps)
    for i in range(reps):
        pick = rng.integers(0, len(groups), len(groups))
        vals[i] = stat(pd.concat([groups[j] for j in pick], ignore_index=True))
    return vals


def price_null_p(g, band_mask, side, reps=REPS, seed=SEED):
    """Check p-value (spec 13.2): simulate outcomes as if quoted prices were exactly right. Per event, the ladder's
    mids are made non-increasing in the strike (P(print > k)), one uniform draw u settles every strike at once
    (YES if u < P(> k)), so contracts in an event stay consistent. Returns P(simulated gap as extreme as observed)."""
    rng = np.random.default_rng(seed)
    obs = g.loc[band_mask, "won_yes"].mean() - g.loc[band_mask, "mid"].mean()
    evs = []
    for _, e in g.groupby("event"):
        e = e.sort_values("strike")
        p = np.minimum.accumulate(np.clip(e["mid"].to_numpy(float), 0, 1))
        evs.append((p, band_mask.loc[e.index].to_numpy(), e["mid"].to_numpy(float)))
    sims = np.empty(reps)
    for i in range(reps):
        wins, mids = [], []
        for p, m, mid in evs:
            if m.any():
                u = rng.random()
                wins.append((u < p)[m]); mids.append(mid[m])
        sims[i] = np.concatenate(wins).mean() - np.concatenate(mids).mean()
    return float(np.mean(sims <= obs)) if side < 0 else float(np.mean(sims >= obs))


def calibration(d):
    rows = []
    bins = [0, .02, .05, .10, .15, .25, .50, .75, .85, .90, .95, .98, 1.0001]
    for snap, g in d.groupby("snapshot"):
        g = g.assign(bucket=pd.cut(g["mid"], bins, right=False))
        for b, h in g.groupby("bucket", observed=True):
            rows.append(dict(snapshot=snap, band=str(b), contracts=len(h), events=h["event"].nunique(),
                             avg_mid=h["mid"].mean(), win_rate=h["won_yes"].mean(),
                             gap=h["won_yes"].mean() - h["mid"].mean()))
        for name, lo, hi, side in [("LONGSHOTS", LONG_LO, LONG_HI, -1), ("FAVOURITES", FAV_LO, FAV_HI, +1)]:
            h = g[(g["mid"] >= lo) & (g["mid"] <= hi)]
            if h["event"].nunique() < 5:
                continue
            gap = h["won_yes"].mean() - h["mid"].mean()
            boot = event_bootstrap(h, lambda x: x["won_yes"].mean() - x["mid"].mean())
            p = float(np.mean(boot >= 0)) if side < 0 else float(np.mean(boot <= 0))
            mask = (g["mid"] >= lo) & (g["mid"] <= hi)
            rows.append(dict(snapshot=snap, band=name, contracts=len(h), events=h["event"].nunique(),
                             avg_mid=h["mid"].mean(), win_rate=h["won_yes"].mean(), gap=gap,
                             p_one_sided=p, p_price_null=price_null_p(g, mask, side),
                             ci90_lo=np.percentile(boot, 5), ci90_hi=np.percentile(boot, 95)))
    return pd.DataFrame(rows)


def trades(d):
    """Buy NO on every longshot in each event at 1 - YES bid, equal stake per event."""
    t = d[(d["yes_bid"] >= LONG_LO) & (d["mid"] <= LONG_HI)].copy()
    t["no_price"] = 1 - t["yes_bid"]
    t["n_in_event"] = t.groupby(["snapshot", "event"])["ticker"].transform("count")
    t["dollars"] = 10000 * STAKE / t["n_in_event"]
    t["contracts"] = np.floor(t["dollars"] / t["no_price"])
    t = t[t["contracts"] > 0]
    t["cost"] = t["contracts"] * t["no_price"]
    t["fee"] = fee(t["no_price"].to_numpy(), t["contracts"].to_numpy())
    t["payout"] = t["contracts"] * (1 - t["won_yes"])
    t["pnl"] = t["payout"] - t["cost"] - t["fee"]
    return t


def summarize(t, label):
    ev = t.groupby("event").agg(pnl=("pnl", "sum"), close=("close_time", "max")).sort_values("close")
    if ev.empty:
        return dict(label=label, events=0)
    eq = 10000 + ev["pnl"].cumsum()
    r = ev["pnl"] / 10000
    boot = event_bootstrap(t, lambda x: x["pnl"].sum())
    half = ev["close"].median()
    return dict(label=label, events=len(ev), contracts_traded=int(t["contracts"].sum()),
                total_return_pct=100 * ev["pnl"].sum() / 10000, fees=t["fee"].sum(),
                win_rate_contracts=float((t["won_yes"] == 0).mean()),
                event_hit_rate=float((ev["pnl"] > 0).mean()),
                sharpe_per_event=float(r.mean() / r.std()) if r.std() > 0 else np.nan,
                max_drawdown_pct=float(100 * (1 - eq / eq.cummax()).max()),
                worst_event_pct=float(100 * r.min()),
                p_loss=float(np.mean(boot <= 0)),
                first_half_pct=100 * ev.loc[ev["close"] <= half, "pnl"].sum() / 10000,
                second_half_pct=100 * ev.loc[ev["close"] > half, "pnl"].sum() / 10000)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--market-dirs", nargs="+", required=True)
    ap.add_argument("--root", default=str(ROOT))
    a = ap.parse_args(argv)
    tab = Path(a.root) / "reports" / "tables"
    tab.mkdir(parents=True, exist_ok=True)

    parts = []
    for s, key in SERIES.items():
        m, q = find_files(a.market_dirs, s)
        if m is None:
            print(f"WARNING: no pull found for {s}; skipped")
            continue
        parts.append(load_series(m, q, s, key))
    if not parts:
        sys.exit("no Kalshi files found")
    d = pd.concat(parts, ignore_index=True)
    d.to_csv(tab / "rc_01_contracts.csv", index=False)

    cal = calibration(d)
    cal.to_csv(tab / "rc_02_calibration.csv", index=False)

    t = trades(d)
    t.to_csv(tab / "rc_04_trades.csv", index=False)
    rows = []
    for snap, g in t.groupby("snapshot"):
        rows.append(dict(snapshot=snap, **summarize(g, "all series")))
        for s, h in g.groupby("series"):
            rows.append(dict(snapshot=snap, **summarize(h, s)))
    st = pd.DataFrame(rows)
    st.to_csv(tab / "rc_03_strategy.csv", index=False)

    # verdict on the primary snapshot only
    c = cal[(cal["snapshot"] == "primary") & (cal["band"] == "LONGSHOTS")]
    p_all = st[(st["snapshot"] == "primary") & (st["label"] == "all series")]
    p_ser = st[(st["snapshot"] == "primary") & (st["label"] != "all series")]
    crit = {
        "1 longshots win less than price (p < 0.10)": bool(len(c) and c["gap"].iloc[0] < 0 and c["p_one_sided"].iloc[0] < 0.10),
        "2 strategy > 0 after fees, P(loss) < 0.20": bool(len(p_all) and p_all["total_return_pct"].iloc[0] > 0 and p_all["p_loss"].iloc[0] < 0.20),
        "3 positive in both halves": bool(len(p_all) and p_all["first_half_pct"].iloc[0] > 0 and p_all["second_half_pct"].iloc[0] > 0),
        "4 positive in >= 2 of 3 series": bool((p_ser["total_return_pct"] > 0).sum() >= 2),
    }
    verdict = "PASS" if all(crit.values()) else f"no pass ({sum(crit.values())}/4 criteria)"
    lines = ["# Track C: Kalshi longshot bias (auto-generated)", "",
             f"Contracts x snapshots: {len(d)}; events: {d['event'].nunique()}. Verdict (primary snapshot): **{verdict}**", ""]
    lines += [f"- {k}: {'yes' if v else 'no'}" for k, v in crit.items()]
    lines += ["", "## Calibration (primary snapshot)", "", cal[cal["snapshot"] == "primary"].round(4).to_markdown(index=False),
              "", "## Strategy", "", st.round(4).to_markdown(index=False)]
    (Path(a.root) / "reports" / "rc_results_summary.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines[:8]))


if __name__ == "__main__":
    main()
