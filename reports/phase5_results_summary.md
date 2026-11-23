# Phase 5 results summary (auto-generated 2026-11-08 20:41)

Rules: `docs/phase4_spec.md` section 14 (fixed before running). Findings and caveats: `reports/phase5_report.md`. Model rule: fixed (spec 12.1).

Checks: 39 of 39 pass.

## 1. Comparison, both standards

| family | row | arm | periods | cum_return_pct | ann_vol_pct | sharpe | sortino | max_drawdown_pct | win_rate | win_loss_ratio | benchmark_cum_return_pct | p_excess_holm | brief_verdict | strict_verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| S1 core PCE contracts vs Kalshi | day19 | main | 21.00 | 1.24 | 7.35 | 0.13 | 0.23 | 6.70 | 0.33 | 0.50 | 1.24 | 1.00 | no pass (2/4) | no edge (2/4 criteria) |
| S1 core PCE contracts vs Kalshi | day19 | FSBI | 21.00 | 2.03 | 6.33 | 0.21 | 0.35 | 7.12 | 0.42 | 0.73 | 1.24 | 1.00 | no pass (3/4) | no edge (3/4 criteria) |
| S1 core PCE contracts vs Kalshi | day5 | main | 21.00 | -11.27 | 9.50 | -0.67 | -0.89 | 16.84 | 0.35 | 0.55 | -11.27 | 1.00 | no pass (1/4) | no edge (1/4 criteria) |
| S1 core PCE contracts vs Kalshi | day5 | FSBI | 21.00 | -2.26 | 9.45 | -0.09 | -0.14 | 10.72 | 0.44 | 0.80 | -11.27 | 1.00 | no pass (2/4) | no edge (2/4 criteria) |
| S4C CPI contracts vs Kalshi (day 5) | CPI MoM | main | 23.00 | -10.07 | 4.87 | -1.11 | -1.74 | 12.81 | 0.09 | 0.10 | -12.28 | 1.00 | no pass (2/4) | no edge (2/4 criteria) |
| S4C CPI contracts vs Kalshi (day 5) | CPI MoM | FSBI | 23.00 | -10.07 | 4.87 | -1.11 | -1.74 | 12.81 | 0.09 | 0.10 | -12.28 | 1.00 | no pass (2/4) | no edge (2/4 criteria) |
| S4C CPI contracts vs Kalshi (day 5) | Core CPI MoM | main | 23.00 | 6.26 | 6.53 | 0.52 | 1.04 | 7.17 | 0.41 | 0.69 | 5.75 | 1.00 | no pass (3/4) | no edge (3/4 criteria) |
| S4C CPI contracts vs Kalshi (day 5) | Core CPI MoM | FSBI | 23.00 | 5.93 | 6.57 | 0.49 | 0.98 | 5.55 | 0.37 | 0.58 | 5.75 | 1.00 | no pass (3/4) | no edge (3/4 criteria) |
| S3 sector tilt (monthly) | XLY-XLP | main | 24.00 | 8.98 | 11.48 | 0.43 | 0.73 | 9.14 | 0.54 | 1.18 | 2.90 | 1.00 | no pass (3/4) | no edge (3/5 criteria) |
| S3 sector tilt (monthly) | XLY-XLP | FSBI | 24.00 | 31.99 | 10.53 | 1.38 | 3.14 | 4.42 | 0.62 | 1.67 | 2.90 | 1.00 | no pass (3/4) | EDGE (all 5 criteria) |
| S3 sector tilt (monthly) | XLY-XLP | public Lasso | 24.00 | 8.98 | 11.48 | 0.43 | 0.73 | 9.14 | 0.54 | 1.18 | 2.90 | 1.00 | no pass (3/4) | no edge (3/5 criteria) |
| S3 sector tilt (monthly) | XLY-XLP | SPY buy-and-hold (context) |  | 39.02 |  |  |  |  |  |  |  |  | not scored | context |
| S3 sector tilt (monthly) | XRT-XLP | main | 24.00 | 15.55 | 11.56 | 0.68 | 1.12 | 7.36 | 0.62 | 1.67 | -2.50 | 1.00 | no pass (3/4) | no edge (4/5 criteria) |
| S3 sector tilt (monthly) | XRT-XLP | FSBI | 24.00 | 35.29 | 11.03 | 1.43 | 2.94 | 4.69 | 0.71 | 2.43 | -2.50 | 0.70 | no pass (3/4) | EDGE (all 5 criteria) |
| S3 sector tilt (monthly) | XRT-XLP | public Lasso | 24.00 | 15.55 | 11.56 | 0.68 | 1.12 | 7.36 | 0.62 | 1.67 | -2.50 | 1.00 | no pass (3/4) | no edge (4/5 criteria) |
| S3 sector tilt (monthly) | XRT-XLP | SPY buy-and-hold (context) |  | 39.02 |  |  |  |  |  |  |  |  | not scored | context |
| S5 FSBI sector pairs before CPI | retail: XRT-SPY | FSBI signal (primary) | 49.00 | -8.83 | 4.81 | -0.45 | -0.56 | 12.90 | 0.47 | 0.88 | -10.75 | 1.00 | no pass (2/4) | no edge (2/5 criteria) |
| S5 FSBI sector pairs before CPI | total: XLY-XLP | FSBI signal (primary) | 49.00 | 5.08 | 5.79 | 0.24 | 0.39 | 10.78 | 0.49 | 0.96 | 9.03 | 1.00 | no pass (2/4) | no edge (2/5 criteria) |
| S5 FSBI sector pairs before CPI | construction: XHB-SPY | FSBI signal (primary) | 49.00 | -5.17 | 5.55 | -0.21 | -0.26 | 9.88 | 0.49 | 0.96 | 3.26 | 1.00 | no pass (1/4) | no edge (1/5 criteria) |
| S5 FSBI sector pairs before CPI | construction: ITB-SPY | FSBI signal (robustness) | 49.00 | -1.03 | 6.23 | -0.01 | -0.01 | 10.30 | 0.59 | 1.45 | -0.73 | 1.00 | no pass (1/4) | robustness: no edge (1/5 criteria) |
| Track C: sell Kalshi longshots | all series, primary snapshot | rule-based (no forecast) | 97.00 | -1.42 | 1.23 | -0.25 | -0.26 | 5.24 | 0.91 | 9.78 | 0.00 | 1.00 | no pass (1/4) | no pass (1/4 criteria) |
| Track B: earnings trade | primary (Jul 2022 on) | FSBI signal | 17.00 | -2.43 | 2.61 | -0.21 | -0.28 | 3.91 | 0.41 | 0.70 | -5.70 | 1.00 | no pass (2/4) | no pass (2/5 criteria) |

## 2. Strategy 3 Monte Carlo

| pair | arm | simulation | actual_cum_return_pct | p5_pct | p50_pct | p95_pct | p_loss | p_beats_always_long | always_long_pct |
|---|---|---|---|---|---|---|---|---|---|
| XLY-XLP | main | PCE forecast uncertainty | 8.98 | -18.52 | 1.57 | 25.64 | 0.45 | 0.47 | 2.90 |
| XLY-XLP | main | forecast uncertainty + market volatility | 8.98 | -27.61 | 2.67 | 42.87 | 0.45 | 0.49 | 2.90 |
| XLY-XLP | main | market volatility | 8.98 | -11.20 | 8.95 | 33.28 | 0.25 |  | 2.90 |
| XRT-XLP | main | PCE forecast uncertainty | 15.55 | -13.38 | 6.75 | 28.60 | 0.30 | 0.76 | -2.50 |
| XRT-XLP | main | forecast uncertainty + market volatility | 15.55 | -23.09 | 6.94 | 43.77 | 0.36 | 0.69 | -2.50 |
| XRT-XLP | main | market volatility | 15.55 | -0.20 | 16.25 | 32.96 | 0.05 |  | -2.50 |
| XLY-XLP | FSBI | PCE forecast uncertainty | 31.99 | 1.41 | 22.86 | 44.37 | 0.04 | 0.93 | 2.90 |
| XLY-XLP | FSBI | forecast uncertainty + market volatility | 31.99 | -10.85 | 24.16 | 64.50 | 0.13 | 0.83 | 2.90 |
| XLY-XLP | FSBI | market volatility | 31.99 | 10.29 | 32.57 | 67.16 | 0.00 |  | 2.90 |
| XRT-XLP | FSBI | PCE forecast uncertainty | 35.29 | 1.17 | 25.06 | 50.24 | 0.04 | 0.98 | -2.50 |
| XRT-XLP | FSBI | forecast uncertainty + market volatility | 35.29 | -7.98 | 25.99 | 72.39 | 0.11 | 0.92 | -2.50 |
| XRT-XLP | FSBI | market volatility | 35.29 | 14.61 | 36.23 | 70.26 | 0.00 |  | -2.50 |

## 3. Skill dial

| strategy | case | arm | lambda | rmse | return_pct | sharpe_ann | max_drawdown_pct |
|---|---|---|---|---|---|---|---|
| S1 core PCE contracts vs Kalshi | day19 | main | 0.000 | 0.000 | 29.080 | 2.972 | 2.387 |
| S1 core PCE contracts vs Kalshi | day19 | main | 0.250 | 0.024 | 0.981 | 0.109 | 7.955 |
| S1 core PCE contracts vs Kalshi | day19 | main | 0.500 | 0.047 | -6.115 | -0.411 | 11.846 |
| S1 core PCE contracts vs Kalshi | day19 | main | 0.750 | 0.071 | -0.715 | -0.017 | 8.450 |
| S1 core PCE contracts vs Kalshi | day19 | main | 1.000 | 0.094 | 1.239 | 0.130 | 6.705 |
| S1 core PCE contracts vs Kalshi | day19 | main | 1.250 | 0.118 | -7.756 | -0.644 | 15.499 |
| S1 core PCE contracts vs Kalshi | day19 | main | 1.500 | 0.141 | -7.756 | -0.644 | 15.499 |
| S1 core PCE contracts vs Kalshi | day19 | main | 2.000 | 0.188 | -7.756 | -0.644 | 15.499 |
| S1 core PCE contracts vs Kalshi | day19 | FSBI | 0.000 | 0.000 | 29.080 | 2.972 | 2.387 |
| S1 core PCE contracts vs Kalshi | day19 | FSBI | 0.250 | 0.026 | 11.470 | 0.901 | 7.464 |
| S1 core PCE contracts vs Kalshi | day19 | FSBI | 0.500 | 0.052 | 3.015 | 0.264 | 9.244 |
| S1 core PCE contracts vs Kalshi | day19 | FSBI | 0.750 | 0.078 | 2.177 | 0.212 | 7.268 |
| S1 core PCE contracts vs Kalshi | day19 | FSBI | 1.000 | 0.104 | 2.032 | 0.212 | 7.118 |
| S1 core PCE contracts vs Kalshi | day19 | FSBI | 1.250 | 0.129 | 3.311 | 0.298 | 7.032 |
| S1 core PCE contracts vs Kalshi | day19 | FSBI | 1.500 | 0.155 | -6.357 | -0.539 | 14.174 |
| S1 core PCE contracts vs Kalshi | day19 | FSBI | 2.000 | 0.207 | -6.357 | -0.539 | 14.174 |
| S1 core PCE contracts vs Kalshi | day5 | main | 0.000 | 0.000 | 41.147 | 3.697 | 2.487 |
| S1 core PCE contracts vs Kalshi | day5 | main | 0.250 | 0.024 | 34.659 | 3.727 | 2.487 |
| S1 core PCE contracts vs Kalshi | day5 | main | 0.500 | 0.047 | 20.658 | 1.747 | 2.964 |
| S1 core PCE contracts vs Kalshi | day5 | main | 0.750 | 0.071 | 4.600 | 0.353 | 7.066 |
| S1 core PCE contracts vs Kalshi | day5 | main | 1.000 | 0.094 | -11.265 | -0.672 | 16.842 |
| S1 core PCE contracts vs Kalshi | day5 | main | 1.250 | 0.118 | -10.559 | -0.743 | 14.341 |
| S1 core PCE contracts vs Kalshi | day5 | main | 1.500 | 0.141 | -15.258 | -1.390 | 16.007 |
| S1 core PCE contracts vs Kalshi | day5 | main | 2.000 | 0.188 | -13.537 | -1.311 | 13.537 |
| S1 core PCE contracts vs Kalshi | day5 | FSBI | 0.000 | 0.000 | 41.147 | 3.697 | 2.487 |
| S1 core PCE contracts vs Kalshi | day5 | FSBI | 0.250 | 0.025 | 29.936 | 2.795 | 2.487 |
| S1 core PCE contracts vs Kalshi | day5 | FSBI | 0.500 | 0.049 | 10.903 | 0.808 | 6.890 |
| S1 core PCE contracts vs Kalshi | day5 | FSBI | 0.750 | 0.074 | 2.057 | 0.168 | 11.648 |
| S1 core PCE contracts vs Kalshi | day5 | FSBI | 1.000 | 0.099 | -2.263 | -0.094 | 10.725 |
| S1 core PCE contracts vs Kalshi | day5 | FSBI | 1.250 | 0.123 | -10.813 | -0.878 | 15.512 |
| S1 core PCE contracts vs Kalshi | day5 | FSBI | 1.500 | 0.148 | -6.517 | -0.637 | 11.216 |
| S1 core PCE contracts vs Kalshi | day5 | FSBI | 2.000 | 0.197 | -12.523 | -1.310 | 17.222 |
| S3 sector tilt | XLY-XLP | main | 0.000 | 0.000 | -3.069 | -0.080 | 9.140 |
| S3 sector tilt | XLY-XLP | main | 0.250 | 0.034 | 1.132 | 0.104 | 9.140 |
| S3 sector tilt | XLY-XLP | main | 0.500 | 0.068 | 8.978 | 0.430 | 9.140 |
| S3 sector tilt | XLY-XLP | main | 0.750 | 0.103 | 8.978 | 0.430 | 9.140 |
| S3 sector tilt | XLY-XLP | main | 1.000 | 0.137 | 8.978 | 0.430 | 9.140 |
| S3 sector tilt | XLY-XLP | main | 1.250 | 0.171 | 16.762 | 0.739 | 5.180 |
| S3 sector tilt | XLY-XLP | main | 1.500 | 0.205 | -2.450 | -0.048 | 12.299 |
| S3 sector tilt | XLY-XLP | main | 2.000 | 0.274 | -16.071 | -0.703 | 16.675 |
| S3 sector tilt | XLY-XLP | FSBI | 0.000 | 0.000 | -3.069 | -0.080 | 9.140 |
| S3 sector tilt | XLY-XLP | FSBI | 0.250 | 0.050 | 20.707 | 0.917 | 5.398 |
| S3 sector tilt | XLY-XLP | FSBI | 0.500 | 0.101 | 23.851 | 1.043 | 7.343 |
| S3 sector tilt | XLY-XLP | FSBI | 0.750 | 0.151 | 22.861 | 1.000 | 8.298 |
| S3 sector tilt | XLY-XLP | FSBI | 1.000 | 0.202 | 31.987 | 1.376 | 4.415 |
| S3 sector tilt | XLY-XLP | FSBI | 1.250 | 0.252 | 31.987 | 1.376 | 4.415 |
| S3 sector tilt | XLY-XLP | FSBI | 1.500 | 0.303 | 31.987 | 1.376 | 4.415 |
| S3 sector tilt | XLY-XLP | FSBI | 2.000 | 0.404 | 41.112 | 1.766 | 4.415 |
| S3 sector tilt | XRT-XLP | main | 0.000 | 0.000 | 5.048 | 0.265 | 7.355 |
| S3 sector tilt | XRT-XLP | main | 0.250 | 0.034 | 10.512 | 0.485 | 7.355 |
| S3 sector tilt | XRT-XLP | main | 0.500 | 0.068 | 15.550 | 0.682 | 7.355 |
| S3 sector tilt | XRT-XLP | main | 0.750 | 0.103 | 15.550 | 0.682 | 7.355 |
| S3 sector tilt | XRT-XLP | main | 1.000 | 0.137 | 15.550 | 0.682 | 7.355 |
| S3 sector tilt | XRT-XLP | main | 1.250 | 0.171 | 11.940 | 0.538 | 8.192 |
| S3 sector tilt | XRT-XLP | main | 1.500 | 0.205 | -1.052 | 0.012 | 16.716 |
| S3 sector tilt | XRT-XLP | main | 2.000 | 0.274 | -18.395 | -0.811 | 26.314 |
| S3 sector tilt | XRT-XLP | FSBI | 0.000 | 0.000 | 5.048 | 0.265 | 7.355 |
| S3 sector tilt | XRT-XLP | FSBI | 0.250 | 0.050 | 30.218 | 1.308 | 5.492 |
| S3 sector tilt | XRT-XLP | FSBI | 0.500 | 0.101 | 25.735 | 1.123 | 6.092 |
| S3 sector tilt | XRT-XLP | FSBI | 0.750 | 0.151 | 18.593 | 0.830 | 10.018 |
| S3 sector tilt | XRT-XLP | FSBI | 1.000 | 0.202 | 35.292 | 1.431 | 4.693 |
| S3 sector tilt | XRT-XLP | FSBI | 1.250 | 0.252 | 35.292 | 1.431 | 4.693 |
| S3 sector tilt | XRT-XLP | FSBI | 1.500 | 0.303 | 35.292 | 1.431 | 4.693 |
| S3 sector tilt | XRT-XLP | FSBI | 2.000 | 0.404 | 45.552 | 1.847 | 4.693 |

## 4. Scenarios

| strategy | case | arm | scenario | cum_return_pct | sharpe | max_drawdown_pct |
|---|---|---|---|---|---|---|
| S1 core PCE contracts vs Kalshi | day19 | main | base | 1.24 | 0.13 | 6.70 |
| S1 core PCE contracts vs Kalshi | day19 | main | optimistic PCE: errors halved (lambda 0.5) | -6.11 | -0.41 | 11.85 |
| S1 core PCE contracts vs Kalshi | day19 | main | pessimistic PCE: errors +50% (lambda 1.5) | -7.76 | -0.64 | 15.50 |
| S1 core PCE contracts vs Kalshi | day19 | main | fee rate 0.10 (base 0.07) | 0.66 | 0.09 | 6.85 |
| S1 core PCE contracts vs Kalshi | day19 | main | Kalshi spread +1c each side | 0.16 | 0.05 | 7.04 |
| S1 core PCE contracts vs Kalshi | day19 | FSBI | base | 2.03 | 0.21 | 7.12 |
| S1 core PCE contracts vs Kalshi | day19 | FSBI | optimistic PCE: errors halved (lambda 0.5) | 3.02 | 0.26 | 9.24 |
| S1 core PCE contracts vs Kalshi | day19 | FSBI | pessimistic PCE: errors +50% (lambda 1.5) | -6.36 | -0.54 | 14.17 |
| S1 core PCE contracts vs Kalshi | day19 | FSBI | fee rate 0.10 (base 0.07) | 1.47 | 0.16 | 7.27 |
| S1 core PCE contracts vs Kalshi | day19 | FSBI | Kalshi spread +1c each side | 1.07 | 0.13 | 7.40 |
| S1 core PCE contracts vs Kalshi | day5 | main | base | -11.27 | -0.67 | 16.84 |
| S1 core PCE contracts vs Kalshi | day5 | main | optimistic PCE: errors halved (lambda 0.5) | 20.66 | 1.75 | 2.96 |
| S1 core PCE contracts vs Kalshi | day5 | main | pessimistic PCE: errors +50% (lambda 1.5) | -15.26 | -1.39 | 16.01 |
| S1 core PCE contracts vs Kalshi | day5 | main | fee rate 0.10 (base 0.07) | -11.81 | -0.71 | 17.27 |
| S1 core PCE contracts vs Kalshi | day5 | main | Kalshi spread +1c each side | -12.12 | -0.73 | 17.49 |
| S1 core PCE contracts vs Kalshi | day5 | FSBI | base | -2.26 | -0.09 | 10.72 |
| S1 core PCE contracts vs Kalshi | day5 | FSBI | optimistic PCE: errors halved (lambda 0.5) | 10.90 | 0.81 | 6.89 |
| S1 core PCE contracts vs Kalshi | day5 | FSBI | pessimistic PCE: errors +50% (lambda 1.5) | -6.52 | -0.64 | 11.22 |
| S1 core PCE contracts vs Kalshi | day5 | FSBI | fee rate 0.10 (base 0.07) | -2.85 | -0.13 | 10.90 |
| S1 core PCE contracts vs Kalshi | day5 | FSBI | Kalshi spread +1c each side | -3.17 | -0.15 | 10.97 |
| S3 sector tilt | XLY-XLP | main | base | 8.98 | 0.43 | 9.14 |
| S3 sector tilt | XLY-XLP | main | optimistic PCE: errors halved (lambda 0.5) | 8.98 | 0.43 | 9.14 |
| S3 sector tilt | XLY-XLP | main | pessimistic PCE: errors +50% (lambda 1.5) | -2.45 | -0.05 | 12.30 |
| S3 sector tilt | XLY-XLP | main | costs 0 bps per leg | 10.11 | 0.47 | 8.87 |
| S3 sector tilt | XLY-XLP | main | costs 10 bps per leg | 7.86 | 0.39 | 9.41 |
| S3 sector tilt | XLY-XLP | main | costs 20 bps per leg | 5.65 | 0.30 | 9.94 |
| S3 sector tilt | XLY-XLP | main | stops off | 10.08 | 0.48 | 8.22 |
| S3 sector tilt | XLY-XLP | main | vol target 5% | 5.21 | 0.48 | 4.11 |
| S3 sector tilt | XLY-XLP | FSBI | base | 31.99 | 1.38 | 4.42 |
| S3 sector tilt | XLY-XLP | FSBI | optimistic PCE: errors halved (lambda 0.5) | 23.85 | 1.04 | 7.34 |
| S3 sector tilt | XLY-XLP | FSBI | pessimistic PCE: errors +50% (lambda 1.5) | 31.99 | 1.38 | 4.42 |
| S3 sector tilt | XLY-XLP | FSBI | costs 0 bps per leg | 33.07 | 1.41 | 4.41 |
| S3 sector tilt | XLY-XLP | FSBI | costs 10 bps per leg | 30.92 | 1.34 | 4.42 |
| S3 sector tilt | XLY-XLP | FSBI | costs 20 bps per leg | 28.80 | 1.27 | 4.44 |
| S3 sector tilt | XLY-XLP | FSBI | stops off | 31.99 | 1.38 | 4.42 |
| S3 sector tilt | XLY-XLP | FSBI | vol target 5% | 15.21 | 1.38 | 2.20 |
| S3 sector tilt | XRT-XLP | main | base | 15.55 | 0.68 | 7.36 |
| S3 sector tilt | XRT-XLP | main | optimistic PCE: errors halved (lambda 0.5) | 15.55 | 0.68 | 7.36 |
| S3 sector tilt | XRT-XLP | main | pessimistic PCE: errors +50% (lambda 1.5) | -1.05 | 0.01 | 16.72 |
| S3 sector tilt | XRT-XLP | main | costs 0 bps per leg | 16.90 | 0.73 | 7.30 |
| S3 sector tilt | XRT-XLP | main | costs 10 bps per leg | 14.21 | 0.63 | 7.41 |
| S3 sector tilt | XRT-XLP | main | costs 20 bps per leg | 11.57 | 0.53 | 7.71 |
| S3 sector tilt | XRT-XLP | main | stops off | 15.62 | 0.68 | 7.29 |
| S3 sector tilt | XRT-XLP | main | vol target 5% | 7.82 | 0.67 | 3.70 |
| S3 sector tilt | XRT-XLP | FSBI | base | 35.29 | 1.43 | 4.69 |
| S3 sector tilt | XRT-XLP | FSBI | optimistic PCE: errors halved (lambda 0.5) | 25.74 | 1.12 | 6.09 |
| S3 sector tilt | XRT-XLP | FSBI | pessimistic PCE: errors +50% (lambda 1.5) | 35.29 | 1.43 | 4.69 |
| S3 sector tilt | XRT-XLP | FSBI | costs 0 bps per leg | 36.41 | 1.46 | 4.69 |
| S3 sector tilt | XRT-XLP | FSBI | costs 10 bps per leg | 34.19 | 1.40 | 4.69 |
| S3 sector tilt | XRT-XLP | FSBI | costs 20 bps per leg | 32.00 | 1.34 | 4.69 |
| S3 sector tilt | XRT-XLP | FSBI | stops off | 35.29 | 1.43 | 4.69 |
| S3 sector tilt | XRT-XLP | FSBI | vol target 5% | 16.63 | 1.43 | 2.37 |

## 5. Checks

| check | passed | detail |
|---|---|---|
| S1 day19 main: rebuilt return equals p4_02 | True | 1.239 vs 1.239 |
| S1 day19 FSBI: rebuilt return equals p4_02 | True | 2.032 vs 2.032 |
| S1 day19 mean: rebuilt return equals p4_02 | True | 1.239 vs 1.239 |
| S1 day5 main: rebuilt return equals p4_02 | True | -11.265 vs -11.265 |
| S1 day5 FSBI: rebuilt return equals p4_02 | True | -2.263 vs -2.263 |
| S1 day5 mean: rebuilt return equals p4_02 | True | -11.265 vs -11.265 |
| S4C CPI MoM main: rebuilt return equals p4b_06 | True | -10.067 vs -10.067 |
| S4C CPI MoM FSBI: rebuilt return equals p4b_06 | True | -10.067 vs -10.067 |
| S4C CPI MoM mean: rebuilt return equals p4b_06 | True | -12.279 vs -12.279 |
| S4C Core CPI MoM main: rebuilt return equals p4b_06 | True | 6.259 vs 6.259 |
| S4C Core CPI MoM FSBI: rebuilt return equals p4b_06 | True | 5.927 vs 5.927 |
| S4C Core CPI MoM mean: rebuilt return equals p4b_06 | True | 5.746 vs 5.746 |
| S3 XLY-XLP main: recomputed return equals p4_06 | True | 8.978 vs 8.978 |
| S3 XLY-XLP FSBI: recomputed return equals p4_06 | True | 31.987 vs 31.987 |
| S3 XLY-XLP public Lasso: recomputed return equals p4_06 | True | 8.978 vs 8.978 |
| S3 XLY-XLP always long: recomputed return equals p4_06 | True | 2.904 vs 2.904 |
| S3 XRT-XLP main: recomputed return equals p4_06 | True | 15.550 vs 15.550 |
| S3 XRT-XLP FSBI: recomputed return equals p4_06 | True | 35.292 vs 35.292 |
| S3 XRT-XLP public Lasso: recomputed return equals p4_06 | True | 15.550 vs 15.550 |
| S3 XRT-XLP always long: recomputed return equals p4_06 | True | -2.503 vs -2.503 |
| S5 retail: XRT-SPY: rebuilt return equals p4c_02 | True | -8.826 vs -8.826 |
| S5 total: XLY-XLP: rebuilt return equals p4c_02 | True | 5.081 vs 5.081 |
| S5 construction: XHB-SPY: rebuilt return equals p4c_02 | True | -5.173 vs -5.173 |
| S5 construction: ITB-SPY: rebuilt return equals p4c_02 | True | -1.034 vs -1.034 |
| Track C: rebuilt simple return equals rc_03 | True | -1.397 vs -1.397 |
| Track B: rebuilt mean net bps equals rb_03 | True | -13.142 vs -13.142 |
| S3 Monte Carlo main: every month's error pool uses months <= t - 2 only | True | smallest pool 12 |
| S3 Monte Carlo FSBI: every month's error pool uses months <= t - 2 only | True | smallest pool 12 |
| S1 day19 main: scenario base run equals the Phase 4 return | True | 1.239 |
| S1 day19 FSBI: scenario base run equals the Phase 4 return | True | 2.032 |
| S1 day5 main: scenario base run equals the Phase 4 return | True | -11.265 |
| S1 day5 FSBI: scenario base run equals the Phase 4 return | True | -2.263 |
| S3 XLY-XLP main: scenario base run equals the comparison row | True | 8.978 |
| S3 XLY-XLP FSBI: scenario base run equals the comparison row | True | 31.987 |
| S3 XRT-XLP main: scenario base run equals the comparison row | True | 15.550 |
| S3 XRT-XLP FSBI: scenario base run equals the comparison row | True | 35.292 |
| S3: returns up to a month don't change when every later forecast is scrambled | True | the last month's exit depends on the next entry date only |
| brief's standard: the Holm family is every scored row | True | 20 rows |
| no oracle row in the comparison | True |  |
