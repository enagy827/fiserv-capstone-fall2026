"""
Phase 4, Strategy 3: monthly sector tilt on the PCE spending forecast (rules: docs/phase4_spec.md, section 5).

    python src/sector_tilt.py --prices data/market/2026-10-08/etf_prices.csv
    python src/sector_tilt.py --prices ... --rule fixed     # main arm = Lasso on history + public data
    python src/sector_tilt.py --prices ... --reps 200       # fewer random-timing shuffles: a quick check (the full run takes ~7 min)

Signal: forecast of PCE spending MoM for month t minus the walk-forward training mean, known on day 19 of month t+1.
Position: long XLY / short XLP when the signal is positive, the reverse when negative (XRT - XLP as a secondary
variant), vol-targeted to 10% a year, with a 5% stop-loss and a 7% trailing stop; 5 bps per leg on turnover.

Writes, under reports/:
    tables/p4_06_sector_summary.csv   one row per window x pair x arm: return, Sharpe, drawdown, Monte Carlo, verdict
    tables/p4_07_sector_months.csv    one row per rebalance: signal, weight, monthly return, stop hits
    figures/p4_03_sector_equity.png
No look-ahead: the signal for month t comes from p3_predictions (walk-forward); the vol estimate uses closes up to
and including the entry close; stops use closes after entry only.
"""
import argparse
import sys
import warnings
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import trading as T                                              # noqa: E402

WINDOWS = {"headline": ("2024-08-01", "2026-07-01"), "robustness": ("2023-07-01", "2024-06-01")}
PAIRS = {"XLY-XLP": ("XLY", "XLP"), "XRT-XLP": ("XRT", "XLP")}


@dataclass(frozen=True)
class TiltConfig:
    target_vol: float = 0.10       # annualised, on the long-short spread
    vol_window: int = 63           # trading days
    max_lev: float = 2.0           # cap on weight per leg
    stop: float = 0.05             # exit if the position is down 5% since entry
    trail: float = 0.07            # exit if the position is 7% below its peak since entry
    cost_bps: float = 5.0          # per leg, on turnover
    use_stops: bool = True


def entry_dates(t_months, px_index):
    """Trade date for each target month t: day 19 of month t+1, or the next trading day."""
    out = {}
    for t in t_months:
        d = (pd.Timestamp(t) + pd.DateOffset(months=1)).replace(day=19)
        i = px_index.searchsorted(d)
        if i < len(px_index):
            out[pd.Timestamp(t)] = px_index[i]
    return pd.Series(out)


def run_tilt(signal, px, pair, cfg, months):
    """Simulate one arm. signal: Series by target month (sign = direction). Returns (daily equity, monthly table).
    The book is flat before the first entry; each month's position runs from its entry close to the next entry close."""
    a, b = PAIRS[pair]
    r = px[[a, b]].pct_change(fill_method=None)
    spread = (r[a] - r[b]).fillna(0.0)
    ent = entry_dates(months, px.index)
    ent = ent[ent.index.isin(signal.index)]
    dates = [pd.Timestamp(x) for x in ent] + [None]
    equity, eq_series, rows, pos = 1.0, {}, [], 0.0
    leg_cost = cfg.cost_bps / 1e4
    for (t, d0), d1 in zip(ent.items(), dates[1:]):
        if d1 is None:                                         # last rebalance: hold one more month
            nxt = (pd.Timestamp(t) + pd.DateOffset(months=2)).replace(day=19)
            j = px.index.searchsorted(nxt)
            if j >= len(px.index):
                break
            d1 = px.index[j]
        hist = spread.loc[:d0].iloc[-cfg.vol_window:]
        vol = hist.std(ddof=1) * np.sqrt(252)
        w = min(cfg.target_vol / vol, cfg.max_lev) if vol > 0 else 0.0
        s = np.sign(signal.loc[t])
        new_pos = s * w
        cost = 2 * leg_cost * abs(new_pos - pos)              # two legs, on the change in exposure
        start = equity                                         # month return includes this month's entry cost
        equity *= (1 - cost)
        eq_entry, peak, stopped, stop_kind = equity, equity, False, ""
        for d in spread.loc[d0:d1].index[1:]:
            if not stopped and new_pos != 0:
                equity *= (1 + new_pos * spread.loc[d])
                peak = max(peak, equity)
                if cfg.use_stops and (equity / eq_entry - 1 <= -cfg.stop or equity / peak - 1 <= -cfg.trail):
                    stopped = True
                    stop_kind = "stop" if equity / eq_entry - 1 <= -cfg.stop else "trailing"
                    equity *= (1 - 2 * leg_cost * abs(new_pos))
            eq_series[d] = equity
        pos = 0.0 if stopped else new_pos
        rows.append({"t": t, "entry": d0.date(), "exit": d1.date(), "signal": signal.loc[t], "side": int(s),
                     "weight": w, "spread_vol": vol, "month_ret": equity / start - 1, "cost": cost,
                     "stopped": stop_kind})
    eq = pd.Series(eq_series).sort_index()
    return eq, pd.DataFrame(rows)


def metrics(eq, mon):
    if eq.empty:
        return {}
    d = eq.pct_change().fillna(eq.iloc[0] - 1)
    ann = (eq.iloc[-1]) ** (252 / len(eq)) - 1
    vol = d.std(ddof=1) * np.sqrt(252)
    down = d[d < 0].std(ddof=1) * np.sqrt(252)
    dd = float((1 - eq / eq.cummax()).max())
    return {"rebalances": len(mon), "total_return_pct": 100 * (eq.iloc[-1] - 1), "ann_return_pct": 100 * ann,
            "ann_vol_pct": 100 * vol, "sharpe": d.mean() / d.std(ddof=1) * np.sqrt(252) if d.std() > 0 else np.nan,
            "sortino": d.mean() * 252 / down if down > 0 else np.nan, "max_drawdown_pct": 100 * dd,
            "month_win_rate": float((mon.month_ret > 0).mean()), "stops_hit": int((mon.stopped != "").sum()),
            "longs": int((mon.side > 0).sum())}


def random_timing(signal, px, pair, cfg, months, reps=2000, seed=0):
    """Total return when the same number of longs/shorts is assigned to random months (weights and stops kept)."""
    rng = np.random.default_rng(seed)
    s = signal.copy()
    out = np.empty(reps)
    for i in range(reps):
        s[:] = rng.permutation(s.to_numpy())
        eq, _ = run_tilt(s, px, pair, cfg, months)
        out[i] = eq.iloc[-1] - 1
    return out


def arm_signals(tab, preds, rule):
    arms = T.arm_specs(tab, "day19", "pce", rule)
    mean, y = T.series(preds, "day19", "pce", T.MEAN_ARM)
    sig = {}
    for name, spec in [("main", arms["main"]), ("FSBI", arms["FSBI"]), ("public Lasso", T.PUBLIC_MARKET)]:
        mu, _ = T.series(preds, "day19", "pce", spec)
        sig[name] = ((mu - mean).dropna(), " | ".join(spec))
    sig["oracle (actual)"] = ((y - mean).dropna(), "actual first release")
    return sig


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=str(ROOT))
    ap.add_argument("--prices", required=True)
    ap.add_argument("--rule", choices=["p3", "fixed"], default="p3")
    ap.add_argument("--reps", type=int, default=2000)
    a = ap.parse_args(argv)
    warnings.filterwarnings("ignore", category=RuntimeWarning)
    root = Path(a.root)
    tab, fig_dir = root / "reports" / "tables", root / "reports" / "figures"
    preds = T.load_predictions(tab)
    px = pd.read_csv(a.prices, parse_dates=["Date"], index_col="Date").sort_index()
    cfg = TiltConfig()
    sigs = arm_signals(tab, preds, a.rule)
    summ, months_all, curves = [], [], {}
    for wname, (w0, w1) in WINDOWS.items():
        months = pd.date_range(w0, w1, freq="MS")
        for pair in PAIRS:
            # benchmark: always long the spread, same vol target and stops
            ones = pd.Series(1.0, index=months)
            eq_b, mon_b = run_tilt(ones, px, pair, cfg, months)
            bench = metrics(eq_b, mon_b)
            res = {}
            for arm, (s, model) in sigs.items():
                s = s.reindex(months).dropna()
                eq, mon = run_tilt(s, px, pair, cfg, months)
                m = metrics(eq, mon)
                eq_ns, _ = run_tilt(s, px, pair, TiltConfig(use_stops=False), months)
                m["total_return_no_stops_pct"] = 100 * (eq_ns.iloc[-1] - 1)
                boot = T.block_bootstrap(mon.month_ret.to_numpy(), block=3, reps=5000, seed=0)
                m["p_loss"], m["ret_p5"], m["ret_p95"] = boot["p_loss"], boot["ret_p5"], boot["ret_p95"]
                if arm != "oracle (actual)":
                    rt = random_timing(s, px, pair, cfg, months, reps=a.reps)
                    m["random_timing_pctile"] = 100 * float(np.mean(rt < m["total_return_pct"] / 100))
                else:
                    m["random_timing_pctile"] = np.nan
                checks = [m["total_return_pct"] > 0, m["total_return_pct"] > bench["total_return_pct"],
                          m["p_loss"] < 0.20, m["rebalances"] >= 10, m["random_timing_pctile"] >= 95]
                verdict = ("reference only: trades on actual spending" if arm.startswith("oracle")
                           else "EDGE (all 5 criteria)" if all(checks) else f"no edge ({sum(checks)}/5 criteria)")
                res[arm] = {"window": wname, "pair": pair, "arm": arm, "model": model, **m, "verdict": verdict}
                months_all.append(mon.assign(window=wname, pair=pair, arm=arm))
                curves[(wname, pair, arm)] = eq
            curves[(wname, pair, "always long")] = eq_b
            spy_tot = 100 *(px["SPY"].loc[eq_b.index[-1]] / px["SPY"].loc[pd.Timestamp(mon_b.entry.iloc[0])] - 1)
            summ += list(res.values())
            summ.append({"window": wname, "pair": pair, "arm": "always long (benchmark)", "model": "-", **bench,
                         "verdict": "benchmark"})
            summ.append({"window": wname, "pair": pair, "arm": "SPY buy-and-hold (context)", "model": "-",
                         "total_return_pct": spy_tot, "verdict": "context"})
    S = pd.DataFrame(summ)
    num = S.select_dtypes("number").columns
    S[num] = S[num].round(4)
    S.to_csv(tab / "p4_06_sector_summary.csv", index=False)
    M = pd.concat(months_all, ignore_index=True)
    num = M.select_dtypes("number").columns
    M[num] = M[num].round(5)
    first = ["window", "pair", "arm"]
    M[first + [c for c in M.columns if c not in first]].to_csv(tab / "p4_07_sector_months.csv", index=False)
    make_figure(curves, fig_dir)
    print(S[S.window == "headline"][["pair", "arm", "total_return_pct", "sharpe", "max_drawdown_pct", "p_loss",
                                       "random_timing_pctile", "verdict"]].to_string(index=False))


def make_figure(curves, fig_dir):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import matplotlib.dates as mdates
    C1, C2, C3, GREY, INK, INK2 = "#2a78d6", "#eb6834", "#1f9e89", "#8a8984", "#2b2a27", "#52514e"
    plt.rcParams.update({"figure.dpi": 110, "savefig.dpi": 150, "font.size": 9, "axes.spines.top": False,
                         "axes.spines.right": False, "axes.grid": True, "grid.color": "#ecebe6", "legend.frameon": False,
                         "axes.titlelocation": "left", "axes.titleweight": "bold", "text.color": INK,
                         "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2})
    style = {"main": (C1, "-", "final model"), "FSBI": (C2, "-", "best FSBI model"),
             "public Lasso": (C3, "-", "Lasso, history + public"), "always long": (GREY, "--", "always long (benchmark)")}
    fig, axes = plt.subplots(1, 2, figsize=(12, 3.8), squeeze=False)
    for ax, pair in zip(axes[0], PAIRS):
        ends = []
        for arm, (c, ls, name) in style.items():
            eq = curves.get(("headline", pair, arm))
            if eq is None or eq.empty:
                continue
            v = 100 * (eq - 1)
            ax.plot(v.index, v.values, color=c, ls=ls, lw=2, label=name)
            ends.append([v.index[-1], v.iloc[-1]])
        lo, hi = ax.get_ylim(); gap = 0.06 * (hi - lo)
        ends.sort(key=lambda e: e[1]); ys = [e[1] for e in ends]
        for i in range(1, len(ys)):
            ys[i] = max(ys[i], ys[i - 1] + gap)
        for (xe, ve), yl in zip(ends, ys):
            ax.annotate(f"{ve:+.1f}%", (xe, ve), xytext=(xe + pd.Timedelta(days=10), yl), textcoords="data",
                        va="center", fontsize=7.5, color=INK2, annotation_clip=False)
        ax.axhline(0, color=INK2, lw=0.8)
        ax.xaxis.set_major_locator(mdates.MonthLocator(bymonth=[1, 7]))
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %y"))
        ax.set_title(f"Strategy 3: long/short {pair}, monthly")
    axes[0][0].legend(fontsize=7.5, loc="upper left")
    fig.supylabel("cumulative return, %", fontsize=8.5)
    fig.supxlabel("Headline window (signals for Aug 2024 to Jul 2026). Vol-targeted to 10%, 5% stop, 7% trailing stop, "
                  "5 bps per leg.", fontsize=8.5)
    fig.tight_layout(); fig.savefig(fig_dir / "p4_03_sector_equity.png", bbox_inches="tight", facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    main()
