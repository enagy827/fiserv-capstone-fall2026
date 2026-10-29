# Track A: FSBI price pulse (auto-generated)

Verdict: **no pass (1/5)**

- pooled DM p < 0.10, FSBI better: no
- better on the Jul 2024 hold-out: no
- better with the pandemic dummy: no
- better in >= 5 of 6 pairs: no
- gas control: >= 20% lower RMSE: yes

## Pooled results

| test                           |   months |   rmse_base |   rmse_fsbi |   dm_stat |   dm_p |   pairs_better |
|:-------------------------------|---------:|------------:|------------:|----------:|-------:|---------------:|
| primary (6 pairs, Jul 2023 on) |       33 |      1.2625 |      1.2549 |   -0.4619 | 0.6473 |              3 |
| hold-out (Jul 2024 on)         |       21 |      1.2466 |      1.2587 |    0.6251 | 0.539  |              1 |
| pandemic dummy                 |       33 |      1.2665 |      1.3169 |    2.0978 | 0.0439 |              1 |
| gas control                    |       36 |      6.9865 |      3.5151 |   -2.2208 | 0.0329 |              1 |

## Per pair (primary)

| pair          |   rmse_base |   rmse_fsbi |   change_pct |
|:--------------|------------:|------------:|-------------:|
| apparel       |      0.6857 |      0.7068 |       3.0783 |
| auto repair   |      0.9188 |      0.9343 |       1.6888 |
| groceries     |      0.3532 |      0.4297 |      21.6858 |
| lodging       |      2.47   |      2.4338 |      -1.4637 |
| personal care |      1.4012 |      1.3827 |      -1.3206 |
| restaurants   |      0.2448 |      0.2369 |      -3.2472 |

## FSBI level used

| pair          | role    | fsbi_level              | cpi            |
|:--------------|:--------|:------------------------|:---------------|
| restaurants   | primary | subsector               | CUUR0000SEFV   |
| personal care | primary | subsector               | CUUR0000SEGD   |
| auto repair   | primary | subsector               | CUUR0000SETD   |
| lodging       | primary | subsector               | CUUR0000SEHB   |
| recreation    | primary | dropped (no CPI series) | CUUR0000SERF02 |
| apparel       | primary | subsector               | CPIAPPNS       |
| groceries     | primary | subsector               | CUUR0000SAF11  |
| gasoline      | control | subsector               | CUUR0000SETB01 |

## Correlations (Jul 2022 on, descriptive only)

| pair          |   n |   corr_ticket_y |   corr_txn_y |
|:--------------|----:|----------------:|-------------:|
| apparel       |  48 |           0.179 |       -0.321 |
| auto repair   |  48 |          -0.012 |       -0.006 |
| gasoline      |  50 |           0.919 |        0.456 |
| groceries     |  48 |          -0.017 |        0.036 |
| lodging       |  48 |           0.35  |        0.404 |
| personal care |  48 |          -0.203 |       -0.092 |
| restaurants   |  48 |          -0.061 |       -0.134 |