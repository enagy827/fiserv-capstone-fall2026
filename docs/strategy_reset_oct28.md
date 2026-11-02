# Strategy reset (Oct 28, 2026)

Vidhi, with Claude. The full write-up, with the history of every test so far, is the team doc "Fiserv capstone: strategy reset (Oct 28)" (https://claude.ai/artifact/2raqj29Yo185oSV2Qemdii). This file is the short version for the repo. A suggestion, outside Fiserv's 7-phase outline.

## Why

Phases 2 to 4, the Oct 13 redo and the bonus phase tested FSBI against headline CPI and PCE in more than 20 ways; none passed (`CLAUDE.md` sections 6 to 6d). Three reasons:
1. Headline FSBI is spending (price × quantity); CPI is price only.
2. Headline CPI is the most-forecast number in finance; Kalshi is 2 to 3 times as accurate as our models.
3. About 80 months of history, with no data before 2019, can't separate a 10% improvement from noise.

## New facts (Oct 28)

- Fiserv's methodology note says the inflation-adjusted FSBI is deflated with the **Cleveland Fed CPI nowcast** on release day, so the implied price test (spec 12.4) is closed: on the 1st it is the nowcast, not Fiserv information.
- **Average ticket** (sales / transactions) is reported by Fiserv by sector every month and was never tested here. National ticket MoM vs CPI MoM: ρ = 0.00 (mix swamps price), so the test is sector-level.

## The three tracks (rules: `docs/phase4_spec.md` section 13)

| Track | Question | Script |
|---|---|---|
| A | Does sector ticket predict the matching CPI component before CPI? (7 pairs pooled, gasoline as positive control) | `src/reset_track_a_price_pulse.py` |
| C | Do Kalshi inflation longshots win less often than their price, and does selling them pay after fees? | `src/reset_track_c_longshot.py` |
| B | Does FSBI restaurant traffic and ticket predict restaurant chains' earnings reactions? | not built; waits on Fiserv's OK |

## How to run

```
# Track C: needs data/market/2026-10-08/ and data/market/2026-10-13/ (team Drive)
python src/reset_track_c_longshot.py --market-dirs data/market/2026-10-08 data/market/2026-10-13
# Track A: pull 9 CPI-U components (FRED key optional), then run
python src/reset_track_a_price_pulse.py pull
python src/reset_track_a_price_pulse.py run --cpi-dir data/fred_raw/<today>_reset
```

Outputs: `reports/tables/rc_*.csv`, `reports/rc_results_summary.md`, `reports/tables/ra_*.csv`, `reports/ra_results_summary.md`.
