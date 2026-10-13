# Phase 4 redo, Part 1: FSBI vs Kalshi's CPI market (auto-generated)

Produced by `python src/run_phase4b_cpi.py`. Rules: `docs/phase4_spec.md` section 12.3, fixed before this ran.

## A. Does FSBI predict Kalshi's miss? (surprise = print minus Kalshi-implied mean on the 2nd)

| target | signal | n | corr | perm_p | p_holm | oos_rmse_zero | oos_rmse_fsbi | PASSES |
|---|---|---|---|---|---|---|---|---|
| CPI MoM | fsbi_sales_mom_sa | 57 | +0.17 | 0.205 | 0.822 | 0.101 | 0.113 | False |
| CPI MoM | fsbi_txn_mom_sa | 57 | -0.05 | 0.691 | 1.000 | 0.101 | 0.110 | False |
| Core CPI MoM | fsbi_sales_mom_sa | 49 | +0.04 | 0.778 | 1.000 | 0.112 | 0.115 | False |
| Core CPI MoM | fsbi_txn_mom_sa | 49 | +0.02 | 0.891 | 1.000 | 0.112 | 0.114 | False |

## B. Does Kalshi drift toward FSBI between the 2nd and the CPI release?

| target | signal | n | corr | perm_p | p_holm | oos_rmse_zero | oos_rmse_fsbi | PASSES |
|---|---|---|---|---|---|---|---|---|
| CPI MoM | fsbi_sales_mom_sa | 57 | +0.09 | 0.512 | 1.000 | 0.028 | 0.031 | False |
| CPI MoM | fsbi_txn_mom_sa | 57 | -0.00 | 0.971 | 1.000 | 0.028 | 0.031 | False |
| Core CPI MoM | fsbi_sales_mom_sa | 49 | -0.18 | 0.199 | 0.794 | 0.052 | 0.053 | False |
| Core CPI MoM | fsbi_txn_mom_sa | 49 | +0.02 | 0.868 | 1.000 | 0.052 | 0.053 | False |

## C. Contract strategy on Kalshi CPI contracts (day 5, $10k start)

| target | arm | events | trades | arm_rmse | market_rmse | dm_p_vs_market | return_pct | win_rate | p_loss | verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| CPI MoM | main | 23 | 23 | 0.240 | 0.093 | 0.031 | -10.1% | 9% | 98% | no edge (2/4 criteria) |
| CPI MoM | FSBI | 23 | 23 | 0.244 | 0.093 | 0.035 | -10.1% | 9% | 98% | no edge (2/4 criteria) |
| CPI MoM | mean | 23 | 23 | 0.246 | 0.093 | 0.039 | -12.3% | 9% | 99% | benchmark |
| Core CPI MoM | main | 23 | 22 | 0.101 | 0.083 | 0.149 | +6.3% | 41% | 39% | no edge (3/4 criteria) |
| Core CPI MoM | FSBI | 23 | 19 | 0.102 | 0.083 | 0.127 | +5.9% | 37% | 35% | no edge (3/4 criteria) |
| Core CPI MoM | mean | 23 | 19 | 0.100 | 0.083 | 0.165 | +5.7% | 42% | 41% | benchmark |

## Checks

| check | passed | detail |
|---|---|---|
| CPI MoM: settlement rule matches Kalshi on every settled contract | True | 497/497 |
| CPI MoM: every test-A date is after FSBI's release (the 1st) and before the CPI release | True | 57 months |
| CPI MoM: every test-B end date is before the CPI release and after the 2nd | True | 57 months |
| CPI MoM: all three arms traded on the same 23 events | True | 2024-08-01 to 2026-08-01 |
| CPI MoM main: forecast for 2025-07-01 unchanged when labels from t-1 on are scrambled | True | diff 0.00e+00 |
| CPI MoM FSBI: forecast for 2025-07-01 unchanged when labels from t-1 on are scrambled | True | diff 0.00e+00 |
| CPI MoM mean: forecast for 2025-07-01 unchanged when labels from t-1 on are scrambled | True | diff 0.00e+00 |
| CPI MoM: the same check catches a deliberate leak (gap 0) | True | diff 1.16e-03 |
| Core CPI MoM: settlement rule matches Kalshi on every settled contract | True | 444/444 |
| Core CPI MoM: every test-A date is after FSBI's release (the 1st) and before the CPI release | True | 49 months |
| Core CPI MoM: every test-B end date is before the CPI release and after the 2nd | True | 49 months |
| Core CPI MoM: all three arms traded on the same 23 events | True | 2024-08-01 to 2026-08-01 |
| Core CPI MoM main: forecast for 2025-07-01 unchanged when labels from t-1 on are scrambled | True | diff 0.00e+00 |
| Core CPI MoM FSBI: forecast for 2025-07-01 unchanged when labels from t-1 on are scrambled | True | diff 0.00e+00 |
| Core CPI MoM mean: forecast for 2025-07-01 unchanged when labels from t-1 on are scrambled | True | diff 0.00e+00 |
| Core CPI MoM: the same check catches a deliberate leak (gap 0) | True | diff 1.73e-03 |
