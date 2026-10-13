# Phase 3: PCE forecasting models

Fiserv capstone, Georgia Tech QCF. Draft, Oct 2, 2026. Produced by `python src/run_phase3.py --jobs 2` (480 configurations, about 34 minutes on 2 cores), then `python src/p3_extras.py`, then checked with `python src/validate_phase3.py` (38 of 38 checks pass). Every number below names the table in `reports/tables/` it comes from; `reports/p3_results_summary.md` is the auto-generated version of the main tables. Draft status: the team has not yet confirmed the target choice or the model-selection rule (section 1).

Code: `src/modeling.py` (models), `src/run_phase3.py` (runs everything), `src/validate_phase3.py` (checks). Data is the Phase 1 vintage (FSBI download of Sep 24, 2026; FRED pull `2026-09-24b`).

## The short version

On the current data, FSBI does not improve the PCE forecast. The conclusion is the same as Phase 2's, now tested with nine model families instead of one.

- **No significant gain from FSBI over the best model without it.** The model with the lowest error on the Jul 2023 to Jun 2024 window, with and without FSBI, was compared on Jul 2024 onward for all 6 target and date combinations. The DM p-values are 0.22 to 0.73, and the FSBI model has lower hold-out error in 3 of 6, all on day 5 (table p3_03).
- **Across model families, FSBI more often hurts than helps.** Adding the 3-column FSBI core to history plus public data lowered RMSE in 35 of 108 model-by-set comparisons for first-release targets (4 with DM p < 0.10) and raised it or left it unchanged in 73 (22 significantly worse at p < 0.10). The 4 significant gains are all tree models whose no-FSBI version was weaker than a linear model without FSBI (section 2). (Table p3_02)
- **Where there is a gain, it comes from public data, not FSBI.** On day 19, CPI and retail sales for the target month cut hold-out RMSE for PCE spending from 0.234 (training mean) to 0.134 and for PCEPI from 0.160 to 0.079 (Lasso on AR+public; table p3_07). This is Phase 2's finding, confirmed with more models.
- **Core PCEPI, the primary target, is not forecastable beyond its mean here.** On the hold-out the training mean has RMSE 0.090 (day 19), and neither the rule's final model (0.096) nor the best simple model, Lasso on AR+public (0.085, DM p = 0.42), beats it significantly. On day 5 the rule's final models do not beat the training mean on the hold-out for any target. (Tables p3_03, p3_07)
- **The selection rule I proposed picked poorly.** Choosing the best candidate on a 12-month window selected complex models (Gradient Boosting, Random Forest) that did worse on the hold-out than a plain Lasso, and in 4 of 6 cases than the training mean (section 4). The team should decide whether to keep that rule before Phase 4 uses its output.

For goal 1: the leading-predictor claim is **not supported** on this sample. For Phase 4: a PCE forecast has value on day 19 for PCE spending and PCEPI, and none of that value comes from FSBI.

## 1. What was tested, and how

**Targets.** Month-over-month growth, first release, scored in percentage points. Core PCEPI is the primary target; PCE spending and PCEPI are secondary. This follows the Phase 2 recommendations (CLAUDE.md, section 7). Both of those are still marked "team to confirm" there.

**Forecast dates.** Day 19 (the Phase 1 PCE table; CPI and retail sales for month t are public) and day 5 (the CPI table joined with the PCE targets, the earlier date where FSBI's publication lead is largest). Same as Phase 2.

**Information sets.**

| Set | Contents |
|---|---|
| AR | the target's last 3 published values |
| AR+public | AR plus CPI MoM, core CPI MoM and retail sales MoM (month t on day 19, month t−1 on day 5) |
| AR+public+FSBI | AR+public plus the FSBI core: sales MoM SA, transactions MoM SA, sales YoY NSA |
| AR+public+FSBI(NSA) | AR+public plus NSA-only FSBI columns (sales YoY, transactions YoY): the seasonal-revision robustness set |
| WIDE-noFSBI, WIDE+FSBI | every public column the feature dictionary allows (and, for the second, the FSBI columns Phase 2 did not reject), so the model chooses features inside each fold |

**Models.** Naive and training mean (benchmarks); OLS, Ridge, Lasso; Random Forest, Gradient Boosting, XGBoost; SARIMAX with the public and FSBI columns as exogenous regressors; Prophet with the same regressors; and `Ridge-P2`, Phase 2's own ridge, kept so Phase 3 numbers can be tied back to table 08. **LSTM was not run.** The outline lists it as optional, and a training window has about 25 to 45 usable rows. SARIMAX has no seasonal terms because the PCE targets are seasonally adjusted and Phase 2 found no month-of-year pattern in the SA series (table 03).

**Out-of-sample design.** Same as Phase 2: walk-forward one month at a time, expanding window, one-row gap, test window Jul 2023 to the latest month, every model scored on exactly the same months (a model that can't forecast a month removes it for all; one that misses more than 5% of months is dropped and listed in `p3_06_coverage.csv`). Every fitted object is fitted on training rows only: imputer, scaler, hyperparameters, SARIMAX orders and Prophet settings. `validate_phase3.py` tests this directly by scrambling the future and checking the forecast doesn't move.

**Tuning.** Scikit-learn models use `TimeSeriesSplit` inside each training window. SARIMAX orders ((0,0,0), (1,0,0), (1,0,1)) and Prophet's changepoint prior are chosen by squared error over the last 6 training months, each forecast one step ahead from earlier data only. Hyperparameters are re-chosen every 6 forecasts and reused in between. Grids are deliberately small: with 25 to 45 training rows a big search overfits the search.

**Pandemic rows.** Both variants run for every model: "exclude" drops Mar 2020 to Jun 2022 from training; "dummy" keeps them with an indicator. Phase 2 showed that this choice matters about as much as any feature does.

**Metrics.** RMSE and MAE (pp). Out-of-sample R² is measured against the walk-forward training mean, 1 − SSE_model / SSE_mean, so a positive value means the model beats the mean. A plain R² on the test set would reward getting the level right in a series that barely moves. Significance is a Diebold-Mariano test with the small-sample correction (`eda_helpers.dm_test`); negative means the first model is better.

**Choosing the best model.** The "best model" is picked on a selection window (Jul 2023 to Jun 2024, 12 months) and judged on a hold-out (Jul 2024 onward, about 25 months). Candidates are every model × set × pandemic variant. The best non-FSBI and the best FSBI candidate are each picked on the selection window only, and then compared with a DM test on the hold-out. **Rule for the final model (a suggestion; the team should confirm it):** use the FSBI model only if it has lower hold-out error at DM p < 0.10; otherwise the final model is the best non-FSBI model. The same rule applies on both forecast dates.

## 2. Benchmarks and the ablation

**Reproduces Phase 2.** The training mean, naive forecast and Phase 2's own ridge (`Ridge-P2`) match table 08 to four decimals (max absolute RMSE difference 0.0000; `validate_phase3.py`, check F). The Phase 3 machinery therefore starts from the same numbers as Phase 2.

**Best model with and without FSBI** (RMSE in pp, Jul 2023 to Jul 2026, 36 months, first release; best across every model, set and pandemic variant, from table p3_01). These are best-of-many on the months being scored, so they are optimistic for both columns, and differences of a few thousandths are ties.

| Date | Target | Training mean | Best without FSBI | Best with FSBI |
|---|---|---|---|---|
| day 19 | Core PCEPI MoM | 0.092 | 0.081 (Gradient Boosting, AR+public, dummy; R² 0.30) | 0.082 (Lasso, AR+public+FSBI NSA; R² 0.21) |
| day 19 | PCE spending MoM | 0.250 | 0.152 (Lasso, AR+public; R² 0.63) | 0.148 (Lasso, wide pool + FSBI; R² 0.65) |
| day 19 | PCEPI MoM | 0.159 | 0.077 (SARIMAX, AR+public, dummy; R² 0.78) | 0.076 (Lasso, wide pool + FSBI, dummy; R² 0.78) |
| day 5 | Core PCEPI MoM | 0.092 | 0.084 (XGBoost, AR+public, dummy; R² 0.23) | 0.088 (Random Forest, AR+public+FSBI; R² 0.09) |
| day 5 | PCE spending MoM | 0.250 | 0.245 (Ridge, AR+public, dummy; R² 0.01) | 0.245 (Lasso, AR+public+FSBI NSA, dummy; R² 0.01) |
| day 5 | PCEPI MoM | 0.159 | 0.155 (Ridge, AR+public, dummy; R² 0.10) | 0.156 (Prophet, AR+public+FSBI, dummy; R² 0.09) |

R² is out of sample, against the walk-forward training mean. The naive forecast is much worse (for example 0.349 for day-19 PCE spending). On day 5 the best models are barely better than the mean for PCE spending and PCEPI (R² 0.01 and 0.10) and somewhat better for core PCEPI (R² 0.23, picked after the fact); on day 19 the gain for PCE spending and PCEPI is large, and it is there with or without FSBI.

**The ablation** (same model and pandemic variant, with and without FSBI; table p3_02, figure `p3_01_ablation.png`). It has 204 comparisons in all (first-release and latest targets).

| FSBI set, first-release targets | Comparisons | FSBI lowered RMSE | Lowered, DM p < 0.10 | Raised, DM p < 0.10 |
|---|---|---|---|---|
| FSBI core (3 columns), vs AR+public | 108 | 35 | 4 | 22 |
| NSA-only FSBI columns, vs AR+public | 36 | 15 | 2 | 4 |
| Wide pool with FSBI, vs wide pool without | 36 | 14 | 5 | 6 |
| `_latest` targets, FSBI core (Ridge and Lasso) | 24 | 7 | 0 | 1 |

- The median change in RMSE from adding the FSBI core is +1.6% (both pandemic variants).
- With 204 tests, about 10 would show a significant gain at the 10% level by chance alone if FSBI did nothing (5% in each direction). 11 did. The comparisons share the same months, so they are far from independent and this count is only a rough guide.
- **Where the gains are.** All 4 significant gains for the FSBI core are tree models (Random Forest on day-19 core PCEPI, -6.3%; Gradient Boosting and XGBoost on day-5 PCEPI, -7.6% and -7.0%; Random Forest on day-5 core PCEPI, -5.9%). Their no-FSBI versions are weaker than a linear model without FSBI, so the gain is the FSBI columns helping a weak baseline. With FSBI, they only reach about the level of the best model without it: for day-19 core PCEPI, Random Forest with FSBI is 0.084 against 0.081 for the best model without FSBI, and for day-5 PCEPI, XGBoost with FSBI is 0.157 against 0.155. That is why the comparison against the best non-FSBI model in section 4 is the one that counts.
- **Where it hurts.** The FSBI core significantly raises the error of SARIMAX in 4 of 6 target and date pairs at p < 0.10 (for example day-5 PCE spending, +21.0%, p = 0.048), and of OLS (day-5 core PCEPI, +15%).
- By target: day-5 PCE spending is the least friendly (median +5.6%, no significant gains in 18 comparisons, 6 significantly worse). Day-19 core PCEPI is the closest to neutral for the linear models (Lasso: no change; Ridge: +3.2%).

## 3. Which models and which pandemic treatment

- **Linear models win or tie.** Lasso on AR+public is the best or within 0.005 of the best model in 5 of 6 combinations (all but day-5 PCE spending; day 19: 0.082 core, 0.152 PCE spending, 0.080 PCEPI; table p3_01, exclude-pandemic training). Ridge is close. OLS is clearly worse (for example 0.101 against Lasso's 0.082 for day-19 core PCEPI, and 0.106 against 0.092 on day 5), which is what you expect from 6 to 9 features and 25 to 45 training rows.
- **Trees do not beat linear models.** Random Forest, Gradient Boosting and XGBoost are within noise of Lasso on day-19 core PCEPI (0.086 to 0.089 on AR+public against 0.082) and clearly worse on PCE spending (0.190 to 0.220 against 0.152), as Phase 2 expected.
- **SARIMAX and Prophet.** SARIMAX is competitive on day-19 PCEPI (0.086, and 0.077 with the pandemic dummy) and worse elsewhere. Prophet is never the best model without FSBI. LSTM was not run.
- **Pandemic treatment** (table p3_08, dummy against exclude, median RMSE change over 32 model and set combinations per row):

| Date | Target | Median change with dummy | Combinations where dummy is better |
|---|---|---|---|
| day 19 | Core PCEPI MoM | -3.5% | 24 of 32 |
| day 19 | PCEPI MoM | -10.3% | 28 of 32 |
| day 19 | PCE spending MoM | +35.6% | 5 of 32 |
| day 5 | Core PCEPI MoM | +0.7% | 14 of 32 |
| day 5 | PCE spending MoM | +10.1% | 12 of 32 |
| day 5 | PCEPI MoM | +2.6% | 11 of 32 |

  The dummy helps the day-19 price targets and clearly hurts day-19 PCE spending, as Phase 2 found. It is a tuning choice, not a rule, and it is part of the model choice in section 4.

## 4. Selection window versus hold-out

Procedure (suggested rule, to be confirmed): pick the best candidate without FSBI and the best with FSBI on Jul 2023 to Jun 2024 (12 months), then compare them on Jul 2024 onward (24 months in table p3_03, 25 in table p3_07 because of different shared months). The final model is the FSBI one only if it is better at DM p < 0.10.

**Result (table p3_03).** FSBI never qualifies. DM p-values on the hold-out are 0.73, 0.68, 0.59 (day 19) and 0.63, 0.58, 0.22 (day 5). The best FSBI candidate has lower hold-out error in 3 of 6 cases, all on day 5 (PCE spending 0.238 against 0.243, PCEPI 0.158 against 0.162, core PCEPI 0.087 against 0.116), with no significance, and higher error in the three day-19 cases.

**The final models, and how they did on the hold-out** (tables p3_04 and p3_07; RMSE in pp, 25 months, mean = training mean):

| Date | Target | Final model (chosen on the selection window) | Final RMSE | Training mean | Lasso, AR+public (fixed reference) |
|---|---|---|---|---|---|
| day 19 | Core PCEPI | Gradient Boosting, AR+public, dummy | 0.096 | 0.090 | 0.085 |
| day 19 | PCE spending | Random Forest, AR+public, exclude | 0.200 | 0.234 | 0.134 |
| day 19 | PCEPI | SARIMAX, AR+public, dummy | 0.078 | 0.160 | 0.079 |
| day 5 | Core PCEPI | Gradient Boosting, AR+public, dummy | 0.120 | 0.090 | 0.090 |
| day 5 | PCE spending | Ridge, wide pool, dummy | 0.238 | 0.234 | 0.277 |
| day 5 | PCEPI | SARIMAX, AR+public, dummy | 0.162 | 0.160 | 0.160 |

The rule's pick beat the training mean on the hold-out in only 2 of 6 cases (day-19 PCE spending and PCEPI), and only the day-19 PCEPI case is significant (DM p = 0.055 in table p3_04 and 0.047 in table p3_07, because the two tables use slightly different sets of shared months). For day-19 core PCEPI the pick has an out-of-sample R² of -0.13, and for day-5 core PCEPI -0.78. A 12-month window cannot reliably choose between 9 families and 3 information sets and 2 pandemic variants, which is the noisy-model-choice limitation that CLAUDE.md warned about. **Reading the results:** the evidence supports "public data helps on day 19 for PCE spending and PCEPI" and "nothing helps otherwise", and it does not support any specific complicated model.

**Caveat on the fixed reference.** I added the Lasso AR+public column after seeing the Phase 2 and quick-run results, so it is not a clean out-of-sample choice. It is shown because it is simple, reproducible and uses no FSBI. Treat it as a candidate for the team to adopt in advance of Phase 4, not as proof that Lasso is best.

## 5. Robustness

- **NSA-only FSBI columns** (sales and transactions YoY, not seasonally adjusted; table p3_02, 36 comparisons): FSBI lowered RMSE in 15, with 2 significant gains and 4 significant losses. The two significant gains are Lasso on day-5 PCE spending (-11.2%, p = 0.091) and Gradient Boosting on day-5 core PCEPI (-5.2%, p = 0.073). Neither beats the best model without FSBI (section 2). The conclusion does not depend on seasonal adjustment.
- **Latest-vintage targets** (table p3_02, 24 comparisons, Ridge and Lasso): no significant gain, 1 significant loss. Using revised targets does not change the conclusion.
- **Wide candidate pools** (57 public columns on day 19, 53 on day 5, with and without 16 or 12 extra FSBI columns, features chosen inside each fold; table p3_02): 14 of 36 comparisons favor FSBI, 5 significantly (all on PCEPI or core PCEPI), and 6 are significantly worse. None is clearly better than the best model without FSBI (for example day-19 PCEPI: 0.076 against 0.077).
- **What Lasso picks.** Fitted once on all labelled, non-pandemic months for description (table p3_09; not a forecast): for core PCEPI on day 19 it keeps one column, core CPI for the target month; on day 5 it keeps no columns for any target, so its forecast is the mean. For day-19 PCE spending it keeps 9 columns, led by retail sales (+0.205) and CPI (+0.068), and no FSBI column. For day-19 PCEPI it keeps CPI (+0.094) and two FSBI columns with small coefficients: the implied price index (+0.020) and a state-breadth measure (-0.002). **The implied price index is FSBI sales divided by real FSBI sales, which Phase 1 found tracks CPI within 0.15 pp** (README, "two ideas that matter"), so it is a deflated copy of CPI and not independent FSBI information.

## 6. Recommendation for Phase 4

These are suggestions for the team to confirm. They follow from tables p3_03, p3_04 and p3_07.

1. **Decide the model-choice rule before Phase 4 uses its output.** The rule in section 1 gives final models that mostly do not beat the training mean on the hold-out. Options: (a) keep it and say so in the report; (b) adopt Lasso on AR+public as the fixed model for day-19 PCE spending and PCEPI, and the training mean for everything else, and state that this was chosen after seeing the results; (c) wait for longer history from Fiserv, which would make a model choice meaningful.
2. **Where a PCE forecast has value.** Day-19 PCE spending (RMSE 0.134 against 0.234 for the mean, DM p = 0.034) and day-19 PCEPI (0.079 against 0.160, p = 0.042), both on Jul 2024 onward. These are consequences of public data (CPI, retail sales) that are available on day 19, and FSBI is not needed. The core PCEPI target, which the Phase 2 report recommended as primary, is not forecastable beyond its mean in this sample. The team should be aware of that before building a strategy around it.
3. **Backtest inputs.** `p3_predictions.csv` for backtests, scored on Jul 2024 onward to stay clear of the model-choice window, and `p3_05_live_forecast.csv` for the live signal (Aug 2026, from the rule's final models; for day-19 PCE spending that is 0.89 pp, from the Random Forest final model, which was not the best model on the hold-out).
4. **A forecast of the print is not a forecast of a surprise.** There is no consensus history in the repo, so the trading phase needs a market-implied or consensus benchmark before it can claim an edge.
5. **Goal 2.** Goal 1 gates goal 2. With FSBI adding nothing, the strategy phase is about whether any PCE forecast beats the market, with FSBI as an optional extra. The team should decide with Fiserv whether that is still the question they want answered.

## 7. Limitations

- **Short sample.** About 36 test months and about 25 in the hold-out. The DM test has low power, so "no significant improvement" also means "a small improvement can't be ruled out". Gains as large as the one from adding public data on day 19 in Phase 2 (35 to 45% of RMSE) would show up clearly, so FSBI's contribution is at most small.
- **Noisy model choice.** The best-of-many pick is made on 12 months. Treat close calls as ties.
- **Tough benchmark.** The best non-FSBI model is chosen across many candidates on the same months it is compared on in the ablation. This leans against FSBI. The family-matched ablation (same model with and without FSBI) does not have this problem, so read both.
- **Restated history.** FSBI history was rebuilt in Dec 2025, so the backtest sees cleaner FSBI data than a live forecast would have. This biases toward FSBI.
- **Real-index timing and the Jan 2026 level break** are still open with Fiserv (CLAUDE.md, section 9).
- **Small grids, no LSTM**, for the reasons above.
- **Libraries.** All nine model families ran, with full coverage: 36 scored months in every group and no model dropped (`p3_06_coverage.csv`). Later warnings from individual failed fits are suppressed in the console output; a month that fails drops out for every model, and coverage would show it.
- **Multiple comparisons.** 204 ablation tests on overlapping months: 11 significant gains against about 10 expected by chance.
- **A reference model added after the fact.** The Lasso AR+public column in section 4 was chosen after seeing earlier results.

## 8. Questions this adds for Fiserv

1. The Phase 2 questions stand: whether any FSBI series is available before the 1st (a flash or weekly series), the effect of the Jan 2026 outlet-count update, and the 2006 history extension.
2. **The history extension matters even more now.** The hold-out is 25 months and the model choice is made on 12, so the choice between model families cannot be made reliably. Roughly three times as much history would make both the DM tests and the model choice meaningful.
3. Whether the real (inflation-adjusted) FSBI index is deflated with CPI. The one FSBI column Lasso keeps for day-19 PCEPI is the implied price index, so the answer decides whether that column is signal or a copy of CPI.

## 9. CPI extension (Oct 13, Phase 4 redo Part 2)

Fiserv's Oct 13 direction adds strategies that trade before CPI is published, so the same bake-off was run for **CPI and core CPI MoM on day 5** (CPI for month t is not out yet; FSBI is). Run with `python src/run_phase3.py --cpi --jobs 2` (160 configurations, all nine model families, both pandemic variants, about 12 minutes); checked with `python src/validate_phase3.py --cpi` (38 of 38 pass, including the scramble tests on the CPI rows and the tie-back to Phase 2's table 08 for CPI). Tables `reports/tables/p3_cpi_*.csv`, figures `reports/figures/p3_cpi_*.png`, summary `reports/p3_cpi_results_summary.md`. Test window Jul 2023 to Aug 2026, 35 months (Oct 2025 has no CPI).

**FSBI does not help forecast CPI either.**
- The best FSBI candidate against the best non-FSBI candidate, picked on Jul 2023 to Jun 2024 and compared on the 23-month hold-out: DM p = 0.49 (CPI) and 0.86 (core CPI) (`p3_cpi_03`).
- Same model with and without FSBI (`p3_cpi_02`, first release, 60 comparisons): FSBI significantly better in 3 (all on core CPI with the pandemic dummy: Prophet and two Random Forest runs), significantly worse in 9. At p < 0.10, chance alone gives about 6 "wins". For core CPI the median change from adding the FSBI core is −1.2%, too small to matter.

**CPI is barely forecastable on day 5 from anything.** Over the full window the best model for CPI (Random Forest on history plus public data, RMSE 0.210) beats the training mean (0.232) by 10% (`p3_cpi_01`), and not significantly on the hold-out (DM p = 0.35, `p3_cpi_03`). For core CPI nothing does better than the mean (0.100). That fits the Phase 2 benchmark table.

**Models used downstream.** By the team's Oct 13 decision (`docs/phase4_spec.md` 12.1) the strategies use the fixed models set before this run: Lasso on own lags plus day-5 public data (CPI RMSE 0.226, core 0.100), Lasso plus the FSBI core, and the training mean. Phase 3's selection rule is reported for completeness (`p3_cpi_04`) but not used: it would pick Random Forest for CPI and OLS with the pandemic dummy for core CPI, and the core CPI pick loses to the mean on the hold-out (0.112 vs 0.102). The Part 1 contract strategy (`p4b_*`) uses the same Lasso as this run.
