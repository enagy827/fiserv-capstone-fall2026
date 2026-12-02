# Streamlit copy of the dashboard, with walkthrough mode

A separate copy of the Phase 6 dashboard for presenting it. **It doesn't import or change anything in `dashboard/`**:
the chart and text code was copied from `dashboard/` (Dec 2 version, PR #18) into `fsbi_core/`, so the Dash app and
this app can each be edited without affecting the other.

```
pip install -r streamlit_app/requirements.txt
streamlit run streamlit_app/app.py            # from the repo root; opens http://localhost:8501
```

Add `?tour=1` to the address to open with the walkthrough already on.

## What's in it

- The Dash app's five tabs, plus **How a trade works**: one real Kalshi trade (core PCE, May 2025, after CPI, FSBI
  arm) followed from forecast to settlement, then all 19 trades against the average-based benchmark. Every number
  comes from `reports/tables/p4_01_trades.csv` and `p5_01_comparison.csv`.
- **Walkthrough mode** (toggle at the top right): 20 steps. How the dashboard is set up, one step per tab, three
  steps on the summary, the 9-part strategy walkthrough on "How a trade works" (the only steps that quote numbers
  and conclusions), then the recommendations. The section being explained stays bright, the rest of the page is
  dimmed, and a box on the right explains it. Next/Back buttons, or the arrow keys, Page Up/Page Down (most
  presentation clickers) and Esc to exit.
- **An ⓘ icon in the corner of every section** for people exploring on their own: a click opens a short note on what
  the section is and how to read it. The icons are hidden while the walkthrough is on.

## Files

| File | What it is |
|---|---|
| `app.py` | Layout, pages and the walkthrough box |
| `tour.py` | **All the explanation text.** `steps()` is the walkthrough; `info()` is the text behind each ⓘ icon (the same tutorial wording, plus `EXTRA_INFO` for sections the walkthrough doesn't visit). Each step names its tab, the section it spotlights and any menu choices it sets |
| `trade_example.py` | The "How a trade works" numbers and charts (change `EXAMPLE_MONTH` to follow a different month) |
| `fsbi_core/` | Copies of `dashboard/data.py`, `figures.py`, `story.py` and the text from `dashboard/app.py` |
| `fsbi_data/monthly_national.csv` | Copy of Phase 1's monthly national table for the online app |
| `style.css` | The look (same colours as the Dash app) |
| `requirements.txt` | What Streamlit Community Cloud installs (it reads this file before the root one) |
| `../.streamlit/config.toml` | Theme |

## Data

Like the Dash app it reads `reports/tables/`. The FSBI time-series chart and the scatter on the FSBI tab read
`data/interim/monthly_national.csv` when it's there, and otherwise `streamlit_app/fsbi_data/monthly_national.csv`, a
copy committed so the online app can draw them (Emma, Dec 2: the data is public and the repo and app are public).

## Putting it online (Streamlit Community Cloud, free)

1. Sign in at share.streamlit.io with GitHub (the account that owns the repo).
2. **Create app** → deploy from GitHub → repository `enagy827/fiserv-capstone-fall2026`, branch `main`, main file
   `streamlit_app/app.py`. Pick a URL under Advanced settings if you want one, then **Deploy**.
3. The app redeploys by itself whenever `main` changes.
4. Sharing: an app from a private repository starts private. Use **Share → Make this app public** for an
   anyone-with-the-link URL, or invite people by email.
