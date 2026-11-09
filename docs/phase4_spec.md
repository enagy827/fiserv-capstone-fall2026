# Phase 4 spec: trading strategy design and simulation

Oct 8, 2026. Sections 1 to 3 and 6 to 10 were written before any trading result was seen. The Kalshi data rules (section 4) and the exact Strategy 3 rules (section 5) were added the same day, after inspecting the data and before running those backtests; section 5 says what had been seen by then. Items marked **(team)** need a decision; items marked **(assumption)** need checking. Results: `reports/trading_report.md`.

Phase 4 deliverable (Fiserv outline): a trading simulation framework and preliminary performance results. Phase 5 does the full performance and sensitivity analysis.

## 1. The question Phase 4 answers

Phase 3 found that FSBI does not improve a PCE forecast (`p3_03`, DM p 0.22 to 0.73). So Phase 4 asks: **does any of our PCE forecasts have a tradeable edge over what the market already knows on the trade date?** FSBI stays in as one comparison arm, so goal 1 carries through to P&L.

A forecast that beats the training mean is not an edge. On day 19, CPI and retail sales are public, and the market prices them. An edge only counts against an *informed* market.

## 2. Signals (input: `reports/tables/p3_predictions.csv`, first-release vintage)

| Arm | Model | Role |
|---|---|---|
| main | final model per target and date | the strategy |
| FSBI | best FSBI model picked on Jul 2023 to Jun 2024 (`p3_03`) | goal 1 in P&L terms |
| mean | walk-forward training mean | no-skill benchmark |
| oracle | the actual value | upper bound only; never in the headline table |

**Model-choice rule (decided Oct 13, see section 12.1).** The main arm uses the fixed rule (`--rule fixed`): Lasso on history plus public data for day-19 PCE spending and PCEPI, and the training mean otherwise. Phase 3's rule (`p3_04`) is kept as a robustness row.

**Forecast uncertainty.** Each forecast becomes a predictive distribution: a Student-t centred on the forecast. Its scale is the root mean squared error of that model's own past walk-forward errors, and its degrees of freedom are (number of errors − 1).
- Only errors for months published before the trade date are used.
- Without the release calendar, the rule is months up to t − 2. This is conservative: the 2025 shutdown delayed some BEA releases.
- At least 12 errors are needed before trading.

## 3. Strategy 1: ForecastEx-style binary contracts

The contract asks: "Will the first-release MoM value, as reported (rounded to 0.1 pp), be above k%?" YES pays $1.

- **Trade date:** day 19 or day 5 of the month after the target month, using that date's forecast.
- **Settlement:** the first-release value, rounded to 0.1 (assumption). Our `y` is computed from index levels; BEA's rounded percent can differ at a boundary. Check against BEA tables and Kalshi rules.
- **Strikes:** 0.1 pp grid for PCEPI and core PCEPI, 0.2 pp for PCE spending. Only strikes the market prices between 5¢ and 95¢ are traded, since those are the liquid ones.
- **Prices:** a bid/ask spread of ±1¢ around the market's fair price.
- **Fee (assumption):** Kalshi-style taker fee, 0.07 × contracts × P × (1 − P), rounded up to the cent. Check the current Kalshi and ForecastEx fee schedules.
- **Entry rule:** compute edge = model probability − ask (YES) or bid − model probability (NO), net of fees. Take the single best strike per event if its edge is at least 2¢. That's one position per event.
- **Sizing:**
  - quarter-Kelly
  - capped at 5% of equity per event
  - capped at 500 contracts per event (liquidity)
  - starting bankroll $10,000
- **Risk rule:** if equity falls 20% below its peak, halve all sizes until a new peak.
- **Stop-loss:** not used. Positions are held to settlement and the maximum loss is the premium paid. Stop-losses and trailing stops apply to Strategy 3.

## 4. The market side

| Market proxy | What it knows | Status |
|---|---|---|
| **Kalshi prices** (core PCE, `KXPCECORE`) | real prices | **pulled Oct 8** (151 contracts, 7,078 daily quotes; 21 trade months, Nov 2024 to Jul 2026) |
| **Cleveland Fed nowcast as of the trade date** | real public nowcast | needs the team's export (schema in `market_data.py`) |
| **Public-data market:** Lasso on history + public data, from `p3_predictions` | everything public on the trade date, priced with its own past errors | available now. Stand-in for an informed market |
| **Uninformed market:** training mean | nothing | available now. **Strawman: P&L against it is not evidence of edge** |

The headline result is the main arm against the best informed market available: Kalshi, then the nowcast, then the public-data market.

**Kalshi data rules.** These were set on Oct 8 after inspecting the data and before running the backtest.
- **Settlement.** Kalshi's rules settle on the single-decimal MoM value, strictly above the strike, which confirms section 3. Our rule matches Kalshi's recorded result on 105 of 107 settled contracts. The two exceptions are both in Nov 2024: our first release is 0.115, but Kalshi settled "above 0.1" and "above 0.2" as YES. Trades are paid on **Kalshi's recorded result** where one exists, because that is what a trader received; the trade log's `settled_by` column records which rule applied.
- **Quotes.** The real bid and ask are used: the latest daily quote on or before the trade date, and no older than 5 days. No month in the window was dropped by this rule.
- **Strikes** are read from the ticker. Kalshi's `floor_strike` field is blank for Dec 2024 and wrong for one 2022 contract.
- **Market forecast.** The market-implied forecast is the expected value of the strike ladder's mid prices (`implied_mean`). Its RMSE is reported as `market_rmse`.

## 5. Strategies 2 and 3

- **Strategy 2, release-day ETF trades.**
  - Signal: our forecast minus the market/nowcast forecast.
  - Instruments: IEF/TLT for price prints, XLY − XLP for spending.
  - Hold from the close before the release to the close on release day. Costs 5 bps per leg.
  - Release dates come from `data/interim/release_calendar.csv`. In the end, the Kalshi market close times were used.
  - **Outcome (Oct 8): not built past a feasibility check** (`src/release_check.py`). The check found:
    - ETFs do not move with the true core PCE surprise on release days.
    - Release days are quieter than normal days.
    - Our signal does not predict the surprise.

    With nothing to trade, a full backtest would only measure noise.
- **Strategy 3, monthly sector tilt.**
  - Predicted PCE spending above its training mean → long XLY/XRT, short XLP. Hold to the next signal.
  - Risk controls: vol targeting, a stop-loss and a trailing stop.
  - **Exact rules (fixed Oct 8, before the full build).** A quick diagnostic of the sign rule had already been seen: about +42% over Aug 2024 to Jul 2026, beating random timing 90% of the time. The rules below were fixed after that and not tuned.
    - **Signal:** forecast of PCE spending MoM for month t, minus the walk-forward training mean. The trade date is day 19 of month t+1, or the next trading day.
    - **Position:** long XLY and short XLP if the signal is positive, the reverse if negative, dollar-neutral. XRT − XLP is a secondary variant. The position is held at the close of each trade date until the next one.
    - **Vol targeting:** 10% annualised on the spread, using the past 63 trading days up to the entry close. Leverage per leg is capped at 2.
    - **Stop-loss:** exit to cash for the rest of the month if the position loses 5% since entry. **Trailing stop:** exit if it falls 7% from its peak since entry.
    - **Costs:** 5 bps per leg on all turnover.
    - **Arms:** the final model, the FSBI model, the public-data Lasso, and the oracle (actual spending) as an upper bound only. **Benchmarks:** always long XLY − XLP at the same vol target, and SPY buy-and-hold.
    - **Windows:** headline target months Aug 2024 to Jul 2026 (24 rebalances). Robustness: Jul 2023 to Jun 2024.
    - **Monte Carlo:**
      - random timing: 5,000 shuffles of the long/short signs, keeping the same number of longs, the vol weights and the stops
      - a moving-block bootstrap (block 3) of monthly returns
      - the result with stops off
    - **Counts as an edge only if all five hold:**
      1. net return > 0
      2. beats always-long
      3. bootstrap P(loss) < 20%
      4. at least 10 rebalances
      5. random-timing percentile ≥ 95
- **Sector FSBI → sector assets (suggestion, from the Oct 2 Fiserv call).** Fix a short list before testing:
  - restaurants and grocery → staples / agricultural commodities
  - building materials → XHB/ITB

## 6. Monte Carlo

1. **Sampling uncertainty:** moving-block bootstrap (block 3) of per-event returns, giving the distribution of total return, Sharpe, max drawdown and P(loss).
2. **Forecast skill dial:** pred_λ = y + λ(pred − y) for λ from 0 (oracle) to 1.5, with the market held fixed. This gives P&L as a function of forecast RMSE: "how much more profit with a better prediction" (Fiserv brief). It feeds Phase 5.
3. **Market noise:** add N(0, τ) to market prices to test how much of the P&L depends on exact prices.

## 7. Windows

- **Headline: Jul 2024 onward**, about 25 events. Phase 3 chose models on Jul 2023 to Jun 2024.
- Jul 2023 onward is reported as well, labelled as overlapping the model choice.
- Events start once the 12-error minimum is met. Forecasts start Jul 2023 and errors lag two months, so **in practice the first event is Aug 2024**, giving 24 events through Jul 2026. The Jul 2023 onward window adds nothing at this setting.
- On day 5, Lasso keeps no columns for PCEPI or core PCEPI, so the public-data proxy equals the training mean there. The runner drops it for those two, and only the strawman market remains.

## 8. Pass/fail criteria (fixed before results)

A strategy **counts as having an edge** only if all of these hold on the headline window:

1. Net P&L after fees and spread is positive against the best informed market available.
2. It beats the same strategy run on the mean arm.
3. In the bootstrap, P(net P&L ≤ 0) < 20%.
4. At least 10 trades.

**Failure is a valid result.** If no arm passes, the deliverable says so plainly, as Team 3 did, and the skill dial shows how much better the forecast would need to be.

## 9. Rules carried over from CLAUDE.md

- No look-ahead. Every price, nowcast and error used for event t must be dated on or before the trade date.
- The oracle toggle is off by default.
- Every arm is scored on the same events.
- No P&L is called final until the two Phase 3 team decisions are made: the model-choice rule and the primary target. (Made Oct 13: section 12.1.)

## 10. Checks (`src/validate_phase4.py`, 21 pass)

- **Scramble test:** changing actual values for months ≥ t − 1 doesn't change any position for event t, and the same test catches a deliberately leaky scale.
- The oracle doesn't appear in the headline table.
- Every arm covers the same events.
- Each trade's P&L reconciles to contracts × (payoff − price) − fee, and the fee follows the formula.
- Sizes respect the Kelly fraction, the per-event cap and the contract cap.
- No trade happens below the edge threshold.
- The headline window starts Jul 2024.
- Trade forecasts equal the values in `p3_predictions.csv`.
- Settlement rounding and the probability formula agree with a simulation.
- The mean arm makes no trades against the mean-priced market.
- The bootstrap is reproducible with a fixed seed.
- Strategy 3: each side equals the sign of the walk-forward signal; weights stay within the leverage cap; total return equals the product of monthly returns; position size ignores prices after entry; entry dates follow the day-19 rule.
- Strategy 2: every release has a Kalshi expectation from before the release.

## 11. Data

Pulled Oct 8 into `data/market/2026-10-08/` (team Drive, not in git):
- Kalshi `KXPCECORE` market list and daily quotes (151 contracts, 7,078 quotes).
- ETF daily prices for 12 tickers, Jan 2019 to Oct 8, 2026, all from Yahoo.

Still needed:
- Cleveland Fed nowcast for PCE and core PCE MoM, **as of each trade date**. It has to be the value on the 19th (and the 5th), not the final nowcast.
- ForecastEx PCE contract history, if IBKR provides it (ask Fiserv).
- Whether Kalshi lists headline PCE or PCE spending markets. None turned up in this pull.

## 12. Phase 4 redo: two strategy sets (Oct 13, 2026)

Fiserv (Amit Panalkar, Oct 13) asked for two sets of strategies: one that uses FSBI in the days between its release (the 1st of the month) and the CPI/PPI/PCE releases, and one after CPI is published. This section was written on Oct 13, **before any CPI market data was pulled and before any of the strategies below was run.** What had been seen by then: Phases 2 to 4 and the bonus notebook (`reports/bonus_report.md`), including that FSBI *transactions* MoM correlated about −0.45 with Kalshi's core PCE miss (not pre-registered there). That is why transactions is one of the two pre-registered FSBI columns in 12.3.

### 12.1 Decisions (Emma, Oct 13; provisional until the team confirms)

- **Model-choice rule: fixed simple models.**
  - PCE (after-CPI set): `--rule fixed`, i.e. Lasso on history plus public data for day-19 PCE spending and PCEPI, the training mean otherwise. **Disclosed as chosen after seeing the Phase 3 hold-out** (`modeling_report.md`, section 4), where Phase 3's rule lost to the training mean in 4 of 6 cases.
  - CPI (before-CPI set): fixed now, before any CPI model is run. Main arm = Lasso on own lags 1 to 3 plus the day-5 public set (no CPI for month t). FSBI arm = the same Lasso plus the FSBI core (`fsbi_sales_mom_sa`, `fsbi_txn_mom_sa`, `fsbi_sales_yoy_nsa`). No-skill arm = the walk-forward training mean. No model search.
- **Targets.** Before-CPI set: CPI and core CPI MoM, first release. After-CPI set: core PCE MoM (contracts) and PCE spending MoM (sector tilt), as in sections 3 and 5.

### 12.2 Timing (before-CPI set)

- **Signal-only tests (12.3 A and B, 12.4):** trade date = first trading day on or after the 2nd of month t+1 (FSBI for month t is out on the 1st; the 2nd allows for the time of day, which is unconfirmed). Exit = the close on the trading day before the CPI release date in `data/interim/release_calendar.csv`.
- **Forecast-based contracts (12.3 C):** trade date = day 5 of month t+1 (or the next trading day), matching the day-5 feature table. Held to settlement.
- Kalshi quotes: latest daily quote on or before the trade date, at most 5 days old (as section 4).

### 12.3 Strategy 4 (Part 1): FSBI vs Kalshi's CPI market

Markets: Kalshi CPI and core CPI contracts (series names to confirm at the pull, expected `KXCPI` and `KXCPICORE`). Settlement on Kalshi's recorded result; if Kalshi settles on a measure other than SA MoM to one decimal, record it and use Kalshi's.

- **A. Does FSBI predict Kalshi's miss?** Surprise = CPI print (as Kalshi settles) − Kalshi-implied mean (`implied_mean`) at the close on the trade date. Signals: `fsbi_sales_mom_sa` and `fsbi_txn_mom_sa` for month t. Statistic: Pearson correlation with a permutation p-value (20,000 shuffles), plus an out-of-sample ridge forecast of the surprise (min 10 training months) against "surprise = 0". 2 signals × 2 targets = 4 tests, Holm-adjusted.
- **B. Does the market drift toward FSBI?** Change in the Kalshi-implied mean from the trade date to the close before the CPI release, against the same two FSBI columns. Same statistic and adjustment.
- **C. Contract strategy.** Strategy 1's engine (`trading.run_contracts`, section 3 rules unchanged: 2¢ edge after fees, quarter-Kelly, 5% / 500-contract caps, 20% drawdown rule) on Kalshi CPI and core CPI, trade date day 5. Arms from 12.1: main, FSBI, mean. Pass criteria: section 8, against Kalshi.
- **Pass for A or B:** Holm-adjusted p < 0.10 **and** the out-of-sample forecast beats "surprise = 0" **and** the same sign for CPI and core CPI.

### 12.4 Strategy 5 (Part 3): FSBI sectors vs matching ETFs before CPI

- **Pairs, fixed before testing** (from the ETFs in the Oct 8 pull):
  1. FSBI retail (44-45) → XRT − SPY
  2. FSBI total sales → XLY − XLP
  3. FSBI construction (23) → XHB − SPY (ITB − SPY as robustness)
  A food-services pair is added only if an ETF with prices from 2019 is pulled before the test is run; otherwise it is left out and noted.
- **Signal:** the sector's FSBI sales MoM (SA) for month t minus its own trailing 12-month mean (past months only). Positive → long the first leg, short the second; negative → the reverse. Dollar-neutral, no leverage, no stops (holding period about 1 to 2 weeks). Costs 5 bps per leg.
- **Hold:** entry at the close on the trade date (12.2), exit at the close on the trading day before the CPI release.
- **Filled in Oct 13, before the run (the points above left them open):** each leg is 50% of equity, so gross exposure is 100%. Costs are charged on entry and exit of both legs. **Headline window:** target months Jul 2022 (the first after the pandemic window) to the last month with a CPI release date in the calendar. **Robustness:** Aug 2024 to Jul 2026 (Strategy 3's headline window), and the full sample from the first month with 12 months of FSBI history. Months with no CPI release (Oct 2025) are skipped. "Always long" means always long the first leg.
- **Monte Carlo and criteria:** as Strategy 3 (section 5): random timing (5,000 shuffles), moving-block bootstrap, and the five criteria (net return > 0, beats always-long, bootstrap P(loss) < 20%, ≥ 10 trades, random-timing percentile ≥ 95), with the random-timing p-values Holm-adjusted across the 3 pairs.
- **Implied price test (only if Fiserv confirms the real index for month t is published on the 1st using an estimate of month t's CPI):** signal = FSBI implied price MoM (nominal / real) minus the Kalshi-implied CPI on the trade date; traded with the 12.3 C engine. Our stored real index is today's revised version, so **without as-published vintages the result is illustrative only and is not judged pass/fail.**

### 12.5 After-CPI set (Part 4)

- Strategies 1 and 3 re-run with `--rule fixed`, rules and criteria unchanged; Phase 3's rule shown as a robustness row. The "preliminary" label is dropped once the team confirms 12.1.
- **CPI release-day check** (as Strategy 2 in section 5, for CPI): true surprise = CPI print − Kalshi-implied mean at the close the day before release; release-day returns of SPY, TLT, IEF, XRT and XLY − XLP. Feasibility only: a trade is built only if a rank correlation is significant after a Holm adjustment across the assets.
  - **Filled in Oct 14, before the run (the points above left them open):** CPI MoM is the judged test; core CPI is reported as robustness and not judged. CPI print = first release as in `p4b_04` (in git), rounded to one decimal as Kalshi settles (same rule as 12.3 A). Window: every target month from Jul 2023 with a print and a Kalshi quote at most 5 days old on the day before the release. Release date = earliest close time of that month's Kalshi contracts. Release-day return = release-day close over the previous close. Spearman correlation, Holm across the 5 assets, significance level 0.10 (as in 12.3). Script: `src/release_check_cpi.py`, tables `p4d_*`.

### 12.6 Carried over

Sections 6 (Monte Carlo), 8 (failure is a valid result) and 9 (no look-ahead, oracle never in a headline table, every arm on the same events) apply to every strategy above. New checks go in `src/validate_phase4.py`: a scramble test for each new signal, and a check that every trade date is after the FSBI release and before the CPI release it trades.

## 13. Strategy reset (Oct 28, 2026; a suggestion, outside Fiserv's outline)

Why and what: `docs/strategy_reset_oct28.md`. Headline CPI and PCE work stops; the new tests use FSBI's sector **average ticket** (sales / transactions, a price signal) and Kalshi's market structure. Full rules and pass criteria are in each script's docstring, written before any real-data run; this section points to them and records what happened before the runs.

### 13.1 Track A: FSBI price pulse (`src/reset_track_a_price_pulse.py`)

- 7 primary pairs (FSBI US sub-sector ticket → CPI-U component, NSA) plus gasoline stations → gasoline CPI as a **positive control**. Change in YoY growth on both sides, day-5 forecast, pooled walk-forward ridge with pair fixed effects, DM test on per-month summed losses.
- **Pass (all five):** pooled DM p < 0.10 with FSBI better; better on the Jul 2024 hold-out; better with a pandemic dummy; better in ≥ 5 of 7 pairs; gas control ≥ 20% lower RMSE. If the gas control fails, nothing else is read.
- **Changed Oct 29, before any CPI component was pulled:** sub-sector codes moved to the 2022 NAICS codes the panel uses (gasoline 457, clothing 458, recreation 71X; `dim_industry.csv`), and a missing sub-sector now stops the script instead of falling back to the 2-digit sector.
- **Also changed Oct 29, before any CPI data was looked at:** monthly recreation services (SARS) isn't on FRED (only the semiannual series), so the recreation pair uses CPI Admissions (SERF02), the closest monthly match to NAICS 71. A series FRED doesn't have is skipped and its pair dropped; the pair criterion becomes better in ≥ ceil(0.7 × pairs) (5 of 7, or 5 of 6). FRED serves headline and apparel NSA as `CPIAUCNS` and `CPIAPPNS` (ids switched); Admissions isn't on FRED, so recreation is dropped and Track A runs on 6 primary pairs plus the gas control. Fixed before running on the pulled data.

### 13.2 Track C: Kalshi longshot bias (`src/reset_track_c_longshot.py`)

- Calibration of settled KXCPI, KXCPICORE and KXPCECORE contracts by price band, at Phase 4's trade dates (robustness: 1, 3 and 10 days before close). Strategy: buy NO on every contract with YES mid ≤ 15¢ (and bid ≥ 2¢) at 1 − bid, Kalshi taker fee, equal stake per event.
- **Pass (all four):** longshots win less than their price at p < 0.10 (event bootstrap); strategy > 0 after fees with P(loss) < 0.20; positive in both halves; positive in ≥ 2 of 3 series. FSBI is not part of this test; an FSBI filter row is added only after Track A passes.
- **Run on Oct 29 on KXPCECORE alone** (the CPI pulls in `data/market/2026-10-13/` weren't in the shared data yet): 20 events, longshots won 2.9% vs 5.8% average price (gap −2.9 pp, p = 0.18); strategy −0.1%; 0 of 4 criteria. The verdict is read only from the full three-series run; nothing in the script was changed after this partial run.
- **Known weakness of the test, noted before the full run:** when every contract in a band settles the same way (all favourites won in the partial run), the event bootstrap has no variation and returns p = 0. The full run reports a second p-value from simulating outcomes at the quoted prices (each contract wins with probability = its mid), as a check, not a new criterion.

### 13.3 Track B: FSBI sector acceleration and earnings reactions (`src/reset_track_b_earnings.py`)

- Widened Oct 29 from restaurants only to every FSBI retail and consumer-services sub-sector with US-listed companies (14 sub-sectors, 88 firms; `UNIVERSE` in `src/reset_track_b_pull.py`), because a single national restaurant signal gives only about 20 independent quarters. Amit gave the team freedom on instruments. Fixed before any price or earnings data was pulled.
- Signal: sub-sector sales YoY (NSA), 3-month average minus the previous 3 months, relative to the median sub-sector, using only FSBI months published before the close on t − 1. Outcome: stock minus SPY return, close t − 1 to close t + 1.
- **Pass (all five):** permutation p < 0.10 for a positive slope with calendar-quarter fixed effects (signals shuffled across sub-sectors within each quarter); long/short net of 0.40% per trade > 0 with quarter-bootstrap P(loss) < 0.20; positive in both halves; positive within-sector correlation in at least half of the sub-sectors with ≥ 10 events; positive EPS-surprise slope. Primary sample: announcements from Jul 2022; robustness from Jan 2021.
- Smoke-tested on made-up returns built on the real FSBI signal: passes 5/5 with a planted effect, 1/5 without.

**Track C full run (Oct 29, all three series, 139 events): no pass, 1 of 4 criteria.** Longshots (mid ≤ 15¢) won 3.3% vs a 5.7% average mid (gap −2.5 pp; event bootstrap p = 0.017, criterion 1 met; price-null check p = 0.14). Selling them at the bid lost 1.4% after $44 of fees (P(loss) 0.69); negative in the first half and in all three series. Descriptive, not a criterion: on the contracts actually traded, the overpricing at the mid (1.6¢) is about the half-spread (1.7¢), so a taker who crosses the spread keeps nothing (−0.1¢ per contract before fees). The bias pays the side that posts quotes, matching the Kalshi makers-vs-takers literature. A maker version can't be backtested honestly from daily candles (fills unknown), so it is listed as future work, not run.

**Track A run (Oct 29, 6 primary pairs + gas control, test months Jul 2023 on): no pass, 1 of 5 criteria.** The gas control passes: gasoline-station ticket cuts the gasoline CPI error by half (RMSE 6.99 → 3.52 pp of YoY change, DM p = 0.03; correlation 0.92), so FSBI tickets do carry price information. The six services and goods pairs don't: pooled RMSE 1.263 → 1.255 (DM p = 0.65), worse on the hold-out (p = 0.54) and significantly worse with the pandemic dummy (p = 0.04); FSBI better in 3 of 6 pairs, by 1 to 3% (restaurants −3.2%, lodging −1.5%, personal care −1.3%; groceries +21.7%). Ticket's correlation with its CPI component is between −0.20 and +0.35 outside gasoline. Noted, not acted on: the pooled loss is dominated by lodging (RMSE about 2.5, ten times restaurants'), so a scale-free pooled loss could read differently; it isn't run because it wasn't fixed in advance, and no single pair beats its base by more than 3.2% anyway. The gas result is against a base without daily pump prices, which are public, so it validates the data, not a trading edge.

**Track B run (Oct 29; 1,360 announcements, 81 firms, 17 quarters from Jul 2022): no pass, 2 of 5 criteria.** The slope of the earnings reaction on FSBI sub-sector acceleration is about zero (permutation p = 0.38; from Jan 2021, negative, p = 0.88). The long/short trade loses 13 bps a trade after costs (hit rate 49.5%, P(loss) 0.66), positive in the first half (+10 bps) and negative in the second (−36 bps). Passed: within-sector correlation positive in 7 of 14 sub-sectors (all between −0.45 and +0.25), and the EPS-surprise slope is positive in the primary sample (negative from Jan 2021). Yahoo had no data for DENN, BOWL and SCVL (delisted or taken private), so 85 of 88 firms were pulled, and 81 have events in the primary window.

## 14. Phase 5: performance evaluation and sensitivity (Nov 8, 2026)

Fiserv outline, Phase 5 (Nov 2 to 15): evaluate trading performance (ROI, Sharpe, max drawdown, volatility, win/loss), compare strategies and benchmark against naive or historical strategies, analyse sensitivity to PCE forecast accuracy, and test robustness under optimistic and pessimistic PCE scenarios. The brief's simulation section also asks for cumulative return and the Sortino ratio, and Monte Carlo on market volatility and PCE forecast uncertainty. Plan proposed by Vidhi on Nov 3; Fiserv agreed on Nov 6 to scoring every result both ways. Owner: Manasi. Script: `src/phase5.py`; tables `p5_*`; report `reports/phase5_report.md`.

**What had been seen when this section was written.** Every Phase 4 result through section 13, and the Strategy 1 re-run with `--rule fixed` (section 12.5; done Nov 8 just before this section, `p4_02`). The Strategy 3 re-run with `--rule fixed` was running and not yet seen. No Phase 5 statistic below had been computed. Phase 5 adds no strategy, arm, window or parameter: it re-scores what exists.

### 14.1 Rows (strategies and arms in the comparison)

| Family | Rows scored | Brief's benchmark (naive or historical) | Window |
|---|---|---|---|
| S1 core PCE contracts vs Kalshi | day 19 and day 5 × main, FSBI | the training-mean arm, same events | Nov 2024 to Jul 2026 |
| S3 sector tilt (`--rule fixed`) | XLY−XLP, XRT−XLP × main, FSBI, public Lasso | always long the same pair (same vol target, stops, costs) | headline, Aug 2024 to Jul 2026 |
| S4C CPI and core CPI contracts vs Kalshi (day 5) | CPI, core CPI × main, FSBI | the training-mean arm | Aug 2024 to Aug 2026 |
| S5 FSBI sector pairs before CPI | the four pairs in `p4c_02` | always long the same pair | headline, Jul 2022 on |
| Track C: sell Kalshi longshots | primary snapshot, all series | do nothing (0) | as in `rc_03` |
| Track B: earnings trade | primary, FSBI signal | always long vs SPY on the same announcements | Jul 2022 on |

Also shown, not scored: SPY buy-and-hold (context), stand-in-market rows for PCEPI and PCE spending (secondary, because they aren't a real market), and strategies stopped at a feasibility check (S2, release days; spec 12.5 CPI release day). The oracle stays out of every headline table. Where the fixed-rule main arm is the training mean (core PCE), the main row equals its benchmark and is shown as such.

### 14.2 Metrics (one definition for every row)

All computed from per-period returns: per event for contracts, per rebalance for the tilt, per trade for S5, per event for Track C, per quarter (equal-weight mean of that quarter's trades) for Track B. A period with no trade counts as a 0 return.
- **Cumulative return:** product of (1 + r) − 1. **ROI on capital at risk** where the source table has it.
- **Annualised volatility** and **Sharpe**: mean / std × √(periods per year), with 12 periods a year for monthly strategies, 4 for Track B and the realised count per year for S5 and Track C. Risk-free rate 0 (as in Phase 4).
- **Sortino:** mean / downside deviation × √(periods per year), downside deviation = √(mean(min(r, 0)²)) over all periods (target 0). This replaces the Strategy 3 Sortino in `p4_06`, which used the std of negative daily returns; both are kept and labelled.
- **Max drawdown** of the compounded equity curve, **win rate** (share of periods with r > 0, among periods with a position), **win/loss ratio** (number of winning ÷ losing periods) and **payoff ratio** (average win ÷ average loss).
- These may differ slightly from Phase 4's tables, which annualised Strategy 3 from daily returns; Phase 4's numbers stay the source for Phase 4's verdicts.

### 14.3 Two standards

- **Strict standard:** each row's own pre-set criteria and verdict from sections 5, 8, 12 and 13, carried over unchanged (beat the informed market or random timing, plus the robustness checks).
- **Brief's standard:** a row passes if all four hold: (1) cumulative return > 0 after costs; (2) cumulative return above its naive or historical benchmark in 14.1; (3) at least 10 periods; (4) Holm-adjusted one-sided p < 0.10 for "mean excess return over the benchmark > 0", where p is the share of 10,000 moving-block bootstrap means (block 3, seed 0) of the per-period excess returns that are ≤ 0. The Holm family is every scored row in 14.1 (benchmark-identical rows get p = 1).
- Each check is reported on its own, not only the verdict.

### 14.4 Monte Carlo

- **S3, PCE forecast uncertainty:** 2,000 simulations. In each, every month's forecast gets an error drawn (with replacement) from that arm's own walk-forward errors for months ≤ t − 2 (the same information rule as `trading.rolling_scale`); the signal is recomputed and the strategy re-run with real prices. Reported: distribution of cumulative return (5th, 50th, 95th percentiles), P(loss) and share of simulations beating always-long.
- **S3, market volatility:** the moving-block bootstrap of monthly returns already in `p4_06` (block 3).
- **S3, both together:** each forecast-noise simulation's monthly returns are then block-bootstrapped once.
- **S1:** the existing bootstrap and skill dial (`p4_02`, `p4_03`) after the fixed-rule re-run. Seeds fixed in the script.

### 14.5 Sensitivity and scenarios (PCE only, as the outline asks)

- **Forecast accuracy (skill dial):** forecast_λ = actual + λ × (forecast − actual), λ ∈ {0, 0.25, 0.5, 0.75, 1, 1.25, 1.5, 2}. S1 core PCE vs Kalshi (both dates) and S3 (both pairs, main and FSBI arms). λ = 0 is the oracle and is shown only on the curve.
- **Optimistic and pessimistic PCE scenarios:** λ = 0.5 (forecast errors halved) and λ = 1.5 (errors 50% larger).
- **Costs (S3):** 0, 5 (base), 10 and 20 bps per leg. **Costs (S1):** fee rate 0.07 (base) and 0.10; Kalshi spread widened by 1¢ each side.
- **Risk controls (S3):** stops on (base) and off; vol target 10% (base) and 5%.
- Results are descriptive: no scenario changes a verdict, and none is used to pick a strategy.

### 14.6 Fresh data (pending the Nov 8 market pull)

Paper-trade S3 (and S1 if Kalshi quotes allow) on target months from Aug 2026 onward with the same fixed models refit on the newest data. Not a pass/fail test (about three months); reported as a sanity check. Needs the `data/market/2026-11-08/` pull and a Phase 1 and Phase 3 rebuild with the latest FSBI and FRED data.
