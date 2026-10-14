# Data quality report

Generated 2026-09-24 by `src/build_docs.py`. All numbers come from the files in `data/`.

## 1. Coverage

- National monthly table: 92 months, Jan 2019 to Aug 2026; 32 columns.
- FSBI panel: 2,016 series; 1,181 are full length (92 months) and not duplicates, which is the cleanest set for modeling.
- FRED: 15 series pulled on 2026-09-24; latest month common to all monthly series is July 2026 (the series that stop there are PCE, PCEPI, PCEPILFE, UMCSENT, PCEDG, PCEND, PCES, PCEC96).
- GDP: 30 quarters.
- NAICS 6 industry detail is only a US-only sample for April to September 2025 (not in the dataset).

## 2. Validation

`src/validate.py`: **47 checks passed, 0 failed**, 0 skipped. Full list in `data/processed/validation_report.csv`. Areas: keys, coverage, blanks, growth-rate recompute, comparison with the raw files, feature dictionary, secrets, scaling self-test.

| area | PASS |
|---|---|
| blanks | 7 |
| coverage | 6 |
| features | 9 |
| keys | 10 |
| raw | 5 |
| recompute | 2 |
| scaling | 6 |
| secrets | 2 |

The web spot check (5 values per series against the FSBI and FRED sites) needs a person: use `data/processed/spot_check_sample.csv`. **Status: not yet done by hand.**

## 3. Missing values and placeholders

| issue | cells |
|---|---|
| missing_in_source | 3 |
| not_yet_published | 8 |
| placeholder_zero_set_to_missing | 78 |

- **placeholder_zero_set_to_missing:** Fiserv reports 0.0 where a growth rate cannot exist yet (all of 2019 YoY; the first month's MoM). These were set to blank.
- **missing_in_source:** October 2025 is blank in FRED for CPI, core CPI and unemployment (no BLS release during the federal shutdown). Left blank and flagged. FSBI has a value for that month, and its real index shows one too, which suggests Fiserv filled the CPI gap itself (to confirm with Fiserv).
- **not_yet_published:** August 2026 for PCE and its components and consumer sentiment.

Granular panel:

| item | count |
|---|---|
| placeholder_mom_first_month_set_missing | 11398 |
| placeholder_yoy_2019_set_missing | 137508 |
| duplicate_subsector_series | 393 |
| gap_rows_added_inside_series | 6189 |
| observed_rows_with_blank_sales_index_sa | 90 |
| flag_outlier_z_rows | 17706 |
| flag_extreme_abs_rows | 12355 |
| flag_outlier_z_rows_inside_pandemic_window | 15816 |
| flag_outlier_z_rows_outside_pandemic_window | 1890 |
| flag_extreme_abs_rows_inside_pandemic_window | 9712 |
| flag_extreme_abs_rows_outside_pandemic_window | 2643 |
| series_total | 2016 |
| series_full_92_months | 1407 |
| series_usable_full_not_duplicate | 1181 |
| series_starting_after_first_month | 116 |
| series_ending_before_last_month | 215 |
| series_with_gaps_inside | 523 |

## 4. Panel structure

The panel is sparse: of 2,016 series, 1,407 have all 92 months, 116 start after January 2019, 215 end before August 2026 and 523 have months missing in the middle. Gaps are shown as explicit blank rows (`row_status = gap`). 393 sub-sector series are exact copies of their sector series and are flagged, not removed.

## 5. Outliers

Flags mark unusual values, not confirmed errors, and no value was changed. The robust-z rule flags 17,706 rows and the absolute rule 12,355, but most fall in the pandemic window (z rule: 15,816 inside vs 1,890 outside; absolute rule: 9,712 vs 2,643). Those are mostly real movements and base effects. Phase 2 decides the treatment.

## 6. Publication timing and revisions

| series_id | basis | n | min | median | max |
|---|---|---|---|---|---|
| CPIAUCSL | observed_first_release | 91 | 10 | 12 | 24 |
| CPILFESL | observed_first_release | 91 | 10 | 12 | 24 |
| FEDFUNDS | assumed | 92 | 1 | 1 | 1 |
| FSBI | confirmed_by_fiserv | 92 | 1 | 1 | 1 |
| GS10 | assumed | 92 | 1 | 1 | 1 |
| PCE | observed_first_release | 91 | 20 | 29 | 83 |
| PCEC96 | observed_first_release | 91 | 20 | 29 | 83 |
| PCEDG | observed_first_release | 91 | 20 | 29 | 83 |
| PCEND | observed_first_release | 91 | 20 | 29 | 83 |
| PCEPI | observed_first_release | 91 | 20 | 29 | 83 |
| PCEPILFE | observed_first_release | 91 | 20 | 29 | 83 |
| PCES | observed_first_release | 91 | 20 | 29 | 83 |
| RSAFS | observed_first_release | 92 | 13 | 16 | 56 |
| UMCSENT | assumed | 91 | 28 | 28 | 28 |
| UNRATE | observed_first_release | 91 | 1 | 5 | 51 |

The longest lags (PCE, unemployment, retail sales) coincide with government shutdowns, for example autumn 2025.

Revisions to the monthly % change (first published vs today's value):

| series | months | median abs revision (pp) | share of months revised by more than 0.05 pp | largest (pp) |
|---|---|---|---|---|
| CPIAUCSL | 89 | 0.038 | 0.393 | 0.220 |
| CPILFESL | 89 | 0.030 | 0.315 | 0.127 |
| PCE | 90 | 0.140 | 0.811 | 2.296 |
| PCEPI | 90 | 0.032 | 0.378 | 0.172 |
| PCEPILFE | 90 | 0.034 | 0.389 | 0.140 |

Because targets are revised, the modeling target has to be chosen deliberately: first release (what a live forecast is scored on) or latest data. Both are provided.

## 7. The FSBI real index is deflated with CPI

The implied price index (nominal / real x 100) has YoY within 0.15 pp of CPI (all items, SA) in all 79 months (mean gap +0.002 pp), but tracks PCEPI much less closely (standard deviation of the gap 0.58 pp vs 0.05 pp for CPI). So the real-sales index for month t contains CPI for month t. In the day-5 CPI forecast table those features are flagged `leakage_risk = high` and excluded from the baseline; at day 19 CPI(t) is public and they are redundant with the CPI feature rather than leaking. Confirm with Fiserv when the real index is published and what it uses before CPI is out.

## 8. Feature tables

| table | columns | features | in baseline | flagged high leakage | using SA FSBI | months with first target |
|---|---|---|---|---|---|---|
| features_cpi_day05 | 152 | 141 | 131 | 10 | 76 | 89 |
| features_pce_day19 | 160 | 145 | 145 | 0 | 76 | 90 |

- features_cpi_day05: candidate features vs rows: 131 baseline features; 65 months where every one is present (about 74 usable months) -> about 0.6 rows per feature
- features_cpi_day05: feature pairs with |correlation| >= 0.95: 80 pairs in 16 groups; keeping one feature per group would leave 86 of 131 features
- features_pce_day19: candidate features vs rows: 145 baseline features; 64 months where every one is present (about 75 usable months) -> about 0.5 rows per feature
- features_pce_day19: feature pairs with |correlation| >= 0.95: 98 pairs in 18 groups; keeping one feature per group would leave 94 of 145 features

**Roughly 130 to 145 candidate features for about 75 usable months.** The feature set must be cut or regularized in Phase 3, inside cross-validation. Nothing has been dropped in Phase 1.

## 9. Known limitations

1. **Restated history.** Fiserv rebuilt the index in December 2025 (NAICS 6 detail, new bias controls, sharper seasonal adjustment). Our file is the restated history, not what was published in real time. Seasonal adjustment also rewrites history whenever factors are re-estimated. Backtests on SA features may be too optimistic; NSA YoY features are included as a check.
2. **Assumed publication lags** remain for consumer sentiment (28), fed funds and the 10-year yield (1). Everything else is measured from FRED's archive. FSBI's release on the 1st of the following month was confirmed by Fiserv on Sep 25, 2026.
3. **Short history for the outcomes:** about 75 usable months (April 2020 onward for complete FSBI features), of which 2020 to 2022 are pandemic-distorted.
4. **Breadth features are equal-weighted** across the 50 states; no sales weights are available.
5. **No NAICS 6 history** beyond a six-month US sample.
6. **Real-index timing unconfirmed** (see section 7).
7. **Release dates for GDP** follow the archive; later GDP revisions are captured only through the vintage file.

## 10. Questions for Fiserv

1. Is SpendTrend available to us, in what format and for what dates?
2. When is the real FSBI for a month published, which deflator does it use, and is it revised? What does it use for the latest month before CPI is out, and how was October 2025 filled?
3. What is the latest month available and the usual publication day?
4. Any terms of use or citation requirements?
5. Is the 2006 history extension live, and is NAICS 6 available with full history?
