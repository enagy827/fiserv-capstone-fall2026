"""
Phase 4 checks (spec section 10), same style as validate.py / validate_phase3.py.

    python src/validate_phase4.py      # after run_phase4.py, sector_tilt.py and release_check.py

Each check prints PASS or FAIL; the script exits 1 if any check fails. 21 checks pass on the committed tables.
The Strategy 2 and 3 checks only run when their tables exist, and two Strategy 3 checks also need
data/market/<date>/etf_prices.csv, so expect 15 checks if you have run run_phase4.py alone.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import trading as T                                              # noqa: E402

results = []


def check(name, ok, detail=""):
    results.append(bool(ok))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f" ({detail})" if detail else ""))


def decision(mu, y, cfg, t, strikes, market_mu, leaky=False):
    """The position taken at event t, computed from scratch (scale, market and trade) with the given actuals."""
    sc = T.rolling_scale(mu, y, cfg) if not leaky else leaky_scale(mu, y, cfg)
    msc = T.rolling_scale(market_mu, y, cfg)
    fair = T.build_market_table(market_mu, msc, strikes)
    tr, _ = T.run_contracts(mu, sc, y, fair, strikes, [t], cfg)
    return None if tr.empty else tuple(tr.iloc[0][["strike", "side", "price", "contracts"]])


def leaky_scale(mu, y, cfg):
    """A deliberately wrong scale that uses the error of month t itself: the scramble test must catch it."""
    e = (mu - y).dropna()
    return pd.DataFrame({t: (max(float(np.sqrt(np.mean(e[e.index <= t] ** 2))), cfg.min_scale), len(e[e.index <= t]) - 1)
                         for t in mu.index}, index=["scale", "df"]).T


def detect_rule(tab, su):
    """'fixed' if the main arms in p4_02 are the fixed models (spec 12.1), else 'p3' (Phase 3's rule)."""
    for date, base in [("day19", "pce"), ("day19", "pcepilfe"), ("day5", "pcepi")]:
        got = su[(su.date == date) & (su.target == T.LABEL[base]) & (su.arm == "main")].model
        if len(got) and got.iloc[0] != " | ".join(T.FIXED_RULE.get((date, base), T.MEAN_ARM)):
            return "p3"
    return "fixed"


def main(root=ROOT):
    tab = Path(root) / "reports" / "tables"
    cfg = T.Config()
    preds = T.load_predictions(tab)
    tr = pd.read_csv(tab / "p4_01_trades.csv", parse_dates=["t"])
    su = pd.read_csv(tab / "p4_02_summary.csv")
    rule = detect_rule(tab, su)
    print(f"model-choice rule the tables were made with: {rule}")

    # 1-2. no look-ahead: scrambling actuals for months >= t-1 leaves the decision at t unchanged ... and a leak is caught
    rng = np.random.default_rng(0)
    stable, caught, n = 0, 0, 0
    for date, base in [("day19", "pcepi"), ("day19", "pce"), ("day19", "pcepilfe"), ("day5", "pce")]:
        spec = T.arm_specs(tab, date, base, rule)["main"]
        mu, y = T.series(preds, date, base, spec)
        mkt, _ = T.series(preds, date, base, T.PUBLIC_MARKET)
        for t in [pd.Timestamp("2024-10-01"), pd.Timestamp("2025-06-01"), pd.Timestamp("2026-03-01")]:
            ys = y.copy()
            mask = ys.index >= t - pd.DateOffset(months=1)
            ys[mask] = ys[mask] + rng.normal(0, 1.0, mask.sum())
            n += 1
            stable += decision(mu, y, cfg, t, T.STRIKES[base], mkt) == decision(mu, ys, cfg, t, T.STRIKES[base], mkt)
            caught += decision(mu, y, cfg, t, T.STRIKES[base], mkt, leaky=True) != \
                decision(mu, ys, cfg, t, T.STRIKES[base], mkt, leaky=True)
    check("scramble test: positions at t ignore actuals from t-1 onward", stable == n, f"{stable}/{n} unchanged")
    check("scramble test would catch a leak (a scale that uses month t's error)", caught >= n // 2, f"{caught}/{n} changed")

    # 3. oracle never in the headline table
    check("oracle not in p4_02_summary", set(su["arm"]) <= {"main", "FSBI", "mean"}, ", ".join(sorted(set(su["arm"]))))

    # 4. same events for every arm within a date/target/market
    g = su.groupby(["date", "target", "market"])
    same = all((x["events"].nunique() == 1) and (x["first_event"].nunique() == 1) and (x["last_event"].nunique() == 1)
               for _, x in g)
    check("every arm scored on the same events", same, f"{len(g)} groups")

    # 5. each trade's P&L reconciles; fee follows the formula
    pnl_ok = np.allclose(tr["pnl"], tr["contracts"] * (tr["won"] - tr["price"]) - tr["fee"], atol=1e-3)
    fee_ok = np.allclose(tr["fee"], T.fee(tr["contracts"].to_numpy(), tr["price"].to_numpy(), cfg.fee_rate), atol=1e-3)
    check("trade P&L = contracts x (payoff - price) - fee", pnl_ok, f"{len(tr)} trades")
    check("fee = ceil(rate x C x P x (1-P)) to the cent", fee_ok)

    # 6. sizing limits and the edge threshold
    eq_before = tr["equity_after"] - tr["pnl"]
    eff = tr["price"] * (1 + cfg.fee_rate * (1 - tr["price"]))
    check("stake <= cap x equity before the trade", bool((tr["contracts"] * eff <= cfg.cap_frac * eq_before + 1e-6).all()))
    check("contracts <= liquidity cap", bool((tr["contracts"] <= cfg.max_contracts).all()))
    check("no trade below the edge threshold", bool((tr["edge"] >= cfg.min_edge - 1e-9).all()))

    # 7. headline window
    check("all trades in the headline window (Jul 2024 onward)", bool((tr["t"] >= T.HOLDOUT_START).all()),
          f"first {tr['t'].min().date()}")

    # 8. forecasts are p3_predictions values, unchanged
    mism = 0
    for (date, target, arm, model), x in tr.groupby(["date", "target", "arm", "model"]):
        mu, _ = T.series(preds, date, T.BASE_OF[target], tuple(s.strip() for s in model.split("|")))
        mism += int(not np.allclose(x.set_index("t")["forecast"], mu.loc[x["t"]], atol=1e-4))
    check("trade forecasts equal the walk-forward predictions in p3_predictions.csv", mism == 0)

    # 9. settlement and probability math
    s_ok = (T.settle([0.249], [0.2])[0] == 0 and T.settle([0.25], [0.2])[0] == 1 and T.settle([-0.04], [-0.1])[0] == 1
            and T.settle([0.3], [0.3])[0] == 0)
    check("settlement rounds half-up to 0.1 and needs strictly above", s_ok)
    sim = np.random.default_rng(1).standard_t(10, 400_000) * 0.1 + 0.22
    p_sim = (T.settle(sim[:, None], [0.2])[:, 0]).mean()
    p_formula = T.prob_above(0.22, 0.1, 10, [0.2])[0]
    check("prob_above matches a simulation of the rounded outcome", abs(p_sim - p_formula) < 0.005,
          f"{p_formula:.4f} vs {p_sim:.4f}")

    # 10. sanity: a model with the market's own belief never trades (spread + fee always eat the edge)
    s = su[(su.market == "uninformed") & (su.arm == "mean")]
    check("mean arm vs the mean-priced market makes no trades", bool((s["trades"] == 0).all()))

    # 11. bootstrap reproducible
    r = np.random.default_rng(5).normal(0, 0.02, 24)
    check("block bootstrap reproducible with a fixed seed", T.block_bootstrap(r) == T.block_bootstrap(r))

    # 12-16. Strategy 3 (sector tilt), when its tables exist
    s3, m3 = tab / "p4_06_sector_summary.csv", tab / "p4_07_sector_months.csv"
    if s3.exists() and m3.exists():
        import sector_tilt as ST
        S, M = pd.read_csv(s3), pd.read_csv(m3, parse_dates=["t", "entry", "exit"])
        sigs = ST.arm_signals(tab, preds, rule)
        ok_side = all((np.sign(sigs[a][0].reindex(g.t).to_numpy()) == g.side.to_numpy()).all()
                      for a, g in M.groupby("arm"))
        check("Strategy 3: every side equals the sign of the walk-forward signal", ok_side)
        cfg3 = ST.TiltConfig()
        check("Strategy 3: weights positive and within the leverage cap",
              bool(((M.weight > 0) & (M.weight <= cfg3.max_lev + 1e-9)).all()))
        rec = []
        for (w, pr, a), g in M.groupby(["window", "pair", "arm"]):
            tot = S[(S.window == w) & (S.pair == pr) & (S.arm == a)].total_return_pct.iloc[0]
            rec.append(abs(100 * (np.prod(1 + g.month_ret) - 1) - tot) < 0.01)
        check("Strategy 3: total return = product of monthly returns (costs included)", all(rec), f"{len(rec)} series")
        prices = sorted((ROOT / "data" / "market").glob("*/etf_prices.csv"))
        if prices:
            px = pd.read_csv(prices[-1], parse_dates=["Date"], index_col="Date").sort_index()
            row = M[(M.window == "headline") & (M.pair == "XLY-XLP") & (M.arm == "main")].iloc[5]
            px2 = px.copy()
            later = px2.index > row.entry
            px2.loc[later] = px2.loc[later] * np.random.default_rng(3).uniform(0.5, 1.5, px2.loc[later].shape)
            sig = sigs["main"][0].loc[[row.t]]
            _, a1 = ST.run_tilt(sig, px, "XLY-XLP", cfg3, [row.t])
            _, a2 = ST.run_tilt(sig, px2, "XLY-XLP", cfg3, [row.t])
            check("Strategy 3: position size ignores prices after the entry close",
                  np.isclose(a1.weight.iloc[0], a2.weight.iloc[0]) and a1.side.iloc[0] == a2.side.iloc[0])
            ent = ST.entry_dates([row.t], px.index).iloc[0]
            check("Strategy 3: entry is the first trading day on or after day 19 of the next month",
                  ent >= (row.t + pd.DateOffset(months=1)).replace(day=19) and ent in px.index)

    # 17. Strategy 2 check table, when it exists
    r2 = tab / "p4_08_release_day.csv"
    if r2.exists():
        R = pd.read_csv(r2)
        check("Strategy 2: every release has a Kalshi expectation from before the release",
              bool(R.kalshi_day_before.notna().all()) and len(R) >= 20, f"{len(R)} releases")

    print(f"\n{sum(results)}/{len(results)} checks passed")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
