# Fiserv capstone: Phase 1 dataset (data collection and preprocessing)

Integrated, cleaned and documented data for forecasting monthly PCE and CPI inflation with the Fiserv Small Business Index (FSBI) plus public macro data. Everything is rebuilt from the raw files by scripts; nothing was edited by hand.

## Quick start (Windows, Anaconda)

```
pip install -r requirements.txt
python run_all.py                    # rebuild everything from the raw files in data/
python run_all.py --refresh-fred     # first pull fresh FRED data (needs a key, see below)
```

Then read `docs/quality_report.md`. The run stops at the first failing step. A full rebuild takes about a minute; most of the time is the granular panel and its features.

**FRED key.** Request a free key at fred.stlouisfed.org and set it in the terminal window only, never in a file in this folder:
PowerShell `$env:FRED_API_KEY="your_key"`, Anaconda Prompt `set FRED_API_KEY=your_key`. `.env` is git-ignored as a second safeguard.

**FSBI data.** The download is manual: fsbi.fiservapps.com/download-data, full date range, both files, saved as `data/FSBI_<from>_to_<to>/Inflation Adjusted.csv` and `Non Inflation Adjusted.csv`. Download the complete range each time, because seasonal adjustment rewrites history. Also keep `data/FSBI Data Dictionary.xlsx`. The newest folders are picked up automatically.

**If scikit-learn or scipy will not load** ("An Application Control policy has blocked this file", seen on a Windows laptop), Windows is blocking scipy's compiled files. What worked: a fresh conda environment with older versions,
`conda create -n capstone python=3.11 numpy=1.26 scipy=1.11 scikit-learn=1.4 pandas pyarrow openpyxl requests -c conda-forge -y`, then `conda activate capstone` (and select it as the interpreter in Cursor). Phase 1 scripts themselves need only pandas, numpy and openpyxl; only `src/preprocess.py` needs scikit-learn.

## What you get

| File | What it is |
|---|---|
| `data/processed/features_cpi_day05.csv` | One row per target month t. Forecast made on the 5th of the next month. Targets: CPI, core CPI. |
| `data/processed/features_pce_day19.csv` | Same, forecast made on the 19th of the next month. Targets: PCE, PCEPI, core PCE. |
| `data/processed/feature_dictionary.csv` | Every column: family, meaning, timing rule, leakage flag, seasonal-adjustment flag, share of months filled. |
| `data/interim/monthly_national.csv` | US-level FSBI plus 14 monthly FRED series, 92 months (Jan 2019 to Aug 2026). |
| `data/interim/fsbi_panel.csv.gz` | Cleaned long panel: 2,016 geography x sector series, with catalog and dimension tables. |
| `data/interim/fsbi_panel_features.csv.gz` | The FSBI feature set for every series in the panel. |
| `data/interim/release_calendar.csv` | When each month's value of each series became public. |
| `data/interim/data_quality_log.csv` | Every blank and placeholder, with the reason. |
| `data/fred_raw/<date>/` | Untouched FRED downloads plus full revision histories (`*_vintages.csv`) and `manifest.csv`. |
| `docs/data_dictionary.md`, `docs/quality_report.md`, `docs/scaling_note.md` | Documentation. |
| `data/processed/validation_report.csv`, `spot_check_sample.csv`, `feature_correlation_pairs.csv` | Outputs of `src/validate.py`. |

Parquet copies are written next to the CSVs when `pyarrow` is installed.

## The two ideas that matter

**1. Every feature uses only what was public on the forecast date.** CPI for a month is out about 12 days after the month ends and PCE about 29 days after, so one forecast date cannot serve both. The CPI table forecasts on day 5 (CPI for the target month is not out yet); the PCE table forecasts on day 19 (CPI is out, PCE is not). PCE, CPI, unemployment, retail sales and GDP features are read from their revision histories as published on that date, not as revised later. `release_calendar.csv` is the proof, and `validate.py` checks it.

**2. Some FSBI features can leak CPI.** FSBI's real (inflation-adjusted) sales index is deflated with CPI: the implied price index (nominal / real) tracks CPI within 0.15 pp. In the day-5 table the real-sales and implied-price features for month t therefore contain a number that is not public yet; they are flagged `leakage_risk = high` and `use_in_baseline = no`. Confirm the real index's timing with Fiserv.

Other cautions: FSBI history is restated (a December 2025 rebuild) and seasonally adjusted series are rewritten over time, so backtests on SA features can look too good (NSA YoY features are provided as a check); about 75 usable months against 130-145 candidate features, so the feature set must be cut inside cross-validation.

## Using it in Phase 3

```python
import sys; sys.path.insert(0, "src")
from preprocess import load_table, feature_columns, walk_forward_splits, make_preprocessor

df = load_table("cpi")                                  # or "pce"
cols = feature_columns("cpi", baseline_only=True)       # drops leakage-flagged features; sa="nsa_only" for the robustness set
y = df["y_cpiaucsl_mom_first"]                          # first-release target; "_latest" = today's revised value
for train, test in walk_forward_splits(df.index, min_train=36):
    pre = make_preprocessor().fit(df.iloc[train][cols])   # impute + scale on training rows only
    ...
```

The saved data is neither scaled nor imputed, on purpose: see `docs/scaling_note.md`. Compare any model against the naive forecast (last month's value); prior teams found it hard to beat, and honest negative results are worth reporting.

## Phase 2: exploratory analysis

`notebooks/02_eda.ipynb` (source `notebooks/02_eda.py`, kept in sync with jupytext) runs top to bottom after `python run_all.py` in about 90 seconds. It writes figures to `reports/figures/` and tables to `reports/tables/`. The write-up, with the Phase 3 recommendations, is `reports/eda_report.md`. Shared helpers (walk-forward forecasts with train-only fitting, Diebold-Mariano test, block-bootstrap correlations, Chow test) are in `src/eda_helpers.py`, for reuse in Phase 3.

## Phase 3: PCE forecasting models

`src/run_phase3.py` runs the model bake-off and the FSBI ablation; `src/validate_phase3.py` checks the results against the CLAUDE.md rules. The shared code is `src/modeling.py`. Phase 3 is scripts rather than a notebook because a full run fits a few thousand models.

```
python run_all.py                       # Phase 1 data first
python src/run_phase3.py --quick        # fast check of the setup: Ridge, Lasso, GBM, SARIMAX, exclude-pandemic training only
python src/run_phase3.py --jobs 4       # full run: every model, both pandemic variants, robustness sets (about 35 minutes on 2 cores)
python src/p3_extras.py                 # three descriptive tables cited in the report
python src/validate_phase3.py           # automated checks, same style as src/validate.py (38 checks)
python src/run_phase3.py --evaluate-only  # rebuild tables and figures from p3_predictions.csv, no refitting
```

Outputs (all under `reports/`): `tables/p3_predictions.csv` (every out-of-sample forecast), `p3_01_metrics`, `p3_02_ablation`, `p3_03_selection`, `p3_04_final_models`, `p3_05_live_forecast`, `p3_06_coverage`, `p3_07_reference_models`, `p3_08_pandemic_variant`, `p3_09_lasso_selected`, three figures `p3_0*.png`, and `p3_results_summary.md` (the same tables in markdown). The write-up is `reports/modeling_report.md`.

**To reproduce the committed numbers exactly, install `xgboost` and `prophet`** (`pip install xgboost prophet`). Without them the run still works, skips those two families with a warning and runs 420 of the 480 configurations, but the model choice and final-model table can then differ. Results are deterministic (fixed seeds): re-running eight sampled configurations, including Random Forest, XGBoost, Prophet and SARIMAX, reproduced the saved forecasts to about 1e-16.

No real data? `python tests/make_synthetic_root.py /tmp/fake_root`, then add `--root /tmp/fake_root` to either script. The synthetic data is random numbers with the real column names; it only proves the code runs.

## Phase 4: trading strategy and simulation

Three strategies on the Phase 3 forecasts: binary contracts on the PCE print against real Kalshi prices (Strategy 1), ETF trades on release days (Strategy 2, stopped at a feasibility check), and a monthly consumer-vs-staples ETF tilt (Strategy 3). The rules and pass/fail criteria are in `docs/phase4_spec.md`, written before the results; the write-up is `reports/trading_report.md`. The shared code is `src/trading.py`.

Phase 4 needs only the `p3_*` tables (in git) and the market data in `data/market/<date>/`. The Oct 8, 2026 pull is on the team Drive; copy it into `data/market/2026-10-08/`, or pull fresh data (no API keys needed, a new dated folder each time):

```
python src/market_data.py kalshi        # Kalshi KXPCECORE contracts and daily quotes
python src/market_data.py etf           # daily closes for 12 ETFs (Yahoo via yfinance, Stooq as fallback)
```

Then, with `D=data/market/2026-10-08`:

```
python src/run_phase4.py --rule fixed --kalshi $D/kalshi_KXPCECORE_markets.csv $D/kalshi_KXPCECORE_quotes.csv   # Strategy 1, about 30 seconds
python src/release_check.py --market-dir $D                                                          # Strategy 2 check, seconds
python src/release_check_cpi.py --market-dir data/market/2026-10-13 --etf-prices $D/etf_prices.csv  # CPI release-day check (spec 12.5), seconds
python src/sector_tilt.py --prices $D/etf_prices.csv --rule fixed                                    # Strategy 3, about 4 minutes
python src/validate_phase4.py                                                                        # automated checks (21)
```

On Windows, write the paths out instead of using `$D`. `--rule fixed` (on `run_phase4.py` and `sector_tilt.py`) uses the fixed simple models chosen on Oct 13 (spec 12.1), which the committed tables use since Nov 8; leave it out to get Phase 3's selection rule (the Oct 9 results are kept as `p4_02_summary_p3rule.csv` and `p4_06_sector_summary_p3rule.csv`). `validate_phase4.py` detects which rule the tables were made with; `--quick` skips the Monte Carlo. Without `--kalshi`, Strategy 1 runs against the stand-in markets only.

Outputs (all under `reports/`): `tables/p4_01_trades` (every contract trade), `p4_02_summary` (Strategy 1 metrics, bootstrap and verdict per arm and market), `p4_03_skill_dial`, `p4_04_market_noise`, `p4_05_oracle` (upper bound only), `p4_06_sector_summary` and `p4_07_sector_months` (Strategy 3), `p4_08_release_day` and `p4_09_release_corr` (Strategy 2), figures `p4_01_equity`, `p4_02_skill_dial` (each also as `_kalshi`) and `p4_03_sector_equity`, and `p4_results_summary.md`. Runs are deterministic (fixed seeds): re-running from a clean checkout reproduced every committed table exactly.

## Phase 4 redo (Oct 13): before-CPI and after-CPI strategy sets

Fiserv asked for one set of strategies that use FSBI between its release (the 1st) and the CPI release, and one after CPI. Rules and pass criteria: `docs/phase4_spec.md` section 12.

**Part 1, FSBI vs Kalshi's CPI market:**

```
python src/market_data.py kalshi --series KXCPI --series KXCPICORE      # into data/market/<today>/
python src/run_phase4b_cpi.py --market-dir data/market/2026-10-13       # about a minute; --quick skips the Monte Carlo
```

Outputs `reports/tables/p4b_*.csv` and `reports/p4b_results_summary.md`; the script ends with its own timing and leakage checks (16).

**Part 2, CPI forecasting models (Phase 3 extension):**

```
python src/run_phase3.py --cpi --jobs 2     # CPI and core CPI on day 5, all model families; about 12 minutes; writes p3_cpi_*
python src/validate_phase3.py --cpi         # 38 checks
```

Write-up: section 9 of `reports/modeling_report.md`.

**Part 3, FSBI sectors vs ETFs between the FSBI release and the CPI release (Strategy 5):**

```
python src/sector_window.py --prices data/market/2026-10-08/etf_prices.csv     # seconds; writes p4c_* and reports/p4c_results_summary.md
```

## Phase 5: performance evaluation and sensitivity

Re-scores every strategy from Phase 4, the redo and the Oct 28 reset: one comparison table with the same metric definitions (cumulative return, volatility, Sharpe, Sortino, max drawdown, win/loss), scored against the brief's naive or historical benchmarks and against each strategy's own pre-set criteria; a Monte Carlo on PCE forecast uncertainty for the sector tilt; a skill dial and optimistic, pessimistic, cost and risk-control scenarios. Rules: `docs/phase4_spec.md` section 14 (fixed before running). Write-up: `reports/phase5_report.md`.

Run after the two Phase 4 commands above with `--rule fixed`:

```
python src/phase5.py --prices $D/etf_prices.csv --kalshi $D/kalshi_KXPCECORE_markets.csv $D/kalshi_KXPCECORE_quotes.csv   # about 2 minutes, 39 checks
```

Fresh-data check, after a Phase 1 and 3 rebuild on newer data in a separate copy of the repo: `python src/phase5_fresh.py --preds data/fresh_2026-11-08/p3_predictions.csv --market-dir data/market/2026-11-08` (writes `p5_05_fresh`). `--sims 200` gives a quick check. Outputs: `reports/tables/p5_00_checks` to `p5_04_scenarios`, figures `p5_01_skill_dial` and `p5_02_monte_carlo`, and `reports/phase5_results_summary.md`. It reads the CPI contract, sector-pair and reset-track results from their tables in git, so it needs only the Oct 8 market folder.

## Phase 6: dashboard

```
pip install dash plotly scipy
python -m dashboard.app                                            # then open http://127.0.0.1:8050
python -m dashboard.app --export reports/dashboard_snapshot.html   # one self-contained HTML file (no server needed)
python -m dashboard.app --export FILE.html --without-data          # same, with no FSBI values in it
```

Five tabs: summary, forecasts vs actuals, FSBI indicators, trading results, insights and recommendations. It's written for Fiserv as the reader: plain labels instead of internal codes and statistics terms, and each chart names its source table in a small note at its foot. It reads the tables in `reports/tables/` (in git), so it runs on a fresh clone. Two panels on the FSBI tab (the time series and the scatter) also need `data/interim/monthly_national.csv`; without `data/` they show a note.

What each tab has:
- **Summary:** the answer under the title, a short "what this shows" note, four headline numbers, and the two charts that carry the argument (`00_headline`, `p5_01`). The strategy chart is grouped the way Fiserv asked on Oct 13: before CPI (FSBI's early window), after CPI, and the Oct 28 reset ideas.
- **Forecasts vs actuals:** forecast against the published value for any target, forecast date and model family, with and without the FSBI core; the with/without comparison for every model family; and **key factors**, the columns Lasso keeps and their coefficients (`p3_09`), with FSBI columns in orange.
- **FSBI indicators:** FSBI against a public series over time; a **scatter** of the two (same month, or FSBI 1 to 3 months earlier); **what is left once public data is known** (partial correlations, table `07`); and the lead/lag correlations (table `06`).
- **Trading results:** the sortable, filterable comparison table (`p5_01`; eight main columns shown, the rest under Toggle columns), grouped by window; equity and drawdown curves for every strategy; the skill dial (`p5_03`); a **scenario chart** you can switch between optimistic/pessimistic PCE, trading costs and risk controls, for return, Sharpe or max drawdown (`p5_04`); the Monte Carlo (`p5_02`); the fresh-data months (`p5_05`).
- **Insights and recommendations:** what a better forecast would be worth (with the before-CPI skill-dial chart), what would change the answer, and the team's recommendations (labelled as suggestions). It also explains that Kalshi stands in for ForecastEx.

Where things live: `dashboard/app.py` (layout and callbacks), `figures.py` (one function per chart), `data.py` (loaders), `story.py` (all the words; every number in them is read from a table at run time), `export.py` (the static file), `assets/style.css` (the theme; chart colours are in `figures.py`).

The static export has the same tabs, text, captions and charts, and its dropdowns work (every option is drawn in advance). Three things are fixed in it: forecasts use pandemic rows excluded and first-release actuals, the FSBI series use the sales measure from Jul 2022 on, and the comparison table is a plain table. **An export made with `data/` present contains FSBI values, so don't commit it** (`reports/dashboard_snapshot.html` is gitignored); `--without-data` writes a copy with no FSBI values.

Checks (run from the repo root; exit 1 on any failure):

```
python tests/check_dashboard_equity.py     # final equity vs cum_return_pct and benchmark_cum_return_pct in p5_01 (30 rows)
python tests/check_dashboard_drawdown.py   # lowest drawdown per arm vs max_drawdown_pct in p5_01 (18 rows)
python tests/check_dashboard_panels.py     # key factors vs p3_09, partial correlations vs table 07, scenario chart vs p5_04,
                                           # every number quoted in the text vs its table, the before/after-CPI grouping, plain wording, and the export (41 checks)
```

All three passed on Nov 23: 30 of 30, 18 of 18 and 41 of 41. The first two need pandas, scipy and plotly; the third also needs dash.

## Bonus phase (suggestion, outside Fiserv's outline): five more FSBI tests

`notebooks/03_bonus_fsbi.ipynb` (source `03_bonus_fsbi.py`, helpers in `src/bonus_helpers.py`) tests five angles Phases 2 and 3 did not cover: FSBI services sectors vs PCE services, FSBI vs Kalshi's forecast miss, regional FSBI vs regional CPI, direction and big-month calls, and FSBI vs the advance retail sales report. Tests and pass criteria are fixed in the notebook header. It needs the regional CPI pull first:

```
python src/acquire_bonus.py            # 4 Census-region CPI series into data/fred_raw/<date>_bonus/ (needs FRED_API_KEY)
jupytext --to ipynb notebooks/03_bonus_fsbi.py   # only if you edited the .py
```

Then run the notebook top to bottom (about a minute). Outputs: `reports/tables/pb_*.csv`, `reports/figures/pb_01_summary.png`; write-up `reports/bonus_report.md`.

## Folder layout

```
run_all.py                 one-command rebuild
requirements.txt
data/FSBI_<range>/         raw FSBI files (never edited)
data/FSBI Data Dictionary.xlsx
data/fred_raw/<date>/      raw FRED pulls, dated, never overwritten
data/interim/              cleaned and aligned tables
data/processed/            feature tables, dictionary, validation outputs
docs/                      data dictionary, quality report, scaling note
src/acquire_fred.py        FRED pull (series + revision histories)
src/build_monthly_national.py   release calendar and national monthly table
src/build_panel.py         granular panel cleaning and encoding
src/build_features.py      the two feature tables and the dictionary
src/validate.py            automated checks
src/preprocess.py          feature selection and train-only scaling helpers
src/export_parquet.py, src/build_docs.py
src/eda_helpers.py        Phase 2/3 helpers: walk-forward forecasts, DM test, bootstrap correlations
notebooks/02_eda.py/.ipynb Phase 2 EDA
src/modeling.py            Phase 3: walk-forward models (OLS, Ridge, Lasso, RF, GBM, XGBoost, SARIMAX, Prophet)
src/run_phase3.py          Phase 3: bake-off, ablation, selection, live forecast
src/p3_extras.py           Phase 3: reference models, pandemic variant, Lasso selection tables
src/validate_phase3.py     Phase 3: automated checks
src/market_data.py         Phase 4: Kalshi and ETF pulls, loaders
src/trading.py             Phase 4: contract engine, sizing, settlement, Monte Carlo
src/run_phase4.py          Phase 4: Strategy 1 (binary contracts)
src/release_check.py       Phase 4: Strategy 2 feasibility check
src/release_check_cpi.py   Phase 4 redo: CPI release-day check (spec 12.5)
src/sector_tilt.py         Phase 4: Strategy 3 (sector tilt)
src/validate_phase4.py     Phase 4: automated checks
src/phase5.py              Phase 5: comparison, Monte Carlo, sensitivity
src/phase5_fresh.py        Phase 5: fresh-data paper trade
dashboard/                 Phase 6: Plotly Dash app (app.py, figures.py, data.py, story.py, export.py, assets/)
data/market/<date>/        Phase 4 market data pulls (not in git)
tests/make_synthetic_root.py   fake data with the real schema, for smoke tests only
reports/                   EDA, modeling and trading reports, figures, tables
docs/phase4_spec.md        Phase 4 rules and pass/fail criteria
```

## Open items

- Confirm with Fiserv: real-index deflator and publication timing, latest month and usual publication day, SpendTrend access, terms of use, full NAICS 6 history. FSBI's release on the 1st was confirmed Sep 25 (`FSBI_LAG_DAYS = 1`); assumed lags remain for consumer sentiment, fed funds and the 10-year yield.
- The manual web spot check of 5 values per series (`data/processed/spot_check_sample.csv`) is still to be done by a person.
- Deferred to Phase 2/3: feature-set size, sales-weighted state breadth, mapping FSBI sectors to PCE categories.
