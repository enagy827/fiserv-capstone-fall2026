"""
Loaders for the Phase 6 dashboard.

Everything except the FSBI time series comes from `reports/tables/*.csv`, which are in git, so the dashboard runs on a
fresh clone. The FSBI and target levels come from `data/interim/monthly_national.csv` (Phase 1 output, gitignored
because Fiserv's terms of use are unconfirmed). If that file is missing the FSBI time-series panel says so and the
rest of the dashboard still works.

No number is computed here that isn't already in a Phase 2 to 5 table, apart from RMSEs recomputed from
`p3_predictions.csv` on the months every shown model can forecast (the same like-for-like rule Phase 3 uses).
"""
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "reports" / "tables"
NATIONAL = ROOT / "data" / "interim" / "monthly_national.csv"

# target code in the prediction tables -> label used in every report
TARGETS = {
    "pcepilfe": "Core PCEPI MoM",
    "pcepi": "PCEPI MoM",
    "pce": "PCE spending MoM",
    "cpiaucsl": "CPI MoM",
    "cpilfesl": "Core CPI MoM",
}
DATES = {"day19": "day 19 (after CPI)", "day5": "day 5 (before CPI)"}
FAMILIES = ["Lasso", "Ridge", "OLS", "RandomForest", "GradientBoosting", "XGBoost", "SARIMAX", "Prophet"]


@lru_cache(maxsize=None)
def table(name):
    """One table from reports/tables, by file name without the extension."""
    return pd.read_csv(TABLES / f"{name}.csv")


@lru_cache(maxsize=None)
def predictions():
    """Every walk-forward forecast from Phase 3 (PCE targets) and the Phase 4 redo (CPI targets)."""
    df = pd.concat([table("p3_predictions"), table("p3_cpi_predictions")], ignore_index=True)
    df["t"] = pd.to_datetime(df["t"])
    return df


def target_options():
    """(value, label) for every target and forecast date that has forecasts."""
    have = predictions()[["date", "base"]].drop_duplicates()
    out = []
    for date in DATES:
        for base, label in TARGETS.items():
            if ((have.date == date) & (have.base == base)).any():
                out.append((f"{base}|{date}", f"{label}, {DATES[date]}"))
    return out


def forecast_panel(base, date, family, variant="exclude", vintage="first"):
    """
    Actual, training mean, and one model family with and without the FSBI core, on the months all of them cover.
    Returns a frame indexed by target month with columns actual, mean, without_fsbi, with_fsbi.
    """
    p = predictions()
    p = p[(p.base == base) & (p.date == date) & (p.vintage == vintage) & (p.variant == variant)]
    picks = {
        "mean": p[p.model == "mean"],
        "without_fsbi": p[(p.model == family) & (p["set"] == "AR+public")],
        "with_fsbi": p[(p.model == family) & (p["set"] == "AR+public+FSBI")],
    }
    out = None
    for name, part in picks.items():
        if part.empty:
            continue
        s = part.set_index("t")[["pred", "y"]].rename(columns={"pred": name, "y": "actual"})
        out = s if out is None else out.join(s[[name]], how="inner")
    if out is None:
        return pd.DataFrame()
    return out.dropna().sort_index()


def rmse(pred, actual):
    return float(np.sqrt(np.mean((np.asarray(pred) - np.asarray(actual)) ** 2)))


def family_rmse(base, date, variant="exclude", vintage="first"):
    """RMSE of every model family with and without the FSBI core, plus the training mean, for one target."""
    rows = []
    for fam in FAMILIES:
        f = forecast_panel(base, date, fam, variant, vintage)
        if {"without_fsbi", "with_fsbi"} <= set(f.columns) and len(f):
            rows.append({"family": fam, "n": len(f),
                         "without_fsbi": rmse(f.without_fsbi, f.actual),
                         "with_fsbi": rmse(f.with_fsbi, f.actual),
                         "mean": rmse(f["mean"], f.actual) if "mean" in f else np.nan})
    return pd.DataFrame(rows)


@lru_cache(maxsize=None)
def national():
    """Phase 1's monthly national table, or None when data/ isn't on this machine."""
    if not NATIONAL.exists():
        return None
    df = pd.read_csv(NATIONAL, parse_dates=["date"]).set_index("date").sort_index()
    return df


# FSBI measures and public series offered in the indicator panel: label -> column stem or column
FSBI_MEASURES = {"Sales": "fsbi_sales", "Transactions": "fsbi_txn", "Real (inflation-adjusted) sales": "fsbi_realsales"}
FSBI_FORMS = {"MoM %, seasonally adjusted": "mom_sa", "YoY %, not seasonally adjusted": "yoy_nsa",
              "YoY %, seasonally adjusted": "yoy_sa", "MoM %, not seasonally adjusted": "mom_nsa"}
PUBLIC_SERIES = {"PCE spending": "pce", "PCE price index": "pcepi", "Core PCE price index": "pcepilfe",
                 "CPI": "cpiaucsl", "Core CPI": "cpilfesl", "Retail sales": "rsafs"}


def indicator_pair(measure, form, public, start=None):
    """FSBI series and a public series in the same growth form (both in %), ready to plot on one axis."""
    df = national()
    if df is None:
        return None
    fsbi = df[f"{FSBI_MEASURES[measure]}_{form}"]
    level = df[PUBLIC_SERIES[public]]
    growth = level.pct_change(12 if form.startswith("yoy") else 1, fill_method=None) * 100
    out = pd.DataFrame({"fsbi": fsbi, "public": growth})
    if start:
        out = out[out.index >= start]
    return out.dropna(how="all")


# strategy family in p5_01 -> short name for chart labels
SHORT = {"S1": "Core PCE contracts", "S4C": "CPI contracts", "S3": "Sector tilt", "S5": "Sector pairs before CPI",
         "Track C": "Kalshi longshots", "Track B": "Earnings trade"}


def comparison():
    """Phase 5's one-table comparison, with a short label per row."""
    df = table("p5_01_comparison").copy()
    df["label"] = df["family"].map(lambda f: next(v for k, v in SHORT.items() if f.startswith(k))) \
        + " · " + df["row"] + " · " + df["arm"]
    return df


@lru_cache(maxsize=None)
def _phase5():
    """src/phase5.py, imported only when a curve below needs it (it pulls in scipy through src/trading.py)."""
    import sys
    src = str(ROOT / "src")
    if src not in sys.path:
        sys.path.insert(0, src)
    import phase5
    return phase5


def _series(arm, role, label, x, r, p5_row, p5_col="cum_return_pct"):
    """One line of an equity curve. r holds every period Phase 5 scores (padded zeros included); x has a date for the
    first len(x) of them, which are the ones drawn. p5_row/p5_col say where p5_01 has this line's cumulative return."""
    return {"arm": arm, "role": role, "label": label, "x": list(x), "r": np.asarray(r, float),
            "p5_row": p5_row, "p5_col": p5_col}


def strategy_curve(kind, case):
    """
    Per-period returns for the strategies whose Phase 4 tables don't store an equity path: S4C, S5, Track C, Track B.
    Rebuilt exactly as src/phase5.py comparison() does it, so each line ends at p5_01's cum_return_pct (or, for the
    benchmark, benchmark_cum_return_pct). Returns a list of _series dicts; role is main, fsbi or bench.
    """
    P5 = _phase5()
    if kind == "S4C":                                      # phase5.py comparison(), block "S4C"
        fam = "S4C CPI contracts vs Kalshi (day 5)"
        s = table("p4b_06_summary").copy()
        s["first_event"], s["last_event"] = pd.to_datetime(s.first_event), pd.to_datetime(s.last_event)
        tr = table("p4b_05_trades").copy()
        tr["t"] = pd.to_datetime(tr.t)
        rr = P5.contract_returns(tr, s, ["target"])
        g = s[s.target == case]
        # the event months contract_returns uses (same rule); padded zero periods after them have no date
        rng = pd.date_range(g.first_event.iloc[0], g.last_event.iloc[0], freq="MS")
        idx = list(rng) if len(rng) == int(g.events.iloc[0]) else sorted(set(tr[tr.target == case].t))
        out = []
        for arm, role, label in [("main", "main", "Main arm"), ("FSBI", "fsbi", "FSBI arm"),
                                 ("mean", "bench", "Training-mean arm (benchmark)")]:
            row = (fam, case, "main" if arm == "mean" else arm)
            out.append(_series(arm, role, label, idx, rr[(case, arm)], row,
                               "benchmark_cum_return_pct" if arm == "mean" else "cum_return_pct"))
        return out
    if kind == "S5":                                       # phase5.py comparison(), block "S5"
        fam = "S5 FSBI sector pairs before CPI"
        tr = table("p4c_01_trades").copy()
        tr["t"] = pd.to_datetime(tr.t)
        g = tr[(tr.t >= "2022-07-01") & (tr.pair == case)].sort_values("t")
        role = g.role.iloc[0]
        al = 0.5 * (g.r_long_leg - g.r_short_leg) - 4 * 0.5 * 5e-4      # sector_window always long, as in phase5.py
        row = (fam, case, f"FSBI signal ({role})")
        return [_series("FSBI", "fsbi", f"FSBI signal ({role})", g.t, g.ret, row),
                _series("always long", "bench", "Always long, same pair (benchmark)", g.t, al, row,
                        "benchmark_cum_return_pct")]
    if kind == "TC":                                       # phase5.py comparison(), block "Track C"
        tc = table("rc_04_trades").copy()
        tc["close_time"] = pd.to_datetime(tc.close_time)
        tc = tc[tc.snapshot == "primary"]
        ev = tc.groupby("event").agg(pnl=("pnl", "sum"), close=("close_time", "max")).sort_values("close")
        r = (ev.pnl / P5.TRACK_C_BANKROLL).to_numpy()
        row = ("Track C: sell Kalshi longshots", "all series, primary snapshot", "rule-based (no forecast)")
        return [_series("rule-based", "main", "Rule-based (no forecast)", ev.close, r, row),
                _series("do nothing", "bench", "Do nothing (benchmark)", ev.close, np.zeros(len(r)), row,
                        "benchmark_cum_return_pct")]
    if kind == "TB":                                       # phase5.py comparison(), block "Track B"
        eb = table("rb_01_events").copy()
        eb["t"] = pd.to_datetime(eb.t)
        eb = eb[eb.t >= "2022-07-01"]
        sig = eb.assign(pos=np.sign(eb.acc_rel)).query("pos != 0")
        sig = sig.assign(pnl=sig.pos * sig.ar - P5.TRACK_B_COST)
        al = sig.assign(pnl=sig.ar - P5.TRACK_B_COST)
        q, qa = sig.groupby("quarter").pnl.mean(), al.groupby("quarter").pnl.mean()
        row = ("Track B: earnings trade", "primary (Jul 2022 on)", "FSBI signal")
        return [_series("FSBI", "fsbi", "FSBI signal", q.index, q, row),
                _series("always long", "bench", "Always long vs SPY, same announcements (benchmark)", q.index,
                        qa.reindex(q.index), row, "benchmark_cum_return_pct")]
    raise ValueError(f"no rebuilt curve for {kind}")


def headline_counts():
    """The four numbers on the summary tab, each read from a committed table."""
    comp = comparison()
    scored = comp[comp.scored]
    head = table("00_headline")
    kal = table("p4_02_summary")
    k19 = kal[(kal.market == "kalshi") & (kal.date == "day19") & (kal.arm == "main")].iloc[0]
    best = scored.sort_values("cum_return_pct").iloc[-1]
    return {
        "rows_scored": int(len(scored)),
        "rows_pass_brief": int((scored.brief_verdict.str.startswith("pass")).sum()),
        "fsbi_helped": int((head["AR+public+FSBI"] < head["AR+public"]).sum()),
        "fsbi_cases": int(len(head)),
        "kalshi_rmse": float(k19.market_rmse),
        "our_rmse": float(k19.arm_rmse),
        "kalshi_dm_p": float(k19.dm_p_vs_market),
        "best_label": f"{best['row']}, {best['arm']} arm",
        "best_return": float(best.cum_return_pct),
        "best_holm_p": float(best.p_excess_holm),
    }
