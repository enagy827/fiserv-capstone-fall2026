"""
Phase 3 extras: three descriptive tables that the report cites. Run after src/run_phase3.py.

    python src/p3_extras.py

Writes under reports/tables/:
    p3_07_reference_models.csv   hold-out (Jul 2024 onward) RMSE of a few FIXED, simple models next to the training mean and
                                 the Phase 3 final model. The reference models are named here, in advance of looking at the
                                 hold-out numbers by design of this script, but they were chosen after seeing the Phase 2 and
                                 quick-run results, so treat the comparison as descriptive, not as a clean out-of-sample test.
    p3_08_pandemic_variant.csv   exclude vs dummy: median RMSE change across models, per target and date
    p3_09_lasso_selected.csv     which columns Lasso keeps (non-zero coefficient) when it fits the wide pools on ALL labelled
                                 months with first-release targets (descriptive: it uses the full history, so it is not a forecast)
"""
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import modeling as M                                           # noqa: E402
import run_phase3 as R                                         # noqa: E402
from eda_helpers import dm_test, in_pandemic, rmse             # noqa: E402

REFS = [("Lasso", "AR+public", "exclude"), ("Ridge", "AR+public", "exclude"), ("mean", "-", "exclude"),
        ("AR-Ridge", "AR", "exclude")]


def main(root=ROOT):
    warnings.filterwarnings("ignore")
    tab = Path(root) / "reports" / "tables"
    preds = pd.read_csv(tab / "p3_predictions.csv", parse_dates=["t"])
    final = pd.read_csv(tab / "p3_04_final_models.csv")
    sel_end = pd.Timestamp(M.SELECTION_END)
    p1 = preds[preds.vintage == "first"]

    # ---- reference models on the hold-out, same months as the final model
    rows = []
    for _, f in final.iterrows():
        g = p1[(p1.date == f.date) & (p1.base == f.base)]
        key = lambda mdl, st, var: g[(g.model == mdl) & (g.set == st) & (g.variant == var)].set_index("t")
        cand = {"final model": key(f.final_model, f.final_set, f.final_training)}
        for mdl, st, var in REFS:
            m2 = "Ridge" if mdl == "AR-Ridge" else mdl
            cand[f"{mdl} | {st} | {var}"] = key(m2, st, var)
        idx = None
        for v in cand.values():
            idx = v.index if idx is None else idx.intersection(v.index)
        idx = idx[idx > sel_end]
        y = cand["final model"].loc[idx, "y"]
        mean_e = cand["mean | - | exclude"].loc[idx, "pred"] - y
        for name, v in cand.items():
            e = v.loc[idx, "pred"] - y
            stat, p = dm_test(e, mean_e) if name != "mean | - | exclude" else (np.nan, np.nan)
            rows.append({"date": f.date, "target": f.target, "model": name, "n_holdout": len(idx), "RMSE_holdout": rmse(e),
                         "OOS_R2_vs_mean": 1 - float((e ** 2).sum() / (mean_e ** 2).sum()), "DM_p_vs_mean": p})
    pd.DataFrame(rows).round(4).to_csv(tab / "p3_07_reference_models.csv", index=False)

    # ---- pandemic variant
    met = pd.read_csv(tab / "p3_01_metrics.csv")
    m = met[(met.vintage == "first") & (met.model != "naive")]
    w = m.pivot_table(index=["date", "target", "model", "set"], columns="training", values="RMSE").dropna().reset_index()
    if {"dummy", "exclude"} <= set(w.columns):
        w["dummy_vs_exclude_pct"] = 100 * (w["dummy"] / w["exclude"] - 1)
        pv = (w.groupby(["date", "target"]).agg(configs=("model", "size"), median_change_pct=("dummy_vs_exclude_pct", "median"),
                                               dummy_better=("dummy_vs_exclude_pct", lambda s: int((s < 0).sum()))).reset_index())
        pv.round(3).to_csv(tab / "p3_08_pandemic_variant.csv", index=False)
    else:                                              # a --quick run only has the 'exclude' variant
        print("  skipped p3_08_pandemic_variant.csv: needs both pandemic variants (run the full run_phase3.py)")

    # ---- which columns does Lasso keep?
    from sklearn.linear_model import LassoCV
    from sklearn.impute import SimpleImputer
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.model_selection import TimeSeriesSplit
    frames = R.build_frames(root)
    wide = {"day19": M.wide_pools("pce", root), "day5": M.wide_pools("cpi", root)}
    out = []
    for date in R.DATES:
        df = frames[date]
        for base in R.BASES:
            tgt = M.target_col(base)
            d = df[df[tgt].notna() & ~in_pandemic(df.index)]
            cols = M.ar_cols(base) + wide[date]["fsbi"]
            cols = list(dict.fromkeys(cols))
            pipe = make_pipeline(SimpleImputer(strategy="median", keep_empty_features=True), StandardScaler(),
                                 LassoCV(cv=TimeSeriesSplit(n_splits=4), max_iter=50000, alphas=np.logspace(-4, 0, 40)))
            pipe.fit(d[cols], d[tgt])
            coef = pd.Series(pipe[-1].coef_, index=cols)
            kept = coef[coef != 0].sort_values(key=abs, ascending=False)
            out.append({"date": date, "target": M.LABEL[base], "n_rows": len(d), "n_candidates": len(cols), "n_kept": len(kept),
                        "FSBI_columns_kept": "; ".join(c for c in kept.index if c.startswith(("fsbi_", "state_"))) or "none",
                        "top_columns": "; ".join(f"{c} ({v:+.3f})" for c, v in kept.head(5).items())})
    pd.DataFrame(out).to_csv(tab / "p3_09_lasso_selected.csv", index=False)
    print("done: p3_07_reference_models.csv, p3_08_pandemic_variant.csv (if both variants ran), p3_09_lasso_selected.csv")


if __name__ == "__main__":
    main()
