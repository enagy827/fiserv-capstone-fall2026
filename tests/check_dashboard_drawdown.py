"""
Dashboard check: each drawdown chart's lowest point (per arm) vs max_drawdown_pct in p5_01, to 0.01 pp.

    python tests/check_dashboard_drawdown.py      # from the repo root; needs pandas, scipy, plotly (not dash)

Exits 1 if any row fails.

'drawn'   = -min(y) of the drawdown trace actually on the chart
'returns' = max drawdown recomputed from the per-period returns (padded zeros included), start 1.0, the same formula
            as trading.max_drawdown; only for the curves rebuilt in data.strategy_curve (S1/S3 come from p4 tables)
p5_01 has no max drawdown for benchmarks, so benchmark lines aren't checked.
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


def expected(fam, row, arm):
    m = p5[(p5.family == fam) & (p5.row == row) & (p5.arm == arm)]
    assert len(m) == 1, (fam, row, arm)
    return float(m.max_drawdown_pct.iloc[0])


def max_dd(r):
    eq = np.concatenate([[1.0], np.cumprod(1 + np.asarray(r, float))])
    return 100 * float(np.max(1 - eq / np.maximum.accumulate(eq)))


def trace(fig, needle):
    tr = [t for t in fig.data if t.name and needle in t.name]
    assert len(tr) == 1, (needle, [t.name for t in fig.data])
    return tr[0]


for choice in F.EQUITY_CHOICES:
    kind, case = choice.split("|")
    fig = F.drawdown_curve(choice)
    if kind in ("S4C", "S5", "TC", "TB"):
        for s in D.strategy_curve(kind, case):
            if s["role"] == "bench":
                continue
            fam, row, arm = s["p5_row"]
            t = trace(fig, s["label"])
            drawn, from_r = -float(np.min(t.y)), max_dd(s["r"])
            exp = expected(fam, row, arm)
            ok = abs(exp - drawn) < TOL and abs(exp - from_r) < TOL
            fails += not ok
            rows.append(("PASS" if ok else "FAIL", fam, row, arm, t.name, exp, drawn, f"{from_r:9.4f}"))
    else:
        fam = {"S1": "S1 core PCE contracts vs Kalshi", "S3": "S3 sector tilt (monthly)"}[kind]
        for arm, needle in [("main", "Without FSBI"), ("FSBI", "With FSBI")]:
            t = trace(fig, needle)
            drawn = -float(np.min(t.y))
            exp = expected(fam, case, arm)
            ok = abs(exp - drawn) < TOL
            fails += not ok
            rows.append(("PASS" if ok else "FAIL", fam, case, arm, t.name, exp, drawn, f"{'-':>9}"))

print(f"{'':4}  {'family':38} {'row':30} {'arm':26} {'trace on chart':48} {'p5_01':>9} {'drawn':>9} {'returns':>9}")
for r in rows:
    print(f"{r[0]:4}  {r[1]:38} {r[2]:30} {r[3]:26} {r[4]:48} {r[5]:9.4f} {r[6]:9.4f} {r[7]}")
print(f"\n{len(rows) - fails} of {len(rows)} pass (tolerance {TOL} pp)")

sys.exit(1 if fails else 0)
