# CLAUDE.md: Fiserv capstone handoff (Phase 6 onward)

Read this first, before touching anything. Then read `README.md` (how to run things), `reports/trading_report.md` (what Phase 4 found), `reports/modeling_report.md` (Phase 3), `reports/eda_report.md` (Phase 2) and `docs/quality_report.md` (what's in the data). This file holds the context that lives outside the code: the project, the decisions already made, the decisions still open, and the rules that keep the results honest.

History: Emma wrote the Phase 1 version on Sep 25, 2026. Manasi updated it at the Phase 2 handoff on Oct 1, 2026. Neha prepared the Phase 3 version (draft Oct 2, 2026). Vidhi added Phase 4 on Oct 9, 2026. Updated Oct 14, 2026 for the Phase 4 redo Fiserv asked for on Oct 13 (section 6d). Manasi added Phase 5 on Nov 8, 2026 (section 6e). Vidhi started Phase 6 on Nov 14, 2026, Manasi extended it on Nov 22 and Emma on Nov 23 (section 6f). Phases 1 to 5 (data, EDA, modeling, trading strategy and simulation, performance evaluation) are done and run on the real data; pull requests #1 to #14 are merged into `main` (Phase 5 was #14, merged Nov 22). Phase 6 is on the `phase6-emma` branch, which contains `phase6-dashboard` and `phase6-manasi`. Phase 5's fresh-data paper trade covers Aug and Sep 2026 so far (section 6e). Two decisions made by Emma on Oct 13 (section 6d: fixed simple models instead of Phase 3's selection rule, and the targets for each strategy set) are used in every committed Phase 4 and 5 table; if the team disagrees, re-run without `--rule fixed`.

## 1. The project

This is a Georgia Tech QCF capstone with Fiserv: a 4-person team over 15 weeks (Aug 24 to Dec 6, 2026). The weekly Fiserv update is on Fridays, 3:30 to 4:00 pm ET, with team prep from 3:00 to 3:30.

The goal, from Fiserv's outline:

1. Establish whether the Fiserv Small Business Index (FSBI) is a good leading predictor of PCE and CPI.
2. If it is, design and simulate trading strategies on it, using traditional assets and prediction markets such as ForecastEx, Kalshi and Polymarket.

Goal 1 gates goal 2. A rigorous negative result ("FSBI does not beat a naive forecast") is an acceptable finding, as long as it's documented honestly.

The team plan follows Fiserv's outline only, which has 7 phases. Don't add phases, tasks or deadlines of your own. Suggestions are fine if they're labeled as suggestions.

## 2. The phases

Phase 3 (modeling) is covered in section 6b, Phase 4 (trading) in section 6c and the Oct 13 Phase 4 redo in section 6d. Phase 5 is in section 6e. The current phase is Phase 6, the dashboard (section 6f).

| Phase | Dates (2026) | Deliverable (from Fiserv's outline) |
|---|---|---|
| 4. Trading Strategy Design & Simulation | Oct 19 to Nov 1 | Trading simulation framework and preliminary performance results (done early, Oct 9; redo in two strategy sets requested Oct 13, due at the Oct 16 update) |
| 5. Performance Evaluation & Sensitivity Analysis | Nov 2 to Nov 15 | Detailed performance analysis and strategy comparison report (done Nov 8) |
| 6. Visualization & Dashboard Development | Nov 16 to Nov 29 | Fully functional interactive dashboard and visual analytics (first version Nov 14; outline items all covered Nov 23) |

Phase 5 scope from the outline:
- evaluate trading performance (ROI, Sharpe ratio, max drawdown, volatility, win/loss ratio)
- compare strategies and benchmark against naive or historical strategies
- analyse sensitivity of outcomes to PCE forecast accuracy
- assess robustness under optimistic and pessimistic PCE scenarios

Phase 6 scope from the outline:
- interactive dashboards (Plotly/Dash or Power BI) showing PCE forecasts vs actuals, FSBI indicators, and trading simulation results and portfolio performance
- visual storytelling elements to support decision-making insights

After that: 7 final report (Nov 30 to Dec 6).

## 3. Setup

The data isn't in git. `data/` is gitignored because Fiserv's terms of use are unconfirmed and the files are large.

1. Get a copy of the team's `data/` folder (shared privately, not through GitHub) and drop it into the repo root. It's the FSBI download of Sep 24, 2026 plus the FRED pull `2026-09-24b`. Phase 1 and Phase 2 were both validated on it.
2. Install with `pip install -r requirements.txt`. On Windows, if scipy or scikit-learn is blocked by "Application Control policy", use the conda command in the README.
3. Run `python run_all.py`. It should end with **47 validation checks passing**.
4. Phase 3 is already run and its tables are in `reports/tables/p3_*.csv` (they are small and not under `data/`). To reproduce: `python src/run_phase3.py --jobs 4` (about 35 minutes on 2 cores), `python src/p3_extras.py`, `python src/validate_phase3.py` (38 checks).
5. Optionally, rebuild the EDA with `jupytext --to ipynb notebooks/02_eda.py`, then run `notebooks/02_eda.ipynb` top to bottom (about 90 seconds). It regenerates everything in `reports/`.
6. Phase 4 needs only `reports/tables/p3_*.csv` (in git) and the market data pull in `data/market/2026-10-08/` (team Drive: Kalshi contracts and quotes, ETF prices). It doesn't need the Phase 1 feature tables. The commands are in the README (about 7 minutes in total, most of it Strategy 3's random-timing test), and `python src/validate_phase4.py` should end with **21 checks passing**. New market pulls (`python src/market_data.py kalshi`, `python src/market_data.py etf`) go into a new dated folder, never over an old one.
7. The Phase 4 redo (section 6d) also needs `data/market/2026-10-13/` (Kalshi CPI and core CPI contracts and quotes; on the team Drive under "Fiserv team A / market") and, for the bonus phase's regional test, `data/fred_raw/2026-10-13_bonus/` (regional CPI, made by `python src/acquire_bonus.py`; still only on Emma's computer as of Oct 14). Checks: `python src/validate_phase3.py --cpi` (38), `python src/run_phase4b_cpi.py --market-dir data/market/2026-10-13` (16), `python src/sector_window.py --prices data/market/2026-10-08/etf_prices.csv` (5).
8. Phase 5 needs only the Oct 8 market folder and the tables in git: `python src/phase5.py --prices ... --kalshi ...` (about 2 minutes; command in the README) should end with **39 checks passing**. Run it after `run_phase4.py` and `sector_tilt.py` with `--rule fixed`.

Never commit API keys: keep `FRED_API_KEY` in an environment variable only. Never commit anything under `data/`.

Git: everything through the Oct 28 strategy reset is merged into `main` (pull requests #1 to #13, including Phase 2, Phase 3, Phase 4, the bonus phase #4, the redo rules #5, the Kalshi parser fix #6, Part 1 #7, Parts 2 and 3 #8 and the reset #13), and so is Phase 5 (#14, Nov 22). Phase 6 is on `phase6-emma` (it includes `phase6-dashboard` and `phase6-manasi`, so those two don't need their own pull requests). Work on a branch and open a pull request into `main`.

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

**From Phase 3 (modeling), details in section 6b:**
- `src/modeling.py` is the shared model library. `forecast_month` forecasts one month with any model, `walk_forward` loops it, `feature_sets` defines the information sets.
- `reports/tables/p3_predictions.csv` has every out-of-sample forecast with the actual value. **Phase 4's backtest input.**
- `reports/tables/p3_04_final_models.csv` names the recommended model per target and forecast date. `p3_05_live_forecast.csv` is its forecast for the newest unpublished month.

**From Phase 4 (trading), details in section 6c:**
- `docs/phase4_spec.md` has the strategy rules and pass/fail criteria, written before the results. Section 4 has the Kalshi data rules, section 5 the Strategy 2 and 3 rules.
- `src/trading.py` is the shared library: predictive distributions (`rolling_scale`, `prob_above`), settlement and fees, the contract engine `run_contracts` (Kelly sizing, caps, drawdown rule), and the Monte Carlo tools (`block_bootstrap`, `skill_dial`, `market_noise`).
- `src/run_phase4.py` runs Strategy 1 (binary contracts) against Kalshi and the stand-in markets. It writes `p4_01` to `p4_05`, two figures (plus `_kalshi` versions) and `reports/p4_results_summary.md`.
- `src/sector_tilt.py` runs Strategy 3 (monthly XLY/XRT vs XLP tilt) and writes `p4_06`, `p4_07` and `p4_03_sector_equity.png`.
- `src/release_check.py` is the Strategy 2 feasibility check and writes `p4_08` and `p4_09`.
- `src/market_data.py` pulls Kalshi and ETF data and has the loaders (`load_kalshi`, `implied_mean`, `load_nowcast`). Its docstring has the schema for a Cleveland Fed nowcast export.
- **Phase 5's main inputs:** `p4_02_summary.csv` (Strategy 1 metrics, bootstrap, verdicts), `p4_06_sector_summary.csv` (Strategy 3), `p4_03_skill_dial.csv` (P&L as forecast error changes) and `p4_04_market_noise.csv`; from the redo, `p4b_06_summary.csv` and `p4b_07_skill_dial.csv` (CPI contracts) and `p4c_02_summary.csv` (sector pairs before CPI).

**From the Phase 4 redo (Oct 13), details in section 6d:**
- `docs/phase4_spec.md` section 12: the decisions, timing and pass/fail criteria for the redo, written before any of it ran.
- `src/run_phase4b_cpi.py` (Part 1, Kalshi CPI market: tests A, B and C) writes `p4b_01` to `p4b_09` and `reports/p4b_results_summary.md`.
- `python src/run_phase3.py --cpi` (Part 2, CPI bake-off) writes `p3_cpi_*` without touching the PCE tables; `modeling_report.md` section 9.
- `src/sector_window.py` (Part 3, FSBI sectors vs ETFs before CPI) writes `p4c_01` to `p4c_03` and `reports/p4c_results_summary.md`.
- Bonus phase (a suggestion): `notebooks/03_bonus_fsbi.ipynb`, `src/bonus_helpers.py`, `src/acquire_bonus.py`, tables `pb_*`, `reports/bonus_report.md`.
- `src/market_data.py` now reads Kalshi's `-T-0.1` strike format, parses timestamps with or without fractional seconds, has an `"fsbi"` trade date (the 2nd) and `load_kalshi(..., when={month: date})` for any per-month date. `src/modeling.py` knows the CPI targets (`cpiaucsl`, `cpilfesl`).

**From Phase 5 (Nov 8), details in section 6e:**
- `docs/phase4_spec.md` section 14: Phase 5's rows, metric definitions, the two standards, Monte Carlo and scenarios, committed before any Phase 5 number.
- `src/phase5.py` writes `p5_00_checks` to `p5_04_scenarios`, figures `p5_01_skill_dial` and `p5_02_monte_carlo`, and `reports/phase5_results_summary.md`. Write-up: `reports/phase5_report.md`.
- **Phase 6's main input:** `p5_01_comparison.csv` (every strategy, both standards), plus `p5_03` and `p5_04` for the sensitivity panels.

**From Phase 6 (started Nov 14), details in section 6f:**
- `dashboard/app.py` (layout and callbacks), `figures.py` (one function per chart), `data.py` (loaders), `story.py` (the words on every tab, with numbers read from the tables), `export.py` (the static HTML file) and `assets/style.css` (the theme). Run with `python -m dashboard.app`.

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

Added in Phase 4:
- **An edge only counts against an informed market.** Beating the training mean is not an edge: on day 19, CPI and PPI are public and Kalshi prices them. P&L against the "uninformed" (training-mean) market is labelled a strawman in every table.
- **Trade only on what was known on the trade date.** The predictive scale uses errors of months ≤ t − 2; Kalshi quotes must be on or before the trade date and at most 5 days old; Strategy 3 sizes positions on prices up to the entry close. The scramble tests in `validate_phase4.py` check this.
- **The oracle never goes in a headline table.** Trading on the actual value is an upper bound only (`p4_05`, and the "trades on actual spending" row in `p4_06`).
- **Fix the rules and pass criteria before running, then report failures as findings.** Don't tune thresholds after seeing P&L, and don't choose the model-choice rule by its trading results.
- **Count your tests.** Several arms × pairs × windows inflate false positives. Strategy 3's one "pass" is exactly this case (section 6c).
- **Pay on the exchange's settlement where it exists,** and record which rule applied (column `settled_by`).

## 6. What Phase 2 found (details in `reports/eda_report.md`)

On the current data, FSBI doesn't lead monthly PCE or CPI once you control for what's public on the forecast date.

- **Out of sample, adding FSBI never lowered RMSE.** That holds for all 8 combinations of target (PCE spending, PCEPI, core PCEPI, CPI, core CPI) and forecast date (day 5, day 19). Two were significantly worse (DM p < 0.10).
- **Partial correlations of FSBI with each target are about 0** after controlling for the target's own lags and public data. On day 19, retail sales correlates 0.88 with PCE spending and CPI correlates 0.87 with PCEPI, so they already carry what FSBI would.
- **YoY correlations of 0.6 to 0.9 are a shared trend, not a lead.** They're flat from lag 0 to lag 6.
- **The monthly link has faded.** The rolling correlation with PCE spending MoM went from 0.31 (window ending Jun 2024) to 0.04 (Aug 2026).
- **There's a likely level break in Jan 2026.** FSBI YoY minus PCE YoY went from −2.1 to −4.6 pp, which is significant but based on only 7 months.
- **Feature families.** Sectors (+25% RMSE) and lags, moving averages and changes (+14%) make forecasts worse. The 3-column FSBI core costs about 1%.
- **How the pandemic is handled matters.** Keeping pandemic rows with a dummy helped history plus public data in 7 of 8 cases, but hurt PCE spending on day 19 (0.161 to 0.216).

## 6b. Phase 3 (modeling): what was built and how to use it

Written for the person taking Phase 4. Read `reports/modeling_report.md` for the findings and `reports/p3_results_summary.md` for the numbers (auto-generated from the CSVs).

**Run order.** `python run_all.py` (47 checks), then `python src/run_phase3.py --quick` (about 7 minutes, Ridge/Lasso/GBM/SARIMAX only), then `python src/run_phase3.py --jobs 4` (full run: 480 configurations, about 34 minutes on 2 cores), then `python src/p3_extras.py` (three descriptive tables), then `python src/validate_phase3.py`. `python src/run_phase3.py --evaluate-only` rebuilds the tables, figures and summary from `p3_predictions.csv` without refitting. Tables go to `reports/tables/p3_*.csv`, figures to `reports/figures/p3_*.png`. Phase 3 is scripts, not a notebook, because the full run fits a few thousand models. To test without the real data: `python tests/make_synthetic_root.py /tmp/fake_root` and add `--root /tmp/fake_root` (random numbers, only proves the code runs).

**What it does.**
- Targets: core PCEPI MoM (primary), PCE spending MoM and PCEPI MoM (secondary), first release. Forecast dates day 19 and day 5. Test window Jul 2023 onward, one-row gap, as in Phase 2.
- Information sets: AR (own lags 1 to 3), AR+public, AR+public+FSBI core (the Phase 2 recommendation), plus NSA-only FSBI and two wide candidate pools (everything public, with and without FSBI) where Lasso, Ridge and RF choose features inside each fold.
- Models: naive, training mean, OLS, Ridge, Lasso, RandomForest, GradientBoosting, XGBoost, SARIMAX (public/FSBI columns as exogenous regressors), Prophet, and `Ridge-P2` (Phase 2's own ridge, for continuity with table 08; it reproduces table 08 exactly and is not a candidate for the final model). **LSTM was not run** (the outline lists it as optional; about 25 to 45 usable training rows). All of these ran in the real-data run with full coverage. XGBoost and Prophet are skipped with a warning on a machine where they won't import.
- Tuning: inner time-series split on each training window (`TimeSeriesSplit` for the scikit-learn models; last 6 training months, one step ahead, for SARIMAX orders and Prophet's changepoint prior). Re-tuned every 6 forecasts and reused in between, using past data only.
- Pandemic: both variants (exclude, dummy) run for everything, and the variant is picked as part of the model choice below.
- Metrics: RMSE, MAE, out-of-sample R² against the walk-forward training mean (1 − SSE_model / SSE_mean), and a Diebold-Mariano p-value against the best model without FSBI. `p3_02_ablation.csv` compares each model with and without FSBI, which is what answers goal 1.
- Choosing the best model: pick on Jul 2023 to Jun 2024 only (the best non-FSBI and the best FSBI candidate, across all models, sets and pandemic variants), then compare the two on Jul 2024 onward with a DM test. This is a suggestion, and the team should confirm it. The rule for the final model is: use an FSBI model only if it beats the best non-FSBI model on the hold-out at DM p < 0.10; otherwise the best non-FSBI model is the final model (`p3_04_final_models.csv`, column `uses_FSBI`). The hold-out is about 25 months, so the test has low power.
- Months where a model can't forecast are dropped for all models, so every comparison is like-for-like (`p3_06_coverage.csv`). A model that covers under 95% of the months is dropped and listed there. A forecast more than 10 training standard deviations from the training mean is treated as a numerical failure, not a result.

**Reproducing.** The committed tables need all nine model families, so install `xgboost` and `prophet` first. Without them the run skips those families with a warning (420 of 480 configurations) and the final-model table can differ. Runs are deterministic: eight sampled configurations (including Random Forest, XGBoost, Prophet and SARIMAX) re-ran to the saved forecasts within 1e-16. Tested on pandas 3.0 / scikit-learn 1.8 (full run) and pandas 2.2 / scikit-learn 1.6 without Prophet and XGBoost (quick run and validation).

**Checks (`src/validate_phase3.py`, 38 pass on the real data).** No feature flagged as leaking is used; a forecast does not change when labels from t − 1 onward and every later row are scrambled (that also shows the imputer, scaler and tuning use training rows only), and the same test would catch a real leak; all models in a group are scored on the same months; the tables have no duplicate or missing forecasts; benchmark RMSEs reproduce Phase 2's table 08.

**What Phase 4 needs from this.**
- **Backtest input:** `p3_predictions.csv` (columns `t` = target month, `pred`, `y`, `date` = forecast date, `base`, `vintage`, `variant`, `set`, `model`). Filter to `vintage == "first"` and the model named in `p3_04_final_models.csv`. Every forecast was produced walk-forward (no look-ahead), but the choice of final model used Jul 2023 to Jun 2024, so for a backtest that is clean of that choice, score the strategy on Jul 2024 onward.
- **Live signal:** `p3_05_live_forecast.csv` (final model refit on all published months, for the newest unpublished month). Re-run `run_phase3.py` after each new data pull.
- **Honest-vs-oracle:** Team 3's toggle idea still applies. Trade only on forecasts available on the forecast date. A forecast of the PCE print is not a forecast of a *surprise*: there is no consensus history in the repo (section 7), so the trading phase needs a market-implied or consensus benchmark before it can claim an edge.
- **If FSBI adds nothing** (the Phase 2 finding): the strategy phase should use the final non-FSBI model, and the report should say plainly that the leading-predictor claim in goal 1 is not supported. Goal 2 is then about whether *any* PCE forecast beats the market, with FSBI as an optional extra.

**Phase 3 findings** (full detail and sources in `reports/modeling_report.md`; table names are in `reports/tables/`).
- **Goal 1: FSBI is not a useful leading predictor of PCE in this sample.** Best candidate with FSBI against best without, picked on Jul 2023 to Jun 2024 and compared on Jul 2024 onward: DM p of 0.22 to 0.73 in all 6 target and date combinations (`p3_03`). Adding the FSBI core to history plus public data lowered RMSE in 35 of 108 first-release comparisons (4 significant, all tree models with a weak baseline) and raised or left it unchanged in 73 (22 significantly worse) (`p3_02`). 11 of 204 comparisons showed a significant gain, about what chance gives. NSA-only columns, latest-vintage targets and wide candidate pools give the same answer.
- **Where forecasts have value: day 19 for PCE spending and PCEPI, from public data.** Hold-out RMSE for Lasso on history plus public data against the training mean: PCE spending 0.134 vs 0.234 (DM p = 0.034), PCEPI 0.079 vs 0.160 (p = 0.042) (`p3_07`).
- **Core PCEPI (the recommended primary target) is not forecastable beyond its mean:** hold-out RMSE 0.090 for the mean against 0.085 for Lasso (p = 0.42) on day 19. On day 5 the rule's final models do not beat the mean for any target.
- **The model-choice rule I proposed (pick on a 12-month window) works badly.** Its final models beat the training mean on the hold-out in only 2 of 6 cases (`p3_04`), and for day-19 PCE spending a plain Lasso does much better (0.134 against 0.200). **The team needs to decide** whether to keep the rule, switch to a simple fixed model (for example Lasso on history plus public data for day-19 PCE spending and PCEPI, and the mean otherwise, chosen after seeing the results), or wait for longer history. Options are written out in section 6 of the modeling report.
- **One FSBI column Lasso keeps (day-19 PCEPI) is the implied price index,** which is deflated with CPI, so it is not independent signal. Ask Fiserv how the real index is deflated.

**Known limitations.**
- About 36 test months (25 in the hold-out), so DM tests have low power: "no significant improvement" doesn't rule out a small one.
- The model choice (best of many candidates) is made on a 12-month window, so it is noisy. This is not hypothetical: it picked models that lost to a plain Lasso and, 4 times in 6, to the training mean on the hold-out. Treat close calls between models as ties, not rankings.
- The Lasso reference model in `p3_07` was chosen after seeing earlier results, so comparisons with it are descriptive, not a clean out-of-sample test.
- 204 ablation comparisons on overlapping months: the count of significant results is a rough guide only.
- The best non-FSBI model is picked across many candidates, which makes it a tough benchmark for FSBI (conservative for goal 1).
- FSBI history was restated in Dec 2025, so the backtest uses cleaner FSBI data than a live forecast would have had. This biases results toward FSBI.
- The hyperparameter grids are small on purpose. Don't expand them before checking the effect on the hold-out; more tuning on 25 months is more overfitting.

## 6c. Phase 4 (trading): what was built and what it found

Written for the person taking Phase 5. Read `reports/trading_report.md` for the findings; `reports/p4_results_summary.md` has the Strategy 1 tables (auto-generated).

**What it does.** Three strategies, each with three signal arms from `p3_predictions.csv` (first release): the Phase 3 final model, the best FSBI model, and a no-skill benchmark.
- **Strategy 1, ForecastEx-style binary contracts** ("Will core PCE MoM, as first reported to one decimal, be above k%?"). The forecast becomes a Student-t predictive distribution whose scale is the RMS of the model's own past errors. On the trade date (day 19 or day 5) we buy the most mispriced strike if the edge is at least 2¢ after fees. Quarter-Kelly sizing, capped at 5% of equity and 500 contracts, with sizes halved after a 20% drawdown. No stop-loss, since contracts are held to settlement. Markets: real Kalshi `KXPCECORE` quotes (Nov 2024 to Jul 2026), a stand-in priced from Lasso on history plus public data, and the training mean (strawman).
- **Strategy 2, ETFs on release days.** Stopped at a feasibility check: is there a release-day move for a forecast to trade?
- **Strategy 3, monthly sector tilt.** Long XLY (or XRT), short XLP when forecast PCE spending is above its mean, the reverse otherwise. Vol-targeted to 10%, leverage capped at 2, 5% stop-loss, 7% trailing stop, 5 bps per leg.
- **Monte Carlo:** block bootstrap of returns (P(loss)), random-timing shuffles (Strategy 3), a skill dial (P&L as the forecast error is scaled down or up) and noise on market prices.

**Findings.**
- **Strategy 1: no edge on real Kalshi prices.** Kalshi's implied forecast is about twice as accurate as ours on day 19 (RMSE 0.056 vs 0.094 for the mean and 0.102 for Phase 3's model; DM p = 0.020 and 0.008). Returns, fixed models (Nov 8 re-run): main arm = training mean +1.2% (bootstrap P(loss) 52%), FSBI +2.0% (49%); Phase 3's rule gave −0.5%. Only a near-perfect forecast earns reliably on day 19 (skill dial). Our settlement rule matches Kalshi's on 105 of 107 contracts.
- **Strategy 2: nothing to trade.** PCE release days are quieter than normal days, ETFs don't move with the true surprise (all p ≥ 0.49), and our signal points the wrong way relative to it.
- **Strategy 3: positive returns, but not from forecasting.** Fixed models (Nov 8 re-run): main (= Lasso on history plus public data) +9.0%, FSBI +32.0% (passes its 5 pre-set criteria), always-long +2.9% (XLY − XLP); Phase 3's rule gave +22.9%. It isn't an edge: in the 6 months the FSBI arm differs from the main arm, its spending call was wrong and those months are its extra return; trading on actual spending earns −3.1%; a more accurate forecast earns less (Phase 5 skill dial); the earlier window is flat for every arm; several correlated tests were run.
- **Goal 2 so far: no tradeable edge, with or without FSBI.** That is consistent with Phase 3 and with Team 3.

**Known limitations (Phase 4).** Strategies 1 and 3 were re-run with `--rule fixed` on Nov 8; the Oct 9 tables with Phase 3's rule are kept as `p4_02_summary_p3rule.csv` and `p4_06_sector_summary_p3rule.csv`. 21 Kalshi releases and 24 Strategy 3 months are small samples. Kalshi lists only core PCE, so PCEPI and PCE spending were only tested against stand-in markets. The Kalshi fee formula (0.07 × C × P × (1 − P)) is an assumption to confirm, and ForecastEx prices weren't available. Two Nov 2024 Kalshi settlements disagree with the first-release value; trades are paid on Kalshi's result.

## 6d. Phase 4 redo (Oct 13): two strategy sets

**Fiserv's direction (Amit Panalkar, Oct 13).** After we reported that FSBI isn't a leading predictor, Amit asked us to build on FSBI's timing instead: it's published on the 1st, days before CPI (around the 10th to 13th). He wants two sets of strategies: one that uses FSBI in the window **before** CPI, PPI and PCE come out, and one **after** CPI is published.

**Two decisions (Emma, Oct 13; provisional until the team confirms; `docs/phase4_spec.md` 12.1).**
1. **Fixed simple models, not Phase 3's selection rule.** Phase 3's rule lost to the training mean in 4 of 6 cases on the hold-out. PCE: `--rule fixed` (Lasso on history plus public data for day-19 PCE spending and PCEPI, the training mean otherwise). **Disclose that this was chosen after seeing Phase 3's hold-out.** CPI: Lasso on own lags 1 to 3 plus day-5 public data (main arm), the same plus the FSBI core (FSBI arm), the training mean (no-skill arm), fixed before any CPI result existed.
2. **Targets.** Before CPI: CPI and core CPI MoM, first release. After CPI: core PCE MoM (contracts) and PCE spending MoM (sector tilt).

**What was run (all merged; rules fixed in spec section 12 before running).**
- **Part 1, FSBI vs Kalshi's CPI market** (`p4b_*`, PR #7). A: FSBI on the 2nd doesn't predict Kalshi's CPI miss (Holm p ≥ 0.82). B: Kalshi doesn't drift toward FSBI before the release (Holm p ≥ 0.79). C: day-5 contracts lose about 10% on CPI for every arm (Kalshi RMSE 0.093 vs ours 0.24) and make about +6% on core CPI, but the training mean makes the same, so it isn't skill (`p4b_06`).
- **Part 2, CPI bake-off** (`p3_cpi_*`, PR #8). FSBI doesn't help (hold-out DM p = 0.49 CPI, 0.86 core CPI). Nothing beats the mean for core CPI; the best CPI model beats it by 10%, not significantly.
- **Part 3, FSBI sectors vs ETFs before CPI** (`p4c_*`, PR #8). Since Jul 2022: retail (XRT − SPY) −8.8%, total (XLY − XLP) +5.1% but below always-long (+9.0%), construction (XHB − SPY) −5.2%. None beats random timing (Holm p ≥ 0.42).
- **Bonus phase** (a suggestion outside the outline; `pb_*`, PR #4). Five more angles, none passes (lowest Holm-adjusted p = 0.79). Closest: FSBI services sectors cut day-19 PCE services error 8.5% (p = 0.25). Re-test first if longer FSBI history arrives.

**Still to do for the redo:** section 10.

## 6e. Phase 5 (Nov 8): performance evaluation and sensitivity

Written for the person taking Phase 6. Read `reports/phase5_report.md`; numbers in `reports/phase5_results_summary.md` (auto-generated). Rules in `docs/phase4_spec.md` section 14, committed before any Phase 5 number. Fiserv agreed on Nov 6 to scoring every result two ways.

**What it does.** Re-scores what exists, with no new strategy, arm, window or parameter:
- 20 scored rows: S1 core PCE contracts vs Kalshi, S4C CPI contracts, S3 sector tilt, S5 sector pairs, and Tracks B and C.
- One metric definition for all of them, from per-period returns: cumulative return, volatility, Sharpe, Sortino with a target of 0, max drawdown, win rate, win/loss and payoff ratios.
- **Brief's standard:** positive, beats its naive or historical benchmark (mean arm, always-long or do-nothing), ≥ 10 periods, and Holm-adjusted bootstrap p < 0.10 across the 20 rows.
- **Strict standard:** each strategy's own pre-set verdict, carried over.
- Sector tilt Monte Carlo: each month's forecast is redrawn with a past error, alone and with market resampling (2,000 each).
- Skill dial λ from 0 to 2 for S1 and S3; scenarios for optimistic and pessimistic PCE (λ = 0.5 and 1.5), costs, spreads, stops and vol target.

**Findings.**
- **Brief's standard: 0 of 20 pass.** 9 make money and beat their benchmark; none survives Holm (lowest adjusted p = 0.70, the FSBI tilt on XRT − XLP; unadjusted 0.035).
- **FSBI sector tilt:** best on every metric (+32% and +35%, Sharpe about 1.4, Sortino about 3, max drawdown under 5%), and it passes its own five checks. But **a more accurate forecast earns less** (a perfect forecast returns −3%; doubling the error returns +41%), its extra return comes from months where its spending call was wrong, and it fails Holm.
- **Kalshi contracts behave like a real forecasting trade:** better forecasts earn more. On day 5, about 25% less error than ours would turn them profitable (optimistic scenario +11% to +21%). On day 19 only a near-perfect forecast earns reliably.
- **Main-model tilt under forecast noise is a coin flip:** P(loss) 30 to 45%.
- Costs, spreads, stops and vol target change no conclusion.

**Checks.** `p5_00_checks.csv`, 39 of 39 pass. Every rebuilt row reproduces its Phase 4 table, the S3 returns ignore later forecasts (scramble test), the Holm family is every scored row, and there's no oracle row.

**Fresh data (spec 14.6, done Nov 8; `p5_05_fresh`, `src/phase5_fresh.py`).** Aug and Sep 2026 target months, the same committed models refit on a Sep 2026 FSBI download and a Nov 8 FRED pull (rebuilt in a separate copy of the repo, so the committed tables are untouched).
- **Sector tilt:** every arm went long, the same as always-long. Aug closed at −2.0% (XLY − XLP) and −0.8% (XRT − XLP), even though the spending call was right; Sep is still open.
- **Kalshi day 19:** +3.3% and +1.6%, with identical trades for the FSBI and mean arms, so it's luck, not FSBI.
- **Rebuild checks:** 45 of 47 (a 0.52 pp rounding gap, and 9 missing inflation-adjusted US sector rows in the pandemic window) and Phase 3's 33 of 34 (table 08 shifts by 0.014 on the restated data).
- **Files outside git:** `data/fresh_2026-11-08/p3_predictions.csv` and `data/market/2026-11-08/` belong on the team Drive. Re-run when more months settle.

## 6f. Phase 6 (started Nov 14): dashboard

A Plotly Dash app in `dashboard/`, as the outline asks. Run `python -m dashboard.app` from the repo root and open http://127.0.0.1:8050. `python -m dashboard.app --export FILE.html` writes one self-contained HTML file with working tabs and dropdowns (add `--without-data` for a copy with no FSBI values).

**What it shows.** Five tabs: a summary (the answer, four headline numbers and the two charts that carry the argument), forecasts vs actuals (any target, forecast date and model family, with and without the FSBI core, plus the key factors behind the forecast), FSBI indicators (the index against public series, a scatter of the two, partial correlations and the Phase 2 lead/lag correlations), trading results (the Phase 5 comparison table, equity and drawdown curves, the skill dial, the scenario chart, the Monte Carlo and the fresh-data months), and insights and recommendations.

**Rules it follows.**
- It reads `reports/tables/` and computes nothing new, with two exceptions: RMSEs recomputed from `p3_predictions.csv` on the months all shown models cover (so they can differ slightly from the Phase 3 tables, which use their own month sets), and the scatter's plain correlation and least-squares line, which are descriptive and labelled so. Re-run the phase scripts and the dashboard updates.
- The words quote numbers read from the tables at run time (`story.py`, `data.takeaway_numbers()`), so text and tables can't drift apart. Recommendations are labelled as the team's suggestions.
- The oracle is never drawn as a strategy. A perfect forecast only appears as λ = 0 on the skill dial, labelled as a reference.
- Colours mean the same thing everywhere: blue for the main arm or the model without FSBI, orange for FSBI, grey for benchmarks, black for actual values.
- The FSBI time-series panel and the scatter need `data/interim/monthly_national.csv`. Without `data/` they show a note and everything else works. **Don't commit an export made with `data/` present** (it would contain FSBI values; terms of use are still unconfirmed, section 9). `reports/dashboard_snapshot.html` is gitignored for that reason.

**Added Nov 22 (Manasi, branch `phase6-manasi`).** All on the trading results tab; no new analysis, strategy or parameter.
- **Equity curves for every scored strategy.** S1 and S3 still read their Phase 4 paths (`p4_01`, `p4_07`). S4C, S5, Track C and Track B are rebuilt in `data.py` `strategy_curve()`:
  - S4C imports `contract_returns()` from `src/phase5.py`. Zero periods it pads at the end (Core CPI has one) count in the totals but aren't drawn, since they have no date.
  - S5 (Jul 2022 on, always long the same pair as benchmark), Track C (primary snapshot, per event over the $10,000 bankroll, compounded) and Track B (Jul 2022 on, quarterly means) copy the matching blocks of `phase5.py comparison()` line for line and import its cost constants.
  - Arms with identical returns share one line (S4C CPI MoM: main = FSBI; S1: main = training mean).
  - `src/phase5.py` is imported lazily, so only these curves need scipy.
- **Drawdown chart** next to the equity curve, same dropdown: % below the running peak, computed from the equity chart's plotted values with a start of 100 (the `trading.max_drawdown` definition). S3's always-long has no monthly path in `p4_07`, so only its arms are shown.
- **Comparison table** is a Dash DataTable: sortable (multi-column), filterable, readable headers. Numbers stay numeric and are rounded only for display (1 dp for %, 2 dp for ratios and Holm p, whole % for win rate).
- **Captions:**
  - One per strategy type under the equity curve.
  - One under the drawdown chart.
  - One above each of the comparison table, the Monte Carlo chart (`p5_02`), the scenario table (`p5_04`) and the fresh-data table (`p5_05`).
  - Each says what the chart shows and which table the numbers come from.
- **Checks** (`python tests/check_dashboard_equity.py` and `python tests/check_dashboard_drawdown.py` from the repo root; need pandas, scipy and plotly, not dash; exit 1 on any failure; both passed on Nov 22).
  - Every equity curve's final value equals `cum_return_pct`, and each benchmark's equals `benchmark_cum_return_pct`, in `p5_01`: 30 of 30 to 0.01 pp. The S3 curves are up to 0.002 off, because `p4_07` stores rounded returns.
  - Every arm's lowest drawdown equals `max_drawdown_pct`: 18 of 18. For the rebuilt curves this was also recomputed from the per-period returns.
  - Benchmarks have no max drawdown in `p5_01`, so their drawdowns aren't checked.

**Added Nov 23 (Emma, branch `phase6-emma`).** The items Fiserv's outline asks for that were still missing, plus the look and the export. No new analysis, strategy or parameter.
- **Key factors** (forecasts tab; outline: "highlighting key factors influencing consumption behavior"). The columns Lasso keeps and their standardised coefficients, from `p3_09` (it lists the five largest). FSBI columns are orange. Day 5 keeps no column, so the panel says the forecast is the training mean; CPI targets have no `p3_09` row and show a note. The caption says it's one descriptive fit, and that the implied price index repeats CPI.
- **Predictor-vs-target relationships** (FSBI tab; outline deliverable 4). A scatter of FSBI growth against the public series (same month, or FSBI 1 to 3 months earlier), and a partial-correlation chart from table `07`: no controls, after own lags, after own lags plus public data.
- **Scenario chart** (trading tab; outline: "dynamic charts ... optimistic vs. pessimistic PCE scenarios"). Base case against each scenario in `p5_04` for every strategy and arm, switchable between PCE forecast accuracy, trading costs and risk controls, and between return, Sharpe and max drawdown. It uses λ = 0.5 and 1.5 only, never the perfect forecast. The full scenario table is still there, folded under the chart.
- **Storytelling.** The answer sits under the page title, each tab opens with a "what this shows" note, and there's a fifth tab, **insights and recommendations**: what forecast accuracy is worth (from `p5_03`, `p5_04`, `p5_02`), the team's recommendations (labelled as suggestions) and what would change the answer. All text is in `story.py`.
- **Look.** One stylesheet (`dashboard/assets/style.css`): navy header band with the tabs on it, white cards on a light page, IBM Plex Sans. The colour rules are unchanged (blue main, orange FSBI, grey benchmarks, near-black actuals); green and red appear only as the optimistic and pessimistic scenario markers, which also differ in shape.
- **Static export rewritten** (`export.py`). Same five tabs, text, captions and charts as the app, in one HTML file. Dropdowns work because every option is drawn in advance; charts draw when first shown. Fixed in the export: pandemic rows excluded and first-release actuals on the forecasts tab, the sales measure from Jul 2022 on for the FSBI series, and a plain comparison table. `--without-data` leaves the FSBI series out.
- **Rewritten for Fiserv as the reader (Nov 23, after a review from Fiserv's side):**
  - strategies grouped the way Amit asked on Oct 13: before CPI (FSBI's early window: core PCE and CPI contracts on day 5, the sector pairs), after CPI (core PCE contracts on day 19, the sector tilt), and the Oct 28 reset ideas (`data.SETS`, `strategy_set()`);
  - plain labels everywhere (`data.plain_comparison()`, `strategy_name()`, `case_name()`, `measure_name()`): no S1/S4C codes, no "Holm p", "λ", "Lasso" or "MoM" in what Fiserv reads; table names moved to a small source note under each chart (`app.SOURCES`);
  - Kalshi explained as the stand-in for ForecastEx (`story.FORECASTEX_NOTE`);
  - the answer under the title opens with what FSBI does do, and the recommendations say "we didn't find support for" rather than "don't use"; "What would change the answer" comes before them;
  - the insights tab has the before-CPI skill-dial chart, which answers the brief's "how much more profit with a better prediction?";
  - the summary chart leaves out the two rows identical to their main arm; the comparison table shows eight columns, the rest under Toggle columns; the fresh-data table uses plain words.
  - The two Nov 22 check scripts look traces up by name, so their names were updated with the new legend labels ("Without FSBI", "With FSBI", "Average-based forecast"); what they check is unchanged.
- **Checks:** `python tests/check_dashboard_panels.py`, 41 of 41 on Nov 23 (36 at first, plus five for the grouping, the plain wording, ForecastEx and source notes). Key-factor bars equal `p3_09`, partial-correlation points and intervals equal table `07`, every scenario marker equals `p5_04`, 28 numbers quoted in the text equal their tables, and the export builds with all five tabs, every equity choice and no FSBI series under `--without-data`. The two Nov 22 checks still pass (30 of 30, 18 of 18). The app and the export were also opened in a browser on every tab.

**Review fixes (Nov 23, Vidhi, branch `phase6-review-fixes`; `phase6-emma` was merged as PR #16).** Small wording corrections, no new analysis:
- Kalshi's error is "about 40% smaller" than ours (0.056 vs 0.094), not "half" or "twice as accurate".
- The sector-tilt recommendation quotes its own adjusted p (1.00 for XLY − XLP) as well as the best row's (0.70, XRT − XLP).
- FSBI comes out "about ten days before CPI and a month before PCE" (was "weeks before the official data").
- The summary chart's "0 of 8" is labelled as one model's comparison, and the forecasts tab notes that the few FSBI gains are in tree models that start weaker than a simple model without FSBI (`p3_02`).
- New sentence on the insights tab: on the day-5 core PCE contracts, FSBI lost 2% against 11% without it (`p5_01`, p = 0.13, not significant): the first thing to re-test.
- The skill-dial dropdown uses plain strategy names; the services numbers are read from `pb_01` instead of typed in.
- `check_dashboard_panels.py` checks the five new numbers against their tables and the dropdown labels for jargon (41 of 41).

**Not done yet.**
- **Team review of the wording.** The takeaways and recommendations in `story.py` (and the section intros in `app.TEXT`) restate the reports, but the team hasn't read them yet. Edit the text there; the numbers fill themselves in.
- **Hosting:** it runs locally and isn't deployed anywhere. The outline doesn't ask for hosting. The static export is the easy thing to send; whether a copy with FSBI values can go outside the team depends on the terms-of-use answer (section 9).
- **No dark theme.**

## 7. Decisions (Phase 2 recommendations; confirm with the team)

These were the open decisions in the Phase 1 version of this file.

| Decision | Recommendation | Status |
|---|---|---|
| PCE target | Core PCEPI MoM primary, PCE spending MoM secondary | Recommended; team to confirm (there's a comment on this in the shared report doc) |
| Target form | Month over month | Recommended |
| Surprise vs consensus | Not yet: no consensus history in the repo | Open; test only if a free source turns up |
| First release or latest | Score on first release, report latest as a robustness check | Recommended |
| Forecast date | Day 19 (outline) and day 5 (suggestion: FSBI's lead is largest there) | Recommended |
| Features | About 10: own lags 1 to 3, public data (CPI, core CPI, retail sales MoM), FSBI core (sales MoM SA, transactions MoM SA, sales YoY NSA) | Used in Phase 3 as the core ablation. Feature choice also redone inside CV on wide candidate pools (Lasso, Ridge, RF) |
| National or panel | National. Sector series hurt forecasts. A sector-to-PCE-services bridge is the only panel idea with any signal, and it's low priority | Recommended |
| Pandemic handling | Test drop vs dummy inside CV | Done in Phase 3: both run for every model, and the variant is part of the model choice on the selection window (section 6b) |
| Model-choice rule (Phase 3) | Keep Phase 3's rule, or a fixed Lasso on history + public data for day-19 PCE spending and PCEPI and the mean otherwise | **Provisionally decided Oct 13 (Emma): fixed simple models** (section 6d, spec 12.1). Used for every committed Phase 4 and 5 table since Nov 8; Phase 3's rule kept as `*_p3rule.csv` |
| Phase 5 scoring | Score every result against the brief's naive/historical benchmarks and against the strict pre-set criteria, side by side | **Agreed with Fiserv Nov 6.** Definitions in spec 14 |
| Targets for the redo | Before CPI: CPI and core CPI. After CPI: core PCE (contracts), PCE spending (sector tilt) | **Provisionally decided Oct 13 (Emma).** Team to confirm |
| Phase 4 pass/fail criteria | 4 criteria for Strategy 1, 5 for Strategy 3 | Fixed in `docs/phase4_spec.md` (sections 8 and 5) before the results |
| Kalshi data rules | Settle on Kalshi's result; quotes at most 5 days old; strikes read from the ticker | Fixed Oct 8, before the backtest (spec section 4) |
| Strategy 2 | Stop at the feasibility check | Done: nothing to trade (spec section 5) |

## 8. Suggested Phase 5 plan (done Nov 8, including item 4; see section 6e)

The Phase 3 plan that used to be here is implemented as described in section 6b; the Phase 3 version of this file is in git history.

1. **Strategy comparison table:** every strategy and arm on ROI, Sharpe, max drawdown, volatility and win/loss, from `p4_02` and `p4_06`, against naive benchmarks (mean arm, always-long, SPY buy-and-hold).
2. **Sensitivity to forecast accuracy:** the skill dial (`p4_03`) for each market. A finer λ grid is a one-line change in `trading.skill_dial`.
3. **Optimistic and pessimistic scenarios:** λ < 1 and λ > 1 from the skill dial, plus price noise (`p4_04`). Higher fees and wider spreads are `Config` fields in `trading.py`.
4. **Fresh-data check:** paper-trade Strategies 1 and 3 on releases from Aug 2026 onward, which no model was chosen on.
5. **Optional:** the Cleveland Fed nowcast as a real market for PCEPI (`python src/market_data.py check-nowcast FILE` checks the export), and PPI features to close the gap with Kalshi.

## 9. Open questions with Fiserv

| Question | Answer |
|---|---|
| FSBI publication day | **Answered Sep 25: the 1st of the following month.** Done Oct 14: `FSBI_LAG_DAYS = 1` in `src/build_monthly_national.py`, basis `confirmed_by_fiserv`, docs updated. No feature changes, since both forecast dates (day 5, day 19) fall after the 1st. |
| When the real FSBI for a month is published on the 1st, what does it use for that month's CPI, and is it revised once CPI is out? (Oct 13) | **Asked Oct 13, waiting.** Decides whether the implied price test (spec 12.4) can run |
| Real FSBI: deflator, revisions, how Oct 2025 was filled | pending |
| SpendTrend access, format, date range | pending (Fiserv said he'd follow up) |
| Terms of use / citation requirements | pending. This decides whether `data/` and the Phase 2 figures (which plot FSBI values) can stay in git. |
| History extension back to Jan 2006; full NAICS 6 history | pending. **The most valuable item:** it would roughly triple the sample. |
| State sales weights | pending |
| Did the Jan 2026 outlet-count update shift the index level relative to national spending? (new in Phase 2) | to ask Oct 2 |
| Is any FSBI series available before the 1st, such as a flash or weekly series? (new in Phase 2) | to ask Oct 2 |
| Can we get ForecastEx PCE contract price history through Interactive Brokers? (new in Phase 4) | to ask Oct 9 |
| If not, is a test against Kalshi plus a nowcast-priced market acceptable for the ForecastEx part? (new in Phase 4) | to ask Oct 9 |

## 10. Loose ends

**Phase 5 (Nov 8):**
- ~~Fresh-data paper trade~~ Done Nov 8 for Aug and Sep 2026 (section 6e). Put `data/market/2026-11-08/` and `data/fresh_2026-11-08/` on the team Drive. Optional: re-run after Nov 19 and the Oct PCE release, for a third month.

**Before the Fiserv update on Oct 16 (Phase 4 redo):**
- Team to confirm the two decisions in section 6d (or object now). Phase 5 treats them as confirmed.
- Copy `data/fred_raw/2026-10-13_bonus/` (regional CPI) from Emma's computer to the team Drive. (`data/market/2026-10-13/` was copied Oct 14.)
- ~~Re-run the after-CPI strategies with `--rule fixed`~~ Done Nov 8 (21 of 21 Phase 4 checks pass; `validate_phase4.py` now detects the rule).
- CPI release-day check (spec 12.5): adapt `src/release_check.py` to CPI.
- Implied price test (spec 12.4): only if Amit confirms how the real index is built on the 1st; otherwise list it as pending.
- Update `reports/trading_report.md` to cover both strategy sets; Friday deck and script; a fresh review of Parts 1 to 3 and the bonus phase.

**Older loose ends:**
- Confirm the Kalshi fee schedule. Get the Cleveland Fed nowcast history as of each trade date, if the teammate who used it in EDA still has it.
- The manual web spot check of the values in `data/processed/spot_check_sample.csv` against the FSBI and FRED sites still hasn't been done.
- Regenerate `docs/quality_report.md` and `docs/data_dictionary.md` with `python src/build_docs.py` on the next data rebuild; the FSBI timing rows were hand-edited on Oct 14 to match what the script now writes.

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
- **Outputs.** Save figures to `reports/figures/` and tables to `reports/tables/`, prefixed by phase (`p3_*`, `p4_*`).
- **New features.** If you add or change features, update `src/build_features.py` and let `feature_dictionary.csv` regenerate. Add a validation check for anything timing-related.
- **Writing findings.** Write in plain language, give each number with where it came from, and say when something is an assumption.
- **Keep docs current.** Update `README.md` and this file when decisions get made.
