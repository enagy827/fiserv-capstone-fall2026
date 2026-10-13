"""
Phase 4 redo, Part 3 (spec section 12.4): Strategy 5, FSBI sectors vs matching ETFs in the window before CPI.

    python src/sector_window.py --prices data/market/2026-10-08/etf_prices.csv
    python src/sector_window.py --prices ... --reps 500       # fewer random-timing shuffles (quick check)

FSBI for month t is published on the 1st of month t+1; CPI for month t comes out around the 10th to 13th. For each
month this trades the gap: enter at the close of the first trading day on or after the 2nd, exit at the close of the
last trading day before the CPI release (data/interim/release_calendar.csv).

Pairs, fixed before testing (spec 12.4):  FSBI retail (44-45) -> XRT - SPY;  FSBI total sales -> XLY - XLP;
FSBI construction (23) -> XHB - SPY (ITB - SPY as robustness).
Signal: the sector's FSBI sales MoM (SA) for month t minus its own trailing 12-month mean (months t-12 .. t-1).
Positive -> long the first leg, short the second; negative -> the reverse. Each leg 50% of equity, 5 bps per leg on
entry and exit, no stops. Criteria (as Strategy 3): net return > 0, beats always-long, bootstrap P(loss) < 20%,
at least 10 trades, random-timing percentile >= 95 (Holm-adjusted across the 3 pairs).

Writes reports/tables/p4c_01_trades.csv, p4c_02_summary.csv, p4c_03_checks.csv and reports/p4c_results_summary.md.
The FSBI values are today's revised history (restated Dec 2025), not what was published on each 2nd.
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bonus_helpers as B                                       # noqa: E402
import trading as T                                             # noqa: E402
from preprocess import load_table                               # noqa: E402

PAIRS = {  # name: (FSBI column, long leg, short leg, role)
    "retail: XRT-SPY": ("sec_44_45_sales_mom_sa", "XRT", "SPY", "primary"),
    "total: XLY-XLP": ("fsbi_sales_mom_sa", "XLY", "XLP", "primary"),
    "construction: XHB-SPY": ("sec_23_sales_mom_sa", "XHB", "SPY", "primary"),
    "construction: ITB-SPY": ("sec_23_sales_mom_sa", "ITB", "SPY", "robustness"),
}
LEG = 0.5            # each leg as a share of equity
COST = 5e-4          # per leg, per side
SEED = 0


def windows(months, px_index, cpi_rel):
    """Entry and exit dates per target month: first trading day >= the 2nd of t+1, last trading day < CPI release."""
    rows = {}
    for t in months:
        if t not in cpi_rel.index or pd.isna(cpi_rel[t]):
            continue
        d2 = (t + pd.DateOffset(months=1)).replace(day=2)
        i = px_index.searchsorted(d2)
        j = px_index.searchsorted(cpi_rel[t]) - 1
        if i < len(px_index) and j >= 0 and j < len(px_index) and px_index[j] > px_index[i]:
            rows[t] = (px_index[i], px_index[j], cpi_rel[t])
    return pd.DataFrame(rows, index=["entry", "exit", "cpi_release"]).T


def signal(col_series):
    """FSBI MoM for month t minus the mean of months t-12 .. t-1 (past only)."""
    past = col_series.shift(1).rolling(12, min_periods=12).mean()
    return col_series - past


def trade_returns(sig, win, px, long_leg, short_leg):
    """Per-trade return on equity: side * LEG * (r_long - r_short) minus costs on both legs at entry and exit."""
    rows = []
    for t, w in win.iterrows():
        s = sig.get(t, np.nan)
        if not np.isfinite(s) or s == 0:
            continue
        side = 1.0 if s > 0 else -1.0
        rl = px.at[w.exit, long_leg] / px.at[w.entry, long_leg] - 1
        rs = px.at[w.exit, short_leg] / px.at[w.entry, short_leg] - 1
        ret = side * LEG * (rl - rs) - 4 * LEG * COST
        rows.append({"t": t, "entry": w.entry.date(), "exit": w.exit.date(), "cpi_release": w.cpi_release.date(),
                     "signal": s, "side": int(side), "r_long_leg": rl, "r_short_leg": rs, "ret": ret})
    return pd.DataFrame(rows)


def stats(r):
    r = np.asarray(r, float)
    eq = np.cumprod(1 + r)
    n_per_year = 12
    return {"trades": len(r), "total_return_pct": 100 * (eq[-1] - 1) if len(r) else 0.0,
            "mean_trade_pct": 100 * r.mean() if len(r) else np.nan,
            "win_rate": float((r > 0).mean()) if len(r) else np.nan,
            "sharpe_ann": float(r.mean() / r.std(ddof=1) * np.sqrt(n_per_year)) if len(r) > 1 and r.std(ddof=1) > 0 else np.nan,
            "max_drawdown_pct": 100 * T.max_drawdown(eq, 1.0) if len(r) else 0.0}


def random_timing(tr, reps, seed=SEED):
    """Total return when the same signs are reassigned to random months (5,000 shuffles in the full run)."""
    rng = np.random.default_rng(seed)
    gross = (tr["ret"] + 4 * LEG * COST) / tr["side"]          # side-free spread return per trade
    sides = tr["side"].to_numpy()
    out = np.empty(reps)
    for i in range(reps):
        s = rng.permutation(sides)
        out[i] = np.prod(1 + s * gross.to_numpy() - 4 * LEG * COST) - 1
    actual = np.prod(1 + tr["ret"].to_numpy()) - 1
    return float(100 * (out < actual).mean()), float((out >= actual).mean())


def run(root, prices, reps):
    tab = root / "reports" / "tables"
    d5 = load_table("cpi", root).sort_index()
    cal = pd.read_csv(root / "data" / "interim" / "release_calendar.csv", parse_dates=["ref_period", "available_date"])
    cpi_rel = cal[cal.series_id == "CPIAUCSL"].set_index("ref_period")["available_date"]
    px = pd.read_csv(prices, parse_dates=["Date"]).set_index("Date").sort_index()
    win = windows(d5.index, px.index, cpi_rel)
    post = pd.Timestamp("2022-07-01")
    wins = {"headline (Jul 2022 on)": lambda x: x[x.t >= post],
            "Strategy 3 window (Aug 2024 - Jul 2026)": lambda x: x[(x.t >= "2024-08-01") & (x.t <= "2026-07-01")],
            "full sample": lambda x: x}
    trades, rows = [], []
    for name, (col, lg, sg, role) in PAIRS.items():
        sig = signal(d5[col])
        tr = trade_returns(sig, win, px, lg, sg).assign(pair=name, role=role)
        trades.append(tr)
        for wname, f in wins.items():
            x = f(tr)
            if len(x) < 3:
                continue
            al = x.assign(ret=LEG * (x.r_long_leg - x.r_short_leg) - 4 * LEG * COST)   # always long the first leg
            pct, p_rt = random_timing(x, reps)
            bb = T.block_bootstrap(x["ret"].to_numpy(), block=3, reps=5000, seed=SEED)
            rows.append({"pair": name, "role": role, "window": wname, "first": x.t.min().date(), "last": x.t.max().date(),
                         **stats(x["ret"]), "always_long_return_pct": stats(al["ret"])["total_return_pct"],
                         "random_timing_pctile": pct, "random_timing_p": p_rt, "p_loss": bb.get("p_loss", np.nan),
                         "ret_p5": bb.get("ret_p5", np.nan), "ret_p95": bb.get("ret_p95", np.nan),
                         "longs": int((x.side > 0).sum())})
    summ = pd.DataFrame(rows)
    head = summ["window"].str.startswith("headline") & (summ["role"] == "primary")
    summ["p_holm"] = np.nan
    summ.loc[head, "p_holm"] = B.holm(summ.loc[head, "random_timing_p"].to_numpy())
    crit = lambda r: [r.total_return_pct > 0, r.total_return_pct > r.always_long_return_pct, r.p_loss < 0.20,
                      r.trades >= 10, (r.p_holm < 0.05) if np.isfinite(r.p_holm) else r.random_timing_pctile >= 95]
    summ["criteria_met"] = summ.apply(lambda r: sum(crit(r)), axis=1)
    summ["verdict"] = np.where(summ["criteria_met"] == 5, "EDGE (all 5 criteria)",
                               "no edge (" + summ["criteria_met"].astype(str) + "/5 criteria)")
    summ.loc[~head, "verdict"] = "robustness: " + summ.loc[~head, "verdict"]
    trades = pd.concat(trades, ignore_index=True)

    # checks
    chk = []
    w = win.copy()
    chk.append(("every entry is on or after the 2nd of the month after the target month (FSBI is out on the 1st)",
                bool(all(e >= (t + pd.DateOffset(months=1)).replace(day=2) for t, e in w.entry.items())), f"{len(w)} windows"))
    chk.append(("every exit is a trading day strictly before that month's CPI release",
                bool((w.exit < w.cpi_release).all()), ""))
    chk.append(("no window for Oct 2025 (no CPI release during the shutdown)", pd.Timestamp("2025-10-01") not in w.index, ""))
    s_chk = signal(d5[PAIRS["total: XLY-XLP"][0]])
    t0 = pd.Timestamp("2024-03-01")
    d_s = d5[PAIRS["total: XLY-XLP"][0]].copy()
    d_s[d_s.index > t0] = 999.0
    chk.append(("the signal for a month does not change when every later FSBI value is scrambled",
                bool(np.isclose(s_chk[t0], signal(d_s)[t0])), ""))
    chk.append(("returns use only prices from entry to exit (recomputed from the price file)",
                bool(np.allclose(trades.r_long_leg, [px.at[pd.Timestamp(x), PAIRS[p][1]] / px.at[pd.Timestamp(e), PAIRS[p][1]] - 1
                                                     for e, x, p in zip(trades.entry, trades.exit, trades.pair)])), ""))
    checks = pd.DataFrame(chk, columns=["check", "passed", "detail"])
    trades.to_csv(tab / "p4c_01_trades.csv", index=False)
    summ.round(4).to_csv(tab / "p4c_02_summary.csv", index=False)
    checks.to_csv(tab / "p4c_03_checks.csv", index=False)
    write_md(root, summ, checks)
    return summ, checks


def write_md(root, summ, checks):
    cols = ["pair", "window", "trades", "total_return_pct", "always_long_return_pct", "sharpe_ann", "max_drawdown_pct",
            "p_loss", "random_timing_pctile", "p_holm", "verdict"]
    f = lambda v: f"{v:.3f}" if isinstance(v, float) else str(v)
    lines = ["| " + " | ".join(cols) + " |", "|" + "|".join(["---"] * len(cols)) + "|"]
    lines += ["| " + " | ".join("" if pd.isna(r[c]) else f(r[c]) for c in cols) + " |" for _, r in summ.iterrows()]
    txt = ["# Phase 4 redo, Part 3: FSBI sectors vs ETFs before CPI (auto-generated)", "",
           "Produced by `python src/sector_window.py`. Rules: `docs/phase4_spec.md` section 12.4, fixed before this ran. "
           "Returns are per trade from the first trading day on or after the 2nd to the day before the CPI release, "
           "each leg 50% of equity, net of 5 bps per leg per side. `p_holm` is the random-timing p-value, Holm-adjusted "
           "across the three primary pairs (headline window only).", "", *lines, "", "## Checks", "",
           "| check | passed |", "|---|---|", *[f"| {r.check} | {r.passed} |" for r in checks.itertuples()], "",
           "The implied price test (spec 12.4) is not run: it waits on Fiserv's answer about when the real index is "
           "published and what CPI it uses.", ""]
    (root / "reports" / "p4c_results_summary.md").write_text("\n".join(txt), encoding="utf-8")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--prices", required=True, type=Path)
    ap.add_argument("--root", type=Path, default=ROOT)
    ap.add_argument("--reps", type=int, default=5000)
    a = ap.parse_args(argv)
    summ, checks = run(a.root, a.prices if a.prices.is_absolute() else a.root / a.prices, a.reps)
    print(summ[["pair", "window", "trades", "total_return_pct", "always_long_return_pct", "random_timing_pctile",
                "p_loss", "verdict"]].to_string(index=False))
    print(f"\n{int(checks.passed.sum())} of {len(checks)} checks pass")
    if not checks.passed.all():
        print(checks[~checks.passed].to_string(index=False))
        sys.exit(1)


if __name__ == "__main__":
    main()
