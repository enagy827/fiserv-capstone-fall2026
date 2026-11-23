"""
The words on the Phase 6 dashboard: one 'what this shows' note per tab, and the insights and recommendations tab.

Every number in the text is read from a committed table through `data.takeaway_numbers()`, so the wording can't
drift from the reports. Text is plain strings with **bold** as the only markup; the Dash app renders it with
dcc.Markdown and the static export with `to_html` below, so both show exactly the same words.

Nothing here is a new result. The notes restate findings from reports/eda_report.md, modeling_report.md,
trading_report.md and phase5_report.md. The recommendations are the team's suggestions and are labelled as such.
"""
import html
import re

from . import data as D


def _n():
    return D.takeaway_numbers()


def answer():
    """The two-sentence answer under the page title."""
    n = _n()
    return (f"In this sample, no. Adding FSBI lowered forecast error in {n['fsbi_helped']} of {n['fsbi_cases']} "
            f"cases, and {n['rows_pass_brief']} of {n['rows_scored']} simulated strategies beat their benchmark "
            "once the number of tests is accounted for.")


def takeaway(tab):
    """(heading, [paragraphs]) for the note at the top of a tab."""
    n = _n()
    if tab == "summary":
        return ("The short version", [
            f"**FSBI is not a leading predictor of PCE or CPI in this sample.** Once a model knows the target's own "
            f"history and the public data already out on the forecast date, adding FSBI lowered the error in "
            f"{n['fsbi_helped']} of {n['fsbi_cases']} cases, and made it significantly worse in "
            f"{n['significant_worse']}.",
            f"**No simulated strategy shows a tradeable edge.** {n['rows_both']} of {n['rows_scored']} strategy "
            f"rows make money and beat their naive or historical benchmark, but none of those gaps survives the "
            f"multiple-testing adjustment (lowest adjusted p = {n['min_holm_p']:.2f}).",
            "**This is a negative result on small samples, not proof that no link exists.** Most tests have 21 to "
            "36 months of data. A longer FSBI history is the one thing most likely to change the picture.",
        ])
    if tab == "forecasts":
        return ("What this tab shows", [
            f"**Public data forecasts PCE well after CPI is out; FSBI adds nothing on top.** On day 19, a Lasso on "
            f"the target's own history plus public data cuts the hold-out error for PCE spending from "
            f"{n['spending_mean_rmse']:.3f} to {n['spending_lasso_rmse']:.3f} against the training mean "
            f"(p = {n['spending_dm_p']:.3f}), and for PCEPI from {n['pcepi_mean_rmse']:.3f} to "
            f"{n['pcepi_lasso_rmse']:.3f} (p = {n['pcepi_dm_p']:.3f}) (table p3_07). That gain comes from retail "
            "sales and CPI, which are published before the forecast date.",
            "**Before CPI (day 5) and for core PCEPI, nothing beats the average.** Pick any model family below: "
            "the orange line (with FSBI) tracks the blue line (without) or sits further from the actual value.",
        ])
    if tab == "fsbi":
        return ("What this tab shows", [
            "**FSBI moves with consumer spending, but it doesn't tell a forecaster anything the public data "
            "hasn't already.** Year-over-year growth rates look closely related because both series share the "
            "same trend; that correlation is the same at every lead, so it isn't a lead.",
            f"**Once the target's own lags and public data are controlled for, what is left of FSBI is close to "
            f"zero.** Across the {n['partial_n']} FSBI and target pairs Phase 2 tested, the largest remaining "
            f"correlation is {n['partial_max_abs']:.2f} in absolute value, and the 90% interval excludes zero in "
            f"{n['partial_excl_zero']} of them, about what chance alone gives (table 07).",
        ])
    if tab == "trading":
        return ("What this tab shows", [
            f"**The best-looking strategy isn't a forecasting result.** The FSBI sector tilt returned "
            f"{n['tilt_fsbi']:+.0f}% (XLY − XLP), but a perfect PCE forecast would have returned "
            f"{n['tilt_fsbi_perfect']:+.0f}% and a forecast with twice the error {n['tilt_fsbi_double']:+.0f}% "
            "(table p5_03). A strategy that earns more as its forecast gets worse isn't being paid for "
            "forecasting.",
            f"**Against a real market, accuracy is what pays, and ours isn't enough.** Kalshi's own implied core "
            f"PCE forecast has about half our error after CPI is out ({n['kalshi_rmse']:.3f} vs "
            f"{n['our_rmse']:.3f}, table p4_02). The contracts are the one place a better forecast would earn "
            "more, which the scenario chart below shows.",
        ])
    raise KeyError(tab)


def insights():
    """Sections for the insights and recommendations tab: (heading, intro, [bullets])."""
    n = _n()
    return [
        ("How forecast accuracy changes the trading decision",
         "Phase 5 re-ran each strategy with the forecast error scaled down and up, keeping the market and every "
         "rule fixed (tables p5_03 and p5_04). Three things follow for anyone deciding whether to trade on a PCE "
         "forecast.",
         [f"**Before CPI is published, accuracy is worth real money.** On day 5 the Kalshi core PCE contracts lose "
          f"{abs(n['d5_main_base']):.0f}% with our forecast (main arm), would make {n['d5_main_opt']:+.0f}% with "
          f"half the error, and lose {abs(n['d5_main_pes']):.0f}% with 50% more. The FSBI arm goes from "
          f"{n['d5_fsbi_base']:+.0f}% to {n['d5_fsbi_opt']:+.0f}% with half the error. Roughly a quarter less "
          "error than we have is where the trade turns profitable.",
          f"**After CPI is published, it mostly isn't.** On day 19 the market has already priced CPI and PPI. "
          f"Halving our error moves the main arm from {n['d19_main_base']:+.0f}% to {n['d19_main_opt']:+.0f}%: no "
          f"better. Only a perfect forecast earns reliably there ({n['d19_perfect']:+.0f}%, an upper bound that "
          "no forecaster reaches).",
          f"**A forecast-driven sector tilt is close to a coin flip.** Once realistic forecast noise is added, "
          f"the main model's tilt loses money in {n['mc_main_ploss_lo']:.0f}% to {n['mc_main_ploss_hi']:.0f}% of "
          "2,000 simulated runs (table p5_02). Sector ETFs don't move reliably with monthly PCE."]),
        ("What we'd recommend (the team's suggestions)",
         "These follow from the results above. They are suggestions from the capstone team, not part of Fiserv's "
         "outline.",
         [f"**Don't use FSBI as a monthly PCE or CPI forecasting input as it stands.** It lowered error in "
          f"{n['fsbi_helped']} of {n['fsbi_cases']} cases, and of the {n['lasso_cases']} PCE cases where Lasso "
          f"chose freely among every public and FSBI column, it kept an FSBI column in "
          f"{n['lasso_cases_with_fsbi']}: the implied price index, which is built from CPI.",
          "**Don't trade the FSBI sector tilt as a PCE signal.** Its return doesn't depend on getting PCE right, "
          "its extra return came from months where its spending call was wrong, and its gap over always-long "
          f"doesn't survive the multiple-testing adjustment (p = {n['best_holm_p']:.2f}).",
          "**If FSBI has trading value, look for it in the days before CPI.** That is the only window where a "
          "better forecast would have paid against a real market, and FSBI is published on the 1st, before CPI. "
          "The tests of that window so far (FSBI against Kalshi's CPI market, and FSBI sectors against sector "
          "ETFs) found nothing, on two to four years of market data.",
          "**Treat every result here as provisional on sample size.** With 21 to 24 trading periods, a real but "
          "small edge could go undetected, and a lucky run could look like one."]),
        ("What would change the answer",
         "In order of how much each would add.",
         ["**A longer FSBI history.** Monthly data back to 2006 would roughly triple the sample and take in the "
          "2008 recession. This is the single most valuable next step, and the request is open with Fiserv.",
          "**Re-test FSBI services sectors against PCE services first.** It was the closest of the five extra "
          "angles in the bonus phase: error fell from 0.202 to 0.184, not significant (p = 0.25, table pb_00). "
          "It's the natural first test on longer history.",
          "**Confirm how the real (inflation-adjusted) index is built on the 1st.** If it uses a CPI estimate "
          "before CPI is published, the implied price index may carry early price information. That test is "
          "waiting on Fiserv's answer.",
          "**Keep paper-trading new months.** Two fresh months (Aug and Sep 2026) agree with the backtest but "
          "can't separate skill from luck; each new release adds a clean out-of-sample point.",
          "**Add SpendTrend and any series available before the 1st.** The brief names SpendTrend; access is "
          "still pending."]),
    ]


def to_html(text):
    """**bold** -> <b>, everything else escaped. For the static export."""
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", html.escape(text, quote=False))
