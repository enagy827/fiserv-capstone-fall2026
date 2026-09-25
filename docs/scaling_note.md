# Scaling and imputation note (Phase 1, step 9)

**Decision: the saved datasets are not scaled and not imputed.** `data/processed/features_*.csv` hold raw percentages, index levels and rates, with blanks left as blanks. Scaling and imputation are done in Phase 3, inside each training fold, with `src/preprocess.py`.

## Why

Fitting a scaler (or a median imputer) on the whole history before splitting into training and test periods leaks information from the test period into training: the mean and spread it learns include test-period values. With only about 75 usable months, and a 2020-2022 pandemic stretch with extreme values, the effect can be large enough to flatter a model. One prior team's review flagged exactly this. The rule here: every fitted step is fitted on training rows only, then applied unchanged to the test rows.

## What to use

- `make_preprocessor(impute="median", scale="standard")` returns a scikit-learn pipeline. Call `.fit` on the training rows of each fold, then `.transform` on both training and test rows.
- `scale="robust"` (median and interquartile range) is worth trying because the pandemic months would otherwise dominate the mean and standard deviation.
- `walk_forward_splits(index, min_train, gap=1)` gives expanding-window folds that leave a one-row gap between the last training month and the test month. The gap is there because the target for month t-1 may only just be public when the forecast for month t is made (CPI about 12 days after month end, PCE about 29), so a model forecasting month t cannot yet train on month t-1.
- `feature_columns(table, baseline_only=True)` picks columns from `feature_dictionary.csv` and drops anything flagged `leakage_risk = high`. `sa="nsa_only"` gives the set without seasonally adjusted FSBI features.

## What not to scale

- Targets (`y_*`) are percentages already and are left in their natural units so errors are in percentage points.
- `month_of_year` is a category: one-hot encode it, do not scale it. `in_pandemic_window` is 0/1.
- Tree-based models do not need scaling, only the imputation rule (or none: they can handle blanks in some libraries).

## Blank values

Blanks are meaningful (a value not yet published, an October 2025 gap, a series that starts late) and each one is logged in `data/interim/data_quality_log.csv`. Nothing is forward-filled. Missing values are imputed inside the pipeline with training-fold medians, or rows are dropped, as a modeling choice that should be reported.

## Check

`python src/preprocess.py` runs a self-test: the fitted mean equals the training-window mean, changing the test rows does not change what was fitted, and the walk-forward splits keep the gap. `python src/validate.py` runs the same test.
