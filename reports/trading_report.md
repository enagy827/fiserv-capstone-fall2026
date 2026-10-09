# Phase 4: trading strategy design and simulation

Fiserv capstone, Georgia Tech QCF. Draft, Oct 9, 2026. Produced by `python src/run_phase4.py --kalshi ...` (Strategy 1), `python src/release_check.py` (Strategy 2) and `python src/sector_tilt.py` (Strategy 3), then checked with `python src/validate_phase4.py` (21 of 21 checks pass); exact commands are in the README. Every number below names the table in `reports/tables/` it comes from; `reports/p4_results_summary.md` is the auto-generated version of the Strategy 1 tables. Market data is the Oct 8, 2026 pull (`data/market/2026-10-08/`, on the team Drive).

Fiserv's outline for Phase 4: design trading strategies on forecast PCE, implement trading logic and risk management, simulate trades on a ForecastEx-style framework, and run Monte Carlo simulations. The deliverable is a trading simulation framework and preliminary performance results. The rules and pass/fail criteria were fixed before results in `docs/phase4_spec.md`.

Draft status: the two Phase 3 team decisions (the model-choice rule and the primary target) are still open, so these results are **preliminary**.

## The short version

Phase 3 found that FSBI does not improve the PCE forecast. So Phase 4 asks whether **any** of our PCE forecasts can be traded profitably once we compete with what the market already knows on the trade date. We built three strategies.

| Strategy | Market | Result |
|---|---|---|
| 1. ForecastEx-style binary contracts on the PCE print | **Real Kalshi core PCE prices**, 21 releases | **No edge.** Kalshi's own forecast is about twice as accurate as ours (p4_02). |
| 2. ETFs on PCE release days | TLT, IEF, SHY, SPY, XRT, XLY − XLP | **Nothing to trade.** ETFs don't move with the true PCE surprise (p4_09). |
| 3. Monthly XLY/XRT vs XLP tilt on forecast spending | ETFs, 24 months | **Positive returns, but not credibly from forecasting.** It fails the robustness checks (p4_06). |

For goal 1, the Phase 3 answer carries through to trading: against Kalshi and in the sector tilt, the FSBI model is either no better than the non-FSBI model or differs from it in a single month. For goal 2: no tradeable edge, with or without FSBI.

## 1. The framework

- **Code:**
  - `src/trading.py` (contract engine, sizing, settlement, Monte Carlo)
  - `src/run_phase4.py` (Strategy 1)
  - `src/sector_tilt.py` (Strategy 3)
  - `src/release_check.py` (Strategy 2)
  - `src/market_data.py` (Kalshi, ETF and nowcast pulls and loaders)
- **Checks:** `src/validate_phase4.py` runs **21 checks, all passing**. They cover:
  - no look-ahead, via scramble tests that also catch a deliberate leak
  - every arm scored on the same events
  - P&L reconciling to contracts, prices and fees
  - Kelly and leverage caps, and the edge threshold
  - settlement and rounding math
  - total return reconciling to monthly returns
  - position size ignoring prices after entry
- **Signals:** the walk-forward forecasts in `p3_predictions.csv` (first release). Three arms per strategy:
  - the Phase 3 final model
  - the best FSBI model
  - a no-skill benchmark (the training mean, or always-long for Strategy 3)
- **Risk management:**
  - Strategy 1: quarter-Kelly sizing capped at 5% of equity and 500 contracts, and sizes halve after a 20% drawdown. No stop-loss, since contracts are held to settlement and the most you can lose is the premium.
  - Strategy 3: 10% vol targeting, leverage capped at 2, a 5% stop-loss and a 7% trailing stop.
  - Costs: Kalshi-style fees for contracts, 5 bps per leg for ETFs.
- **Monte Carlo:**
  - block bootstrap of returns, giving P(loss) and percentiles
  - random-timing shuffles, for Strategy 3
  - a forecast "skill dial", showing P&L as forecast error shrinks
  - noise added to market prices, for the stand-in markets

## 2. Strategy 1: binary contracts (Kalshi `KXPCECORE`)

Each contract asks: "Will core PCE MoM, as first reported to one decimal, be above k%?" Our forecast becomes a probability. On the trade date we buy the most mispriced side at the real ask or bid, if the edge is worth at least 2¢ after fees, and we're paid on Kalshi's recorded settlement.

**Kalshi's forecast beats ours** (21 target months, Nov 2024 to Jul 2026; `arm_rmse` and `market_rmse` in p4_02):

| Forecast | Day 19 RMSE (pp) | Day 5 RMSE (pp) |
|---|---|---|
| Kalshi-implied (strike-ladder mean) | **0.056** | 0.088 |
| Our final model | 0.102 | 0.127 |
| Training mean | 0.094 | 0.094 |

On day 19, Kalshi is significantly better than our model (DM p = 0.008, column `dm_p_vs_market`) and than the mean (p = 0.020). By day 19, CPI and PPI for the month are public, and traders translate them into PCE; our models don't use PPI. On day 5 the gap is not significant (p = 0.21).

**Trading results** (day 19, $10k start; p4_02, trades in p4_01):

| Arm | Return | Win rate | P(loss), bootstrap | Verdict |
|---|---|---|---|---|
| final model | −0.5% | 40% | 61% | no edge |
| FSBI model | +2.0% | 42% | 49% | no edge |
| training mean | +1.2% | 33% | 52% | benchmark |

On day 5, every arm loses (−2.3% to −11.3%).

- **Skill dial** (p4_03): the strategy only pays once our RMSE drops to about 0.025, a quarter of today's error and half of Kalshi's. Even perfect knowledge earns about +29%, because real spreads and thin markets limit it.
- **Settlement check:** our rule matches Kalshi on 105 of 107 settled contracts. Both exceptions are Nov 2024 (spec section 4). Trades are paid on Kalshi's result (column `settled_by` in p4_01). Paying on our rule instead makes every arm negative, so the conclusion holds either way.

**Stand-in markets** (p4_02, p4_04). Kalshi only lists core PCE, so PCEPI and PCE spending were tested against a stand-in market that prices contracts from a Lasso on history plus public data. Three rows in p4_02 meet the four criteria against it, and we don't read any of them as an edge:
- **Day-19 PCEPI, final model:** +4.4% (15 trades, P(loss) 8%). Our model and the stand-in are equally accurate (RMSE 0.080 for both, DM p = 0.90), so this is one model trading against a near-copy of itself. P(loss) rises to 26% with ±2¢ of noise on the prices.
- **Day-5 PCE spending, final and FSBI models:** +6.5% and +7.8%. Here the stand-in is a weak market (RMSE 0.283, worse than the training mean's 0.238), and even the training mean makes +4.8% against it. A real market wouldn't be that badly informed.

The Cleveland Fed nowcast would allow a real-market test for PCEPI.

## 3. Strategy 2: ETF trades on PCE release days

Before building this, we checked its premise (`p4_08`, `p4_09`). Release dates come from Kalshi's market close times, a few minutes before the 8:30 ET release.

- **PCE release days are quieter than other days:** moves are 72% to 97% of normal size. CPI and PPI have already revealed most of the information.
- **The true surprise doesn't move ETFs.** The true surprise is the actual print minus Kalshi's expectation the day before; its typical size is 0.04 pp. Its rank correlation with release-day returns is between −0.16 and +0.15 for every asset (p ≥ 0.49).
- **Our signal points the wrong way** relative to the true surprise (ρ = −0.34, p = 0.13).
- Only one of the 12 asset correlations reaches p < 0.05: our signal against XRT (ρ = 0.44, p = 0.049). That is about what chance gives across 12 tests, and it goes against the true surprise, so it isn't a forecasting effect.

With no relationship even for a perfect forecast, there is nothing for a forecast to trade, so the strategy was not built further.

## 4. Strategy 3: monthly sector tilt

On day 19 of each month, go long XLY and short XLP if forecast PCE spending is above its training mean, and the reverse otherwise. XRT − XLP is a variant. The position is held a month, vol-targeted to 10%, with stops. The rules and the five pass criteria were fixed before the full build (spec section 5).

**Headline window**, signals for Aug 2024 to Jul 2026 (24 rebalances; p4_06, monthly detail in p4_07, chart `figures/p4_03_sector_equity.png`):

| Arm | XLY − XLP | Sharpe | Max DD | Random timing pctile | XRT − XLP | Verdict |
|---|---|---|---|---|---|---|
| final model | +22.9% | 1.03 | 10.5% | 93 | +18.6% | 4/5 criteria |
| FSBI model | +32.0% | 1.37 | 6.7% | 98 | +35.3% | **passes 5/5** |
| Lasso, history + public | +9.0% | 0.46 | 11.2% | 74 | +15.5% | 3/5 / 4/5 |
| trades on *actual* spending | −3.1% | | | | +5.0% | reference |
| always long (benchmark) | +2.9% | | 12.7% | | −2.5% | benchmark |
| SPY buy-and-hold (context) | +39.0% | | | | +39.0% | context |

**Why we don't treat this as an edge:**
1. **The FSBI arm and the final model take the same side in 23 of 24 months** (column `side` in p4_07). Their whole gap comes from Mar 2026. The FSBI "pass" is one month's coin flip, not FSBI.
2. **Knowing actual spending doesn't make money.** Trading on the true spending number earns −3.1% (XLY − XLP). So whatever drives the returns isn't PCE spending, and our forecasts' gains aren't coming from forecasting PCE.
3. **The earlier window is flat** (rows `robustness` in p4_06). In Jul 2023 to Jun 2024, every arm, including actual spending, took the same side every month and returned −0.9% (XLY − XLP) and −0.2% (XRT − XLP).
4. **Six tests were run** (3 arms × 2 pairs, and the pairs are highly correlated). With a multiple-testing adjustment the bar would be about the 99th percentile, which no arm reaches.

The stops rarely fired (0 to 2 times per arm, column `stops_hit`), and results are almost the same with them off (`total_return_no_stops_pct`).

**Reading:** a period-specific pattern that the rules picked up by chance. It's worth paper-trading on new months, not presenting as a strategy.

## 5. Answers to the brief

- **Can FSBI-based PCE forecasts be traded profitably?** Not on this evidence. FSBI adds nothing in trading, just as it added nothing in forecasting.
- **Can any of our PCE forecasts be traded?** Against a real prediction market, no: the market is better informed on the trade date. Around releases, there is nothing to trade.
- **How much would a better forecast help?** A lot, but only at accuracy beyond the market's. The skill dial gives the curve for Phase 5.

## 6. Limitations

- Small samples: 21 Kalshi releases and 24 Strategy 3 months. P(loss) near 50% means the sign of P&L is a coin flip.
- Kalshi lists only core PCE. PCEPI and PCE spending were tested against stand-in markets only.
- Our models' uncertainty is estimated from past errors and is sometimes overconfident. In Feb 2025, for example, the model gave 99.7% to "≤0.3%", and the print was 0.37% (p4_01).
- The Kalshi fee formula is an assumption to confirm. ForecastEx prices were not available.
- Settlement: two Nov 2024 Kalshi results disagree with the first-release value. Trades are paid on Kalshi's result.
- The two Phase 3 decisions are open. With the "fixed Lasso" rule, the day-19 PCEPI and PCE spending main arm equals the stand-in market and makes no trades.

## 7. Handoff to Phase 5 (performance evaluation and sensitivity)

- **Metrics already computed:** ROI, Sharpe, Sortino (Strategy 3), max drawdown, volatility, win rate, fees and bootstrap intervals (`p4_02`, `p4_06`).
- **Sensitivity to forecast accuracy:** `p4_03_skill_dial.csv`.
- **Optimistic vs pessimistic scenarios:** the skill dial (λ < 1 or > 1) and price noise (`p4_04`).
- **Suggestions:**
  - paper-trade Strategies 1 and 3 on releases from Aug 2026 onward, which are fresh data
  - add PPI-based features if the team wants to close the gap with Kalshi
  - add the nowcast as a market for PCEPI
