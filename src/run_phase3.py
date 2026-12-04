"""
Phase 3 runner: the model bake-off and the FSBI ablation for PCE targets.

    python src/run_phase3.py                 # full run (see timing note below)
    python src/run_phase3.py --quick         # fewer models, 'exclude' training only: a fast check that everything runs
    python src/run_phase3.py --jobs 4        # parallel across configurations (default: all but one core)
    python src/run_phase3.py --evaluate-only # no fitting: rebuild tables, figures and summary from p3_predictions.csv
    python src/run_phase3.py --cpi           # Phase 4 redo, Part 2: the same bake-off for CPI and core CPI on day 5,
                                             # written to p3_cpi_* (tables, figures, p3_cpi_results_summary.md)

Needs data/processed/ (python run_all.py first). Writes, under reports/:
    tables/p3_predictions.csv         every out-of-sample forecast (one row per month x model x set x variant). PHASE 4 INPUT.
    tables/p3_01_metrics.csv          RMSE, MAE, out-of-sample R2 vs the training mean, DM p-value vs best non-FSBI model
    tables/p3_02_ablation.csv         same model with and without FSBI: change in RMSE and DM p-value (answers goal 1)
    tables/p3_03_selection.csv        pick on Jul 2023-Jun 2024, judge on Jul 2024 onward (the honest 'best model' table)
    tables/p3_04_final_models.csv     the recommended model per target and forecast date, and why
    tables/p3_05_live_forecast.csv    forecast for the newest month that has no published target yet. PHASE 4 INPUT.
    tables/p3_06_coverage.csv         months scored per group and any model dropped for incomplete coverage
    figures/p3_01_ablation.png, p3_02_rmse.png, p3_03_holdout.png
    p3_results_summary.md             the tables above in markdown, for pasting into the report

Design (project rules, docs/phase4_spec.md section 9): targets are MoM, first release; core PCEPI is primary, PCE spending and PCEPI
secondary; forecast dates day 19 and day 5; test window Jul 2023 onward; one-row gap; every fitted object is fitted on
training rows only; every model in a comparison is scored on exactly the same months; both pandemic variants are run.
Robustness: NSA-only FSBI columns, wide candidate pools (feature choice inside CV), latest-vintage targets.
Timing: the full run fits a few thousand small models; expect tens of minutes on a laptop with --jobs 4.
"""
import os
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):   # one thread per worker: parallelism is across configs
    os.environ.setdefault(_v, "1")
import argparse
import itertools
import sys
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import modeling as M                                           # noqa: E402
from eda_helpers import dm_test, mae, rmse                     # noqa: E402
from preprocess import load_table                              # noqa: E402

DATES = ["day19", "day5"]
BASES = ["pcepilfe", "pce", "pcepi"]                           # primary first (team decision)
VARIANTS = ["exclude", "dummy"]
FSBI_SETS = {"AR+public+FSBI": "AR+public", "AR+public+FSBI(NSA)": "AR+public", "WIDE+FSBI": "WIDE-noFSBI"}
HAS_FSBI = set(FSBI_SETS)
DM_ALPHA = 0.10
PREFIX = "p3_"                                                 # "p3_cpi_" with --cpi (Phase 4 redo, Part 2)


def configure(cpi=False):
    """--cpi: the same bake-off for CPI and core CPI on the day-5 table (before CPI for month t is published).
    Outputs go to p3_cpi_* so the PCE tables stay untouched."""
    global DATES, BASES, PREFIX
    if cpi:
        DATES, BASES, PREFIX = ["day5"], ["cpiaucsl", "cpilfesl"], "p3_cpi_"


# ------------------------------------------------------------------ data
def build_frames(root):
    d19 = load_table("pce", root)
    d5c = load_table("cpi", root)
    pce_t = [c for c in d19.columns if c.startswith("y_") and c not in d5c.columns]
    d5 = d5c.join(d19[pce_t])                                  # same join as Phase 2: PCE targets on the day-5 table
    return {"day19": d19.sort_index(), "day5": d5.sort_index()}


# ------------------------------------------------------------------ one configuration
def run_one(df, date, base, vintage, variant, set_name, model, sets):
    tgt = M.target_col(base, vintage)
    sets = {**sets, "-": dict(ar=[], exog=[], fsbi=False)}      # benchmarks (mean, naive) use no features
    if model == "naive":
        s = M.naive_series(df, base)
        s = s[(s.index >= M.TEST_START) & df[tgt].notna()].dropna()
    elif model == "Ridge-P2":
        s = M.ridge_phase2(df, tgt, sets[set_name], variant)
    else:
        s = M.walk_forward(df, tgt, sets[set_name], model, variant=variant)
    out = pd.DataFrame({"pred": s})
    out["y"] = df.loc[out.index, tgt]
    out["date"], out["base"], out["vintage"], out["variant"] = date, base, vintage, variant
    out["set"], out["model"] = set_name, model
    out.index.name = "t"
    return out.reset_index()


def make_tasks(frames, models, quick, wide):
    tasks = []
    variants = ["exclude"] if quick else VARIANTS
    for date, base in itertools.product(DATES, BASES):
        df = frames[date]
        sets = M.feature_sets(df, date, base, wide=wide[date])
        for variant in variants:
            for set_name, model in M.plan(models):
                if set_name != "-" and set_name not in sets:
                    continue
                tasks.append((date, base, "first", variant, set_name, model))
        if not quick:                                            # latest-vintage robustness (small plan)
            for variant in variants:
                for set_name, model in [("-", "naive"), ("-", "mean"), ("AR", "Ridge"), ("AR+public", "Ridge"),
                                        ("AR+public+FSBI", "Ridge"), ("AR+public", "Lasso"), ("AR+public+FSBI", "Lasso")]:
                    if model in models or model in ("naive", "mean"):
                        tasks.append((date, base, "latest", variant, set_name, model))
    return tasks


def run_all(frames, models, quick, jobs, wide):
    from joblib import Parallel, delayed
    tasks = make_tasks(frames, models, quick, wide)
    print(f"{len(tasks)} configurations, jobs={jobs}", flush=True)
    setsmap = {(d, b): M.feature_sets(frames[d], d, b, wide=wide[d]) for d in DATES for b in BASES}
    res = Parallel(n_jobs=jobs, verbose=5)(
        delayed(run_one)(frames[d], d, b, v, var, s, m, setsmap[(d, b)]) for d, b, v, var, s, m in tasks)
    return pd.concat([r for r in res if len(r)], ignore_index=True)


# ------------------------------------------------------------------ evaluation
def _key(model, set_name):
    return f"{model} | {set_name}"


def wide_errors(g, min_cov=0.95):
    """Pivot one group's predictions to months x model and keep only months every kept model forecasts.
    A model that forecasts fewer than min_cov of the months is dropped (and reported), so scoring stays like-for-like."""
    W = g.assign(k=[_key(m, s) for m, s in zip(g.model, g.set)]).pivot_table(index="t", columns="k", values="pred")
    y = g.drop_duplicates("t").set_index("t")["y"].reindex(W.index)
    cov = W.notna().mean()
    dropped = cov[cov < min_cov].index.tolist()
    W = W.drop(columns=dropped).dropna()
    return W, y.reindex(W.index), dropped


def metrics_tables(preds):
    mrows, arows, covrows = [], [], []
    for (date, base, vintage, variant), g in preds.groupby(["date", "base", "vintage", "variant"]):
        W, y, dropped = wide_errors(g)
        covrows.append({"date": date, "target": M.LABEL[base], "vintage": vintage, "training": variant, "n_months": len(W),
                        "first": W.index.min().date() if len(W) else None, "last": W.index.max().date() if len(W) else None,
                        "dropped_models": "; ".join(dropped)})
        if len(W) < 8:
            continue
        E = W.sub(y, axis=0)
        sse_mean = float((E["mean | -"] ** 2).sum())
        fs = {c: c.split(" | ")[1] in HAS_FSBI for c in E.columns}
        nof = [c for c in E.columns if not fs[c]]
        best = min(nof, key=lambda c: rmse(E[c]))
        for c in E.columns:
            stat, p = dm_test(E[c], E[best]) if c != best else (np.nan, np.nan)
            mdl, st = c.split(" | ")
            mrows.append({"date": date, "target": M.LABEL[base], "vintage": vintage, "training": variant, "model": mdl,
                          "set": st, "has_FSBI": fs[c], "n": len(E), "RMSE": rmse(E[c]), "MAE": mae(E[c]),
                          "OOS_R2_vs_mean": 1 - float((E[c] ** 2).sum()) / sse_mean if sse_mean > 0 else np.nan,
                          "best_nonFSBI": best, "DM_stat_vs_best_nonFSBI": stat, "DM_p": p})
        for c in E.columns:                                    # family-matched ablation
            mdl, st = c.split(" | ")
            if st in FSBI_SETS and _key(mdl, FSBI_SETS[st]) in E.columns:
                base_c = _key(mdl, FSBI_SETS[st])
                stat, p = dm_test(E[c], E[base_c])
                arows.append({"date": date, "target": M.LABEL[base], "vintage": vintage, "training": variant,
                              "model": mdl, "fsbi_set": st, "without_FSBI": FSBI_SETS[st], "n": len(E),
                              "RMSE_without": rmse(E[base_c]), "RMSE_with": rmse(E[c]),
                              "change_pct": 100 * (rmse(E[c]) / rmse(E[base_c]) - 1), "DM_stat": stat, "DM_p": p})
    return pd.DataFrame(mrows), pd.DataFrame(arows), pd.DataFrame(covrows)


def selection_table(preds):
    """Pick on the selection window, judge on the hold-out. Candidates = every (training variant, model, set) with
    first-release targets, scored on the months all of them share. 'Best non-FSBI' and 'best FSBI' are each picked on
    Jul 2023-Jun 2024 only; the DM test between them is on Jul 2024 onward, so neither choice sees the hold-out."""
    rows, cache = [], {}
    sel_end = pd.Timestamp(M.SELECTION_END)
    # Ridge-P2 is Phase 2's continuity ridge: it duplicates Ridge and cannot forecast a month with no target yet,
    # so it is not a candidate for the final model (it stays in the metrics table for the table 08 tie-back).
    for (date, base), g in preds[(preds.vintage == "first") & (preds.model != "Ridge-P2")].groupby(["date", "base"]):
        g = g.assign(set=g.set + " | " + g.variant)              # candidate key: "model | set | training variant"
        W, y, _ = wide_errors(g)
        if len(W) < 20:
            continue
        E = W.sub(y, axis=0)
        sel, hold = E.index <= sel_end, E.index > sel_end
        fs = {c: c.split(" | ")[1] in HAS_FSBI for c in E.columns}
        nof = [c for c in E.columns if not fs[c]]
        fsc = [c for c in E.columns if fs[c]]
        if not fsc or not nof:
            continue
        b_nof = min(nof, key=lambda c: rmse(E.loc[sel, c]))
        b_fs = min(fsc, key=lambda c: rmse(E.loc[sel, c]))
        stat, p = dm_test(E.loc[hold, b_fs], E.loc[hold, b_nof])
        mk = "mean | - | exclude"
        has_mean = mk in E.columns
        st_n, p_n = dm_test(E.loc[hold, b_nof], E.loc[hold, mk]) if has_mean and b_nof != mk else (np.nan, np.nan)
        st_f, p_f = dm_test(E.loc[hold, b_fs], E.loc[hold, mk]) if has_mean else (np.nan, np.nan)
        helps = bool(np.isfinite(p) and stat < 0 and p < DM_ALPHA)
        rows.append({"date": date, "target": M.LABEL[base], "n_select": int(sel.sum()), "n_holdout": int(hold.sum()),
                     "best_nonFSBI_picked_on_selection": b_nof,
                     "nonFSBI_RMSE_select": rmse(E.loc[sel, b_nof]), "nonFSBI_RMSE_holdout": rmse(E.loc[hold, b_nof]),
                     "best_FSBI_picked_on_selection": b_fs,
                     "FSBI_RMSE_select": rmse(E.loc[sel, b_fs]), "FSBI_RMSE_holdout": rmse(E.loc[hold, b_fs]),
                     "mean_RMSE_holdout": rmse(E.loc[hold, "mean | - | exclude"]) if "mean | - | exclude" in E.columns else np.nan,
                     "DM_stat_holdout": stat, "DM_p_holdout": p,
                     "nonFSBI_vs_mean_DM_stat_holdout": st_n, "nonFSBI_vs_mean_DM_p_holdout": p_n,
                     "FSBI_vs_mean_DM_stat_holdout": st_f, "FSBI_vs_mean_DM_p_holdout": p_f,
                     "verdict": "FSBI adds value (DM p<0.10, lower error)" if helps else "no evidence FSBI helps"})
        cache[(date, base)] = (E, W, y, b_nof, b_fs, helps, hold)
    return pd.DataFrame(rows), cache


def final_models(sel, cache):
    """Recommended model per target/date. Rule (a suggestion for the team to confirm): use the best FSBI model only if
    it beats the best non-FSBI model on the hold-out at DM p < 0.10; otherwise the best non-FSBI model is the final model."""
    rows = []
    for _, r in sel.iterrows():
        base = {v: k for k, v in M.LABEL.items()}[r["target"]]
        helps = r["verdict"].startswith("FSBI adds")
        pick = r["best_FSBI_picked_on_selection"] if helps else r["best_nonFSBI_picked_on_selection"]
        mdl, st, var = pick.split(" | ")
        rows.append({"date": r["date"], "base": base, "target": r["target"], "final_model": mdl, "final_set": st,
                     "final_training": var, "uses_FSBI": helps,
                     "holdout_RMSE": r["FSBI_RMSE_holdout"] if helps else r["nonFSBI_RMSE_holdout"],
                     "holdout_RMSE_training_mean": r["mean_RMSE_holdout"], "n_holdout": r["n_holdout"],
                     "beats_training_mean_on_holdout": bool((r["FSBI_RMSE_holdout"] if helps else r["nonFSBI_RMSE_holdout"])
                                                            < r["mean_RMSE_holdout"]),
                     "DM_stat_vs_mean_holdout": r["FSBI_vs_mean_DM_stat_holdout"] if helps else r["nonFSBI_vs_mean_DM_stat_holdout"],
                     "DM_p_vs_mean_holdout": r["FSBI_vs_mean_DM_p_holdout"] if helps else r["nonFSBI_vs_mean_DM_p_holdout"],
                     "reason": r["verdict"]})
    return pd.DataFrame(rows)


def live_forecasts(frames, final, wide):
    """Forecast for months after the last published target, with the final model refit on all labelled rows (gap kept)."""
    rows = []
    for _, f in final.iterrows():
        df, tgt = frames[f["date"]], M.target_col(f["base"])
        last = df[tgt].last_valid_index()
        live = [t for t in df.index if t > last]
        if not live:
            continue
        sets = M.feature_sets(df, f["date"], f["base"], wide=wide[f["date"]])
        spec = sets.get(f["final_set"], dict(ar=[], exog=[], fsbi=False))
        for t in live:
            try:
                if f["final_model"] == "naive":
                    v = float(M.naive_series(df, f["base"]).loc[t])
                elif f["final_model"] == "Ridge-P2":
                    v = np.nan                                  # Phase 2 helper only forecasts months with known targets
                else:
                    v = M.forecast_month(df, t, tgt, spec, f["final_model"], f["final_training"], state={}, tune=True)
            except Exception as e:
                warnings.warn(f"live forecast failed for {f['date']} {f['base']} {t.date()}: {e}")
                v = np.nan
            rows.append({"date": f["date"], "target": f["target"], "target_month": t.date(), "forecast": v,
                         "model": f["final_model"], "set": f["final_set"], "training": f["final_training"],
                         "uses_FSBI": f["uses_FSBI"], "last_published_target_month": last.date()})
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ figures and markdown
C1, C2, GREY, INK2 = "#2a78d6", "#eb6834", "#8a8984", "#52514e"


def _grid(n, height):
    """2 x 3 panels for the six PCE combinations; one row for the two CPI ones."""
    rows, cols = (2, 3) if n > 3 else (1, n)
    return dict(nrows=rows, ncols=cols, figsize=(4 * cols, height * rows / 2), squeeze=False)


def make_figures(abl, met, sel, cache, fig_dir):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"figure.dpi": 110, "savefig.dpi": 150, "font.size": 9, "axes.spines.top": False,
                         "axes.spines.right": False, "axes.grid": True, "grid.color": "#ecebe6", "legend.frameon": False,
                         "axes.titlelocation": "left", "axes.titleweight": "bold"})
    combos = [(d, M.LABEL[b]) for d in DATES for b in BASES]
    # 1. ablation: change in RMSE when FSBI core is added, by model
    a = abl[(abl.vintage == "first") & (abl.fsbi_set == "AR+public+FSBI") & (abl.training == "exclude")]
    if len(a):
        fig, axes = plt.subplots(**_grid(len(combos), 6), sharex=True)
        for ax, (d, t) in zip(axes.ravel(), combos):
            s = a[(a.date == d) & (a.target == t)].sort_values("model")
            ax.barh(s.model, s.change_pct, color=[C2 if v > 0 else C1 for v in s.change_pct])
            for i, (v, p) in enumerate(zip(s.change_pct, s.DM_p)):
                ax.text(v, i, " *" if (np.isfinite(p) and p < DM_ALPHA) else "", va="center")
            ax.axvline(0, color=INK2, lw=0.8); ax.invert_yaxis(); ax.set_title(f"{d}: {t}")
        for ax in axes.ravel()[len(combos):]:
            ax.axis("off")
        fig.supxlabel("% change in RMSE from adding the FSBI core columns (positive = worse; * = DM p < 0.10); "
                      "pandemic rows excluded from training", fontsize=8.5)
        fig.tight_layout(); fig.savefig(fig_dir / f"{PREFIX}01_ablation.png", bbox_inches="tight", facecolor="white"); plt.close(fig)
    # 2. RMSE by model on the two core sets
    m = met[(met.vintage == "first") & (met.training == "exclude") & met.set.isin(["-", "AR", "AR+public", "AR+public+FSBI"])]
    if len(m):
        fig, axes = plt.subplots(**_grid(len(combos), 7), sharex=False)
        for ax, (d, t) in zip(axes.ravel(), combos):
            s = m[(m.date == d) & (m.target == t)].copy()
            s["lab"] = s.model + np.where(s.set.isin(["-", "AR"]), "", " (" + s.set.str.replace("AR+public", "pub", regex=False) + ")")
            s = s.sort_values("RMSE")
            ax.barh(s.lab, s.RMSE, color=[C2 if f else (GREY if st in ("-", "AR") else C1) for f, st in zip(s.has_FSBI, s.set)])
            ax.invert_yaxis(); ax.set_title(f"{d}: {t}"); ax.tick_params(axis="y", labelsize=7)
        for ax in axes.ravel()[len(combos):]:
            ax.axis("off")
        fig.supxlabel("Out-of-sample RMSE, pp (grey: history only, blue: + public data, orange: + FSBI core); lower is better",
                      fontsize=8.5)
        fig.tight_layout(); fig.savefig(fig_dir / f"{PREFIX}02_rmse.png", bbox_inches="tight", facecolor="white"); plt.close(fig)
    # 3. hold-out forecasts: best non-FSBI vs best FSBI vs actual
    if cache:
        fig, axes = plt.subplots(**_grid(len(DATES) * len(BASES), 6))
        for ax in axes.ravel()[len(DATES) * len(BASES):]:
            ax.axis("off")
        for ax, (d, b) in zip(axes.ravel(), [(d, b) for d in DATES for b in BASES]):
            if (d, b) not in cache:
                ax.axis("off"); continue
            E, W, y, b_nof, b_fs, helps, hold = cache[(d, b)]
            ax.plot(y.index[hold], y[hold], color="black", lw=1.6, label="actual (first release)")
            ax.plot(W.index[hold], W.loc[hold, b_nof], color=C1, lw=1.2, label="best non-FSBI")
            ax.plot(W.index[hold], W.loc[hold, b_fs], color=C2, lw=1.2, label="best FSBI")
            ax.set_title(f"{d}: {M.LABEL[b]}"); ax.tick_params(axis="x", labelsize=7)
        axes[0, 0].legend(fontsize=7)
        fig.tight_layout(); fig.savefig(fig_dir / f"{PREFIX}03_holdout.png", bbox_inches="tight", facecolor="white"); plt.close(fig)


def md_table(df, floatfmt="{:.3f}"):
    if df is None or not len(df):
        return "_(empty)_\n"
    cols = list(df.columns)
    f = lambda v: floatfmt.format(v) if isinstance(v, (float, np.floating)) and np.isfinite(v) else ("" if pd.isna(v) else str(v))
    lines = ["| " + " | ".join(map(str, cols)) + " |", "|" + "|".join(["---"] * len(cols)) + "|"]
    lines += ["| " + " | ".join(f(v) for v in r) + " |" for r in df.itertuples(index=False)]
    return "\n".join(lines) + "\n"


def write_summary(path, met, abl, sel, final, live, cov):
    first = met[(met.vintage == "first")]
    head = first[(first.training == "exclude") & first.set.isin(["-", "AR+public", "AR+public+FSBI"])]
    best_by = (head.assign(r=head.RMSE).sort_values("RMSE").groupby(["date", "target", "has_FSBI"]).head(1)
               [["date", "target", "has_FSBI", "model", "set", "RMSE", "OOS_R2_vs_mean", "DM_p"]])
    ab = abl[(abl.vintage == "first") & (abl.fsbi_set == "AR+public+FSBI")]
    abl_sum = (ab.groupby(["date", "target", "training"]).agg(models=("model", "count"),
               median_change_pct=("change_pct", "median"), n_better=("change_pct", lambda s: int((s < 0).sum())),
               n_sig_better=("DM_p", lambda s: 0), best_p=("DM_p", "min")).reset_index().drop(columns="n_sig_better"))
    sig_better = ab[(ab.change_pct < 0) & (ab.DM_p < DM_ALPHA)][["date", "target", "training", "model", "change_pct", "DM_p"]]
    txt = [f"# Phase 3 results summary{' (CPI targets, --cpi)' if PREFIX == 'p3_cpi_' else ''} (auto-generated by src/run_phase3.py)\n",
           f"Generated {time.strftime('%Y-%m-%d %H:%M')}. Every number comes from the CSVs in `reports/tables/`. "
           "RMSE and MAE are in percentage points (MoM). Test window Jul 2023 onward, first-release targets, "
           "every model scored on the same months. **This file has no interpretation: write that in the report.**\n",
           f"Tables: `reports/tables/{PREFIX}*.csv`.\n",
           "## Best model with and without FSBI (core sets, pandemic excluded from training)\n", md_table(best_by),
           "## Ablation: same model with and without FSBI core, by target and date\n"
           "`median_change_pct` > 0 means adding FSBI raised the error; `n_better` counts model families where it lowered it.\n",
           md_table(abl_sum), "### Cases where adding FSBI lowered RMSE with DM p < 0.10\n",
           md_table(sig_better) if len(sig_better) else "_none_\n",
           "## Selection window vs hold-out (pick on Jul 2023-Jun 2024, judge on Jul 2024 onward)\n", md_table(sel),
           "## Recommended final model per target and date\n", md_table(final),
           "## Live forecast (newest month with no published target yet)\n", md_table(live),
           "## Coverage\n", md_table(cov[cov.vintage == "first"])]
    path.write_text("\n".join(txt), encoding="utf-8")


# ------------------------------------------------------------------ main
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=str(ROOT), help="project root (default: this repo)")
    ap.add_argument("--quick", action="store_true", help="fewer models, exclude-pandemic training only")
    ap.add_argument("--evaluate-only", action="store_true",
                    help="skip fitting: rebuild every table, figure and the summary from reports/tables/p3_predictions.csv")
    ap.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    ap.add_argument("--cpi", action="store_true", help="CPI and core CPI on day 5 instead of the PCE targets; writes p3_cpi_*")
    args = ap.parse_args(argv)
    configure(args.cpi)
    root = Path(args.root)
    tab, fig = root / "reports" / "tables", root / "reports" / "figures"
    tab.mkdir(parents=True, exist_ok=True); fig.mkdir(parents=True, exist_ok=True)
    warnings.filterwarnings("ignore")
    t0 = time.time()

    frames = build_frames(root)
    wide = {"day19": M.wide_pools("pce", root), "day5": M.wide_pools("cpi", root)}
    models = M.available_models()
    if args.quick:
        models = [m for m in models if m in ("Ridge", "Lasso", "GradientBoosting", "SARIMAX", "Ridge-P2")]
    print("models:", ", ".join(models))
    for d in DATES:
        print(f"{d}: {frames[d].shape[0]} rows, {frames[d].index.min().date()} to {frames[d].index.max().date()}; "
              f"wide pools: {len(wide[d]['nofsbi'])} public / {len(wide[d]['fsbi'])} with FSBI columns")

    if args.evaluate_only:
        preds = pd.read_csv(tab / f"{PREFIX}predictions.csv", parse_dates=["t"])
    else:
        preds = run_all(frames, models, args.quick, args.jobs, wide)
        preds.to_csv(tab / f"{PREFIX}predictions.csv", index=False)
    met, abl, cov = metrics_tables(preds)
    sel, cache = selection_table(preds)
    final = final_models(sel, cache) if len(sel) else pd.DataFrame()
    live = live_forecasts(frames, final, wide) if len(final) else pd.DataFrame()
    for name, d in [("01_metrics", met), ("02_ablation", abl), ("03_selection", sel),
                    ("04_final_models", final), ("05_live_forecast", live), ("06_coverage", cov)]:
        d.round(4).to_csv(tab / f"{PREFIX}{name}.csv", index=False)
    make_figures(abl, met, sel, cache, fig)
    write_summary(root / "reports" / f"{PREFIX}results_summary.md", met, abl, sel, final, live, cov)
    print(f"\nDONE in {time.time() - t0:.0f}s. Read reports/p3_results_summary.md, then run: python src/validate_phase3.py")


if __name__ == "__main__":
    main()
