# Data dictionary

Generated 2026-09-24 by `src/build_docs.py` from the files in `data/`. FSBI source folder: `FSBI_2019-01-01_to_2026-08-01`; FRED pull: `2026-09-24b`.

## Conventions

- **Dates** are the first day of the reference month (2019-01-01 means January 2019). Quarterly GDP uses the first day of the quarter.
- **Blank means missing**, never zero. Every blank in the national table is listed in `data_quality_log.csv`. Nothing is forward-filled.
- **Growth rates** are percent changes (1.5 means 1.5%), even though Fiserv's dictionary calls them 'unit change'.
- **Column naming:** `fsbi_<measure>_<idx|mom|yoy>_<sa|nsa>` for Fiserv data (measure: sales, txn, realsales). FRED series keep their FRED id in lower case.
- **Feature naming:** `_l<k>` = value k months earlier than the target month t, as known on the forecast date; `_ma<w>` = trailing w-month mean ending month t; `_chg<w>` = change over w months; `y_` = target (never a feature); `_latest` = from today's revised data, `_first` = as first published.
- **Publication delay** = days from the end of the reference month until the value is public. It decides which month a feature may use on a given forecast date.

## 1. Sources, units and publication timing

| series | description | units | adjustment | last month | publication delay |
|---|---|---|---|---|---|
| FSBI (all measures) | Fiserv Small Business Index, national and by state / metro / sector | index (Jan 2019 = ~100) and % | SA and NSA both provided | 2026-08 | 1st of the following month (confirmed by Fiserv, Sep 25, 2026); real-index timing unconfirmed |
| PCE | Personal Consumption Expenditures | Billions of Dollars | Seasonally Adjusted Annual Rate | 2026-07 | 29 days (range 20-83), observed first release |
| PCEPI | Personal Consumption Expenditures: Chain-type Price Index | Index 2017=100 | Seasonally Adjusted | 2026-07 | 29 days (range 20-83), observed first release |
| PCEPILFE | Personal Consumption Expenditures Excluding Food and Energy (Chain-Type Price Index) | Index 2017=100 | Seasonally Adjusted | 2026-07 | 29 days (range 20-83), observed first release |
| CPIAUCSL | Consumer Price Index for All Urban Consumers: All Items in U.S. City Average | Index 1982-1984=100 | Seasonally Adjusted | 2026-08 | 12 days (range 10-24), observed first release |
| CPILFESL | Consumer Price Index for All Urban Consumers: All Items Less Food and Energy in U.S. City Average | Index 1982-1984=100 | Seasonally Adjusted | 2026-08 | 12 days (range 10-24), observed first release |
| UNRATE | Unemployment Rate | Percent | Seasonally Adjusted | 2026-08 | 5 days (range 1-51), observed first release |
| UMCSENT | University of Michigan: Consumer Sentiment | Index 1966:Q1=100 | Not Seasonally Adjusted | 2026-07 | 28 days (fixed), assumed |
| RSAFS | Advance Retail Sales: Retail Trade and Food Services | Millions of Dollars | Seasonally Adjusted | 2026-08 | 16 days (range 13-56), observed first release |
| FEDFUNDS | Federal Funds Effective Rate | Percent | Not Seasonally Adjusted | 2026-08 | 1 day (fixed), assumed |
| GS10 | Market Yield on U.S. Treasury Securities at 10-Year Constant Maturity, Quoted on an Investment Basis | Percent | Not Seasonally Adjusted | 2026-08 | 1 day (fixed), assumed |
| GDPC1 | Real Gross Domestic Product | Billions of Chained 2017 Dollars | Seasonally Adjusted Annual Rate | 2026-Q2 | 28 days after quarter end (range 25-84), observed first release |
| PCEDG | Personal Consumption Expenditures: Durable Goods | Billions of Dollars | Seasonally Adjusted Annual Rate | 2026-07 | 29 days (range 20-83), observed first release |
| PCEND | Personal Consumption Expenditures: Nondurable Goods | Billions of Dollars | Seasonally Adjusted Annual Rate | 2026-07 | 29 days (range 20-83), observed first release |
| PCES | Personal Consumption Expenditures: Services | Billions of Dollars | Seasonally Adjusted Annual Rate | 2026-07 | 29 days (range 20-83), observed first release |
| PCEC96 | Real Personal Consumption Expenditures | Billions of Chained 2017 Dollars | Seasonally Adjusted Annual Rate | 2026-07 | 29 days (range 20-83), observed first release |

Where the basis is 'observed first release', the date is the first time FRED's archive (ALFRED) shows a value for that month. 'confirmed_by_fiserv' is FSBI's release on the 1st, as Fiserv told us on Sep 25, 2026. 'assumed' means a typical lag set in `src/build_monthly_national.py`.

## 2. `data/interim/monthly_national.csv`

One row per month, January 2019 to August 2026 (92 rows). US, all sectors, plus the monthly FRED series. Current (latest revised) values; use the vintage files or the feature tables for real-time values.

| column | description | unit | source | publication delay |
|---|---|---|---|---|
| fsbi_sales_idx_sa | Small Business Index sales, index level (January 2019 = about 100 at national level), seasonally adjusted | index points | Fiserv FSBI download (US / ALL / ALL) | 1st of following month (confirmed) |
| fsbi_txn_idx_sa | Small Business Index transactions, index level (January 2019 = about 100 at national level), seasonally adjusted | index points | Fiserv FSBI download (US / ALL / ALL) | 1st of following month (confirmed) |
| fsbi_sales_mom_sa | Small Business Index sales, month-over-month % change, seasonally adjusted | percent | Fiserv FSBI download (US / ALL / ALL) | 1st of following month (confirmed) |
| fsbi_sales_yoy_sa | Small Business Index sales, year-over-year % change, seasonally adjusted | percent | Fiserv FSBI download (US / ALL / ALL) | 1st of following month (confirmed) |
| fsbi_txn_mom_sa | Small Business Index transactions, month-over-month % change, seasonally adjusted | percent | Fiserv FSBI download (US / ALL / ALL) | 1st of following month (confirmed) |
| fsbi_txn_yoy_sa | Small Business Index transactions, year-over-year % change, seasonally adjusted | percent | Fiserv FSBI download (US / ALL / ALL) | 1st of following month (confirmed) |
| fsbi_sales_idx_nsa | Small Business Index sales, index level (January 2019 = about 100 at national level), not seasonally adjusted | index points | Fiserv FSBI download (US / ALL / ALL) | 1st of following month (confirmed) |
| fsbi_txn_idx_nsa | Small Business Index transactions, index level (January 2019 = about 100 at national level), not seasonally adjusted | index points | Fiserv FSBI download (US / ALL / ALL) | 1st of following month (confirmed) |
| fsbi_sales_mom_nsa | Small Business Index sales, month-over-month % change, not seasonally adjusted | percent | Fiserv FSBI download (US / ALL / ALL) | 1st of following month (confirmed) |
| fsbi_sales_yoy_nsa | Small Business Index sales, year-over-year % change, not seasonally adjusted | percent | Fiserv FSBI download (US / ALL / ALL) | 1st of following month (confirmed) |
| fsbi_txn_mom_nsa | Small Business Index transactions, month-over-month % change, not seasonally adjusted | percent | Fiserv FSBI download (US / ALL / ALL) | 1st of following month (confirmed) |
| fsbi_txn_yoy_nsa | Small Business Index transactions, year-over-year % change, not seasonally adjusted | percent | Fiserv FSBI download (US / ALL / ALL) | 1st of following month (confirmed) |
| fsbi_realsales_idx_sa | Small Business Index sales, inflation-adjusted ('Real Sales'), index level (January 2019 = about 100 at national level), seasonally adjusted | index points | Fiserv FSBI download (US / ALL / ALL) | 1st of following month (confirmed); timing of real index unconfirmed |
| fsbi_realsales_mom_sa | Small Business Index sales, inflation-adjusted ('Real Sales'), month-over-month % change, seasonally adjusted | percent | Fiserv FSBI download (US / ALL / ALL) | 1st of following month (confirmed); timing of real index unconfirmed |
| fsbi_realsales_yoy_sa | Small Business Index sales, inflation-adjusted ('Real Sales'), year-over-year % change, seasonally adjusted | percent | Fiserv FSBI download (US / ALL / ALL) | 1st of following month (confirmed); timing of real index unconfirmed |
| fsbi_realsales_idx_nsa | Small Business Index sales, inflation-adjusted ('Real Sales'), index level (January 2019 = about 100 at national level), not seasonally adjusted | index points | Fiserv FSBI download (US / ALL / ALL) | 1st of following month (confirmed); timing of real index unconfirmed |
| fsbi_realsales_mom_nsa | Small Business Index sales, inflation-adjusted ('Real Sales'), month-over-month % change, not seasonally adjusted | percent | Fiserv FSBI download (US / ALL / ALL) | 1st of following month (confirmed); timing of real index unconfirmed |
| fsbi_realsales_yoy_nsa | Small Business Index sales, inflation-adjusted ('Real Sales'), year-over-year % change, not seasonally adjusted | percent | Fiserv FSBI download (US / ALL / ALL) | 1st of following month (confirmed); timing of real index unconfirmed |
| pce | Personal Consumption Expenditures | Billions of Dollars | FRED PCE | 29 days (range 20-83), observed first release |
| pcepi | Personal Consumption Expenditures: Chain-type Price Index | Index 2017=100 | FRED PCEPI | 29 days (range 20-83), observed first release |
| pcepilfe | Personal Consumption Expenditures Excluding Food and Energy (Chain-Type Price Index) | Index 2017=100 | FRED PCEPILFE | 29 days (range 20-83), observed first release |
| cpiaucsl | Consumer Price Index for All Urban Consumers: All Items in U.S. City Average | Index 1982-1984=100 | FRED CPIAUCSL | 12 days (range 10-24), observed first release |
| cpilfesl | Consumer Price Index for All Urban Consumers: All Items Less Food and Energy in U.S. City Average | Index 1982-1984=100 | FRED CPILFESL | 12 days (range 10-24), observed first release |
| pcedg | Personal Consumption Expenditures: Durable Goods | Billions of Dollars | FRED PCEDG | 29 days (range 20-83), observed first release |
| pcend | Personal Consumption Expenditures: Nondurable Goods | Billions of Dollars | FRED PCEND | 29 days (range 20-83), observed first release |
| pces | Personal Consumption Expenditures: Services | Billions of Dollars | FRED PCES | 29 days (range 20-83), observed first release |
| pcec96 | Real Personal Consumption Expenditures | Billions of Chained 2017 Dollars | FRED PCEC96 | 29 days (range 20-83), observed first release |
| unrate | Unemployment Rate | Percent | FRED UNRATE | 5 days (range 1-51), observed first release |
| rsafs | Advance Retail Sales: Retail Trade and Food Services | Millions of Dollars | FRED RSAFS | 16 days (range 13-56), observed first release |
| umcsent | University of Michigan: Consumer Sentiment | Index 1966:Q1=100 | FRED UMCSENT | 28 days (fixed), assumed |
| fedfunds | Federal Funds Effective Rate | Percent | FRED FEDFUNDS | 1 day (fixed), assumed |
| gs10 | Market Yield on U.S. Treasury Securities at 10-Year Constant Maturity, Quoted on an Investment Basis | Percent | FRED GS10 | 1 day (fixed), assumed |

## 3. Other interim tables

### `quarterly_gdp.csv`

| column | meaning |
|---|---|
| quarter_start | first day of the quarter |
| gdpc1 | real GDP, billions of chained 2017 dollars, seasonally adjusted annual rate; CURRENT (revised) value |
| quarter_end | last day of the quarter |
| available_date_assumed | quarter end + 30 days (used only if no vintage file exists) |
| available_date | date the first estimate of that quarter appeared in FRED's archive (ALFRED) |
| basis | observed_first_release or assumed |

### `release_calendar.csv`

| column | meaning |
|---|---|
| series_id | FSBI or a FRED series id |
| ref_period | reference month |
| available_date | date that month's value first became public |
| basis | observed_first_release (from FRED's archive), same_release_as_PCE, or assumed (a fixed lag) |
| lag_days | available_date minus month end, in days |

### `release_lag_summary.csv`

| column | meaning |
|---|---|
| series_id | series |
| basis | how the date was set |
| n | months |
| min / median / max | lag in days after month end |

### `data_quality_log.csv`

| column | meaning |
|---|---|
| column | column in monthly_national.csv |
| date | reference month |
| issue | placeholder_zero_set_to_missing / missing_in_source / not_yet_published |

### `fsbi_series_catalog.csv`

| column | meaning |
|---|---|
| series_id ... level, is_duplicate_series | same meaning as in fsbi_panel |
| n_months | observed months |
| first_month, last_month | first and last observed month |
| sales_mom_sd | standard deviation of the SA sales MoM, a noise measure |
| gap_months_inside | months missing between first and last month |
| months_before_start, months_after_end | months of the 92-month grid before the series starts / after it ends |
| coverage_pct | n_months as % of 92 |
| n_outlier_rows | rows flagged by either outlier flag |
| usable_full | True if all 92 months present and not a duplicate |

### `dim_geo.csv`

| column | meaning |
|---|---|
| geo_id | integer id |
| geo, geo_code, geo_name, geo_type | label, code, full name and type of the geography |

### `dim_industry.csv`

| column | meaning |
|---|---|
| industry_id | integer id |
| sector, sector_code, subsector, subsector_code, level | NAICS names and codes; level = total, sector or subsector |

### `panel_quality_summary.csv`

| column | meaning |
|---|---|
| item | name of a fix or flag |
| count | number of rows or series affected |

## 4. `data/interim/fsbi_panel.csv.gz` (and `.parquet` if pyarrow is installed)

Long format, one row per series per month: 178,017 rows (171,828 observed plus 6,189 explicit gap rows), 2,016 series (US, 50 states and 10 metros, by sector and sub-sector where they exist).

| column | meaning |
|---|---|
| series_id | series key: geo code / sector code / sub-sector code, for example 35620/44-45/ALL (metros use the CBSA code, states the postal code) |
| date | first day of the reference month |
| geo_id | integer id of the geography (see dim_geo.csv) |
| industry_id | integer id of the sector / sub-sector (see dim_industry.csv) |
| geo_type | national, state or metro |
| level | total (all sectors), sector (NAICS 2) or subsector (NAICS 3) |
| row_status | observed = present in the FSBI file; gap = month missing inside the series' life, added as a blank row |
| geo_code | US, postal code (states) or CBSA code (metros) |
| sector_code | NAICS 2 sector code or ALL |
| subsector_code | NAICS 3 sub-sector code or ALL |
| fsbi_<measure>_<idx/mom/yoy>_<sa/nsa> | 18 measure columns with the same meaning as in monthly_national.csv; placeholder zeros (each series' first-month MoM and all 2019 YoY) are blank |
| is_duplicate_series | True for sub-sector series that are exact copies of their sector series (kept, not deleted) |
| flag_outlier_z | True if MoM is more than 5 robust SDs from the series' own median (a flag, not a fix; many are real pandemic moves) |
| flag_extreme_abs | True if /MoM/ > 25 or /YoY/ > 50 percentage points (a flag, not a fix) |
| in_pandemic_window | True for March 2020 to June 2022 |

## 5. Feature tables (`data/processed/`)

`features_cpi_day05.csv` is one row per target month t with the forecast made on the 5th of the next month; targets are CPI and core CPI. `features_pce_day19.csv` is the same with the forecast made on the 19th; targets are PCE, PCEPI and core PCE. `fsbi_panel_features.csv.gz` (in `data/interim/`) holds the FSBI feature set for every series. Columns are in `feature_dictionary.csv`, reproduced below.

Flags: **leakage_risk** high = may contain CPI for month t, which is not public at the origin (real-sales and implied-price features for month t, day-5 table only); **sa_revision_risk** yes = built from a seasonally adjusted FSBI series whose history is rewritten when seasonal factors are re-estimated; **use_in_baseline** = no for high-leakage features; **share_nonblank** = share of months with a value (from month 16 on).

### Feature families

| table | family | columns |
|---|---|---|
| features_cpi_day05 | FSBI | 8 |
| features_cpi_day05 | FSBI NSA | 2 |
| features_cpi_day05 | FSBI NSA change | 2 |
| features_cpi_day05 | FSBI NSA lag | 6 |
| features_cpi_day05 | FSBI NSA moving average | 2 |
| features_cpi_day05 | FSBI breadth | 6 |
| features_cpi_day05 | FSBI change | 4 |
| features_cpi_day05 | FSBI lag | 24 |
| features_cpi_day05 | FSBI moving average | 8 |
| features_cpi_day05 | FSBI sector | 26 |
| features_cpi_day05 | PCE component | 8 |
| features_cpi_day05 | PCE/CPI lag | 30 |
| features_cpi_day05 | calendar | 2 |
| features_cpi_day05 | macro | 12 |
| features_cpi_day05 | macro (quarterly) | 3 |
| features_pce_day19 | FSBI | 8 |
| features_pce_day19 | FSBI NSA | 2 |
| features_pce_day19 | FSBI NSA change | 2 |
| features_pce_day19 | FSBI NSA lag | 6 |
| features_pce_day19 | FSBI NSA moving average | 2 |
| features_pce_day19 | FSBI breadth | 6 |
| features_pce_day19 | FSBI change | 4 |
| features_pce_day19 | FSBI lag | 24 |
| features_pce_day19 | FSBI moving average | 8 |
| features_pce_day19 | FSBI sector | 26 |
| features_pce_day19 | PCE component | 8 |
| features_pce_day19 | PCE/CPI lag | 34 |
| features_pce_day19 | calendar | 2 |
| features_pce_day19 | macro | 12 |
| features_pce_day19 | macro (quarterly) | 3 |
| fsbi_panel_features | FSBI | 3 |
| fsbi_panel_features | FSBI NSA change | 2 |
| fsbi_panel_features | FSBI NSA lag | 6 |
| fsbi_panel_features | FSBI NSA moving average | 2 |
| fsbi_panel_features | FSBI change | 4 |
| fsbi_panel_features | FSBI lag | 24 |
| fsbi_panel_features | FSBI moving average | 8 |

### Columns of `features_cpi_day05`

| column | family | description | timing_rule | leakage_risk | sa_revision_risk | use_in_baseline | share_nonblank |
|---|---|---|---|---|---|---|---|
| origin_date | id | date the forecast is made: end of month t + 5 days | definition | none | not applicable | yes | 1.00 |
| month_of_year | calendar | calendar month of t (1-12); one-hot encode at model time | known | none | not applicable | yes | 1.00 |
| in_pandemic_window | calendar | 1 if t is between Mar 2020 and Jun 2022 | known | none | not applicable | yes | 1.00 |
| y_cpiaucsl_mom_latest | target | CPIAUCSL MOM % change for month t, using the latest (revised) data | TARGET, not a feature | n/a (target) | not applicable | no | 0.97 |
| y_cpiaucsl_yoy_latest | target | CPIAUCSL YOY % change for month t, using the latest (revised) data | TARGET, not a feature | n/a (target) | not applicable | no | 0.99 |
| y_cpiaucsl_mom_first | target | CPIAUCSL MoM % for month t as first published (previous month as known that day) | TARGET, not a feature | n/a (target) | not applicable | no | 0.97 |
| y_cpiaucsl_yoy_first | target | CPIAUCSL YoY % for month t as first published | TARGET, not a feature | n/a (target) | not applicable | no | 0.99 |
| y_cpilfesl_mom_latest | target | CPILFESL MOM % change for month t, using the latest (revised) data | TARGET, not a feature | n/a (target) | not applicable | no | 0.97 |
| y_cpilfesl_yoy_latest | target | CPILFESL YOY % change for month t, using the latest (revised) data | TARGET, not a feature | n/a (target) | not applicable | no | 0.99 |
| y_cpilfesl_mom_first | target | CPILFESL MoM % for month t as first published (previous month as known that day) | TARGET, not a feature | n/a (target) | not applicable | no | 0.97 |
| y_cpilfesl_yoy_first | target | CPILFESL YoY % for month t as first published | TARGET, not a feature | n/a (target) | not applicable | no | 0.99 |
| fsbi_sales_mom_sa | FSBI | sales MOM % (SA), national, month t | known at origin (FSBI released on the 1st of the following month, confirmed by Fiserv) | low | yes | yes | 1.00 |
| fsbi_sales_yoy_sa | FSBI | sales YOY % (SA), national, month t | known at origin (FSBI released on the 1st of the following month, confirmed by Fiserv) | low | yes | yes | 1.00 |
| fsbi_realsales_mom_sa | FSBI | realsales MOM % (SA), national, month t | known at origin (FSBI released on the 1st of the following month, confirmed by Fiserv); real-index timing UNCONFIRMED | high | yes | no | 1.00 |
| fsbi_realsales_yoy_sa | FSBI | realsales YOY % (SA), national, month t | known at origin (FSBI released on the 1st of the following month, confirmed by Fiserv); real-index timing UNCONFIRMED | high | yes | no | 1.00 |
| fsbi_txn_mom_sa | FSBI | txn MOM % (SA), national, month t | known at origin (FSBI released on the 1st of the following month, confirmed by Fiserv) | low | yes | yes | 1.00 |
| fsbi_txn_yoy_sa | FSBI | txn YOY % (SA), national, month t | known at origin (FSBI released on the 1st of the following month, confirmed by Fiserv) | low | yes | yes | 1.00 |
| fsbi_implied_mom_sa | FSBI | implied MOM % (SA), national, month t (implied price index = nominal / real x 100) | known at origin (FSBI released on the 1st of the following month, confirmed by Fiserv); real-index timing UNCONFIRMED | high | yes | no | 1.00 |
| fsbi_implied_yoy_sa | FSBI | implied YOY % (SA), national, month t (implied price index = nominal / real x 100) | known at origin (FSBI released on the 1st of the following month, confirmed by Fiserv); real-index timing UNCONFIRMED | high | yes | no | 1.00 |
| fsbi_sales_yoy_nsa | FSBI NSA | sales YoY % (NOT seasonally adjusted), national, month t | known at origin (FSBI released on the 1st of the following month, confirmed by Fiserv) | low | no | yes | 1.00 |
| fsbi_txn_yoy_nsa | FSBI NSA | txn YoY % (NOT seasonally adjusted), national, month t | known at origin (FSBI released on the 1st of the following month, confirmed by Fiserv) | low | no | yes | 1.00 |
| fsbi_sales_mom_sa_l1 | FSBI lag | sales MOM % (SA), 1 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes | 1.00 |
| fsbi_sales_mom_sa_l2 | FSBI lag | sales MOM % (SA), 2 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes | 1.00 |
| fsbi_sales_mom_sa_l3 | FSBI lag | sales MOM % (SA), 3 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes | 1.00 |
| fsbi_sales_yoy_sa_l1 | FSBI lag | sales YOY % (SA), 1 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes | 1.00 |
| fsbi_sales_yoy_sa_l2 | FSBI lag | sales YOY % (SA), 2 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes | 1.00 |
| fsbi_sales_yoy_sa_l3 | FSBI lag | sales YOY % (SA), 3 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes | 1.00 |
| fsbi_sales_mom_sa_ma3 | FSBI moving average | trailing 3-month mean of sales MoM % (SA), ending month t | trailing window, known at origin | low | yes | yes | 1.00 |
| fsbi_sales_mom_sa_ma6 | FSBI moving average | trailing 6-month mean of sales MoM % (SA), ending month t | trailing window, known at origin | low | yes | yes | 1.00 |
| fsbi_sales_yoy_sa_chg3 | FSBI change | sales YoY % (SA) minus its value 3 months earlier | trailing, known at origin | low | yes | yes | 1.00 |
| fsbi_realsales_mom_sa_l1 | FSBI lag | realsales MOM % (SA), 1 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes | 1.00 |
| fsbi_realsales_mom_sa_l2 | FSBI lag | realsales MOM % (SA), 2 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes | 1.00 |
| fsbi_realsales_mom_sa_l3 | FSBI lag | realsales MOM % (SA), 3 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes | 1.00 |
| fsbi_realsales_yoy_sa_l1 | FSBI lag | realsales YOY % (SA), 1 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes | 1.00 |
| fsbi_realsales_yoy_sa_l2 | FSBI lag | realsales YOY % (SA), 2 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes | 1.00 |
| fsbi_realsales_yoy_sa_l3 | FSBI lag | realsales YOY % (SA), 3 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes | 1.00 |
| fsbi_realsales_mom_sa_ma3 | FSBI moving average | trailing 3-month mean of realsales MoM % (SA), ending month t | trailing window, known at origin | high | yes | no | 1.00 |
| fsbi_realsales_mom_sa_ma6 | FSBI moving average | trailing 6-month mean of realsales MoM % (SA), ending month t | trailing window, known at origin | high | yes | no | 1.00 |
| fsbi_realsales_yoy_sa_chg3 | FSBI change | realsales YoY % (SA) minus its value 3 months earlier | trailing, known at origin | high | yes | no | 1.00 |
| fsbi_txn_mom_sa_l1 | FSBI lag | txn MOM % (SA), 1 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes | 1.00 |
| fsbi_txn_mom_sa_l2 | FSBI lag | txn MOM % (SA), 2 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes | 1.00 |
| fsbi_txn_mom_sa_l3 | FSBI lag | txn MOM % (SA), 3 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes | 1.00 |
| fsbi_txn_yoy_sa_l1 | FSBI lag | txn YOY % (SA), 1 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes | 1.00 |
| fsbi_txn_yoy_sa_l2 | FSBI lag | txn YOY % (SA), 2 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes | 1.00 |
| fsbi_txn_yoy_sa_l3 | FSBI lag | txn YOY % (SA), 3 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes | 1.00 |
| fsbi_txn_mom_sa_ma3 | FSBI moving average | trailing 3-month mean of txn MoM % (SA), ending month t | trailing window, known at origin | low | yes | yes | 1.00 |
| fsbi_txn_mom_sa_ma6 | FSBI moving average | trailing 6-month mean of txn MoM % (SA), ending month t | trailing window, known at origin | low | yes | yes | 1.00 |
| fsbi_txn_yoy_sa_chg3 | FSBI change | txn YoY % (SA) minus its value 3 months earlier | trailing, known at origin | low | yes | yes | 1.00 |
| fsbi_implied_mom_sa_l1 | FSBI lag | implied MOM % (SA), 1 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes | 1.00 |
| fsbi_implied_mom_sa_l2 | FSBI lag | implied MOM % (SA), 2 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes | 1.00 |
| fsbi_implied_mom_sa_l3 | FSBI lag | implied MOM % (SA), 3 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes | 1.00 |
| fsbi_implied_yoy_sa_l1 | FSBI lag | implied YOY % (SA), 1 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes | 1.00 |
| fsbi_implied_yoy_sa_l2 | FSBI lag | implied YOY % (SA), 2 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes | 1.00 |
| fsbi_implied_yoy_sa_l3 | FSBI lag | implied YOY % (SA), 3 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes | 1.00 |
| fsbi_implied_mom_sa_ma3 | FSBI moving average | trailing 3-month mean of implied MoM % (SA), ending month t | trailing window, known at origin | high | yes | no | 1.00 |
| fsbi_implied_mom_sa_ma6 | FSBI moving average | trailing 6-month mean of implied MoM % (SA), ending month t | trailing window, known at origin | high | yes | no | 1.00 |
| fsbi_implied_yoy_sa_chg3 | FSBI change | implied YoY % (SA) minus its value 3 months earlier | trailing, known at origin | high | yes | no | 1.00 |
| fsbi_sales_yoy_nsa_l1 | FSBI NSA lag | sales YoY % (NOT seasonally adjusted), 1 month(s) earlier | known at origin; unaffected by seasonal-factor revisions | low | no | yes | 1.00 |
| fsbi_sales_yoy_nsa_l2 | FSBI NSA lag | sales YoY % (NOT seasonally adjusted), 2 month(s) earlier | known at origin; unaffected by seasonal-factor revisions | low | no | yes | 1.00 |
| fsbi_sales_yoy_nsa_l3 | FSBI NSA lag | sales YoY % (NOT seasonally adjusted), 3 month(s) earlier | known at origin; unaffected by seasonal-factor revisions | low | no | yes | 1.00 |
| fsbi_sales_yoy_nsa_ma3 | FSBI NSA moving average | trailing 3-month mean of sales YoY % (NSA), ending month t | trailing window, known at origin | low | no | yes | 1.00 |
| fsbi_sales_yoy_nsa_chg3 | FSBI NSA change | sales YoY % (NSA) minus its value 3 months earlier | trailing, known at origin | low | no | yes | 1.00 |
| fsbi_txn_yoy_nsa_l1 | FSBI NSA lag | txn YoY % (NOT seasonally adjusted), 1 month(s) earlier | known at origin; unaffected by seasonal-factor revisions | low | no | yes | 1.00 |
| fsbi_txn_yoy_nsa_l2 | FSBI NSA lag | txn YoY % (NOT seasonally adjusted), 2 month(s) earlier | known at origin; unaffected by seasonal-factor revisions | low | no | yes | 1.00 |
| fsbi_txn_yoy_nsa_l3 | FSBI NSA lag | txn YoY % (NOT seasonally adjusted), 3 month(s) earlier | known at origin; unaffected by seasonal-factor revisions | low | no | yes | 1.00 |
| fsbi_txn_yoy_nsa_ma3 | FSBI NSA moving average | trailing 3-month mean of txn YoY % (NSA), ending month t | trailing window, known at origin | low | no | yes | 1.00 |
| fsbi_txn_yoy_nsa_chg3 | FSBI NSA change | txn YoY % (NSA) minus its value 3 months earlier | trailing, known at origin | low | no | yes | 1.00 |
| pce_mom_l1 | PCE/CPI lag | PCE MoM % for month t-1, as published on the origin date | real-time vintage | low | no | yes | 0.92 |
| pce_yoy_l1 | PCE/CPI lag | PCE YoY % for month t-1, as published on the origin date | real-time vintage | low | no | yes | 0.92 |
| pce_mom_l2 | PCE/CPI lag | PCE MoM % for month t-2, as published on the origin date | real-time vintage | low | no | yes | 0.99 |
| pce_yoy_l2 | PCE/CPI lag | PCE YoY % for month t-2, as published on the origin date | real-time vintage | low | no | yes | 0.99 |
| pce_mom_l3 | PCE/CPI lag | PCE MoM % for month t-3, as published on the origin date | real-time vintage | low | no | yes | 1.00 |
| pce_yoy_l3 | PCE/CPI lag | PCE YoY % for month t-3, as published on the origin date | real-time vintage | low | no | yes | 1.00 |
| pcepi_mom_l1 | PCE/CPI lag | PCEPI MoM % for month t-1, as published on the origin date | real-time vintage | low | no | yes | 0.92 |
| pcepi_yoy_l1 | PCE/CPI lag | PCEPI YoY % for month t-1, as published on the origin date | real-time vintage | low | no | yes | 0.92 |
| pcepi_mom_l2 | PCE/CPI lag | PCEPI MoM % for month t-2, as published on the origin date | real-time vintage | low | no | yes | 0.99 |
| pcepi_yoy_l2 | PCE/CPI lag | PCEPI YoY % for month t-2, as published on the origin date | real-time vintage | low | no | yes | 0.99 |
| pcepi_mom_l3 | PCE/CPI lag | PCEPI MoM % for month t-3, as published on the origin date | real-time vintage | low | no | yes | 1.00 |
| pcepi_yoy_l3 | PCE/CPI lag | PCEPI YoY % for month t-3, as published on the origin date | real-time vintage | low | no | yes | 1.00 |
| pcepilfe_mom_l1 | PCE/CPI lag | PCEPILFE MoM % for month t-1, as published on the origin date | real-time vintage | low | no | yes | 0.92 |
| pcepilfe_yoy_l1 | PCE/CPI lag | PCEPILFE YoY % for month t-1, as published on the origin date | real-time vintage | low | no | yes | 0.92 |
| pcepilfe_mom_l2 | PCE/CPI lag | PCEPILFE MoM % for month t-2, as published on the origin date | real-time vintage | low | no | yes | 0.99 |
| pcepilfe_yoy_l2 | PCE/CPI lag | PCEPILFE YoY % for month t-2, as published on the origin date | real-time vintage | low | no | yes | 0.99 |
| pcepilfe_mom_l3 | PCE/CPI lag | PCEPILFE MoM % for month t-3, as published on the origin date | real-time vintage | low | no | yes | 1.00 |
| pcepilfe_yoy_l3 | PCE/CPI lag | PCEPILFE YoY % for month t-3, as published on the origin date | real-time vintage | low | no | yes | 1.00 |
| cpiaucsl_mom_l1 | PCE/CPI lag | CPIAUCSL MoM % for month t-1, as published on the origin date | real-time vintage | low | no | yes | 0.97 |
| cpiaucsl_yoy_l1 | PCE/CPI lag | CPIAUCSL YoY % for month t-1, as published on the origin date | real-time vintage | low | no | yes | 0.99 |
| cpiaucsl_mom_l2 | PCE/CPI lag | CPIAUCSL MoM % for month t-2, as published on the origin date | real-time vintage | low | no | yes | 0.97 |
| cpiaucsl_yoy_l2 | PCE/CPI lag | CPIAUCSL YoY % for month t-2, as published on the origin date | real-time vintage | low | no | yes | 0.99 |
| cpiaucsl_mom_l3 | PCE/CPI lag | CPIAUCSL MoM % for month t-3, as published on the origin date | real-time vintage | low | no | yes | 0.97 |
| cpiaucsl_yoy_l3 | PCE/CPI lag | CPIAUCSL YoY % for month t-3, as published on the origin date | real-time vintage | low | no | yes | 0.99 |
| cpilfesl_mom_l1 | PCE/CPI lag | CPILFESL MoM % for month t-1, as published on the origin date | real-time vintage | low | no | yes | 0.97 |
| cpilfesl_yoy_l1 | PCE/CPI lag | CPILFESL YoY % for month t-1, as published on the origin date | real-time vintage | low | no | yes | 0.99 |
| cpilfesl_mom_l2 | PCE/CPI lag | CPILFESL MoM % for month t-2, as published on the origin date | real-time vintage | low | no | yes | 0.97 |
| cpilfesl_yoy_l2 | PCE/CPI lag | CPILFESL YoY % for month t-2, as published on the origin date | real-time vintage | low | no | yes | 0.99 |
| cpilfesl_mom_l3 | PCE/CPI lag | CPILFESL MoM % for month t-3, as published on the origin date | real-time vintage | low | no | yes | 0.97 |
| cpilfesl_yoy_l3 | PCE/CPI lag | CPILFESL YoY % for month t-3, as published on the origin date | real-time vintage | low | no | yes | 0.99 |
| pcedg_mom_l1 | PCE component | PCEDG MoM % for month t-1, as published on the origin date | vintage; same BEA release as PCE | low | no | yes | 0.92 |
| pcedg_yoy_l1 | PCE component | PCEDG YoY % for month t-1, as published on the origin date | vintage; same BEA release as PCE | low | no | yes | 0.92 |
| pcend_mom_l1 | PCE component | PCEND MoM % for month t-1, as published on the origin date | vintage; same BEA release as PCE | low | no | yes | 0.92 |
| pcend_yoy_l1 | PCE component | PCEND YoY % for month t-1, as published on the origin date | vintage; same BEA release as PCE | low | no | yes | 0.92 |
| pces_mom_l1 | PCE component | PCES MoM % for month t-1, as published on the origin date | vintage; same BEA release as PCE | low | no | yes | 0.92 |
| pces_yoy_l1 | PCE component | PCES YoY % for month t-1, as published on the origin date | vintage; same BEA release as PCE | low | no | yes | 0.92 |
| pcec96_mom_l1 | PCE component | PCEC96 MoM % for month t-1, as published on the origin date | vintage; same BEA release as PCE | low | no | yes | 0.92 |
| pcec96_yoy_l1 | PCE component | PCEC96 YoY % for month t-1, as published on the origin date | vintage; same BEA release as PCE | low | no | yes | 0.92 |
| unrate_l1 | macro | unemployment rate, month t-1 | real-time vintages; earliest usable lag = 1 | low | no | yes | 0.97 |
| unrate_chg1_l1 | macro | 1-month change in unemployment rate, month t-1 | real-time vintages; earliest usable lag = 1 | low | no | yes | 0.96 |
| unrate_chg3_l1 | macro | 3-month change in unemployment rate, month t-1 | real-time vintages; earliest usable lag = 1 | low | no | yes | 0.96 |
| umcsent_l1 | macro | consumer sentiment, month t-1 | current data with ASSUMED release lag of 28 days; earliest usable lag = 1 | low | no | yes | 1.00 |
| umcsent_chg1_l1 | macro | 1-month change in consumer sentiment, month t-1 | current data with ASSUMED release lag of 28 days; earliest usable lag = 1 | low | no | yes | 1.00 |
| rsafs_mom_l1 | macro | retail sales MoM %, month t-1 | real-time vintages; earliest usable lag = 1 | low | no | yes | 0.94 |
| rsafs_yoy_l1 | macro | retail sales YoY %, month t-1 | real-time vintages; earliest usable lag = 1 | low | no | yes | 0.94 |
| fedfunds_l0 | macro | FEDFUNDS level, month t-0 | current data with ASSUMED release lag of 1 days; earliest usable lag = 0 | low | no | yes | 1.00 |
| fedfunds_chg3_l0 | macro | 3-month change in FEDFUNDS, month t-0 | current data with ASSUMED release lag of 1 days; earliest usable lag = 0 | low | no | yes | 1.00 |
| gs10_l0 | macro | GS10 level, month t-0 | current data with ASSUMED release lag of 1 days; earliest usable lag = 0 | low | no | yes | 1.00 |
| gs10_chg3_l0 | macro | 3-month change in GS10, month t-0 | current data with ASSUMED release lag of 1 days; earliest usable lag = 0 | low | no | yes | 1.00 |
| spread_10y_ff_l0 | macro | 10-year Treasury minus fed funds, month t-0 | current data with assumed release lags | low | no | yes | 1.00 |
| gdp_qoq_ann | macro (quarterly) | annualized quarter-on-quarter real GDP growth, latest quarter published by the origin | real-time vintages (first release + revisions known at the origin) | low | no | yes | 1.00 |
| gdp_yoy | macro (quarterly) | year-on-year real GDP growth, latest quarter published by the origin | real-time vintages (first release + revisions known at the origin) | low | no | yes | 1.00 |
| gdp_quarter_age_months | macro (quarterly) | months between the end of that latest quarter and month t | real-time vintages (first release + revisions known at the origin) | low | no | yes | 1.00 |
| state_sales_yoy_sa_mean | FSBI breadth | mean of sales_yoy_sa across the 50 state total series (equal-weighted; no sales weights available) | known at origin | low | yes | yes | 1.00 |
| state_sales_yoy_sa_std | FSBI breadth | std of sales_yoy_sa across the 50 state total series (equal-weighted; no sales weights available) | known at origin | low | yes | yes | 1.00 |
| state_sales_yoy_sa_pos_share | FSBI breadth | pos share of sales_yoy_sa across the 50 state total series (equal-weighted; no sales weights available) | known at origin | low | yes | yes | 1.00 |
| state_sales_mom_sa_mean | FSBI breadth | mean of sales_mom_sa across the 50 state total series (equal-weighted; no sales weights available) | known at origin | low | yes | yes | 1.00 |
| state_sales_mom_sa_std | FSBI breadth | std of sales_mom_sa across the 50 state total series (equal-weighted; no sales weights available) | known at origin | low | yes | yes | 1.00 |
| state_sales_mom_sa_pos_share | FSBI breadth | pos share of sales_mom_sa across the 50 state total series (equal-weighted; no sales weights available) | known at origin | low | yes | yes | 1.00 |
| sec_23_sales_yoy_sa | FSBI sector | US sector NAICS 23: sales_yoy_sa (some sectors have blank months) | known at origin | low | yes | yes | 1.00 |
| sec_42_sales_yoy_sa | FSBI sector | US sector NAICS 42: sales_yoy_sa (some sectors have blank months) | known at origin | low | yes | yes | 1.00 |
| sec_44_45_sales_yoy_sa | FSBI sector | US sector NAICS 44-45: sales_yoy_sa (some sectors have blank months) | known at origin | low | yes | yes | 0.95 |
| sec_48_49_sales_yoy_sa | FSBI sector | US sector NAICS 48-49: sales_yoy_sa (some sectors have blank months) | known at origin | low | yes | yes | 1.00 |
| sec_51_sales_yoy_sa | FSBI sector | US sector NAICS 51: sales_yoy_sa (some sectors have blank months) | known at origin | low | yes | yes | 1.00 |
| sec_53_sales_yoy_sa | FSBI sector | US sector NAICS 53: sales_yoy_sa (some sectors have blank months) | known at origin | low | yes | yes | 1.00 |
| sec_54_sales_yoy_sa | FSBI sector | US sector NAICS 54: sales_yoy_sa (some sectors have blank months) | known at origin | low | yes | yes | 1.00 |
| sec_56_sales_yoy_sa | FSBI sector | US sector NAICS 56: sales_yoy_sa (some sectors have blank months) | known at origin | low | yes | yes | 1.00 |
| sec_61_sales_yoy_sa | FSBI sector | US sector NAICS 61: sales_yoy_sa (some sectors have blank months) | known at origin | low | yes | yes | 1.00 |
| sec_62_sales_yoy_sa | FSBI sector | US sector NAICS 62: sales_yoy_sa (some sectors have blank months) | known at origin | low | yes | yes | 0.99 |
| sec_71_sales_yoy_sa | FSBI sector | US sector NAICS 71: sales_yoy_sa (some sectors have blank months) | known at origin | low | yes | yes | 0.99 |
| sec_72_sales_yoy_sa | FSBI sector | US sector NAICS 72: sales_yoy_sa (some sectors have blank months) | known at origin | low | yes | yes | 0.96 |
| sec_81_sales_yoy_sa | FSBI sector | US sector NAICS 81: sales_yoy_sa (some sectors have blank months) | known at origin | low | yes | yes | 1.00 |
| sec_23_sales_mom_sa | FSBI sector | US sector NAICS 23: sales_mom_sa (some sectors have blank months) | known at origin | low | yes | yes | 1.00 |
| sec_42_sales_mom_sa | FSBI sector | US sector NAICS 42: sales_mom_sa (some sectors have blank months) | known at origin | low | yes | yes | 1.00 |
| sec_44_45_sales_mom_sa | FSBI sector | US sector NAICS 44-45: sales_mom_sa (some sectors have blank months) | known at origin | low | yes | yes | 0.96 |
| sec_48_49_sales_mom_sa | FSBI sector | US sector NAICS 48-49: sales_mom_sa (some sectors have blank months) | known at origin | low | yes | yes | 1.00 |
| sec_51_sales_mom_sa | FSBI sector | US sector NAICS 51: sales_mom_sa (some sectors have blank months) | known at origin | low | yes | yes | 1.00 |
| sec_53_sales_mom_sa | FSBI sector | US sector NAICS 53: sales_mom_sa (some sectors have blank months) | known at origin | low | yes | yes | 1.00 |
| sec_54_sales_mom_sa | FSBI sector | US sector NAICS 54: sales_mom_sa (some sectors have blank months) | known at origin | low | yes | yes | 1.00 |
| sec_56_sales_mom_sa | FSBI sector | US sector NAICS 56: sales_mom_sa (some sectors have blank months) | known at origin | low | yes | yes | 1.00 |
| sec_61_sales_mom_sa | FSBI sector | US sector NAICS 61: sales_mom_sa (some sectors have blank months) | known at origin | low | yes | yes | 1.00 |
| sec_62_sales_mom_sa | FSBI sector | US sector NAICS 62: sales_mom_sa (some sectors have blank months) | known at origin | low | yes | yes | 0.99 |
| sec_71_sales_mom_sa | FSBI sector | US sector NAICS 71: sales_mom_sa (some sectors have blank months) | known at origin | low | yes | yes | 0.99 |
| sec_72_sales_mom_sa | FSBI sector | US sector NAICS 72: sales_mom_sa (some sectors have blank months) | known at origin | low | yes | yes | 0.96 |
| sec_81_sales_mom_sa | FSBI sector | US sector NAICS 81: sales_mom_sa (some sectors have blank months) | known at origin | low | yes | yes | 1.00 |

### Columns of `features_pce_day19`

| column | family | description | timing_rule | leakage_risk | sa_revision_risk | use_in_baseline | share_nonblank |
|---|---|---|---|---|---|---|---|
| origin_date | id | date the forecast is made: end of month t + 19 days | definition | none | not applicable | yes | 1.00 |
| month_of_year | calendar | calendar month of t (1-12); one-hot encode at model time | known | none | not applicable | yes | 1.00 |
| in_pandemic_window | calendar | 1 if t is between Mar 2020 and Jun 2022 | known | none | not applicable | yes | 1.00 |
| y_pce_mom_latest | target | PCE MOM % change for month t, using the latest (revised) data | TARGET, not a feature | n/a (target) | not applicable | no | 0.99 |
| y_pce_yoy_latest | target | PCE YOY % change for month t, using the latest (revised) data | TARGET, not a feature | n/a (target) | not applicable | no | 0.99 |
| y_pce_mom_first | target | PCE MoM % for month t as first published (previous month as known that day) | TARGET, not a feature | n/a (target) | not applicable | no | 0.99 |
| y_pce_yoy_first | target | PCE YoY % for month t as first published | TARGET, not a feature | n/a (target) | not applicable | no | 0.99 |
| y_pcepi_mom_latest | target | PCEPI MOM % change for month t, using the latest (revised) data | TARGET, not a feature | n/a (target) | not applicable | no | 0.99 |
| y_pcepi_yoy_latest | target | PCEPI YOY % change for month t, using the latest (revised) data | TARGET, not a feature | n/a (target) | not applicable | no | 0.99 |
| y_pcepi_mom_first | target | PCEPI MoM % for month t as first published (previous month as known that day) | TARGET, not a feature | n/a (target) | not applicable | no | 0.99 |
| y_pcepi_yoy_first | target | PCEPI YoY % for month t as first published | TARGET, not a feature | n/a (target) | not applicable | no | 0.99 |
| y_pcepilfe_mom_latest | target | PCEPILFE MOM % change for month t, using the latest (revised) data | TARGET, not a feature | n/a (target) | not applicable | no | 0.99 |
| y_pcepilfe_yoy_latest | target | PCEPILFE YOY % change for month t, using the latest (revised) data | TARGET, not a feature | n/a (target) | not applicable | no | 0.99 |
| y_pcepilfe_mom_first | target | PCEPILFE MoM % for month t as first published (previous month as known that day) | TARGET, not a feature | n/a (target) | not applicable | no | 0.99 |
| y_pcepilfe_yoy_first | target | PCEPILFE YoY % for month t as first published | TARGET, not a feature | n/a (target) | not applicable | no | 0.99 |
| fsbi_sales_mom_sa | FSBI | sales MOM % (SA), national, month t | known at origin (FSBI released on the 1st of the following month, confirmed by Fiserv) | low | yes | yes | 1.00 |
| fsbi_sales_yoy_sa | FSBI | sales YOY % (SA), national, month t | known at origin (FSBI released on the 1st of the following month, confirmed by Fiserv) | low | yes | yes | 1.00 |
| fsbi_realsales_mom_sa | FSBI | realsales MOM % (SA), national, month t | known at origin (FSBI released on the 1st of the following month, confirmed by Fiserv); real-index timing UNCONFIRMED | low | yes | yes | 1.00 |
| fsbi_realsales_yoy_sa | FSBI | realsales YOY % (SA), national, month t | known at origin (FSBI released on the 1st of the following month, confirmed by Fiserv); real-index timing UNCONFIRMED | low | yes | yes | 1.00 |
| fsbi_txn_mom_sa | FSBI | txn MOM % (SA), national, month t | known at origin (FSBI released on the 1st of the following month, confirmed by Fiserv) | low | yes | yes | 1.00 |
| fsbi_txn_yoy_sa | FSBI | txn YOY % (SA), national, month t | known at origin (FSBI released on the 1st of the following month, confirmed by Fiserv) | low | yes | yes | 1.00 |
| fsbi_implied_mom_sa | FSBI | implied MOM % (SA), national, month t (implied price index = nominal / real x 100) | known at origin (FSBI released on the 1st of the following month, confirmed by Fiserv); real-index timing UNCONFIRMED | low | yes | yes | 1.00 |
| fsbi_implied_yoy_sa | FSBI | implied YOY % (SA), national, month t (implied price index = nominal / real x 100) | known at origin (FSBI released on the 1st of the following month, confirmed by Fiserv); real-index timing UNCONFIRMED | low | yes | yes | 1.00 |
| fsbi_sales_yoy_nsa | FSBI NSA | sales YoY % (NOT seasonally adjusted), national, month t | known at origin (FSBI released on the 1st of the following month, confirmed by Fiserv) | low | no | yes | 1.00 |
| fsbi_txn_yoy_nsa | FSBI NSA | txn YoY % (NOT seasonally adjusted), national, month t | known at origin (FSBI released on the 1st of the following month, confirmed by Fiserv) | low | no | yes | 1.00 |
| fsbi_sales_mom_sa_l1 | FSBI lag | sales MOM % (SA), 1 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes | 1.00 |
| fsbi_sales_mom_sa_l2 | FSBI lag | sales MOM % (SA), 2 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes | 1.00 |
| fsbi_sales_mom_sa_l3 | FSBI lag | sales MOM % (SA), 3 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes | 1.00 |
| fsbi_sales_yoy_sa_l1 | FSBI lag | sales YOY % (SA), 1 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes | 1.00 |
| fsbi_sales_yoy_sa_l2 | FSBI lag | sales YOY % (SA), 2 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes | 1.00 |
| fsbi_sales_yoy_sa_l3 | FSBI lag | sales YOY % (SA), 3 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes | 1.00 |
| fsbi_sales_mom_sa_ma3 | FSBI moving average | trailing 3-month mean of sales MoM % (SA), ending month t | trailing window, known at origin | low | yes | yes | 1.00 |
| fsbi_sales_mom_sa_ma6 | FSBI moving average | trailing 6-month mean of sales MoM % (SA), ending month t | trailing window, known at origin | low | yes | yes | 1.00 |
| fsbi_sales_yoy_sa_chg3 | FSBI change | sales YoY % (SA) minus its value 3 months earlier | trailing, known at origin | low | yes | yes | 1.00 |
| fsbi_realsales_mom_sa_l1 | FSBI lag | realsales MOM % (SA), 1 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes | 1.00 |
| fsbi_realsales_mom_sa_l2 | FSBI lag | realsales MOM % (SA), 2 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes | 1.00 |
| fsbi_realsales_mom_sa_l3 | FSBI lag | realsales MOM % (SA), 3 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes | 1.00 |
| fsbi_realsales_yoy_sa_l1 | FSBI lag | realsales YOY % (SA), 1 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes | 1.00 |
| fsbi_realsales_yoy_sa_l2 | FSBI lag | realsales YOY % (SA), 2 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes | 1.00 |
| fsbi_realsales_yoy_sa_l3 | FSBI lag | realsales YOY % (SA), 3 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes | 1.00 |
| fsbi_realsales_mom_sa_ma3 | FSBI moving average | trailing 3-month mean of realsales MoM % (SA), ending month t | trailing window, known at origin | low | yes | yes | 1.00 |
| fsbi_realsales_mom_sa_ma6 | FSBI moving average | trailing 6-month mean of realsales MoM % (SA), ending month t | trailing window, known at origin | low | yes | yes | 1.00 |
| fsbi_realsales_yoy_sa_chg3 | FSBI change | realsales YoY % (SA) minus its value 3 months earlier | trailing, known at origin | low | yes | yes | 1.00 |
| fsbi_txn_mom_sa_l1 | FSBI lag | txn MOM % (SA), 1 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes | 1.00 |
| fsbi_txn_mom_sa_l2 | FSBI lag | txn MOM % (SA), 2 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes | 1.00 |
| fsbi_txn_mom_sa_l3 | FSBI lag | txn MOM % (SA), 3 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes | 1.00 |
| fsbi_txn_yoy_sa_l1 | FSBI lag | txn YOY % (SA), 1 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes | 1.00 |
| fsbi_txn_yoy_sa_l2 | FSBI lag | txn YOY % (SA), 2 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes | 1.00 |
| fsbi_txn_yoy_sa_l3 | FSBI lag | txn YOY % (SA), 3 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes | 1.00 |
| fsbi_txn_mom_sa_ma3 | FSBI moving average | trailing 3-month mean of txn MoM % (SA), ending month t | trailing window, known at origin | low | yes | yes | 1.00 |
| fsbi_txn_mom_sa_ma6 | FSBI moving average | trailing 6-month mean of txn MoM % (SA), ending month t | trailing window, known at origin | low | yes | yes | 1.00 |
| fsbi_txn_yoy_sa_chg3 | FSBI change | txn YoY % (SA) minus its value 3 months earlier | trailing, known at origin | low | yes | yes | 1.00 |
| fsbi_implied_mom_sa_l1 | FSBI lag | implied MOM % (SA), 1 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes | 1.00 |
| fsbi_implied_mom_sa_l2 | FSBI lag | implied MOM % (SA), 2 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes | 1.00 |
| fsbi_implied_mom_sa_l3 | FSBI lag | implied MOM % (SA), 3 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes | 1.00 |
| fsbi_implied_yoy_sa_l1 | FSBI lag | implied YOY % (SA), 1 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes | 1.00 |
| fsbi_implied_yoy_sa_l2 | FSBI lag | implied YOY % (SA), 2 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes | 1.00 |
| fsbi_implied_yoy_sa_l3 | FSBI lag | implied YOY % (SA), 3 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes | 1.00 |
| fsbi_implied_mom_sa_ma3 | FSBI moving average | trailing 3-month mean of implied MoM % (SA), ending month t | trailing window, known at origin | low | yes | yes | 1.00 |
| fsbi_implied_mom_sa_ma6 | FSBI moving average | trailing 6-month mean of implied MoM % (SA), ending month t | trailing window, known at origin | low | yes | yes | 1.00 |
| fsbi_implied_yoy_sa_chg3 | FSBI change | implied YoY % (SA) minus its value 3 months earlier | trailing, known at origin | low | yes | yes | 1.00 |
| fsbi_sales_yoy_nsa_l1 | FSBI NSA lag | sales YoY % (NOT seasonally adjusted), 1 month(s) earlier | known at origin; unaffected by seasonal-factor revisions | low | no | yes | 1.00 |
| fsbi_sales_yoy_nsa_l2 | FSBI NSA lag | sales YoY % (NOT seasonally adjusted), 2 month(s) earlier | known at origin; unaffected by seasonal-factor revisions | low | no | yes | 1.00 |
| fsbi_sales_yoy_nsa_l3 | FSBI NSA lag | sales YoY % (NOT seasonally adjusted), 3 month(s) earlier | known at origin; unaffected by seasonal-factor revisions | low | no | yes | 1.00 |
| fsbi_sales_yoy_nsa_ma3 | FSBI NSA moving average | trailing 3-month mean of sales YoY % (NSA), ending month t | trailing window, known at origin | low | no | yes | 1.00 |
| fsbi_sales_yoy_nsa_chg3 | FSBI NSA change | sales YoY % (NSA) minus its value 3 months earlier | trailing, known at origin | low | no | yes | 1.00 |
| fsbi_txn_yoy_nsa_l1 | FSBI NSA lag | txn YoY % (NOT seasonally adjusted), 1 month(s) earlier | known at origin; unaffected by seasonal-factor revisions | low | no | yes | 1.00 |
| fsbi_txn_yoy_nsa_l2 | FSBI NSA lag | txn YoY % (NOT seasonally adjusted), 2 month(s) earlier | known at origin; unaffected by seasonal-factor revisions | low | no | yes | 1.00 |
| fsbi_txn_yoy_nsa_l3 | FSBI NSA lag | txn YoY % (NOT seasonally adjusted), 3 month(s) earlier | known at origin; unaffected by seasonal-factor revisions | low | no | yes | 1.00 |
| fsbi_txn_yoy_nsa_ma3 | FSBI NSA moving average | trailing 3-month mean of txn YoY % (NSA), ending month t | trailing window, known at origin | low | no | yes | 1.00 |
| fsbi_txn_yoy_nsa_chg3 | FSBI NSA change | txn YoY % (NSA) minus its value 3 months earlier | trailing, known at origin | low | no | yes | 1.00 |
| pce_mom_l1 | PCE/CPI lag | PCE MoM % for month t-1, as published on the origin date | real-time vintage | low | no | yes | 0.95 |
| pce_yoy_l1 | PCE/CPI lag | PCE YoY % for month t-1, as published on the origin date | real-time vintage | low | no | yes | 0.95 |
| pce_mom_l2 | PCE/CPI lag | PCE MoM % for month t-2, as published on the origin date | real-time vintage | low | no | yes | 0.99 |
| pce_yoy_l2 | PCE/CPI lag | PCE YoY % for month t-2, as published on the origin date | real-time vintage | low | no | yes | 0.99 |
| pce_mom_l3 | PCE/CPI lag | PCE MoM % for month t-3, as published on the origin date | real-time vintage | low | no | yes | 1.00 |
| pce_yoy_l3 | PCE/CPI lag | PCE YoY % for month t-3, as published on the origin date | real-time vintage | low | no | yes | 1.00 |
| pcepi_mom_l1 | PCE/CPI lag | PCEPI MoM % for month t-1, as published on the origin date | real-time vintage | low | no | yes | 0.95 |
| pcepi_yoy_l1 | PCE/CPI lag | PCEPI YoY % for month t-1, as published on the origin date | real-time vintage | low | no | yes | 0.95 |
| pcepi_mom_l2 | PCE/CPI lag | PCEPI MoM % for month t-2, as published on the origin date | real-time vintage | low | no | yes | 0.99 |
| pcepi_yoy_l2 | PCE/CPI lag | PCEPI YoY % for month t-2, as published on the origin date | real-time vintage | low | no | yes | 0.99 |
| pcepi_mom_l3 | PCE/CPI lag | PCEPI MoM % for month t-3, as published on the origin date | real-time vintage | low | no | yes | 1.00 |
| pcepi_yoy_l3 | PCE/CPI lag | PCEPI YoY % for month t-3, as published on the origin date | real-time vintage | low | no | yes | 1.00 |
| pcepilfe_mom_l1 | PCE/CPI lag | PCEPILFE MoM % for month t-1, as published on the origin date | real-time vintage | low | no | yes | 0.95 |
| pcepilfe_yoy_l1 | PCE/CPI lag | PCEPILFE YoY % for month t-1, as published on the origin date | real-time vintage | low | no | yes | 0.95 |
| pcepilfe_mom_l2 | PCE/CPI lag | PCEPILFE MoM % for month t-2, as published on the origin date | real-time vintage | low | no | yes | 0.99 |
| pcepilfe_yoy_l2 | PCE/CPI lag | PCEPILFE YoY % for month t-2, as published on the origin date | real-time vintage | low | no | yes | 0.99 |
| pcepilfe_mom_l3 | PCE/CPI lag | PCEPILFE MoM % for month t-3, as published on the origin date | real-time vintage | low | no | yes | 1.00 |
| pcepilfe_yoy_l3 | PCE/CPI lag | PCEPILFE YoY % for month t-3, as published on the origin date | real-time vintage | low | no | yes | 1.00 |
| cpiaucsl_mom_l0 | PCE/CPI lag | CPIAUCSL MoM % for month t-0, as published on the origin date | real-time vintage | low | no | yes | 0.96 |
| cpiaucsl_yoy_l0 | PCE/CPI lag | CPIAUCSL YoY % for month t-0, as published on the origin date | real-time vintage | low | no | yes | 0.97 |
| cpiaucsl_mom_l1 | PCE/CPI lag | CPIAUCSL MoM % for month t-1, as published on the origin date | real-time vintage | low | no | yes | 0.97 |
| cpiaucsl_yoy_l1 | PCE/CPI lag | CPIAUCSL YoY % for month t-1, as published on the origin date | real-time vintage | low | no | yes | 0.99 |
| cpiaucsl_mom_l2 | PCE/CPI lag | CPIAUCSL MoM % for month t-2, as published on the origin date | real-time vintage | low | no | yes | 0.97 |
| cpiaucsl_yoy_l2 | PCE/CPI lag | CPIAUCSL YoY % for month t-2, as published on the origin date | real-time vintage | low | no | yes | 0.99 |
| cpiaucsl_mom_l3 | PCE/CPI lag | CPIAUCSL MoM % for month t-3, as published on the origin date | real-time vintage | low | no | yes | 0.97 |
| cpiaucsl_yoy_l3 | PCE/CPI lag | CPIAUCSL YoY % for month t-3, as published on the origin date | real-time vintage | low | no | yes | 0.99 |
| cpilfesl_mom_l0 | PCE/CPI lag | CPILFESL MoM % for month t-0, as published on the origin date | real-time vintage | low | no | yes | 0.96 |
| cpilfesl_yoy_l0 | PCE/CPI lag | CPILFESL YoY % for month t-0, as published on the origin date | real-time vintage | low | no | yes | 0.97 |
| cpilfesl_mom_l1 | PCE/CPI lag | CPILFESL MoM % for month t-1, as published on the origin date | real-time vintage | low | no | yes | 0.97 |
| cpilfesl_yoy_l1 | PCE/CPI lag | CPILFESL YoY % for month t-1, as published on the origin date | real-time vintage | low | no | yes | 0.99 |
| cpilfesl_mom_l2 | PCE/CPI lag | CPILFESL MoM % for month t-2, as published on the origin date | real-time vintage | low | no | yes | 0.97 |
| cpilfesl_yoy_l2 | PCE/CPI lag | CPILFESL YoY % for month t-2, as published on the origin date | real-time vintage | low | no | yes | 0.99 |
| cpilfesl_mom_l3 | PCE/CPI lag | CPILFESL MoM % for month t-3, as published on the origin date | real-time vintage | low | no | yes | 0.97 |
| cpilfesl_yoy_l3 | PCE/CPI lag | CPILFESL YoY % for month t-3, as published on the origin date | real-time vintage | low | no | yes | 0.99 |
| pcedg_mom_l1 | PCE component | PCEDG MoM % for month t-1, as published on the origin date | vintage; same BEA release as PCE | low | no | yes | 0.95 |
| pcedg_yoy_l1 | PCE component | PCEDG YoY % for month t-1, as published on the origin date | vintage; same BEA release as PCE | low | no | yes | 0.95 |
| pcend_mom_l1 | PCE component | PCEND MoM % for month t-1, as published on the origin date | vintage; same BEA release as PCE | low | no | yes | 0.95 |
| pcend_yoy_l1 | PCE component | PCEND YoY % for month t-1, as published on the origin date | vintage; same BEA release as PCE | low | no | yes | 0.95 |
| pces_mom_l1 | PCE component | PCES MoM % for month t-1, as published on the origin date | vintage; same BEA release as PCE | low | no | yes | 0.95 |
| pces_yoy_l1 | PCE component | PCES YoY % for month t-1, as published on the origin date | vintage; same BEA release as PCE | low | no | yes | 0.95 |
| pcec96_mom_l1 | PCE component | PCEC96 MoM % for month t-1, as published on the origin date | vintage; same BEA release as PCE | low | no | yes | 0.95 |
| pcec96_yoy_l1 | PCE component | PCEC96 YoY % for month t-1, as published on the origin date | vintage; same BEA release as PCE | low | no | yes | 0.95 |
| unrate_l0 | macro | unemployment rate, month t-0 | real-time vintages; earliest usable lag = 0 | low | no | yes | 0.97 |
| unrate_chg1_l0 | macro | 1-month change in unemployment rate, month t-0 | real-time vintages; earliest usable lag = 0 | low | no | yes | 0.96 |
| unrate_chg3_l0 | macro | 3-month change in unemployment rate, month t-0 | real-time vintages; earliest usable lag = 0 | low | no | yes | 0.96 |
| umcsent_l1 | macro | consumer sentiment, month t-1 | current data with ASSUMED release lag of 28 days; earliest usable lag = 1 | low | no | yes | 1.00 |
| umcsent_chg1_l1 | macro | 1-month change in consumer sentiment, month t-1 | current data with ASSUMED release lag of 28 days; earliest usable lag = 1 | low | no | yes | 1.00 |
| rsafs_mom_l0 | macro | retail sales MoM %, month t-0 | real-time vintages; earliest usable lag = 0 | low | no | yes | 0.91 |
| rsafs_yoy_l0 | macro | retail sales YoY %, month t-0 | real-time vintages; earliest usable lag = 0 | low | no | yes | 0.91 |
| fedfunds_l0 | macro | FEDFUNDS level, month t-0 | current data with ASSUMED release lag of 1 days; earliest usable lag = 0 | low | no | yes | 1.00 |
| fedfunds_chg3_l0 | macro | 3-month change in FEDFUNDS, month t-0 | current data with ASSUMED release lag of 1 days; earliest usable lag = 0 | low | no | yes | 1.00 |
| gs10_l0 | macro | GS10 level, month t-0 | current data with ASSUMED release lag of 1 days; earliest usable lag = 0 | low | no | yes | 1.00 |
| gs10_chg3_l0 | macro | 3-month change in GS10, month t-0 | current data with ASSUMED release lag of 1 days; earliest usable lag = 0 | low | no | yes | 1.00 |
| spread_10y_ff_l0 | macro | 10-year Treasury minus fed funds, month t-0 | current data with assumed release lags | low | no | yes | 1.00 |
| gdp_qoq_ann | macro (quarterly) | annualized quarter-on-quarter real GDP growth, latest quarter published by the origin | real-time vintages (first release + revisions known at the origin) | low | no | yes | 1.00 |
| gdp_yoy | macro (quarterly) | year-on-year real GDP growth, latest quarter published by the origin | real-time vintages (first release + revisions known at the origin) | low | no | yes | 1.00 |
| gdp_quarter_age_months | macro (quarterly) | months between the end of that latest quarter and month t | real-time vintages (first release + revisions known at the origin) | low | no | yes | 1.00 |
| state_sales_yoy_sa_mean | FSBI breadth | mean of sales_yoy_sa across the 50 state total series (equal-weighted; no sales weights available) | known at origin | low | yes | yes | 1.00 |
| state_sales_yoy_sa_std | FSBI breadth | std of sales_yoy_sa across the 50 state total series (equal-weighted; no sales weights available) | known at origin | low | yes | yes | 1.00 |
| state_sales_yoy_sa_pos_share | FSBI breadth | pos share of sales_yoy_sa across the 50 state total series (equal-weighted; no sales weights available) | known at origin | low | yes | yes | 1.00 |
| state_sales_mom_sa_mean | FSBI breadth | mean of sales_mom_sa across the 50 state total series (equal-weighted; no sales weights available) | known at origin | low | yes | yes | 1.00 |
| state_sales_mom_sa_std | FSBI breadth | std of sales_mom_sa across the 50 state total series (equal-weighted; no sales weights available) | known at origin | low | yes | yes | 1.00 |
| state_sales_mom_sa_pos_share | FSBI breadth | pos share of sales_mom_sa across the 50 state total series (equal-weighted; no sales weights available) | known at origin | low | yes | yes | 1.00 |
| sec_23_sales_yoy_sa | FSBI sector | US sector NAICS 23: sales_yoy_sa (some sectors have blank months) | known at origin | low | yes | yes | 1.00 |
| sec_42_sales_yoy_sa | FSBI sector | US sector NAICS 42: sales_yoy_sa (some sectors have blank months) | known at origin | low | yes | yes | 1.00 |
| sec_44_45_sales_yoy_sa | FSBI sector | US sector NAICS 44-45: sales_yoy_sa (some sectors have blank months) | known at origin | low | yes | yes | 0.95 |
| sec_48_49_sales_yoy_sa | FSBI sector | US sector NAICS 48-49: sales_yoy_sa (some sectors have blank months) | known at origin | low | yes | yes | 1.00 |
| sec_51_sales_yoy_sa | FSBI sector | US sector NAICS 51: sales_yoy_sa (some sectors have blank months) | known at origin | low | yes | yes | 1.00 |
| sec_53_sales_yoy_sa | FSBI sector | US sector NAICS 53: sales_yoy_sa (some sectors have blank months) | known at origin | low | yes | yes | 1.00 |
| sec_54_sales_yoy_sa | FSBI sector | US sector NAICS 54: sales_yoy_sa (some sectors have blank months) | known at origin | low | yes | yes | 1.00 |
| sec_56_sales_yoy_sa | FSBI sector | US sector NAICS 56: sales_yoy_sa (some sectors have blank months) | known at origin | low | yes | yes | 1.00 |
| sec_61_sales_yoy_sa | FSBI sector | US sector NAICS 61: sales_yoy_sa (some sectors have blank months) | known at origin | low | yes | yes | 1.00 |
| sec_62_sales_yoy_sa | FSBI sector | US sector NAICS 62: sales_yoy_sa (some sectors have blank months) | known at origin | low | yes | yes | 0.99 |
| sec_71_sales_yoy_sa | FSBI sector | US sector NAICS 71: sales_yoy_sa (some sectors have blank months) | known at origin | low | yes | yes | 0.99 |
| sec_72_sales_yoy_sa | FSBI sector | US sector NAICS 72: sales_yoy_sa (some sectors have blank months) | known at origin | low | yes | yes | 0.96 |
| sec_81_sales_yoy_sa | FSBI sector | US sector NAICS 81: sales_yoy_sa (some sectors have blank months) | known at origin | low | yes | yes | 1.00 |
| sec_23_sales_mom_sa | FSBI sector | US sector NAICS 23: sales_mom_sa (some sectors have blank months) | known at origin | low | yes | yes | 1.00 |
| sec_42_sales_mom_sa | FSBI sector | US sector NAICS 42: sales_mom_sa (some sectors have blank months) | known at origin | low | yes | yes | 1.00 |
| sec_44_45_sales_mom_sa | FSBI sector | US sector NAICS 44-45: sales_mom_sa (some sectors have blank months) | known at origin | low | yes | yes | 0.96 |
| sec_48_49_sales_mom_sa | FSBI sector | US sector NAICS 48-49: sales_mom_sa (some sectors have blank months) | known at origin | low | yes | yes | 1.00 |
| sec_51_sales_mom_sa | FSBI sector | US sector NAICS 51: sales_mom_sa (some sectors have blank months) | known at origin | low | yes | yes | 1.00 |
| sec_53_sales_mom_sa | FSBI sector | US sector NAICS 53: sales_mom_sa (some sectors have blank months) | known at origin | low | yes | yes | 1.00 |
| sec_54_sales_mom_sa | FSBI sector | US sector NAICS 54: sales_mom_sa (some sectors have blank months) | known at origin | low | yes | yes | 1.00 |
| sec_56_sales_mom_sa | FSBI sector | US sector NAICS 56: sales_mom_sa (some sectors have blank months) | known at origin | low | yes | yes | 1.00 |
| sec_61_sales_mom_sa | FSBI sector | US sector NAICS 61: sales_mom_sa (some sectors have blank months) | known at origin | low | yes | yes | 1.00 |
| sec_62_sales_mom_sa | FSBI sector | US sector NAICS 62: sales_mom_sa (some sectors have blank months) | known at origin | low | yes | yes | 0.99 |
| sec_71_sales_mom_sa | FSBI sector | US sector NAICS 71: sales_mom_sa (some sectors have blank months) | known at origin | low | yes | yes | 0.99 |
| sec_72_sales_mom_sa | FSBI sector | US sector NAICS 72: sales_mom_sa (some sectors have blank months) | known at origin | low | yes | yes | 0.96 |
| sec_81_sales_mom_sa | FSBI sector | US sector NAICS 81: sales_mom_sa (some sectors have blank months) | known at origin | low | yes | yes | 1.00 |

### Columns of `fsbi_panel_features`

| column | family | description | timing_rule | leakage_risk | sa_revision_risk | use_in_baseline | share_nonblank |
|---|---|---|---|---|---|---|---|
| fsbi_sales_mom_sa_l1 | FSBI lag | sales MOM % (SA), 1 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes |  |
| fsbi_sales_mom_sa_l2 | FSBI lag | sales MOM % (SA), 2 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes |  |
| fsbi_sales_mom_sa_l3 | FSBI lag | sales MOM % (SA), 3 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes |  |
| fsbi_sales_yoy_sa_l1 | FSBI lag | sales YOY % (SA), 1 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes |  |
| fsbi_sales_yoy_sa_l2 | FSBI lag | sales YOY % (SA), 2 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes |  |
| fsbi_sales_yoy_sa_l3 | FSBI lag | sales YOY % (SA), 3 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes |  |
| fsbi_sales_mom_sa_ma3 | FSBI moving average | trailing 3-month mean of sales MoM % (SA), ending month t | trailing window, known at origin | low | yes | yes |  |
| fsbi_sales_mom_sa_ma6 | FSBI moving average | trailing 6-month mean of sales MoM % (SA), ending month t | trailing window, known at origin | low | yes | yes |  |
| fsbi_sales_yoy_sa_chg3 | FSBI change | sales YoY % (SA) minus its value 3 months earlier | trailing, known at origin | low | yes | yes |  |
| fsbi_realsales_mom_sa_l1 | FSBI lag | realsales MOM % (SA), 1 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes |  |
| fsbi_realsales_mom_sa_l2 | FSBI lag | realsales MOM % (SA), 2 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes |  |
| fsbi_realsales_mom_sa_l3 | FSBI lag | realsales MOM % (SA), 3 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes |  |
| fsbi_realsales_yoy_sa_l1 | FSBI lag | realsales YOY % (SA), 1 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes |  |
| fsbi_realsales_yoy_sa_l2 | FSBI lag | realsales YOY % (SA), 2 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes |  |
| fsbi_realsales_yoy_sa_l3 | FSBI lag | realsales YOY % (SA), 3 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes |  |
| fsbi_realsales_mom_sa_ma3 | FSBI moving average | trailing 3-month mean of realsales MoM % (SA), ending month t | trailing window, known at origin | high | yes | no |  |
| fsbi_realsales_mom_sa_ma6 | FSBI moving average | trailing 6-month mean of realsales MoM % (SA), ending month t | trailing window, known at origin | high | yes | no |  |
| fsbi_realsales_yoy_sa_chg3 | FSBI change | realsales YoY % (SA) minus its value 3 months earlier | trailing, known at origin | high | yes | no |  |
| fsbi_txn_mom_sa_l1 | FSBI lag | txn MOM % (SA), 1 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes |  |
| fsbi_txn_mom_sa_l2 | FSBI lag | txn MOM % (SA), 2 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes |  |
| fsbi_txn_mom_sa_l3 | FSBI lag | txn MOM % (SA), 3 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes |  |
| fsbi_txn_yoy_sa_l1 | FSBI lag | txn YOY % (SA), 1 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes |  |
| fsbi_txn_yoy_sa_l2 | FSBI lag | txn YOY % (SA), 2 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes |  |
| fsbi_txn_yoy_sa_l3 | FSBI lag | txn YOY % (SA), 3 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes |  |
| fsbi_txn_mom_sa_ma3 | FSBI moving average | trailing 3-month mean of txn MoM % (SA), ending month t | trailing window, known at origin | low | yes | yes |  |
| fsbi_txn_mom_sa_ma6 | FSBI moving average | trailing 6-month mean of txn MoM % (SA), ending month t | trailing window, known at origin | low | yes | yes |  |
| fsbi_txn_yoy_sa_chg3 | FSBI change | txn YoY % (SA) minus its value 3 months earlier | trailing, known at origin | low | yes | yes |  |
| fsbi_implied_mom_sa_l1 | FSBI lag | implied MOM % (SA), 1 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes |  |
| fsbi_implied_mom_sa_l2 | FSBI lag | implied MOM % (SA), 2 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes |  |
| fsbi_implied_mom_sa_l3 | FSBI lag | implied MOM % (SA), 3 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes |  |
| fsbi_implied_yoy_sa_l1 | FSBI lag | implied YOY % (SA), 1 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes |  |
| fsbi_implied_yoy_sa_l2 | FSBI lag | implied YOY % (SA), 2 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes |  |
| fsbi_implied_yoy_sa_l3 | FSBI lag | implied YOY % (SA), 3 month(s) earlier | known at origin (FSBI for month t is published first) | low | yes | yes |  |
| fsbi_implied_mom_sa_ma3 | FSBI moving average | trailing 3-month mean of implied MoM % (SA), ending month t | trailing window, known at origin | high | yes | no |  |
| fsbi_implied_mom_sa_ma6 | FSBI moving average | trailing 6-month mean of implied MoM % (SA), ending month t | trailing window, known at origin | high | yes | no |  |
| fsbi_implied_yoy_sa_chg3 | FSBI change | implied YoY % (SA) minus its value 3 months earlier | trailing, known at origin | high | yes | no |  |
| fsbi_sales_yoy_nsa_l1 | FSBI NSA lag | sales YoY % (NOT seasonally adjusted), 1 month(s) earlier | known at origin; unaffected by seasonal-factor revisions | low | no | yes |  |
| fsbi_sales_yoy_nsa_l2 | FSBI NSA lag | sales YoY % (NOT seasonally adjusted), 2 month(s) earlier | known at origin; unaffected by seasonal-factor revisions | low | no | yes |  |
| fsbi_sales_yoy_nsa_l3 | FSBI NSA lag | sales YoY % (NOT seasonally adjusted), 3 month(s) earlier | known at origin; unaffected by seasonal-factor revisions | low | no | yes |  |
| fsbi_sales_yoy_nsa_ma3 | FSBI NSA moving average | trailing 3-month mean of sales YoY % (NSA), ending month t | trailing window, known at origin | low | no | yes |  |
| fsbi_sales_yoy_nsa_chg3 | FSBI NSA change | sales YoY % (NSA) minus its value 3 months earlier | trailing, known at origin | low | no | yes |  |
| fsbi_txn_yoy_nsa_l1 | FSBI NSA lag | txn YoY % (NOT seasonally adjusted), 1 month(s) earlier | known at origin; unaffected by seasonal-factor revisions | low | no | yes |  |
| fsbi_txn_yoy_nsa_l2 | FSBI NSA lag | txn YoY % (NOT seasonally adjusted), 2 month(s) earlier | known at origin; unaffected by seasonal-factor revisions | low | no | yes |  |
| fsbi_txn_yoy_nsa_l3 | FSBI NSA lag | txn YoY % (NOT seasonally adjusted), 3 month(s) earlier | known at origin; unaffected by seasonal-factor revisions | low | no | yes |  |
| fsbi_txn_yoy_nsa_ma3 | FSBI NSA moving average | trailing 3-month mean of txn YoY % (NSA), ending month t | trailing window, known at origin | low | no | yes |  |
| fsbi_txn_yoy_nsa_chg3 | FSBI NSA change | txn YoY % (NSA) minus its value 3 months earlier | trailing, known at origin | low | no | yes |  |
| fsbi_implied_idx_sa | FSBI | implied price index = nominal SA sales index / real SA sales index x 100 | known at origin; real-index timing UNCONFIRMED | high | yes | no |  |
| fsbi_implied_mom_sa | FSBI | MoM % of the implied price index | known at origin; real-index timing UNCONFIRMED | high | yes | no |  |
| fsbi_implied_yoy_sa | FSBI | YoY % of the implied price index | known at origin; real-index timing UNCONFIRMED | high | yes | no |  |
