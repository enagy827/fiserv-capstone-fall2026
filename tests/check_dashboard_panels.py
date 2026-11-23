"""
Checks for the dashboard panels and text added on Nov 23 (key factors, relationship charts, scenario chart,
takeaways, static export). Run from the repo root:

    python tests/check_dashboard_panels.py

Needs pandas, scipy, plotly and dash (the export imports the app's layout text). Exits 1 on any failure.
Each check compares what a chart draws, or what the text quotes, with the committed table it claims to come from.
"""
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from dashboard import data as D          # noqa: E402
from dashboard import figures as F       # noqa: E402
from dashboard import story as S         # noqa: E402

results = []


def check(name, ok, detail=""):
    results.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {name}{'  ' + detail if detail else ''}")


def close(a, b, tol=1e-9):
    return abs(float(a) - float(b)) <= tol


# ---- key factors: every bar equals the coefficient printed in p3_09, FSBI columns are the orange ones
t9 = D.table("p3_09_lasso_selected")
for _, r in t9.iterrows():
    info, f = D.key_factors(r.target, r.date)
    fig = F.key_factors(info, f, r.target, D.DATES[r.date])
    listed = [] if not isinstance(r.top_columns, str) else r.top_columns.split("; ")
    drawn = {}
    for tr in fig.data:
        for y, x in zip(tr.y, tr.x):
            drawn[y] = (float(x), tr.marker.color)
    ok = len(drawn) == len(listed) and info["n_kept"] == r.n_kept
    for part in listed:
        col, val = part.rsplit(" (", 1)
        x, colour = drawn.get(D.feature_label(col), (np.nan, None))
        ok &= close(x, float(val.rstrip(")"))) and (colour == F.ORANGE) == col.startswith(("fsbi_", "state_"))
    kept_fsbi = [] if r.FSBI_columns_kept == "none" else r.FSBI_columns_kept.split("; ")
    ok &= info["fsbi_kept"] == kept_fsbi
    check(f"key factors  {r.date:<6} {r.target:<18}", ok, f"{len(listed)} bars, {r.n_kept} kept")
check("key factors  CPI target shows a note, not bars", D.key_factors("CPI MoM", "day5") == (None, None))
labels = [D.feature_label(c) for c in ["rsafs_mom_l0", "pcepilfe_yoy_l2", "fsbi_implied_mom_sa", "umcsent_chg1_l1"]]
check("key factors  column names are readable",
      labels == ["Retail sales, monthly change, same month", "Core PCE price index, yearly change, 2 months earlier",
                 "FSBI implied price index, monthly change, seasonally adjusted",
                 "Consumer sentiment, 1-month change, 1 month earlier"], str(labels))

# ---- partial correlations: every point and interval equals table 07
t7 = D.table("07_partial_correlations")
for value, _ in D.partial_options():
    target, date = value.split("|")
    src = t7[(t7.target == target) & (t7.date == date)]
    fig = F.partial_correlation(D.partial_correlations(target, date), target, date)
    n, ok = 0, True
    for tr in fig.data:
        m = tr.meta                                       # the table-07 measure the trace was drawn from
        s = src[src.FSBI == m].set_index("controls").reindex(["none", "AR", "AR + public"]).dropna(subset=["r"])
        ok &= np.allclose(tr.y, s.r) and np.allclose(np.asarray(tr.y) + np.asarray(tr.error_y.array), s.hi90) \
            and np.allclose(np.asarray(tr.y) - np.asarray(tr.error_y.arrayminus), s.lo90)
        n += len(s)
    check(f"partial corr {date:<6} {target:<18}", ok and n == len(src), f"{n} points")

# ---- scenario chart: every marker equals p5_04, and no scenario row is dropped
t4 = D.table("p5_04_scenarios")
for group, scenarios in D.SCENARIO_GROUPS.items():
    for metric in D.SCENARIO_METRICS:
        fig = F.scenario_chart(group, metric)
        frame = D.scenario_frame(scenarios, metric).set_index("label")
        ok, n = True, 0
        for tr in fig.data:
            if tr.mode != "markers":
                continue
            if tr.name.startswith("Base case"):
                col = "base"
            else:
                col = next(s for s in scenarios if D.SCENARIO_LABELS[s] == tr.name)
            for y, x in zip(tr.y, tr.x):
                ok &= close(x, frame.loc[y, col])
                n += 1
        want = len(t4[t4.scenario.isin(scenarios + ["base"])])
        check(f"scenarios    {group:<22} {metric:<17}", ok and n == want, f"{n} markers, {want} rows in p5_04")
grouped = [s for g in D.SCENARIO_GROUPS.values() for s in g]
check("scenarios    every p5_04 scenario is in a group",
      sorted(grouped + ["base"]) == sorted(t4.scenario.unique()), f"{len(grouped)} + base")

# ---- no oracle: the scenario chart has no lambda = 0 point and the text calls it an upper bound
check("no oracle    scenario chart uses only lambda 0.5 and 1.5", not any("lambda 0)" in s for s in grouped))
text = " ".join([S.answer()] + [p for tab in ["summary", "forecasts", "fsbi", "trading"] for p in S.takeaway(tab)[1]]
                + [x for _, _, intro, bullets in S.insights() for x in [intro] + bullets])
check("no oracle    perfect forecast is labelled an upper bound in the text",
      "upper bound" in text and "perfect" in text)

# ---- numbers quoted in the text, recomputed here straight from the tables (not through takeaway_numbers)
n = D.takeaway_numbers()
p01 = pd.read_csv(ROOT / "reports/tables/p5_01_comparison.csv")
sc = p01[p01.scored]
h0 = pd.read_csv(ROOT / "reports/tables/00_headline.csv")
p03 = pd.read_csv(ROOT / "reports/tables/p5_03_skill_dial.csv")
p02 = pd.read_csv(ROOT / "reports/tables/p5_02_monte_carlo.csv")
p07 = pd.read_csv(ROOT / "reports/tables/p3_07_reference_models.csv")


def dial(strategy, case, arm, lam):
    d = p03[(p03.strategy == strategy) & (p03.case == case) & (p03.arm == arm) & (p03["lambda"] == lam)]
    return float(d.return_pct.iloc[0])


def ref(target, model):
    return float(p07[(p07.date == "day19") & (p07.target == target) & (p07.model == model)].RMSE_holdout.iloc[0])


S1, S3 = "S1 core PCE contracts vs Kalshi", "S3 sector tilt"
expected = {
    "rows_scored": len(sc), "rows_pass_brief": int(sc.brief_verdict.str.startswith("pass").sum()),
    "rows_both": int(((sc.cum_return_pct > 0) & (sc.cum_return_pct > sc.benchmark_cum_return_pct)).sum()),
    "min_holm_p": sc.p_excess_holm.min(),
    "fsbi_helped": int((h0["AR+public+FSBI"] < h0["AR+public"]).sum()), "fsbi_cases": len(h0),
    "significant_worse": int((h0["DM p (AR+public+FSBI vs best non-FSBI)"] < 0.10).sum()),
    "tilt_fsbi": dial(S3, "XLY-XLP", "FSBI", 1), "tilt_fsbi_perfect": dial(S3, "XLY-XLP", "FSBI", 0),
    "tilt_fsbi_double": dial(S3, "XLY-XLP", "FSBI", 2),
    "d5_main_base": dial(S1, "day5", "main", 1), "d5_main_opt": dial(S1, "day5", "main", 0.5),
    "d5_main_pes": dial(S1, "day5", "main", 1.5), "d5_fsbi_base": dial(S1, "day5", "FSBI", 1),
    "d5_fsbi_opt": dial(S1, "day5", "FSBI", 0.5), "d19_main_base": dial(S1, "day19", "main", 1),
    "d19_main_opt": dial(S1, "day19", "main", 0.5), "d19_perfect": dial(S1, "day19", "main", 0),
    "spending_lasso_rmse": ref("PCE spending MoM", "Lasso | AR+public | exclude"),
    "spending_mean_rmse": ref("PCE spending MoM", "mean | - | exclude"),
    "pcepi_lasso_rmse": ref("PCEPI MoM", "Lasso | AR+public | exclude"),
    "pcepi_mean_rmse": ref("PCEPI MoM", "mean | - | exclude"),
    "mc_main_ploss_lo": 100 * p02[(p02.arm == "main") & (p02.simulation == "PCE forecast uncertainty")].p_loss.min(),
    "mc_main_ploss_hi": 100 * p02[(p02.arm == "main") & (p02.simulation == "PCE forecast uncertainty")].p_loss.max(),
    "lasso_cases": len(t9), "lasso_cases_with_fsbi": int((t9.FSBI_columns_kept != "none").sum()),
    "partial_n": int((t7.controls == "AR + public").sum()),
    "partial_max_abs": t7[t7.controls == "AR + public"].r.abs().max(),
}
# added Nov 23 (review fixes): Kalshi's relative error, the day-5 FSBI contracts, the discretionary tilt's adjusted p
# and the services test, each recomputed here from its own table
k4 = pd.read_csv(ROOT / "reports/tables/p4_02_summary.csv")
k4 = k4[(k4.market == "kalshi") & (k4.date == "day19") & (k4.arm == "main")].iloc[0]
pb1 = pd.read_csv(ROOT / "reports/tables/pb_01_services.csv")
pb1 = pb1[(pb1.date == "day19") & (pb1.pandemic == "exclude") & (pb1.window == "Jul 2023+")].iloc[0]


def p01row(family, case, arm):
    return sc[(sc.family == family) & (sc.row == case) & (sc.arm == arm)].iloc[0]


expected.update({
    "kalshi_less_pct": 100 * (1 - k4.market_rmse / k4.arm_rmse),
    "d5_fsbi_p": p01row(S1, "day5", "FSBI").p_excess,
    "tilt_xly_holm_p": p01row("S3 sector tilt (monthly)", "XLY-XLP", "FSBI").p_excess_holm,
    "services_base_rmse": pb1.RMSE_base, "services_fsbi_rmse": pb1.RMSE_fsbi,
})
bad = [k for k, v in expected.items() if not close(n[k], v, 1e-6)]
check("text numbers match their tables", not bad, f"{len(expected)} numbers" + (f", wrong: {bad}" if bad else ""))
# the same findings as the reports state them (phase5_report.md, CLAUDE.md 6e), so text and reports can't disagree
check("text agrees with the Phase 5 report's headline counts",
      (n["rows_pass_brief"], n["rows_scored"], n["rows_both"], round(n["min_holm_p"], 2)) == (0, 20, 9, 0.70)
      and (n["fsbi_helped"], n["fsbi_cases"], n["significant_worse"]) == (0, 8, 2))
check("no unfilled or NaN number in the text", not re.search(r"\bnan\b|\{|\}", text))

# ---- written for Fiserv: grouping by the two windows Fiserv asked for, plain words, ForecastEx explained
pc = D.plain_comparison()
want_sets = {("S1 core PCE contracts vs Kalshi", "day5"): D.SETS[0], ("S1 core PCE contracts vs Kalshi", "day19"): D.SETS[1]}
ok = len(pc) == len(sc) and pc.set.isin(D.SETS).all()
ok &= all(D.strategy_set(f, r) == v for (f, r), v in want_sets.items())
ok &= (pc[pc.family.str.startswith(("S4C", "S5"))].set == D.SETS[0]).all()
ok &= (pc[pc.family.str.startswith("S3")].set == D.SETS[1]).all()
check("windows      every scored row sits in the right window (before / after CPI / other)", bool(ok),
      ", ".join(f"{(pc.set == st).sum()} {st.split(':')[0].lower()}" for st in D.SETS))
fig = F.strategy_returns()
drawn = {}
for tr in fig.data:
    if tr.mode == "markers" and tr.name.startswith("Strategy"):
        drawn.update(dict(zip(tr.y, tr.x)))
shown = pc[~pc.duplicate]
lab = shown.strategy.str.replace("Core PCE contracts on Kalshi, ", "Core PCE contracts, ", regex=False) + ", " + shown.arm_plain
ok = len(drawn) == len(shown) and all(close(drawn[l], v, 1e-9) for l, v in zip(lab, shown.cum_return_pct))
check("windows      summary chart returns equal p5_01 (duplicate rows left out)", ok,
      f"{len(drawn)} of {len(pc)} rows drawn")
from dashboard import app as A                              # noqa: E402
pieces = [v if isinstance(v, str) else " ".join(v) for v in A.TEXT.values()]
visible = " ".join([text] + pieces + [" ".join(t) for t in A.tile_specs()]
                   + [label for _, label in A.dial_options()])
jargon = [w for w in ["Holm", "λ", "Lasso", "Diebold", "table p", "table 0", "brief's standard", "AR+public", "MoM",
                      "S1 ", "S3 ", "day19"]
          if w in visible]
check("plain words  no statistics jargon or table names in the text", not jargon, ", ".join(jargon))
check("plain words  ForecastEx is explained", "ForecastEx" in visible and "Kalshi" in visible)
check("plain words  every section with data has a source note",
      all(k in A.SOURCES for k in A.TEXT if not k.startswith(("tr_table_how", "tr_scen_table", "footer", "ins_"))))

# ---- static export: same panels with and without the FSBI data file
try:
    from dashboard import export as X
    doc, nfig = X.build(with_data=False)
    ids = set(re.findall(r"data-fig='(f\d+)'", doc))
    check("export       builds without data/, every chart placed once", len(ids) == nfig, f"{nfig} charts")
    check("export       has all five tabs", all(f"id='tab-{v}'" in doc for v in
                                                ["summary", "forecasts", "fsbi", "trading", "insights"]))
    check("export       --without-data has no FSBI series", "fsbi_sales" not in doc and "FSBI sales and" not in doc)
    choices = re.findall(r"data-for='x-eq-choice' data-value='([^']+)'", doc)
    check("export       every equity and drawdown choice is in it", len(choices) == len(F.EQUITY_CHOICES),
          f"{len(choices)} of {len(F.EQUITY_CHOICES)}")
    caps = sum(doc.count(S.to_html(c)[:60]) > 0 for c in F.EQUITY_CAPTIONS.values())
    check("export       has the captions", caps == len(F.EQUITY_CAPTIONS) and "below its own highest point" in doc)
except ImportError as e:                                   # dash not installed
    print(f"SKIP  export checks ({e})")

print(f"\n{sum(results)} of {len(results)} pass")
sys.exit(0 if all(results) else 1)
