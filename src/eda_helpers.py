"""
Phase 2 (EDA) helpers: honest out-of-sample comparisons, Diebold-Mariano tests, block-bootstrap correlations.

Used by notebooks/02_eda.ipynb. Phase 3 can reuse walk_forward_forecast and dm_test for the model bake-off.

Rules kept here (see the handoff notes, section 5):
  - every fitted object (imputer, scaler, ridge penalty) is fitted on training rows only, inside each fold
  - a gap of one row between the last training row and the test row (the label for month t-1 may not be
    published yet when month t is forecast)
  - features come from the Phase 1 tables, which already hold only what was public on the forecast date
"""
import numpy as np
import pandas as pd
from scipy import stats

PANDEMIC_START, PANDEMIC_END = pd.Timestamp("2020-03-01"), pd.Timestamp("2022-06-01")
ALPHAS = np.logspace(-2, 3, 30)


def in_pandemic(index):
    idx = pd.DatetimeIndex(index)
    return (idx >= PANDEMIC_START) & (idx <= PANDEMIC_END)


# ------------------------------------------------------------------ forecasting
def walk_forward_forecast(df, target, feats, test_start, test_end=None, gap=1, train_pandemic="exclude",
                          min_train=12):
    """Expanding-window one-step forecasts for every month in [test_start, test_end].

    feats = []        -> forecast is the training-window mean of the target
    feats = [...]     -> ridge regression; imputer, scaler and ridge penalty fitted on training rows only
    train_pandemic    'exclude' drops Mar 2020 - Jun 2022 from every training window;
                      'dummy' keeps those rows and adds a pandemic indicator
    Returns a Series of forecasts indexed by target month (months with no observed target are skipped).
    """
    from sklearn.impute import SimpleImputer
    from sklearn.linear_model import RidgeCV
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    df = df.sort_index()
    test_end = pd.Timestamp(test_end) if test_end is not None else df.index.max()
    out = {}
    pos = {t: i for i, t in enumerate(df.index)}
    for t in df.index[(df.index >= pd.Timestamp(test_start)) & (df.index <= test_end)]:
        if pd.isna(df.at[t, target]):
            continue
        tr = df.iloc[: max(pos[t] - gap, 0)]
        tr = tr[tr[target].notna()]
        f = list(feats)
        if train_pandemic == "exclude":
            tr = tr[~in_pandemic(tr.index)]
        elif train_pandemic == "dummy" and f:
            tr = tr.assign(_pandemic=in_pandemic(tr.index).astype(float))
            f = f + ["_pandemic"]
        if len(tr) < min_train:
            continue
        if not f:
            out[t] = tr[target].mean()
            continue
        x_t = df.loc[[t], feats].copy()
        if "_pandemic" in f:
            x_t["_pandemic"] = 0.0
        model = make_pipeline(SimpleImputer(strategy="median", keep_empty_features=True), StandardScaler(),
                              RidgeCV(alphas=ALPHAS))
        model.fit(tr[f], tr[target])
        out[t] = float(model.predict(x_t[f])[0])
    return pd.Series(out, name=target, dtype=float)


def rmse(e):
    e = np.asarray(e, dtype=float)
    return float(np.sqrt(np.mean(e ** 2)))


def mae(e):
    return float(np.mean(np.abs(np.asarray(e, dtype=float))))


def dm_test(e1, e2, h=1):
    """Diebold-Mariano test of equal squared-error loss, with the Harvey-Leybourne-Newbold small-sample fix.
    Negative statistic = model 1 has lower loss. Returns (stat, two-sided p-value)."""
    d = np.asarray(e1, float) ** 2 - np.asarray(e2, float) ** 2
    n = len(d)
    if n < 8 or np.allclose(d, 0):
        return np.nan, np.nan
    dbar = d.mean()
    gamma = [np.sum((d[k:] - dbar) * (d[: n - k] - dbar)) / n for k in range(h)]
    var = (gamma[0] + 2 * sum(gamma[1:])) / n
    if var <= 0:
        return np.nan, np.nan
    stat = dbar / np.sqrt(var) * np.sqrt((n + 1 - 2 * h + h * (h - 1) / n) / n)
    return float(stat), float(2 * stats.t.sf(abs(stat), df=n - 1))


# ------------------------------------------------------------------ correlation with honest uncertainty
def block_bootstrap_corr(x, y, block=6, reps=2000, seed=0):
    """Pearson correlation with a moving-block bootstrap 90% interval (keeps autocorrelation intact)."""
    m = pd.concat([pd.Series(x), pd.Series(y)], axis=1).dropna().to_numpy()
    n = len(m)
    if n < 2 * block:
        return np.nan, np.nan, np.nan, n
    r = np.corrcoef(m[:, 0], m[:, 1])[0, 1]
    rng = np.random.default_rng(seed)
    starts = np.arange(n - block + 1)
    nb = int(np.ceil(n / block))
    rs = np.empty(reps)
    for i in range(reps):
        idx = np.concatenate([np.arange(s, s + block) for s in rng.choice(starts, nb)])[:n]
        b = m[idx]
        rs[i] = np.corrcoef(b[:, 0], b[:, 1])[0, 1]
    lo, hi = np.nanpercentile(rs, [5, 95])
    return float(r), float(lo), float(hi), n


def residualize(y, X):
    """Residual of y after OLS on X (with intercept), on rows where everything is present."""
    d = pd.concat([y.rename("_y"), X], axis=1).dropna()
    A = np.column_stack([np.ones(len(d)), d.drop(columns="_y").to_numpy()])
    beta, *_ = np.linalg.lstsq(A, d["_y"].to_numpy(), rcond=None)
    return pd.Series(d["_y"].to_numpy() - A @ beta, index=d.index)


def partial_corr(df, x, y, controls, **kw):
    """Correlation of x and y after removing what `controls` explain in each (same rows for both)."""
    d = df[[x, y] + list(controls)].dropna()
    rx = residualize(d[x], d[controls]) if controls else d[x] - d[x].mean()
    ry = residualize(d[y], d[controls]) if controls else d[y] - d[y].mean()
    return block_bootstrap_corr(rx, ry, **kw)


def chow_test(y, X, break_date):
    """Chow F-test for a change in an OLS relationship at break_date. Returns (F, p, n_before, n_after)."""
    d = pd.concat([y.rename("_y"), X], axis=1).dropna()
    k = X.shape[1] + 1

    def ssr(part):
        A = np.column_stack([np.ones(len(part)), part.drop(columns="_y").to_numpy()])
        beta, *_ = np.linalg.lstsq(A, part["_y"].to_numpy(), rcond=None)
        return float(np.sum((part["_y"].to_numpy() - A @ beta) ** 2))

    a, b = d[d.index < break_date], d[d.index >= break_date]
    if len(a) <= k or len(b) <= k:
        return np.nan, np.nan, len(a), len(b)
    s_p, s_a, s_b = ssr(d), ssr(a), ssr(b)
    F = ((s_p - s_a - s_b) / k) / ((s_a + s_b) / (len(d) - 2 * k))
    return float(F), float(stats.f.sf(F, k, len(d) - 2 * k)), len(a), len(b)
