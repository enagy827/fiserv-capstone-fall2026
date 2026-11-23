"""
Loaders for the Phase 6 dashboard.

Everything except the FSBI time series comes from `reports/tables/*.csv`, which are in git, so the dashboard runs on a
fresh clone. The FSBI and target levels come from `data/interim/monthly_national.csv` (Phase 1 output, gitignored
because Fiserv's terms of use are unconfirmed). If that file is missing the FSBI time-series panel says so and the
rest of the dashboard still works.

No number is computed here that isn't already in a Phase 2 to 5 table, apart from RMSEs recomputed from
`p3_predictions.csv` on the months every shown model can forecast (the same like-for-like rule Phase 3 uses). The
scatter on the FSBI tab also shows a plain correlation and least-squares line, descriptive and labelled as such.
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
                out.append((f"{base}|{date}", f"{TARGET_PLAIN.get(label, label)}, month over month, "
                                              f"forecast {DATE_PLAIN[date]}"))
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
FSBI_FORMS = {"monthly change %, seasonally adjusted": "mom_sa", "yearly change %, not seasonally adjusted": "yoy_nsa",
              "yearly change %, seasonally adjusted": "yoy_sa", "monthly change %, not seasonally adjusted": "mom_nsa"}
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
        for arm, role, label in [("main", "main", "Without FSBI"), ("FSBI", "fsbi", "With FSBI"),
                                 ("mean", "bench", "Average-based forecast (benchmark)")]:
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
        return [_series("FSBI", "fsbi", "With FSBI", g.t, g.ret, row),
                _series("always long", "bench", "Always long, same pair (benchmark)", g.t, al, row,
                        "benchmark_cum_return_pct")]
    if kind == "TC":                                       # phase5.py comparison(), block "Track C"
        tc = table("rc_04_trades").copy()
        tc["close_time"] = pd.to_datetime(tc.close_time)
        tc = tc[tc.snapshot == "primary"]
        ev = tc.groupby("event").agg(pnl=("pnl", "sum"), close=("close_time", "max")).sort_values("close")
        r = (ev.pnl / P5.TRACK_C_BANKROLL).to_numpy()
        row = ("Track C: sell Kalshi longshots", "all series, primary snapshot", "rule-based (no forecast)")
        return [_series("rule-based", "main", "Rule-based, no forecast", ev.close, r, row),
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
        return [_series("FSBI", "fsbi", "With FSBI", q.index, q, row),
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
        "kalshi_less_pct": float(100 * (1 - k19.market_rmse / k19.arm_rmse)),
    }


# ---------------------------------------------------------------- key factors (Phase 3, table p3_09)

SERIES_NAMES = {
    "rsafs": "Retail sales", "cpiaucsl": "CPI", "cpilfesl": "Core CPI", "pce": "PCE spending",
    "pcepi": "PCE price index", "pcepilfe": "Core PCE price index", "pcend": "PCE nondurable goods",
    "pcedg": "PCE durable goods", "pces": "PCE services", "pcec96": "Real PCE", "umcsent": "Consumer sentiment",
    "unrate": "Unemployment rate", "fedfunds": "Fed funds rate", "gs10": "10-year Treasury yield",
    "fsbi_implied": "FSBI implied price index", "fsbi_sales": "FSBI sales", "fsbi_txn": "FSBI transactions",
    "fsbi_realsales": "FSBI real sales",
}
FORM_NAMES = {"mom": "monthly change", "yoy": "yearly change", "chg1": "1-month change", "sa": "seasonally adjusted",
              "nsa": "not seasonally adjusted"}


def is_fsbi_column(col):
    """Phase 3's own rule for an FSBI column (src/p3_extras.py)."""
    return col.startswith(("fsbi_", "state_"))


def feature_label(col):
    """A readable name for a feature column, e.g. rsafs_mom_l0 -> 'Retail sales MoM, same month'. The lag is
    relative to the target month: l0 is the target month itself (public by the forecast date), l1 one month before."""
    import re
    if col == "state_sales_yoy_sa_pos_share":
        return "FSBI: share of states with rising sales (YoY, SA)"
    lag = None
    m = re.search(r"_l(\d+)$", col)
    if m:
        lag, col = int(m.group(1)), col[:m.start()]
    stem = next((s for s in sorted(SERIES_NAMES, key=len, reverse=True) if col == s or col.startswith(s + "_")), None)
    if stem is None:
        name = col
    else:
        rest = [FORM_NAMES.get(p, p) for p in col[len(stem):].strip("_").split("_") if p]
        name = ", ".join([SERIES_NAMES[stem]] + rest)
    if lag is None:
        return name
    return f"{name}, {'same month' if lag == 0 else f'{lag} month' + ('s' if lag > 1 else '') + ' earlier'}"


def key_factors(target_label, date):
    """
    The columns Lasso keeps for one target and forecast date, from p3_09_lasso_selected (Phase 3, descriptive: one
    fit on all labelled months outside the pandemic). Returns (info, frame): info has n_candidates, n_kept, n_rows
    and the FSBI columns kept; frame has one row per listed column (p3_09 lists the five largest) with its
    standardised coefficient. (None, None) when p3_09 has no row for this target and date.
    """
    t = table("p3_09_lasso_selected")
    row = t[(t.target == target_label) & (t.date == date)]
    if row.empty:
        return None, None
    r = row.iloc[0]
    rows = []
    if isinstance(r.top_columns, str):
        for part in r.top_columns.split("; "):
            col, val = part.rsplit(" (", 1)
            rows.append({"column": col, "label": feature_label(col), "coef": float(val.rstrip(")")),
                         "fsbi": is_fsbi_column(col)})
    fsbi_kept = [] if r.FSBI_columns_kept == "none" else r.FSBI_columns_kept.split("; ")
    info = {"n_candidates": int(r.n_candidates), "n_kept": int(r.n_kept), "n_rows": int(r.n_rows),
            "fsbi_kept": fsbi_kept}
    return info, pd.DataFrame(rows, columns=["column", "label", "coef", "fsbi"])


# ---------------------------------------------------------------- predictor vs target relationships

def partial_correlations(target_label, date):
    """Phase 2's table 07 for one target and date: FSBI's correlation with the target with no controls, after the
    target's own lags, and after own lags plus public data, each with its 90% bootstrap interval."""
    t = table("07_partial_correlations")
    return t[(t.target == target_label) & (t.date == date)].copy()


def partial_options():
    """(value, label) for every target and date in table 07, day 19 first."""
    t = table("07_partial_correlations")[["date", "target"]].drop_duplicates()
    out = []
    for date in DATES:
        for target in t[t.date == date].target:
            out.append((f"{target}|{date}", f"{TARGET_PLAIN.get(target, target)}, forecast {DATE_PLAIN[date]}"))
    return out


def relationship_pair(measure, form, public, start=None, lead=0):
    """FSBI growth `lead` months earlier against the public series' growth in month t (both in %), one row per
    month with both values. None when data/ isn't on this machine."""
    pair = indicator_pair(measure, form, public, None)
    if pair is None:
        return None
    out = pd.DataFrame({"fsbi": pair.fsbi.shift(lead), "public": pair.public}).dropna()
    if start:
        out = out[out.index >= start]
    out["pandemic"] = (out.index >= "2020-03-01") & (out.index <= "2021-12-01")
    return out


# ---------------------------------------------------------------- scenarios (Phase 5, table p5_04)

SCENARIO_GROUPS = {
    "PCE forecast accuracy": ["optimistic PCE: errors halved (lambda 0.5)",
                              "pessimistic PCE: errors +50% (lambda 1.5)"],
    "Trading costs": ["fee rate 0.10 (base 0.07)", "Kalshi spread +1c each side", "costs 0 bps per leg",
                      "costs 10 bps per leg", "costs 20 bps per leg"],
    "Risk controls": ["stops off", "vol target 5%"],
}
SCENARIO_LABELS = {
    "optimistic PCE: errors halved (lambda 0.5)": "Optimistic PCE: forecast errors halved",
    "pessimistic PCE: errors +50% (lambda 1.5)": "Pessimistic PCE: forecast errors 50% larger",
    "fee rate 0.10 (base 0.07)": "Kalshi fee rate 0.10 (base 0.07)",
    "Kalshi spread +1c each side": "Kalshi spread 1¢ wider each side",
    "costs 0 bps per leg": "Sector tilt costs 0 bps per leg (base 5)",
    "costs 10 bps per leg": "Sector tilt costs 10 bps per leg (base 5)",
    "costs 20 bps per leg": "Sector tilt costs 20 bps per leg (base 5)",
    "stops off": "Sector tilt with stops off",
    "vol target 5%": "Sector tilt at a 5% vol target (base 10%)",
}
SCENARIO_METRICS = {"cum_return_pct": "Cumulative return, %", "sharpe": "Sharpe ratio",
                    "max_drawdown_pct": "Max drawdown, %"}
DIAL_SHORT = {"S1 core PCE contracts vs Kalshi": "Core PCE contracts", "S3 sector tilt": "Sector tilt"}
CASE_SHORT = {"day19": "day 19", "day5": "day 5", "XLY-XLP": "XLY − XLP", "XRT-XLP": "XRT − XLP"}


def scenario_frame(scenarios, metric="cum_return_pct"):
    """One row per strategy, case and arm in p5_04 with the base value of `metric` and its value under each of the
    given scenarios (NaN where p5_04 has no such row, e.g. tilt costs for the Kalshi contracts)."""
    s = table("p5_04_scenarios")
    keys = ["strategy", "case", "arm"]
    out = s[s.scenario == "base"].set_index(keys)[[metric]].rename(columns={metric: "base"})
    for sc in scenarios:
        out[sc] = s[s.scenario == sc].set_index(keys)[metric]
    out = out.reset_index()
    out["label"] = (out.strategy.map(DIAL_SHORT) + ", " + out.case.map(CASE_SHORT) + ", "
                    + out.arm.map({"main": "main arm", "FSBI": "FSBI arm"}))
    return out


# ---------------------------------------------------------------- numbers quoted in the takeaways

def takeaway_numbers():
    """Every number the 'what this shows' notes and the recommendations quote, each read from a committed table,
    so the text can't drift from the tables. tests/check_dashboard_panels.py checks them against the sources."""
    h = headline_counts()
    comp = comparison()
    scored = comp[comp.scored]
    both = scored[(scored.cum_return_pct > 0) & (scored.cum_return_pct > scored.benchmark_cum_return_pct)]
    dial = table("p5_03_skill_dial")
    sc = table("p5_04_scenarios")

    def dial_at(strategy, case, arm, lam):
        d = dial[(dial.strategy == strategy) & (dial.case == case) & (dial.arm == arm) & (dial["lambda"] == lam)]
        return float(d.return_pct.iloc[0])

    def scen(strategy, case, arm, scenario):
        d = sc[(sc.strategy == strategy) & (sc.case == case) & (sc.arm == arm) & (sc.scenario == scenario)]
        return float(d.cum_return_pct.iloc[0])

    S1, S3 = "S1 core PCE contracts vs Kalshi", "S3 sector tilt"
    OPT, PES = SCENARIO_GROUPS["PCE forecast accuracy"]
    head = table("00_headline")
    ref = table("p3_07_reference_models")

    def holdout(target, model):
        d = ref[(ref.date == "day19") & (ref.target == target) & (ref.model == model)].iloc[0]
        return float(d.RMSE_holdout), float(d.DM_p_vs_mean)

    lasso = "Lasso | AR+public | exclude"
    sp_lasso, sp_p = holdout("PCE spending MoM", lasso)
    sp_mean, _ = holdout("PCE spending MoM", "mean | - | exclude")
    pi_lasso, pi_p = holdout("PCEPI MoM", lasso)
    pi_mean, _ = holdout("PCEPI MoM", "mean | - | exclude")
    lk = table("p3_09_lasso_selected")
    kept_fsbi = lk[lk.FSBI_columns_kept != "none"]
    mc = table("p5_02_monte_carlo")
    mc_main = mc[(mc.arm == "main") & (mc.simulation == "PCE forecast uncertainty")].p_loss
    pc = table("07_partial_correlations")
    pc_full = pc[pc.controls == "AR + public"]

    def p01(family, case, arm):
        return scored[(scored.family == family) & (scored.row == case) & (scored.arm == arm)].iloc[0]

    sv = table("pb_01_services")
    sv = sv[(sv.date == "day19") & (sv.pandemic == "exclude") & (sv.window == "Jul 2023+")].iloc[0]
    return {
        **h,
        "rows_both": int(len(both)),
        "min_holm_p": float(scored.p_excess_holm.min()),
        "significant_worse": int((head.iloc[:, -2] < 0.10).sum()),
        "spending_lasso_rmse": sp_lasso, "spending_mean_rmse": sp_mean, "spending_dm_p": sp_p,
        "pcepi_lasso_rmse": pi_lasso, "pcepi_mean_rmse": pi_mean, "pcepi_dm_p": pi_p,
        "lasso_cases": int(len(lk)), "lasso_cases_with_fsbi": int(len(kept_fsbi)),
        "lasso_cases_empty": int((lk.n_kept == 0).sum()),
        "partial_max_abs": float(pc_full.r.abs().max()), "partial_n": int(len(pc_full)),
        "partial_excl_zero": int(((pc_full.lo90 > 0) | (pc_full.hi90 < 0)).sum()),
        "tilt_fsbi": dial_at(S3, "XLY-XLP", "FSBI", 1.0), "tilt_fsbi_perfect": dial_at(S3, "XLY-XLP", "FSBI", 0.0),
        "tilt_fsbi_double": dial_at(S3, "XLY-XLP", "FSBI", 2.0),
        "d5_main_base": scen(S1, "day5", "main", "base"), "d5_main_opt": scen(S1, "day5", "main", OPT),
        "d5_main_pes": scen(S1, "day5", "main", PES),
        "d5_fsbi_base": scen(S1, "day5", "FSBI", "base"), "d5_fsbi_opt": scen(S1, "day5", "FSBI", OPT),
        "d19_main_base": scen(S1, "day19", "main", "base"), "d19_main_opt": scen(S1, "day19", "main", OPT),
        "d19_perfect": dial_at(S1, "day19", "main", 0.0),
        "mc_main_ploss_lo": float(mc_main.min()) * 100, "mc_main_ploss_hi": float(mc_main.max()) * 100,
        "d5_fsbi_p": float(p01(S1, "day5", "FSBI").p_excess),
        "tilt_xly_holm_p": float(p01(S3 + " (monthly)", "XLY-XLP", "FSBI").p_excess_holm),
        "services_base_rmse": float(sv.RMSE_base), "services_fsbi_rmse": float(sv.RMSE_fsbi),
    }


# ---------------------------------------------------------------- plain-language labels and the two strategy sets

# Fiserv asked on Oct 13 for two sets of strategies: one that uses FSBI in the window BEFORE CPI is published (FSBI
# comes out on the 1st, CPI around the 10th to 13th), and one AFTER CPI. Tracks B and C come from the Oct 28 reset
# and fit neither window, so they are a third group.
SETS = ["Before CPI: FSBI's early window", "After CPI is published", "Other ideas tested (Oct 28 reset)"]
SET_NOTES = {
    SETS[0]: "Trades placed in the days after FSBI comes out (the 1st) and before CPI (around the 10th to 13th).",
    SETS[1]: "Trades placed after CPI is out, when the market already knows it.",
    SETS[2]: "Two further ideas from the Oct 28 strategy reset that don't depend on the CPI window.",
}


def strategy_set(family, row):
    """Which of the three groups a p5_01 row belongs to."""
    if family.startswith("S1"):
        return SETS[0] if row == "day5" else SETS[1]
    if family.startswith(("S4C", "S5")):
        return SETS[0]
    if family.startswith("S3"):
        return SETS[1]
    return SETS[2]


def strategy_name(family, row):
    """A plain name for one strategy and case in p5_01."""
    names = {
        ("S1", "day19"): "Core PCE contracts on Kalshi, after CPI (day 19)",
        ("S1", "day5"): "Core PCE contracts on Kalshi, before CPI (day 5)",
        ("S4C", "CPI MoM"): "CPI contracts on Kalshi (day 5)",
        ("S4C", "Core CPI MoM"): "Core CPI contracts on Kalshi (day 5)",
        ("S3", "XLY-XLP"): "Sector tilt: consumer discretionary vs staples (XLY − XLP)",
        ("S3", "XRT-XLP"): "Sector tilt: retail vs staples (XRT − XLP)",
        ("S5", "retail: XRT-SPY"): "Sector pair: retail vs market (XRT − SPY)",
        ("S5", "total: XLY-XLP"): "Sector pair: consumer discretionary vs staples (XLY − XLP)",
        ("S5", "construction: XHB-SPY"): "Sector pair: homebuilders vs market (XHB − SPY)",
        ("S5", "construction: ITB-SPY"): "Sector pair: homebuilders vs market (ITB − SPY, robustness check)",
    }
    key = family.split()[0]
    if family.startswith("Track C"):
        return "Selling long-shot contracts on Kalshi"
    if family.startswith("Track B"):
        return "Earnings trade on FSBI sub-sector trends"
    return names.get((key, row), f"{family}, {row}")


def arm_name(family, arm):
    """A plain name for a signal arm. Under the fixed rule the core PCE contracts' main arm is the training mean."""
    if arm == "FSBI" or arm.startswith("FSBI signal"):
        return "with FSBI"
    if arm.startswith("rule-based"):
        return "rule-based, no forecast"
    if arm == "public Lasso":
        return "public data only (same as main)"
    if arm == "main":
        return "average-based forecast" if family.startswith("S1") else "public data only"
    return arm


BENCHMARK_NAMES = {"training-mean arm": "average-based forecast", "always long, same pair": "always long, same pair",
                   "do nothing": "doing nothing",
                   "always long vs SPY, same announcements": "always long, same announcements"}


def plain_comparison():
    """p5_01's scored rows with the set, plain names and plain verdicts added. The 'public data only (same as main)'
    rows are kept (they're in the multiple-test family) and flagged with `duplicate` so charts can leave them out."""
    c = comparison()
    c = c[c.scored].copy()
    c["set"] = [strategy_set(f, r) for f, r in zip(c.family, c.row)]
    c["strategy"] = [strategy_name(f, r) for f, r in zip(c.family, c.row)]
    c["arm_plain"] = [arm_name(f, a) for f, a in zip(c.family, c.arm)]
    c["benchmark_plain"] = c.benchmark.map(BENCHMARK_NAMES).fillna(c.benchmark)
    c["significant"] = np.where(c.p_excess_holm < 0.10, "Yes", "No") + c.p_excess_holm.map(" (p = {:.2f})".format)
    c["window"] = c.set.map({SETS[0]: "Before CPI", SETS[1]: "After CPI", SETS[2]: "Other"})
    c["makes_money"] = np.where(c.cum_return_pct > 0, "Yes", "No")
    c["beats_benchmark"] = np.where(c.cum_return_pct > c.benchmark_cum_return_pct, "Yes", "No")
    c["own_criteria"] = c.strict_verdict.str.extract(r"(\d/\d|all 5)", expand=False).fillna("")
    c["own_criteria"] = np.where(c.strict_verdict.str.startswith("EDGE"), "Passes (5 of 5)",
                                 "Fails (" + c.own_criteria.str.replace("/", " of ") + ")")
    c["duplicate"] = c.arm == "public Lasso"
    c["order"] = c.set.map({s: i for i, s in enumerate(SETS)})
    return c.sort_values("order", kind="stable")


TARGET_PLAIN = {"PCE spending MoM": "PCE spending", "PCEPI MoM": "PCE prices", "Core PCEPI MoM": "Core PCE prices",
                "CPI MoM": "CPI", "Core CPI MoM": "Core CPI"}
DATE_PLAIN = {"day19": "after CPI (day 19)", "day5": "before CPI (day 5)"}


def case_name(case):
    """'day19 PCE spending MoM' -> 'PCE spending, after CPI (day 19)'."""
    date, target = case.split(" ", 1)
    return f"{TARGET_PLAIN.get(target, target)}, {DATE_PLAIN.get(date, date)}"


DIAL_NAMES = {("S1 core PCE contracts vs Kalshi", "day19"): "Core PCE contracts on Kalshi, after CPI (day 19)",
              ("S1 core PCE contracts vs Kalshi", "day5"): "Core PCE contracts on Kalshi, before CPI (day 5)",
              ("S3 sector tilt", "XLY-XLP"): "Sector tilt, consumer discretionary vs staples (XLY − XLP)",
              ("S3 sector tilt", "XRT-XLP"): "Sector tilt, retail vs staples (XRT − XLP)"}


def fresh_trade(trade, side):
    """'NO >0.2% at 0.32' -> 'Bet no on above 0.2%, at 32¢'; sector sides -> 'long' / 'short'."""
    import re
    if isinstance(trade, str):
        m = re.match(r"(YES|NO) >([\d.]+)% at ([\d.]+)", trade)
        if m:
            return f"Bet {m.group(1).lower()} on above {m.group(2)}%, at {round(float(m.group(3)) * 100)}¢"
        return trade
    return {1.0: "long the pair", -1.0: "short the pair"}.get(side, "")


def measure_name(m):
    """Table 06/07 FSBI measure -> plain words, e.g. 'sales MoM SA' -> 'sales, monthly change (seasonally adjusted)'."""
    what = "transactions" if m.startswith("txn") else "sales"
    span = "monthly" if "MoM" in m else "yearly"
    adj = " (seasonally adjusted)" if m.endswith(" SA") else " (not seasonally adjusted)"
    return f"{what}, {span} change{adj}"


def target_growth_name(t):
    """'PCE spending MoM' -> 'PCE spending, monthly change'; 'Core PCEPI YoY' -> 'Core PCE prices, yearly change'."""
    base, form = t.rsplit(" ", 1)
    base = TARGET_PLAIN.get(base + " MoM", base)
    return f"{base}, {'monthly' if form == 'MoM' else 'yearly'} change"
