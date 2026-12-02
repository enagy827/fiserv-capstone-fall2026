"""
The walkthrough: one step per box. Each step names the page it lives on, the section it spotlights (the key of a
`card(...)` container in app.py), a short title, the text, and any menu choices to set first so the section shows
what the text describes.

Two kinds of step:
  - Tutorial steps say where things are and how to read them ("Here you can see..."), with no numbers or findings,
    so the presenter can give the interpretation out loud.
  - The strategy walkthrough (core PCE contracts on Kalshi, one real trade) is the one place that quotes numbers and
    says what they mean. Its numbers are read from p4_01_trades and p5_01 through trade_example, so they can't drift
    from the tables.

steps() is the presentation tour (about 10 minutes). info() gives the text behind the small (i) icon in the corner of
every section, for people exploring on their own: the same tutorial wording, plus a few sections the tour doesn't
visit. Edit the wording here.
"""
import trade_example as X


def _money(v):
    return f"${v:,.2f}" if v % 1 else f"${v:,.0f}"


# ---------------------------------------------------------------- tutorial steps (no numbers, no findings)

def _tutorial():
    return {
        "welcome": dict(
            page="summary", target="masthead", title="Welcome to the FSBI dashboard",
            body="This dashboard shows our capstone work with Fiserv on its **Small Business Index (FSBI)**.\n\n"
                 "At the top you'll find the project's main question and a short answer. The switch on the right "
                 "turns this walkthrough on and off."),
        "welcome_short": dict(
            page="summary", target="masthead", title="Welcome to the FSBI dashboard",
            body="This dashboard shows our capstone work on **FSBI**: whether it helps predict consumer spending and "
                 "inflation, and whether it can be traded.\n\n"
                 "**How it's set up:**\n"
                 "- **Tabs** along the top split the project into pages, in the order the work was done.\n"
                 "- Each tab opens with a **short summary**, followed by **charts and tables**.\n"
                 "- Many charts have **menus** above them, so you can pick what to look at.\n"
                 "- Every section has a small **ⓘ icon** in its corner that explains what it shows."),
        "nav": dict(
            page="summary", target="nav", title="Moving around",
            body="Use these tabs to move between pages. They follow the project in order:\n\n"
                 "- **Summary:** the main results at a glance\n"
                 "- **Forecasts vs actuals:** our forecasts against the published numbers\n"
                 "- **FSBI indicators:** the FSBI data itself\n"
                 "- **Trading results:** every strategy we tested\n"
                 "- **How a trade works:** one trade, step by step\n"
                 "- **Insights and recommendations**"),
        "takeaway": dict(
            page="summary", target="sum-takeaway", title="The summary box",
            body="Every tab opens with a short box like this one.\n\n"
                 "The **bold sentence** in each paragraph is the main point, and the rest explains it."),
        "tiles": dict(
            page="summary", target="sum-tiles", title="Headline numbers",
            body="These four boxes show the project's headline numbers at a glance:\n\n"
                 "1. How many forecasts got **more accurate when FSBI was added**.\n"
                 "2. How accurate **Kalshi's market forecast** is compared with ours.\n"
                 "3. How many strategies **beat their benchmark** by more than luck.\n"
                 "4. The **best-looking strategy result**, and the catch behind it."),
        "q1": dict(
            page="summary", target="sum-q1", title="Forecasts with and without FSBI",
            body="This chart compares forecast errors with and without FSBI. Each row is one thing we tried to "
                 "predict.\n\n"
                 "- **Further left = smaller error = better.**\n"
                 "- **Blue:** forecast without FSBI. **Orange:** with FSBI.\n"
                 "- **Grey tick:** simply using the long-run average.\n\n"
                 "If FSBI helps, orange sits to the left of blue."),
        "q2": dict(
            page="summary", target="sum-q2", title="Every strategy at a glance",
            body="Here you can see every trading strategy we tested and how it did after costs.\n\n"
                 "- Each **dot** is one strategy's total return. **Further right = more money.**\n"
                 "- The **grey tick** is the simple benchmark it has to beat.\n\n"
                 "Hover over a dot for its details."),
        "fc_intro": dict(
            page="forecasts", target="fc-intro", title="Check any forecast yourself",
            state={"fc_target": "pce|day19", "fc_family": "Lasso"},
            body="Here you can compare any of our forecasts with what was actually published.\n\n"
                 "- Use the **menus** to pick what to predict and a model type.\n"
                 "- **Black** is the published value; **blue** and **orange** are our forecasts without and with FSBI.\n"
                 "- The boxes above the chart show each one's average error.\n\n"
                 "The closer a line stays to the black one, the better the forecast."),
        "fc_abl": dict(
            page="forecasts", target="fc-abl", title="Every model type at once",
            state={"fc_target": "pce|day19"},
            body="This chart shows the same with-or-without-FSBI comparison for every model type, from simple to "
                 "machine learning.\n\n"
                 "It's how you check whether the answer depends on which model you pick. Again, further left is "
                 "better."),
        "fc_kf": dict(
            page="forecasts", target="fc-kf", title="What the forecast is built from",
            state={"fc_target": "pce|day19"},
            body="Here you can see which data series the model relies on most.\n\n"
                 "- **Longer bars** matter more.\n"
                 "- **Orange bars** are FSBI series.\n\n"
                 "It follows the target picked in the menu at the top of the page."),
        "ix_lines": dict(
            page="fsbi", target="ix-lines", title="FSBI next to the official data", needs_data=True,
            body="Here you can plot FSBI next to an official series, such as consumer spending or CPI.\n\n"
                 "Use the menus to pick the FSBI measure, how it's measured, the series to compare with and the time "
                 "window. **Orange** is FSBI and **black** is the official series."),
        "ix_partial": dict(
            page="fsbi", target="ix-partial", title="What's left after the official data",
            body="This chart shows how related FSBI is to each target, first on its own and then after allowing for "
                 "official data that's already out.\n\n"
                 "- The **right-hand group** is the one that matters for forecasting.\n"
                 "- Dots near **zero** mean little is left over.\n\n"
                 "Use the menu to switch targets."),
        "ix_heat": dict(
            page="fsbi", target="ix-heat", title="Does FSBI move first?",
            body="This heat map shows how closely FSBI lines up with each target when FSBI is shifted **0 to 6 "
                 "months earlier**.\n\n"
                 "- **Darker squares** mean a stronger link.\n"
                 "- A real lead would show up as one column that stands out from the rest."),
        "tr_table": dict(
            page="trading", target="tr-table", title="The full results table",
            body="This table lists every strategy with its return, risk numbers and the benchmark it had to beat.\n\n"
                 "- **Click a column header** to sort.\n"
                 "- The last two columns give the verdicts: whether it beat its benchmark by more than luck, and "
                 "whether it met the criteria we set before seeing any results."),
        "tr_equity": dict(
            page="trading", target="tr-equity", title="Money over time",
            state={"eq_choice": "S1|day19"},
            body="Here you can see how a strategy's money moved over time.\n\n"
                 "- **Left:** what $100 would have grown to.\n"
                 "- **Right:** the drops along the way, from its highest point.\n\n"
                 "Use the menu to pick any strategy."),
        "tr_dial": dict(
            page="trading", target="tr-dial", title="What if the forecast were better?",
            state={"sd_choice": "S1 core PCE contracts vs Kalshi|day5"},
            body="This chart shows what happens to a strategy's return as the forecast gets more or less accurate.\n\n"
                 "- Moving **left** means smaller forecast errors.\n"
                 "- **0** is a perfect forecast, shown as a reference only.\n\n"
                 "Use the menu to switch strategies."),
        "tr_scen": dict(
            page="trading", target="tr-scen", title="Optimistic and pessimistic scenarios",
            state={"sc_group": "PCE forecast accuracy", "sc_metric": "cum_return_pct"},
            body="Here you can compare scenarios. Each row is a strategy.\n\n"
                 "- The **round marker** is what actually happened.\n"
                 "- The **triangles** show the result with better (green) or worse (red) forecasts.\n\n"
                 "The buttons switch to trading costs or risk controls, and between return, Sharpe ratio and "
                 "drawdown."),
        "ins_accuracy": dict(
            page="insights", target="ins-accuracy", title="Insights: what accuracy is worth",
            body="This tab pulls the findings together.\n\n"
                 "The first section shows what a more accurate forecast would be worth, using the same \"what if\" "
                 "chart as the trading tab."),
        "ins_change": dict(
            page="insights", target="ins-change", title="What could change the answer",
            body="This section lists what could change our conclusions, in order of how much each would add. Most "
                 "of it depends on data only Fiserv can provide."),
        "ins_recommend": dict(
            page="insights", target="ins-recommend", title="Recommendations",
            body="Here you'll find the team's recommendations, labelled as our suggestions."),
        "ins_recommend_short": dict(
            page="insights", target="ins-recommend", title="Recommendations and next steps",
            body="The last tab pulls everything together. Here you'll find the team's **recommendations**, and just "
                 "above them, **what could change the answer**.\n\n"
                 "Turn off walkthrough mode to explore the dashboard yourself. Every menu and chart works."),
        "end": dict(
            page="insights", target="masthead", title="That's the tour!",
            body="Turn off **Walkthrough mode** (top right) to explore on your own. Every menu and chart works, and "
                 "nothing you click changes the results.\n\n"
                 "Switch it back on at any time to restart the tour."),
    }


TAB_BLURBS = [
    ("Summary", "The main results on one page: the short answer, the headline numbers and the two key charts."),
    ("Forecasts vs actuals", "Our forecasts of PCE and CPI against the numbers that were actually published, with "
                             "and without FSBI."),
    ("FSBI indicators", "The FSBI data itself: how it moves next to the official data, and whether it moves "
                        "first."),
    ("Trading results", "Every trading strategy we tested, with returns, risk, and what-if scenarios."),
    ("How a trade works", "One strategy followed step by step, from the forecast to the final result."),
    ("Insights and recommendations", "What the results mean, what could change them, and what we recommend."),
]


def _tab_steps():
    out = []
    for k, (name, blurb) in enumerate(TAB_BLURBS, 1):
        out.append(dict(page="summary", target="nav",
                        selector=f'.st-key-sec-nav [data-testid="stRadioGroup"] > div:nth-child({k})',
                        title=f"Tab {k} of {len(TAB_BLURBS)}: {name}", body=blurb, section="The tabs"))
    return out


# ---------------------------------------------------------------- the strategy walkthrough (numbers and meaning)

def _strategy():
    e = X.example()
    r = X.run_numbers()
    side = "YES" if e["side"] == "YES" else "NO"
    parts = [
        dict(page="trade", target="tw-top", title="New tab: How a trade works",
             also='.st-key-sec-nav [data-testid="stRadioGroup"] > div:nth-child(5)',
             body="We've now moved to the **How a trade works** tab.\n\n"
                  "This tab follows one strategy from start to finish: **betting on the core PCE inflation number on "
                  "Kalshi**, using our forecast that includes FSBI.\n\n"
                  f"We'll walk through one real month, **{e['month']}**, step by step, then look at every month we "
                  "traded."),
        dict(page="trade", target="tw-intro", title="What is a Kalshi contract?",
             body="**Kalshi** is a regulated exchange where you can buy **YES** or **NO** on questions about future "
                  "events, like an inflation number.\n\n"
                  "- A contract pays **$1 if you're right and $0 if you're wrong**.\n"
                  "- So its **price is the market's guess of the chance**: 50¢ means about a coin flip.\n"
                  "- If we think the chance is higher than the price, buying is a good bet.\n\n"
                  "Fiserv's brief names ForecastEx; we used Kalshi because its price history was available."),
        dict(page="trade", target="tw-question", title="The question we're betting on",
             body=f"*\"Will core PCE for {e['month']} come in **above {e['strike']:.1f}%**?\"*\n\n"
                  "Core PCE is the inflation measure the Fed watches most. The official number is reported to one "
                  f"decimal, so any result that rounds to **{e['strike'] + 0.1:.1f}% or more** (the orange dots) "
                  "means YES wins."),
        dict(page="trade", target="tw-forecast", title="Make a forecast",
             body=f"On **{e['trade_day']}**, CPI for {e['month']} was already out. Our model predicted core PCE would "
                  f"rise **{e['forecast']:.2f}%**.\n\n"
                  "No forecast is exactly right, so we turn it into a **range of likely results**, based on how big "
                  "our past misses were.\n\n"
                  f"The shaded area is the chance the official number rounds above {e['strike']:.1f}%: "
                  f"**about {e['prob']:.0%}**."),
        dict(page="trade", target="tw-price", title="Compare with the market",
             body=f"Kalshi was selling **{side}** for **{e['price'] * 100:.0f}¢**, so the market put the chance at "
                  f"about {e['price']:.0%}. We put it at **{e['prob']:.0%}**.\n\n"
                  f"That gap is our **edge**: about **{e['edge'] * 100:.0f}¢ per contract** after the exchange fee. "
                  "We only trade when the edge is at least 2¢, so this one qualifies."),
        dict(page="trade", target="tw-ticket", title="Place the trade",
             body=f"We bought **{e['contracts']} {side} contracts at {e['price'] * 100:.0f}¢** = "
                  f"**{_money(e['cost'])}**, plus a **{_money(e['fee'])}** exchange fee.\n\n"
                  "To keep risk small we never put more than **5% of the account** on one month, and never more than "
                  "500 contracts. Then we wait for the official number."),
        dict(page="trade", target="tw-settle", title="The result comes in",
             body=f"At the end of {e['next_month']}, the government published {e['month']} core PCE: "
                  f"**{e['actual']:.2f}%**, reported as **{e['reported']:.1f}%**.\n\n"
                  + (f"That's above {e['strike']:.1f}%, so **{side} wins**. Each contract pays $1: "
                     f"**{_money(e['payout'])} back**, a profit of **{_money(e['pnl'])}** after the cost and fee."
                     if e["won"] else
                     f"So **{side} loses**, and we lose the **{_money(-e['pnl'])}** we paid, fee included.")),
        dict(page="trade", target="tw-run", title="Repeat every month",
             body="One win doesn't make a strategy. Here's **every month we traded**, starting from **$10,000**.\n\n"
                  "- **Orange:** this strategy (with FSBI).\n"
                  "- **Grey:** the same rules using a plain average as the forecast (the benchmark).\n\n"
                  f"We won **{r['wins']} of {r['n']}** trades. The bars underneath show each month's profit or loss."),
        dict(page="trade", target="tw-verdict", title="So, is it a real edge?",
             body=f"The strategy finished at **{r['ret']:+.1f}%** and the plain-average benchmark at "
                  f"**{r['bench_ret']:+.1f}%**.\n\n"
                  f"A gap that small over {r['n']} trades is **what luck alone produces**, so it doesn't count as an "
                  "edge.\n\n"
                  f"The reason: Kalshi's prices were already about **twice as accurate** as our forecast "
                  f"({r['kalshi_rmse']:.3f} vs {r['our_rmse']:.3f} error). By the 19th, the market already knew what "
                  "FSBI knew."),
    ]
    for i, s in enumerate(parts, 1):
        s["section"] = f"Strategy walkthrough · Part {i} of {len(parts)}"
    return parts


# extra (i) texts for sections the tour doesn't visit
EXTRA_INFO = {
    "ix-scatter": ("How closely do they move together?",
                   "Each dot is one month: FSBI growth across, the official series up.\n\n"
                   "- A **tight upward cloud** means they move together.\n"
                   "- Use **Timing** to compare FSBI from 1 to 3 months earlier with the official series later.\n"
                   "- Grey dots are pandemic months.\n\n"
                   "It uses the measure, series and window picked in the chart above."),
    "ix-lead": ("Does FSBI move first? (by pair)",
                "How strongly FSBI from 0 to 6 months earlier relates to one target, with 90% ranges.\n\n"
                "A real lead would stay clearly above zero at 1 month or more. Use the menu to pick a pair."),
    "tr-mc": ("Range of outcomes",
              "2,000 simulated runs per row, adding realistic forecast noise, market swings, or both.\n\n"
              "- The **bar** covers the middle 90% of outcomes.\n"
              "- The **tick** is the middle outcome.\n"
              "- The **black dot** is what the backtest actually returned."),
    "tr-fresh": ("Fresh data",
                 "Results on newer months that no model or rule was chosen on, traded with the same models.\n\n"
                 "There are only a few months, so treat it as a sanity check rather than a test."),
    "tw-intro": ("What is a Kalshi contract?",
                 "The three ideas you need for the example below:\n\n"
                 "- A contract pays **$1 or $0**.\n"
                 "- Its **price** is roughly the market's guess of the chance.\n"
                 "- If we think the chance is higher than the price, buying is a good bet."),
    "sum-takeaway": ("The summary box",
                     "The short version of the whole project. The **bold sentence** in each paragraph is the main "
                     "point, and the rest explains it."),
}


def steps():
    """The presentation tour: a quick look at the summary, then the whole strategy walkthrough."""
    t = _tutorial()
    return ([t["welcome_short"]] + _tab_steps() + [t["tiles"], t["q1"], t["q2"]] + _strategy()
            + [t["ins_recommend_short"]])


def info():
    """{section key: (title, text)} for the (i) icon on each section."""
    out = {}
    for k, s in _tutorial().items():
        if s["target"] in ("masthead", "nav") or k.endswith("_short") or k in ("end", "takeaway"):
            continue
        out[s["target"]] = (s["title"], s["body"])
    out.update(EXTRA_INFO)
    for s in _strategy():
        out[s["target"]] = (s["title"], s["body"])
    return out
