# Phase 4 redo, Part 3: FSBI sectors vs ETFs before CPI (auto-generated)

Produced by `python src/sector_window.py`. Rules: `docs/phase4_spec.md` section 12.4, fixed before this ran. Returns are per trade from the first trading day on or after the 2nd to the day before the CPI release, each leg 50% of equity, net of 5 bps per leg per side. `p_holm` is the random-timing p-value, Holm-adjusted across the three primary pairs (headline window only).

| pair | window | trades | total_return_pct | always_long_return_pct | sharpe_ann | max_drawdown_pct | p_loss | random_timing_pctile | p_holm | verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| retail: XRT-SPY | headline (Jul 2022 on) | 49 | -8.826 | -10.747 | -0.446 | 12.901 | 0.864 | 32.640 | 0.873 | no edge (2/5 criteria) |
| retail: XRT-SPY | Strategy 3 window (Aug 2024 - Jul 2026) | 23 | -4.843 | -4.323 | -0.569 | 6.481 | 0.862 | 35.780 |  | robustness: no edge (1/5 criteria) |
| retail: XRT-SPY | full sample | 62 | -13.184 | -14.495 | -0.552 | 16.476 | 0.941 | 23.720 |  | robustness: no edge (2/5 criteria) |
| total: XLY-XLP | headline (Jul 2022 on) | 49 | 5.081 | 9.028 | 0.238 | 10.780 | 0.348 | 86.060 | 0.418 | no edge (2/5 criteria) |
| total: XLY-XLP | Strategy 3 window (Aug 2024 - Jul 2026) | 23 | 4.887 | 4.021 | 0.403 | 8.363 | 0.287 | 78.940 |  | robustness: no edge (3/5 criteria) |
| total: XLY-XLP | full sample | 78 | -6.686 | -1.020 | -0.148 | 15.832 | 0.592 | 56.200 |  | robustness: no edge (1/5 criteria) |
| construction: XHB-SPY | headline (Jul 2022 on) | 49 | -5.173 | 3.256 | -0.207 | 9.879 | 0.753 | 56.340 | 0.873 | no edge (1/5 criteria) |
| construction: XHB-SPY | Strategy 3 window (Aug 2024 - Jul 2026) | 23 | -1.095 | 2.169 | -0.042 | 9.329 | 0.602 | 57.300 |  | robustness: no edge (1/5 criteria) |
| construction: XHB-SPY | full sample | 78 | -12.616 | 10.961 | -0.351 | 16.887 | 0.839 | 50.700 |  | robustness: no edge (1/5 criteria) |
| construction: ITB-SPY | headline (Jul 2022 on) | 49 | -1.034 | -0.725 | -0.010 | 10.300 | 0.609 | 67.020 |  | robustness: no edge (1/5 criteria) |
| construction: ITB-SPY | Strategy 3 window (Aug 2024 - Jul 2026) | 23 | 0.919 | -0.833 | 0.098 | 10.300 | 0.523 | 63.060 |  | robustness: no edge (3/5 criteria) |
| construction: ITB-SPY | full sample | 78 | -7.500 | 4.741 | -0.157 | 13.409 | 0.661 | 62.900 |  | robustness: no edge (1/5 criteria) |

## Checks

| check | passed |
|---|---|
| every entry is on or after the 2nd of the month after the target month (FSBI is out on the 1st) | True |
| every exit is a trading day strictly before that month's CPI release | True |
| no window for Oct 2025 (no CPI release during the shutdown) | True |
| the signal for a month does not change when every later FSBI value is scrambled | True |
| returns use only prices from entry to exit (recomputed from the price file) | True |

The implied price test (spec 12.4) is not run: it waits on Fiserv's answer about when the real index is published and what CPI it uses.
