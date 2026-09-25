"""
Phase 1, step 9 (used in Phase 3): choosing feature columns and scaling them WITHOUT leaking the future.

Nothing in data/processed/ is scaled or imputed. Scaling and imputation are fitted on the training rows of each
fold only, because fitting them on all rows first lets test-period information (means, spreads, pandemic extremes)
leak into training. See docs/scaling_note.md.

Typical use in a notebook or model script:

    from preprocess import load_table, feature_columns, walk_forward_splits, make_preprocessor
    df = load_table("cpi")                                   # features_cpi_day05.csv, indexed by target month
    X_cols = feature_columns("cpi", baseline_only=True)      # dictionary-driven: drops leakage-flagged features
    y = df["y_cpiaucsl_mom_first"]
    for train_idx, test_idx in walk_forward_splits(df.index, min_train=36):
        pre = make_preprocessor().fit(df.iloc[train_idx][X_cols])       # fitted on training rows only
        Xtr, Xte = pre.transform(df.iloc[train_idx][X_cols]), pre.transform(df.iloc[test_idx][X_cols])
        ...

Run `python src/preprocess.py` to execute the built-in self-test (fit-on-train-only and split-gap checks).
"""
from pathlib import Path

import numpy as np
import pandas as pd

TABLES = {"cpi": "features_cpi_day05", "pce": "features_pce_day19"}
ROOT = Path(__file__).resolve().parents[1]


def _processed(root=None):
    return Path(root or ROOT) / "data" / "processed"


def load_table(key, root=None):
    """Load a feature table ('cpi' or 'pce', or the file stem) indexed by target month t."""
    stem = TABLES.get(key, key)
    return pd.read_csv(_processed(root) / f"{stem}.csv", parse_dates=["date", "origin_date"]).set_index("date")


def load_dictionary(root=None):
    return pd.read_csv(_processed(root) / "feature_dictionary.csv")


def target_columns(key, root=None):
    d = load_dictionary(root)
    return d[(d.table == TABLES.get(key, key)) & (d.family == "target")]["column"].tolist()


def feature_columns(key, baseline_only=True, sa="all", families=None, exclude_families=None,
                    exclude_columns=("month_of_year",), min_share=0.90, root=None):
    """Feature names for a table, chosen from feature_dictionary.csv.

    baseline_only   drop features flagged leakage_risk = high (use_in_baseline = no)
    sa              'all' keeps everything; 'nsa_only' drops features built from seasonally adjusted FSBI series
                    (the robustness set: sa_revision_risk = yes are removed)
    families        keep only these families (e.g. ["FSBI NSA", "PCE/CPI lag"]); None = all
    exclude_families  drop these families (e.g. ["FSBI sector", "FSBI breadth"])
    exclude_columns month_of_year is excluded by default: it is a category (one-hot encode it), not a number
    min_share       drop features that are blank in more than (1 - min_share) of months
    """
    d = load_dictionary(root)
    d = d[(d.table == TABLES.get(key, key)) & (~d.family.isin(["target", "id"]))]
    if baseline_only:
        d = d[d.use_in_baseline == "yes"]
    if sa == "nsa_only":
        d = d[d.sa_revision_risk != "yes"]
    if families is not None:
        d = d[d.family.isin(families)]
    if exclude_families:
        d = d[~d.family.isin(exclude_families)]
    d = d[~d.column.isin(exclude_columns) & (d.share_nonblank >= min_share)]
    return d["column"].tolist()


def walk_forward_splits(index, min_train=36, step=1, gap=1):
    """Expanding-window splits over rows ordered by target month. Yields (train_positions, test_positions).

    gap = number of rows left out between the last training row and the test row. Default 1 because when the
    forecast for month t is made, the target for month t-1 may only just have been published (CPI: about day 12 of
    the month after t-1; PCE: about day 29), so a model trained for forecasting month t cannot yet use month t-1's
    label. Use gap=2 for a stricter test, or if targets are first-release values that arrive later than assumed.
    """
    n = len(index)
    pos = np.arange(n)
    for test in range(min_train + gap, n, step):
        yield pos[: test - gap], pos[test: test + 1]


def make_preprocessor(impute="median", scale="standard"):
    """Imputer + scaler as one scikit-learn pipeline. Always call .fit on TRAINING rows only.
    impute: 'median' | 'mean' | None;  scale: 'standard' | 'robust' | None
    ('robust' uses median and IQR, which is less swayed by the 2020-2022 extremes.)"""
    from sklearn.impute import SimpleImputer
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import RobustScaler, StandardScaler
    steps = []
    if impute:
        steps.append(("impute", SimpleImputer(strategy=impute, keep_empty_features=True)))
    if scale:
        steps.append(("scale", StandardScaler() if scale == "standard" else RobustScaler()))
    return Pipeline(steps)


# ------------------------------------------------------------------ self-test
def selftest(root=None, verbose=True):
    """Checks that the scaler is fitted on training rows only and that splits keep the required gap.
    Returns a list of (name, passed, detail)."""
    out = []
    df = load_table("cpi", root)
    cols = feature_columns("cpi", baseline_only=True, root=root)
    out.append(("feature_columns returns features and none flagged high leakage",
                len(cols) > 20 and not (set(cols) & set(load_dictionary(root).query("leakage_risk == 'high'").column)),
                f"{len(cols)} columns"))

    tr, te = np.arange(40, 76), np.arange(76, 90)
    X = df[cols]
    pre = make_preprocessor().fit(X.iloc[tr])
    Xte = pre.transform(X.iloc[te])
    # (a) the fitted mean equals the mean of the TRAINING window (after imputing), not the full-sample mean
    mu_train = pre.named_steps["impute"].transform(X.iloc[tr]).mean(axis=0)
    mu_all = pre.named_steps["impute"].transform(X).mean(axis=0)
    fitted = pre.named_steps["scale"].mean_
    ok_train = np.max(np.abs(fitted - mu_train)) < 1e-8 * (1 + np.max(np.abs(mu_train)))
    differs = np.max(np.abs(mu_train - mu_all)) > 1e-6
    out.append(("scaler mean equals the training-window mean (not the full-sample mean)", bool(ok_train and differs), ""))
    # (b) changing the test rows cannot change what was fitted
    X2 = X.copy(); X2.iloc[te] = X2.iloc[te] * 1000 + 7
    pre2 = make_preprocessor().fit(X2.iloc[tr])
    out.append(("fitted parameters do not depend on test rows",
                np.allclose(pre.named_steps["scale"].mean_, pre2.named_steps["scale"].mean_) and
                np.allclose(pre.named_steps["scale"].scale_, pre2.named_steps["scale"].scale_), ""))
    out.append(("transformed training rows are centred (mean ~0)",
                float(np.abs(pre.transform(X.iloc[tr]).mean(axis=0)).max()) < 1e-6, ""))
    out.append(("no NaN left after imputing", not np.isnan(Xte).any(), ""))

    # walk-forward splits: train strictly before test, with the gap, and expanding
    splits = list(walk_forward_splits(df.index, min_train=36, gap=1))
    ok_split = all(a.max() + 2 == b.min() and len(a) >= 36 for a, b in splits) and \
        all(len(splits[i][0]) < len(splits[i + 1][0]) for i in range(len(splits) - 1))
    out.append(("walk-forward splits leave a 1-row gap and expand", ok_split, f"{len(splits)} splits"))
    if verbose:
        for name, ok, detail in out:
            print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  ({detail})" if detail else ""))
    return out


if __name__ == "__main__":
    print("Self-test")
    res = selftest()
    if not all(ok for _, ok, _ in res):
        raise SystemExit("Self-test FAILED")
