"""
Phase 4 runner: Strategy 1 (ForecastEx/Kalshi-style binary contracts on the PCE print). Rules: docs/phase4_spec.md.

    python src/run_phase4.py --kalshi data/market/2026-10-08/kalshi_KXPCECORE_markets.csv data/market/2026-10-08/kalshi_KXPCECORE_quotes.csv
    python src/run_phase4.py                       # stand-in markets only (no Kalshi files needed)
    python src/run_phase4.py --rule fixed          # the fixed option: Lasso (history + public) day-19 PCE spending/PCEPI, mean otherwise
    python src/run_phase4.py --nowcast data/market/nowcast_asof.csv    # once the team has the Cleveland Fed export
    python src/run_phase4.py --quick               # skip the Monte Carlo (seconds instead of about a minute)

The committed tables come from the first command (Phase 3's model-choice rule, p3_04). Needs only
reports/tables/p3_*.csv plus the optional market files from src/market_data.py. Writes, under reports/:
    tables/p4_01_trades.csv        every simulated trade
    tables/p4_02_summary.csv       one row per date x target x market x arm: forecast RMSE of the arm and the market,
                                   DM p-value arm vs market, P&L, Sharpe, drawdown, bootstrap, verdict
    tables/p4_03_skill_dial.csv    P&L as forecast error shrinks or grows (pred = y + lambda * (pred - y))
    tables/p4_04_market_noise.csv  P&L when market prices are perturbed
    tables/p4_05_oracle.csv        upper bound: trading on the actual value (NOT a result; spec section 9)
    figures/p4_01_equity.png, figures/p4_02_skill_dial.png
    p4_results_summary.md

Markets (spec section 4): 'uninformed' (training mean; a strawman, P&L against it is not evidence of edge),
'public' (Lasso on history + public data: knows everything public on the trade date), and, when supplied,
'nowcast' (Cleveland Fed, as of the trade date) and 'kalshi' (real quotes).
"""
import argparse
import sys
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import trading as T                                              # noqa: E402
from eda_helpers import dm_test                                  # noqa: E402

DATES = ["day19", "day5"]
BASES = ["pcepilfe", "pce", "pcepi"]
INFORMED = ("public", "nowcast", "kalshi")


def build_markets(preds, date, base, y, cfg, nowcast=None, kalshi=None):
    """{market name: (fair table, bid_ask or None, strikes, market forecast or None, exchange outcome or None)}."""
    strikes = T.STRIKES[base]
    out = {}
    mean_mu, _ = T.series(preds, date, base, T.MEAN_ARM)
    for name, spec in [("uninformed", T.MEAN_ARM), ("public", T.PUBLIC_MARKET)]:
        mu, _ = T.series(preds, date, base, spec)
        if name == "public":
            common = mu.index.intersection(mean_mu.index)
            common = common[common >= T.HOLDOUT_START]
            if np.allclose(mu.loc[common], mean_mu.loc[common], atol=1e-4):
                continue        # Lasso kept no columns (day-5 PCEPI and core PCEPI): this proxy IS the uninformed market
        out[name] = (T.build_market_table(mu, T.rolling_scale(mu, y, cfg), strikes), None, strikes, mu, None)
    if nowcast is not None and base in nowcast:
        mu = nowcast[base].reindex(y.index)
        out["nowcast"] = (T.build_market_table(mu, T.rolling_scale(mu, y, cfg), strikes), None, strikes, mu, None)
    if kalshi is not None and base == "pcepilfe":
        from market_data import implied_mean
        bid, ask, outcome = kalshi
        ks = np.array(sorted(set(bid.columns) | set(ask.columns)), float)
        bid, ask = bid.reindex(columns=ks), ask.reindex(columns=ks)
        out["kalshi"] = ((bid + ask) / 2, (bid, ask), ks, implied_mean(bid, ask).reindex(y.index), outcome)
    return out


def verdict(row, mean_pnl):
    if row["market"] not in INFORMED:
        return "strawman market: not evidence of edge"
    if row["arm"] == "mean":
        return "benchmark"
    checks = [row["net_pnl"] > 0, row["net_pnl"] > mean_pnl, row.get("p_loss", 1) < 0.20, row["trades"] >= 10]
    return "EDGE (all 4 criteria)" if all(checks) else f"no edge ({sum(checks)}/4 criteria)"


def run(root, rule, cfg, nowcast_path=None, kalshi_paths=None, quick=False):
    tab, fig = root / "reports" / "tables", root / "reports" / "figures"
    tab.mkdir(parents=True, exist_ok=True); fig.mkdir(parents=True, exist_ok=True)
    preds = T.load_predictions(tab)
    trades, summ, dial, noise, oracle, paths = [], [], [], [], [], []
    for date in DATES:
        nowcast = kalshi = None
        if nowcast_path:
            from market_data import load_nowcast
            nowcast = load_nowcast(nowcast_path, date)
        if kalshi_paths:
            from market_data import load_kalshi
            kalshi = load_kalshi(*kalshi_paths, date)
        for base in BASES:
            arms = T.arm_specs(tab, date, base, rule)
            sig = {}
            for arm, spec in arms.items():
                mu, y = T.series(preds, date, base, spec)
                sig[arm] = (mu, T.rolling_scale(mu, y, cfg))
            y = T.series(preds, date, base, T.MEAN_ARM)[1]
            for mname, (fair, bid_ask, strikes, m_mu, outcome) in build_markets(preds, date, base, y, cfg, nowcast, kalshi).items():
                ok = (y.index >= T.HOLDOUT_START) & y.notna()
                for mu, sc in sig.values():
                    ok &= sc["scale"].reindex(y.index).notna().to_numpy() & mu.reindex(y.index).notna().to_numpy()
                ok &= fair.reindex(y.index).notna().any(axis=1).to_numpy()
                events = list(y.index[ok])
                if len(events) < 6:
                    warnings.warn(f"{date} {base} {mname}: only {len(events)} events, skipped")
                    continue
                lab = {"date": date, "target": T.LABEL[base], "market": mname}
                err = lambda f: (f.reindex(events) - y.loc[events]).to_numpy(float)
                rm = lambda f: float(np.sqrt(np.mean(err(f) ** 2)))
                m_rmse = rm(m_mu) if m_mu is not None else np.nan
                # DM test of the arm's forecast against the market's own forecast (negative stat = arm more accurate)
                dm_p = lambda f: dm_test(err(f), err(m_mu))[1] if m_mu is not None else np.nan
                res = {}
                for arm, (mu, sc) in sig.items():
                    tr, pa = T.run_contracts(mu, sc, y, fair, strikes, events, cfg, bid_ask, {**lab, "arm": arm,
                                             "model": " | ".join(arms[arm])}, outcome=outcome)
                    trades.append(tr); paths.append(pa)
                    res[arm] = {**lab, "arm": arm, "model": " | ".join(arms[arm]), "first_event": events[0].date(),
                                "last_event": events[-1].date(), "arm_rmse": rm(mu), "market_rmse": m_rmse,
                                "dm_p_vs_market": dm_p(mu),
                                **T.summarize(tr, pa, cfg),
                                **({} if quick else T.block_bootstrap(pa["ret"]))}
                for arm, r in res.items():
                    r["verdict"] = verdict(r, res["mean"]["net_pnl"])
                    summ.append(r)
                # oracle: upper bound only, kept out of the summary table
                o_mu = y.copy()
                tr, pa = T.run_contracts(o_mu, T.rolling_scale(o_mu, y, cfg), y, fair, strikes, events, cfg, bid_ask,
                                         outcome=outcome)
                oracle.append({**lab, **T.summarize(tr, pa, cfg)})
                if not quick and mname in INFORMED:
                    mu, sc = sig["main"]
                    d = T.skill_dial(mu, y, fair, strikes, events, cfg, bid_ask=bid_ask, outcome=outcome)
                    dial.append(d.assign(**lab, model=" | ".join(arms["main"])))
                    if bid_ask is None:
                        n = T.market_noise(mu, sc, y, fair, strikes, events, cfg)
                        noise.append(n.assign(**lab, model=" | ".join(arms["main"])))
    cat = lambda xs: pd.concat([x for x in xs if len(x)], ignore_index=True) if any(len(x) for x in xs) else pd.DataFrame()
    out = {"p4_01_trades": cat(trades), "p4_02_summary": pd.DataFrame(summ), "p4_03_skill_dial": cat(dial),
           "p4_04_market_noise": cat(noise), "p4_05_oracle": pd.DataFrame(oracle)}
    first = ["date", "target", "market", "arm", "model"]
    for name, d in out.items():
        if len(d):
            d = d[[c for c in first if c in d.columns] + [c for c in d.columns if c not in first]].copy()
            num = d.select_dtypes("number").columns
            d[num] = d[num].round(4)
            d.to_csv(tab / f"{name}.csv", index=False)
            out[name] = d
    return out, cat(paths)


# ------------------------------------------------------------------ figures and markdown
C1, C2, GREY, INK, INK2 = "#2a78d6", "#eb6834", "#8a8984", "#2b2a27", "#52514e"
ARM_STYLE = {"main": (C1, "-", "final model"), "FSBI": (C2, "-", "best FSBI model"), "mean": (GREY, "--", "training mean")}


def make_figures(paths, dial, cfg, fig_dir, market="public", suffix=""):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"figure.dpi": 110, "savefig.dpi": 150, "font.size": 9, "axes.spines.top": False,
                         "axes.spines.right": False, "axes.grid": True, "grid.color": "#ecebe6", "legend.frameon": False,
                         "axes.titlelocation": "left", "axes.titleweight": "bold", "text.color": INK,
                         "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2})
    import matplotlib.dates as mdates
    p = paths[paths.market == market]
    combos = [(d, b) for d in DATES for b in BASES if len(p[(p.date == d) & (p.target == T.LABEL[b])])]
    if combos:
        ncol = min(3, len(combos))
        nrow = int(np.ceil(len(combos) / ncol))
        fig, axes = plt.subplots(nrow, ncol, figsize=(4 * ncol, 3.1 * nrow + 0.4), squeeze=False)
        for ax in axes.ravel()[len(combos):]:
            ax.axis("off")
        for ax, (d, b) in zip(axes.ravel(), combos):
            g = p[(p.date == d) & (p.target == T.LABEL[b])]
            ends = []
            for arm, (c, ls, name) in ARM_STYLE.items():
                s = g[g.arm == arm].sort_values("t")
                if s.empty:
                    continue
                x = [s.t.iloc[0] - pd.DateOffset(months=1)] + list(s.t)
                v = [0] + list(100 * (s.equity / cfg.bankroll - 1))
                ax.plot(x, v, color=c, ls=ls, lw=2, label=name)
                ends.append([x[-1], v[-1]])
            lo, hi = ax.get_ylim()
            gap = 0.07 * (hi - lo)                                    # keep end labels from colliding
            ends.sort(key=lambda e: e[1])
            ys = [e[1] for e in ends]
            for i in range(1, len(ys)):
                ys[i] = max(ys[i], ys[i - 1] + gap)
            for (xe, ve), yl in zip(ends, ys):
                ax.annotate(f"{ve:+.1f}%", (xe, ve), xytext=(xe + pd.Timedelta(days=12), yl), textcoords="data",
                            va="center", fontsize=7.5, color=INK2, annotation_clip=False)
            ax.axhline(0, color=INK2, lw=0.8)
            ax.xaxis.set_major_locator(mdates.MonthLocator(bymonth=[1, 7]))
            ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %y"))
            ax.set_title(f"{d}: {T.LABEL[b]}"); ax.tick_params(axis="x", labelsize=7.5)
        axes[0, 0].legend(fontsize=7.5, loc="upper left")
        fig.supylabel("cumulative return on $10k bankroll, %", fontsize=8.5)
        what = {"public": "'public' proxy, which prices contracts from history + public data",
                "kalshi": "real Kalshi KXPCECORE quotes (bid/ask on the trade date), paid on Kalshi's settlement",
                "nowcast": "Cleveland Fed nowcast as of the trade date"}.get(market, market)
        fig.supxlabel(f"target month. Market: {what}. Binary contracts, after spread and fees.", fontsize=8.5)
        fig.tight_layout(); fig.savefig(fig_dir / f"p4_01_equity{suffix}.png", bbox_inches="tight", facecolor="white")
        plt.close(fig)
    dd = dial[dial.market == market] if len(dial) else dial
    if len(dd):
        panels = [(d, b) for d in DATES for b in BASES if len(dd[(dd.date == d) & (dd.target == T.LABEL[b])])]
        panels = [x for x in panels if x[0] == "day19"] if market != "kalshi" else panels
        fig, axes = plt.subplots(1, len(panels), figsize=(4 * len(panels), 3.6), squeeze=False)
        axes = axes[0]
        for ax, (dk, b) in zip(axes, panels):
            g = dd[(dd.date == dk) & (dd.target == T.LABEL[b])].sort_values("lambda")
            if g.empty:
                ax.axis("off"); continue
            ax.plot(g.rmse, g.return_pct, color=C1, lw=2, marker="o", ms=4)
            for lam, lab in [(0.0, "oracle"), (1.0, "our model")]:
                r = g[g["lambda"] == lam]
                if len(r):
                    ax.annotate(lab, (r.rmse.iloc[0], r.return_pct.iloc[0]), xytext=(5, 5),
                                textcoords="offset points", fontsize=7.5, color=INK2)
            ax.axhline(0, color=INK2, lw=0.8)
            ax.set_title(f"{dk}: {T.LABEL[b]}"); ax.set_xlabel("forecast RMSE, pp")
        axes[0].set_ylabel("return on $10k, %")
        fig.suptitle(f"Skill dial: P&L as forecast error changes (market '{market}' held fixed)", x=0.01, ha="left",
                     fontsize=9.5, fontweight="bold")
        fig.tight_layout(); fig.savefig(fig_dir / f"p4_02_skill_dial{suffix}.png", bbox_inches="tight", facecolor="white")
        plt.close(fig)


def md_table(df, floatfmt="{:.3f}"):
    if df is None or not len(df):
        return "_(empty)_\n"
    f = lambda v: (floatfmt.format(v) if isinstance(v, (float, np.floating)) and np.isfinite(v)
                   else ("" if pd.isna(v) else str(v).replace("|", "·")))   # model names contain '|'
    lines = ["| " + " | ".join(map(str, df.columns)) + " |", "|" + "|".join(["---"] * len(df.columns)) + "|"]
    lines += ["| " + " | ".join(f(v) for v in r) + " |" for r in df.itertuples(index=False)]
    return "\n".join(lines) + "\n"


def write_summary(path, out, rule, cfg):
    s = out["p4_02_summary"]
    cols = ["date", "target", "market", "arm", "model", "arm_rmse", "market_rmse", "dm_p_vs_market", "events", "trades", "win_rate", "net_pnl", "return_pct",
            "sharpe_ann", "max_drawdown_pct", "p_loss", "ret_p5", "ret_p95", "verdict"]
    txt = ["# Phase 4 results summary (auto-generated by src/run_phase4.py)\n",
           f"Generated {time.strftime('%Y-%m-%d %H:%M')}. Model-choice rule: `{rule}`. Strategy 1, binary contracts, "
           f"${cfg.bankroll:,.0f} bankroll, quarter-Kelly capped at {cfg.cap_frac:.0%} per event, spread "
           f"+-{cfg.half_spread:.2f}, Kalshi-style fee rate {cfg.fee_rate}. Every number comes from `reports/tables/p4_*.csv`. "
           "**No interpretation here: write that in the report.** P&L against the 'uninformed' market is a strawman.\n",
           "## Summary by date, target, market and arm\n", md_table(s[[c for c in cols if c in s.columns]]),
           "## Skill dial (main arm)\n", md_table(out["p4_03_skill_dial"]),
           "## Market-price noise (main arm)\n", md_table(out["p4_04_market_noise"]),
           "## Oracle upper bound (trading on the actual value; not a result)\n", md_table(out["p4_05_oracle"])]
    path.write_text("\n".join(txt), encoding="utf-8")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=str(ROOT))
    ap.add_argument("--rule", choices=["p3", "fixed"], default="p3")
    ap.add_argument("--nowcast", default=None)
    ap.add_argument("--kalshi", nargs=2, default=None, metavar=("MARKETS_CSV", "QUOTES_CSV"))
    ap.add_argument("--quick", action="store_true")
    a = ap.parse_args(argv)
    warnings.filterwarnings("ignore", category=RuntimeWarning)
    root, cfg, t0 = Path(a.root), T.Config(), time.time()
    out, paths = run(root, a.rule, cfg, a.nowcast, a.kalshi, a.quick)
    make_figures(paths, out["p4_03_skill_dial"], cfg, root / "reports" / "figures")
    if len(paths) and "kalshi" in set(paths["market"]):
        make_figures(paths, out["p4_03_skill_dial"], cfg, root / "reports" / "figures", market="kalshi", suffix="_kalshi")
    write_summary(root / "reports" / "p4_results_summary.md", out, a.rule, cfg)
    print(f"DONE in {time.time() - t0:.0f}s. Read reports/p4_results_summary.md, then run: python src/validate_phase4.py")


if __name__ == "__main__":
    main()
