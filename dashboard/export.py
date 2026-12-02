"""
Static export of the Phase 6 dashboard: one self-contained HTML file that opens without a server.

    python -m dashboard.app --export reports/dashboard_snapshot.html
    python -m dashboard.app --export FILE.html --without-data     # no FSBI values in the file

It has the same five tabs, text, captions and charts as the Dash app (it calls the same functions in figures.py,
data.py and story.py). Dropdowns work because every option is drawn in advance and the page shows the one that
matches the selection; charts are drawn the first time they become visible. Two things differ from the app, and the
page says so where they apply:
  - the forecast charts are fixed to pandemic rows excluded and first-release actuals;
  - the FSBI time series and scatter are fixed to the sales measure from Jul 2022 on;
  - the comparison table is a plain table with the eight main columns (no sorting, filtering or extra columns).
The stylesheet is dashboard/assets/style.css, inlined. Fonts load from Google Fonts when online and fall back to
the system font otherwise.

An export made with data/ present contains FSBI values in the FSBI tab, so it mustn't be committed while Fiserv's
terms of use are unconfirmed; --without-data writes those two panels as a note instead.
"""
import html as H
import json
from pathlib import Path

from plotly.offline import get_plotlyjs

from . import app as A
from . import data as D
from . import figures as F
from . import story as S

ASSETS = Path(__file__).resolve().parent / "assets"

SCRIPT = """
const FIGS = JSON.parse(document.getElementById('figs').textContent);
function draw(root) {
  root.querySelectorAll('.fig').forEach(el => {
    if (el.offsetParent === null) return;
    if (el.dataset.drawn) { Plotly.Plots.resize(el); return; }
    const f = FIGS[el.dataset.fig];
    Plotly.newPlot(el, f.data, f.layout, {displayModeBar: false, responsive: true});
    el.dataset.drawn = '1';
  });
}
function sync() {
  document.querySelectorAll('.opt').forEach(p => {
    const want = p.dataset.for.split(',').map(id => document.getElementById(id).value).join('|');
    p.hidden = p.dataset.value !== want;
  });
  draw(document);
}
function showTab(name) {
  document.querySelectorAll('.tabpane').forEach(p => { p.hidden = p.id !== 'tab-' + name; });
  document.querySelectorAll('.nav-tab').forEach(b => {
    const on = b.dataset.tab === name;
    b.classList.toggle('nav-tab--on', on);
    b.setAttribute('aria-selected', on);
  });
  draw(document);
}
document.querySelectorAll('.nav-tab').forEach(b => b.addEventListener('click', () => showTab(b.dataset.tab)));
document.querySelectorAll('select.pick').forEach(s => s.addEventListener('change', sync));
document.querySelectorAll('details').forEach(d => d.addEventListener('toggle', () => draw(d)));
showTab('summary'); sync();
"""

EXTRA_CSS = """
button.nav-tab { font-family: inherit; }
select.pick { font-family: inherit; font-size: 14px; color: #16202e; padding: 7px 10px; border: 1px solid #cfd6e2;
              border-radius: 6px; background: #ffffff; max-width: 100%; }
.fig { width: 100%; }
.snapshot { color: #8fa0bd; font-size: 12.5px; margin: 0 0 22px; }
"""


class Page:
    """Collects figures (stored once as JSON) and builds HTML strings."""

    def __init__(self):
        self.figs = {}

    def fig(self, figure):
        fid = f"f{len(self.figs)}"
        self.figs[fid] = json.loads(figure.to_json())
        height = int(figure.layout.height or 400)
        return f"<div class='fig' data-fig='{fid}' style='min-height:{height}px'></div>"

    @staticmethod
    def note(text, cls="note"):
        return f"<p class='{cls}'>{S.to_html(text)}</p>"

    @staticmethod
    def table(df):
        return "<div class='plain-table'>" + df.to_html(index=False, border=0, escape=True) + "</div>"

    @staticmethod
    def tiles(specs, inline=False):
        cells = "".join(f"<div class='tile'><div class='value'>{H.escape(v)}</div><div class='label'>{H.escape(l)}"
                        f"</div><div class='sub'>{H.escape(s)}</div></div>" for v, l, s in specs)
        return f"<div class='tiles{' tiles--inline' if inline else ''}'>{cells}</div>"

    @staticmethod
    def takeaway(tab):
        heading, paragraphs = S.takeaway(tab)
        return (f"<div class='takeaway'><h2>{H.escape(heading)}</h2>"
                + "".join(f"<p>{S.to_html(p)}</p>" for p in paragraphs) + "</div>")

    @staticmethod
    def section(key, *parts, cls="section"):
        title, intro = A.TEXT[key]
        head = f"<h3>{H.escape(title)}</h3>{Page.note(intro)}" if title else ""
        foot = f"<p class='source-note'>{H.escape(A.SOURCES[key])}</p>" if key in A.SOURCES else ""
        return f"<div class='{cls}'>{head}" + "".join(parts) + f"{foot}</div>"

    @staticmethod
    def select(sid, label, options, value):
        opts = "".join(f"<option value='{H.escape(str(v), quote=True)}'{' selected' if v == value else ''}>"
                       f"{H.escape(lab)}</option>" for v, lab in options)
        return (f"<div class='control'><label class='name' for='{sid}'>{H.escape(label)}</label>"
                f"<select class='pick' id='{sid}'>{opts}</select></div>")

    @staticmethod
    def controls(*selects):
        return "<div class='controls'>" + "".join(selects) + "</div>"

    @staticmethod
    def option(select_ids, values, body):
        """A block shown only when the named selects hold these values."""
        value = "|".join(str(v) for v in values)
        return (f"<div class='opt' data-for='{','.join(select_ids)}' data-value='{H.escape(value, quote=True)}' "
                f"hidden>{body}</div>")


def _summary(p):
    return (p.takeaway("summary") + p.tiles(A.tile_specs())
            + p.section("sum_q1", p.fig(F.headline_rmse()))
            + p.section("sum_q2", p.fig(F.strategy_returns()))
            + p.note(A.TEXT["footer"], "footer"))


def _forecasts(p):
    targets = D.target_options()
    families = [(f, f) for f in D.FAMILIES]
    lines, ablation, factors = [], [], []
    for tv, _ in targets:
        for fam, _ in families:
            tiles, fig, _abl = A.forecast_parts(tv, fam, "exclude", "first")
            lines.append(p.option(["x-fc-target", "x-fc-family"], [tv, fam], p.tiles(tiles, inline=True) + p.fig(fig)))
        ablation.append(p.option(["x-fc-target"], [tv], p.fig(A.forecast_parts(tv, "Lasso", "exclude", "first")[2])))
        kf, cap = A.key_factor_parts(tv)
        factors.append(p.option(["x-fc-target"], [tv], p.fig(kf) + p.note(cap, "caption")))
    fixed = p.note("In this snapshot, pandemic rows are excluded from training and actual values are first "
                   "releases; the interactive app can switch both.", "caption")
    return (p.takeaway("forecasts")
            + p.section("fc_intro",
                        p.controls(p.select("x-fc-target", "Target and forecast date", targets, targets[0][0]),
                                   p.select("x-fc-family", "Model family", families, "Lasso")),
                        *lines, fixed)
            + p.section("fc_abl", *ablation)
            + p.section("fc_kf", *factors))


def _fsbi(p, with_data):
    forms = [(v, k) for k, v in D.FSBI_FORMS.items()]
    publics = [(s, s) for s in D.PUBLIC_SERIES]
    start, measure = "2022-07-01", "Sales"
    if with_data and D.national() is not None:
        lines, scatters = [], []
        for form, _ in forms:
            for public, _ in publics:
                lines.append(p.option(["x-ix-form", "x-ix-public"], [form, public],
                                      p.fig(A.indicator_output(measure, form, public, start))))
                for lead, _ in A.LEADS:
                    scatters.append(p.option(["x-ix-form", "x-ix-public", "x-ix-lead"], [form, public, lead],
                                             p.fig(A.scatter_output(measure, form, public, start, lead))))
        fixed = p.note("In this snapshot the FSBI measure is sales and the window is Jul 2022 on; the interactive "
                       "app has transactions, real sales and the full history.", "caption")
        series = p.section("ix_lines",
                           p.controls(p.select("x-ix-form", "Form", forms, "mom_sa"),
                                      p.select("x-ix-public", "Compare with", publics, "PCE spending")),
                           *lines, fixed)
        scatter = p.section("ix_scatter", p.controls(p.select("x-ix-lead", "Timing", A.LEADS, 0)), *scatters,
                            p.note("Uses the form and comparison series chosen above.", "caption"))
    else:
        gone = ("This copy was made without the FSBI data file, so it contains no FSBI values. Run the "
                "interactive app with the team's data/ folder to see this chart.")
        series = p.section("ix_lines", p.fig(F.empty(gone)))
        scatter = p.section("ix_scatter", p.fig(F.empty(gone)))
    pcs, pairs = D.partial_options(), A.pair_options()
    partial = p.section("ix_partial",
                        p.controls(p.select("x-pc-target", "Target and forecast date", pcs, pcs[0][0])),
                        *[p.option(["x-pc-target"], [v], p.fig(A.partial_output(v))) for v, _ in pcs])
    heat = p.section("ix_heat", p.fig(F.lead_heatmap()))
    lead = p.section("ix_lead", p.controls(p.select("x-cc-pair", "Pair", pairs, pairs[0][0])),
                     *[p.option(["x-cc-pair"], [v], p.fig(F.cross_correlation(*v.split("|")))) for v, _ in pairs])
    return p.takeaway("fsbi") + series + scatter + partial + heat + lead


def _trading(p):
    equity = list(F.EQUITY_CHOICES.items())
    eq_parts = []
    for choice, _ in equity:
        body = ("<div class='pair'>"
                f"<div>{p.fig(F.equity_curve(choice))}{p.note(F.equity_caption(choice), 'caption')}</div>"
                f"<div>{p.fig(F.drawdown_curve(choice))}{p.note(F.drawdown_caption(choice), 'caption')}</div></div>")
        eq_parts.append(p.option(["x-eq-choice"], [choice], body))
    dials = A.dial_options()
    groups = [(g, g) for g in D.SCENARIO_GROUPS]
    metrics = list(D.SCENARIO_METRICS.items())
    scen = [p.option(["x-sc-group", "x-sc-metric"], [g, m],
                     p.fig(F.scenario_chart(g, m)) + p.note(F.SCENARIO_CAPTIONS[g], "caption"))
            for g, _ in groups for m, _ in metrics]
    return (p.takeaway("trading")
            + p.section("tr_table", p.table(F.comparison_table()))
            + p.section("tr_equity", p.controls(p.select("x-eq-choice", "Strategy", equity, "S3|XLY-XLP")), *eq_parts)
            + p.section("tr_dial", p.controls(p.select("x-sd-choice", "Strategy", dials, "S3 sector tilt|XLY-XLP")),
                        *[p.option(["x-sd-choice"], [v], p.fig(F.skill_dial(*v.split("|")))) for v, _ in dials])
            + p.section("tr_scen",
                        p.controls(p.select("x-sc-group", "Scenarios", groups, "PCE forecast accuracy"),
                                   p.select("x-sc-metric", "Measure", metrics, "cum_return_pct")),
                        *scen,
                        f"<details><summary class='caption' style='cursor:pointer;margin:14px 0 8px'>"
                        f"{H.escape(A.TEXT['tr_scen_table'])} (click to show)</summary>"
                        f"{p.table(F.scenario_table())}</details>")
            + p.section("tr_mc", p.fig(F.monte_carlo()))
            + p.section("tr_fresh", p.table(F.fresh_table())))


def _insights(p):
    out = []
    for key, heading, intro, bullets in S.insights():
        chart = ""
        if key == "accuracy":
            chart = p.fig(F.skill_dial("S1 core PCE contracts vs Kalshi", "day5", height=400))
        foot = f"<p class='source-note'>{H.escape(A.SOURCES['ins_dial'])}</p>" if key == "accuracy" else ""
        out.append(f"<div class='section insight'><h3>{H.escape(heading)}</h3>{p.note(intro)}{chart}<ul>"
                   + "".join(f"<li>{S.to_html(b)}</li>" for b in bullets) + f"</ul>{foot}</div>")
    return "".join(out) + p.note(A.TEXT["footer"], "footer")


def build(with_data=True):
    """The whole page as one HTML string."""
    p = Page()
    bodies = {"summary": _summary(p), "forecasts": _forecasts(p), "fsbi": _fsbi(p, with_data),
              "trading": _trading(p), "insights": _insights(p)}
    nav = "".join(f"<button class='nav-tab' role='tab' data-tab='{v}'>{H.escape(label)}</button>"
                  for v, label, _ in A.TABS)
    panes = "".join(f"<div class='tabpane page' id='tab-{v}' role='tabpanel' hidden>{bodies[v]}</div>"
                    for v, _, _ in A.TABS)
    css = (ASSETS / "style.css").read_text(encoding="utf-8") + EXTRA_CSS
    figs = json.dumps(p.figs, separators=(",", ":")).replace("</", "<\\/")
    return (
        "<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width, initial-scale=1'>"
        f"<title>FSBI capstone dashboard (snapshot)</title><style>{css}</style></head><body>"
        f"<div class='masthead'><div class='wrap'><p class='project'>{H.escape(A.PROJECT)}</p>"
        f"<h1>{H.escape(A.TITLE)}</h1><p class='answer'>{H.escape(S.answer())}</p>"
        f"<p class='source'>{H.escape(A.SOURCE)} Snapshot of the Phase 6 dashboard; run "
        "<code>python -m dashboard.app</code> for the full interactive version.</p></div>"
        f"<div class='tabs-bar'><div class='tabs-holder' role='tablist'>{nav}</div></div></div>"
        f"{panes}"
        f"<script type='application/json' id='figs'>{figs}</script>"
        f"<script>{get_plotlyjs()}</script><script>{SCRIPT}</script></body></html>"
    ), len(p.figs)


def export(path, with_data=True):
    doc, n = build(with_data)
    Path(path).write_text(doc, encoding="utf-8")
    has = with_data and D.national() is not None
    print(f"wrote {path} ({len(doc) / 1e6:.1f} MB, {n} charts, "
          f"{'CONTAINS FSBI values: do not commit' if has else 'no FSBI values'})")
