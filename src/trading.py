"""
Phase 4 shared library: turn PCE forecasts into contract trades and simulate them (rules: docs/phase4_spec.md).
Used by src/run_phase4.py (Strategy 1), src/sector_tilt.py (Strategy 3) and src/release_check.py (Strategy 2).

Strategy 1 is a ForecastEx/Kalshi-style binary contract: "Will the first-release MoM value, as reported (rounded to
0.1 pp), be above k%?" YES pays $1. Our forecast becomes a predictive distribution, the market prices the same
contracts, and we buy the side with the biggest edge after spread and fees.

Rules kept here (project rules, docs/phase4_spec.md section 9):
  - forecasts come from reports/tables/p3_predictions.csv, which is walk-forward (no look-ahead)
  - the predictive scale for event t uses only errors of months published before the trade date
    (months <= t - err_gap; conservative, because of the 2025 shutdown delays)
  - every arm is scored on the same events; the oracle is never part of the headline table
"""
from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import stats

LABEL = {"pce": "PCE spending MoM", "pcepi": "PCEPI MoM", "pcepilfe": "Core PCEPI MoM"}
BASE_OF = {v: k for k, v in LABEL.items()}
HOLDOUT_START = pd.Timestamp("2024-07-01")         # Phase 3 picked models on Jul 2023 - Jun 2024
STRIKES = {
    "pce": np.round(np.arange(-0.4, 1.41, 0.2), 2),
    "pcepi": np.round(np.arange(-0.2, 0.81, 0.1), 2),
    "pcepilfe": np.round(np.arange(-0.2, 0.81, 0.1), 2),
}
PUBLIC_MARKET = ("Lasso", "AR+public", "exclude")  # a market that knows everything public on the trade date
MEAN_ARM = ("mean", "-", "exclude")
FIXED_RULE = {("day19", "pce"): ("Lasso", "AR+public", "exclude"),     # team option 2 (team decision)
              ("day19", "pcepi"): ("Lasso", "AR+public", "exclude")}   # everything else: training mean


@dataclass(frozen=True)
class Config:
    bankroll: float = 10_000.0
    kelly: float = 0.25          # fraction of full Kelly
    cap_frac: float = 0.05       # max share of equity staked per event
    max_contracts: int = 500     # liquidity cap per event
    half_spread: float = 0.01    # bid/ask = fair -/+ this
    min_edge: float = 0.02       # net edge per contract needed to trade ($)
    fee_rate: float = 0.07       # Kalshi-style taker fee: ceil(rate * C * P * (1-P)) to the cent (assumption)
    dd_trigger: float = 0.20     # drawdown from peak that halves sizes
    dd_scale: float = 0.5
    price_lo: float = 0.05       # only strikes the market prices inside [lo, hi] are tradeable
    price_hi: float = 0.95
    min_errors: int = 12         # past errors needed before the first trade
    err_gap: int = 2             # errors for months <= t - err_gap are known on the trade date
    min_scale: float = 0.02      # floor on the predictive scale (pp)


# ------------------------------------------------------------------ loading signals
def load_predictions(tab_dir):
    p = pd.read_csv(tab_dir / "p3_predictions.csv", parse_dates=["t"])
    return p[p.vintage == "first"].copy()


def series(preds, date, base, spec):
    """Forecast and actual for one (model, set, variant), indexed by target month."""
    model, set_, variant = spec
    g = preds[(preds.date == date) & (preds.base == base) & (preds.model == model) & (preds.set == set_)
              & (preds.variant == variant)]
    if g.empty:
        raise KeyError(f"no predictions for {date} {base} {spec}")
    g = g.drop_duplicates("t").set_index("t").sort_index()
    return g["pred"], g["y"]


def _split(key):
    model, set_, variant = [s.strip() for s in key.split("|")]
    return model, set_, variant


def arm_specs(tab_dir, date, base, rule="p3"):
    """The signal arms for one target/date. rule='p3' uses p3_04 (Phase 3's rule); rule='fixed' uses the
    fixed Lasso/mean option. Both wait on the team decision (spec section 2)."""
    final = pd.read_csv(tab_dir / "p3_04_final_models.csv")
    sel = pd.read_csv(tab_dir / "p3_03_selection.csv")
    f = final[(final.date == date) & (final.base == base)].iloc[0]
    s = sel[(sel.date == date) & (sel.target == LABEL[base])].iloc[0]
    main = (f.final_model, f.final_set, f.final_training) if rule == "p3" else FIXED_RULE.get((date, base), MEAN_ARM)
    return {"main": main, "FSBI": _split(s.best_FSBI_picked_on_selection), "mean": MEAN_ARM}


# ------------------------------------------------------------------ predictive distribution
def rolling_scale(pred, y, cfg):
    """Scale and degrees of freedom of the predictive t-distribution for each event month t.
    Uses only errors of months s <= t - err_gap, which are published before the trade date of t.
    (Suggestion: exact release dates from data/interim/release_calendar.csv would allow a gap of 1 in most months.)"""
    e = (pred - y).dropna()
    out = {}
    for t in pred.index:
        past = e[e.index <= t - pd.DateOffset(months=cfg.err_gap)]
        if len(past) < cfg.min_errors:
            out[t] = (np.nan, np.nan)
            continue
        out[t] = (max(float(np.sqrt(np.mean(past.to_numpy() ** 2))), cfg.min_scale), len(past) - 1)
    return pd.DataFrame(out, index=["scale", "df"]).T


def prob_above(mu, scale, dof, strikes, rounding=0.1):
    """P(reported value > k) for each strike, where the reported value is rounded half-up to `rounding`.
    Reported > k  <=>  true value >= k + rounding/2."""
    z = (np.asarray(strikes) + rounding / 2 - mu) / scale
    return stats.t.sf(z, dof)


def settle(y, strikes, rounding=0.1):
    """1 if the reported (rounded half-up) value is above the strike, else 0."""
    rep = np.floor(np.asarray(y) / rounding + 0.5 + 1e-9) * rounding
    return (rep > np.asarray(strikes) + 1e-9).astype(int)


def fee(contracts, price, rate):
    """Taker fee in dollars, rounded up to the cent (Kalshi's published formula; confirm the current rate)."""
    return np.ceil(rate * contracts * price * (1 - price) * 100 - 1e-9) / 100


# ------------------------------------------------------------------ market
def market_from_forecast(mu, scale, dof, strikes):
    """Fair YES price per strike for a market whose belief is t(mu, scale, dof)."""
    return prob_above(mu, scale, dof, strikes)


def build_market_table(mu, sc, strikes):
    """Event x strike table of fair prices from a forecast-based market proxy (public data, mean, nowcast)."""
    rows = {}
    for t in mu.index:
        s, d = sc.loc[t, "scale"], sc.loc[t, "df"]
        rows[t] = market_from_forecast(mu.loc[t], s, d, strikes) if np.isfinite(s) else np.full(len(strikes), np.nan)
    return pd.DataFrame(rows, index=strikes).T


# ------------------------------------------------------------------ backtest
def run_contracts(mu, sc, y, fair, strikes, events, cfg, bid_ask=None, label=None, outcome=None):
    """Event-by-event simulation of Strategy 1.

    mu, sc     model forecast and predictive scale/df, indexed by event month
    fair       event x strike table of market fair YES prices (used when bid_ask is None)
    bid_ask    optional (bid, ask) event x strike tables of real quotes (e.g. Kalshi), overriding fair +- spread
    outcome    optional event x strike table of the exchange's actual settlement (1 = YES); used instead of
               settle(y) where present, because that is what a trader would have been paid
    Returns (trades DataFrame, per-event DataFrame with returns and equity)."""
    equity = peak = cfg.bankroll
    trades, path = [], []
    strikes = np.asarray(strikes)
    for t in events:
        eq0 = equity
        q = prob_above(mu.loc[t], sc.loc[t, "scale"], sc.loc[t, "df"], strikes)
        f = fair.loc[t].to_numpy(dtype=float)
        if bid_ask is None:                                                  # quotes on a 1-cent grid, spread widened outward
            bid = np.clip(np.floor((f - cfg.half_spread) * 100 + 1e-9) / 100, 0.01, 0.99)
            ask = np.clip(np.ceil((f + cfg.half_spread) * 100 - 1e-9) / 100, 0.01, 0.99)
        else:
            bid, ask = bid_ask[0].loc[t].to_numpy(dtype=float), bid_ask[1].loc[t].to_numpy(dtype=float)
        ok = np.isfinite(f) & (f >= cfg.price_lo) & (f <= cfg.price_hi) & np.isfinite(q)
        p_yes, p_no = ask, 1 - bid                                           # cost per contract of each side
        e_yes = q - p_yes - cfg.fee_rate * p_yes * (1 - p_yes)
        e_no = (1 - q) - p_no - cfg.fee_rate * p_no * (1 - p_no)
        ok &= np.isfinite(bid) & np.isfinite(ask)                           # real quote ladders can have gaps
        e_yes[~ok], e_no[~ok] = -np.inf, -np.inf
        i_y, i_n = int(np.argmax(e_yes)), int(np.argmax(e_no))
        side, i = ("YES", i_y) if e_yes[i_y] >= e_no[i_n] else ("NO", i_n)
        edge = e_yes[i] if side == "YES" else e_no[i]
        n = 0
        if np.isfinite(edge) and edge >= cfg.min_edge:
            price = p_yes[i] if side == "YES" else p_no[i]
            win_p = q[i] if side == "YES" else 1 - q[i]
            p_eff = price + cfg.fee_rate * price * (1 - price)
            kelly_f = max((win_p - p_eff) / (1 - p_eff), 0.0) * cfg.kelly
            scale_dd = cfg.dd_scale if equity < (1 - cfg.dd_trigger) * peak else 1.0
            stake = min(kelly_f, cfg.cap_frac) * equity * scale_dd
            n = int(min(np.floor(stake / p_eff), cfg.max_contracts))
        if n > 0:
            yes_wins = settle(y.loc[t], [strikes[i]])[0]
            settled_by = "rule"
            if outcome is not None and t in outcome.index and strikes[i] in outcome.columns \
                    and pd.notna(outcome.at[t, strikes[i]]):
                yes_wins, settled_by = int(outcome.at[t, strikes[i]]), "exchange"
            won = int(yes_wins if side == "YES" else 1 - yes_wins)
            fees = fee(n, price, cfg.fee_rate)
            pnl = n * (won - price) - fees
            equity += pnl
            trades.append({"t": t, "strike": strikes[i], "side": side, "price": price, "model_prob": win_p,
                           "market_fair_yes": f[i], "edge": edge, "contracts": n, "cost": n * price, "fee": fees,
                           "won": won, "pnl": pnl, "equity_after": equity, "actual": y.loc[t],
                           "forecast": mu.loc[t], "scale": sc.loc[t, "scale"], "settled_by": settled_by})
        peak = max(peak, equity)
        path.append({"t": t, "ret": equity / eq0 - 1, "equity": equity, "traded": n > 0})
    tr, pa = pd.DataFrame(trades), pd.DataFrame(path)
    if label:
        for k, v in label.items():
            tr[k] = v
            pa[k] = v
    return tr, pa


def max_drawdown(equity, start):
    eq = np.concatenate([[start], np.asarray(equity, float)])
    return float(np.max(1 - eq / np.maximum.accumulate(eq)))


def summarize(tr, pa, cfg):
    r = pa["ret"].to_numpy()
    n_tr = len(tr)
    return {"events": len(pa), "trades": n_tr,
            "win_rate": float(tr["won"].mean()) if n_tr else np.nan,
            "net_pnl": float(tr["pnl"].sum()) if n_tr else 0.0,
            "fees": float(tr["fee"].sum()) if n_tr else 0.0,
            "return_pct": 100 * (pa["equity"].iloc[-1] / cfg.bankroll - 1) if len(pa) else 0.0,
            "roi_on_cost_pct": 100 * float(tr["pnl"].sum() / tr["cost"].sum()) if n_tr else np.nan,
            "sharpe_ann": float(r.mean() / r.std(ddof=1) * np.sqrt(12)) if len(r) > 1 and r.std(ddof=1) > 0 else np.nan,
            "max_drawdown_pct": 100 * max_drawdown(pa["equity"], cfg.bankroll) if len(pa) else 0.0,
            "avg_edge": float(tr["edge"].mean()) if n_tr else np.nan}


# ------------------------------------------------------------------ Monte Carlo
def block_bootstrap(rets, block=3, reps=5000, seed=0):
    """Moving-block bootstrap of per-event returns: distribution of compounded total return and Sharpe."""
    r = np.asarray(rets, float)
    n = len(r)
    rng = np.random.default_rng(seed)
    if n < block:
        return {}
    starts = np.arange(n - block + 1)
    nb = int(np.ceil(n / block))
    tot, sh = np.empty(reps), np.empty(reps)
    for i in range(reps):
        b = np.concatenate([r[s:s + block] for s in rng.choice(starts, nb)])[:n]
        tot[i] = np.prod(1 + b) - 1
        sd = b.std(ddof=1)
        sh[i] = b.mean() / sd * np.sqrt(12) if sd > 0 else 0.0
    return {"p_loss": float(np.mean(tot <= 0)), "ret_p5": 100 * float(np.percentile(tot, 5)),
            "ret_p50": 100 * float(np.percentile(tot, 50)), "ret_p95": 100 * float(np.percentile(tot, 95)),
            "sharpe_p5": float(np.percentile(sh, 5)), "sharpe_p50": float(np.percentile(sh, 50)),
            "sharpe_p95": float(np.percentile(sh, 95))}


def skill_dial(pred, y, fair, strikes, events, cfg, lambdas=(0, 0.25, 0.5, 0.75, 1.0, 1.25, 1.5), **kw):
    """pred_lambda = y + lambda * (pred - y): 0 is the oracle, 1 is the real model. Market held fixed.
    The predictive scale is recomputed from the scaled errors, so the model stays honest about its own accuracy."""
    rows = []
    for lam in lambdas:
        p = y + lam * (pred - y)
        sc = rolling_scale(p, y, cfg)
        tr, pa = run_contracts(p, sc, y, fair, strikes, events, cfg, **kw)
        e = (p - y).loc[events]
        rows.append({"lambda": lam, "rmse": float(np.sqrt(np.mean(e ** 2))), **summarize(tr, pa, cfg)})
    return pd.DataFrame(rows)


def market_noise(mu, sc, y, fair, strikes, events, cfg, taus=(0.0, 0.02, 0.05), sims=300, seed=1):
    """Re-run with N(0, tau) noise on every market fair price (independent across strikes and events)."""
    rng = np.random.default_rng(seed)
    rows = []
    for tau in taus:
        res = []
        for _ in range(sims if tau > 0 else 1):
            noisy = (fair + rng.normal(0, tau, fair.shape)).clip(0.01, 0.99) if tau > 0 else fair
            tr, pa = run_contracts(mu, sc, y, noisy, strikes, events, cfg)
            res.append(pa["equity"].iloc[-1] / cfg.bankroll - 1)
        res = np.array(res)
        rows.append({"tau": tau, "sims": len(res), "mean_return_pct": 100 * res.mean(),
                     "p_loss": float(np.mean(res <= 0)), "ret_p5": 100 * np.percentile(res, 5),
                     "ret_p95": 100 * np.percentile(res, 95)})
    return pd.DataFrame(rows)
