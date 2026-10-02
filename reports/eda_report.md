# Phase 2: Exploratory data analysis

Fiserv capstone, Georgia Tech QCF. Draft, Oct 1, 2026.

Everything in this report is produced by `notebooks/02_eda.ipynb` (source: `notebooks/02_eda.py`), which runs top to bottom after `python run_all.py`. Each number below names the table in `reports/tables/` it comes from, and the figures are in `reports/figures/`. Data is the Phase 1 vintage (FSBI download of Sep 24, 2026 covering Jan 2019 to Aug 2026; FRED pull `2026-09-24b`). Rebuilding from Emma's raw files reproduced her processed tables exactly, with 47 of 47 validation checks passing.

## The short version

On the evidence so far, the FSBI is **not** a useful leading predictor of monthly PCE or CPI once you control for what is already public on the forecast date. That holds for every target we tested, on both forecast dates, in sample and out of sample.

- **Raw monthly correlations are weak.** Excluding the pandemic, FSBI sales MoM correlates 0.25 with PCE spending MoM and close to 0 with every price target. Every 90% interval includes zero. (Table 06)
- **Controlling for public data wipes out what's left.** After controlling for the target's own history and the data public on the forecast date, FSBI's partial correlation is about 0 everywhere. The one exception is FSBI sales YoY (NSA) against core CPI MoM on day 5, at 0.23. (Table 07)
- **Out of sample, adding FSBI never helps.** Adding FSBI to the best model without it never lowers the error. It is slightly worse for all 8 target and date combinations. None of the differences is a significant improvement, and two are significantly *worse* (day-5 PCEPI and CPI). (Table 08, figure 07)
- **The one surviving lead fails out of sample.** It is worse than the AR model in both test windows we tried. (Table 09b)
- **The strong YoY correlations are a shared trend, not a lead.** FSBI sales YoY correlates 0.6 to 0.9 with every YoY target, but the correlation stays flat whether FSBI is lagged 0 or 6 months. That flat profile is what a common slow trend looks like, and the trend here is the 2022 to 2024 disinflation. FSBI YoY also fails a stationarity test in this sample. (Tables 02 and 06, figure 05)
- **The monthly relationship has faded.** Across fully post-pandemic 24-month windows, the correlation between FSBI sales MoM and PCE spending MoM fell from 0.31 (window ending Jun 2024) to 0.04 (Aug 2026). Against CPI MoM it went from 0.17 to −0.22. (Figure 04)

This is the kind of rigorous negative result the handoff notes say is acceptable. It also tells Phase 3 where to look, which is section 6.

## 1. What was tested, and how

**Targets.** All targets are first-release values, since that is what a live forecast is scored against. They cover PCE spending, PCEPI and core PCEPI on the PCE side, and CPI and core CPI. Each is tested in MoM and YoY form.

**Forecast dates.**
- **Day 19 (Phase 1 PCE table).** CPI, core CPI and retail sales for the target month are already public on this date.
- **Day 5 (Phase 1 CPI table, joined with the PCE targets).** This is a suggestion that goes beyond the outline. On day 5, CPI and retail sales for the target month are not out yet, so FSBI's publication lead is at its largest. If FSBI has an edge anywhere, it should show up here. The pairing is valid because every day-5 feature is real-time and PCE is published around day 29.

**Information sets.**

| | Day 19 | Day 5 |
|---|---|---|
| AR | target's last 3 published values | same |
| Public | CPI MoM, core CPI MoM, retail sales MoM for month t | the same three for month t−1 |
| FSBI core | sales MoM SA, transactions MoM SA, sales YoY NSA | same |

**Out-of-sample design.** The design follows the handoff rules:
- Walk-forward, one month at a time, with an expanding window and a one-row gap.
- Ridge regression, with the imputer, scaler and penalty all fitted on training rows only.
- Test window from Jul 2023 to the latest month (about 36 months), with every model scored on the same months.
- Two training variants. In "exclude," pandemic rows (Mar 2020 to Jun 2022) are dropped from training. In "dummy," they are kept with an indicator.
- Significance comes from a Diebold-Mariano test with the small-sample correction.

**Correlations.** Correlations use growth rates only, with 90% moving-block bootstrap intervals (block of 6 months), because about 50 to 60 ex-pandemic months is a small sample.

## 2. Descriptive statistics and stationarity

The full summary, on both the full and ex-pandemic samples, is in table 01. Three points matter for modeling.

- **Use growth rates, not levels.** Index levels are non-stationary: the ADF test fails to reject a unit root (p of 0.52 to 0.97) and KPSS rejects stationarity, for FSBI sales and for the PCE, PCEPI and CPI levels. MoM growth rates are stationary (ADF p ≤ 0.006, KPSS does not reject), apart from a mixed result for PCEPI MoM. (Table 02)
- **FSBI YoY is not stationary in this sample** (ADF p = 0.62 for SA, 0.58 for NSA). Correlations between YoY series are therefore exposed to the same spurious-trend problem as levels, which matters for section 4.
- **Monthly targets have little persistence**, which makes "same as last month" a weak benchmark for MoM targets (section 5).

## 3. Trends, seasonality and structural breaks

**Trends.** FSBI sales and PCE spending move together closely through the pandemic swings, and from 2023 they drift apart: FSBI sales YoY settles around 1 to 3%, while PCE spending YoY stays around 5 to 6%. On the price side, FSBI sales YoY follows the 2022 to 2023 disinflation, then flattens below CPI and PCEPI. (Figure 01)

**Seasonality.** The NSA series are strongly seasonal. The STL seasonal strength is 0.59 for sales and 0.66 for transactions, with a peak-to-trough swing of about 17 to 18%. Sales are lowest in February and highest in May. The SA series show no leftover month-of-year pattern (ANOVA p = 0.95), and SA and NSA YoY correlate 0.93 outside the pandemic. That supports using NSA YoY as the robustness check for seasonal-adjustment revisions, as Phase 1 planned. (Table 03, figure 03)

**Structural breaks.** The Chow tests are in table 04.
- **Mar 2020.** There is no detectable change in the MoM relationships. The before-sample is only 13 months, so this test has little power.
- **Jul 2022.** The PCE spending YoY relationship breaks clearly (F = 18.5, p < 0.001). The MoM relationships do not.
- **Jan 2026.** The PCE spending YoY relationship shifts (F = 8.9, p = 0.001). The gap between FSBI sales YoY and PCE spending YoY widened from −2.1 pp on average (Jul 2022 to Dec 2025) to −4.6 pp (Jan to Jul 2026), and it became much steadier (standard deviation 1.5 down to 0.5) (table 05). That fits the Jan 2026 outlet-count update and the Dec 2025 rebuild changing the index's level relationship. There are only 7 months after the break, so treat this as something to confirm with Fiserv, not a settled finding. The MoM relationships show no break at Jan 2026, but they couldn't show much with so few months.

## 4. Lead/lag analysis

**Cross-correlations (table 06, figure 05).** For lags k = 0 to 6, we correlate FSBI(t−k) with target(t), excluding the pandemic. Lag k = 0 is already a lead in calendar time: FSBI for month t is published on the 1st, versus around day 12 for CPI and day 29 for PCE.

- **MoM.** The only correlations above 0.2 at k = 0 are FSBI sales (0.25) and transactions (0.31) against PCE spending MoM, and both 90% intervals include zero. Against PCEPI, core PCEPI, CPI and core CPI, every lag sits between −0.24 and +0.15. Across all 70 MoM pairs and lags, 8 intervals exclude zero. All 8 are small and negative, and at k ≥ 2. That is about the 7 you would expect by chance from 70 tests at 90%, so nothing at k ≥ 1 is a usable lead.
- **YoY.** Correlations run from 0.37 to 0.91, but they are about the same at every lag from 0 to 6. A real leading relationship would peak at a specific lag. A flat profile is what two series sharing a slow trend look like. Combined with FSBI YoY failing the stationarity test, these correlations are not evidence that FSBI leads anything.

**Partial correlations (table 07, figure 06).** This is the question that actually matters: once you account for what is already known on the forecast date, does FSBI still tell you anything?

| FSBI sales MoM vs | raw | after AR | after AR + public |
|---|---|---|---|
| PCE spending MoM, day 19 | 0.25 | 0.07 | −0.22 |
| PCE spending MoM, day 5 | 0.25 | 0.06 | 0.04 |
| PCEPI MoM, day 19 | 0.03 | −0.01 | −0.06 |
| Core PCEPI MoM, day 19 | 0.00 | 0.05 | −0.12 |
| CPI MoM, day 5 | 0.05 | −0.01 | 0.01 |
| Core CPI MoM, day 5 | 0.02 | 0.02 | 0.05 |

All of these intervals include zero. The reason is clear on day 19: by then, retail sales for month t (correlation 0.88 with PCE spending MoM after Jul 2022) and CPI for month t (0.87 with PCEPI MoM) are already public, and they carry everything FSBI would.

The only clearly positive partial correlation that survives is FSBI sales YoY (NSA) against core CPI MoM on day 5: 0.23, with an interval from 0.12 to 0.41. Out of sample, adding that one column to the AR model *raises* RMSE, from 0.097 to 0.100 for Jul 2023 onward and from 0.098 to 0.100 for Jul 2024 onward (DM p = 0.26 and 0.47). It fails for core PCEPI and headline CPI as well. (Table 09b)

## 5. Benchmarks: how hard is each target to beat?

Out-of-sample RMSE in percentage points, Jul 2023 onward, with pandemic rows excluded from training (table 08b, figure 07):

| Date | Target | Naive | Mean | AR | AR+public | AR+public+FSBI | DM p* |
|---|---|---|---|---|---|---|---|
| day 19 | PCE spending MoM | 0.349 | 0.250 | 0.256 | **0.161** | 0.166 | 0.56 |
| day 19 | PCEPI MoM | 0.177 | 0.159 | 0.161 | **0.091** | 0.094 | 0.21 |
| day 19 | Core PCEPI MoM | 0.119 | **0.092** | 0.093 | 0.099 | 0.102 | 0.37 |
| day 5 | PCE spending MoM | 0.353 | **0.250** | 0.256 | 0.267 | 0.267 | 0.32 |
| day 5 | PCEPI MoM | 0.182 | **0.159** | 0.161 | 0.160 | 0.160 | 0.02 |
| day 5 | Core PCEPI MoM | 0.119 | **0.092** | 0.093 | 0.094 | 0.095 | 0.26 |
| day 5 | CPI MoM | 0.271 | 0.232 | **0.229** | 0.233 | 0.235 | 0.09 |
| day 5 | Core CPI MoM | 0.118 | 0.100 | **0.099** | 0.102 | 0.102 | 0.23 |

\* DM test of AR+public+FSBI against the best model without FSBI in that row. A positive statistic means the FSBI model is worse. The two p-values below 0.10 (day-5 PCEPI and CPI) are cases where adding FSBI made the forecast significantly *worse*.

Four takeaways:

1. **For MoM targets, "same as last month" is the wrong bar.** The training mean beats it by 10 to 30% on every target. The prior teams reported losing to the naive forecast. On MoM targets, beating it is the minimum, not an achievement. The bar Phase 3 has to clear is AR+public on day 19 and the training mean (or AR) on day 5.
2. **On day 19, public data does most of the work for headline targets.** AR+public cuts the naive RMSE roughly in half for PCE spending and PCEPI. For core PCEPI, nothing beats the plain training mean.
3. **On day 5, nothing beats the training mean or AR by much.** That is the date where FSBI should help most, and it doesn't.
4. **How the pandemic is handled matters about as much as any feature does.** Keeping the pandemic rows with a dummy improves AR+public in 7 of the 8 cases: for example core PCEPI on day 19 goes from 0.099 to 0.084 and PCEPI on day 19 from 0.091 to 0.079. The exception is PCE spending on day 19, which goes from 0.161 to 0.216. Even with the dummy, adding FSBI still never helps. (Table 08) Phase 3 should treat this choice as a tuning decision made inside CV.

**Revision noise (table 10).** Measured as std(first − latest) / std(first) outside the pandemic, revision noise is 0.54 for PCE spending MoM, 0.45 for core PCEPI MoM, 0.36 for PCEPI MoM, 0.30 for CPI MoM and 0.38 for core CPI MoM. For YoY targets it is 0.32 or less, and for CPI YoY it is close to zero. So for PCE spending MoM, revisions are about half as large as the first-release movement itself, which puts a floor under how well any model can score.

## 6. Recommendations for Phase 3 (the feature selection rationale)

These answer the open decisions in section 7 of the handoff notes. They are recommendations, so the team should confirm them.

**Which PCE target.** I recommend making **core PCEPI MoM (first release)** the primary PCE target and keeping **PCE spending MoM** as a secondary.
- Core PCEPI is the print the market and the Fed watch, so it is the one that matters for the trading phase.
- Its revision noise (0.45) is lower than spending's (0.54).
- It is the hardest target to beat: on both dates the training mean wins (0.092). That makes it a clean test. If FSBI can't improve on the mean here, the "leading predictor" claim fails on the target that matters most.
- PCE spending is the target FSBI fits best conceptually. It is the only one where FSBI shows any raw correlation, so it deserves a fair test. But it is dominated by retail sales on day 19, and half of its first-release movement is later revised away.

**Which target form.** I recommend MoM.
- YoY targets are mostly known in advance: 11 of the 12 months are already published.
- The YoY correlations in this sample come from a shared trend.
- Monthly prediction-market contracts settle on the monthly print.
- The surprise-versus-consensus form can't be tested yet, because the repo has no consensus history. It is worth testing only if a free source of historical consensus forecasts turns up.

**First release or latest.** I recommend scoring on first release and reporting latest as a robustness check.

**Which forecast date.** I recommend reporting both dates. Day 19 matches the outline, and day 5 (suggested) is where FSBI's publication lead is largest. If FSBI fails on day 5, the timing argument for it is gone. It is also worth asking Fiserv whether the index publishes before the 1st. A forecast on day 1 or 2, before the employment report, would be the cleanest test.

**Feature families (table 09, change in RMSE when each family is added to AR+public, across the 8 combinations):**

| Family | Median change | Range | Recommendation |
|---|---|---|---|
| FSBI core (3 columns) | +0.9% | 0.0 to +4.1% | **keep** as the FSBI block in the ablation |
| FSBI headline SA | −0.4% | −6.4 to +10.8% | keep as an alternative block (none of its gains are significant: best DM p = 0.19) |
| FSBI state breadth | +2.1% | −6.0 to +8.1% | optional, low priority |
| FSBI NSA only | +3.4% | −0.2 to +18.4% | use only for the SA-revision robustness run (`sa="nsa_only"`) |
| FSBI lags / moving averages / changes | +13.8% | +0.7 to +41.2% | **drop** |
| FSBI sectors (26 columns) | +25.3% | +0.6 to +43.6% | **drop** (this confirms Team 3's finding) |

Following this cuts the FSBI block from about 80 to 90 baseline columns to 3 to 8, and the full model to about 10 features: 3 AR, 3 public and 3 FSBI. That solves the "145 features for 75 months" problem through economics rather than pruning. Phase 3 should still confirm the choice inside cross-validation.

**Model shape.** With about 75 usable months and these effect sizes, the comparison that answers goal 1 is the ablation (AR, then AR+public, then AR+public+FSBI). Use ridge or OLS, with one tree model as a check. LSTMs and large ensembles have nothing to find here and will overfit.

**Outliers and the pandemic.** I recommend not dropping rows. Run both training variants (exclude, and dummy) and pick inside CV, since neither one wins everywhere.

**Granular panel (a suggestion, low priority).** Using today's revised data and only descriptively, services sectors track PCE services YoY closely after Jul 2022: other services 0.92, food services 0.81, arts and recreation 0.79, health care 0.60. The retail sector tracks goods spending weakly (0.36). (Table 11) A sector-to-PCE-services bridge is the only panel idea with a visible signal, but it is a YoY correlation, so the trend caveat in section 4 applies. Test it once before spending more time on it.

## 7. Limitations

- **Short sample.** There are about 36 test months, and the DM test has low power at that size. "No significant improvement" also means "a small improvement can't be ruled out." Effects as large as the gain from adding public data on day 19 (35 to 45% of RMSE) do show up clearly, so FSBI's contribution is at most small.
- **Restated history.** FSBI history was rebuilt in Dec 2025, so these backtests use cleaner FSBI data than was available in real time. That biases the results *toward* FSBI, which makes the negative result more convincing, not less.
- **Real-index timing.** This is still unconfirmed by Fiserv, and the implied-price features were not part of the day-5 tests (they are leakage-flagged there).
- **Remaining assumptions.** The publication lags for consumer sentiment, fed funds and the 10-year yield are still assumed. None of those series is used in the tests above.
- **Jan 2026 break.** The evidence rests on 7 months.

## 8. Questions this adds for Fiserv

1. Did the Jan 2026 outlet-count update change the index's level relative to national spending measures? FSBI sales YoY now runs about 4.6 pp below PCE spending YoY, versus about 2.1 pp below in 2022 to 2025.
2. Is any FSBI series available before the 1st of the month (a flash estimate, or a weekly or daily series through SpendTrend)? FSBI's only structural advantage is timing, and in these tests timing is not enough at monthly frequency.
3. The 2006 history extension is now the most valuable thing Fiserv could provide. It would roughly triple the sample and give the DM tests real power.
