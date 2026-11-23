"""
Dashboard check: every equity curve's final cumulative return vs p5_01 (arms and benchmarks), to 0.01 pp.

    python tests/check_dashboard_equity.py        # from the repo root; needs pandas, scipy, plotly (not dash)

Imports dashboard.data and dashboard.figures without starting the app. 'got' = all periods Phase 5 scores (padded
zero periods included), 'drawn' = last point on the chart. Exits 1 if any row fails.
"""
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from dashboard import data as D, figures as F  # noqa: E402

p5 = D.table("p5_01_comparison")
TOL = 0.01
rows, fails = [], 0


def expected(fam, row, arm, col):
    m = p5[(p5.family == fam) & (p5.row == row) & (p5.arm == arm)]
    assert len(m) == 1, (fam, row, arm)
    return float(m[col].iloc[0])


def record(fam, row, arm, what, exp, got, got_plot):
    global fails
    ok = abs(exp - got) < TOL and abs(exp - got_plot) < TOL
    fails += not ok
    rows.append((("PASS" if ok else "FAIL"), fam, row, arm, what, exp, got, got_plot))


def last_y(fig, name_start):
    tr = [t for t in fig.data if t.name and t.name.startswith(name_start)]
    assert len(tr) == 1, (name_start, [t.name for t in fig.data])
    return float(tr[0].y[-1]) - 100


# rebuilt strategies: returns incl. padded zeros, and the last point actually drawn
for choice in F.EQUITY_CHOICES:
    kind, case = choice.split("|")
    if kind not in ("S4C", "S5", "TC", "TB"):
        continue
    fig = F.equity_curve(choice)
    for s in D.strategy_curve(kind, case):
        fam, row, arm = s["p5_row"]
        exp = expected(fam, row, arm, s["p5_col"])
        got = 100 * (np.prod(1 + s["r"]) - 1)
        names = [t.name for t in fig.data if t.name and s["label"] in t.name]
        got_plot = last_y(fig, names[0])
        what = "benchmark: " + s["label"] if s["role"] == "bench" else s["label"]
        pad = len(s["r"]) - len(s["x"])
        record(fam, row, arm, what + (f" [{pad} padded zero period(s) not drawn]" if pad else ""), exp, got, got_plot)

# existing curves (S1 from p4_01 equity, S3 from p4_07): last point drawn
for case in ["day19", "day5"]:
    fig = F.equity_curve(f"S1|{case}")
    fam = "S1 core PCE contracts vs Kalshi"
    main = last_y(fig, "Without FSBI")
    record(fam, case, "main", "Without FSBI", expected(fam, case, "main", "cum_return_pct"), main, main)
    fs = last_y(fig, "With FSBI")
    record(fam, case, "FSBI", "With FSBI", expected(fam, case, "FSBI", "cum_return_pct"), fs, fs)
    names = [t.name for t in fig.data]
    b = main if "Without FSBI = average-based forecast (the benchmark)" in names else last_y(fig, "Average-based forecast")
    record(fam, case, "main", "benchmark: training-mean arm", expected(fam, case, "main", "benchmark_cum_return_pct"),
           b, b)
for pair in ["XLY-XLP", "XRT-XLP"]:
    fig = F.equity_curve(f"S3|{pair}")
    fam = "S3 sector tilt (monthly)"
    for arm, nm in [("main", "Without FSBI"), ("FSBI", "With FSBI")]:
        g = last_y(fig, nm)
        record(fam, pair, arm, nm, expected(fam, pair, arm, "cum_return_pct"), g, g)
    b = float(fig.layout.shapes[0].y0) - 100
    record(fam, pair, "main", "benchmark: always long (grey line)",
           expected(fam, pair, "main", "benchmark_cum_return_pct"), b, b)

print(f"{'':4}  {'family':38} {'row':30} {'arm':26} {'line':62} {'expected':>9} {'got':>9} {'drawn':>9}")
for r in rows:
    print(f"{r[0]:4}  {r[1]:38} {r[2]:30} {r[3]:26} {r[4]:62} {r[5]:9.4f} {r[6]:9.4f} {r[7]:9.4f}")
print(f"\n{len(rows) - fails} of {len(rows)} pass (tolerance {TOL} pp; 'got' = all periods Phase 5 scores, "
      f"'drawn' = last point on the chart)")

sys.exit(1 if fails else 0)
