"""
Streamlit copy of the Phase 6 dashboard, with a walkthrough mode for presenting it.

    streamlit run streamlit_app/app.py            # from the repo root, then open http://localhost:8501
    add ?tour=1 to the address to open with the walkthrough already on

This is a separate copy: it never imports or changes anything in dashboard/. The chart and text code was copied
from dashboard/ (Dec 2 version, PR #18) into streamlit_app/fsbi_core/, so later edits to the Dash app don't reach it.

Tabs are the Dash app's five, plus "How a trade works", which follows one real Kalshi trade from p4_01_trades from
forecast to settlement. Walkthrough mode steps through the page (tour.py): the section being explained stays bright,
everything else is dimmed, and a box on the right explains it in plain words. Arrow keys or a presentation clicker
move between steps.

Like the Dash app it reads reports/tables/ only. The FSBI time series and scatter need data/interim/
monthly_national.csv, which isn't in git; without it they show a note and the tour skips that step.
"""
import sys
from contextlib import contextmanager
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import pandas as pd                                    # noqa: E402
import streamlit as st                                 # noqa: E402

from fsbi_core import data as D                        # noqa: E402
from fsbi_core import figures as F                     # noqa: E402
from fsbi_core import story as S                       # noqa: E402
from fsbi_core import text as T                        # noqa: E402
import tour                                            # noqa: E402
import trade_example as X                              # noqa: E402

st.set_page_config(page_title="FSBI capstone dashboard", page_icon="📈", layout="wide",
                   initial_sidebar_state="collapsed")

PAGES = {"summary": "Summary", "forecasts": "Forecasts vs actuals", "fsbi": "FSBI indicators",
         "trading": "Trading results", "trade": "How a trade works", "insights": "Insights and recommendations"}
CHART = {"displayModeBar": False}
HAVE_DATA = D.national() is not None
ss = st.session_state


@st.cache_data(show_spinner=False)
def all_steps(have_data):
    return [s for s in tour.steps() if have_data or not s.get("needs_data")]


@st.cache_data(show_spinner=False)
def info_texts():
    return tour.info()


def current_steps():
    return all_steps(HAVE_DATA)


# ---------------------------------------------------------------- walkthrough state

def go(i):
    STEPS = current_steps()
    i = max(0, min(i, len(STEPS) - 1))
    ss.step = i
    s = STEPS[i]
    ss.page = s["page"]
    for k, v in s.get("state", {}).items():
        ss[k] = v


def on_toggle():
    if ss.wt:
        go(0)


def stop_tour():
    ss.wt = False


if "ready" not in ss:
    ss.ready = True
    ss.page, ss.step, ss.wt = "summary", 0, False
    if st.query_params.get("tour") in ("1", "true", "yes"):
        ss.wt = True
        go(0)

STEPS = current_steps()
ss.step = min(ss.step, len(STEPS) - 1)
WT = ss.wt
CUR = STEPS[ss.step] if WT else None


# ---------------------------------------------------------------- page pieces

st.markdown(f"<style>{(HERE / 'style.css').read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)
def selector(step):
    return step.get("selector") or f'.st-key-sec-{step["target"]}'


if WT:
    st.markdown(f"""<style>
    .stMainBlockContainer {{ max-width: none !important; padding-left: 2.2rem !important; padding-right: 440px !important; }}
    {selector(CUR)} {{
        position: relative; z-index: 1001;
        box-shadow: 0 0 0 4px #f5b942, 0 0 0 220vmax rgba(9, 17, 31, 0.66) !important;
        border-radius: 14px;
    }}
    </style>""", unsafe_allow_html=True)
    if CUR.get("also"):                    # a second element to light up (no dimming of its own), e.g. the new tab
        st.markdown(f"""<style>{CUR["also"]} {{ position: relative; z-index: 1002; background: #0f1e36;
                    border-radius: 8px; box-shadow: 0 0 0 3px #f5b942; }}</style>""", unsafe_allow_html=True)


def md(text, cls="note"):
    st.markdown(f'<div class="{cls}">{S.to_html(text)}</div>', unsafe_allow_html=True)


@contextmanager
def card(key, text_key=None, title=None, intro=None, source=None):
    """A white section. Its key ("sec-<key>") is what the walkthrough spotlights."""
    if text_key:
        title, intro = T.TEXT[text_key]
        source = T.SOURCES.get(text_key)
    with st.container(key=f"sec-{key}"):
        info_icon(key)
        if title:
            st.markdown(f"<h3>{title}</h3>", unsafe_allow_html=True)
        if intro:
            md(intro)
        yield


def info_icon(key):
    """The small (i) in the corner of a section: a click opens a short explanation of what it is and how to read it."""
    text = info_texts().get(key)
    if not text or WT:
        return
    title, body = text
    with st.container(key=f"info-{key}"):
        with st.popover("", icon=":material/info:", help="What is this?"):
            st.markdown(f"**{title}**")
            st.markdown(body)


def chart(fig):
    """Draw a figure. A legend sitting along the top would collide with a long title on narrower screens, so it goes
    on its own line under the title."""
    lg = fig.layout.legend
    if fig.layout.title.text and lg.orientation == "h" and (lg.y is None or lg.y >= 0.99):
        fig.update_layout(title=dict(yref="container", y=1, yanchor="top", pad=dict(t=12)),
                          legend=dict(x=0, xanchor="left", y=1.02, yanchor="bottom"),
                          margin=dict(t=max(fig.layout.margin.t or 0, 90)))
    st.plotly_chart(fig, config=CHART, width="stretch")


def tiles(specs, cls="tiles"):
    html = "".join(f'<div class="tile"><div class="value">{v}</div><div class="label">{lab}</div>'
                   f'<div class="sub">{sub}</div></div>' for v, lab, sub in specs)
    st.markdown(f'<div class="{cls}">{html}</div>', unsafe_allow_html=True)


def pick(label, options, key, default, width=None):
    """A selectbox over (value, label) pairs that keeps its value in session state under `key`."""
    values = [v for v, _ in options]
    labels = dict(options)
    if ss.get(key) not in values:
        ss[key] = default
    return st.selectbox(label, values, format_func=lambda v: labels[v], key=key)


def seg(label, options, key, default):
    values = [v for v, _ in options]
    labels = dict(options)
    if ss.get(key) not in values:
        ss[key] = default
    return st.radio(label, values, format_func=lambda v: labels[v], key=key, horizontal=True)


def takeaway(tab):
    heading, paragraphs = S.takeaway(tab)
    body = "".join(f"<p>{S.to_html(p)}</p>" for p in paragraphs)
    st.markdown(f'<div class="takeaway"><h2>{heading}</h2>{body}</div>', unsafe_allow_html=True)


def plain_table(df):
    st.dataframe(df, hide_index=True, width="stretch")


def no_data_note():
    st.info("This chart plots the raw FSBI download, which isn't part of the online copy. Every other chart on the "
            "page works from the project's results tables.")


# ---------------------------------------------------------------- header and tabs

with st.container(key="sec-masthead"):
    left, right = st.columns([4.2, 1.3], vertical_alignment="top")
    with left:
        st.markdown(f'<p class="project">{T.PROJECT}</p><h1>{T.TITLE}</h1>'
                    f'<p class="answer">{S.answer()}</p><p class="source">{T.SOURCE}</p>', unsafe_allow_html=True)
    with right:
        st.toggle("Walkthrough mode", key="wt", on_change=on_toggle)
        st.markdown('<p class="wt-hint">Exploring on your own? Click the ⓘ on any section.</p>', unsafe_allow_html=True)

with st.container(key="sec-nav"):
    st.radio("Page", list(PAGES), format_func=PAGES.get, key="page", horizontal=True, label_visibility="collapsed",
             disabled=WT)


# ---------------------------------------------------------------- pages

def page_summary():
    with st.container(key="sec-sum-takeaway"):
        info_icon("sum-takeaway")
        takeaway("summary")
    with st.container(key="sec-sum-tiles"):
        info_icon("sum-tiles")
        tiles(T.tile_specs())
    with card("sum-q1", "sum_q1"):
        chart(F.headline_rmse())
    with card("sum-q2", "sum_q2"):
        chart(F.strategy_returns())


def page_forecasts():
    takeaway("forecasts")
    opts = D.target_options()
    with card("fc-intro", "fc_intro"):
        c1, c2, c3, c4 = st.columns([2.2, 1.2, 1.3, 1.2])
        with c1:
            target = pick("Target and forecast date", opts, "fc_target", opts[0][0])
        with c2:
            family = pick("Model family", [(f, f) for f in D.FAMILIES], "fc_family", "Lasso")
        with c3:
            variant = pick("Pandemic rows in training", [("exclude", "Excluded"), ("dummy", "Kept, with a dummy")],
                           "fc_variant", "exclude")
        with c4:
            vintage = pick("Actual value", [("first", "First release"), ("latest", "Latest revision")],
                           "fc_vintage", "first")
        specs, lines, abl = T.forecast_parts(target, family, variant, vintage)
        tiles(specs, "tiles tiles--inline")
        chart(lines)
    with card("fc-abl", "fc_abl"):
        chart(abl)
    with card("fc-kf", "fc_kf"):
        fig, caption = T.key_factor_parts(target)
        chart(fig)
        md(caption, "caption")


def page_fsbi():
    takeaway("fsbi")
    with card("ix-lines", "ix_lines"):
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            measure = pick("FSBI measure", [(m, m) for m in D.FSBI_MEASURES], "ix_measure", "Sales")
        with c2:
            form = pick("Form", [(v, k) for k, v in D.FSBI_FORMS.items()], "ix_form", "mom_sa")
        with c3:
            public = pick("Compare with", [(p, p) for p in D.PUBLIC_SERIES], "ix_public", "PCE spending")
        with c4:
            start = pick("Window", T.WINDOWS, "ix_start", "2022-07-01")
        if HAVE_DATA:
            chart(T.indicator_output(measure, form, public, start))
        else:
            no_data_note()
    with card("ix-scatter", "ix_scatter"):
        lead = seg("Timing", T.LEADS, "ix_lead", 0)
        if HAVE_DATA:
            chart(T.scatter_output(measure, form, public, start, lead))
            md("Uses the measure, form, comparison series and window chosen above. Grey points are pandemic months "
               "(Mar 2020 to Dec 2021), which our models exclude or flag.", "caption")
        else:
            no_data_note()
    with card("ix-partial", "ix_partial"):
        pc = D.partial_options()
        choice = pick("Target and forecast date", pc, "pc_target", pc[0][0])
        chart(T.partial_output(choice))
    with card("ix-heat", "ix_heat"):
        chart(F.lead_heatmap())
    with card("ix-lead", "ix_lead"):
        pairs = T.pair_options()
        pair = pick("Pair", pairs, "cc_pair", pairs[0][0])
        chart(F.cross_correlation(*pair.split("|")))


def comparison_frame():
    c = D.plain_comparison()
    shown = [(col, name, kind) for col, name, kind, on in F.COMPARISON_COLUMNS if on]
    df = c[[col for col, _, _ in shown]].copy()
    df["win_rate"] = df["win_rate"] * 100
    fmt = {"spct": "%+.1f%%", "pct": "%.1f%%", "ratio": "%.2f", "share": "%.0f%%", "int": "%d"}
    config = {col: (st.column_config.TextColumn(name) if kind == "text"
                    else st.column_config.NumberColumn(name, format=fmt[kind]))
              for col, name, kind in shown}
    return df, config


def page_trading():
    takeaway("trading")
    with card("tr-table", "tr_table"):
        md("Click a column header to sort. Hover over the table for a search box and a full-screen view.", "caption")
        df, config = comparison_frame()
        st.dataframe(df, column_config=config, hide_index=True, width="stretch", height=560)
    with card("tr-equity", "tr_equity"):
        choice = pick("Strategy", list(F.EQUITY_CHOICES.items()), "eq_choice", "S3|XLY-XLP")
        a, b = st.columns(2)
        with a:
            chart(F.equity_curve(choice))
            md(F.equity_caption(choice), "caption")
        with b:
            chart(F.drawdown_curve(choice))
            md(F.drawdown_caption(choice), "caption")
    with card("tr-dial", "tr_dial"):
        choice = pick("Strategy", T.dial_options(), "sd_choice", "S3 sector tilt|XLY-XLP")
        chart(F.skill_dial(*choice.split("|")))
    with card("tr-scen", "tr_scen"):
        c1, c2 = st.columns(2)
        with c1:
            group = seg("Scenarios", [(g, g) for g in D.SCENARIO_GROUPS], "sc_group", "PCE forecast accuracy")
        with c2:
            metric = seg("Measure", list(D.SCENARIO_METRICS.items()), "sc_metric", "cum_return_pct")
        chart(F.scenario_chart(group, metric))
        md(F.SCENARIO_CAPTIONS[group], "caption")
        with st.expander(T.TEXT["tr_scen_table"]):
            plain_table(F.scenario_table())
    with card("tr-mc", "tr_mc"):
        chart(F.monte_carlo())
    with card("tr-fresh", "tr_fresh"):
        plain_table(F.fresh_table())
    st.markdown(f'<p class="footer">{T.TEXT["footer"]}</p>', unsafe_allow_html=True)


def page_trade():
    e, r = X.example(), X.run_numbers()
    side = e["side"]
    top = st.container(key="sec-tw-top")
    top.markdown('<div class="takeaway"><h2>One trade, start to finish</h2>'
                "<p>This tab follows one strategy from the backtest step by step: <b>core PCE contracts on Kalshi, "
                "traded on the 19th of each month (after CPI is out), using our forecast that includes FSBI</b>. "
                f"First one real month, {e['month']}, then every month from {r['first']} to {r['last']}. Every "
                "number comes from the project's trade log.</p></div>", unsafe_allow_html=True)
    with card("tw-intro", title="What is a Kalshi contract?"):
        a, b, c = st.columns(3)
        for col, (big, small) in zip((a, b, c), [
                ("$1 or $0", "Each contract pays $1 if its answer turns out right and nothing if it's wrong."),
                ("Price = chance", "A price of 50¢ means the market thinks it's about a coin flip."),
                ("Buy cheap", "If we think the chance is higher than the price, buying is a good bet.")]):
            with col:
                st.markdown(f'<div class="tile"><div class="value">{big}</div><div class="label">{small}</div></div>',
                            unsafe_allow_html=True)
        md(S.FORECASTEX_NOTE, "caption")
    with card("tw-question", title="The question we're betting on"):
        st.markdown(f'<p class="big-q">“Will core PCE for {e["month"]} come in above {e["strike"]:.1f}%?”</p>',
                    unsafe_allow_html=True)
        chart(X.fig_question())
    with card("tw-forecast", title="Step 1: Make a forecast"):
        chart(X.fig_distribution())
        md(f"Our forecast was {e['forecast']:.2f}%. The width of the curve comes from the size of our past misses "
           f"(typical miss about {e['scale']:.2f} points), using only months already published by the trade date.",
           "caption")
    with card("tw-price", title="Step 2: Compare with the market"):
        a, b = st.columns([3, 2])
        with a:
            chart(X.fig_price())
        with b:
            gross = e["prob"] - e["price"]
            st.markdown(f"""<table class="ticket">
              <tr><td>Our chance of YES</td><td>{e['prob'] * 100:.1f}¢ per $1</td></tr>
              <tr><td>Kalshi's price</td><td>− {e['price'] * 100:.1f}¢</td></tr>
              <tr><td>Gap before fees</td><td>{gross * 100:.1f}¢</td></tr>
              <tr><td>Exchange fee</td><td>− {e['fee_per'] * 100:.2f}¢</td></tr>
              <tr class="total"><td>Edge per contract</td><td>{e['edge'] * 100:.1f}¢</td></tr>
            </table>""", unsafe_allow_html=True)
            md("We only trade when the edge is at least 2¢ after fees.", "caption")
    with card("tw-ticket", title="Step 3: Place the trade"):
        tiles([(f"{e['contracts']}", f"{side} contracts bought", "the most we allow on one month"),
               (f"{e['price'] * 100:.0f}¢", "price per contract", f"on {e['trade_day']}"),
               (f"${e['cost']:,.2f}", "paid for the contracts", "the most we can lose is this plus the fee"),
               (f"${e['fee']:,.2f}", "exchange fee", "")])
        md("Sizing rule: bet a quarter of what the textbook 'Kelly' formula suggests, never more than 5% of the account "
           "or 500 contracts, and halve sizes after a 20% fall. Contracts are held until the official number is out.",
           "caption")
    with card("tw-settle", title="Step 4: The result comes in"):
        won = e["won"]
        tiles([(f"{e['actual']:.2f}%", f"{e['month']} core PCE, as published", f"reported as {e['reported']:.1f}%"),
               (f"{side} {'wins' if won else 'loses'}", f"{e['reported']:.1f}% is "
                f"{'above' if e['reported'] > e['strike'] else 'not above'} {e['strike']:.1f}%",
                "each contract pays $1" if won else "the contracts expire worthless"),
               (f"${e['payout']:,.2f}", "paid back", f"{e['contracts']} × {'$1' if won else '$0'}"),
               (f"{'+' if e['pnl'] >= 0 else '−'}${abs(e['pnl']):,.2f}",
                "profit after cost and fee" if e["pnl"] >= 0 else "loss, cost and fee included", "")])
    with card("tw-run", title="Step 5: Repeat every month"):
        chart(X.fig_equity())
        chart(X.fig_pnl())
        md(f"{r['n']} trades from {r['first']} to {r['last']}: {r['wins']} won, {r['losses']} lost. Biggest win "
           f"${r['best_win']:,.0f}, biggest loss ${-r['worst_loss']:,.0f}. Months without a trade had no contract with "
           "a big enough edge.", "caption")
    with card("tw-verdict", title="So, is it a real edge?"):
        tiles([(f"{r['ret']:+.1f}%", "this strategy (with FSBI)", f"$10,000 → ${r['end']:,.0f}"),
               (f"{r['bench_ret']:+.1f}%", "same rules, plain average as forecast", "the benchmark to beat"),
               ("No", "beats the benchmark by more than luck?",
                f"adjusted p-value {r['holm_p']:.2f}; it would need to be under 0.10"),
               (f"{r['kalshi_rmse']:.3f} vs {r['our_rmse']:.3f}", "Kalshi's forecast error vs ours",
                "the market is about twice as accurate")])
        md("Small gaps over a short run are what luck produces. To count as an edge, a strategy has to beat its "
           "benchmark by more than luck would explain once every strategy we tested is allowed for.", "caption")


def page_insights():
    for key, heading, intro, bullets in S.insights():
        with card(f"ins-{key}", title=heading, intro=intro):
            if key == "accuracy":
                chart(F.skill_dial("S1 core PCE contracts vs Kalshi", "day5", height=400))
            st.markdown("<ul>" + "".join(f"<li>{S.to_html(b)}</li>" for b in bullets) + "</ul>",
                        unsafe_allow_html=True)
    st.markdown(f'<p class="footer">{T.TEXT["footer"]}</p>', unsafe_allow_html=True)


{"summary": page_summary, "forecasts": page_forecasts, "fsbi": page_fsbi, "trading": page_trading,
 "trade": page_trade, "insights": page_insights}[ss.page]()


# ---------------------------------------------------------------- walkthrough box

if WT:
    i, s = ss.step, CUR
    with st.container(key="wt-box"):
        badge = f'<div class="wt-badge">{s["section"]}</div>' if s.get("section") else ""
        st.markdown(f'{badge}<div class="wt-meta">Step {i + 1} of {len(STEPS)} · {PAGES[s["page"]]}</div>'
                    f'<div class="wt-bar"><span style="width:{(i + 1) / len(STEPS) * 100:.1f}%"></span></div>'
                    f'<h4>{s["title"]}</h4>', unsafe_allow_html=True)
        st.markdown(s["body"])
        b1, b2, b3 = st.columns([1, 1.25, 1])
        with b1:
            st.button("← Back", key="wt-back", on_click=go, args=(i - 1,), disabled=i == 0, width="stretch")
        with b2:
            if i < len(STEPS) - 1:
                st.button("Next →", key="wt-next", on_click=go, args=(i + 1,), type="primary", width="stretch")
            else:
                st.button("Finish", key="wt-next", on_click=stop_tour, type="primary", width="stretch")
        with b3:
            st.button("Exit", key="wt-exit", on_click=stop_tour, width="stretch")
    # bring the spotlighted section into view, and let arrow keys / a clicker drive the buttons
    st.html(f"""<script>
    (function() {{
      const step = {i};
      const find = () => document.querySelector({selector(s)!r});
      let tries = 0;
      const scroll = () => {{
        const el = find();
        if (!el) {{ if (tries++ < 30) setTimeout(scroll, 100); return; }}
        const tall = el.getBoundingClientRect().height > window.innerHeight * 0.75;
        el.scrollIntoView({{behavior: 'smooth', block: tall ? 'start' : 'center'}});
      }};
      setTimeout(scroll, 150);
      if (!window.__wtKeys) {{
        window.__wtKeys = true;
        document.addEventListener('keydown', (ev) => {{
          if (ev.target && ['INPUT', 'TEXTAREA'].includes(ev.target.tagName)) return;
          const key = {{ArrowRight: 'wt-next', PageDown: 'wt-next', ArrowLeft: 'wt-back', PageUp: 'wt-back',
                        Escape: 'wt-exit'}}[ev.key];
          if (!key) return;
          const btn = document.querySelector('.st-key-' + key + ' button');
          if (btn && !btn.disabled) {{ ev.preventDefault(); btn.click(); }}
        }});
      }}
    }})();
    </script>""", unsafe_allow_javascript=True)
