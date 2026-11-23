"""
Phase 5: performance evaluation and sensitivity analysis (rules: docs/phase4_spec.md, section 14, fixed before running).

    python src/phase5.py --prices data/market/2026-10-08/etf_prices.csv \
        --kalshi data/market/2026-10-08/kalshi_KXPCECORE_markets.csv data/market/2026-10-08/kalshi_KXPCECORE_quotes.csv
    python src/phase5.py ... --sims 200          # quick check (the full run uses 2,000 simulations, about 10 minutes)

Run after the Phase 4 scripts with --rule fixed (run_phase4.py, sector_tilt.py). Re-scores what Phase 4 built: no new
strategy, arm, window or parameter. Inputs are the Phase 4 tables in reports/tables (p4_*, p4b_*, p4c_*, rb_*, rc_*),
the ETF prices (Strategy 3) and the Kalshi core PCE files (Strategy 1 scenarios).

Writes, under reports/:
    tables/p5_01_comparison.csv      every scored row: cumulative return, vol, Sharpe, Sortino, drawdown, win/loss,
                                     the brief's standard (4 checks, Holm) next to the strict verdict
    tables/p5_02_monte_carlo.csv     Strategy 3: forecast uncertainty, market volatility, both
    tables/p5_03_skill_dial.csv      P&L as forecast error is scaled (S1 core PCE vs Kalshi, S3), lambda 0..2
    tables/p5_04_scenarios.csv       optimistic / pessimistic PCE scenarios, costs, spreads, risk controls
    tables/p5_00_checks.csv          reproduction and no-look-ahead checks
    figures/p5_01_skill_dial.png, figures/p5_02_monte_carlo.png
    phase5_results_summary.md        auto-generated tables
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
import sector_tilt as ST                                         # noqa: E402

RULE = "fixed"                                                   # spec 12.1 / 14
SEED = 0
BLOCK = 3
BOOT_REPS = 10_000
LAMBDAS = (0.0, 0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 2.0)
S3_ARMS = ["main", "FSBI", "public Lasso"]
TRACK_B_COST = 0.0040                                            # src/reset_track_b_earnings.py COST (checked below)
TRACK_C_BANKROLL = 10_000.0                                      # src/reset_track_c_longshot.py summarize()


# ------------------------------------------------------------------ metrics (spec 14.2)
def period_metrics(r, ppy):
    """One definition for every row. r: per-period returns (0 = no position), ppy: periods per year."""
    r = np.asarray(r, float)
    n = len(r)
    if n == 0:
        return {"periods": 0}
    eq = np.cumprod(1 + r)
    sd = r.std(ddof=1) if n > 1 else np.nan
    dd_dev = np.sqrt(np.mean(np.minimum(r, 0.0) ** 2))
    active = r[r != 0]
    wins, losses = active[active > 0], active[active < 0]
    return {"periods": n, "periods_per_year": ppy,
            "cum_return_pct": 100 * (eq[-1] - 1),
            "ann_vol_pct": 100 * sd * np.sqrt(ppy) if np.isfinite(sd) else np.nan,
            "sharpe": r.mean() / sd * np.sqrt(ppy) if sd and sd > 0 else np.nan,
            "sortino": r.mean() / dd_dev * np.sqrt(ppy) if dd_dev > 0 else np.nan,
            "max_drawdown_pct": 100 * T.max_drawdown(eq, 1.0),
            "win_rate": len(wins) / len(active) if len(active) else np.nan,
            "win_loss_ratio": len(wins) / len(losses) if len(losses) else np.nan,
            "payoff_ratio": wins.mean() / -losses.mean() if len(wins) and len(losses) else np.nan}


def boot_p(excess, block=BLOCK, reps=BOOT_REPS, seed=SEED):
    """One-sided p for mean excess > 0: share of moving-block bootstrap means <= 0 (spec 14.3)."""
    x = np.asarray(excess, float)
    n = len(x)
    if n < block or np.allclose(x, 0):
        return 1.0
    rng = np.random.default_rng(seed)
    starts = np.arange(n - block + 1)
    nb = int(np.ceil(n / block))
    idx = (starts[rng.integers(0, len(starts), (reps, nb))][:, :, None] + np.arange(block)).reshape(reps, -1)[:, :n]
    return float(np.mean(x[idx].mean(axis=1) <= 0))


def holm(p):
    p = np.asarray(p, float)
    order = np.argsort(p)
    adj, run = np.empty_like(p), 0.0
    for rank, i in enumerate(order):
        run = max(run, min(1.0, (len(p) - rank) * p[i]))
        adj[i] = run
    return adj


# ------------------------------------------------------------------ per-period returns for each family
def contract_returns(trades, summary, keys):
    """Per-event returns rebuilt from a Phase 4 trades table (ret = pnl / equity before the trade; 0 when no trade).
    Event months: the monthly range if its length matches the summary's event count, otherwise the traded months
    across the group's arms plus zero periods at the end (zeros don't change any metric except bootstrap blocks)."""
    out = {}
    for gk, g in summary.groupby(keys):
        gk = gk if isinstance(gk, tuple) else (gk,)
        n_ev = int(g.events.iloc[0])
        tr = trades.merge(pd.DataFrame([dict(zip(keys, gk))]), on=keys)
        rng = pd.date_range(g.first_event.iloc[0], g.last_event.iloc[0], freq="MS")
        idx = list(rng) if len(rng) == n_ev else sorted(set(tr.t))
        pad = n_ev - len(idx)
        for arm in g.arm:
            a = tr[tr.arm == arm].set_index("t")
            r = (a.pnl / (a.equity_after - a.pnl)).reindex(idx).fillna(0.0).to_numpy()
            out[gk + (arm,)] = np.concatenate([r, np.zeros(max(pad, 0))])
    return out


def s3_returns(px, preds, tab, cfg=ST.TiltConfig(), signals=None, months=None):
    """Monthly returns of the tilt for each pair and arm, plus always-long, on the headline window."""
    months = months if months is not None else pd.date_range(*ST.WINDOWS["headline"], freq="MS")
    sigs = signals if signals is not None else {k: v[0] for k, v in ST.arm_signals(tab, preds, RULE).items()}
    out = {}
    for pair in ST.PAIRS:
        _, mb = ST.run_tilt(pd.Series(1.0, index=months), px, pair, cfg, months)
        out[(pair, "always long")] = mb.set_index("t").month_ret
        for arm in S3_ARMS:
            _, m = ST.run_tilt(sigs[arm].reindex(months).dropna(), px, pair, cfg, months)
            out[(pair, arm)] = m.set_index("t").month_ret
    return out


# ------------------------------------------------------------------ comparison table (spec 14.1 to 14.3)
def comparison(tab, px, preds, checks):
    rows = []

    def add(family, row, arm, model, r, ppy, bench_r, bench_name, strict, scored=True, note=""):
        m = period_metrics(r, ppy)
        b = period_metrics(bench_r, ppy) if bench_r is not None else {}
        ex = np.asarray(r) - (np.asarray(bench_r) if bench_r is not None else 0.0)
        rows.append({"family": family, "row": row, "arm": arm, "model": model, **m,
                     "benchmark": bench_name, "benchmark_cum_return_pct": b.get("cum_return_pct", 0.0),
                     "p_excess": boot_p(ex) if scored else np.nan, "scored": scored,
                     "strict_verdict": strict, "note": note})

    # S1: core PCE contracts vs Kalshi
    s = pd.read_csv(tab / "p4_02_summary.csv", parse_dates=["first_event", "last_event"])
    s = s[(s.market == "kalshi") & (s.target == "Core PCEPI MoM")]
    tr = pd.read_csv(tab / "p4_01_trades.csv", parse_dates=["t"])
    rr = contract_returns(tr[tr.market == "kalshi"], s, ["date"])
    for _, x in s.iterrows():
        key = (x.date, x.arm)
        cum = 100 * (np.prod(1 + rr[key]) - 1)
        checks.append((f"S1 {x.date} {x.arm}: rebuilt return equals p4_02", abs(cum - x.return_pct) < 0.01,
                       f"{cum:.3f} vs {x.return_pct:.3f}"))
        if x.arm == "mean":
            continue
        same = x.model == s[(s.date == x.date) & (s.arm == "mean")].model.iloc[0]
        add("S1 core PCE contracts vs Kalshi", f"{x.date}", x.arm, x.model, rr[key], 12, rr[(x.date, "mean")],
            "training-mean arm", x.verdict, note="main arm is the training mean (fixed rule)" if same else "")

    # S4C: CPI and core CPI contracts vs Kalshi, day 5
    s = pd.read_csv(tab / "p4b_06_summary.csv", parse_dates=["first_event", "last_event"])
    tr = pd.read_csv(tab / "p4b_05_trades.csv", parse_dates=["t"])
    rr = contract_returns(tr, s, ["target"])
    for _, x in s.iterrows():
        cum = 100 * (np.prod(1 + rr[(x.target, x.arm)]) - 1)
        checks.append((f"S4C {x.target} {x.arm}: rebuilt return equals p4b_06", abs(cum - x.return_pct) < 0.01,
                       f"{cum:.3f} vs {x.return_pct:.3f}"))
        if x.arm != "mean":
            add("S4C CPI contracts vs Kalshi (day 5)", x.target, x.arm, x.model, rr[(x.target, x.arm)], 12,
                rr[(x.target, "mean")], "training-mean arm", x.verdict)

    # S3: sector tilt, headline window, fixed rule
    p6 = pd.read_csv(tab / "p4_06_sector_summary.csv")
    p6 = p6[p6.window == "headline"]
    s3 = s3_returns(px, preds, tab)
    sigs = ST.arm_signals(tab, preds, RULE)
    for pair in ST.PAIRS:
        for arm in S3_ARMS + ["always long"]:
            cum = 100 * (np.prod(1 + s3[(pair, arm)].to_numpy()) - 1)
            ref = p6[(p6.pair == pair) & (p6.arm == (arm if arm != "always long" else "always long (benchmark)"))]
            checks.append((f"S3 {pair} {arm}: recomputed return equals p4_06", len(ref) == 1 and
                           abs(cum - ref.total_return_pct.iloc[0]) < 0.01, f"{cum:.3f} vs "
                           f"{ref.total_return_pct.iloc[0] if len(ref) else np.nan:.3f}"))
        bench = s3[(pair, "always long")]
        for arm in S3_ARMS:
            r = s3[(pair, arm)]
            ref = p6[(p6.pair == pair) & (p6.arm == arm)]
            note = ("identical to the main arm under the fixed rule" if arm == "public Lasso"
                    and np.allclose(r.to_numpy(), s3[(pair, "main")].to_numpy()) else "")
            add("S3 sector tilt (monthly)", pair, arm, sigs[arm][1], r.to_numpy(), 12,
                bench.reindex(r.index).to_numpy(), "always long, same pair", ref.verdict.iloc[0], note=note)
        spy = p6[(p6.pair == pair) & (p6.arm == "SPY buy-and-hold (context)")]
        rows.append({"family": "S3 sector tilt (monthly)", "row": pair, "arm": "SPY buy-and-hold (context)",
                     "cum_return_pct": spy.total_return_pct.iloc[0], "scored": False, "strict_verdict": "context"})

    # S5: FSBI sectors vs ETFs before CPI, headline window
    p4c = pd.read_csv(tab / "p4c_02_summary.csv")
    p4c = p4c[p4c.window.str.startswith("headline")]
    tr = pd.read_csv(tab / "p4c_01_trades.csv", parse_dates=["t"])
    tr = tr[tr.t >= "2022-07-01"]
    span = (tr.t.max() - tr.t.min()).days / 365.25
    for _, x in p4c.iterrows():
        g = tr[tr.pair == x.pair].sort_values("t")
        al = 0.5 * (g.r_long_leg - g.r_short_leg) - 4 * 0.5 * 5e-4            # sector_window always long
        cum = 100 * (np.prod(1 + g.ret) - 1)
        checks.append((f"S5 {x.pair}: rebuilt return equals p4c_02", abs(cum - x.total_return_pct) < 0.01,
                       f"{cum:.3f} vs {x.total_return_pct:.3f}"))
        add("S5 FSBI sector pairs before CPI", x.pair, f"FSBI signal ({x.role})", "FSBI sector MoM vs 12-month mean",
            g.ret.to_numpy(), len(g) / span, al.to_numpy(), "always long, same pair", x.verdict)

    # Track C: sell Kalshi longshots, primary snapshot, all series
    tc = pd.read_csv(tab / "rc_04_trades.csv", parse_dates=["close_time"])
    tc = tc[tc.snapshot == "primary"]
    ev = tc.groupby("event").agg(pnl=("pnl", "sum"), close=("close_time", "max")).sort_values("close")
    r = (ev.pnl / TRACK_C_BANKROLL).to_numpy()                                # not compounded in rc_03
    ref = pd.read_csv(tab / "rc_03_strategy.csv").query("snapshot == 'primary' and label == 'all series'").iloc[0]
    checks.append(("Track C: rebuilt simple return equals rc_03", abs(100 * r.sum() - ref.total_return_pct) < 0.01,
                   f"{100 * r.sum():.3f} vs {ref.total_return_pct:.3f}"))
    span = (ev.close.max() - ev.close.min()).days / 365.25
    add("Track C: sell Kalshi longshots", "all series, primary snapshot", "rule-based (no forecast)", "-", r,
        len(r) / span, np.zeros(len(r)), "do nothing", "no pass (1/4 criteria)",
        note="rc_03 reports the simple sum; cumulative here compounds")

    # Track B: earnings trade, primary (Jul 2022 on), quarterly equal-weight portfolios
    eb = pd.read_csv(tab / "rb_01_events.csv", parse_dates=["t"])
    eb = eb[eb.t >= "2022-07-01"]
    sig = eb.assign(pos=np.sign(eb.acc_rel)).query("pos != 0")
    sig = sig.assign(pnl=sig.pos * sig.ar - TRACK_B_COST)
    al = sig.assign(pnl=sig.ar - TRACK_B_COST)
    ref = pd.read_csv(tab / "rb_03_strategy.csv").iloc[0]
    checks.append(("Track B: rebuilt mean net bps equals rb_03", abs(1e4 * sig.pnl.mean() - ref.mean_net_bps) < 0.01,
                   f"{1e4 * sig.pnl.mean():.3f} vs {ref.mean_net_bps:.3f}"))
    q, qa = sig.groupby("quarter").pnl.mean(), al.groupby("quarter").pnl.mean()
    add("Track B: earnings trade", "primary (Jul 2022 on)", "FSBI signal", "sub-sector acceleration", q.to_numpy(), 4,
        qa.reindex(q.index).to_numpy(), "always long vs SPY, same announcements", "no pass (2/5 criteria)",
        note="per quarter: equal-weight mean of that quarter's trades")

    D = pd.DataFrame(rows)
    sc = D.scored.fillna(False).astype(bool)
    D["p_excess_holm"] = np.nan
    D.loc[sc, "p_excess_holm"] = holm(D.loc[sc, "p_excess"].to_numpy())
    D["c1_positive"] = D.cum_return_pct > 0
    D["c2_beats_benchmark"] = D.cum_return_pct > D.benchmark_cum_return_pct
    D["c3_10_periods"] = D.periods >= 10
    D["c4_holm_p_lt_0.10"] = D.p_excess_holm < 0.10
    crit = ["c1_positive", "c2_beats_benchmark", "c3_10_periods", "c4_holm_p_lt_0.10"]
    n = D[crit].sum(axis=1)
    D["brief_verdict"] = np.where(~sc, "not scored", np.where(n == 4, "PASS (4/4)", "no pass (" + n.astype(str) + "/4)"))
    D[crit] = D[crit].astype(object)
    D.loc[~sc, crit] = None
    D["strict_pass"] = D.strict_verdict.astype(str).str.startswith(("EDGE", "PASS"))
    return D


# ------------------------------------------------------------------ Strategy 3: Monte Carlo (spec 14.4)
def past_errors(mu, y, t, gap=2):
    e = (mu - y).dropna()
    return e[e.index <= t - pd.DateOffset(months=gap)].to_numpy()


def s3_monte_carlo(px, preds, tab, sims, checks):
    months = pd.date_range(*ST.WINDOWS["headline"], freq="MS")
    mean, y = T.series(preds, "day19", "pce", T.MEAN_ARM)
    arms = T.arm_specs(tab, "day19", "pce", RULE)
    cfg = ST.TiltConfig()
    rng = np.random.default_rng(SEED)
    rows, dists = [], {}
    for arm in ["main", "FSBI"]:
        mu, _ = T.series(preds, "day19", "pce", arms[arm])
        pool = {t: past_errors(mu, y, t) for t in months}
        checks.append((f"S3 Monte Carlo {arm}: every month's error pool uses months <= t - 2 only",
                       all(len(pool[t]) > 0 for t in months), f"smallest pool {min(len(v) for v in pool.values())}"))
        for pair in ST.PAIRS:
            _, mb = ST.run_tilt(pd.Series(1.0, index=months), px, pair, cfg, months)
            bench = np.prod(1 + mb.month_ret) - 1
            fc, both = np.empty(sims), np.empty(sims)
            for i in range(sims):
                noise = pd.Series({t: rng.choice(pool[t]) for t in months})
                sig = (mu.reindex(months) + noise - mean.reindex(months)).dropna()
                _, m = ST.run_tilt(sig, px, pair, cfg, months)
                r = m.month_ret.to_numpy()
                fc[i] = np.prod(1 + r) - 1
                n = len(r)
                st = rng.integers(0, n - BLOCK + 1, int(np.ceil(n / BLOCK)))
                both[i] = np.prod(1 + np.concatenate([r[s:s + BLOCK] for s in st])[:n]) - 1
            _, m0 = ST.run_tilt((mu - mean).reindex(months).dropna(), px, pair, cfg, months)
            r0 = m0.month_ret.to_numpy()
            mk = T.block_bootstrap(r0, block=BLOCK, reps=sims, seed=SEED)
            for kind, d in [("PCE forecast uncertainty", fc), ("forecast uncertainty + market volatility", both)]:
                dists[(arm, pair, kind)] = d
                rows.append({"pair": pair, "arm": arm, "model": " | ".join(arms[arm]), "simulation": kind,
                             "sims": sims, "actual_cum_return_pct": 100 * (np.prod(1 + r0) - 1),
                             "mean_pct": 100 * d.mean(), "p5_pct": 100 * np.percentile(d, 5),
                             "p50_pct": 100 * np.percentile(d, 50), "p95_pct": 100 * np.percentile(d, 95),
                             "p_loss": float(np.mean(d <= 0)), "p_beats_always_long": float(np.mean(d > bench)),
                             "always_long_pct": 100 * bench})
            rows.append({"pair": pair, "arm": arm, "model": " | ".join(arms[arm]), "simulation": "market volatility",
                         "sims": sims, "actual_cum_return_pct": 100 * (np.prod(1 + r0) - 1),
                         "p5_pct": mk["ret_p5"], "p50_pct": mk["ret_p50"], "p95_pct": mk["ret_p95"],
                         "p_loss": mk["p_loss"], "always_long_pct": 100 * bench})
    return pd.DataFrame(rows), dists


# ------------------------------------------------------------------ skill dial and scenarios (spec 14.5)
def s1_setup(preds, kalshi_paths, cfg):
    import run_phase4 as R4
    from market_data import load_kalshi
    tab = ROOT / "reports" / "tables"
    out = {}
    for date in ["day19", "day5"]:
        kal = load_kalshi(*kalshi_paths, date)
        base = "pcepilfe"
        arms = T.arm_specs(tab, date, base, RULE)
        y = T.series(preds, date, base, T.MEAN_ARM)[1]
        fair, bid_ask, strikes, m_mu, outcome = R4.build_markets(preds, date, base, y, cfg, None, kal)["kalshi"]
        sig = {a: T.series(preds, date, base, spec)[0] for a, spec in arms.items()}
        ok = (y.index >= T.HOLDOUT_START) & y.notna()
        for mu in sig.values():
            ok &= T.rolling_scale(mu, y, cfg)["scale"].reindex(y.index).notna().to_numpy() & \
                  mu.reindex(y.index).notna().to_numpy()
        ok &= fair.reindex(y.index).notna().any(axis=1).to_numpy()
        out[date] = dict(y=y, fair=fair, bid_ask=bid_ask, strikes=strikes, outcome=outcome, sig=sig, arms=arms,
                         events=list(y.index[ok]))
    return out


def s1_run(st, arm, cfg, widen=0.0, lam=1.0):
    mu = st["y"] + lam * (st["sig"][arm] - st["y"])
    bid, ask = st["bid_ask"]
    ba = ((bid - widen).clip(lower=0.01), (ask + widen).clip(upper=0.99)) if widen else st["bid_ask"]
    tr, pa = T.run_contracts(mu, T.rolling_scale(mu, st["y"], cfg), st["y"], st["fair"], st["strikes"], st["events"],
                             cfg, ba, outcome=st["outcome"])
    e = (mu - st["y"]).loc[st["events"]]
    return {"rmse": float(np.sqrt(np.mean(e ** 2))), **T.summarize(tr, pa, cfg)}


def s3_run(px, preds, tab, pair, arm, cfg, lam=1.0):
    months = pd.date_range(*ST.WINDOWS["headline"], freq="MS")
    mean, y = T.series(preds, "day19", "pce", T.MEAN_ARM)
    mu, _ = T.series(preds, "day19", "pce", T.arm_specs(tab, "day19", "pce", RULE)[arm])
    mu_l = y + lam * (mu - y)
    sig = (mu_l - mean).reindex(months).dropna()
    _, m = ST.run_tilt(sig, px, pair, cfg, months)
    e = (mu_l - y).reindex(months).dropna()
    return {"rmse": float(np.sqrt(np.mean(e ** 2))), **period_metrics(m.month_ret.to_numpy(), 12)}


def sensitivity(px, preds, tab, kalshi_paths):
    cfg1 = T.Config()
    st1 = s1_setup(preds, kalshi_paths, cfg1)
    dial, scen = [], []
    for date, st in st1.items():
        for arm in ["main", "FSBI"]:
            model = " | ".join(st["arms"][arm])
            for lam in LAMBDAS:
                dial.append({"strategy": "S1 core PCE contracts vs Kalshi", "case": date, "arm": arm, "model": model,
                             "lambda": lam, **s1_run(st, arm, cfg1, lam=lam)})
            for name, kw, cfg in [("base", {}, cfg1),
                                  ("optimistic PCE: errors halved (lambda 0.5)", {"lam": 0.5}, cfg1),
                                  ("pessimistic PCE: errors +50% (lambda 1.5)", {"lam": 1.5}, cfg1),
                                  ("fee rate 0.10 (base 0.07)", {}, T.Config(fee_rate=0.10)),
                                  ("Kalshi spread +1c each side", {"widen": 0.01}, cfg1)]:
                r = s1_run(st, arm, cfg, **kw)
                scen.append({"strategy": "S1 core PCE contracts vs Kalshi", "case": date, "arm": arm, "model": model,
                             "scenario": name, "cum_return_pct": r["return_pct"], "sharpe": r["sharpe_ann"],
                             "max_drawdown_pct": r["max_drawdown_pct"], "trades": r["trades"], "rmse": r["rmse"]})
    base3 = ST.TiltConfig()
    for pair in ST.PAIRS:
        for arm in ["main", "FSBI"]:
            model = " | ".join(T.arm_specs(tab, "day19", "pce", RULE)[arm])
            for lam in LAMBDAS:
                r = s3_run(px, preds, tab, pair, arm, base3, lam)
                dial.append({"strategy": "S3 sector tilt", "case": pair, "arm": arm, "model": model, "lambda": lam,
                             "rmse": r["rmse"], "return_pct": r["cum_return_pct"], "sharpe_ann": r["sharpe"],
                             "max_drawdown_pct": r["max_drawdown_pct"]})
            for name, lam, cfg in [("base", 1.0, base3),
                                   ("optimistic PCE: errors halved (lambda 0.5)", 0.5, base3),
                                   ("pessimistic PCE: errors +50% (lambda 1.5)", 1.5, base3),
                                   ("costs 0 bps per leg", 1.0, ST.TiltConfig(cost_bps=0.0)),
                                   ("costs 10 bps per leg", 1.0, ST.TiltConfig(cost_bps=10.0)),
                                   ("costs 20 bps per leg", 1.0, ST.TiltConfig(cost_bps=20.0)),
                                   ("stops off", 1.0, ST.TiltConfig(use_stops=False)),
                                   ("vol target 5%", 1.0, ST.TiltConfig(target_vol=0.05))]:
                r = s3_run(px, preds, tab, pair, arm, cfg, lam)
                scen.append({"strategy": "S3 sector tilt", "case": pair, "arm": arm, "model": model, "scenario": name,
                             "cum_return_pct": r["cum_return_pct"], "sharpe": r["sharpe"], "sortino": r["sortino"],
                             "max_drawdown_pct": r["max_drawdown_pct"], "rmse": r["rmse"]})
    return pd.DataFrame(dial), pd.DataFrame(scen)


# ------------------------------------------------------------------ figures and summary
def figures(dial, dists, fig_dir):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    C1, C2, INK, INK2, GRID = "#2a78d6", "#eb6834", "#2b2a27", "#52514e", "#ecebe6"
    plt.rcParams.update({"figure.dpi": 110, "savefig.dpi": 150, "font.size": 9, "axes.spines.top": False,
                         "axes.spines.right": False, "axes.grid": True, "grid.color": GRID, "legend.frameon": False,
                         "axes.titlelocation": "left", "axes.titleweight": "bold", "text.color": INK,
                         "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2})
    panels = [(s, c) for s, c in dial[["strategy", "case"]].drop_duplicates().itertuples(index=False)]
    fig, axes = plt.subplots(1, len(panels), figsize=(3.3 * len(panels), 3.4), squeeze=False)
    for ax, (s, c) in zip(axes[0], panels):
        for arm, col, lab in [("main", C1, "main model"), ("FSBI", C2, "FSBI model")]:
            g = dial[(dial.strategy == s) & (dial.case == c) & (dial.arm == arm)].sort_values("lambda")
            ax.plot(g["lambda"], g.return_pct, color=col, lw=2, marker="o", ms=3.5, label=lab)
        ax.axhline(0, color=INK2, lw=0.8)
        ax.axvline(1, color=INK2, lw=0.8, ls=":")
        ax.set_title(f"{'S1 Kalshi' if s.startswith('S1') else 'S3 tilt'}: {c}", fontsize=8.5)
        ax.set_xlabel("forecast error × λ (1 = actual model)")
    axes[0][0].set_ylabel("cumulative return, %")
    axes[0][0].legend(fontsize=7.5)
    fig.suptitle("Sensitivity to PCE forecast accuracy (λ = 0 is a perfect forecast, shown for reference only)",
                 x=0.01, ha="left", fontsize=9.5, fontweight="bold")
    fig.tight_layout(); fig.savefig(fig_dir / "p5_01_skill_dial.png", bbox_inches="tight", facecolor="white")
    plt.close(fig)
    keys = [k for k in dists if k[2] == "PCE forecast uncertainty"]
    fig, axes = plt.subplots(1, len(keys), figsize=(3.3 * len(keys), 3.2), squeeze=False)
    for ax, k in zip(axes[0], keys):
        ax.set_axisbelow(True)
        ax.hist(100 * dists[k], bins=40, color=C1 if k[0] == "main" else C2, alpha=0.85)
        ax.axvline(0, color=INK2, lw=0.8)
        ax.set_title(f"{k[1]}: {k[0]} model", fontsize=8.5)
        ax.set_xlabel("cumulative return, %")
    fig.suptitle("Strategy 3 Monte Carlo: cumulative return when each month's PCE forecast is redrawn with a past "
                 "error", x=0.01, ha="left", fontsize=9.5, fontweight="bold")
    fig.tight_layout(); fig.savefig(fig_dir / "p5_02_monte_carlo.png", bbox_inches="tight", facecolor="white")
    plt.close(fig)


def md(df, cols, fmt="{:.2f}"):
    f = lambda v: (fmt.format(v) if isinstance(v, (float, np.floating)) and np.isfinite(v)
                   else ("" if pd.isna(v) else str(v).replace("|", "·")))
    d = df[cols]
    lines = ["| " + " | ".join(cols) + " |", "|" + "|".join(["---"] * len(cols)) + "|"]
    return "\n".join(lines + ["| " + " | ".join(f(v) for v in r) + " |" for r in d.itertuples(index=False)]) + "\n"


def summary_md(path, D, MC, dial, scen, checks):
    L = [f"# Phase 5 results summary (auto-generated {time.strftime('%Y-%m-%d %H:%M')})", "",
         "Rules: `docs/phase4_spec.md` section 14 (fixed before running). Findings and caveats: "
         "`reports/phase5_report.md`. Model rule: fixed (spec 12.1).", "",
         f"Checks: {int(checks.passed.sum())} of {len(checks)} pass.", "", "## 1. Comparison, both standards", "",
         md(D, ["family", "row", "arm", "periods", "cum_return_pct", "ann_vol_pct", "sharpe", "sortino",
                "max_drawdown_pct", "win_rate", "win_loss_ratio", "benchmark_cum_return_pct", "p_excess_holm",
                "brief_verdict", "strict_verdict"]),
         "## 2. Strategy 3 Monte Carlo", "",
         md(MC, ["pair", "arm", "simulation", "actual_cum_return_pct", "p5_pct", "p50_pct", "p95_pct", "p_loss",
                 "p_beats_always_long", "always_long_pct"]),
         "## 3. Skill dial", "", md(dial, ["strategy", "case", "arm", "lambda", "rmse", "return_pct", "sharpe_ann",
                                          "max_drawdown_pct"], "{:.3f}"),
         "## 4. Scenarios", "", md(scen, ["strategy", "case", "arm", "scenario", "cum_return_pct", "sharpe",
                                          "max_drawdown_pct"]),
         "## 5. Checks", "", md(checks, ["check", "passed", "detail"])]
    path.write_text("\n".join(L), encoding="utf-8")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=str(ROOT))
    ap.add_argument("--prices", required=True)
    ap.add_argument("--kalshi", nargs=2, required=True, metavar=("MARKETS_CSV", "QUOTES_CSV"))
    ap.add_argument("--sims", type=int, default=2000)
    a = ap.parse_args(argv)
    warnings.filterwarnings("ignore", category=RuntimeWarning)
    t0 = time.time()
    root = Path(a.root)
    tab, fig = root / "reports" / "tables", root / "reports" / "figures"
    preds = T.load_predictions(tab)
    px = pd.read_csv(a.prices, parse_dates=["Date"], index_col="Date").sort_index()
    checks = []
    D = comparison(tab, px, preds, checks)
    print(f"comparison done ({time.time() - t0:.0f}s)")
    MC, dists = s3_monte_carlo(px, preds, tab, a.sims, checks)
    print(f"Monte Carlo done ({time.time() - t0:.0f}s)")
    dial, scen = sensitivity(px, preds, tab, a.kalshi)
    base = scen[scen.scenario == "base"]
    for _, r in base[base.strategy.str.startswith("S1")].iterrows():
        ref = D[(D.family.str.startswith("S1")) & (D.row == r.case) & (D.arm == r.arm)]
        checks.append((f"S1 {r.case} {r.arm}: scenario base run equals the Phase 4 return",
                       len(ref) == 1 and abs(ref.cum_return_pct.iloc[0] - r.cum_return_pct) < 0.01,
                       f"{r.cum_return_pct:.3f}"))
    for _, r in base[base.strategy.str.startswith("S3")].iterrows():
        ref = D[(D.family.str.startswith("S3")) & (D.row == r.case) & (D.arm == r.arm)]
        checks.append((f"S3 {r.case} {r.arm}: scenario base run equals the comparison row",
                       len(ref) == 1 and abs(ref.cum_return_pct.iloc[0] - r.cum_return_pct) < 1e-6,
                       f"{r.cum_return_pct:.3f}"))
    # no look-ahead: the S3 signal for a month must not change when later forecasts are scrambled
    mean, y = T.series(preds, "day19", "pce", T.MEAN_ARM)
    mu, _ = T.series(preds, "day19", "pce", T.arm_specs(tab, "day19", "pce", RULE)["main"])
    t_chk = pd.Timestamp("2025-03-01")
    mu2 = mu.copy(); mu2[mu2.index > t_chk] = 99.0
    months = pd.date_range(*ST.WINDOWS["headline"], freq="MS")
    _, m1 = ST.run_tilt((mu - mean).reindex(months).dropna(), px, "XLY-XLP", ST.TiltConfig(), months)
    _, m2 = ST.run_tilt((mu2 - mean).reindex(months).dropna(), px, "XLY-XLP", ST.TiltConfig(), months)
    checks.append(("S3: returns up to a month don't change when every later forecast is scrambled",
                   bool(np.allclose(m1[m1.t <= t_chk].month_ret.iloc[:-1], m2[m2.t <= t_chk].month_ret.iloc[:-1])),
                   "the last month's exit depends on the next entry date only"))
    checks.append(("brief's standard: the Holm family is every scored row", int(D.scored.fillna(False).sum()) ==
                   int(D.p_excess_holm.notna().sum()), f"{int(D.scored.fillna(False).sum())} rows"))
    checks.append(("no oracle row in the comparison", not D.arm.astype(str).str.contains("oracle").any(), ""))
    C = pd.DataFrame(checks, columns=["check", "passed", "detail"])
    for name, d in [("p5_01_comparison", D), ("p5_02_monte_carlo", MC), ("p5_03_skill_dial", dial),
                    ("p5_04_scenarios", scen), ("p5_00_checks", C)]:
        d = d.copy()
        num = d.select_dtypes("number").columns
        d[num] = d[num].round(4)
        d.to_csv(tab / f"{name}.csv", index=False)
    figures(dial, dists, fig)
    summary_md(root / "reports" / "phase5_results_summary.md", D, MC, dial, scen, C)
    print(D[["family", "row", "arm", "cum_return_pct", "sharpe", "sortino", "p_excess_holm", "brief_verdict",
             "strict_verdict"]].to_string(index=False))
    print(f"checks: {int(C.passed.sum())}/{len(C)} pass. DONE in {time.time() - t0:.0f}s")
    if not C.passed.all():
        print(C[~C.passed].to_string(index=False))
        sys.exit(1)


if __name__ == "__main__":
    main()
