"""
Phase 6 dashboard (Fiserv's outline: interactive dashboard, Plotly/Dash).

    python -m dashboard.app                      # then open http://127.0.0.1:8050
    python -m dashboard.app --export reports/dashboard_snapshot.html   # one self-contained HTML file
    python -m dashboard.app --export FILE.html --without-data          # same, with no FSBI values in it

Five tabs, in the order the project's argument runs:
  1. Summary               the answer, the headline numbers and the two charts that carry the story
  2. Forecasts vs actuals  PCE and CPI forecasts against published values, with and without FSBI, and what the
                           forecasts are built from
  3. FSBI indicators       the index against public series, how the two relate, and whether FSBI leads
  4. Trading results       every strategy against its benchmark, equity curves, sensitivity, scenarios, Monte
                           Carlo, fresh data
  5. Insights              what forecast accuracy is worth, and the team's recommendations

It reads the tables in reports/tables/ (in git) and adds no analysis, so it always shows what the reports say. The
FSBI time series and the scatter come from data/interim/monthly_national.csv, which isn't in git; without it those
two panels show a note. The words (dashboard/story.py) quote numbers read from the tables at run time.

The static export contains the same panels, text and captions, with every dropdown option pre-drawn, so it works
without a server. An export made with data/ present contains FSBI values: don't commit it (use --without-data for a
copy that is safe to share anywhere).
"""
import argparse
from pathlib import Path

from dash import Dash, Input, Output, dash_table, dcc, html

from . import data as D
from . import figures as F
from . import story as S

TITLE = "Does the Fiserv Small Business Index lead PCE and CPI, and can it be traded?"
PROJECT = "Georgia Tech QCF capstone with Fiserv, fall 2026"
SOURCE = "Simulated results after costs; not investment advice."
NO_BAR = {"displayModeBar": False}

# ---------------------------------------------------------------- text shared by the app and the static export

TEXT = {
    "sum_q1": ("Does FSBI improve PCE and CPI forecasts?",
               "Each row is one target and forecast date. Blue is a forecast from the official data out by that "
               "date; orange adds FSBI; the grey tick is simply using the average. If FSBI helped, orange would sit "
               "to the left of blue. It doesn't in any of the eight cases."),
    "sum_q2": ("Can a strategy built on these forecasts beat its benchmark?",
               "Every simulated strategy, grouped the way Fiserv asked for them: before CPI is published and after. "
               "Orange uses FSBI, blue doesn't, and the grey tick is the simple benchmark it has to beat (such as "
               "always holding the same pair). Some beat their benchmark, but none by more than luck alone would "
               "explain once the number of tests is allowed for."),
    "fc_intro": ("Forecast against the published value",
                 "Forecasts made month by month using only data available at the time, Jul 2023 onward. Pick a "
                 "target and a model type; the chart shows the same model with and without FSBI. Black is what was "
                 "actually published."),
    "fc_abl": ("Does adding FSBI lower the error, for any model type?",
               "The same comparison for every model type at once. Blue is without FSBI, orange with; the dotted "
               "line is simply using the average. Orange to the left of blue would mean FSBI helps."),
    "fc_kf": ("Key factors: what the forecast is built from",
              "When a model can choose among every official and FSBI series available on the forecast date, these "
              "are the ones it keeps. A bar to the right pushes the forecast up when that series is high. Follows "
              "the target chosen above."),
    "ix_lines": ("FSBI against the official series",
                 "FSBI against the official series it's meant to lead, as growth rates: index levels trend "
                 "together and say nothing about which moves first."),
    "ix_scatter": ("How closely do they move together?",
                   "The same two series, one point per month. A tight upward cloud means they move together. Set a "
                   "lead to ask whether FSBI growth a few months earlier lines up with the official series later. "
                   "This view doesn't account for what else is known by the forecast date; the next chart does."),
    "ix_partial": ("What is left once official data is known?",
                   "How strongly FSBI relates to each target on its own, after allowing for the target's own recent "
                   "history, and after also allowing for the official data out by the forecast date. Bars show the "
                   "90% range. A useful predictor would stay clearly away from zero in the right-hand group."),
    "ix_heat": ("Heat map: is there a best lead?",
                "Each cell is how strongly FSBI sales growth, k months earlier, moves with the target year over year "
                "(pandemic months excluded). If FSBI led, one column would be clearly darker than the rest. From "
                "about two months on, each row is roughly flat and no lead stands out: a shared slow trend, not a "
                "lead."),
    "ix_lead": ("Does FSBI move first?",
                "How strongly FSBI k months earlier relates to the target, with 90% ranges. A lead would show as a "
                "relationship that stays clearly above zero for k of 1 or more, outside the pandemic. "
                "Year-over-year pairs are flat across k, which is a shared trend, not a lead."),
    "tr_table": ("Performance, all strategies",
                 "Every simulated strategy after costs, with its risk measures and the simple benchmark it has to "
                 "beat. Two verdicts: whether it beats that benchmark by more than luck would explain, allowing for "
                 "the number of strategies tested; and whether it meets the stricter criteria we set for it before "
                 "seeing any results."),
    "tr_table_how": "Click a header to sort, or type in the row under the headers to filter (numeric columns take "
                    "comparisons such as > 5). More columns, such as volatility and the Sortino ratio, are under "
                    "Toggle columns.",
    "tr_equity": ("Portfolio performance over time", "Growth of 100 and drawdown for any strategy."),
    "tr_dial": ("Sensitivity to forecast accuracy",
                "A strategy that trades on forecasting skill should earn more as the forecast gets better (towards "
                "the left). The Kalshi contracts do. The sector tilt does the opposite, which is why its return "
                "isn't credited to forecasting PCE. A perfect forecast (0) is shown as a reference only."),
    "tr_scen": ("Scenarios: optimistic and pessimistic PCE forecasts, costs and risk controls",
                "Pick a set of scenarios and a measure. Each row is one strategy; the round marker is the base case "
                "and the other markers show where that strategy lands in each scenario."),
    "tr_scen_table": "All scenarios, cumulative return",
    "tr_mc": ("Range of outcomes for the sector tilt",
              "2,000 simulated runs per row, adding realistic forecast noise, market swings, or both. The bar spans "
              "the middle 90% of outcomes, the tick is the middle outcome, and the black dot is what the backtest "
              "actually returned."),
    "tr_fresh": ("Fresh data: Aug and Sep 2026",
                 "Months that no model or rule was chosen on, traded with the same models. Two months only, so a "
                 "sanity check, not a test."),
    "ins_dial": ("", ""),
    "footer": "Simulated results after costs; not investment advice. Samples are small (21 to 24 trading periods "
              "for most strategies, 36 test months for the forecasts), so a small edge can't be ruled out. Full "
              "write-ups and limitations are in the project reports.",
}
SOURCES = {
    "sum_q1": "Source: table 00_headline (Phase 2).",
    "sum_q2": "Source: table p5_01 (Phase 5). Two rows identical to another are left out of the chart; they're in "
              "the table on the Trading results tab.",
    "fc_intro": "Source: p3_predictions and p3_cpi_predictions (Phases 3 and 4). Errors are recomputed on the months "
                "every shown model covers.",
    "fc_abl": "Source: p3_predictions and p3_cpi_predictions.",
    "fc_kf": "Source: table p3_09 (Phase 3).",
    "ix_lines": "Source: data/interim/monthly_national.csv (Phase 1; not in the repository).",
    "ix_scatter": "Source: data/interim/monthly_national.csv. The correlation and line are computed here and are "
                  "descriptive only.",
    "ix_partial": "Source: table 07 (Phase 2).",
    "ix_heat": "Source: table 06 (Phase 2), FSBI sales growth, seasonally adjusted.",
    "ix_lead": "Source: table 06 (Phase 2).",
    "tr_table": "Source: table p5_01 (Phase 5).",
    "tr_equity": "Sources: p4_01, p4_07 and the Phase 5 rebuild (each line ends at its p5_01 return).",
    "tr_dial": "Source: table p5_03 (Phase 5).",
    "tr_scen": "Source: table p5_04 (Phase 5).",
    "tr_mc": "Source: table p5_02 (Phase 5).",
    "tr_fresh": "Source: table p5_05 (Phase 5).",
    "ins_dial": "Sources: chart from table p5_03; figures in the text from tables p5_03, p5_04 and p5_02 (Phase 5).",
}
LEADS = [(0, "Same month"), (1, "FSBI 1 month earlier"), (2, "FSBI 2 months earlier"), (3, "FSBI 3 months earlier")]
WINDOWS = [("", "All months (2019 on)"), ("2022-07-01", "Jul 2022 on")]


def tile_specs():
    """(value, label, sub) for the four headline tiles."""
    h = D.headline_counts()
    return [
        (f"{h['fsbi_helped']} of {h['fsbi_cases']}", "forecast cases where adding FSBI lowered the error",
         "PCE spending, PCE prices and CPI, before and after CPI is out"),
        (f"{h['kalshi_rmse']:.3f} vs {h['our_rmse']:.3f}", "Kalshi's core PCE forecast error vs ours, after CPI",
         "percentage points; the market is about twice as accurate"),
        (f"{h['rows_pass_brief']} of {h['rows_scored']}", "strategy results that beat their benchmark reliably",
         "making money and beating the benchmark by more than luck, allowing for the number of tests"),
        (f"{h['best_return']:+.0f}%", "best result: FSBI sector tilt (retail vs staples)",
         "but a more accurate forecast would have earned less, so it isn't a forecasting edge"),
    ]


def forecast_tile_specs(panel, family):
    out = []
    if len(panel):
        mean = D.rmse(panel["mean"], panel.actual) if "mean" in panel else None
        wo = D.rmse(panel.without_fsbi, panel.actual) if "without_fsbi" in panel else None
        wi = D.rmse(panel.with_fsbi, panel.actual) if "with_fsbi" in panel else None
        if mean is not None:
            out.append((f"{mean:.3f}", "error, using the average", f"RMSE in percentage points, {len(panel)} months"))
        if wo is not None:
            out.append((f"{wo:.3f}", f"error, {family} without FSBI", "official data and recent history"))
        if wi is not None:
            out.append((f"{wi:.3f}", f"error, {family} with FSBI", "the same, plus three FSBI series"))
        if wo and wi is not None:
            out.append((f"{(wi / wo - 1) * 100:+.1f}%", "change in error from adding FSBI",
                        "negative would mean FSBI helps"))
    return out


# ---------------------------------------------------------------- shared pieces for callbacks and the export

def forecast_parts(target, family, variant, vintage):
    """(tile specs, forecast figure, ablation figure) for one selection."""
    base, date = target.split("|")
    label = dict(D.target_options())[target]
    panel = D.forecast_panel(base, date, family, variant, vintage)
    return (forecast_tile_specs(panel, family), F.forecast_vs_actual(panel, label, family),
            F.fsbi_ablation(D.family_rmse(base, date, variant, vintage), label))


def key_factor_parts(target):
    """(figure, caption) for the key-factors panel of one target and forecast date."""
    base, date = target.split("|")
    info, f = D.key_factors(D.TARGETS[base], date)            # p3_09 is keyed by the report labels
    return F.key_factors(info, f, D.TARGETS[base], D.DATES[date]), F.key_factors_caption(info, f)


def indicator_output(measure, form, public, start):
    form_label = {v: k for k, v in D.FSBI_FORMS.items()}[form]
    return F.indicator_lines(D.indicator_pair(measure, form, public, start or None), measure, public, form_label)


def scatter_output(measure, form, public, start, lead):
    form_label = {v: k for k, v in D.FSBI_FORMS.items()}[form]
    return F.relationship_scatter(D.relationship_pair(measure, form, public, start or None, int(lead)), measure,
                                  public, form_label, int(lead))


def partial_output(choice):
    target, date = choice.split("|")
    return F.partial_correlation(D.partial_correlations(target, date), target, D.DATES[date].split(" (")[0])


def pair_options():
    cc = D.table("06_cross_correlations")[["target", "FSBI"]].drop_duplicates()
    return [(f"{t}|{f}", f"{D.target_growth_name(t)} and FSBI {D.measure_name(f)}")
            for t, f in cc.itertuples(index=False)]


def dial_options():
    dial = D.table("p5_03_skill_dial")[["strategy", "case"]].drop_duplicates()
    return [(f"{s}|{c}", f"{s}, {c}") for s, c in dial.itertuples(index=False)]


# ---------------------------------------------------------------- Dash components

def graph(fig=None, gid=None):
    kw = {"id": gid} if gid else {}
    if fig is not None:
        kw["figure"] = fig
    return dcc.Graph(config=NO_BAR, **kw)


def tile(value, label, sub):
    return html.Div([html.Div(value, className="value"), html.Div(label, className="label"),
                     html.Div(sub, className="sub")], className="tile")


def note(text):
    return dcc.Markdown(text, className="note")


def section(key, *children):
    """A white card with the heading and intro text of TEXT[key], and its source note (SOURCES[key]) at the foot."""
    title, intro = TEXT[key]
    head = [html.H3(title), note(intro)] if title else []
    foot = [html.P(SOURCES[key], className="source-note")] if key in SOURCES else []
    return html.Div(head + list(children) + foot, className="section")


def takeaway(tab):
    heading, paragraphs = S.takeaway(tab)
    return html.Div([html.H2(heading)] + [dcc.Markdown(p) for p in paragraphs], className="takeaway")


def control(label, component, width="260px"):
    return html.Div([html.Label(label, className="name"), component], className="control", style={"width": width})


def dropdown(cid, options, value):
    return dcc.Dropdown(id=cid, options=[{"label": lab, "value": v} for v, lab in options], value=value,
                        clearable=False)


def segmented(cid, options, value):
    return dcc.RadioItems(id=cid, options=[{"label": lab, "value": v} for v, lab in options], value=value,
                          className="seg", inline=True)


def frame(df):
    """A plain HTML table for a small frame."""
    head = html.Tr([html.Th(c) for c in df.columns])
    body = [html.Tr([html.Td(v) for v in row]) for row in df.astype(str).itertuples(index=False)]
    return html.Div(html.Table([html.Thead(head), html.Tbody(body)]), className="plain-table")


def comparison_datatable():
    """The Phase 5 comparison as a sortable, filterable table (numbers sort by value; display rounding only)."""
    columns, records, hidden = F.comparison_records()
    numeric = [c["id"] for c in columns if c.get("type") == "numeric"]
    text = [c["id"] for c in columns if c.get("type") != "numeric"]
    return dash_table.DataTable(
        id="cmp-table", columns=columns, data=records, hidden_columns=hidden,
        sort_action="native", sort_mode="multi", filter_action="native",
        filter_options={"case": "insensitive", "placeholder_text": "filter…"},
        page_action="none",
        style_table={"overflowX": "auto"},
        style_header={"fontWeight": 600, "color": F.MUTED, "backgroundColor": "#f7f9fc", "whiteSpace": "normal",
                      "height": "auto", "border": "none", "borderBottom": "1px solid #cfd6e2"},
        style_filter={"backgroundColor": "white"},
        style_cell={"fontFamily": F.FONT, "fontSize": "13px", "color": F.INK, "padding": "7px 10px",
                    "border": "none", "borderBottom": f"1px solid {F.GRID}", "backgroundColor": F.SURFACE,
                    "minWidth": "70px", "maxWidth": "240px", "whiteSpace": "normal", "height": "auto"},
        style_cell_conditional=[{"if": {"column_id": c}, "textAlign": "right"} for c in numeric]
        + [{"if": {"column_id": c}, "textAlign": "left"} for c in text]
        + [{"if": {"column_id": "strategy"}, "minWidth": "220px"}, {"if": {"column_id": "window"}, "minWidth": "90px"}],
        css=[{"selector": ".show-hide", "rule": "font-family: inherit; font-size: 13px; margin: 0 0 8px;"}],
    )


# ---------------------------------------------------------------- tab contents

def summary_tab():
    return html.Div([
        takeaway("summary"),
        html.Div([tile(*t) for t in tile_specs()], className="tiles"),
        section("sum_q1", graph(F.headline_rmse())),
        section("sum_q2", graph(F.strategy_returns())),
        html.P(TEXT["footer"], className="footer"),
    ], className="page")


def forecast_tab():
    opts = D.target_options()
    return html.Div([
        takeaway("forecasts"),
        section("fc_intro",
                html.Div([
                    control("Target and forecast date", dropdown("fc-target", opts, opts[0][0]), "320px"),
                    control("Model family", dropdown("fc-family", [(f, f) for f in D.FAMILIES], "Lasso"), "200px"),
                    control("Pandemic rows in training",
                            dropdown("fc-variant", [("exclude", "Excluded"), ("dummy", "Kept, with a dummy")],
                                     "exclude"), "200px"),
                    control("Actual value", dropdown("fc-vintage", [("first", "First release"),
                                                                    ("latest", "Latest revision")], "first"),
                            "180px"),
                ], className="controls"),
                html.Div(id="fc-tiles", className="tiles tiles--inline"),
                graph(gid="fc-lines")),
        section("fc_abl", graph(gid="fc-ablation")),
        section("fc_kf", graph(gid="kf-bars"), html.P(id="kf-caption", className="caption")),
    ], className="page")


def fsbi_tab():
    pair_opts, pc_opts = pair_options(), D.partial_options()
    return html.Div([
        takeaway("fsbi"),
        section("ix_lines",
                html.Div([
                    control("FSBI measure", dropdown("ix-measure", [(m, m) for m in D.FSBI_MEASURES], "Sales")),
                    control("Form", dropdown("ix-form", [(v, k) for k, v in D.FSBI_FORMS.items()], "mom_sa")),
                    control("Compare with", dropdown("ix-public", [(p, p) for p in D.PUBLIC_SERIES],
                                                     "PCE spending"), "200px"),
                    control("Window", dropdown("ix-start", WINDOWS, "2022-07-01"), "200px"),
                ], className="controls"),
                graph(gid="ix-lines")),
        section("ix_scatter",
                html.Div([control("Timing", segmented("ix-lead", LEADS, 0), "auto")], className="controls"),
                graph(gid="ix-scatter"),
                html.P("Uses the measure, form, comparison series and window chosen above. Grey points are "
                       "pandemic months (Mar 2020 to Dec 2021), which Phases 2 and 3 exclude or flag.",
                       className="caption")),
        section("ix_partial",
                html.Div([control("Target and forecast date", dropdown("pc-target", pc_opts, pc_opts[0][0]),
                                  "360px")], className="controls"),
                graph(gid="pc-dots")),
        section("ix_heat", graph(F.lead_heatmap())),
        section("ix_lead",
                html.Div([control("Pair", dropdown("cc-pair", pair_opts, pair_opts[0][0]), "420px")],
                         className="controls"),
                graph(gid="cc-lines")),
    ], className="page")


def trading_tab():
    return html.Div([
        takeaway("trading"),
        section("tr_table", note(TEXT["tr_table_how"]), comparison_datatable()),
        section("tr_equity",
                html.Div([control("Strategy", dropdown("eq-choice", list(F.EQUITY_CHOICES.items()), "S3|XLY-XLP"),
                                  "400px")], className="controls"),
                html.Div([
                    html.Div([graph(gid="eq-lines"), html.P(id="eq-caption", className="caption")]),
                    html.Div([graph(gid="dd-lines"), html.P(id="dd-caption", className="caption")]),
                ], className="pair")),
        section("tr_dial",
                html.Div([control("Strategy", dropdown("sd-choice", dial_options(), "S3 sector tilt|XLY-XLP"),
                                  "400px")], className="controls"),
                graph(gid="sd-lines")),
        section("tr_scen",
                html.Div([
                    control("Scenarios", segmented("sc-group", [(g, g) for g in D.SCENARIO_GROUPS],
                                                   "PCE forecast accuracy"), "auto"),
                    control("Measure", segmented("sc-metric", list(D.SCENARIO_METRICS.items()), "cum_return_pct"),
                            "auto"),
                ], className="controls"),
                graph(gid="sc-dots"), html.P(id="sc-caption", className="caption"),
                html.Details([html.Summary(TEXT["tr_scen_table"], className="caption",
                                           style={"cursor": "pointer", "margin": "14px 0 8px"}),
                              frame(F.scenario_table())])),
        section("tr_mc", graph(F.monte_carlo())),
        section("tr_fresh", frame(F.fresh_table())),
    ], className="page")


def insights_tab():
    blocks = []
    for key, heading, intro, bullets in S.insights():
        body = [html.H3(heading), note(intro), html.Ul([html.Li(dcc.Markdown(b)) for b in bullets])]
        if key == "accuracy":                              # the brief's question, answered with one chart
            body.insert(2, graph(F.skill_dial("S1 core PCE contracts vs Kalshi", "day5", height=400)))
            body.append(html.P(SOURCES["ins_dial"], className="source-note"))
        blocks.append(html.Div(body, className="section insight"))
    return html.Div(blocks + [html.P(TEXT["footer"], className="footer")], className="page")


TABS = [("summary", "Summary", summary_tab), ("forecasts", "Forecasts vs actuals", forecast_tab),
        ("fsbi", "FSBI indicators", fsbi_tab), ("trading", "Trading results", trading_tab),
        ("insights", "Insights and recommendations", insights_tab)]


def build_app():
    app = Dash(__name__, title="FSBI capstone dashboard")
    app.layout = html.Div([
        html.Div(html.Div([html.P(PROJECT, className="project"), html.H1(TITLE),
                           html.P(S.answer(), className="answer"), html.P(SOURCE, className="source")],
                          className="wrap"), className="masthead"),
        dcc.Tabs(id="tabs", value="summary", parent_className="tabs-bar", className="tabs-holder", children=[
            dcc.Tab(label=label, value=value, children=make(), className="nav-tab",
                    selected_className="nav-tab--on") for value, label, make in TABS]),
    ])

    def forecast_callback(target, family, variant, vintage):
        tiles, lines, abl = forecast_parts(target, family, variant, vintage)
        return [tile(*t) for t in tiles], lines, abl

    app.callback(Output("fc-tiles", "children"), Output("fc-lines", "figure"), Output("fc-ablation", "figure"),
                 Input("fc-target", "value"), Input("fc-family", "value"), Input("fc-variant", "value"),
                 Input("fc-vintage", "value"))(forecast_callback)
    app.callback(Output("kf-bars", "figure"), Output("kf-caption", "children"),
                 Input("fc-target", "value"))(key_factor_parts)
    app.callback(Output("ix-lines", "figure"), Input("ix-measure", "value"), Input("ix-form", "value"),
                 Input("ix-public", "value"), Input("ix-start", "value"))(indicator_output)
    app.callback(Output("ix-scatter", "figure"), Input("ix-measure", "value"), Input("ix-form", "value"),
                 Input("ix-public", "value"), Input("ix-start", "value"), Input("ix-lead", "value"))(scatter_output)
    app.callback(Output("pc-dots", "figure"), Input("pc-target", "value"))(partial_output)
    app.callback(Output("cc-lines", "figure"), Input("cc-pair", "value"))(
        lambda pair: F.cross_correlation(*pair.split("|")))
    app.callback(Output("eq-lines", "figure"), Output("eq-caption", "children"), Output("dd-lines", "figure"),
                 Output("dd-caption", "children"), Input("eq-choice", "value"))(
        lambda choice: (F.equity_curve(choice), F.equity_caption(choice), F.drawdown_curve(choice),
                        F.drawdown_caption(choice)))
    app.callback(Output("sd-lines", "figure"), Input("sd-choice", "value"))(
        lambda choice: F.skill_dial(*choice.split("|")))
    app.callback(Output("sc-dots", "figure"), Output("sc-caption", "children"), Input("sc-group", "value"),
                 Input("sc-metric", "value"))(
        lambda group, metric: (F.scenario_chart(group, metric), F.SCENARIO_CAPTIONS[group]))
    return app


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--export", metavar="FILE", help="write a static HTML snapshot and exit")
    ap.add_argument("--without-data", action="store_true",
                    help="with --export: leave the FSBI time series and scatter out, so the file has no FSBI values")
    ap.add_argument("--port", type=int, default=8050)
    ap.add_argument("--debug", action="store_true")
    args = ap.parse_args()
    if args.export:
        from .export import export
        export(args.export, with_data=not args.without_data)
    else:
        build_app().run(port=args.port, debug=args.debug)
