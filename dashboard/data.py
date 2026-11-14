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
