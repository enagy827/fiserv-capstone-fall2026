# CLAUDE.md: Fiserv capstone handoff (Phase 3 onward)

Read this first, before touching anything. Then read `README.md` (how to run things), `reports/eda_report.md` (what Phase 2 found) and `docs/quality_report.md` (what's in the data). This file holds the context that lives outside the code: the project, the decisions already made, the decisions still open, and the rules that keep the results honest.

History: Emma wrote the Phase 1 version on Sep 25, 2026. Manasi updated it at the Phase 2 handoff on Oct 1, 2026. Phase 1 (data) and Phase 2 (EDA) are done. Phase 3 (modeling) is what's being handed over.

## 1. The project

This is a Georgia Tech QCF capstone with Fiserv: a 4-person team over 15 weeks (Aug 24 to Dec 6, 2026). The weekly Fiserv update is on Fridays, 3:30 to 4:00 pm ET, with team prep from 3:00 to 3:30.

The goal, from Fiserv's outline:

1. Establish whether the Fiserv Small Business Index (FSBI) is a good leading predictor of PCE and CPI.
2. If it is, design and simulate trading strategies on it, using traditional assets and prediction markets such as ForecastEx, Kalshi and Polymarket.

Goal 1 gates goal 2. A rigorous negative result ("FSBI does not beat a naive forecast") is an acceptable finding, as long as it's documented honestly.

The team plan follows Fiserv's outline only, which has 7 phases. Don't add phases, tasks or deadlines of your own. Suggestions are fine if they're labeled as suggestions.

## 2. The phase being handed off

| Phase | Dates (2026) | Deliverable (from Fiserv's outline) |
|---|---|---|
| 3. Model Development for PCE Prediction | Sep 28 to Sun Oct 18 | Final PCE forecasting model with evaluation metrics and justification |

Phase 3 scope from the outline:
- baseline regression (Linear, Ridge, Lasso)
- time series models (ARIMA/SARIMA/Prophet)
- ML and ensembles (Random Forest, XGBoost, Gradient Boosting)
- optional LSTM
- hyperparameter tuning with time-series cross-validation
- evaluation with RMSE, MAE and R²
- selecting the best model

Later phases, for context: 4 trading strategy and simulation (Oct 19 to Nov 1), 5 performance evaluation (Nov 2 to 15), 6 dashboard (Nov 16 to 29), 7 final report (Nov 30 to Dec 6).

## 3. Setup

The data isn't in git. `data/` is gitignored because Fiserv's terms of use are unconfirmed and the files are large.

1. Get a copy of the team's `data/` folder (shared privately, not through GitHub) and drop it into the repo root. It's the FSBI download of Sep 24, 2026 plus the FRED pull `2026-09-24b`. Phase 1 and Phase 2 were both validated on it.
2. Install with `pip install -r requirements.txt`. On Windows, if scipy or scikit-learn is blocked by "Application Control policy", use the conda command in the README.
3. Run `python run_all.py`. It should end with **47 validation checks passing**.
4. Optionally, rebuild the EDA with `jupytext --to ipynb notebooks/02_eda.py`, then run `notebooks/02_eda.ipynb` top to bottom (about 90 seconds). It regenerates everything in `reports/`.

Never commit API keys: keep `FRED_API_KEY` in an environment variable only. Never commit anything under `data/`.

Git: as of Oct 1 the Phase 2 work is on the branch `phase2-eda` and hasn't been merged into `main` yet. Check whether it's been merged before you branch off.

## 4. Files you'll actually use

**From Phase 1 (data):**
- `data/processed/features_pce_day19.csv` has one row per target month, with the forecast made on the 19th of the following month. CPI and retail sales for month t are public by then. Targets: PCE spending, PCEPI, core PCEPI.
- `data/processed/features_cpi_day05.csv` is the same, made on the 5th. Targets: CPI and core CPI. Phase 2 also joined the PCE targets onto it to test an earlier PCE forecast date (see section 7).
- `data/processed/feature_dictionary.csv` lists every column with its family, timing rule, `leakage_risk`, `use_in_baseline`, `sa_revision_risk` and share filled. Select columns through it rather than by name.
- `src/preprocess.py` provides `load_table`, `feature_columns`, `walk_forward_splits` and `make_preprocessor`.
- Targets come in `_first` (as first published) and `_latest` (revised) versions.

**From Phase 2 (EDA):**
- `reports/eda_report.md` holds the findings and the Phase 3 recommendations. The team also has the Phase 2 slides, script and a shared report doc.
- `reports/tables/*.csv` has every number in the report, numbered by section. `08_benchmarks.csv` contains the baseline errors Phase 3 has to beat.
- `src/eda_helpers.py` has evaluation code you can reuse directly:
  - `walk_forward_forecast(df, target, feats, test_start, gap=1, train_pandemic="exclude"|"dummy")` makes expanding-window one-step forecasts. With `feats=[]` it forecasts the training mean; otherwise it fits ridge with the imputer, scaler and penalty fitted on training rows only. **It is ridge-only.** For other models, generalize it to take a model factory (suggestion).
  - `dm_test(e1, e2)` is a Diebold-Mariano test with the small-sample correction. A negative statistic means model 1 is better.
  - `rmse`, `mae`, `block_bootstrap_corr`, `partial_corr` and `chow_test`.
- `notebooks/02_eda.py` is the notebook source and `02_eda.ipynb` the executed copy. Edit the `.py` and regenerate.

## 5. Rules that must not be broken

These are the mistakes prior teams made. Every result should survive them.

- **No look-ahead.** A feature may only use information public on the forecast date. The feature tables already enforce this. If you engineer new features, lag them using `release_calendar.csv` and add a validation check. Never forward-fill across the Oct 2025 gap (no BLS release during the shutdown).
- **Fit everything on training rows only.** That covers scalers, imputers, feature selection, PCA and hyperparameter search, all inside each walk-forward fold. Phase 2's feature screen used the full test window, so **Phase 3 must redo the feature choice inside CV**.
- **Respect the leakage flags.** Use `feature_columns(..., baseline_only=True)`. In the day-5 table, month-t real-sales and implied-price features contain CPI(t) before it's published.
- **Compare against the right benchmarks.** "Same as last month" is the minimum, and for monthly targets it's weak: the training mean beats it by 10 to 29% on every target (Phase 2, table 08). A model only counts if it beats the best model without FSBI on the same months:
  - history plus public data on day 19 (RMSE 0.161 for PCE spending MoM, 0.091 for PCEPI MoM)
  - the training mean for core PCEPI MoM (0.092)
  - the mean or history on day 5
- **Score every model on the same months.** Drop months where any model can't forecast, so comparisons stay like-for-like.
- **Use stationary transforms.** Correlate and model growth rates, not levels. FSBI YoY also fails a stationarity test in this sample, so treat YoY correlations with suspicion.
- **Watch the sample size.** There are about 75 usable months and about 36 test months from Jul 2023, and 2020 to 2022 is pandemic-distorted. Prefer small, regularized models. Report results with and without the pandemic rows, and don't rank models on tiny differences: use the DM test.
- **Seasonally adjusted FSBI gets revised.** Report results with and without SA features (`sa="nsa_only"` gives the robustness set).
- **Don't edit raw files.** New data pulls go into new dated folders.

## 6. What Phase 2 found (details in `reports/eda_report.md`)

On the current data, FSBI doesn't lead monthly PCE or CPI once you control for what's public on the forecast date.

- **Out of sample, adding FSBI never lowered RMSE.** That holds for all 8 combinations of target (PCE spending, PCEPI, core PCEPI, CPI, core CPI) and forecast date (day 5, day 19). Two were significantly worse (DM p < 0.10).
- **Partial correlations of FSBI with each target are about 0** after controlling for the target's own lags and public data. On day 19, retail sales correlates 0.88 with PCE spending and CPI correlates 0.87 with PCEPI, so they already carry what FSBI would.
- **YoY correlations of 0.6 to 0.9 are a shared trend, not a lead.** They're flat from lag 0 to lag 6.
- **The monthly link has faded.** The rolling correlation with PCE spending MoM went from 0.31 (window ending Jun 2024) to 0.04 (Aug 2026).
- **There's a likely level break in Jan 2026.** FSBI YoY minus PCE YoY went from −2.1 to −4.6 pp, which is significant but based on only 7 months.
- **Feature families.** Sectors (+25% RMSE) and lags, moving averages and changes (+14%) make forecasts worse. The 3-column FSBI core costs about 1%.
- **How the pandemic is handled matters.** Keeping pandemic rows with a dummy helped history plus public data in 7 of 8 cases, but hurt PCE spending on day 19 (0.161 to 0.216).

## 7. Decisions (Phase 2 recommendations; confirm with the team)

These were the open decisions in the Phase 1 version of this file.

| Decision | Recommendation | Status |
|---|---|---|
| PCE target | Core PCEPI MoM primary, PCE spending MoM secondary | Recommended; team to confirm (there's a comment on this in the shared report doc) |
| Target form | Month over month | Recommended |
| Surprise vs consensus | Not yet: no consensus history in the repo | Open; test only if a free source turns up |
| First release or latest | Score on first release, report latest as a robustness check | Recommended |
| Forecast date | Day 19 (outline) and day 5 (suggestion: FSBI's lead is largest there) | Recommended |
| Features | About 10: own lags 1 to 3, public data (CPI, core CPI, retail sales MoM), FSBI core (sales MoM SA, transactions MoM SA, sales YoY NSA) | Recommended; reselect inside CV |
| National or panel | National. Sector series hurt forecasts. A sector-to-PCE-services bridge is the only panel idea with any signal, and it's low priority | Recommended |
| Pandemic handling | Test drop vs dummy inside CV | Open |

## 8. Suggested Phase 3 plan (a suggestion, not part of Fiserv's outline)

The outline's model list stays. The core of the deliverable is the **ablation**, because that's what answers goal 1. For each target and forecast date:

1. **Benchmarks:** naive, training mean, history (AR).
2. **History plus public data:** the best model without FSBI.
3. **History plus public data plus FSBI core:** does FSBI add anything?

Then run each model family from the outline on sets 2 and 3:
- linear: OLS, Ridge, Lasso
- time series: SARIMAX with exogenous regressors, Prophet
- trees: Random Forest, XGBoost, Gradient Boosting
- an LSTM only if there's time; with about 75 rows it will overfit

Tune with an inner time-series split inside each training window. Report:
- RMSE and MAE
- out-of-sample R² measured against the training mean (1 − SSE_model / SSE_mean), since a plain R² on the test set is misleading here
- the DM p-value against the best model without FSBI

Robustness runs: `sa="nsa_only"`, `_latest` targets, and pandemic dropped vs dummy.

If FSBI still adds nothing, that's the honest answer to goal 1, and the "best model" for Phase 4 is the best model without FSBI. Say so plainly in the deliverable.

## 9. Open questions with Fiserv

| Question | Answer |
|---|---|
| FSBI publication day | **Answered Sep 25: the 1st of the following month.** `FSBI_LAG_DAYS = 3` in `src/build_monthly_national.py` and the docs still call it an assumption; update them. No feature changes, since both forecast dates fall after day 3. |
| Real FSBI: deflator, publication timing, revisions, how Oct 2025 was filled | pending |
| SpendTrend access, format, date range | pending (Fiserv said he'd follow up) |
| Terms of use / citation requirements | pending. This decides whether `data/` and the Phase 2 figures (which plot FSBI values) can stay in git. |
| History extension back to Jan 2006; full NAICS 6 history | pending. **The most valuable item:** it would roughly triple the sample. |
| State sales weights | pending |
| Did the Jan 2026 outlet-count update shift the index level relative to national spending? (new in Phase 2) | to ask Oct 2 |
| Is any FSBI series available before the 1st, such as a flash or weekly series? (new in Phase 2) | to ask Oct 2 |

## 10. Loose ends

- The manual web spot check of the values in `data/processed/spot_check_sample.csv` against the FSBI and FRED sites still hasn't been done.
- Update `docs/quality_report.md` and the FSBI lag constant once the timing answers are in.
- Merge `phase2-eda` into `main`, via a pull request so the team can review it.

## 11. Lessons from prior teams (same Fiserv problem, earlier cohorts)

**Team 2** (core PCE and CPI with national FSBI; Lasso, RF, XGBoost):
- FSBI helped inconsistently, and every model lost to the naive forecast (naive MAE about 0.12 pp).
- Bugs: the prediction table was off by one month, "first release" was actually revised data, there was a forward-fill across Oct 2025, correlations were computed on levels, and API keys were hard-coded.
- What's reusable: the ablation design.

**Team 3** (headline CPI):
- Only SARIMAX edged out the naive forecast (RMSE 0.320 vs 0.350). The tree models overfit, and trading on the signal lost money after costs.
- Mistakes: early backtests traded on the actual CPI surprise (look-ahead), and the scaler was fit before CV.
- What's reusable: the walk-forward bake-off, the honest-vs-oracle backtest toggle, and the Streamlit dashboard.

## 12. Working conventions

- **Where code goes.** Put new analysis code in `src/` as scripts, or in `notebooks/` for exploration. Number notebooks by run order, not by phase: `02_eda`, then for example `03_modeling`. Keep notebooks re-runnable top to bottom. Shared code (evaluation, splits) belongs in `src/` so later phases can import it, since the phases build on each other.
- **Outputs.** Save figures to `reports/figures/` and tables to `reports/tables/`.
- **New features.** If you add or change features, update `src/build_features.py` and let `feature_dictionary.csv` regenerate. Add a validation check for anything timing-related.
- **Writing findings.** Write in plain language, give each number with where it came from, and say when something is an assumption.
- **Keep docs current.** Update `README.md` and this file when decisions get made.
