# Second look at Parts 1 to 3 and the bonus phase (Oct 14, 2026)

Vidhi, with Claude. A fresh review of the code and conclusions built on Oct 13 (`src/run_phase4b_cpi.py`, `src/sector_window.py`, the `p3_cpi_*` run, the bonus notebook's verdict table), as the handoff asked for before Friday. Reviewed from the code and the committed tables; **nothing was re-run on the real data** (the data isn't in this workspace), so this checks logic and internal consistency, not reproduction.

## Verdict

**No error found that changes any conclusion.** The timing rules, leakage checks and multiple-testing adjustments match `docs/phase4_spec.md` section 12. A few things should be said more clearly in the report and deck; one small inconsistency is worth noting.

## What was checked and holds

- **Part 1 and Part 2 use the same CPI model.** The main-arm Lasso forecasts in `p4b_04` equal Part 2's Lasso on history plus public data (`p3_cpi_predictions`, pandemic excluded) on all 36 months (max difference 0). The small RMSE gap between `modeling_report.md` section 9 (0.226) and `p4b_04` (0.224) is only coverage: Part 2 scores 35 like-for-like months, `p4b_04` has 36.
- **Timing (Part 1).** Test A prices on the 2nd (FSBI out on the 1st), test B ends the day before the CPI release from the observed release calendar, test C trades on day 5 as the day-5 feature table assumes. Day-5 features use month t − 1 CPI and retail sales, both public by then. The checks in `p4b_09` cover each of these.
- **Settlement.** Part 1 pays on Kalshi's recorded result and our rounding rule matches it on all 941 settled CPI and core CPI contracts (`p4b_01`).
- **Part 3.** Entry is the first trading day on or after the 2nd; exit is the last trading day strictly before the CPI release; the signal uses only months t − 12 to t − 1 for its baseline; random timing keeps the number of longs fixed; Holm runs across the 3 primary pairs. All as in spec 12.4.
- **Bonus phase.** The Holm-adjusted p-values in `pb_00` recompute from the raw p-values (lowest adjusted 0.79).

## Things to say more clearly

1. **On CPI the FSBI arm is the main arm.** Both make the same 23 trades (same months, strikes, sides and sizes; `p4b_05`), so their P&L is identical. The forecasts differ slightly (RMSE 0.244 vs 0.240) but never enough to change a trade. Say "adding FSBI didn't change a single trade", which is stronger than "no edge".
2. **Why CPI contracts lose.** Every arm mostly buys cheap tail contracts (average price 17¢) and wins 9% of them. Our predictive spread comes from our own past errors (RMSE about 0.24), so the model sees value in tail outcomes that Kalshi, about 2.6 times as accurate, correctly prices low. That is the mechanism behind the −10%, and it's a good one-line explanation for Fiserv.
3. **Core CPI +6% is three trades.** The main, FSBI and mean arms' gains come mostly from the same two or three contracts at the 0.2% strike (Aug 2024, Feb 2025, Apr 2025, Mar 2026). The no-skill mean arm makes +5.7%. Not skill, as the report already says; the deck should show the mean arm next to it.
4. **State the window with every RMSE.** The CPI Lasso is 0.224 over Jul 2023 to Aug 2026 but 0.240 over the 23 trading events from Aug 2024. Both are right; quoting them without windows will look inconsistent.

## Small inconsistency (no effect on conclusions)

- **Rounded vs unrounded print in the release-day checks.** Part 1 measures the surprise as the rounded print (as Kalshi settles) minus the Kalshi-implied mean, which is the expected rounded print. The original PCE release check (`src/release_check.py`, `p4_08`) uses the unrounded first release instead, which adds up to ±0.05 pp of noise to a surprise whose typical size is 0.04 pp. Its conclusion (all p ≥ 0.49) is unlikely to change, but the new CPI check (`src/release_check_cpi.py`) uses the rounded print, and the PCE check could be aligned when Phase 4 is re-run.

## Known limitations, already disclosed, worth repeating on Friday

- FSBI values are today's revised history (restated Dec 2025), not what was published on each 2nd. This biases every test toward FSBI, so the negative result is conservative.
- Tests A and B are Holm-adjusted within each test (4 each); across A, B, C and Part 3 there are more tests in total. Nothing is close to significant, so this doesn't matter here, but it would if a result were borderline.
- Transactions MoM was pre-registered as a signal partly because of an unregistered bonus-phase result (spec 12, opening paragraph). It failed anyway.

## Not checked

- Re-running any script on the real data (needs the team Drive's `data/` folder).
- The bonus phase's regional CPI test beyond its verdict table (its data is still on Emma's computer).
