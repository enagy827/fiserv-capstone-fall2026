"""
The words on the Phase 6 dashboard: the answer under the title, one 'what this shows' note per tab, and the insights
and recommendations tab.

Written for Fiserv as the reader: plain language, no internal strategy codes or statistics jargon, and table names
kept out of the sentences (each chart names its source table in a small note instead). Every number is read from a
committed table through `data.takeaway_numbers()`, so the wording can't drift from the reports. Text is plain strings
with **bold** as the only markup; the Dash app renders it with dcc.Markdown and the static export with `to_html`.

Nothing here is a new result. The notes restate findings from reports/eda_report.md, modeling_report.md,
trading_report.md and phase5_report.md. The recommendations are the team's suggestions and are labelled as such.
"""
import html
import re

from . import data as D

KALSHI_TIMING_NOTE = ("Kalshi's history is the latest quote on or before each of our trade dates (at most five days "
                      "old), so we can't separate how much Kalshi already knew on day 2 from day 7.")
FORECASTEX_NOTE = ("Fiserv's brief names ForecastEx. Its price history wasn't available to us, so every prediction-"
                   "market test uses Kalshi, which lists the same kind of contracts on PCE and CPI releases.")


def _n():
    return D.takeaway_numbers()


def answer():
    """The short answer under the page title."""
    n = _n()
    return (f"FSBI tracks consumer spending and is published on the 1st, about ten days before CPI, so for a few "
            f"days it is the newest data there is. Its value is that timing, and it narrows as CPI nears and "
            f"markets such as Kalshi price in the same information. On 2019 to 2026 data, though, it didn't "
            f"improve forecasts beyond what is already public by the forecast date (better in "
            f"{n['fsbi_helped']} of {n['fsbi_cases']} cases), and none of the {n['rows_scored']} simulated strategy "
            f"results beat its benchmark once the number of tests is allowed for. A longer history is the best "
            f"chance to change that.")


def takeaway(tab):
    """(heading, [paragraphs]) for the note at the top of a tab."""
    n = _n()
    if tab == "summary":
        return ("The short version", [
            f"**FSBI moves with consumer spending, but on current data it doesn't add forecasting power.** Once a "
            f"model knows the official data already out on the forecast date (retail sales, CPI and the target's "
            f"own recent history), adding FSBI lowered the forecast error in {n['fsbi_helped']} of "
            f"{n['fsbi_cases']} cases, and made it significantly worse in {n['significant_worse']}.",
            f"**No simulated strategy shows a reliable trading edge.** We tested strategies in both windows Fiserv "
            f"asked about: before CPI is published, when FSBI is the newest data, and after. {n['rows_both']} of "
            f"{n['rows_scored']} results made money and beat their benchmark, but with this many tests on about "
            f"two years of data, gaps that size are what luck alone would produce.",
            "**FSBI's value is timing, and the timing edge is short.** FSBI publishes on the 1st (we can trade on "
            "it from day 2), CPI follows around the 8th to 13th, and prediction markets such as Kalshi start "
            "pricing the same information as CPI nears. The edge is strongest at the start of that window and "
            "gone by day 19. Our before-CPI tests ran on day 5, so entering on day 2 is untested.",
            "**This is a result on a short history, not proof that no link exists.** Most tests have 21 to 36 "
            "months of data. A longer FSBI history is the single thing most likely to change the picture.",
        ])
    if tab == "forecasts":
        return ("What this tab shows", [
            f"**Official data forecasts PCE well once CPI is out; FSBI adds nothing on top.** After CPI is published "
            f"(day 19), a model on retail sales, CPI and the target's recent history cuts the forecast error for PCE "
            f"spending from {n['spending_mean_rmse']:.3f} to {n['spending_lasso_rmse']:.3f} percentage points "
            f"compared with simply using the average, and for PCE prices from {n['pcepi_mean_rmse']:.3f} to "
            f"{n['pcepi_lasso_rmse']:.3f}. Both gains are statistically significant, and both come from data "
            "published before the forecast date.",
            "**Before CPI is out (day 5), and for core PCE prices at any point, nothing beats the average.** Pick "
            "any model below: the orange line (with FSBI) tracks the blue one (without) or sits further from the "
            "black line (what was actually published).",
        ])
    if tab == "fsbi":
        return ("What this tab shows", [
            "**FSBI moves with consumer spending, but a forecaster already has that information from official data "
            "by the forecast date.** Year-over-year growth rates look closely related because both series share "
            "the same long-run trend. That relationship is just as strong with no lead as with a six-month lead, "
            "so it isn't evidence that FSBI moves first.",
            f"**Once official data is taken into account, very little of FSBI's link to PCE and CPI is left.** "
            f"Across the {n['partial_n']} FSBI and target pairs tested, the largest remaining correlation is "
            f"{n['partial_max_abs']:.2f}, and only {n['partial_excl_zero']} is clearly different from zero, about "
            "what chance alone would give.",
        ])
    if tab == "trading":
        return ("What this tab shows", [
            "**Strategies are grouped the way Fiserv asked for them on Oct 13:** those that use FSBI in its early "
            "window, before CPI is published, and those that trade after CPI is out. Two further ideas from the "
            "Oct 28 strategy reset are listed separately.",
            f"**The best-looking result isn't a forecasting result.** The FSBI sector tilt returned "
            f"{n['tilt_fsbi']:+.0f}% (consumer discretionary vs staples), but a perfect PCE forecast would have "
            f"returned {n['tilt_fsbi_perfect']:+.0f}% and a forecast with twice the error {n['tilt_fsbi_double']:+.0f}%. "
            "A strategy that earns more as its forecast gets worse isn't being paid for forecasting.",
            f"**Against a real market, accuracy is what pays, and ours isn't enough yet.** After CPI is out, "
            f"Kalshi's own prices imply a core PCE forecast with about half our error ({n['kalshi_rmse']:.3f} vs "
            f"{n['our_rmse']:.3f} percentage points). " + FORECASTEX_NOTE + " " + KALSHI_TIMING_NOTE,
        ])
    raise KeyError(tab)


def insights():
    """Sections for the insights and recommendations tab: (key, heading, intro, [bullets]). The 'accuracy' section
    is shown next to the skill-dial chart for the before-CPI contracts."""
    n = _n()
    return [
        ("accuracy", "What a better forecast would be worth",
         "We re-ran each strategy with its forecast errors made smaller and larger, keeping the market and every "
         "trading rule fixed. This answers the brief's question of how much more profit a better prediction would "
         "make.",
         [f"**Before CPI is published, accuracy is worth real money.** Trading Kalshi's core PCE contracts on day "
          f"5, our forecast without FSBI loses {abs(n['d5_main_base']):.0f}%. With half the error it would make "
          f"{n['d5_main_opt']:+.0f}%; with 50% more error it loses {abs(n['d5_main_pes']):.0f}%. The version with "
          f"FSBI goes from {n['d5_fsbi_base']:+.0f}% to {n['d5_fsbi_opt']:+.0f}% with half the error. About a "
          "quarter less error than we have today is where this trade turns profitable.",
          f"**After CPI is published, accuracy mostly stops paying.** By day 19 the market has already priced in "
          f"CPI and PPI. Halving our error moves the result from {n['d19_main_base']:+.0f}% to "
          f"{n['d19_main_opt']:+.0f}%, no better. Only a perfect forecast earns reliably there "
          f"({n['d19_perfect']:+.0f}%), and that is an upper bound no forecaster reaches.",
          f"**A forecast-driven sector tilt is close to a coin flip.** With realistic forecast noise added, the "
          f"tilt without FSBI loses money in {n['mc_main_ploss_lo']:.0f}% to {n['mc_main_ploss_hi']:.0f}% of "
          "2,000 simulated runs. Sector ETFs don't move reliably with monthly PCE."]),
        ("change", "What would change the answer",
         "In order of how much each would add. Most of these depend on data only Fiserv can provide.",
         ["**A longer FSBI history.** Monthly data back to 2005 or 2006 would roughly triple the sample and take in the "
          "2008 recession. This is the most valuable next step, and the request is open with Fiserv.",
          "**More granular data: daily or finer-grained FSBI, SpendTrend, and any series available before the "
          "1st.** The brief names SpendTrend, and access is still pending. An earlier or daily series would sit "
          "even further ahead of CPI, which is exactly where accuracy pays.",
          "**Kalshi prices by exact day.** Our history can't separate day 2 from day 7, so we can't yet measure "
          "how fast the market closes FSBI's head start.",
          "**How the inflation-adjusted index is built on the 1st.** If it uses a CPI estimate before CPI is "
          "published, FSBI's implied price index may carry early price information. That test is waiting on "
          "Fiserv's answer.",
          "**Services sectors against PCE services.** The closest of the extra angles we tested: forecast error "
          "fell from 0.202 to 0.184, not statistically significant. It's the natural first test on a longer "
          "history.",
          "**More months of live results.** Two fresh months (Aug and Sep 2026) agree with the backtest but can't "
          "separate skill from luck; each new release adds a clean out-of-sample test."]),
        ("recommend", "What we'd recommend (the team's suggestions)",
         "These follow from the results above. They are the capstone team's suggestions, not part of Fiserv's "
         "outline.",
         [f"**On current data, we didn't find support for using FSBI as a monthly PCE or CPI forecasting input.** "
          f"It lowered error in {n['fsbi_helped']} of {n['fsbi_cases']} cases. When a model could choose freely "
          f"among every official and FSBI series, it picked an FSBI series in {n['lasso_cases_with_fsbi']} of "
          f"{n['lasso_cases']} cases, and that one (the implied price index) is itself built from CPI.",
          "**We wouldn't trade the FSBI sector tilt as a PCE signal.** Its return doesn't depend on getting PCE "
          "right, its extra return came from months where its spending call was wrong, and its lead over simply "
          f"holding the pair doesn't survive allowing for the number of tests (adjusted p = {n['best_holm_p']:.2f}).",
          "**If FSBI has trading value, the place to look is days 2 to 10, before CPI.** That is the one window "
          "where a better forecast would have paid against a real market, and FSBI is published on the 1st, before "
          "CPI. Our tests of that window so far found nothing, on two to four years of market data.",
          "**Next test: use FSBI to predict where Kalshi prices move, or to design new contracts.** That asks what "
          "FSBI says about the market's next move, rather than using the market to forecast CPI or PCE.",
          "**Treat every result here as provisional.** With 21 to 24 trading periods per strategy, a real but "
          "small edge could go undetected, and a lucky run could look like one."]),
    ]


def to_html(text):
    """**bold** -> <b>, everything else escaped. For the static export."""
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", html.escape(text, quote=False))
