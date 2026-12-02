"""Text and small helpers copied from dashboard/app.py (lines 34-212 on the Dec 2 version), without the Dash parts.
Copied, not imported, so the Streamlit app never changes the original dashboard and vice versa."""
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
