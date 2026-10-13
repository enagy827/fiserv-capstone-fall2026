"""
Bonus phase helpers: five extra tests of whether FSBI can lead anything (notebooks/03_bonus_fsbi.py).

Suggested in the Oct 13, 2026 catch-up, not part of Fiserv's outline. Same rules as every other phase (CLAUDE.md,
section 5): first-release targets, features only as known on the forecast date, everything fitted on training rows
only inside each walk-forward fold, a one-row gap, every model scored on the same months, and the tests and pass
criteria fixed in the notebook header before anything was run.

Main pieces
  realtime_mom(sid, ...)      MoM % of a FRED series for month t - k, as known on an origin date (revision history)
  first_mom(sid, grid)        MoM % for month t as first published (the target convention of Phase 1)
  walk_forward(...)           expanding-window one-step forecasts, ridge (regression) or logistic (events), with
                              optional pooling across groups (regions) for the panel test
  dm_test, holm               Diebold-Mariano test (from eda_helpers) and the Holm multiple-testing adjustment
  scramble_check(...)         leakage test: a forecast must not change when every label from t - gap onward is scrambled
"""
from pathlib import Path

import numpy as np
import pandas as pd

from build_features import Source
from eda_helpers import dm_test, in_pandemic, rmse  # noqa: F401  (re-exported for the notebook)

ROOT = Path(__file__).resolve().parents[1]
FRED_DIR = ROOT / "data" / "fred_raw" / "2026-09-24b"          # the pull Phases 1-4 were validated on
RIDGE_ALPHAS = np.logspace(-2, 3, 30)
SEED = 0


# ------------------------------------------------------------------ real-time values from revision histories
_SOURCES = {}


def source(sid, fred_dir=FRED_DIR):
    if sid not in _SOURCES:
        _SOURCES[sid] = Source(sid, Path(fred_dir), None, None)
    return _SOURCES[sid]


def _pct(a, b):
    return (a / b - 1) * 100 if pd.notna(a) and pd.notna(b) and b != 0 else np.nan


def realtime_mom(sid, targets, origins, k):
    """MoM % for month (t - k), using only the vintage available on origin date for each target month t.
    NaN if month t - k was not yet published on that date."""
    s = source(sid)
    out = []
    for t, o in zip(targets, origins):
        ref = pd.Timestamp(t) - pd.DateOffset(months=k)
        out.append(_pct(s.asof(ref, o), s.asof(ref - pd.DateOffset(months=1), o)))
    return pd.Series(out, index=pd.DatetimeIndex(targets), dtype=float)


def first_mom(sid, targets):
    """MoM % for month t as first published (previous month as known that same day), and the publication date."""
    s = source(sid)
    vals, when = [], []
    for t in targets:
        d, v = s.first(pd.Timestamp(t))
        when.append(d)
        vals.append(np.nan if pd.isna(d) else _pct(v, s.asof(pd.Timestamp(t) - pd.DateOffset(months=1), d)))
    idx = pd.DatetimeIndex(targets)
    return pd.Series(vals, index=idx, dtype=float), pd.Series(when, index=idx)


# ------------------------------------------------------------------ models
def _model(kind):
    from sklearn.impute import SimpleImputer
    from sklearn.linear_model import LogisticRegression, RidgeCV
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    if kind == "ridge":
        est = RidgeCV(alphas=RIDGE_ALPHAS)
    elif kind == "logit":
        est = LogisticRegression(C=1.0, max_iter=2000)        # fixed L2 penalty, chosen before running (no tuning)
    else:
        raise ValueError(kind)
    return make_pipeline(SimpleImputer(strategy="median", keep_empty_features=True), StandardScaler(), est)


def walk_forward(df, target, feats, test_start, kind="ridge", gap=1, pandemic="exclude", min_train=12,
                 group=None, fixed_effects=False):
    """Expanding-window one-step forecasts for every target month >= test_start.

    df        rows indexed by target month t (single series), or with a `group` column (panel; several rows per t)
    feats     [] -> the training mean (ridge) or training event frequency (logit); else the listed columns
    kind      'ridge' -> point forecast;  'logit' -> probability that target == 1
    gap       rows of label history left out before month t (labels for t - gap .. t - 1 are not used)
    pandemic  'exclude' drops Mar 2020 - Jun 2022 from training; 'dummy' keeps them with an indicator
    fixed_effects  panel only: add one indicator per group (fitted on training rows like everything else)
    Every fitted object (imputer, scaler, ridge penalty, logistic weights) sees training rows only.
    Returns a DataFrame [t, (group), pred, y].
    """
    d = df.copy()
    d["_t"] = pd.DatetimeIndex(d.index)
    months = np.array(sorted(d["_t"].unique()))
    f = list(feats)
    if fixed_effects and group is not None:
        dummies = pd.get_dummies(d[group], prefix="_fe", dtype=float)
        dummies = dummies.iloc[:, 1:]                      # drop one level (intercept is in the model)
        d = pd.concat([d, dummies], axis=1)
        f = f + list(dummies.columns)
    if pandemic == "dummy":
        d["_pandemic"] = in_pandemic(d["_t"]).astype(float)
    rows = []
    for i, t in enumerate(months):
        if t < pd.Timestamp(test_start):
            continue
        test = d[(d["_t"] == t) & d[target].notna()]
        if test.empty:
            continue
        cutoff = months[i - gap] if i - gap >= 0 else months[0]
        tr = d[(d["_t"] < cutoff) & d[target].notna()]
        ff = list(f)
        if pandemic == "exclude":
            tr = tr[~in_pandemic(tr["_t"])]
        elif pandemic == "dummy" and feats:
            ff = ff + ["_pandemic"]
        if tr["_t"].nunique() < min_train or (kind == "logit" and tr[target].nunique() < 2):
            continue
        x_t = test[ff].copy() if ff else None
        if x_t is not None and "_pandemic" in ff:
            x_t["_pandemic"] = 0.0
        if not feats:
            p = np.full(len(test), tr[target].mean())
        else:
            m = _model(kind).fit(tr[ff], tr[target])
            p = m.predict_proba(x_t)[:, 1] if kind == "logit" else m.predict(x_t)
        out = pd.DataFrame({"t": t, "pred": p, "y": test[target].to_numpy()})
        if group is not None:
            out[group] = test[group].to_numpy()
        rows.append(out)
    return pd.concat(rows, ignore_index=True) if rows else pd.DataFrame(columns=["t", "pred", "y"])


# ------------------------------------------------------------------ comparison and testing
def compare(base, treat, loss="se", by_month=True):
    """Score two forecast sets on the same rows (inner join). Loss 'se' (squared error) or 'brier'.
    For a panel, losses are averaged across groups within each month first, so the DM test runs over months and
    respects the cross-sectional correlation. Returns dict with n, losses, ratio and DM (treat vs base)."""
    keys = ["t"] + [c for c in base.columns if c not in ("t", "pred", "y")]
    m = base.merge(treat, on=keys, suffixes=("_b", "_f"))
    m = m[m["y_b"].notna()]
    m["l_b"] = (m["pred_b"] - m["y_b"]) ** 2
    m["l_f"] = (m["pred_f"] - m["y_b"]) ** 2
    g = m.groupby("t")[["l_b", "l_f"]].mean() if by_month else m[["l_b", "l_f"]]
    # dm_test works on errors; pass sqrt-loss so that e**2 = loss
    stat, p = dm_test(np.sqrt(g["l_f"]), np.sqrt(g["l_b"]))
    lb, lf = g["l_b"].mean(), g["l_f"].mean()
    name = "RMSE" if loss == "se" else "Brier"
    vb, vf = (np.sqrt(lb), np.sqrt(lf)) if loss == "se" else (lb, lf)
    return {"n_months": int(len(g)), f"{name}_base": vb, f"{name}_fsbi": vf, "change_pct": (vf / vb - 1) * 100,
            "dm_stat": stat, "dm_p": p, "fsbi_better": bool(lf < lb)}


def holm(pvals):
    """Holm step-down adjusted p-values (family-wise error), same order as the input."""
    p = np.asarray(pvals, float)
    order = np.argsort(p)
    adj = np.empty_like(p)
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (len(p) - rank) * p[i]))
        adj[i] = running
    return adj


def scramble_check(df, target, feats, t, kind="ridge", gap=1, group=None, fixed_effects=False, seed=SEED,
                   model_gap=None):
    """Leakage test (as in validate_phase3.py): scramble the labels of month t - gap and every later month, and
    the feature rows after t. The forecast for month t must not change. Returns (ok, max abs difference).
    model_gap: run the model with a different (smaller) gap than the scramble assumes; model_gap=0 is a deliberate
    leak (training sees the label of t - 1), which the check must catch."""
    rng = np.random.default_rng(seed)
    d = df.copy()
    months = np.array(sorted(pd.DatetimeIndex(d.index).unique()))
    i = int(np.searchsorted(months, np.datetime64(pd.Timestamp(t))))
    cut = months[max(i - gap, 0)]
    idx = pd.DatetimeIndex(d.index)
    lab = (idx >= cut) & (idx != pd.Timestamp(t))     # month t's own label only decides which rows are scored
    d.loc[lab, target] = rng.permutation(d.loc[lab, target].to_numpy())
    later = idx > pd.Timestamp(t)
    for c in feats:
        d.loc[later, c] = rng.permutation(d.loc[later, c].to_numpy())
    kw = dict(kind=kind, gap=gap if model_gap is None else model_gap, group=group, fixed_effects=fixed_effects)
    a = walk_forward(df, target, feats, t, **kw)
    b = walk_forward(d, target, feats, t, **kw)
    a, b = a[a.t == pd.Timestamp(t)], b[b.t == pd.Timestamp(t)]
    diff = float(np.max(np.abs(a["pred"].to_numpy() - b["pred"].to_numpy()))) if len(a) and len(a) == len(b) else np.inf
    return diff < 1e-10, diff
