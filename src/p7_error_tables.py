"""
Phase 7: forecast and trade error tables, as Fiserv asked on Dec 3 (Amit: "forecast prediction errors (CPI, PCE) ...
across various methods that were tested", format "ARIMA, 3.5 (Forecast), 3.2 (Actual), 9.375% (MAPE)"; and error
tables on trade prediction if we have them).

Nothing is re-fitted. Every number comes from committed tables:
    reports/tables/p3_predictions.csv, p3_cpi_predictions.csv   every walk-forward forecast and its first-release actual
    reports/tables/p4_01_trades.csv, p4b_05_trades.csv          every Kalshi contract trade
    reports/tables/p4_02_summary.csv, p4b_06_summary.csv        our forecast error against Kalshi's implied forecast
    reports/tables/p5_01_comparison.csv                         every scored strategy

Why MAPE is computed on the year-over-year rate. Our models forecast the monthly change (about 0.2%), and actual
monthly changes are sometimes 0.0% or negative, so MAPE on the monthly change divides by numbers near zero and is
meaningless. Each monthly forecast is turned into a year-over-year forecast with the eleven months already published:
    YoY forecast(t) = L(t-1) / L(t-12) x (1 + forecast(t)) - 1,  YoY actual(t) = same with the actual monthly change,
where L is the series level (streamlit_app/fsbi_data/monthly_national.csv, a copy of data/interim/monthly_national.csv).
The base L(t-1)/L(t-12) is the same in both, so the YoY error equals the monthly error scaled by the base, and the
model ranking doesn't change. Months whose base touches Oct 2025 (no CPI release in the shutdown) are dropped, never
filled. MAE and RMSE are also given on the monthly change, as in every earlier phase.

Rows: first release, pandemic months excluded in training, test months Jul 2023 on. "Without FSBI" = the model on
its own history plus the official data out by the forecast date; "with FSBI" adds the FSBI core (sales and
transactions growth). Naive (same as last month) and the training average have no FSBI version. Every model in a
group is scored on the same months.

    python src/p7_error_tables.py      # writes reports/tables/p7_01 ... p7_03
"""
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "reports" / "tables"
LEVELS = ROOT / "data" / "interim" / "monthly_national.csv"
if not LEVELS.exists():
    LEVELS = ROOT / "streamlit_app" / "fsbi_data" / "monthly_national.csv"

TARGETS = {  # base column: (plain name, file)
    "cpiaucsl": ("CPI (headline)", "p3_cpi_predictions"),
    "cpilfesl": ("Core CPI", "p3_cpi_predictions"),
    "pcepilfe": ("Core PCE prices", "p3_predictions"),
    "pcepi": ("PCE prices", "p3_predictions"),
    "pce": ("PCE spending", "p3_predictions"),
}
DATES = {"day5": "Before CPI (day 5)", "day19": "After CPI (day 19)"}
MODELS = {  # model: plain name
    "naive": "Naive (same as last month)", "mean": "Historical average", "OLS": "Linear regression (OLS)",
    "Ridge": "Ridge regression", "Lasso": "Lasso regression", "SARIMAX": "ARIMA (SARIMAX)", "Prophet": "Prophet",
    "RandomForest": "Random forest", "GradientBoosting": "Gradient boosting", "XGBoost": "XGBoost",
}
SETS = {"-": "n/a", "AR+public": "Without FSBI", "AR+public+FSBI": "With FSBI"}


def yoy_base():
    lv = pd.read_csv(LEVELS, parse_dates=["date"]).set_index("date").sort_index()
    out = {}
    for col in TARGETS:
        s = lv[col]
        out[col] = (s.shift(1) / s.shift(12))           # L(t-1) / L(t-12), NaN wherever Oct 2025 is an endpoint
    return pd.DataFrame(out)


def forecast_rows():
    base = yoy_base()
    frames = []
    for col, (name, file) in TARGETS.items():
        p = pd.read_csv(TABLES / f"{file}.csv", parse_dates=["t"])
        p = p[(p.base == col) & (p.vintage == "first") & (p.variant == "exclude")
              & p.model.isin(MODELS) & p.set.isin(SETS)]
        p = p[(p.set == "-") | ~p.model.isin(["naive", "mean"])]
        p["target"] = name
        p["b"] = p.t.map(base[col])
        frames.append(p)
    d = pd.concat(frames, ignore_index=True)
    d["fc_yoy"] = (d.b * (1 + d.pred / 100) - 1) * 100
    d["act_yoy"] = (d.b * (1 + d.y / 100) - 1) * 100
    d["ape"] = (d.fc_yoy - d.act_yoy).abs() / d.act_yoy.abs() * 100
    d["err_mom"] = d.pred - d.y
    d["row"] = d.model + "|" + d.set
    # like-for-like: within each target and date, keep months every row covers and that have a YoY base
    keep = []
    for (tg, dt), g in d.groupby(["target", "date"]):
        g = g[g.b.notna()]
        n_rows = g.row.nunique()
        months = g.groupby("t").row.nunique()
        keep.append(g[g.t.isin(months[months == n_rows].index)])
    return pd.concat(keep, ignore_index=True)


def summary(d):
    rows = []
    order_t = list(dict.fromkeys(v[0] for v in TARGETS.values()))
    for (tg, dt, model, st), g in d.groupby(["target", "date", "model", "set"]):
        rows.append({
            "Target": tg, "Forecast date": DATES[dt], "Method": MODELS[model], "FSBI": SETS[st],
            "Months": g.t.nunique(), "First month": g.t.min().strftime("%b %Y"), "Last month": g.t.max().strftime("%b %Y"),
            "Average forecast, YoY %": g.fc_yoy.mean(), "Average actual, YoY %": g.act_yoy.mean(),
            "MAPE, YoY %": g.ape.mean(),
            "MAE, monthly change (pp)": g.err_mom.abs().mean(),
            "RMSE, monthly change (pp)": float(np.sqrt((g.err_mom ** 2).mean())),
            "_t": order_t.index(tg), "_d": list(DATES).index(dt), "_m": list(MODELS).index(model),
            "_s": list(SETS).index(st),
        })
    s = pd.DataFrame(rows).sort_values(["_t", "_d", "_m", "_s"])
    s["Best in group (lowest MAPE)"] = ""
    for _, g in s.groupby(["Target", "Forecast date"]):
        s.loc[g["MAPE, YoY %"].idxmin(), "Best in group (lowest MAPE)"] = "yes"
    return s.drop(columns=["_t", "_d", "_m", "_s"]).reset_index(drop=True)


def monthly(d):
    m = d.assign(Target=d.target, **{
        "Forecast date": d.date.map(DATES), "Method": d.model.map(MODELS), "FSBI": d.set.map(SETS),
        "Month": d.t.dt.strftime("%Y-%m"), "YoY base L(t-1)/L(t-12)": d.b,
        "Forecast, monthly change %": d.pred, "Actual, monthly change %": d.y,
        "Forecast, YoY %": d.fc_yoy, "Actual, YoY %": d.act_yoy, "Absolute % error (YoY)": d.ape})
    cols = ["Target", "Forecast date", "Method", "FSBI", "Month", "YoY base L(t-1)/L(t-12)", "Forecast, monthly change %",
            "Actual, monthly change %", "Forecast, YoY %", "Actual, YoY %", "Absolute % error (YoY)"]
    order = {v[0]: i for i, v in enumerate(TARGETS.values())}
    m["_o"] = m.Target.map(order)
    return m.sort_values(["_o", "date", "model", "set", "t"])[cols].reset_index(drop=True)


ARM = {"main": "Without FSBI", "FSBI": "With FSBI", "mean": "Historical average (benchmark)"}


def trade_rows():
    """Contract trades: how good were the probabilities behind each trade, against Kalshi's own prices?"""
    t = pd.read_csv(TABLES / "p4_01_trades.csv")
    t = t[t.market == "kalshi"].assign(strategy=lambda x: "Core PCE contracts on Kalshi, " + x.date.map(
        {"day5": "before CPI (day 5)", "day19": "after CPI (day 19)"}))
    b = pd.read_csv(TABLES / "p4b_05_trades.csv")
    b = b[b.market == "kalshi"].assign(strategy=lambda x: x.target.map(
        {"CPI MoM": "CPI contracts on Kalshi, before CPI (day 5)",
         "Core CPI MoM": "Core CPI contracts on Kalshi, before CPI (day 5)"}))
    k = pd.concat([t, b], ignore_index=True)
    k["mkt_prob"] = np.where(k.side == "YES", k.market_fair_yes, 1 - k.market_fair_yes)
    s1 = pd.read_csv(TABLES / "p4_02_summary.csv")
    s1 = s1[s1.market == "kalshi"].assign(strategy=lambda x: "Core PCE contracts on Kalshi, " + x.date.map(
        {"day5": "before CPI (day 5)", "day19": "after CPI (day 19)"}))
    s4 = pd.read_csv(TABLES / "p4b_06_summary.csv")
    s4 = s4[s4.market == "kalshi"].assign(strategy=lambda x: x.target.map(
        {"CPI MoM": "CPI contracts on Kalshi, before CPI (day 5)",
         "Core CPI MoM": "Core CPI contracts on Kalshi, before CPI (day 5)"}))
    rmse = pd.concat([s1, s4])[["strategy", "arm", "arm_rmse", "market_rmse", "return_pct"]]
    # core PCE: the "without FSBI" forecast is the historical average itself, so its benchmark row is a duplicate
    pce_mean = k.strategy.str.startswith("Core PCE") & k.model.astype(str).str.startswith("mean")
    k.loc[pce_mean & (k.arm == "main"), "arm"] = "main_mean"
    k = k[~(pce_mean & (k.arm == "mean"))]
    rmse.loc[rmse.strategy.str.startswith("Core PCE") & (rmse.arm == "main"), "arm"] = "main_mean"
    ARM["main_mean"] = "Without FSBI (= historical average, the benchmark)"
    order = {"FSBI": 0, "main": 1, "main_mean": 1, "mean": 2}
    k = k.assign(_o=k.arm.map(order)).sort_values(["strategy", "_o"])
    rows = []
    for (st, arm), g in k.groupby(["strategy", "arm"], sort=False):
        r = rmse[(rmse.strategy == st) & (rmse.arm == arm)]
        rows.append({
            "Strategy": st, "Forecast used": ARM.get(arm, arm), "Trades": len(g),
            "Win rate %": g.won.mean() * 100,
            "Our average predicted chance of winning %": g.model_prob.mean() * 100,
            "Kalshi's average implied chance %": g.mkt_prob.mean() * 100,
            "Brier score, ours (lower is better)": ((g.model_prob - g.won) ** 2).mean(),
            "Brier score, Kalshi's prices": ((g.mkt_prob - g.won) ** 2).mean(),
            "Our forecast RMSE (pp)": r.arm_rmse.iloc[0] if len(r) else np.nan,
            "Kalshi implied forecast RMSE (pp)": r.market_rmse.iloc[0] if len(r) else np.nan,
            "Return after fees %": r.return_pct.iloc[0] if len(r) else np.nan,
        })
    return pd.DataFrame(rows)


STRATEGY_NAMES = {
    "S1 core PCE contracts vs Kalshi|day19": "Core PCE contracts on Kalshi, after CPI (day 19)",
    "S1 core PCE contracts vs Kalshi|day5": "Core PCE contracts on Kalshi, before CPI (day 5)",
    "S4C CPI contracts vs Kalshi (day 5)|CPI MoM": "CPI contracts on Kalshi, before CPI (day 5)",
    "S4C CPI contracts vs Kalshi (day 5)|Core CPI MoM": "Core CPI contracts on Kalshi, before CPI (day 5)",
    "S3 sector tilt (monthly)|XLY-XLP": "Sector tilt, consumer discretionary vs staples (XLY-XLP), after CPI",
    "S3 sector tilt (monthly)|XRT-XLP": "Sector tilt, retail vs staples (XRT-XLP), after CPI",
    "S5 FSBI sector pairs before CPI|retail: XRT-SPY": "Sector pair, retail vs market (XRT-SPY), before CPI",
    "S5 FSBI sector pairs before CPI|total: XLY-XLP": "Sector pair, discretionary vs staples (XLY-XLP), before CPI",
    "S5 FSBI sector pairs before CPI|construction: XHB-SPY": "Sector pair, homebuilders vs market (XHB-SPY), before CPI",
    "S5 FSBI sector pairs before CPI|construction: ITB-SPY": "Sector pair, homebuilders vs market (ITB-SPY, robustness)",
    "Track C: sell Kalshi longshots|all series, primary snapshot": "Selling long-shot contracts on Kalshi (rule, no forecast)",
    "Track B: earnings trade|primary (Jul 2022 on)": "Earnings trade on FSBI sub-sector trends",
}
BENCH = {"training-mean arm": "Same trade, historical-average forecast"}


def strategy_rows():
    p = pd.read_csv(TABLES / "p5_01_comparison.csv")
    p = p[p.scored.astype(str).str.lower().isin(["true", "1"]) & (p.arm != "public Lasso")]
    arm = p.arm.map(lambda a: ARM.get(a, "With FSBI" if a.startswith("FSBI") else a))
    arm = arm.where(~(p.family.str.startswith("S1") & (p.arm == "main")), "Without FSBI (= historical average)")
    return pd.DataFrame({
        "Strategy": (p.family + "|" + p.row).map(STRATEGY_NAMES),
        "Forecast used": arm, "Periods": p.periods, "Win rate %": p.win_rate * 100,
        "Return after costs %": p.cum_return_pct, "Benchmark": p.benchmark.replace(BENCH).map(lambda s: s[:1].upper() + s[1:] if isinstance(s, str) else s),
        "Benchmark return %": p.benchmark_cum_return_pct, "Max drawdown %": p.max_drawdown_pct,
        "Sharpe ratio": p.sharpe,
        "Beats benchmark by more than luck": np.where(p.brief_verdict.str.startswith("pass"), "yes", "no"),
    }).reset_index(drop=True)


def main():
    d = forecast_rows()
    s, m, tr, sr = summary(d), monthly(d), trade_rows(), strategy_rows()
    s.round(4).to_csv(TABLES / "p7_01_forecast_errors.csv", index=False)
    m.round({"YoY base L(t-1)/L(t-12)": 8}).round(6).to_csv(TABLES / "p7_02_forecast_errors_monthly.csv", index=False)
    tr.round(4).to_csv(TABLES / "p7_03_trade_errors.csv", index=False)
    sr.round(4).to_csv(TABLES / "p7_04_strategy_results.csv", index=False)
    print(f"p7_01: {len(s)} rows, p7_02: {len(m)} rows, p7_03: {len(tr)} rows, p7_04: {len(sr)} rows")


if __name__ == "__main__":
    main()
