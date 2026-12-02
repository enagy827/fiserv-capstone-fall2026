"""
The walkthrough: one step per box. Each step names the page it lives on, the section it spotlights (the key of a
`card(...)` container in app.py), a short title, a plain-language explanation, and any menu choices to set first so the
chart shows what the text describes.

Edit the wording here. Numbers are read from the committed tables (through fsbi_core.data and trade_example), so they
can't drift from the reports.
"""
from fsbi_core import data as D

import trade_example as X


def _money(v):
    return f"${v:,.2f}" if v % 1 else f"${v:,.0f}"


def steps():
    n = D.takeaway_numbers()
    h = D.headline_counts()
    e = X.example()
    r = X.run_numbers()
    yes_no = "YES" if e["side"] == "YES" else "NO"
    return [
        # ------------------------------------------------------------ welcome
        dict(page="summary", target="masthead", title="Welcome to the FSBI dashboard",
             body="Fiserv publishes its **Small Business Index (FSBI)** on the 1st of every month, about ten days "
                  "before the government's inflation report (CPI).\n\nWe asked two questions:\n"
                  "1. Does FSBI help **predict** consumer spending and prices (PCE and CPI)?\n"
                  "2. If so, can you **make money trading** on it?\n\n"
                  "This tour shows where each answer lives and how to read it."),
        dict(page="summary", target="nav", title="The tabs tell the story in order",
             body="Read the tabs from left to right: the **short answer**, the **forecasts**, the **FSBI data** "
                  "itself, the **trading results**, a **step-by-step example trade**, and our **recommendations**."
                  "\n\nWe'll visit each one."),
        # ------------------------------------------------------------ summary
        dict(page="summary", target="sum-takeaway", title="The whole project in four sentences",
             body="Start here. The **bold** line in each paragraph is the answer, and the text after it says why."
                  "\n\nIn short: FSBI moves with consumer spending, but on the data we have it doesn't add anything "
                  "a forecaster doesn't already know from official data, and no strategy showed a reliable edge."),
        dict(page="summary", target="sum-tiles", title="Four numbers to remember",
             body=f"- **{h['fsbi_helped']} of {h['fsbi_cases']}**: times adding FSBI made a forecast more accurate.\n"
                  f"- **{h['kalshi_rmse']:.3f} vs {h['our_rmse']:.3f}**: the betting market Kalshi's forecast error "
                  f"vs ours. Smaller is better, so the market is about twice as accurate.\n"
                  f"- **{h['rows_pass_brief']} of {h['rows_scored']}**: strategies that beat their benchmark by more "
                  f"than luck.\n"
                  f"- **{h['best_return']:+.0f}%**: the best-looking result, which has a catch we'll come back to."),
        dict(page="summary", target="sum-q1", title="Does FSBI make forecasts better?",
             body="Each row is one thing we tried to predict.\n\n"
                  "- **Further left = smaller error = better.**\n"
                  "- **Blue** is our forecast without FSBI, **orange** adds FSBI, and the **grey tick** is just "
                  "using the long-run average.\n\n"
                  "If FSBI helped, orange would sit to the left of blue. It doesn't in any row."),
        dict(page="summary", target="sum-q2", title="Can a strategy make money?",
             body="Every trading strategy we tested, after trading costs.\n\n"
                  "- Each **dot** is a strategy's total return.\n"
                  "- The **grey tick** is the simple alternative it has to beat (like just holding the same "
                  "investments).\n\n"
                  "Some dots finish right of their tick, but never by more than luck alone would explain, given how "
                  "many strategies we tried."),
        # ------------------------------------------------------------ forecasts
        dict(page="forecasts", target="fc-intro", title="Check any forecast yourself",
             state={"fc_target": "pce|day19", "fc_family": "Lasso"},
             body="Pick **what to predict** and a **model type** from the menus.\n\n"
                  "- **Black** = what was actually published.\n"
                  "- **Blue** = our forecast without FSBI; **orange** = with FSBI.\n\n"
                  "The closer a line hugs the black one, the better. The boxes above the chart give each one's "
                  "average error. Here, PCE spending: the blue and orange lines are almost on top of each other."),
        dict(page="forecasts", target="fc-abl", title="Same question, every model type",
             state={"fc_target": "pce|day19"},
             body="Each row is a different kind of model, from simple to machine learning.\n\n"
                  "Again, **left is better**. Orange (with FSBI) is never clearly to the left of blue (without), "
                  "so the answer doesn't depend on which model we pick."),
        dict(page="forecasts", target="fc-kf", title="What the forecast actually relies on",
             state={"fc_target": "pce|day19"},
             body="When the model is free to choose from every official series and every FSBI series, these are the "
                  "ones it keeps. **Longer bars matter more.**\n\n"
                  "It leans on official data that's already out, like **retail sales**. An FSBI series would show "
                  "up in orange."),
        # ------------------------------------------------------------ FSBI
        dict(page="fsbi", target="ix-lines", title="FSBI next to official spending", needs_data=True,
             body="**Orange** is FSBI sales growth and **black** is official consumer spending, month by month.\n\n"
                  "If FSBI were a leading indicator, its ups and downs would show up in the black line a month or "
                  "two later. Look for that pattern: it's hard to find."),
        dict(page="fsbi", target="ix-partial", title="The key test: what's left over?",
             body="- **Left group:** how related FSBI is to each target on its own.\n"
                  "- **Right group:** what's left once you allow for official data that's already out by the "
                  "forecast date.\n\n"
                  f"Dots near **zero** mean FSBI adds nothing new. Across {n['partial_n']} pairs, only "
                  f"{n['partial_excl_zero']} is clearly away from zero, about what chance alone would give."),
        dict(page="fsbi", target="ix-heat", title="Does FSBI move first?",
             body="Each square shows how closely FSBI lines up with a target when FSBI is shifted **0 to 6 months "
                  "earlier**. Darker means a stronger link.\n\n"
                  "If FSBI truly led, one column would stand out. Instead, after the first couple of columns each "
                  "row is about the same shade all the way across: the two rise and fall together over the long "
                  "run, but there's no lead time where FSBI is clearly ahead."),
        # ------------------------------------------------------------ trading
        dict(page="trading", target="tr-table", title="Every strategy in one table",
             body="What each strategy returned, the benchmark it had to beat, and its risk numbers.\n\n"
                  "- **Click a column header to sort.**\n"
                  "- The column **\"Beats benchmark by more than luck?\"** is the one to watch: it says **No** on "
                  "every row."),
        dict(page="trading", target="tr-equity", title="How the money moved over time",
             state={"eq_choice": "S1|day19"},
             body="**Left:** what $100 would have grown to. **Right:** the drops along the way, measured from the "
                  "last high point.\n\n"
                  "Use the menu to pick any strategy. We've picked the one we'll follow step by step in a moment: "
                  "**core PCE contracts on Kalshi**."),
        dict(page="trading", target="tr-dial", title="What if our forecast were better?",
             state={"sd_choice": "S1 core PCE contracts vs Kalshi|day5"},
             body="Moving **left** means smaller forecast errors, and **0** is a perfect forecast (shown only as a "
                  "reference).\n\n"
                  "For the Kalshi contracts, profit **rises** as the forecast improves. That's what a real "
                  "forecasting strategy looks like, and it tells you how much better a forecast would need to be to "
                  "pay off."),
        dict(page="trading", target="tr-scen", title="Optimistic and pessimistic scenarios",
             state={"sc_group": "PCE forecast accuracy", "sc_metric": "cum_return_pct"},
             body="Each row is a strategy. The **round marker** is what actually happened.\n\n"
                  "- **Green triangle (up):** our forecasts with half the error.\n"
                  "- **Red triangle (down):** our forecasts with 50% more error.\n\n"
                  "The buttons above switch to trading costs or risk controls. None of them changes the conclusion."),
        # ------------------------------------------------------------ one trade, start to finish
        dict(page="trade", target="tw-intro", title="Let's follow one trade from start to finish",
             body="**Kalshi** is a regulated exchange where you can buy **YES** or **NO** on questions like this one."
                  "\n\nA contract pays **$1 if you're right and $0 if you're wrong**, so its price in cents is "
                  "roughly the market's guess of the chance it happens.\n\n"
                  f"We'll follow one real month from our backtest: **{e['month']}**."),
        dict(page="trade", target="tw-question", title="The question we're betting on",
             body=f"*\"Will core PCE for {e['month']} come in **above {e['strike']:.1f}%**?\"*\n\n"
                  "Core PCE is the inflation measure the Fed watches most. The official number is reported to one "
                  f"decimal, so any result that rounds to **{e['strike'] + 0.1:.1f}% or more** (the orange dots) "
                  "means YES wins."),
        dict(page="trade", target="tw-forecast", title="Step 1: Make a forecast",
             body=f"On **{e['trade_day']}**, CPI for {e['month']} was already out. Our model (which includes FSBI) "
                  f"predicted core PCE would rise **{e['forecast']:.2f}%**.\n\n"
                  "No forecast is exactly right, so we turn it into a **range of likely results** based on how big "
                  "our past misses were.\n\n"
                  f"The shaded area is the chance the official number rounds above {e['strike']:.1f}%: "
                  f"**about {e['prob']:.0%}**."),
        dict(page="trade", target="tw-price", title="Step 2: Compare with the market",
             body=f"Kalshi was selling **{yes_no}** for **{e['price'] * 100:.0f}¢**, so the market put the chance at "
                  f"about {e['price']:.0%}. We put it at **{e['prob']:.0%}**.\n\n"
                  f"That gap is our **edge**: about **{e['edge'] * 100:.0f}¢ per contract** after the exchange fee."
                  "\n\nOur rule: only trade when the edge is at least 2¢. This one easily clears it."),
        dict(page="trade", target="tw-ticket", title="Step 3: Place the trade",
             body=f"We bought **{e['contracts']} {yes_no} contracts at {e['price'] * 100:.0f}¢** = "
                  f"**{_money(e['cost'])}**, plus a **{_money(e['fee'])}** exchange fee.\n\n"
                  "To keep risk small, we never put more than **5% of the account** on one month, and never more "
                  "than 500 contracts. Then we wait for the official number."),
        dict(page="trade", target="tw-settle", title="Step 4: The result comes in",
             body=f"At the end of {e['next_month']}, the government published {e['month']} core PCE: "
                  f"**{e['actual']:.2f}%**, which is reported as **{e['reported']:.1f}%**.\n\n"
                  + (f"That's above {e['strike']:.1f}%, so **{yes_no} wins**. Each contract pays $1: "
                     f"**{_money(e['payout'])} back**, a profit of **{_money(e['pnl'])}** after the cost and fee."
                     if e["won"] else
                     f"So **{yes_no} loses**, and we lose the **{_money(-e['pnl'])}** we paid, fee included.")),
        dict(page="trade", target="tw-run", title="Step 5: Repeat every month",
             body="One win doesn't make a strategy. Here's **every month we traded**, starting from **$10,000**.\n\n"
                  "- **Orange:** this strategy (with FSBI).\n"
                  "- **Grey:** the same rules using a plain average as the forecast (the benchmark).\n\n"
                  f"We won {r['wins']} of {r['n']} trades. The bars underneath show each month's profit or loss."),
        dict(page="trade", target="tw-verdict", title="So, is it a real edge?",
             body=f"The strategy finished at **{r['ret']:+.1f}%**, and the plain average at **{r['bench_ret']:+.1f}%**."
                  f"\n\nA gap that small over {r['n']} trades is **what luck alone produces**.\n\n"
                  f"The reason: Kalshi's prices were already about **twice as accurate** as our forecast "
                  f"({r['kalshi_rmse']:.3f} vs {r['our_rmse']:.3f} error). By day 19 the market already knew what "
                  "FSBI knew."),
        # ------------------------------------------------------------ insights
        dict(page="insights", target="ins-accuracy", title="What would a better forecast be worth?",
             body="This chart is the same \"what if\" idea, for the trade **before CPI** comes out (day 5), when FSBI "
                  "is the newest data around.\n\n"
                  f"With half our error, the trade without FSBI goes from {n['d5_main_base']:+.0f}% to "
                  f"**{n['d5_main_opt']:+.0f}%**. About a **quarter less error** is where it starts to pay. That "
                  "early window is where FSBI's timing could matter most."),
        dict(page="insights", target="ins-change", title="What could change the answer",
             body="The biggest one: **a longer FSBI history**. Data back to 2005 or 2006 would roughly triple what "
                  "we have and include the 2008 recession.\n\n"
                  "The others, like daily data and exact-day Kalshi prices, are listed in order of how much they "
                  "would add."),
        dict(page="insights", target="ins-recommend", title="What we recommend",
             body="These are the **team's suggestions**:\n\n"
                  "- On current data, we didn't find support for using FSBI to forecast monthly PCE or CPI.\n"
                  "- Don't trade the FSBI sector tilt as a PCE signal: its return doesn't come from forecasting.\n"
                  "- If FSBI has trading value, look in **days 2 to 10**, before CPI comes out.\n"
                  "- Next test: use FSBI to predict **where Kalshi prices move**."),
        dict(page="insights", target="masthead", title="That's the tour!",
             body="Turn off **Walkthrough mode** (top right) to explore on your own. Every menu and chart works, "
                  "and nothing you click changes the results.\n\n"
                  "You can restart the tour at any time by switching it back on."),
    ]


# ---------------------------------------------------------------- the short demo tour (about 10 minutes)
# Each entry picks a step from the full tour by its section, with optional replacement wording. Steps not listed
# here only appear in the full tour.

def short_steps():
    full = {s["target"] + "|" + s["page"]: s for s in steps()}
    e = X.example()
    r = X.run_numbers()
    yes_no = "YES" if e["side"] == "YES" else "NO"

    def take(key, **override):
        s = dict(full[key])
        s.update(override)
        return s

    return [
        take("masthead|summary", body=(
            "Fiserv publishes its **Small Business Index (FSBI)** on the 1st of every month, about ten days before "
            "the government's inflation report (CPI).\n\nWe asked two questions:\n"
            "1. Does FSBI help **predict** consumer spending and prices (PCE and CPI)?\n"
            "2. Can you **make money trading** on it?\n\n"
            "The tabs below follow that story from left to right.")),
        take("sum-tiles|summary"),
        take("sum-q1|summary"),
        take("ix-heat|fsbi"),
        take("sum-q2|summary", page="summary"),
        take("tw-question|trade", title="One trade, start to finish",
             body="Let's follow one real trade. **Kalshi** is a regulated exchange where you buy **YES** or **NO** "
                  "on questions like:\n\n"
                  f"*\"Will core PCE for {e['month']} come in **above {e['strike']:.1f}%**?\"*\n\n"
                  "A contract pays **$1 if you're right, $0 if you're wrong**, so its price in cents is the market's "
                  "guess of the chance. Any result that rounds to the orange dots means YES wins."),
        take("tw-forecast|trade", title="Make a forecast"),
        take("tw-price|trade", title="Compare with the market"),
        take("tw-settle|trade", title="Place the trade and get the result",
             body=f"We bought **{e['contracts']} {yes_no} contracts at {e['price'] * 100:.0f}¢** "
                  f"(${e['cost']:,.0f} plus a ${e['fee']:,.2f} fee).\n\n"
                  f"May's core PCE came in at **{e['actual']:.2f}%**, reported as **{e['reported']:.1f}%**: above "
                  f"{e['strike']:.1f}%, so **{yes_no} wins**. ${e['payout']:,.0f} back, a profit of "
                  f"**${e['pnl']:,.2f}**." if e["won"] else
                  f"We bought {e['contracts']} contracts; the result went against us and we lost "
                  f"${-e['pnl']:,.2f}."),
        take("tw-run|trade", title="Repeat every month"),
        take("tw-verdict|trade"),
        take("ins-recommend|insights", title="What we recommend, and what's next",
             body="These are the **team's suggestions**:\n\n"
                  "- On current data, we didn't find support for using FSBI to forecast monthly PCE or CPI.\n"
                  "- If FSBI has trading value, it's in **days 2 to 10**, before CPI comes out.\n"
                  "- The biggest thing that could change the answer: **a longer FSBI history** (back to 2005–06).\n\n"
                  "Turn off walkthrough mode to explore the dashboard yourself."),
    ]
