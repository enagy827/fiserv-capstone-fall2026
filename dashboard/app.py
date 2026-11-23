"""
Phase 6 dashboard (Fiserv's outline: interactive dashboard, Plotly/Dash).

    python -m dashboard.app                      # then open http://127.0.0.1:8050
    python -m dashboard.app --export reports/dashboard_snapshot.html   # static copy, default selections

Four tabs, in the order the project's argument runs:
  1. Summary               the headline numbers and the two charts that carry the story
  2. Forecasts vs actuals  PCE and CPI forecasts against published values, with and without FSBI
  3. FSBI indicators       the index against public series, and whether it leads them
  4. Trading results       every strategy against its benchmark, equity curves, sensitivity, Monte Carlo, fresh data

It reads the tables in reports/tables/ (in git) and computes nothing new, so it always shows what the reports say.
The FSBI time series come from data/interim/monthly_national.csv, which isn't in git; without it that one panel shows
a note. The static export contains whatever the panels show, so don't commit an export made with data/ present.
"""
import argparse
from pathlib import Path

from dash import Dash, Input, Output, dash_table, dcc, html

from . import data as D
from . import figures as F

CARD = {"background": F.SURFACE, "border": f"1px solid {F.GRID}", "borderRadius": "8px", "padding": "12px 16px"}
PAGE = {"fontFamily": F.FONT, "color": F.INK, "maxWidth": "1180px", "margin": "0 auto", "padding": "20px 24px 60px"}
NOTE = {"color": F.MUTED, "fontSize": "13px", "lineHeight": "1.5", "maxWidth": "860px"}
ROW = {"display": "flex", "gap": "16px", "flexWrap": "wrap", "alignItems": "flex-end", "margin": "12px 0"}


def graph(fig, gid=None):
    kw = {"id": gid} if gid else {}
    return dcc.Graph(figure=fig, config={"displayModeBar": False}, **kw)


def tile(value, label, sub):
    return html.Div([html.Div(value, style={"fontSize": "30px", "fontWeight": 600}),
                     html.Div(label, style={"fontSize": "14px", "marginTop": "2px"}),
                     html.Div(sub, style={"fontSize": "12px", "color": F.MUTED, "marginTop": "4px"})],
                    style={**CARD, "flex": "1 1 220px"})


def frame(df):
    """A plain HTML table for a small frame."""
    cell = {"padding": "6px 10px", "borderBottom": f"1px solid {F.GRID}", "fontSize": "12.5px", "textAlign": "left",
            "whiteSpace": "nowrap"}
    head = html.Tr([html.Th(c, style={**cell, "color": F.MUTED, "fontWeight": 600}) for c in df.columns])
    body = [html.Tr([html.Td(v, style=cell) for v in row]) for row in df.astype(str).itertuples(index=False)]
    return html.Div(html.Table([html.Thead(head), html.Tbody(body)], style={"borderCollapse": "collapse"}),
                    style={"overflowX": "auto", **CARD})


def comparison_datatable():
    """The Phase 5 comparison as a sortable, filterable table (numbers sort by value; display rounding only)."""
    columns, records = F.comparison_records()
    numeric = [c["id"] for c in columns if c.get("type") == "numeric"]
    text = [c["id"] for c in columns if c.get("type") != "numeric"]
    return html.Div(dash_table.DataTable(
        id="cmp-table", columns=columns, data=records,
        sort_action="native", sort_mode="multi", filter_action="native",
        filter_options={"case": "insensitive", "placeholder_text": "filter…"},
        page_action="none",
        style_table={"overflowX": "auto"},
        style_header={"fontWeight": 600, "color": F.MUTED, "backgroundColor": F.SURFACE, "whiteSpace": "normal",
                      "height": "auto", "borderBottom": f"1px solid {F.GRID}"},
        style_filter={"backgroundColor": "white"},
        style_cell={"fontFamily": F.FONT, "fontSize": "12.5px", "color": F.INK, "padding": "6px 10px",
                    "border": "none", "borderBottom": f"1px solid {F.GRID}", "backgroundColor": F.SURFACE,
                    "minWidth": "70px", "maxWidth": "240px", "whiteSpace": "normal", "height": "auto"},
        style_cell_conditional=[{"if": {"column_id": c}, "textAlign": "right"} for c in numeric]
        + [{"if": {"column_id": c}, "textAlign": "left"} for c in text]
        + [{"if": {"column_id": "family"}, "minWidth": "180px"}],
    ), style=CARD)


def control(label, component, width="260px"):
    return html.Div([html.Label(label, style={"fontSize": "12px", "color": F.MUTED}), component],
                    style={"width": width})


def dropdown(cid, options, value):
    return dcc.Dropdown(id=cid, options=[{"label": lab, "value": v} for v, lab in options], value=value,
                        clearable=False)


# ---------------------------------------------------------------- tab contents

def summary_tab():
    h = D.headline_counts()
    return html.Div([
        html.Div([
            tile(f"{h['fsbi_helped']} of {h['fsbi_cases']}", "cases where adding FSBI lowered forecast error",
                 "ridge, history + public data vs + FSBI core (table 00_headline)"),
            tile(f"{h['kalshi_rmse']:.3f} vs {h['our_rmse']:.3f}", "Kalshi's core PCE error vs ours, day 19",
                 f"RMSE in pp; Diebold-Mariano p = {h['kalshi_dm_p']:.3f} (table p4_02)"),
            tile(f"{h['rows_pass_brief']} of {h['rows_scored']}", "strategy rows that pass the brief's standard",
                 "positive, beats its benchmark, 10+ periods, Holm p < 0.10 (table p5_01)"),
            tile(f"{h['best_return']:+.0f}%", f"best row: sector tilt {h['best_label']}",
                 f"Holm p = {h['best_holm_p']:.2f}, and a more accurate forecast earns less (table p5_03)"),
        ], style=ROW),
        html.H3("1. Is FSBI a leading predictor of PCE and CPI?"),
        html.P("Not in this sample. Each row below is one target and forecast date. Blue is a model on the target's "
               "own history plus public data; orange adds the FSBI core. If FSBI helped, orange would sit to the "
               "left of blue. It doesn't in any of the eight cases.", style=NOTE),
        graph(F.headline_rmse()),
        html.H3("2. Can a forecast-based strategy beat its benchmark?"),
        html.P("Each row is one strategy and arm from Phases 4 and 5, with its naive or historical benchmark as a "
               "grey tick. Nine rows make money and beat their benchmark, but none of those gaps survives the "
               "multiple-testing adjustment. The FSBI sector tilt looks best, and the Trading tab shows why it "
               "isn't read as a forecasting edge.", style=NOTE),
        graph(F.strategy_returns()),
        html.P("Samples are small (21 to 24 periods for most rows), so no significant result doesn't rule out a "
               "small edge. Details and limitations: reports/phase5_report.md.", style=NOTE),
    ])


def forecast_tab():
    opts = D.target_options()
    return html.Div([
        html.P("Walk-forward, out-of-sample forecasts from Phase 3 (PCE) and the Phase 4 redo (CPI), Jul 2023 "
               "onward. Pick a target and a model family; the chart shows the same model with and without the FSBI "
               "core, on the months all shown models cover.", style=NOTE),
        html.Div([
            control("Target and forecast date", dropdown("fc-target", opts, opts[0][0]), "320px"),
            control("Model family", dropdown("fc-family", [(f, f) for f in D.FAMILIES], "Lasso"), "200px"),
            control("Pandemic rows in training", dropdown("fc-variant", [("exclude", "Excluded"),
                                                                        ("dummy", "Kept, with a dummy")], "exclude"),
                    "200px"),
            control("Actual value", dropdown("fc-vintage", [("first", "First release"), ("latest", "Latest revision")],
                                             "first"), "180px"),
        ], style=ROW),
        html.Div(id="fc-tiles", style=ROW),
        dcc.Graph(id="fc-lines", config={"displayModeBar": False}),
        dcc.Graph(id="fc-ablation", config={"displayModeBar": False}),
    ])


def fsbi_tab():
    cc = D.table("06_cross_correlations")
    pairs = cc[["target", "FSBI"]].drop_duplicates()
    pair_opts = [(f"{t}|{f}", f"{t} and FSBI {f}") for t, f in pairs.itertuples(index=False)]
    return html.Div([
        html.P("The index against the public series it's meant to lead. Growth rates only: levels trend together "
               "and say nothing about a lead.", style=NOTE),
        html.Div([
            control("FSBI measure", dropdown("ix-measure", [(m, m) for m in D.FSBI_MEASURES], "Sales")),
            control("Form", dropdown("ix-form", [(v, k) for k, v in D.FSBI_FORMS.items()], "mom_sa")),
            control("Compare with", dropdown("ix-public", [(p, p) for p in D.PUBLIC_SERIES], "PCE spending"), "200px"),
            control("Window", dropdown("ix-start", [("", "All months (2019 on)"), ("2022-07-01", "Jul 2022 on")],
                                       "2022-07-01"), "200px"),
        ], style=ROW),
        dcc.Graph(id="ix-lines", config={"displayModeBar": False}),
        html.H3("Does it lead?"),
        html.P("Correlation between FSBI k months earlier and the target, with 90% bootstrap intervals (Phase 2, "
               "table 06). A lead would show as a correlation that stays clearly above zero for k of 1 or more "
               "outside the pandemic. YoY pairs are flat across k, which is a shared trend, not a lead.", style=NOTE),
        html.Div([control("Pair", dropdown("cc-pair", pair_opts, pair_opts[0][0]), "420px")], style=ROW),
        dcc.Graph(id="cc-lines", config={"displayModeBar": False}),
    ])


def trading_tab():
    dial = D.table("p5_03_skill_dial")[["strategy", "case"]].drop_duplicates()
    dial_opts = [(f"{s}|{c}", f"{s}, {c}") for s, c in dial.itertuples(index=False)]
    return html.Div([
        html.P("Simulated results from Phases 4 and 5, after fees and costs. Every strategy was scored two ways: "
               "the brief's standard (beat a naive or historical benchmark) and each strategy's own stricter, "
               "pre-set criteria.", style=NOTE),
        html.H3("Performance, all strategies"),
        html.P("Every scored row from Phase 5 (table p5_01): cumulative return after costs, risk measures, its naive "
               "or historical benchmark, and the verdict on both standards. Click a header to sort (shift-click to "
               "sort by several). Type in the row under the headers to filter: text matches part of a value, and "
               "numeric columns take comparisons such as > 5 or < 0.10.", style=NOTE),
        comparison_datatable(),
        html.H3("Portfolio performance over time"),
        html.Div([control("Strategy", dropdown("eq-choice", list(F.EQUITY_CHOICES.items()), "S3|XLY-XLP"), "360px")],
                 style=ROW),
        html.Div([
            html.Div([dcc.Graph(id="eq-lines", config={"displayModeBar": False}),
                      html.P(id="eq-caption", style=NOTE)], style={"flex": "1 1 540px", "minWidth": 0}),
            html.Div([dcc.Graph(id="dd-lines", config={"displayModeBar": False}),
                      html.P(id="dd-caption", style=NOTE)], style={"flex": "1 1 540px", "minWidth": 0}),
        ], style={"display": "flex", "gap": "16px", "flexWrap": "wrap"}),
        html.H3("Sensitivity to forecast accuracy"),
        html.P("A strategy that trades on forecasting skill should earn more as the forecast gets better (towards "
               "the left). The Kalshi contracts do. The sector tilt does the opposite, which is why its return "
               "isn't credited to forecasting PCE.", style=NOTE),
        html.Div([control("Strategy", dropdown("sd-choice", dial_opts, "S3 sector tilt|XLY-XLP"), "360px")],
                 style=ROW),
        dcc.Graph(id="sd-lines", config={"displayModeBar": False}),
        html.H3("Monte Carlo on the sector tilt"),
        html.P("Each row is one pair, arm and simulation from 2,000 runs (table p5_02): the bar is the 5th to 95th "
               "percentile of cumulative return, the tick the median, the black dot the actual backtest.",
               style=NOTE),
        graph(F.monte_carlo()),
        html.H3("Scenarios: cumulative return"),
        html.P("Cumulative return of each strategy under Phase 5's scenarios: optimistic and pessimistic PCE "
               "forecasts (λ = 0.5 and 1.5), costs, spreads, stops and vol target (table p5_04).", style=NOTE),
        frame(F.scenario_table()),
        html.H3("Fresh data: Aug and Sep 2026"),
        html.P("Months no model or rule was chosen on, traded with the committed models (table p5_05). Two months "
               "only, so a sanity check, not a test.", style=NOTE),
        frame(F.fresh_table()),
    ])


# ---------------------------------------------------------------- shared pieces for callbacks and the export

def forecast_outputs(target, family, variant, vintage):
    base, date = target.split("|")
    label = dict(D.target_options())[target]
    panel = D.forecast_panel(base, date, family, variant, vintage)
    tiles = []
    if len(panel):
        mean = D.rmse(panel["mean"], panel.actual) if "mean" in panel else None
        wo = D.rmse(panel.without_fsbi, panel.actual) if "without_fsbi" in panel else None
        wi = D.rmse(panel.with_fsbi, panel.actual) if "with_fsbi" in panel else None
        if mean is not None:
            tiles.append(tile(f"{mean:.3f}", "RMSE, training mean", f"{len(panel)} months"))
        if wo is not None:
            tiles.append(tile(f"{wo:.3f}", f"RMSE, {family} without FSBI", "history + public data"))
        if wi is not None:
            tiles.append(tile(f"{wi:.3f}", f"RMSE, {family} with FSBI", "history + public data + FSBI core"))
        if wo and wi is not None:
            tiles.append(tile(f"{(wi / wo - 1) * 100:+.1f}%", "change in error from adding FSBI",
                              "negative would mean FSBI helps"))
    return tiles, F.forecast_vs_actual(panel, label, family), \
        F.fsbi_ablation(D.family_rmse(base, date, variant, vintage), label)


def indicator_output(measure, form, public, start):
    form_label = {v: k for k, v in D.FSBI_FORMS.items()}[form]
    return F.indicator_lines(D.indicator_pair(measure, form, public, start or None), measure, public, form_label)


def build_app():
    app = Dash(__name__, title="FSBI capstone dashboard")
    app.layout = html.Div([
        html.H1("Does the Fiserv Small Business Index lead PCE and CPI, and can it be traded?",
                style={"fontSize": "24px", "marginBottom": "4px"}),
        html.Div("Georgia Tech QCF capstone with Fiserv, fall 2026. Every number comes from a table in "
                 "reports/tables/.", style=NOTE),
        dcc.Tabs(id="tabs", value="summary", style={"marginTop": "16px"}, children=[
            dcc.Tab(label="Summary", value="summary", children=summary_tab()),
            dcc.Tab(label="Forecasts vs actuals", value="forecasts", children=forecast_tab()),
            dcc.Tab(label="FSBI indicators", value="fsbi", children=fsbi_tab()),
            dcc.Tab(label="Trading results", value="trading", children=trading_tab()),
        ]),
    ], style=PAGE)

    app.callback(Output("fc-tiles", "children"), Output("fc-lines", "figure"), Output("fc-ablation", "figure"),
                 Input("fc-target", "value"), Input("fc-family", "value"), Input("fc-variant", "value"),
                 Input("fc-vintage", "value"))(forecast_outputs)
    app.callback(Output("ix-lines", "figure"), Input("ix-measure", "value"), Input("ix-form", "value"),
                 Input("ix-public", "value"), Input("ix-start", "value"))(indicator_output)
    app.callback(Output("cc-lines", "figure"), Input("cc-pair", "value"))(
        lambda pair: F.cross_correlation(*pair.split("|")))
    app.callback(Output("eq-lines", "figure"), Output("eq-caption", "children"), Output("dd-lines", "figure"),
                 Output("dd-caption", "children"), Input("eq-choice", "value"))(
        lambda choice: (F.equity_curve(choice), F.equity_caption(choice), F.drawdown_curve(choice),
                        F.drawdown_caption(choice)))
    app.callback(Output("sd-lines", "figure"), Input("sd-choice", "value"))(
        lambda choice: F.skill_dial(*choice.split("|")))
    return app


def export(path):
    """One static HTML file with every panel at its default selection (no server needed to open it)."""
    h = D.headline_counts()
    t0 = D.target_options()[0][0]
    _, fc_lines, fc_abl = forecast_outputs(t0, "Lasso", "exclude", "first")
    pair0 = D.table("06_cross_correlations")[["target", "FSBI"]].iloc[0]
    sections = [
        ("Summary", [
            f"<p><b>{h['fsbi_helped']} of {h['fsbi_cases']}</b> cases where adding FSBI lowered forecast error · "
            f"Kalshi core PCE RMSE <b>{h['kalshi_rmse']:.3f}</b> vs ours <b>{h['our_rmse']:.3f}</b> (day 19) · "
            f"<b>{h['rows_pass_brief']} of {h['rows_scored']}</b> strategy rows pass the brief's standard · "
            f"best row {h['best_return']:+.0f}% (Holm p = {h['best_holm_p']:.2f})</p>",
            F.headline_rmse(), F.strategy_returns()]),
        ("Forecasts vs actuals", [fc_lines, fc_abl]),
        ("FSBI indicators", [indicator_output("Sales", "mom_sa", "PCE spending", "2022-07-01"),
                             F.cross_correlation(pair0.target, pair0.FSBI)]),
        ("Trading results", [F.comparison_table(), F.equity_curve("S3|XLY-XLP"), F.equity_curve("S1|day19"),
                             F.skill_dial("S3 sector tilt", "XLY-XLP"),
                             F.skill_dial("S1 core PCE contracts vs Kalshi", "day5"), F.monte_carlo(),
                             F.scenario_table(), F.fresh_table()]),
    ]
    parts, first = [], True
    for title, items in sections:
        parts.append(f"<h2>{title}</h2>")
        for item in items:
            if isinstance(item, str):
                parts.append(item)
            elif hasattr(item, "to_html") and not hasattr(item, "to_plotly_json"):
                parts.append("<div class='tbl'>" + item.to_html(index=False, border=0) + "</div>")
            else:
                parts.append(item.to_html(full_html=False, include_plotlyjs="inline" if first else False,
                                          config={"displayModeBar": False}))
                first = False
    css = (f"body{{font-family:{F.FONT};color:{F.INK};max-width:1180px;margin:0 auto;padding:20px 24px 60px}}"
           f"h2{{margin-top:36px;border-bottom:1px solid {F.GRID};padding-bottom:6px}}"
           f".tbl{{overflow-x:auto}}table{{border-collapse:collapse;font-size:12.5px}}"
           f"td,th{{padding:6px 10px;border-bottom:1px solid {F.GRID};text-align:left;white-space:nowrap}}"
           f"th{{color:{F.MUTED}}}")
    html_doc = ("<!DOCTYPE html><html><head><meta charset='utf-8'><title>FSBI capstone dashboard (snapshot)</title>"
                f"<style>{css}</style></head><body><h1 style='font-size:24px'>Does the Fiserv Small Business Index "
                "lead PCE and CPI, and can it be traded?</h1><p style='color:#52514e'>Static snapshot of the Phase 6 "
                "dashboard at its default selections. Run <code>python -m dashboard.app</code> for the interactive "
                "version.</p>" + "\n".join(parts) + "</body></html>")
    Path(path).write_text(html_doc, encoding="utf-8")
    print(f"wrote {path} ({len(html_doc) / 1e6:.1f} MB)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--export", metavar="FILE", help="write a static HTML snapshot and exit")
    ap.add_argument("--port", type=int, default=8050)
    ap.add_argument("--debug", action="store_true")
    args = ap.parse_args()
    if args.export:
        export(args.export)
    else:
        build_app().run(port=args.port, debug=args.debug)
