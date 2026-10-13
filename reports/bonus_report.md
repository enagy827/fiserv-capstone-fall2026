# Bonus phase: five more tests of whether FSBI leads anything

Fiserv capstone, Georgia Tech QCF. Oct 13, 2026. **A suggestion, not one of the 7 phases in Fiserv's outline.** Produced by `notebooks/03_bonus_fsbi.ipynb` (source `03_bonus_fsbi.py`, helpers in `src/bonus_helpers.py`); every number below names the table in `reports/tables/` it comes from. The tests and pass criteria were written in the notebook header before anything was run.

## The short version

**None of the five tests passes.** After a Holm adjustment for running five tests, no adjusted p-value is below 0.79 (`pb_00`). The closest call is FSBI's services sectors against PCE services on day 19. FSBI lowers the error there by 8.5%, and it holds up in the hold-out and with a pandemic dummy. But with 37 months the improvement can't be told apart from chance (p = 0.25). This is the one lead worth re-running when longer FSBI history arrives.

| # | Question | Result (Jul 2023 onward) | p (Holm) | Passes |
|---|---|---|---|---|
| 1 | FSBI services sectors → PCE services, day 19 | RMSE 0.202 → 0.184 (−8.5%) | 0.25 (0.98) | no |
| 2 | FSBI sales → Kalshi's core PCE miss, day 19 | correlation −0.12, 24 releases | 0.59 (1.00) | no |
| 3 | Regional FSBI → regional CPI, day 5, 4 regions pooled | RMSE 0.421 → 0.429 (+1.8%) | 0.16 (0.79) | no |
| 4 | Direction and big months, 12 series pooled | Brier 0.196 → 0.196 (0.0%) | 0.99 (1.00) | no |
| 5 | FSBI → advance retail sales, day 5 | RMSE 0.583 → 0.587 (+0.7%) | 0.91 (1.00) | no |

Figure: `figures/pb_01_summary.png`.

## How the tests were run

The rules are the same as in Phases 2 to 4:
- Targets are first releases. Features use only what was public on the forecast date, rebuilt from FRED's revision histories.
- Models are ridge, or logistic regression for the yes/no events. The imputer, scaler and penalty are fitted on training rows only, inside each walk-forward fold, with a one-row gap.
- Pandemic months are dropped from training.
- The test window is Jul 2023 onward. The base model never contains FSBI, and the FSBI model is the base model plus FSBI columns, scored on the same months.

A test passes only if all four of these hold:
1. FSBI lowers the loss.
2. The Holm-adjusted p is below 0.10.
3. FSBI still helps on the Jul 2024 hold-out.
4. It survives the other pandemic treatment.

Leakage checks (`pb_06`): for every test, the forecast for a month doesn't change when every later label is scrambled. A deliberately leaky version is caught by the same check.

## 1. FSBI services sectors and PCE services (`pb_01`)

**Why this test.** Retail sales took over FSBI's information on day 19, but it mostly measures goods. Services are about two-thirds of PCE, and nothing public measures them monthly before the PCE release. Phase 2 found FSBI's services sectors track PCE services YoY at 0.6 to 0.9 (table 11).

**What was run.** The target is PCE services MoM as first published, forecast on day 19. The base model uses own lags 1 to 3 (as known that day) plus CPI, core CPI and retail sales for month t. The FSBI model adds four sectors (MoM, SA): food services, other services, arts and recreation, and health care.

**Result.**

| | Base RMSE | With FSBI services | Change | DM p |
|---|---|---|---|---|
| Jul 2023 onward (primary) | 0.202 | 0.184 | −8.5% | 0.25 |
| Hold-out, Jul 2024 onward | 0.158 | 0.149 | −5.5% | 0.48 |
| Pandemic dummy instead of dropping | 0.330 | 0.292 | −11.5% | 0.34 |
| National FSBI core instead of services | 0.202 | 0.217 | +7.5% | 0.25 |
| Day 5, services | 0.201 | 0.199 | −1.0% | 0.89 |

The services sectors are the only FSBI block in any phase that lowered the error in every day-19 check. The national FSBI core makes the same forecast worse, so whatever signal there is sits specifically in the services sectors. The signal is still not significant.

The day-5 version is flat. With the pandemic dummy on day 5 it is much worse (+62%), so the result depends on how the pandemic months are handled.

Two caveats favor FSBI:
- The four sectors were picked from Phase 2's full-sample table.
- FSBI history was restated in Dec 2025.

## 2. Does FSBI predict where Kalshi is wrong? (`pb_02`, `pb_02b`)

**What was run.** The surprise is the core PCE first print, to one decimal as Kalshi settles, minus the Kalshi-implied mean on the trade date. All 24 months with quotes on day 19 are used, and 21 on day 5.

**Result.**
- **Pre-registered column (sales MoM):** correlation −0.12 (permutation p = 0.59).
- **Out of sample:** an FSBI forecast of the surprise does worse than assuming no surprise (RMSE 0.085 vs 0.083 on day 19).

**One thing to watch.** FSBI *transactions* MoM correlates −0.44 with the surprise on day 19 (p = 0.03) and −0.51 on day 5 (p = 0.02). Three reasons not to treat this as a finding:
- It wasn't the pre-registered column, and six correlations were looked at.
- The sign is odd: busier small-business months go with core PCE printing *below* what Kalshi expected.
- There are only 24 points.

It can be checked for free as each new release comes in, before anyone believes it.

## 3. Regional FSBI and regional CPI, pooled (`pb_03`)

**What was run.** The target is the change in YoY growth of CPI for the four Census regions (NSA, never revised), forecast on day 5, before CPI for the month is out. The base model uses own lags 1 to 3 and region fixed effects. The FSBI model adds the change in YoY of regional FSBI sales and transactions (NSA), using equal-weighted states.

**Result.** FSBI makes the forecast worse in every version:
- +1.8% on Jul 2023 onward, +1.1% on the hold-out, +4.3% with the pandemic dummy.
- Worse in each region on its own (+1.0% to +2.7%).

Four times the observations didn't uncover a lead.

## 4. Direction and big months (`pb_04`)

**What was run.** Two events, each for 3 targets × 2 forecast dates:
- **Acceleration:** the print is above last month's published value.
- **Big month:** the print is above the pre-test 75th percentile.

Both are scored by the Brier score of a logistic model, without and with the FSBI core.

**Result.**
- **Pooled over the 12 series:** no change (0.196 vs 0.196, p = 0.99).
- **With a pandemic dummy:** FSBI is significantly worse (+4.0%, p = 0.03).
- **Individual series:** acceleration calls for PCE spending (both dates) and day-5 PCEPI improve by about 10%. Each has p ≥ 0.17, and the other series get worse. That is the scatter you'd expect with no real effect.

## 5. FSBI as an early read on retail sales (`pb_05`)

**What was run.** The target is retail sales MoM, advance release, forecast on day 5, about ten days before the report. The base model uses real-time own lags 1 to 3 plus last month's CPI and core CPI. The FSBI model adds the FSBI core.

**Result.**
- **FSBI core:** +0.7% (p = 0.91), and +18% with the pandemic dummy.
- **FSBI retail sector alone:** −1.5% (p = 0.43).

FSBI doesn't anticipate the retail sales report. So it doesn't lead PCE indirectly either.

## What this adds to goal 1

The Phase 2 and 3 conclusion stands, and now holds from five more angles. FSBI doesn't predict:
- the services side of PCE that public data misses,
- the market's miss,
- regional inflation,
- the direction of the print,
- the retail sales report it comes out two weeks ahead of.

The one exception is services. It's the only place FSBI points the right way consistently, and the reason to ask Fiserv for the Jan 2006 history: about 3× the sample would show whether an 8% improvement is real.

## Limitations

- **Short sample.** 36 to 38 test months (24 releases for test 2). "Not significant" means a small effect can't be ruled out, not that one was shown to be absent.
- **Restated history.** The FSBI history was restated in Dec 2025, which favors FSBI. So did test 1's sector choice.
- **Regional weights.** Regional FSBI weights every state equally, because sales weights aren't available.
- **No tuning.** Only ridge and logistic models, with no model search. That was on purpose: each test is a single pre-set comparison, so there is nothing to overfit.
- **Data source.** Regional CPI comes from a new FRED pull (`data/fred_raw/2026-10-13_bonus/`, made with `src/acquire_bonus.py`). The other inputs are the Phase 1 data and the Oct 8 Kalshi pull.
