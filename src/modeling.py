"""
Phase 3 (modeling): walk-forward forecasting for every model family in Fiserv's outline.

Shared library, imported by run_phase3.py and validate_phase3.py. Builds on src/preprocess.py (data access) and
src/eda_helpers.py (RMSE, MAE, Diebold-Mariano test, pandemic mask).

Rules kept here (project rules, docs/phase4_spec.md section 9):
  * No look-ahead. A forecast for month t uses only rows < t - gap for labels (gap = 1, as in Phase 2) and the feature
    row of month t, which the Phase 1 tables already restrict to what was public on the forecast date.
  * Everything fitted (imputer, scaler, hyperparameters, SARIMAX orders, Prophet settings) uses training rows only,
    inside each walk-forward fold. Hyperparameters are re-chosen every `retune_every` forecasts by an inner
    time-series split on the training window, and reused in between (cheaper, and still uses past data only).
  * Pandemic rows (Mar 2020 - Jun 2022) are either dropped from training ("exclude") or kept with an indicator
    ("dummy"). Both variants are run for every model; see run_phase3.py for how one is chosen.
  * Months a model cannot forecast are skipped; the evaluation code then scores every model on the same months.

Models (names as used in the output tables)
  naive, mean                        benchmarks (naive = last published value, mean = training-window mean)
  OLS, Ridge, Lasso                  linear baselines
  RandomForest, GradientBoosting, XGBoost   tree models and ensembles (small grids, shallow trees)
  SARIMAX                            ARMA errors (orders tried: (0,0,0) (1,0,0) (1,0,1)) with the public/FSBI columns as
                                     exogenous regressors. Own history enters through the ARMA part, so the AR lag columns
                                     are not passed as exog. No seasonal terms: the PCE targets and SA FSBI show no
                                     month-of-year pattern (Phase 2, table 03).
  Prophet                            additive trend + regressors, no seasonality (monthly growth rates, SA)
  Ridge-P2                           Phase 2's own ridge (RidgeCV, leave-one-out), kept for continuity with table 08
  LSTM                               NOT run: about 75 rows (about 25 to 45 usable in a training window) is far too few.
"""
import logging
import warnings

import numpy as np
import pandas as pd

from eda_helpers import in_pandemic, walk_forward_forecast

SEED = 0
TEST_START = "2023-07-01"
SELECTION_END = "2024-06-01"          # selection window Jul 2023 - Jun 2024; hold-out = Jul 2024 onward

# own-history column stem for each PCE target; target column is y_<base>_mom_<vintage>
AR_STEM = {"pce": "pce_mom", "pcepi": "pcepi_mom", "pcepilfe": "pcepilfe_mom",
           "cpiaucsl": "cpiaucsl_mom", "cpilfesl": "cpilfesl_mom"}           # CPI targets: Phase 4 redo, Part 2 (day 5 only)
LABEL = {"pce": "PCE spending MoM", "pcepi": "PCEPI MoM", "pcepilfe": "Core PCEPI MoM",
         "cpiaucsl": "CPI MoM", "cpilfesl": "Core CPI MoM"}
# public indicators for month t besides FSBI (Phase 2, section 3)
PUBLIC = {"day19": ["cpiaucsl_mom_l0", "cpilfesl_mom_l0", "rsafs_mom_l0"],
          "day5": ["cpiaucsl_mom_l1", "cpilfesl_mom_l1", "rsafs_mom_l1"]}
FSBI_CORE_SA = ["fsbi_sales_mom_sa", "fsbi_txn_mom_sa", "fsbi_sales_yoy_nsa"]      # Phase 2 recommendation
FSBI_CORE_NSA = ["fsbi_sales_yoy_nsa", "fsbi_txn_yoy_nsa"]                         # sa="nsa_only" robustness set
# Phase 2, table 09: FSBI sectors and the lag / moving-average / change blocks made forecasts worse (SA and NSA versions)
WIDE_DROP_FAMILIES = ("FSBI sector", "FSBI lag", "FSBI NSA lag", "FSBI change", "FSBI NSA change",
                      "FSBI moving average", "FSBI NSA moving average")

SKL_MODELS = ["OLS", "Ridge", "Lasso", "RandomForest", "GradientBoosting", "XGBoost"]
TS_MODELS = ["SARIMAX", "Prophet"]
BLOWUP_SD = 10.0                      # a forecast more than 10 training SDs from the training mean is a numerical failure
SARIMAX_ORDERS = [(0, 0, 0), (1, 0, 0), (1, 0, 1)]
PROPHET_CPS = [0.005, 0.1]


def target_col(base, vintage="first"):
    return f"y_{base}_mom_{vintage}"


def ar_cols(base):
    return [f"{AR_STEM[base]}_l{k}" for k in (1, 2, 3)]


def feature_sets(df, date, base, wide=None):
    """Information sets for one (forecast date, target).
    Returns {set_name: dict(ar=[...], exog=[...], fsbi=bool)}. `ar` are own-history columns, `exog` everything else.
    Sets with fsbi=True contain FSBI columns. `wide` = {"nofsbi": [...], "fsbi": [...]} candidate pools for the
    feature-selection-inside-CV runs (columns are picked by Lasso/Ridge/RF inside each fold)."""
    ar = ar_cols(base)
    pub = [c for c in PUBLIC[date] if c not in ar]
    sets = {"AR": dict(ar=ar, exog=[], fsbi=False),
            "AR+public": dict(ar=ar, exog=pub, fsbi=False),
            "AR+public+FSBI": dict(ar=ar, exog=pub + FSBI_CORE_SA, fsbi=True)}
    nsa = [c for c in FSBI_CORE_NSA if c in df.columns]
    if nsa:
        sets["AR+public+FSBI(NSA)"] = dict(ar=ar, exog=pub + nsa, fsbi=True)
    if wide:
        sets["WIDE-noFSBI"] = dict(ar=[], exog=list(wide["nofsbi"]), fsbi=False)
        sets["WIDE+FSBI"] = dict(ar=[], exog=list(wide["fsbi"]), fsbi=True)
    missing = sorted({c for s in sets.values() for c in s["ar"] + s["exog"] if c not in df.columns})
    if missing:
        raise KeyError(f"feature columns missing from the {date} table: {missing}")
    return sets


def wide_pools(key, root=None):
    """Candidate pools for 'feature choice inside CV'. Everything public and flagged usable (use_in_baseline = yes,
    at least 90% filled), without the FSBI families Phase 2 showed to hurt (sector, lag, change). The 'fsbi' pool is the
    'nofsbi' pool plus the remaining FSBI columns."""
    from preprocess import load_dictionary, feature_columns
    d = load_dictionary(root)
    cols = feature_columns(key, baseline_only=True, root=root)
    fam = d[d.table == {"cpi": "features_cpi_day05", "pce": "features_pce_day19"}.get(key, key)].set_index("column")["family"]
    is_fsbi = {c: str(fam.get(c, "")).startswith("FSBI") for c in cols}
    drop = {c for c in cols if str(fam.get(c, "")) in WIDE_DROP_FAMILIES or c in ("in_pandemic_window",) or c.startswith("y_")}
    nofsbi = [c for c in cols if not is_fsbi[c] and c not in drop]
    fsbi = nofsbi + [c for c in cols if is_fsbi[c] and c not in drop]
    return {"nofsbi": nofsbi, "fsbi": fsbi}


# ------------------------------------------------------------------ scikit-learn models
def _estimator(model):
    from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
    from sklearn.linear_model import Lasso, LinearRegression, Ridge
    if model == "OLS":
        return LinearRegression()
    if model == "Ridge":
        return Ridge()
    if model == "Lasso":
        return Lasso(max_iter=50000)
    if model == "RandomForest":
        return RandomForestRegressor(n_estimators=150, random_state=SEED, n_jobs=1)
    if model == "GradientBoosting":
        return GradientBoostingRegressor(random_state=SEED, subsample=0.8)
    if model == "XGBoost":
        from xgboost import XGBRegressor
        return XGBRegressor(objective="reg:squarederror", random_state=SEED, n_jobs=1, verbosity=0, tree_method="hist",
                            subsample=0.8)
    raise ValueError(model)


GRIDS = {
    "OLS": {},
    "Ridge": {"model__alpha": list(np.logspace(-2, 3, 12))},
    "Lasso": {"model__alpha": list(np.logspace(-3, 0, 10))},
    "RandomForest": {"model__max_depth": [2, 4], "model__min_samples_leaf": [3, 8]},
    "GradientBoosting": {"model__n_estimators": [50, 150], "model__learning_rate": [0.03, 0.1], "model__max_depth": [1, 2]},
    "XGBoost": {"model__n_estimators": [50, 150], "model__learning_rate": [0.03, 0.1], "model__max_depth": [1, 2]},
}


def _pipeline(model):
    from sklearn.impute import SimpleImputer
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import StandardScaler
    return Pipeline([("impute", SimpleImputer(strategy="median", keep_empty_features=True)),
                     ("scale", StandardScaler()), ("model", _estimator(model))])


def _skl_predict(model, tr, x_t, feats, target, state, tune):
    """Fit on training rows only (imputer, scaler, hyperparameter search all inside), predict one row."""
    from sklearn.model_selection import GridSearchCV, TimeSeriesSplit
    pipe = _pipeline(model)
    grid = GRIDS[model]
    if grid and (tune or state.get("params") is None):
        n_splits = int(min(4, max(2, len(tr) // 6)))
        gs = GridSearchCV(pipe, grid, cv=TimeSeriesSplit(n_splits=n_splits), scoring="neg_mean_squared_error", n_jobs=1)
        gs.fit(tr[feats], tr[target])
        state["params"] = gs.best_params_
    if grid:
        pipe.set_params(**state["params"])
    pipe.fit(tr[feats], tr[target])
    return float(pipe.predict(x_t[feats])[0])


# ------------------------------------------------------------------ time-series models (SARIMAX, Prophet)
def _ts_inputs(df, pos, target, exog_cols, variant, gap, min_train):
    """Training endog/exog for forecasting row `pos`. Labels at positions >= pos - gap are hidden. Returns None if
    there are too few labels."""
    sub = df.iloc[: pos + 1]
    endog = sub[target].copy()
    endog.iloc[max(pos - gap, 0):] = np.nan
    if variant == "exclude":
        endog[in_pandemic(sub.index)] = np.nan
    valid = endog.notna().to_numpy()
    if valid.sum() < min_train:
        return None
    first, last = int(np.argmax(valid)), int(len(valid) - 1 - np.argmax(valid[::-1]))
    X = sub[exog_cols].copy() if exog_cols else pd.DataFrame(index=sub.index)
    if variant == "dummy":
        X["_pandemic"] = in_pandemic(sub.index).astype(float)
        X.iloc[last + 1:, X.columns.get_loc("_pandemic")] = 0.0      # forecast months are not pandemic
    if X.shape[1]:
        tr_mask = valid.copy()
        med = X[tr_mask].median().fillna(0.0)
        X = X.fillna(med)
        mu, sd = X[tr_mask].mean(), X[tr_mask].std(ddof=0).replace(0, 1.0).fillna(1.0)
        X = (X - mu) / sd
    return endog, X, first, last


def _sarimax_predict(df, pos, target, exog_cols, params, variant, gap, min_train):
    from statsmodels.tsa.statespace.sarimax import SARIMAX
    got = _ts_inputs(df, pos, target, exog_cols, variant, gap, min_train)
    if got is None:
        return np.nan
    endog, X, first, last = got
    y = endog.iloc[first: last + 1]
    ex_tr = X.iloc[first: last + 1] if X.shape[1] else None
    ex_fc = X.iloc[last + 1: pos + 1] if X.shape[1] else None
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        mod = SARIMAX(y.to_numpy(), exog=None if ex_tr is None else ex_tr.to_numpy(), order=params, trend="c")
        res = mod.fit(disp=False, maxiter=200)
        fc = res.forecast(steps=pos - last, exog=None if ex_fc is None else ex_fc.to_numpy())
    return float(np.asarray(fc)[-1])


def _prophet_predict(df, pos, target, exog_cols, params, variant, gap, min_train):
    from prophet import Prophet
    for name in ("cmdstanpy", "prophet"):
        logging.getLogger(name).setLevel(logging.ERROR)
    got = _ts_inputs(df, pos, target, exog_cols, variant, gap, min_train)
    if got is None:
        return np.nan
    endog, X, first, last = got
    valid = endog.notna().to_numpy()
    idx = np.where(valid)[0]
    d = pd.DataFrame({"ds": endog.index[idx], "y": endog.iloc[idx].to_numpy()})
    for c in X.columns:
        d[c] = X[c].to_numpy()[idx]
    m = Prophet(yearly_seasonality=False, weekly_seasonality=False, daily_seasonality=False, uncertainty_samples=0,
                changepoint_prior_scale=params, n_changepoints=int(min(5, max(1, len(d) // 6))))
    for c in X.columns:
        m.add_regressor(c, standardize=False)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        m.fit(d)
        row = pd.DataFrame({"ds": [df.index[pos]]})
        for c in X.columns:
            row[c] = X[c].to_numpy()[pos]
        return float(m.predict(row)["yhat"].iloc[0])


def _ts_tune(fn, grid, df, pos, target, exog_cols, variant, gap, min_train, k_inner=6):
    """Pick the setting with the lowest squared error over the last k_inner forecastable training months, each
    forecast using only data before it (an inner expanding-window split on the training window)."""
    cand = [u for u in range(pos - gap - 1, 0, -1)
            if pd.notna(df[target].iloc[u]) and not (variant == "exclude" and in_pandemic(df.index[[u]])[0])][:k_inner]
    if not cand:
        return grid[0]
    best, best_sse = grid[0], np.inf
    for p in grid:
        sse = 0.0
        for u in cand:
            try:
                f = fn(df, u, target, exog_cols, p, variant, gap, min_train)
            except Exception:
                f = np.nan
            sse += (f - df[target].iloc[u]) ** 2 if np.isfinite(f) else 1e6
        if sse < best_sse:
            best, best_sse = p, sse
    return best


# ------------------------------------------------------------------ one forecast, and the walk-forward loop
def forecast_month(df, t, target, spec, model, variant="exclude", state=None, gap=1, min_train=12, tune=False):
    """Forecast month t. Requires nothing about the target at t (so it also serves live forecasts)."""
    state = {} if state is None else state
    pos = int(df.index.get_loc(t))
    if model in TS_MODELS:
        cols = list(spec["exog"])            # own history enters through ARMA / the trend, not as lag columns
        fn, grid = (_sarimax_predict, SARIMAX_ORDERS) if model == "SARIMAX" else (_prophet_predict, PROPHET_CPS)
        if tune or state.get("params") is None:
            state["params"] = _ts_tune(fn, grid, df, pos, target, cols, variant, gap, min_train)
        return fn(df, pos, target, cols, state["params"], variant, gap, min_train)
    tr = df.iloc[: max(pos - gap, 0)]
    tr = tr[tr[target].notna()]
    feats0 = list(spec["ar"]) + list(spec["exog"])
    if variant == "exclude":
        tr = tr[~in_pandemic(tr.index)]
    if len(tr) < min_train:
        return np.nan
    if model == "mean":
        out = float(tr[target].mean())
        return out
    x_t = df.loc[[t], feats0].copy()
    feats = list(feats0)
    if variant == "dummy":
        tr = tr.assign(_pandemic=in_pandemic(tr.index).astype(float))
        x_t["_pandemic"] = 0.0
        feats.append("_pandemic")
    return _skl_predict(model, tr, x_t, feats, target, state, tune)


def naive_series(df, base):
    """Last published value of the target, as known on the forecast date (shutdown months fall back to lag 2)."""
    stem = AR_STEM[base]
    return df[f"{stem}_l1"].fillna(df[f"{stem}_l2"])


def walk_forward(df, target, spec, model, test_start=TEST_START, test_end=None, variant="exclude", gap=1, min_train=12,
                 retune_every=6):
    """Expanding-window one-step forecasts for every month in the test window that has an observed target."""
    df = df.sort_index()
    end = pd.Timestamp(test_end) if test_end is not None else df.index.max()
    state, out, k = {}, {}, 0
    for t in df.index[(df.index >= pd.Timestamp(test_start)) & (df.index <= end)]:
        if pd.isna(df.at[t, target]):
            continue
        try:
            f = forecast_month(df, t, target, spec, model, variant, state, gap, min_train, tune=(k % retune_every == 0))
        except Exception as e:                     # a failed fit loses that month for this model only
            warnings.warn(f"{model} failed at {t.date()}: {e}")
            f = np.nan
        k += 1
        hist = df[target].iloc[: max(int(df.index.get_loc(t)) - gap, 0)].dropna()
        if np.isfinite(f) and len(hist) > 3 and abs(f - hist.mean()) > BLOWUP_SD * max(hist.std(), 1e-9):
            warnings.warn(f"{model} gave a numerically unstable forecast at {t.date()} ({f:.2f}); counted as a failed month")
            f = np.nan
        if np.isfinite(f):
            out[t] = f
    return pd.Series(out, dtype=float)


def available_models():
    """Models whose libraries import in this environment (Prophet and XGBoost are the usual troublemakers)."""
    ok = list(SKL_MODELS[:5]) + ["SARIMAX", "Ridge-P2"]
    for name, mod in (("XGBoost", "xgboost"), ("Prophet", "prophet")):
        try:
            __import__(mod)
            ok.append(name)
        except Exception as e:
            warnings.warn(f"{name} unavailable ({type(e).__name__}); skipping it")
    return ok


def ridge_phase2(df, target, spec, variant, test_start=TEST_START):
    """Phase 2's own walk-forward ridge (RidgeCV with leave-one-out), for continuity with reports/tables/08."""
    return walk_forward_forecast(df, target, list(spec["ar"]) + list(spec["exog"]), test_start, train_pandemic=variant)


# ------------------------------------------------------------------ the run plan
def plan(models):
    """(set_name, model) pairs to run for every target / date / pandemic variant / vintage-first.
    Core: every family on AR+public and AR+public+FSBI (the ablation). History-only models on AR.
    Robustness: NSA FSBI set, and wide candidate pools (feature choice inside CV)."""
    p = [("-", "naive"), ("-", "mean")]
    for m in ("Ridge", "SARIMAX", "Prophet", "Ridge-P2"):
        if m in models:
            p.append(("AR", m))
    for m in models:
        if m in ("naive", "mean"):
            continue
        for s in ("AR+public", "AR+public+FSBI"):
            p.append((s, m))
    for m in ("Ridge", "Lasso", "GradientBoosting"):
        if m in models:
            p.append(("AR+public+FSBI(NSA)", m))
    for m in ("Ridge", "Lasso", "RandomForest"):
        if m in models:
            p += [("WIDE-noFSBI", m), ("WIDE+FSBI", m)]
    return list(dict.fromkeys(p))
