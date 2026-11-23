# Phase 5: performance evaluation and sensitivity analysis

Fiserv capstone, Georgia Tech QCF. Manasi, Nov 8, 2026, from Vidhi's Phase 5 plan (Nov 3). Fiserv agreed on Nov 6 to scoring every result two ways. Rules were written down and committed before any Phase 5 number was computed (`docs/phase4_spec.md`, section 14). Every number below names the table in `reports/tables/` it comes from; `reports/phase5_results_summary.md` has the full auto-generated tables.

**What Fiserv's outline asks for in Phase 5:** evaluate trading performance (ROI, Sharpe, max drawdown, volatility, win/loss), compare strategies and benchmark them against naive or historical strategies, analyse how sensitive the results are to PCE forecast accuracy, and test robustness under optimistic and pessimistic PCE scenarios. The brief's simulation section adds cumulative return, the Sortino ratio, and Monte Carlo on market volatility and PCE forecast uncertainty.

**What Phase 5 did:**
1. Re-ran the after-CPI strategies (1 and 3) on the fixed simple models from Oct 13, which had been pending since Oct 14 (`p4_02`, `p4_06`; Phase 3's rule kept as `*_p3rule.csv`).
2. Put every strategy and arm into one table with the same metric definitions, scored against **the brief's standard** (beat a naive or historical benchmark, with a multiple-testing adjustment) and **our strict standard** (each strategy's own pre-set criteria) side by side (`p5_01`).
3. Ran a Monte Carlo on the sector tilt that redraws each month's PCE forecast with a realistic error, alone and together with market resampling (`p5_02`).
4. Measured how P&L changes as forecast error is scaled from zero to double (`p5_03`), and ran optimistic, pessimistic, cost and risk-control scenarios (`p5_04`).

No new strategy, arm, window or parameter was added; Phase 5 re-scores what Phases 4 and the strategy reset built.

## The short version

**No strategy passes either standard, and the one that looks good on paper doesn't make its money from forecasting PCE.**

- **Under the brief's standard, 0 of 20 scored rows pass.** 9 make money and beat their naive or historical benchmark, but none of those gaps survives the multiple-testing adjustment (lowest Holm-adjusted p = 0.70) (`p5_01`).
- **The FSBI sector tilt is the best performer by every metric**: +32% (XLY − XLP) and +35% (XRT − XLP) over 24 months, Sharpe 1.4, Sortino about 3, max drawdown under 5%. It also passes its own five pre-set checks. But three things say it isn't a forecasting edge:
  - in the 6 months where it differs from the main model, its spending call was wrong, and those months are where its extra return came from;
  - **making its forecast more accurate makes it earn less**: a perfect forecast returns −3%, and doubling its error returns +41% (`p5_03`);
  - its gap over always-long fails the multiple-testing adjustment (Holm p = 0.70).
- **Against the real Kalshi market, P&L depends on forecast accuracy the way it should**, and our accuracy isn't enough. On day 5 the contracts would turn profitable with errors about 25% smaller than ours. On day 19, after CPI and PPI are out, returns hover around zero at any realistic accuracy, and only a near-perfect forecast earns reliably (`p5_03`).
- **Costs and risk controls don't change any of this** (`p5_04`).
- **Fresh data (Aug and Sep 2026) agrees.** Every tilt arm went long like always-long and lost 0.8% to 2.0% in the one closed month; the Kalshi contracts won both months, with the FSBI and mean arms placing identical trades (`p5_05_fresh`).

## 1. Every strategy, both standards (`p5_01`)

All metrics use one definition for every row (spec 14.2): per-period returns (per event, rebalance, trade or quarter), with periods that have no position counted as 0. Sharpe and Sortino are annualised, with a risk-free rate of 0. The brief's standard needs all four of these: (1) positive return after costs, (2) above its naive or historical benchmark, (3) at least 10 periods, (4) the gap over the benchmark significant at Holm-adjusted p < 0.10 across all 20 scored rows.

| Strategy | Row | Arm | Cum. return | Sharpe | Sortino | Max DD | Win rate | Benchmark | Holm p | Brief's standard | Strict standard |
|---|---|---|---|---|---|---|---|---|---|---|---|
| S1 core PCE contracts vs Kalshi | day 19 | main (= mean) | +1.2% | 0.13 | 0.23 | 6.7% | 33% | +1.2% (mean arm) | 1.00 | 2/4 | no edge (2/4) |
| | day 19 | FSBI | +2.0% | 0.21 | 0.35 | 7.1% | 42% | +1.2% | 1.00 | 3/4 | no edge (3/4) |
| | day 5 | main (= mean) | −11.3% | −0.67 | −0.89 | 16.8% | 35% | −11.3% | 1.00 | 1/4 | no edge (1/4) |
| | day 5 | FSBI | −2.3% | −0.09 | −0.14 | 10.7% | 44% | −11.3% | 1.00 | 2/4 | no edge (2/4) |
| S4C CPI contracts vs Kalshi (day 5) | CPI | main | −10.1% | −1.11 | −1.74 | 12.8% | 9% | −12.3% (mean arm) | 1.00 | 2/4 | no edge (2/4) |
| | CPI | FSBI | −10.1% | −1.11 | −1.74 | 12.8% | 9% | −12.3% | 1.00 | 2/4 | no edge (2/4) |
| | core CPI | main | +6.3% | 0.52 | 1.04 | 7.2% | 41% | +5.7% | 1.00 | 3/4 | no edge (3/4) |
| | core CPI | FSBI | +5.9% | 0.49 | 0.98 | 5.6% | 37% | +5.7% | 1.00 | 3/4 | no edge (3/4) |
| S3 sector tilt (monthly) | XLY − XLP | main (Lasso) | +9.0% | 0.43 | 0.73 | 9.1% | 54% | +2.9% (always long) | 1.00 | 3/4 | no edge (3/5) |
| | XLY − XLP | FSBI | **+32.0%** | **1.38** | **3.14** | 4.4% | 63% | +2.9% | 1.00 | 3/4 | passes own 5/5 |
| | XRT − XLP | main (Lasso) | +15.5% | 0.68 | 1.12 | 7.4% | 63% | −2.5% | 1.00 | 3/4 | no edge (4/5) |
| | XRT − XLP | FSBI | **+35.3%** | **1.43** | **2.94** | 4.7% | 71% | −2.5% | 0.70 | 3/4 | passes own 5/5 |
| S5 FSBI sector pairs before CPI | retail XRT − SPY | FSBI | −8.8% | −0.45 | −0.56 | 12.9% | 47% | −10.7% (always long) | 1.00 | 2/4 | no edge (2/5) |
| | total XLY − XLP | FSBI | +5.1% | 0.24 | 0.39 | 10.8% | 49% | +9.0% | 1.00 | 2/4 | no edge (2/5) |
| | construction XHB − SPY | FSBI | −5.2% | −0.21 | −0.26 | 9.9% | 49% | +3.3% | 1.00 | 1/4 | no edge (1/5) |
| Track C: sell Kalshi longshots | all series | rule-based | −1.4% | −0.25 | −0.26 | 5.2% | 91% | 0% (do nothing) | 1.00 | 1/4 | no pass (1/4) |
| Track B: earnings trade | Jul 2022 on | FSBI | −2.4% | −0.21 | −0.28 | 3.9% | 41% | −5.7% (always long) | 1.00 | 2/4 | no pass (2/5) |

Not shown above, but in `p5_01`: the S3 "public Lasso" arm (identical to the main arm under the fixed rule), the ITB − SPY robustness pair, SPY buy-and-hold (+39.0%, context only), and win/loss and payoff ratios for every row. S1 rows for PCEPI and PCE spending against the stand-in market aren't scored because the stand-in isn't a real market (spec 14.1); they're in `p4_02`.

**How to read it:**
- **The brief's standard is easier, and it still filters everything out.** 11 rows make money and 14 beat their benchmark, 9 do both, but none clears the multiple-testing check. The smallest unadjusted p-value is 0.035 (FSBI tilt, XRT − XLP). With 20 rows tested at once, a result that strong shows up by chance fairly often. Dropping the duplicate Lasso rows wouldn't change that (Holm p = 0.63 on 18 rows).
- **Beating the benchmark isn't the same as making money.** Some "wins" just lose less than the benchmark: CPI contracts −10.1% vs −12.3%, retail pairs −8.8% vs −10.7%, the earnings trade −2.4% vs −5.7%.
- **Track C's 91% win rate is the longshot trade working as designed:** it wins small most of the time and loses big occasionally (payoff ratio 0.08), and loses overall after fees.
- **The strict column carries each strategy's own pre-set verdict.** The FSBI tilt passes its own five checks, which is why it looks like the one success. Phase 4 already explained why it isn't read as an edge, and sections 2 and 3 add two more reasons.

## 2. Monte Carlo on the sector tilt (`p5_02`, figure `p5_02_monte_carlo.png`)

Three simulations, 2,000 runs each (spec 14.4):
- **PCE forecast uncertainty:** each month's forecast gets an error drawn from that model's own past errors (only months known by the trade date), the signal is recomputed and the strategy re-run on real prices.
- **Market volatility:** a block bootstrap of the realised monthly returns.
- **Both together.**

| Pair | Arm | Actual | Forecast uncertainty: 5th / 50th / 95th pct | P(loss) | P(beats always long) | Both together: P(loss) |
|---|---|---|---|---|---|---|
| XLY − XLP | main | +9.0% | −18.5% / +1.6% / +25.6% | 45% | 47% | 45% |
| XRT − XLP | main | +15.5% | −13.4% / +6.8% / +28.6% | 30% | 76% | 36% |
| XLY − XLP | FSBI | +32.0% | +1.4% / +22.9% / +44.4% | 4% | 93% | 13% |
| XRT − XLP | FSBI | +35.3% | +1.2% / +25.1% / +50.2% | 4% | 98% | 11% |

- **For the main model, the result is a coin flip once forecast noise is added:** P(loss) 30% to 45%, and the median drops to +2% to +7%.
- **The FSBI model's result survives forecast noise.** In many months its forecast sits far enough from the average that a typical error doesn't flip its position (about 1 in 6 positions flip on average). That says the result isn't fragile to small forecast changes. It doesn't say the forecasts were right: section 3 shows the opposite.

## 3. Sensitivity to forecast accuracy (`p5_03`, figure `p5_01_skill_dial.png`)

The skill dial replaces each forecast with actual + λ × (forecast − actual): λ = 1 is our real model, λ = 0 a perfect forecast (shown for reference only, never a headline result), and λ = 2 doubles the error. The market and every rule stay fixed.

| Strategy | λ = 0 (perfect) | λ = 0.5 | λ = 1 (actual) | λ = 1.5 | λ = 2 |
|---|---|---|---|---|---|
| S1 Kalshi core PCE, day 19, main | +29.1% | −6.1% | +1.2% | −7.8% | −7.8% |
| S1 Kalshi core PCE, day 5, main | +41.1% | +20.7% | −11.3% | −15.3% | −13.5% |
| S1 Kalshi core PCE, day 5, FSBI | +41.1% | +10.9% | −2.3% | −6.5% | −12.5% |
| S3 tilt XLY − XLP, main | −3.1% | +9.0% | +9.0% | −2.5% | −16.1% |
| S3 tilt XLY − XLP, FSBI | −3.1% | +23.9% | +32.0% | +32.0% | +41.1% |
| S3 tilt XRT − XLP, FSBI | +5.0% | +25.7% | +35.3% | +35.3% | +45.6% |

- **The Kalshi contracts behave like a real forecasting trade:** better forecasts earn more. On **day 5** (before CPI), profit starts at about λ = 0.75, an RMSE of about 0.07 against our 0.094. That's roughly 25% less error than we have, and about Kalshi's own day-5 accuracy (0.088). On **day 19**, Kalshi already knows CPI and PPI. Between λ = 0.25 and 2, returns swing between −8% and +3% with no clear trend (the main arm's +1.2% at λ = 1 has a 52% bootstrap chance of being a loss), and only a near-perfect forecast earns much (+29%). The curve is jumpy because there are only 21 releases.
- **The sector tilt does not.** Making the FSBI model more accurate lowers its return, and a perfect spending forecast loses money in XLY − XLP. The tilt's returns depend on which months it happened to be short, not on knowing PCE spending. This is the clearest evidence that the +32% isn't a PCE-forecasting result.

**Optimistic and pessimistic PCE scenarios** (`p5_04`; λ = 0.5 halves the forecast errors, λ = 1.5 makes them 50% larger):

| Strategy | Base | Optimistic (errors halved) | Pessimistic (errors +50%) |
|---|---|---|---|
| S1 Kalshi day 19, main | +1.2% | −6.1% | −7.8% |
| S1 Kalshi day 19, FSBI | +2.0% | +3.0% | −6.4% |
| S1 Kalshi day 5, main | −11.3% | **+20.7%** | −15.3% |
| S1 Kalshi day 5, FSBI | −2.3% | **+10.9%** | −6.5% |
| S3 XLY − XLP, main | +9.0% | +9.0% | −2.5% |
| S3 XLY − XLP, FSBI | +32.0% | +23.9% | +32.0% |

The day-5 Kalshi rows are where better PCE forecasting would pay. They're also where FSBI was supposed to help, and in Phases 2 and 3 it didn't lower forecast error.

**Costs, spreads and risk controls** (`p5_04`): nothing changes a conclusion.
- **S3:** going from 0 to 20 bps per leg costs the tilt about 4 to 5½ points over two years. Turning the stops off changes returns by about 1 point or less (they fired 0 to 2 times). Halving the vol target to 5% roughly halves return and drawdown, leaving Sharpe the same.
- **S1:** a higher fee rate (0.10) or a spread 1¢ wider each side costs 0.5 to 1 point.

## 4. What this answers

- **ROI, Sharpe, Sortino, drawdown, volatility, win/loss:** every row in `p5_01`. The best risk-adjusted numbers (FSBI tilt, Sortino about 3) come with the warnings above.
- **Against naive or historical benchmarks:** 9 of 20 rows beat their benchmark and make money, but none clears the multiple-testing check.
- **Sensitivity to forecast accuracy:** real-market contract P&L rises with accuracy as it should. Profit before CPI would need about 25% less error than we have. After CPI, only a near-perfect forecast earns reliably. The sector tilt's P&L doesn't depend on forecast accuracy at all.
- **Optimistic and pessimistic scenarios:** better forecasts would turn the day-5 contracts profitable (+11% to +21%). Worse forecasts make every contract row lose.
- **For goal 1, FSBI as a leading predictor:** consistent with Phases 2 to 4. The FSBI arms win only where winning doesn't come from forecasting PCE.

## 5. Limitations

- Small samples: 21 Kalshi core PCE releases, 23 CPI releases, 24 tilt months, 17 earnings quarters. With samples this small, "no significant result" can't rule out a small edge.
- The Holm family is wide (20 rows, some highly correlated, like the two tilt pairs). Holm is conservative with correlated tests, but even the unadjusted p-values are only 0.035 to 0.09 for the best rows.
- The fixed models were chosen after seeing Phase 3's hold-out (spec 12.1, disclosed). The FSBI arm is Phase 3's pick on Jul 2023 to Jun 2024.
- The forecast-uncertainty Monte Carlo redraws errors from each model's own past errors, so a model with large past errors gets large noise. It measures robustness to forecast noise, not whether the forecast was right; the skill dial answers that.
- S4C, S5 and Track C/B returns are rebuilt from their Phase 4 trade tables; each rebuild reproduces the source table's headline number exactly (`p5_00_checks`, 39 of 39 pass). Track C's return in `rc_03` is a simple sum; here it compounds (−1.40% vs −1.42%).
- Kalshi's fee formula (0.07 × C × P × (1 − P)) is still an assumption to confirm, and ForecastEx prices weren't available, so Kalshi stands in for ForecastEx throughout.
- FSBI history was restated in Dec 2025, so backtests use cleaner FSBI than a live trader had. This favours FSBI and makes the negative result conservative.

## 6. Fresh data: Aug and Sep 2026 (spec 14.6, `p5_05_fresh`)

Paper trade on target months after Jul 2026, which no model or rule was chosen on. Same three models (the committed fixed-rule specs), refit by a Phase 1 and Phase 3 rebuild on the Sep 2026 FSBI download and a Nov 8 FRED pull (`python src/phase5_fresh.py`). Two target months only, so this is a sanity check, not a test.

**Sector tilt:** every arm went long both months, the same as always-long, because forecast spending was above its average in both months (and so was actual spending). So the new months can't separate skill from the benchmark.

| Signal month | Held | XLY − XLP | XRT − XLP | Spending call |
|---|---|---|---|---|
| Aug 2026 | Sep 21 to Oct 19 | −2.0% | −0.8% | right (above average) |
| Sep 2026 | Oct 19 to Nov 6, still open | −0.4% | −0.1% | right (above average) |

This is the Phase 5 finding again: the spending call was right, and the trade still lost.

**Kalshi core PCE contracts:** day 19 made +3.3% (Aug) and +1.6% (Sep), and all three arms (main = training mean, FSBI, mean) placed the *same* trades, both on "NO". Both months Kalshi's implied forecast sat above the print (0.275 vs 0.247, 0.331 vs 0.317) and the mean's 0.225 happened to be on the right side of the strike. Day 5: +1.1% for main and mean in Aug (+2.5% FSBI), no trades in Sep. Two winning months with identical trades across arms is luck, not FSBI.

**Restatement check:** with the new FSBI download, the FSBI models' forecasts for the already-scored months moved by up to 0.065 pp (Lasso and mean: no change). That's the Dec 2025-style revision effect from the Limitations, now visible directly.

**Also on the rebuild:** 45 of 47 Phase 1 checks passed. One growth rate is off by 0.52 pp against a 0.5 limit (Fiserv rounding), and Fiserv's inflation-adjusted file has 9 fewer rows than the regular one (US sector rows, Mar 2020 to Jan 2021, inside the pandemic window and unused by any model). Phase 3 validation: 33 of 34 (Phase 2's table 08 no longer reproduces exactly on the restated data, max difference 0.014).

## 7. Reproducing

```
python src/run_phase4.py --rule fixed --kalshi data/market/2026-10-08/kalshi_KXPCECORE_markets.csv data/market/2026-10-08/kalshi_KXPCECORE_quotes.csv
python src/sector_tilt.py --prices data/market/2026-10-08/etf_prices.csv --rule fixed      # about 4 minutes
python src/validate_phase4.py                                                              # 21 checks
python src/phase5.py --prices data/market/2026-10-08/etf_prices.csv \
    --kalshi data/market/2026-10-08/kalshi_KXPCECORE_markets.csv data/market/2026-10-08/kalshi_KXPCECORE_quotes.csv   # about 2 minutes, 39 checks
python src/phase5_fresh.py --preds data/fresh_2026-11-08/p3_predictions.csv --market-dir data/market/2026-11-08     # seconds
```

`data/fresh_2026-11-08/p3_predictions.csv` is the Phase 3 output from a rebuild in a separate copy of the repo (new FSBI download, `run_all.py --refresh-fred`, `run_phase3.py`); it and the Nov 8 market folder are on the team Drive, not in git.

`phase5.py` reads the CPI contract, sector-pair, Track B and Track C results from their tables in git, so it doesn't need the Oct 13 Kalshi CPI folder or the earnings pull. Runs are deterministic (fixed seeds).
