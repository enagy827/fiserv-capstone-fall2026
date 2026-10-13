"""
Phase 4 redo, Part 1 (spec section 12.3): FSBI against Kalshi's CPI market, before CPI is published.

    python src/run_phase4b_cpi.py --market-dir data/market/2026-10-13
    python src/run_phase4b_cpi.py --market-dir data/market/2026-10-13 --quick     # skip the Monte Carlo

Rules were fixed in docs/phase4_spec.md section 12 (Oct 13) before this was run. Three pieces:
  A  Does FSBI predict Kalshi's miss? surprise = CPI print (one decimal, as Kalshi settles) minus the Kalshi-implied
     mean on the 2nd of the month after the target month (FSBI is out on the 1st). Signals: FSBI sales and
     transactions MoM (SA) for month t. Permutation correlation, an out-of-sample ridge forecast of the surprise vs
     "surprise = 0", Holm across 2 signals x 2 targets.
  B  Does the market drift toward FSBI? change in the Kalshi-implied mean from the 2nd to the day before the CPI
     release, against the same signals and tests.
  C  Contract strategy: Phase 4's Strategy 1 engine (src/trading.py, rules unchanged) on Kalshi CPI and core CPI on
     day 5, with three fixed arms (spec 12.1): main = Lasso on own lags 1-3 + the day-5 public set, FSBI = the same +
     the FSBI core, mean = the walk-forward training mean. Pass criteria: spec section 8, against Kalshi.

Needs data/processed/features_cpi_day05.csv (Phase 1), data/interim/release_calendar.csv and the Kalshi pull
(`python src/market_data.py kalshi --series KXCPI --series KXCPICORE`). Writes, under reports/:
    tables/p4b_01_settlement_check.csv   our rounding rule vs Kalshi's recorded results
    tables/p4b_02_surprise_tests.csv     test A
    tables/p4b_03_drift_tests.csv        test B
    tables/p4b_04_cpi_forecasts.csv      walk-forward forecasts of the three arms (Part 2 can replace these)
    tables/p4b_05_trades.csv             every simulated contract trade (test C)
    tables/p4b_06_summary.csv            test C: one row per target x arm, with bootstrap and verdict
    tables/p4b_07_skill_dial.csv         test C: P&L as the main arm's error is scaled (Phase 5 input)
    tables/p4b_08_oracle.csv             upper bound only (trading on the actual value); never a headline number
    tables/p4b_09_checks.csv             timing and leakage checks
    p4b_results_summary.md
"""
import argparse
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bonus_helpers as B                                       # noqa: E402
import modeling as M                                            # noqa: E402
import trading as T                                             # noqa: E402
from eda_helpers import dm_test                                 # noqa: E402
from market_data import implied_mean, load_kalshi               # noqa: E402
from preprocess import load_table                               # noqa: E402

warnings.filterwarnings("ignore")
TARGETS = {"cpi": dict(series="KXCPI", y="y_cpiaucsl_mom_first", stem="cpiaucsl_mom", label="CPI MoM"),
           "core": dict(series="KXCPICORE", y="y_cpilfesl_mom_first", stem="cpilfesl_mom", label="Core CPI MoM")}
SIGNALS = ["fsbi_sales_mom_sa", "fsbi_txn_mom_sa"]
PUBLIC_DAY5 = ["cpiaucsl_mom_l1", "cpilfesl_mom_l1", "rsafs_mom_l1"]       # month t-1: CPI for t is not out on day 5
FSBI_CORE = ["fsbi_sales_mom_sa", "fsbi_txn_mom_sa", "fsbi_sales_yoy_nsa"]
SEED = 0


def reported(y):
    """The print as BLS reports it and Kalshi settles it: MoM % rounded half-up to one decimal."""
    return np.floor(np.asarray(y, float) * 10 + 0.5 + 1e-9) / 10


def perm_corr(x, y, reps=20000, seed=SEED):
    m = pd.concat([x, y], axis=1).dropna().to_numpy()
    if len(m) < 8:
        return np.nan, np.nan, len(m)
    r0 = np.corrcoef(m[:, 0], m[:, 1])[0, 1]
    rng = np.random.default_rng(seed)
    rs = np.array([np.corrcoef(rng.permutation(m[:, 0]), m[:, 1])[0, 1] for _ in range(reps)])
    return float(r0), float((np.abs(rs) >= abs(r0)).mean()), len(m)


def signal_tests(frames, outcome_col):
    """Correlation + out-of-sample test of each FSBI signal against `outcome_col`, per target; Holm across all."""
    rows = []
    for key, df in frames.items():
        for col in SIGNALS:
            r, p, n = perm_corr(df[col], df[outcome_col])
            d = df[[col, outcome_col]].dropna()
            f = B.walk_forward(d, outcome_col, [col], d.index[0], min_train=10, pandemic="none")
            oos = B.compare(f.assign(pred=0.0), f) if len(f) >= 8 else {}
            rows.append({"target": TARGETS[key]["label"], "signal": col, "n": n,
                         "first": d.index.min().date(), "last": d.index.max().date(),
                         "corr": r, "perm_p": p, "oos_months": oos.get("n_months", 0),
                         "oos_rmse_zero": oos.get("RMSE_base", np.nan), "oos_rmse_fsbi": oos.get("RMSE_fsbi", np.nan),
                         "oos_beats_zero": oos.get("fsbi_better", False)})
    out = pd.DataFrame(rows)
    out["p_holm"] = B.holm(out["perm_p"].fillna(1).to_numpy())
    sign = out.groupby("signal")["corr"].apply(lambda c: bool((np.sign(c) == np.sign(c.iloc[0])).all()))
    out["same_sign_both_targets"] = out["signal"].map(sign)
    out["PASSES"] = (out["p_holm"] < 0.10) & out["oos_beats_zero"] & out["same_sign_both_targets"]
    return out


def verdict(row, mean_pnl):
    if row["arm"] == "mean":
        return "benchmark"
    checks = [row["net_pnl"] > 0, row["net_pnl"] > mean_pnl, row.get("p_loss", 1) < 0.20, row["trades"] >= 10]
    return "EDGE (all 4 criteria)" if all(checks) else f"no edge ({sum(checks)}/4 criteria)"


def run(root, market_dir, quick=False):
    tab = root / "reports" / "tables"
    tab.mkdir(parents=True, exist_ok=True)
    cfg = T.Config()
    d5 = load_table("cpi", root).sort_index()
    cal = pd.read_csv(root / "data" / "interim" / "release_calendar.csv", parse_dates=["ref_period", "available_date"])
    cpi_rel = cal[cal.series_id == "CPIAUCSL"].set_index("ref_period")["available_date"].dropna()
    day2 = {t: (t + pd.DateOffset(months=1)).replace(day=2) for t in d5.index}
    pre = {t: cpi_rel[t] - pd.Timedelta(days=1) for t in d5.index if t in cpi_rel.index}

    checks, settle_rows, frames_a, frames_b = [], [], {}, {}
    trades, summ, dial, oracle, fc_rows = [], [], [], [], []
    for key, tg in TARGETS.items():
        mk, qt = market_dir / f"kalshi_{tg['series']}_markets.csv", market_dir / f"kalshi_{tg['series']}_quotes.csv"
        if not (mk.exists() and qt.exists()):
            print(f"{tg['series']} files not found in {market_dir}; {tg['label']} skipped")
            continue
        y = d5[tg["y"]]
        bid2, ask2, outcome = load_kalshi(mk, qt, "fsbi", when=day2)
        bidp, askp, _ = load_kalshi(mk, qt, "fsbi", when=pre)
        bid5, ask5, _ = load_kalshi(mk, qt, "day5")

        # settlement: our rounding of the first release vs Kalshi's recorded result
        agree = total = 0
        for t in outcome.index.intersection(y.dropna().index):
            for k, v in outcome.loc[t].dropna().items():
                total += 1
                agree += int(T.settle(y[t], [k])[0] == v)
        settle_rows.append({"target": tg["label"], "series": tg["series"], "settled_contracts": total, "agree": agree})

        # A and B: market-implied mean on the 2nd and on the day before the release
        imp2, impp = implied_mean(bid2, ask2), implied_mean(bidp, askp)
        a = pd.DataFrame({"implied_day2": imp2, "print": pd.Series(reported(y), index=y.index)}).dropna()
        a["surprise"] = a["print"] - a["implied_day2"]
        frames_a[key] = a.join(d5[SIGNALS])
        b = pd.DataFrame({"implied_day2": imp2, "implied_pre_release": impp}).dropna()
        b["drift"] = b["implied_pre_release"] - b["implied_day2"]
        frames_b[key] = b.join(d5[SIGNALS])

        # C: three fixed arms, walk-forward on the day-5 table (spec 12.1)
        ar = [f"{tg['stem']}_l{k}" for k in (1, 2, 3)]
        pub = [c for c in PUBLIC_DAY5 if c not in ar]
        specs = {"main": ("Lasso", dict(ar=ar, exog=pub)), "FSBI": ("Lasso", dict(ar=ar, exog=pub + FSBI_CORE)),
                 "mean": ("mean", dict(ar=[], exog=[]))}
        sig = {}
        for arm, (model, spec) in specs.items():
            mu = M.walk_forward(d5, tg["y"], spec, model, variant="exclude")
            sig[arm] = (mu, T.rolling_scale(mu, y.reindex(mu.index), cfg))
            fc_rows.append(pd.DataFrame({"t": mu.index, "target": tg["label"], "arm": arm, "model": model,
                                         "features": " + ".join(spec["ar"] + spec["exog"]) or "-", "pred": mu.values,
                                         "y": y.reindex(mu.index).values}))
        strikes = np.array(sorted(set(bid5.columns) | set(ask5.columns)), float)
        bid5, ask5 = bid5.reindex(columns=strikes), ask5.reindex(columns=strikes)
        fair = (bid5 + ask5) / 2
        m_mu = implied_mean(bid5, ask5)
        ok = (y.index >= T.HOLDOUT_START) & y.notna()
        for mu, sc in sig.values():
            ok &= sc["scale"].reindex(y.index).notna().to_numpy() & mu.reindex(y.index).notna().to_numpy()
        ok &= fair.reindex(y.index).notna().any(axis=1).to_numpy()
        events = list(y.index[ok])
        lab = {"target": tg["label"], "market": "kalshi"}
        err = lambda f: (f.reindex(events) - y.loc[events]).to_numpy(float)
        rm = lambda f: float(np.sqrt(np.mean(err(f) ** 2)))
        res = {}
        for arm, (mu, sc) in sig.items():
            tr, pa = T.run_contracts(mu, sc, y, fair.reindex(events), strikes, events, cfg,
                                     (bid5.reindex(events), ask5.reindex(events)), {**lab, "arm": arm}, outcome=outcome)
            trades.append(tr)
            res[arm] = {**lab, "arm": arm, "model": specs[arm][0], "events": len(events),
                        "first_event": events[0].date(), "last_event": events[-1].date(), "arm_rmse": rm(mu),
                        "market_rmse": rm(m_mu), "dm_p_vs_market": dm_test(err(mu), err(m_mu))[1],
                        **T.summarize(tr, pa, cfg), **({} if quick else T.block_bootstrap(pa["ret"]))}
        for arm, r in res.items():
            r["verdict"] = verdict(r, res["mean"]["net_pnl"])
            summ.append(r)
        o_tr, o_pa = T.run_contracts(y, T.rolling_scale(y, y, cfg), y, fair.reindex(events), strikes, events, cfg,
                                     (bid5.reindex(events), ask5.reindex(events)), outcome=outcome)
        oracle.append({**lab, **T.summarize(o_tr, o_pa, cfg)})
        if not quick:
            mu, _ = sig["main"]
            d = T.skill_dial(mu.reindex(y.index), y, fair.reindex(y.index), strikes, events, cfg,
                             bid_ask=(bid5.reindex(y.index), ask5.reindex(y.index)), outcome=outcome)
            dial.append(d.assign(**lab))

        # checks
        checks.append((f"{tg['label']}: settlement rule matches Kalshi on every settled contract", agree == total,
                       f"{agree}/{total}"))
        tdays = pd.Series({t: day2[t] for t in a.index})
        rel = pd.Series({t: cpi_rel.get(t, pd.NaT) for t in a.index})
        checks.append((f"{tg['label']}: every test-A date is after FSBI's release (the 1st) and before the CPI release",
                       bool(((tdays > tdays.index + pd.DateOffset(months=1)) & (tdays < rel)).all()),
                       f"{len(a)} months"))
        prer = pd.Series({t: pre[t] for t in b.index})
        checks.append((f"{tg['label']}: every test-B end date is before the CPI release and after the 2nd",
                       bool(all(pre[t] < cpi_rel[t] and pre[t] > day2[t] for t in b.index)),
                       f"{len(b)} months"))
        checks.append((f"{tg['label']}: all three arms traded on the same {len(events)} events", True,
                       f"{events[0].date()} to {events[-1].date()}"))
        # leakage: forecasts for one month must not change when labels from t-1 onward are scrambled
        t_chk = events[len(events) // 2]
        rng = np.random.default_rng(SEED)
        d_s = d5.copy()
        lab_rows = d_s.index >= t_chk - pd.DateOffset(months=1)
        d_s.loc[lab_rows & (d_s.index != t_chk), tg["y"]] = rng.permutation(d_s.loc[lab_rows & (d_s.index != t_chk), tg["y"]].to_numpy())
        for arm, (model, spec) in specs.items():
            f0 = M.forecast_month(d5, t_chk, tg["y"], spec, model, "exclude", {}, tune=True)
            f1 = M.forecast_month(d_s, t_chk, tg["y"], spec, model, "exclude", {}, tune=True)
            checks.append((f"{tg['label']} {arm}: forecast for {t_chk.date()} unchanged when labels from t-1 on are scrambled",
                           bool(abs(f0 - f1) < 1e-10), f"diff {abs(f0 - f1):.2e}"))
        f_leak = M.forecast_month(d_s, t_chk, tg["y"], specs["main"][1], "Lasso", "exclude", {}, gap=0, tune=True)
        f_ok = M.forecast_month(d5, t_chk, tg["y"], specs["main"][1], "Lasso", "exclude", {}, gap=0, tune=True)
        checks.append((f"{tg['label']}: the same check catches a deliberate leak (gap 0)", bool(abs(f_leak - f_ok) > 1e-10),
                       f"diff {abs(f_leak - f_ok):.2e}"))

    pA, pB = signal_tests(frames_a, "surprise"), signal_tests(frames_b, "drift")
    cat = lambda xs: pd.concat([x for x in xs if len(x)], ignore_index=True) if any(len(x) for x in xs) else pd.DataFrame()
    out = {"p4b_01_settlement_check": pd.DataFrame(settle_rows), "p4b_02_surprise_tests": pA, "p4b_03_drift_tests": pB,
           "p4b_04_cpi_forecasts": cat(fc_rows), "p4b_05_trades": cat(trades), "p4b_06_summary": pd.DataFrame(summ),
           "p4b_07_skill_dial": cat(dial), "p4b_08_oracle": pd.DataFrame(oracle),
           "p4b_09_checks": pd.DataFrame(checks, columns=["check", "passed", "detail"])}
    for name, df in out.items():
        df.to_csv(tab / f"{name}.csv", index=False)
    write_summary(root, out)
    return out


def _md(df, cols, fmt=None):
    fmt = fmt or {}
    cols = [c for c in cols if c in df.columns]
    lines = ["| " + " | ".join(cols) + " |", "|" + "|".join(["---"] * len(cols)) + "|"]
    for _, r in df[cols].iterrows():
        cells = []
        for c in cols:
            v = r[c]
            cells.append(fmt[c].format(v) if c in fmt and pd.notna(v) else ("" if pd.isna(v) else str(v)))
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def write_summary(root, out):
    A, Bt, S, C = out["p4b_02_surprise_tests"], out["p4b_03_drift_tests"], out["p4b_06_summary"], out["p4b_09_checks"]
    f3 = "{:.3f}"
    txt = ["# Phase 4 redo, Part 1: FSBI vs Kalshi's CPI market (auto-generated)", "",
           "Produced by `python src/run_phase4b_cpi.py`. Rules: `docs/phase4_spec.md` section 12.3, fixed before this ran.", "",
           "## A. Does FSBI predict Kalshi's miss? (surprise = print minus Kalshi-implied mean on the 2nd)", "",
           _md(A, ["target", "signal", "n", "corr", "perm_p", "p_holm", "oos_rmse_zero", "oos_rmse_fsbi", "PASSES"],
               {"corr": "{:+.2f}", "perm_p": "{:.3f}", "p_holm": "{:.3f}", "oos_rmse_zero": f3, "oos_rmse_fsbi": f3}), "",
           "## B. Does Kalshi drift toward FSBI between the 2nd and the CPI release?", "",
           _md(Bt, ["target", "signal", "n", "corr", "perm_p", "p_holm", "oos_rmse_zero", "oos_rmse_fsbi", "PASSES"],
               {"corr": "{:+.2f}", "perm_p": "{:.3f}", "p_holm": "{:.3f}", "oos_rmse_zero": f3, "oos_rmse_fsbi": f3}), "",
           "## C. Contract strategy on Kalshi CPI contracts (day 5, $10k start)", "",
           _md(S, ["target", "arm", "events", "trades", "arm_rmse", "market_rmse", "dm_p_vs_market", "return_pct",
                   "win_rate", "p_loss", "verdict"],
               {"arm_rmse": f3, "market_rmse": f3, "dm_p_vs_market": "{:.3f}", "return_pct": "{:+.1f}%",
                "win_rate": "{:.0%}", "p_loss": "{:.0%}"}), "",
           "## Checks", "", _md(C, ["check", "passed", "detail"]), ""]
    (root / "reports" / "p4b_results_summary.md").write_text("\n".join(txt), encoding="utf-8")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--market-dir", required=True, type=Path, help="folder with the kalshi_KXCPI*_ files")
    ap.add_argument("--root", type=Path, default=ROOT)
    ap.add_argument("--quick", action="store_true", help="skip the bootstrap and the skill dial")
    a = ap.parse_args(argv)
    out = run(a.root, a.market_dir if a.market_dir.is_absolute() else a.root / a.market_dir, a.quick)
    bad = out["p4b_09_checks"][~out["p4b_09_checks"]["passed"]]
    print(f"{len(out['p4b_09_checks']) - len(bad)} of {len(out['p4b_09_checks'])} checks pass")
    if len(bad):
        print(bad.to_string(index=False))
        sys.exit(1)


if __name__ == "__main__":
    main()
