# Phase 4 redo, Part 4: CPI release-day check (auto-generated)

Produced by `python src/release_check_cpi.py`. Rules: `docs/phase4_spec.md` section 12.5, fixed before this ran. True surprise = CPI MoM print (first release, rounded to one decimal) minus the Kalshi-implied mean at the close the day before the release. Spearman correlations, Holm-adjusted across the 5 assets, significance level 0.1. CPI is the judged test; core CPI is robustness only. **This file has no interpretation beyond the pre-set verdict.**

## Verdict (CPI MoM)

**Nothing to trade:** no asset's release-day return correlates with the true CPI surprise after the Holm adjustment across the 5 assets, so no forecast could profit from release-day moves.

## Release-day returns against the true surprise

| target | role | asset | releases | release_day_abs_move_vs_all_days | rank_corr_true_surprise | p_true_surprise | p_holm | rank_corr_our_signal | p_our_signal |
|---|---|---|---|---|---|---|---|---|---|
| CPI MoM | primary (judged) | SPY | 36.000 | 1.127 | -0.258 | 0.128 | 0.385 | -0.053 | 0.761 |
| CPI MoM | primary (judged) | TLT | 36.000 | 1.318 | -0.258 | 0.129 | 0.385 | 0.205 | 0.229 |
| CPI MoM | primary (judged) | IEF | 36.000 | 1.367 | -0.382 | 0.021 | 0.107 | 0.257 | 0.130 |
| CPI MoM | primary (judged) | XRT | 36.000 | 1.168 | -0.311 | 0.065 | 0.260 | 0.087 | 0.614 |
| CPI MoM | primary (judged) | XLY-XLP | 36.000 | 1.237 | -0.204 | 0.232 | 0.385 | -0.114 | 0.510 |
| CPI MoM | context | (our day-5 signal vs true surprise) | 36.000 |  | -0.024 | 0.887 |  |  |  |
| Core CPI MoM | robustness (not judged) | SPY | 36.000 | 1.134 | -0.044 | 0.800 | 0.800 | -0.089 | 0.607 |
| Core CPI MoM | robustness (not judged) | TLT | 36.000 | 1.327 | -0.251 | 0.140 | 0.561 | 0.116 | 0.501 |
| Core CPI MoM | robustness (not judged) | IEF | 36.000 | 1.369 | -0.377 | 0.023 | 0.116 | 0.048 | 0.782 |
| Core CPI MoM | robustness (not judged) | XRT | 36.000 | 1.173 | -0.193 | 0.260 | 0.561 | -0.035 | 0.839 |
| Core CPI MoM | robustness (not judged) | XLY-XLP | 36.000 | 1.227 | -0.246 | 0.149 | 0.561 | -0.071 | 0.681 |
| Core CPI MoM | context | (our day-5 signal vs true surprise) | 36.000 |  | 0.206 | 0.229 |  |  |  |

`release_day_abs_move_vs_all_days` < 1 means release days are quieter than an average day. `rank_corr_our_signal` is context only (our day-5 Lasso minus Kalshi on day 5).

## Size of the true surprise

| target | releases | mean_pp | sd_pp |
|---|---|---|---|
| CPI MoM | 36.000 | -0.012 | 0.092 |
| Core CPI MoM | 36.000 | -0.006 | 0.089 |

## Checks

| check | passed | detail |
|---|---|---|
| CPI MoM: every release is on a trading day | True | 36/36 |
| CPI MoM: the 'day before' Kalshi quote date is strictly before the release date | True | by construction: release date - 1 day, quotes on or before it |
| CPI MoM: no target month after the last print in p4b_04 | True | last print 2026-08-01 |
| CPI MoM: no release for Oct 2025 (shutdown) | True |  |
| Core CPI MoM: every release is on a trading day | True | 36/36 |
| Core CPI MoM: the 'day before' Kalshi quote date is strictly before the release date | True | by construction: release date - 1 day, quotes on or before it |
| Core CPI MoM: no target month after the last print in p4b_04 | True | last print 2026-08-01 |
| Core CPI MoM: no release for Oct 2025 (shutdown) | True |  |
