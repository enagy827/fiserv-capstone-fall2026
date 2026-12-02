# Streamlit copy of the dashboard, with walkthrough mode

A separate copy of the Phase 6 dashboard for presenting it. **It doesn't import or change anything in `dashboard/`**:
the chart and text code was copied from `dashboard/` (Dec 2 version, PR #18) into `fsbi_core/`, so the Dash app and
this app can each be edited without affecting the other.

```
pip install -r streamlit_app/requirements.txt
streamlit run streamlit_app/app.py            # from the repo root; opens http://localhost:8501
```

Add `?tour=1` to the address to open with the short demo tour already on (`?tour=full` for the full tour).

## What's in it

- The Dash app's five tabs, plus **How a trade works**: one real Kalshi trade (core PCE, May 2025, after CPI, FSBI
  arm) followed from forecast to settlement, then all 19 trades against the average-based benchmark. Every number
  comes from `reports/tables/p4_01_trades.csv` and `p5_01_comparison.csv`.
- **Walkthrough mode** (toggle at the top right), in two lengths: a **short demo** of 12 steps (about 10 minutes, the default) and the **full tour** of 27 steps. General steps explain where things are and how to read them; only the 7-part strategy walkthrough quotes numbers and conclusions. The section being explained stays bright, the rest of
  the page is dimmed, and a box on the right explains it in plain words. Next/Back buttons, or the arrow keys,
  Page Up/Page Down (most presentation clickers) and Esc to exit.

## Files

| File | What it is |
|---|---|
| `app.py` | Layout, pages and the walkthrough box |
| `tour.py` | **The words of every walkthrough step.** Edit here. `steps()` is the full tour; `short_steps()` is the 12-step demo (4 tutorial steps, the 7-part strategy walkthrough, recommendations). Each step names its tab, the section it spotlights and any menu choices it sets |
| `trade_example.py` | The "How a trade works" numbers and charts (change `EXAMPLE_MONTH` to follow a different month) |
| `fsbi_core/` | Copies of `dashboard/data.py`, `figures.py`, `story.py` and the text from `dashboard/app.py` |
| `style.css` | The look (same colours as the Dash app) |
| `requirements.txt` | What Streamlit Community Cloud installs (it reads this file before the root one) |
| `../.streamlit/config.toml` | Theme |

## Data

Like the Dash app it reads `reports/tables/` only. The FSBI time-series chart and the scatter on the FSBI tab need
`data/interim/monthly_national.csv`, which isn't in git. Without it those two charts show a note and the walkthrough
skips that step in the full tour (26 steps instead of 27; the short tour doesn't use it).

## Putting it online (Streamlit Community Cloud, free)

1. Sign in at share.streamlit.io with GitHub (the account that owns the repo).
2. **Create app** → deploy from GitHub → repository `enagy827/fiserv-capstone-fall2026`, branch `main`, main file
   `streamlit_app/app.py`. Pick a URL under Advanced settings if you want one, then **Deploy**.
3. The app redeploys by itself whenever `main` changes.
4. Sharing: an app from a private repository starts private. Use **Share → Make this app public** for an
   anyone-with-the-link URL, or invite people by email.
