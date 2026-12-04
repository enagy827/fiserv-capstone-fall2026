"""
Phase 3 validation: automated checks that the modeling results obey the project rules (docs/phase4_spec.md section 9).

    python src/validate_phase3.py                 # after python src/run_phase3.py
    python src/validate_phase3.py --root /tmp/fake_root     # against the synthetic smoke-test root
    python src/validate_phase3.py --cpi                     # the CPI run (p3_cpi_* tables, Phase 4 redo Part 2)

Checks
  A. Feature sets contain no column flagged leakage_risk = high / use_in_baseline = no in feature_dictionary.csv.
  B. No look-ahead: a forecast for month t does not change when labels from t - gap onward and all rows after t are
     overwritten with junk (this also proves imputers, scalers and tuning were fitted on training rows only).
  C. The look-ahead test is not vacuous: overwriting a legitimate training label DOES change the forecast.
  D. Every model in a comparison is scored on the same months (equal n within each group).
  E. Output tables exist, have no duplicate or missing forecasts, and the Diebold-Mariano helper behaves.
  F. Continuity with Phase 2: benchmark RMSEs (mean, naive, ridge on AR+public) match reports/tables/08_benchmarks.csv
     (only when that file is present and the data are the real Phase 1 vintage).
  G. Final-model table follows its stated rule, and live forecasts are for months after the last published target.
Exits with status 1 if any check fails.
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import modeling as M                                           # noqa: E402
import run_phase3 as R                                         # noqa: E402
from eda_helpers import dm_test                                # noqa: E402
from preprocess import load_dictionary                         # noqa: E402

RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append((name, bool(ok), detail))
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  ({detail})" if detail else ""))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=str(ROOT))
    ap.add_argument("--cpi", action="store_true", help="check the CPI run (p3_cpi_* tables)")
    args = ap.parse_args(argv)
    R.configure(args.cpi)
    P = R.PREFIX
    root = Path(args.root)
    tab = root / "reports" / "tables"
    print("Phase 3 validation" + (" (CPI targets)" if args.cpi else ""))
    frames = R.build_frames(root)
    wide = {"day19": M.wide_pools("pce", root), "day5": M.wide_pools("cpi", root)}
    dic = load_dictionary(root)

    # ---- A. leakage flags
    print("A. leakage flags")
    bad = []
    for date, key in (("day19", "features_pce_day19"), ("day5", "features_cpi_day05")):
        flags = dic[dic.table == key].set_index("column")
        for base in R.BASES:
            for sname, s in M.feature_sets(frames[date], date, base, wide=wide[date]).items():
                for c in s["ar"] + s["exog"]:
                    if c in flags.index and (flags.at[c, "leakage_risk"] == "high" or flags.at[c, "use_in_baseline"] != "yes"):
                        bad.append((date, base, sname, c))
    check("no feature set uses a column flagged leakage_risk=high or use_in_baseline!=yes", not bad, f"{bad[:3]}")

    # ---- B, C. look-ahead
    print("B/C. look-ahead and fit-on-training-only")
    models = [m for m in M.available_models() if m in ("Ridge", "Lasso", "GradientBoosting", "SARIMAX", "Prophet")]
    t = pd.Timestamp("2024-03-01")
    for date, base in ((("day5", "cpiaucsl"), ("day5", "cpilfesl")) if args.cpi else (("day19", "pcepilfe"), ("day5", "pce"))):
        df = frames[date]
        tgt = M.target_col(base)
        spec = M.feature_sets(df, date, base)["AR+public+FSBI"]
        pos = int(df.index.get_loc(t))
        num = df.select_dtypes("number").columns
        for variant in ("exclude", "dummy"):
            for model in ["mean"] + models:
                f1 = M.forecast_month(df, t, tgt, spec, model, variant, {}, tune=True)
                d2 = df.copy()
                d2.iloc[pos - 1:, d2.columns.get_loc(tgt)] = 999.0                    # labels from t - gap on: unknown at t
                d2.loc[d2.index > t, num] = 999.0                                      # the whole future
                f2 = M.forecast_month(d2, t, tgt, spec, model, variant, {}, tune=True)
                check(f"{date} {M.LABEL[base]} | {model} | {variant}: forecast unchanged when the future is scrambled",
                      np.isfinite(f1) and np.isclose(f1, f2, rtol=1e-7, atol=1e-9), f"{f1:.5f} vs {f2:.5f}")
        d3 = df.copy()
        d3.iloc[pos - 3, d3.columns.get_loc(tgt)] = d3[tgt].iloc[pos - 3] + 50.0       # a legitimate training label
        g1 = M.forecast_month(df, t, tgt, spec, "Ridge", "dummy", {}, tune=True)
        g2 = M.forecast_month(d3, t, tgt, spec, "Ridge", "dummy", {}, tune=True)
        check(f"{date}: look-ahead test is not vacuous (changing a real training label moves the forecast)", abs(g1 - g2) > 1e-6)

    # ---- D, E. outputs
    print("D/E. output tables")
    need = [P + n for n in ["predictions", "01_metrics", "02_ablation", "03_selection", "04_final_models",
                            "05_live_forecast", "06_coverage"]]
    have = {n: (tab / f"{n}.csv").exists() for n in need}
    check("all Phase 3 tables exist (run src/run_phase3.py first)", all(have.values()), ", ".join(n for n, v in have.items() if not v))
    if not have[P + "predictions"]:
        return finish()
    preds = pd.read_csv(tab / f"{P}predictions.csv", parse_dates=["t"])
    met = pd.read_csv(tab / f"{P}01_metrics.csv")
    key = ["date", "base", "vintage", "variant", "set", "model", "t"]
    check("no duplicate forecasts", not preds.duplicated(key).any())
    check(f"no missing forecasts or actuals in {P}predictions.csv", preds[["pred", "y"]].notna().all().all())
    check("every forecast is for a month on or after the test start", (preds.t >= M.TEST_START).all())
    n_ok = met.groupby(["date", "target", "vintage", "training"])["n"].nunique().max() == 1
    check("every model in a group is scored on the same number of months", n_ok)
    s0, p0 = dm_test(np.ones(20) * 0.1, np.ones(20) * 0.1)
    rng = np.random.default_rng(1)
    e = rng.normal(0, 1, 60)
    s1, _ = dm_test(e, e * 2)
    check("DM test: identical errors give NaN; lower-error model 1 gives a negative statistic", np.isnan(s0) and s1 < 0)
    nmin = met.n.min()
    check("at least 20 scored months in every group", nmin >= 20, f"min n = {nmin}")

    # ---- F. continuity with Phase 2
    print("F. continuity with Phase 2 (table 08)")
    p2 = root / "reports" / "tables" / "08_benchmarks.csv"
    if p2.exists():
        b = pd.read_csv(p2)
        b = b[b.training == "exclude"]
        m1 = met[(met.vintage == "first") & (met.training == "exclude")]
        pairs = [("mean", "mean", "-"), ("naive", "naive", "-"), ("AR+public", "Ridge-P2", "AR+public"),
                 ("AR+public+FSBI", "Ridge-P2", "AR+public+FSBI")]
        worst = 0.0
        for _, r in b[b.model.isin([p[0] for p in pairs])].iterrows():
            for p2name, mdl, st in pairs:
                if r.model != p2name:
                    continue
                x = m1[(m1.date == r.date) & (m1.target == r.target) & (m1.model == mdl) & (m1.set == st)]
                if len(x):
                    worst = max(worst, abs(float(x.RMSE.iloc[0]) - float(r.RMSE)))
        check("mean, naive and Phase 2 ridge reproduce table 08 RMSEs (tolerance 0.003)", worst < 0.003, f"max abs diff {worst:.4f}")
    else:
        print("  SKIP  reports/tables/08_benchmarks.csv not found under this root (expected for the synthetic root)")

    # ---- G. final models and live forecasts
    print("G. final models and live forecasts")
    sel = pd.read_csv(tab / f"{P}03_selection.csv")
    fin = pd.read_csv(tab / f"{P}04_final_models.csv")
    lf = tab / f"{P}05_live_forecast.csv"
    live = (pd.read_csv(lf, parse_dates=["target_month", "last_published_target_month"]) if lf.stat().st_size > 2
            else pd.DataFrame(columns=["target_month", "last_published_target_month", "forecast"]))   # no unpublished month
    rule = (sel.DM_stat_holdout < 0) & (sel.DM_p_holdout < R.DM_ALPHA)
    check("final model uses FSBI only where hold-out DM p < 0.10 with lower error",
          len(fin) == len(sel) and (fin.uses_FSBI.to_numpy() == rule.to_numpy()).all())
    check("live forecasts are for months after the last published target",
          bool((live.target_month > live.last_published_target_month).all()) if len(live) else True,
          f"{len(live)} live forecasts")
    check("live forecasts are finite", bool(np.isfinite(live.forecast).all()) if len(live) else True)
    return finish()


def finish():
    n_fail = sum(1 for _, ok, _ in RESULTS if not ok)
    print(f"\n{len(RESULTS) - n_fail} of {len(RESULTS)} checks passed")
    if n_fail:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
