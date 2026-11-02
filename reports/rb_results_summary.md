# Track B: FSBI sector acceleration and earnings reactions (auto-generated)

Events: 1360 (primary), 81 firms, 17 quarters. Verdict: **no pass (2/5)**

- 1 permutation p < 0.10 (slope > 0): no
- 2 mean net P&L > 0, P(loss) < 0.20: no
- 3 positive in both halves: no
- 4 corr > 0 in >= half of sectors (>= 10 events): yes
- 5 EPS-surprise slope > 0: yes

## Tests

| sample                   |   events |   firms |   quarters |   slope_ar_per_pp |   perm_p |   slope_surprise |   n_surprise |
|:-------------------------|---------:|--------:|-----------:|------------------:|---------:|-----------------:|-------------:|
| primary (Jul 2022 on)    |     1360 |      81 |         17 |            0.0001 |   0.3816 |           0.4059 |         1356 |
| robustness (Jan 2021 on) |     1839 |      81 |         23 |           -0.0002 |   0.881  |          -0.2105 |         1834 |

## Strategy

| label                                        |   trades |   quarters |   mean_net_bps |   hit_rate |   t_stat |   quarter_sharpe_ann |   p_loss |   first_half_bps |   second_half_bps |
|:---------------------------------------------|---------:|-----------:|---------------:|-----------:|---------:|---------------------:|---------:|-----------------:|------------------:|
| primary (Jul 2022 on): FSBI signal           |     1360 |         17 |        -13.142 |      0.495 |   -0.464 |               -0.209 |    0.66  |           10.068 |           -36.353 |
| primary (Jul 2022 on): always long vs SPY    |     1360 |         17 |        -33.154 |      0.466 |   -1.17  |               -0.494 |    0.851 |           -8.372 |           -57.935 |
| robustness (Jan 2021 on): FSBI signal        |     1839 |         23 |        -24.176 |      0.488 |   -1.042 |               -0.408 |    0.838 |          -19.125 |           -29.232 |
| robustness (Jan 2021 on): always long vs SPY |     1839 |         23 |        -27.679 |      0.472 |   -1.193 |               -0.464 |    0.873 |          -27.57  |           -27.787 |

## By sector (primary)

| sector   |   events |   corr_signal_ar |   mean_ar_bps |
|:---------|---------:|-----------------:|--------------:|
| 441      |      170 |           -0.033 |      -112.226 |
| 444      |       68 |            0.168 |        -5.977 |
| 445      |       68 |            0.068 |        37.237 |
| 449      |       84 |           -0.019 |        36.074 |
| 455      |      134 |           -0.037 |       -97.395 |
| 456      |       34 |           -0.451 |        88.366 |
| 457      |       49 |            0.077 |        44.382 |
| 458      |      187 |            0.119 |       170.25  |
| 459      |       67 |           -0.197 |       228.464 |
| 71X      |       68 |            0.084 |      -222.865 |
| 721      |       85 |           -0.033 |       -45.014 |
| 722      |      270 |            0.008 |        56.233 |
| 811      |       51 |            0.246 |      -216.297 |
| 812      |       25 |           -0.175 |       -48.364 |