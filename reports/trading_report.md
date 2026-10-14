# Phase 4: trading strategy design and simulation

Fiserv capstone, Georgia Tech QCF. First draft Oct 9, 2026; updated Oct 14, 2026 for the redo Fiserv asked for on Oct 13 (two strategy sets, before and after CPI). Every number below names the table in `reports/tables/` it comes from. Rules and pass/fail criteria were fixed before results in `docs/phase4_spec.md` (sections 3 to 9 for the original strategies, section 12 for the redo).

How each part was produced (exact commands in the README):
- **Before-CPI set:** `python src/run_phase4b_cpi.py --market-dir data/market/2026-10-13` (Strategy 4, Kalshi CPI; 16 checks pass, `p4b_09`), `python src/sector_window.py --prices data/market/2026-10-08/etf_prices.csv` (Strategy 5, sector pairs; 5 checks pass, `p4c_03`), and the CPI model bake-off `python src/run_phase3.py --cpi` (`p3_cpi_*`, `modeling_report.md` section 9).
- **After-CPI set:** `python src/run_phase4.py --rule fixed --kalshi ...` (Strategy 1), `python src/release_check.py` (Strategy 2), `python src/sector_tilt.py --rule fixed` (Strategy 3) and `python src/release_check_cpi.py` (CPI release-day check; 8 checks pass, `p4d_03`), checked with `python src/validate_phase4.py --rule fixed` (21 of 21 pass). `reports/p4_results_summary.md` is the auto-generated version of the Strategy 1 tables.
- Market data: Kalshi core PCE and ETF prices from the Oct 8 pull (`data/market/2026-10-08/`), Kalshi CPI and core CPI from the Oct 13 pull (`data/market/2026-10-13/`), both on the team Drive.

Fiserv's outline for Phase 4: design trading strategies on forecast PCE, implement trading logic and risk management, simulate trades on a ForecastEx-style framework, and run Monte Carlo simulations. On Oct 13 Amit Panalkar asked us to build on FSBI's timing instead of its forecasting power: FSBI is published on the 1st, days before CPI (around the 10th to 13th). He asked for **two sets of strategies: one that uses FSBI in the window before CPI, PPI and PCE come out, and one after CPI is published.**

**Status: preliminary.** Two decisions made on Oct 13 (spec 12.1) still need the team to confirm: (1) fixed simple models instead of Phase 3's selection rule, and (2) the targets for each set (CPI and core CPI before CPI; core PCE and PCE spending after). Every result below already uses the fixed models; for the after-CPI set, Phase 3's rule (the Oct 9 run) is shown as a robustness row. Re-run Oct 14 with `--rule fixed`; `python src/validate_phase4.py --rule fixed` passes 21 of 21.

## The short version

**FSBI arrives first, but it doesn't carry anything the market doesn't already price, and no strategy built on it, before or after CPI, shows a tradeable edge.** That matches Phases 2 and 3: FSBI doesn't lead PCE or CPI once you control for public data.

**Before CPI** (trade between FSBI's release on the 1st and the CPI release):

| Strategy | Market | Result |
|---|---|---|
| 4A. Does FSBI predict Kalshi's CPI miss? | Kalshi CPI and core CPI, 49 to 57 months | **No.** All four Holm-adjusted p ≥ 0.82 (`p4b_02`). |
| 4B. Does Kalshi drift toward FSBI before the release? | same | **No.** All four Holm-adjusted p ≥ 0.79 (`p4b_03`). |
| 4C. Binary contracts on the CPI print (day 5) | Kalshi CPI and core CPI, 23 releases | **No edge.** CPI: every arm loses about 10%; Kalshi's forecast is 2.6 times as accurate as ours. Core CPI: about +6%, but the training mean makes the same (`p4b_06`). |
| 5. FSBI sector signal → matching ETF pair | XRT − SPY, XLY − XLP, XHB − SPY, 49 months | **No edge.** −8.8%, +5.1% (below always-long's +9.0%), −5.2%; none beats random timing (Holm p ≥ 0.42) (`p4c_02`). |

**After CPI** (trade once CPI is out; fixed models, Oct 14 re-run):

| Strategy | Market | Result |
|---|---|---|
| 1. ForecastEx-style binary contracts on the PCE print | **Real Kalshi core PCE prices**, 21 releases | **No edge.** Kalshi's own forecast is about twice as accurate as ours (`p4_02`). |
| 2. ETFs on PCE release days | TLT, IEF, SHY, SPY, XRT, XLY − XLP | **Nothing to trade.** ETFs don't move with the true PCE surprise (`p4_09`). |
| 2b. ETFs on CPI release days | SPY, TLT, IEF, XRT, XLY − XLP, 36 releases | **Nothing to trade under the pre-set rule**, but close: CPI does move bonds, the right way, just not significantly after the Holm adjustment (lowest adjusted p = 0.11, IEF; `p4d_02`). |
| 3. Monthly XLY/XRT vs XLP tilt on forecast spending | ETFs, 24 months | **Main arm +9.0%, no edge (3 of 5 criteria).** The FSBI arm passes, but not credibly from FSBI or from forecasting (`p4_06`). |

For goal 1, the answer carries through to trading in both sets: the FSBI arm never beats the non-FSBI arm in a way that survives a test. For goal 2: no tradeable edge, with or without FSBI, before or after CPI.

## 1. The framework (both sets)

- **Code:**
  - `src/trading.py` (contract engine, sizing, settlement, Monte Carlo)
  - `src/run_phase4.py` (Strategy 1)
  - `src/sector_tilt.py` (Strategy 3)
  - `src/release_check.py` (Strategy 2)
  - `src/run_phase4b_cpi.py` (Strategy 4, before CPI: Kalshi CPI tests A, B and C)
  - `src/sector_window.py` (Strategy 5, before CPI: FSBI sector pairs)
  - `src/market_data.py` (Kalshi, ETF and nowcast pulls and loaders; reads Kalshi's newer `-T-0.1` strikes and has the `"fsbi"` trade date, the 2nd)
- **Checks:** `src/validate_phase4.py` runs **21 checks, all passing**; the redo adds 16 (`p4b_09`) and 5 (`p4c_03`), all passing, including that every before-CPI trade date is after FSBI's release and before the CPI release it trades. They cover:
  - no look-ahead, via scramble tests that also catch a deliberate leak
  - every arm scored on the same events
  - P&L reconciling to contracts, prices and fees
  - Kelly and leverage caps, and the edge threshold
  - settlement and rounding math
  - total return reconciling to monthly returns
  - position size ignoring prices after entry
- **Signals:** walk-forward forecasts, first release. Three arms per strategy:
  - the main model, fixed (spec 12.1): Lasso on history plus public data for day-19 PCE spending and PCEPI and the training mean otherwise (after-CPI set), or Lasso on own lags plus day-5 public data (before-CPI set)
  - the FSBI model: the best FSBI model (after CPI), or the same Lasso plus the FSBI core (before CPI)
  - a no-skill benchmark (the training mean, or always-long for Strategies 3 and 5)
  - Strategy 4A/4B and 5 use FSBI columns directly as the signal, not a forecast.
- **Risk management:**
  - Strategy 1: quarter-Kelly sizing capped at 5% of equity and 500 contracts, and sizes halve after a 20% drawdown. No stop-loss, since contracts are held to settlement and the most you can lose is the premium.
  - Strategy 3: 10% vol targeting, leverage capped at 2, a 5% stop-loss and a 7% trailing stop.
  - Strategy 5: dollar-neutral, each leg 50% of equity, no leverage or stops (holding period 1 to 2 weeks).
  - Costs: Kalshi-style fees for contracts, 5 bps per leg for ETFs.
- **Monte Carlo:**
  - block bootstrap of returns, giving P(loss) and percentiles
  - random-timing shuffles, for Strategies 3 and 5
  - a forecast "skill dial", showing P&L as forecast error shrinks
  - noise added to market prices, for the stand-in markets

## 2. Before-CPI set (Strategies 4 and 5)

**Timing** (spec 12.2). FSBI for month t is out on the 1st of month t+1. The signal-only tests trade on the first trading day on or after the 2nd (the time of day of FSBI's release is unconfirmed) and exit at the close on the trading day before the CPI release. The forecast-based contracts trade on day 5, matching the day-5 feature table, and are held to settlement. Oct 2025 is skipped (no CPI release during the shutdown).

**The forecasts we'd trade on** (Part 2, `modeling_report.md` section 9, `p3_cpi_*`). Before testing trades, we ran the full Phase 3 bake-off for CPI and core CPI on day 5. FSBI doesn't help (best FSBI vs best non-FSBI candidate on the hold-out: DM p = 0.49 for CPI, 0.86 for core CPI; `p3_cpi_03`). CPI is barely forecastable on day 5 from anything: the best model beats the training mean by 10%, not significantly, and for core CPI nothing beats the mean.

### 2.1 Strategy 4: FSBI against Kalshi's CPI market

Kalshi lists CPI and core CPI contracts ("Will CPI MoM be above k%?"). Their strike ladder gives a market-implied mean, which is the benchmark a strategy has to beat. Settlement follows Kalshi's recorded result; our rule matches it on all 497 CPI and 444 core CPI settled contracts (`p4b_01`).

**A. Does FSBI on the 2nd predict Kalshi's miss?** Surprise = CPI print minus the Kalshi-implied mean on the trade date. Signals: FSBI sales MoM and transactions MoM (SA) for month t. Four tests (2 signals × 2 targets), Holm-adjusted (`p4b_02`):

| Target | Signal | n | Correlation | Holm p | Out-of-sample RMSE: FSBI vs "surprise = 0" |
|---|---|---|---|---|---|
| CPI | sales | 57 | +0.17 | 0.82 | 0.113 vs 0.101 |
| CPI | transactions | 57 | −0.05 | 1.00 | 0.110 vs 0.101 |
| Core CPI | sales | 49 | +0.04 | 1.00 | 0.115 vs 0.112 |
| Core CPI | transactions | 49 | +0.02 | 1.00 | 0.114 vs 0.112 |

Adding FSBI makes the out-of-sample forecast of the miss worse in all four cases. Kalshi's price on the 2nd already reflects what FSBI knows.

**B. Does the market drift toward FSBI before the release?** If traders slowly absorbed FSBI, the Kalshi-implied mean would move in FSBI's direction between the 2nd and the release. It doesn't: correlations −0.18 to +0.09, all Holm p ≥ 0.79 (`p4b_03`).

**C. Contract strategy** (day 5, Strategy 1's engine and rules unchanged, 23 releases Aug 2024 to Aug 2026; `p4b_06`, trades in `p4b_05`):

| Target | Arm | Our RMSE | Kalshi RMSE | DM p | Return | Win rate | P(loss) | Verdict |
|---|---|---|---|---|---|---|---|---|
| CPI | main (Lasso) | 0.240 | 0.093 | 0.031 | −10.1% | 9% | 98% | no edge (2/4) |
| CPI | FSBI | 0.244 | 0.093 | 0.035 | −10.1% | 9% | 98% | no edge (2/4) |
| CPI | training mean | 0.246 | 0.093 | 0.039 | −12.3% | 9% | 99% | benchmark |
| Core CPI | main (Lasso) | 0.101 | 0.083 | 0.149 | +6.3% | 41% | 39% | no edge (3/4) |
| Core CPI | FSBI | 0.102 | 0.083 | 0.127 | +5.9% | 37% | 35% | no edge (3/4) |
| Core CPI | training mean | 0.100 | 0.083 | 0.165 | +5.7% | 42% | 41% | benchmark |

- **CPI:** Kalshi's forecast is significantly more accurate than every arm (DM p ≤ 0.04), and every arm loses. The main and FSBI arms make identical trades.
- **Core CPI:** the gain is not skill. The training mean, which knows nothing, earns about the same (+5.7%), P(loss) is 35 to 41%, and Kalshi is still the more accurate forecast.
- **Skill dial** (`p4b_07`): for CPI, the strategy turns profitable only once our error is cut roughly in half (λ = 0.5, RMSE 0.12: +8.9%). An oracle earns about +55% on CPI and +57% on core CPI (`p4b_08`; upper bound only, not a result).

### 2.2 Strategy 5: FSBI sector signal against matching ETFs

Pairs fixed before testing (spec 12.4): FSBI retail → XRT − SPY, FSBI total sales → XLY − XLP, FSBI construction → XHB − SPY (ITB − SPY as robustness). Signal: the sector's FSBI sales MoM minus its own trailing 12-month mean. Long the first leg if positive, short it if negative; hold from the 2nd to the day before CPI. Headline window: target months Jul 2022 to Aug 2026, 49 trades (`p4c_02`, trades in `p4c_01`):

| Pair | Return | Always long | Sharpe | Max DD | Random-timing percentile | Holm p | Verdict |
|---|---|---|---|---|---|---|---|
| retail: XRT − SPY | −8.8% | −10.7% | −0.45 | 12.9% | 33 | 0.87 | no edge (2/5) |
| total: XLY − XLP | +5.1% | +9.0% | 0.24 | 10.8% | 86 | 0.42 | no edge (2/5) |
| construction: XHB − SPY | −5.2% | +3.3% | −0.21 | 9.9% | 56 | 0.87 | no edge (1/5) |

No pair passes, and the robustness windows (Aug 2024 to Jul 2026, full sample) and ITB − SPY don't change that: none meets more than 3 of 5 criteria. The one positive pair (XLY − XLP) earns less than holding the pair every month.

### 2.3 Implied price test (not run)

FSBI's real index is deflated with CPI, so its implied price index could in principle be an early read on CPI if Fiserv publishes the real index on the 1st using its own estimate of that month's CPI. **Pending Fiserv's answer** (asked Oct 13). Even if it runs, our stored real index is today's revised version, so without as-published vintages the result would be illustrative only (spec 12.4).

## 3. After-CPI set (Strategies 1 to 3)

These are the original Phase 4 strategies; they trade after CPI is published (day 19, when CPI and PPI for the month are public). **Re-run Oct 14 with the fixed models** (spec 12.5): the main arm is Lasso on history plus public data for day-19 PCE spending and PCEPI, and the training mean otherwise, so for core PCE the main arm *is* the training mean. Rules and criteria are unchanged. Phase 3's selection rule (the Oct 9 run, in git history) is shown as a robustness row.

**Note on the FSBI arm.** The fixed rule changes only the main arm. The FSBI arm is still the best FSBI model picked by Phase 3's selection rule (Gradient Boosting with the pandemic dummy for day-19 core PCE and PCE spending), as spec section 3 defined it. So in this set, main vs FSBI compares a fixed Lasso with a selected tree model, not "the same model with and without FSBI". The before-CPI set doesn't have this problem (its FSBI arm is the main Lasso plus the FSBI core). The team may want to align the two before the final report; it was not changed here because the arms were fixed before the run.

### 3.1 Strategy 1: binary contracts (Kalshi `KXPCECORE`)

Each contract asks: "Will core PCE MoM, as first reported to one decimal, be above k%?" Our forecast becomes a probability. On the trade date we buy the most mispriced side at the real ask or bid, if the edge is worth at least 2¢ after fees, and we're paid on Kalshi's recorded settlement.

**Kalshi's forecast beats ours** (21 target months, Nov 2024 to Jul 2026; `arm_rmse` and `market_rmse` in p4_02):

| Forecast | Day 19 RMSE (pp) | Day 5 RMSE (pp) |
|---|---|---|
| Kalshi-implied (strike-ladder mean) | **0.056** | 0.088 |
| Training mean (= our main arm under the fixed rule) | 0.094 | 0.094 |
| Phase 3's final model (robustness) | 0.102 | 0.127 |

On day 19, Kalshi is significantly better than the mean, our main arm (DM p = 0.020, column `dm_p_vs_market`), and than Phase 3's final model (p = 0.008). By day 19, CPI and PPI for the month are public, and traders translate them into PCE; our models don't use PPI. On day 5 the gap is not significant (p = 0.21).

**Trading results** (day 19, $10k start; p4_02, trades in p4_01):

| Arm | Return | Win rate | P(loss), bootstrap | Verdict |
|---|---|---|---|---|
| main (fixed rule: training mean) | +1.2% | 33% | 52% | no edge (2/4) |
| FSBI model | +2.0% | 42% | 49% | no edge (3/4) |
| training mean | +1.2% | 33% | 52% | benchmark |
| *Phase 3's final model (robustness)* | −0.5% | 40% | 61% | no edge |

On day 5, every arm loses (main and mean −11.3%, FSBI −2.3%).

- **Skill dial** (p4_03, main arm): on day 19 the strategy only pays once our RMSE drops to about 0.025, a quarter of today's error and under half of Kalshi's. Even perfect knowledge earns about +29%, because real spreads and thin markets limit it.
- **Settlement check:** our rule matches Kalshi on 105 of 107 settled contracts. Both exceptions are Nov 2024 (spec section 4). Trades are paid on Kalshi's result (column `settled_by` in p4_01). Paying on our rule instead makes every arm negative, so the conclusion holds either way.

**Stand-in markets** (p4_02, p4_04). Kalshi only lists core PCE, so PCEPI and PCE spending were tested against a stand-in market that prices contracts from a Lasso on history plus public data. Under the fixed rule, one row in p4_02 meets the four criteria against it (three did with Phase 3's rule), and we don't read it as an edge:
- **Day-5 PCE spending, FSBI model:** +7.8% (P(loss) 14%). The stand-in is a weak market here (RMSE 0.283, worse than the training mean's 0.238), and the main arm, which is the training mean, makes +4.8% against it. A real market wouldn't be that badly informed.
- For day-19 PCEPI and PCE spending, the main arm *is* the stand-in model, so it makes no trades. With Phase 3's rule, day-19 PCEPI made +4.4% against a near-copy of itself (RMSE 0.080 for both, DM p = 0.90).

The Cleveland Fed nowcast would allow a real-market test for PCEPI.

### 3.2 Strategy 2: ETF trades on PCE release days

Before building this, we checked its premise (`p4_08`, `p4_09`). Release dates come from Kalshi's market close times, a few minutes before the 8:30 ET release.

- **PCE release days are quieter than other days:** moves are 72% to 97% of normal size. CPI and PPI have already revealed most of the information.
- **The true surprise doesn't move ETFs.** The true surprise is the actual print minus Kalshi's expectation the day before; its typical size is 0.04 pp. Its rank correlation with release-day returns is between −0.16 and +0.15 for every asset (p ≥ 0.49).
- **Our signal points the wrong way** relative to the true surprise (ρ = −0.34, p = 0.13).
- Only one of the 12 asset correlations reaches p < 0.05: our signal against XRT (ρ = 0.44, p = 0.049). That is about what chance gives across 12 tests, and it goes against the true surprise, so it isn't a forecasting effect.

With no relationship even for a perfect forecast, there is nothing for a forecast to trade, so the strategy was not built further.

### 3.3 Strategy 3: monthly sector tilt

On day 19 of each month, go long XLY and short XLP if forecast PCE spending is above its training mean, and the reverse otherwise. XRT − XLP is a variant. The position is held a month, vol-targeted to 10%, with stops. The rules and the five pass criteria were fixed before the full build (spec section 5).

**Headline window**, signals for Aug 2024 to Jul 2026 (24 rebalances; p4_06, monthly detail in p4_07, chart `figures/p4_03_sector_equity.png`):

| Arm | XLY − XLP | Sharpe | Max DD | Random timing pctile | XRT − XLP | Verdict |
|---|---|---|---|---|---|---|
| main (fixed rule: Lasso, history + public) | +9.0% | 0.46 | 11.2% | 74 | +15.5% | 3/5 / 4/5 |
| FSBI model (Gradient Boosting, selected) | +32.0% | 1.37 | 6.7% | 98 | +35.3% | **passes 5/5** |
| *Phase 3's final model, Random Forest (robustness)* | +22.9% | 1.03 | 10.5% | 93 | +18.6% | 4/5 |
| trades on *actual* spending | −3.1% | | | | +5.0% | reference |
| always long (benchmark) | +2.9% | | 12.7% | | −2.5% | benchmark |
| SPY buy-and-hold (context) | +39.0% | | | | +39.0% | context |

**Why we don't treat this as an edge:**
1. **The gap is about tree models, not FSBI.** The FSBI arm (Gradient Boosting) and Phase 3's Random Forest without FSBI take the same side in 23 of 24 months; their whole gap comes from Mar 2026. Against the fixed Lasso the FSBI arm differs in 6 of 24 months (Oct 14 `p4_07`), but that compares a Lasso with a tree model, not with and without FSBI (see the note at the start of section 3).
2. **Knowing actual spending doesn't make money.** Trading on the true spending number earns −3.1% (XLY − XLP). So whatever drives the returns isn't PCE spending, and our forecasts' gains aren't coming from forecasting PCE.
3. **The earlier window is flat** (rows `robustness` in p4_06). In Jul 2023 to Jun 2024, every arm, including actual spending, took the same side every month and returned −0.9% (XLY − XLP) and −0.2% (XRT − XLP).
4. **Six tests were run** (3 arms × 2 pairs, and the pairs are highly correlated). With a multiple-testing adjustment the bar would be about the 99th percentile, which no arm reaches.

The stops rarely fired (0 to 2 times per arm, column `stops_hit`), and results are almost the same with them off (`total_return_no_stops_pct`).

**Reading:** a period-specific pattern that the rules picked up by chance. It's worth paper-trading on new months, not presenting as a strategy.

### 3.4 Strategy 2b: CPI release-day check

Spec 12.5 adds Strategy 2's feasibility check for CPI (`src/release_check_cpi.py`; details fixed Oct 14 before the run). True surprise = CPI print (first release, rounded as Kalshi settles) minus the Kalshi-implied mean at the close the day before the release, for 36 releases (target months Jul 2023 to Aug 2026). A trade is built only if a rank correlation with release-day returns survives a Holm adjustment across 5 assets at 0.10. CPI MoM is judged; core CPI is robustness (`p4d_02`, releases in `p4d_01`, summary `reports/p4d_results_summary.md`).

| Asset | Release-day move vs normal day | Rank corr. with true surprise | p | Holm p |
|---|---|---|---|---|
| IEF | 1.37× | −0.38 | 0.021 | 0.107 |
| XRT | 1.17× | −0.31 | 0.065 | 0.260 |
| SPY | 1.13× | −0.26 | 0.128 | 0.385 |
| TLT | 1.32× | −0.26 | 0.129 | 0.385 |
| XLY − XLP | 1.24× | −0.20 | 0.232 | 0.385 |

- **Verdict under the pre-set rule: nothing to trade.** No Holm-adjusted p is below 0.10.
- **But CPI is not like PCE.** CPI release days are 13% to 37% more volatile than normal days (PCE days are quieter), and all five correlations have the sign economics predicts: a higher-than-expected print hurts bonds and equities. IEF misses the bar narrowly (Holm p 0.107), and core CPI gives the same picture (IEF −0.38, Holm p 0.116).
- **Even a perfect surprise forecast would be needed.** The test uses the *true* surprise. Our day-5 signal doesn't predict it (rank correlation −0.02, p = 0.89), and Kalshi's forecast is about 2.6 times as accurate as ours (section 2.1). So a release-day trade would need a forecast better than Kalshi's the day before, which we don't have.
- **Reading:** a real, economically sensible release-day reaction, worth re-testing on fresh releases in Phase 5, but not a strategy we can build on our forecasts.

## 4. Answers to the brief

- **Is FSBI's early release worth trading before CPI?** Not on this evidence. Kalshi's CPI price on the 2nd already contains what FSBI knows (Strategy 4A and 4B), contract strategies lose to Kalshi or match the no-skill arm (4C), and FSBI's sector signals don't beat random timing on matching ETFs (Strategy 5).
- **Can FSBI-based forecasts be traded profitably after CPI?** No. FSBI adds nothing in trading, just as it added nothing in forecasting (Strategies 1 and 3).
- **Can any of our forecasts be traded?** Against a real prediction market, no: Kalshi is better informed on the trade date for core PCE, CPI and core CPI. Around PCE releases there is nothing to trade; around CPI releases bonds do react to the surprise, nearly significantly, but trading it would need a better forecast than Kalshi's.
- **How much would a better forecast help?** A lot, but only at accuracy beyond the market's. The skill dials (`p4_03` for PCE, `p4b_07` for CPI) give the curves for Phase 5.

## 5. Limitations

- Small samples: 21 Kalshi core PCE releases, 23 Kalshi CPI releases, 24 Strategy 3 months and 49 Strategy 5 trades. P(loss) near 50% means the sign of P&L is a coin flip.
- Kalshi lists only core PCE among the PCE measures. PCEPI and PCE spending were tested against stand-in markets only.
- Our models' uncertainty is estimated from past errors and is sometimes overconfident. In Feb 2025, for example, the model gave 99.7% to "≤0.3%" for core PCE, and the print was 0.37% (`p4_01`).
- The Kalshi fee formula is an assumption to confirm. ForecastEx prices were not available.
- Settlement: two Nov 2024 Kalshi core PCE results disagree with the first-release value. Trades are paid on Kalshi's result.
- The fixed-model choice for PCE was made after seeing Phase 3's hold-out (disclosed in spec 12.1); for CPI it was fixed before any CPI result.
- FSBI history was restated in Dec 2025, so backtests use cleaner FSBI data than a trader would have had in real time. This biases results toward FSBI, which makes the negative result conservative.
- In the after-CPI set the FSBI arm is still chosen by Phase 3's selection rule, while the main arm is fixed (section 3). The before-CPI set compares like with like.
- The CPI release-day check rests on 36 releases; with a lowest Holm-adjusted p of 0.107, a few more releases could tip it either way.

## 6. Handoff to Phase 5 (performance evaluation and sensitivity)

- **Metrics already computed:** ROI, Sharpe, Sortino (Strategy 3), max drawdown, volatility, win rate, fees and bootstrap intervals (`p4_02`, `p4_06`, `p4b_06`, `p4c_02`).
- **Sensitivity to forecast accuracy:** `p4_03_skill_dial.csv` (PCE) and `p4b_07_skill_dial.csv` (CPI).
- **Optimistic vs pessimistic scenarios:** the skill dials (λ < 1 or > 1) and price noise (`p4_04`).
- **Suggestions:**
  - paper-trade Strategies 1, 3 and 4C on releases from Aug 2026 onward, which are fresh data
  - add PPI-based features if the team wants to close the gap with Kalshi
  - add the nowcast as a market for PCEPI
  - if Fiserv provides FSBI history back to 2006, re-run the bonus phase's services-sector test first (`reports/bonus_report.md`), since it is the only lead that pointed the right way
