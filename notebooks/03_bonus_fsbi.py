# ---
# jupyter:
#   jupytext:
#     formats: ipynb,py:percent
#     text_representation:
#       extension: .py
#       format_name: percent
#   kernelspec:
#     display_name: Python 3
#     language: python
#     name: python3
# ---

# %% [markdown]
# # Bonus phase: five more ways FSBI might lead something
#
# Fiserv capstone, Georgia Tech QCF. Oct 13, 2026. **This is a suggestion, not one of the 7 phases in Fiserv's outline.**
#
# Phases 2 and 3 found that national FSBI adds nothing to monthly PCE or CPI forecasts once the data public on the
# forecast date is in the model. This notebook tests five angles those phases did not cover. The test design and the
# pass criteria below were written down **before any of the tests were run** (CLAUDE.md, section 5: fix the rules
# first, then report failures as findings).
#
# Run it after `python run_all.py`, with the data folder in place and the regional CPI pull
# (`python src/acquire_bonus.py`, which writes `data/fred_raw/<date>_bonus/`). Edit this `.py` file and regenerate the
# notebook with `jupytext --to ipynb notebooks/03_bonus_fsbi.py`. Tables go to `reports/tables/pb_*.csv`, figures to
# `reports/figures/pb_*.png`. Shared code is in `src/bonus_helpers.py`.
#
# ## The five tests (fixed before running)
#
# Common rules: first-release targets; every feature only as known on the forecast date; ridge regression (or
# logistic regression for events) with imputer, scaler and penalty fitted on training rows only, inside each
# walk-forward fold; one-row gap; pandemic rows (Mar 2020 to Jun 2022) dropped from training. Test window Jul 2023
# onward (as in Phases 2 and 3). The "base" model never contains FSBI; the "FSBI" model is the base model plus FSBI
# columns. Each test has **one primary comparison**; everything else is a robustness check.
#
# | # | Question | Target and date | Base model | FSBI columns added | Primary statistic |
# |---|---|---|---|---|---|
# | 1 | Do FSBI services sectors predict PCE services, which retail sales doesn't cover? | PCE services MoM, first release, **day 19** | own lags 1 to 3 (real time) + CPI, core CPI, retail sales for month t | MoM SA sales for food services (72), other services (81), arts and recreation (71), health care (62) | RMSE, DM test |
# | 2 | Does FSBI predict where Kalshi is wrong? | core PCE surprise = first print (one decimal) minus Kalshi-implied mean, **day 19** | (none: an efficient market's surprise is unpredictable) | FSBI sales MoM SA, month t | correlation, permutation p-value |
# | 3 | Does regional FSBI lead regional CPI (4x the observations)? | change in YoY of Census-region CPI (NSA), 4 regions pooled, **day 5** | own lags 1 to 3 + region fixed effects | regional FSBI sales and transactions, change in YoY (NSA), month t | RMSE (averaged across regions per month), DM test over months |
# | 4 | Does FSBI help call direction or big months? | 3 PCE targets x 2 dates x 2 events (acceleration: above last month's published value; big month: above the pre-test 75th percentile) | logistic regression on own lags + public data | FSBI core (sales MoM SA, transactions MoM SA, sales YoY NSA) | Brier score averaged over the 12 series per month, DM test over months |
# | 5 | Does FSBI lead retail sales (which then predicts PCE)? | retail sales MoM, advance (first) release, **day 5** | own lags 1 to 3 (real time) + CPI and core CPI as known on day 5 | FSBI core | RMSE, DM test |
#
# **Pass criteria (all must hold for a test to count as "FSBI leads"):**
# 1. On the primary comparison the FSBI model has lower loss (test 2: the correlation is the primary statistic).
# 2. The primary p-value is below 0.10 **after a Holm adjustment across the five tests.**
# 3. The FSBI model still has lower loss on the hold-out alone (Jul 2024 onward). Test 2: an out-of-sample ridge
#    forecast of the surprise from FSBI beats "surprise = 0".
# 4. It survives the other pandemic treatment (training with a pandemic dummy instead of dropping the rows).
#    Test 2: the correlation has the same sign on day 5.
#
# Robustness checks reported but not used for pass/fail: day 5 for test 1, national FSBI core instead of services
# (test 1), FSBI transactions and an out-of-sample model (test 2), each of the 12 series separately (test 4),
# FSBI retail sector (test 5).
#
# **Known biases.** FSBI history was restated in Dec 2025, so the backtests use cleaner FSBI data than a live
# forecaster had; this favors FSBI. Test 1's sector choice comes from Phase 2's table 11, which looked at the full
# sample (descriptively, on YoY), which also favors FSBI. State FSBI series are equal-weighted inside each region
# (no sales weights are available).

# %%
import sys
import warnings
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path.cwd().parent if Path.cwd().name == "notebooks" else Path.cwd()
sys.path.insert(0, str(ROOT / "src"))
from preprocess import load_table  # noqa: E402
import bonus_helpers as B  # noqa: E402
from modeling import PUBLIC, FSBI_CORE_SA, ar_cols  # noqa: E402
from market_data import load_kalshi, implied_mean  # noqa: E402

warnings.filterwarnings("ignore")
pd.set_option("display.precision", 3, "display.width", 160)
TEST_START, HOLDOUT_START = "2023-07-01", "2024-07-01"
TABLES, FIGS = ROOT / "reports" / "tables", ROOT / "reports" / "figures"
TABLES.mkdir(parents=True, exist_ok=True); FIGS.mkdir(parents=True, exist_ok=True)

d19 = load_table("pce", ROOT).sort_index()
d5 = load_table("cpi", ROOT).sort_index()
d5 = d5.join(d19[[c for c in d19.columns if c.startswith("y_pce")]])   # same join as Phases 2 and 3
grid = d19.index
print(f"{len(grid)} target months, {grid.min():%b %Y} to {grid.max():%b %Y}")

PRIMARY = {}       # test -> dict(p=..., pass_1=..., pass_3=..., pass_4=...)


def run_pair(df, target, base_feats, fsbi_feats, start=TEST_START, **kw):
    """Base and FSBI walk-forward forecasts on the same months."""
    b = B.walk_forward(df, target, base_feats, start, **kw)
    f = B.walk_forward(df, target, base_feats + fsbi_feats, start, **kw)
    return b, f


def holdout(x):
    return x[x.t >= pd.Timestamp(HOLDOUT_START)]


# %% [markdown]
# ## Test 1: FSBI services sectors and PCE services
#
# Retail sales, the public series that absorbed FSBI's signal on day 19, mostly measures goods. Services are about
# two-thirds of PCE and have no comparable monthly public read before the PCE release. If FSBI has information the
# public data lacks, this is the most likely place.

# %%
SERV = ["sec_72_sales_mom_sa", "sec_81_sales_mom_sa", "sec_71_sales_mom_sa", "sec_62_sales_mom_sa"]


def services_table(tab):
    df = tab.copy()
    df["y_pces_mom_first"], when = B.first_mom("PCES", df.index)
    for k in (1, 2, 3):
        df[f"pces_rt_l{k}"] = B.realtime_mom("PCES", df.index, df["origin_date"], k)
    # timing check: the first release of month t is after the forecast date; lag 1 is known on it
    ok = (when.dropna() > df.loc[when.dropna().index, "origin_date"]).all()
    assert ok, "PCE services for month t would be known on the forecast date"
    return df


s19, s5 = services_table(d19), services_table(d5)
own = ["pces_rt_l1", "pces_rt_l2", "pces_rt_l3"]
print("PCE services first-release MoM:", s19["y_pces_mom_first"].describe().round(3).to_dict())
print("share of rows with lag 1 known on day 19:", s19.loc[TEST_START:, "pces_rt_l1"].notna().mean().round(2))

t1 = {}
for date, df in (("day19", s19), ("day5", s5)):
    pub = PUBLIC[date]
    for pandemic in ("exclude", "dummy"):
        b, f = run_pair(df, "y_pces_mom_first", own + pub, SERV, pandemic=pandemic)
        t1[(date, pandemic, "services")] = (b, f)
    b, f = run_pair(df, "y_pces_mom_first", own + pub, FSBI_CORE_SA)
    t1[(date, "exclude", "national core")] = (b, f)

rows = []
for (date, pandemic, block), (b, f) in t1.items():
    for window, fn in (("Jul 2023+", lambda x: x), ("hold-out Jul 2024+", holdout)):
        rows.append({"date": date, "pandemic": pandemic, "FSBI block": block, "window": window,
                     **B.compare(fn(b), fn(f))})
pb1 = pd.DataFrame(rows)
pb1.to_csv(TABLES / "pb_01_services.csv", index=False)
pb1

# %%
r = pb1.set_index(["date", "pandemic", "FSBI block", "window"])
prim = r.loc[("day19", "exclude", "services", "Jul 2023+")]
PRIMARY[1] = dict(test="1 services -> PCE services (day 19)", stat=f"RMSE {prim['RMSE_base']:.3f} -> {prim['RMSE_fsbi']:.3f}",
                  p=prim["dm_p"], pass_1=prim["fsbi_better"],
                  pass_3=r.loc[("day19", "exclude", "services", "hold-out Jul 2024+"), "fsbi_better"],
                  pass_4=r.loc[("day19", "dummy", "services", "Jul 2023+"), "fsbi_better"])
PRIMARY[1]

# %% [markdown]
# ## Test 2: does FSBI predict Kalshi's miss?
#
# Phase 4 showed Kalshi's implied core PCE forecast is about twice as accurate as ours on day 19. A tradeable FSBI
# signal would need to predict the *surprise*: the first print (to one decimal, as Kalshi settles) minus the
# market-implied mean on the trade date. Every month with Kalshi quotes on the trade date is used (24 on day 19,
# 21 on day 5; Phase 4 traded 21 of them because its models start later). That is a first look, not a verdict.
# Test 2 is not in the summary chart because its primary statistic is a correlation, not a loss.

# %%
MK = ROOT / "data" / "market" / "2026-10-08"
surp = {}
for date, tab in (("day19", d19), ("day5", d5)):
    bid, ask, _ = load_kalshi(MK / "kalshi_KXPCECORE_markets.csv", MK / "kalshi_KXPCECORE_quotes.csv", date)
    imp = implied_mean(bid, ask)
    y = tab["y_pcepilfe_mom_first"].round(1).reindex(imp.index)
    s = pd.DataFrame({"implied": imp, "print": y, "surprise": y - imp}).dropna()
    s = s.join(tab[["fsbi_sales_mom_sa", "fsbi_txn_mom_sa", "fsbi_sales_yoy_nsa"]])
    surp[date] = s
    print(f"{date}: {len(s)} releases, {s.index.min():%b %Y} to {s.index.max():%b %Y}; "
          f"surprise mean {s.surprise.mean():+.3f}, sd {s.surprise.std():.3f}")


def perm_corr(x, y, reps=20000, seed=B.SEED):
    m = pd.concat([x, y], axis=1).dropna().to_numpy()
    r0 = np.corrcoef(m[:, 0], m[:, 1])[0, 1]
    rng = np.random.default_rng(seed)
    rs = np.array([np.corrcoef(rng.permutation(m[:, 0]), m[:, 1])[0, 1] for _ in range(reps)])
    return r0, float((np.abs(rs) >= abs(r0)).mean()), len(m)


rows = []
for date, s in surp.items():
    for col in ("fsbi_sales_mom_sa", "fsbi_txn_mom_sa", "fsbi_sales_yoy_nsa"):
        r0, p, n = perm_corr(s[col], s["surprise"])
        rows.append({"date": date, "FSBI column": col, "n": n, "corr": r0, "perm_p": p})
pb2 = pd.DataFrame(rows)

# out-of-sample: ridge forecast of the surprise from FSBI sales MoM vs "surprise = 0" (an efficient market)
oos = []
for date, s in surp.items():
    f = B.walk_forward(s, "surprise", ["fsbi_sales_mom_sa"], s.index[0], min_train=10, pandemic="none")
    if len(f):
        zero = f.assign(pred=0.0)
        oos.append({"date": date, **B.compare(zero, f)})
pb2_oos = pd.DataFrame(oos)
pb2.to_csv(TABLES / "pb_02_kalshi_surprise.csv", index=False)
pb2_oos.to_csv(TABLES / "pb_02b_kalshi_oos.csv", index=False)
display(pb2, pb2_oos)  # noqa: F821

# %%
p = pb2.set_index(["date", "FSBI column"])
prim = p.loc[("day19", "fsbi_sales_mom_sa")]
o = pb2_oos.set_index("date")
PRIMARY[2] = dict(test="2 FSBI -> Kalshi surprise (day 19)", stat=f"corr {prim['corr']:+.2f} (n={int(prim['n'])})",
                  p=prim["perm_p"], pass_1=True,
                  pass_3=bool(o.loc["day19", "fsbi_better"]) if "day19" in o.index else False,
                  pass_4=bool(np.sign(p.loc[("day5", "fsbi_sales_mom_sa"), "corr"]) == np.sign(prim["corr"])))
PRIMARY[2]

# %% [markdown]
# ## Test 3: regional FSBI and regional CPI, pooled
#
# The binding constraint so far has been sample size (about 36 test months). BLS publishes CPI for the four Census
# regions (not seasonally adjusted only, and never revised), in the same release as national CPI. Pooling the four
# regions gives four observations per month. Both sides are measured as the **change in year-over-year growth**,
# which removes seasonality from NSA data and is stationary (YoY itself is not, Phase 2). On day 5, regional CPI for
# month t is not out yet; month t-1 is.

# %%
REGION = {"Northeast": "CT ME MA NH RI VT NJ NY PA", "Midwest": "IL IN MI OH WI IA KS MN MO NE ND SD",
          "South": "DE FL GA MD NC SC VA WV AL KY MS TN AR LA OK TX",
          "West": "AZ CO ID MT NV NM UT WY AK CA HI OR WA"}
STATE_REGION = {s: r for r, ss in REGION.items() for s in ss.split()}
CPI_ID = {"Northeast": "CUUR0100SA0", "Midwest": "CUUR0200SA0", "South": "CUUR0300SA0", "West": "CUUR0400SA0"}

bonus_dir = sorted((ROOT / "data" / "fred_raw").glob("*_bonus"))
assert bonus_dir, "run `python src/acquire_bonus.py` first (regional CPI)"
bonus_dir = bonus_dir[-1]
print("regional CPI from", bonus_dir.name)

panel = pd.read_parquet(ROOT / "data" / "interim" / "fsbi_panel.parquet")
st = panel[(panel.geo_type == "state") & (panel.level == "total") & (~panel.is_duplicate_series)].copy()
st["region"] = st["geo_code"].map(STATE_REGION)
assert st["region"].notna().all(), set(st.loc[st.region.isna(), "geo_code"])
print(st.groupby("region")["geo_code"].nunique().to_dict(), "states per region")

fs = st.groupby(["region", "date"])[["fsbi_sales_yoy_nsa", "fsbi_txn_yoy_nsa"]].mean().reset_index()
reg_rows = []
for region, sid in CPI_ID.items():
    c = pd.read_csv(bonus_dir / f"{sid}.csv", parse_dates=["date"]).set_index("date")["value"]
    c = c.reindex(pd.date_range("2018-01-01", c.index.max(), freq="MS"))     # never forward-filled (Oct 2025 stays blank)
    yoy = (c / c.shift(12) - 1) * 100
    dy = yoy.diff()
    f = fs[fs.region == region].set_index("date").reindex(grid)
    df = pd.DataFrame(index=grid)
    df["region"] = region
    df["y"] = dy.reindex(grid)
    for k in (1, 2, 3):
        df[f"own_l{k}"] = dy.shift(k).reindex(grid)
    df["fsbi_sales_dyoy"] = f["fsbi_sales_yoy_nsa"].diff()
    df["fsbi_txn_dyoy"] = f["fsbi_txn_yoy_nsa"].diff()
    reg_rows.append(df)
rp = pd.concat(reg_rows).sort_index()

# timing check: regional CPI for t-1 comes out with national CPI for t-1; it must be public by day 5 of month t+1
cal = pd.read_csv(ROOT / "data" / "interim" / "release_calendar.csv", parse_dates=["ref_period", "available_date"])
cpi_cal = cal[cal.series_id == "CPIAUCSL"].set_index("ref_period")["available_date"]
orig = d5["origin_date"]
lag1_known = [(cpi_cal.get(t - pd.DateOffset(months=1), pd.NaT) <= o) for t, o in orig.items()
              if pd.notna(cpi_cal.get(t - pd.DateOffset(months=1), pd.NaT))]
assert all(lag1_known), "regional CPI lag 1 not public on day 5 for some month"
t_unknown = [(cpi_cal.get(t, pd.NaT) > o) for t, o in orig.items() if pd.notna(cpi_cal.get(t, pd.NaT))]
assert all(t_unknown), "regional CPI for month t already public on day 5"
print("timing checks passed; rows:", len(rp), "| months with a target:", rp.dropna(subset=["y"]).index.nunique())

OWN = ["own_l1", "own_l2", "own_l3"]
FS_REG = ["fsbi_sales_dyoy", "fsbi_txn_dyoy"]
t3 = {}
for pandemic in ("exclude", "dummy"):
    t3[pandemic] = run_pair(rp, "y", OWN, FS_REG, group="region", fixed_effects=True, pandemic=pandemic)
rows = []
for pandemic, (b, f) in t3.items():
    for window, fn in (("Jul 2023+", lambda x: x), ("hold-out Jul 2024+", holdout)):
        rows.append({"pandemic": pandemic, "window": window, **B.compare(fn(b), fn(f))})
# each region on its own (descriptive)
b, f = t3["exclude"]
for region in CPI_ID:
    rows.append({"pandemic": "exclude", "window": f"Jul 2023+, {region} only",
                 **B.compare(b[b.region == region], f[f.region == region])})
pb3 = pd.DataFrame(rows)
pb3.to_csv(TABLES / "pb_03_regional_cpi.csv", index=False)
pb3

# %%
r = pb3.set_index(["pandemic", "window"])
prim = r.loc[("exclude", "Jul 2023+")]
PRIMARY[3] = dict(test="3 regional FSBI -> regional CPI (day 5, pooled)",
                  stat=f"RMSE {prim['RMSE_base']:.3f} -> {prim['RMSE_fsbi']:.3f}", p=prim["dm_p"],
                  pass_1=prim["fsbi_better"], pass_3=r.loc[("exclude", "hold-out Jul 2024+"), "fsbi_better"],
                  pass_4=r.loc[("dummy", "Jul 2023+"), "fsbi_better"])
PRIMARY[3]

# %% [markdown]
# ## Test 4: direction and big months
#
# RMSE averages over every month. A trade on a threshold contract only needs the right side. Two events per target:
# **acceleration** (the print is above last month's value as published on the forecast date) and **big month** (the
# print is above the 75th percentile of the pre-test, non-pandemic months, a threshold fixed before the test window).
# Scored by the Brier score (mean squared error of the probability; lower is better).

# %%
BASES = {"pce": "PCE spending", "pcepi": "PCEPI", "pcepilfe": "Core PCEPI"}
pre = (grid < pd.Timestamp(TEST_START)) & ~B.in_pandemic(grid)
ev_b, ev_f = {}, {}
for date, tab in (("day19", d19), ("day5", d5)):
    for base in BASES:
        y = tab[f"y_{base}_mom_first"]
        lag1 = tab[f"{base}_mom_l1"]
        q75 = y[pre].quantile(0.75)
        events = {"acceleration": (y > lag1).where(y.notna() & lag1.notna()),
                  "big month": (y > q75).where(y.notna())}
        feats = ar_cols(base) + [c for c in PUBLIC[date] if c not in ar_cols(base)]
        for ev, lab in events.items():
            df = tab.assign(_e=lab.astype(float))
            for pandemic in ("exclude", "dummy"):
                b, f = run_pair(df, "_e", feats, FSBI_CORE_SA, kind="logit", pandemic=pandemic)
                key = f"{date}|{BASES[base]}|{ev}"
                ev_b.setdefault(pandemic, []).append(b.assign(series=key))
                ev_f.setdefault(pandemic, []).append(f.assign(series=key))

rows = []
for pandemic in ("exclude", "dummy"):
    B_, F_ = pd.concat(ev_b[pandemic]), pd.concat(ev_f[pandemic])
    for window, fn in (("Jul 2023+", lambda x: x), ("hold-out Jul 2024+", holdout)):
        rows.append({"series": "ALL 12 pooled", "pandemic": pandemic, "window": window,
                     **B.compare(fn(B_), fn(F_), loss="brier")})
    if pandemic == "exclude":
        for key in B_.series.unique():
            bb, ff = B_[B_.series == key], F_[F_.series == key]
            hit_b = ((bb.pred > 0.5) == (bb.y > 0.5)).mean()
            hit_f = ((ff.pred > 0.5) == (ff.y > 0.5)).mean()
            rows.append({"series": key, "pandemic": pandemic, "window": "Jul 2023+",
                         **B.compare(bb.drop(columns="series"), ff.drop(columns="series"), loss="brier"),
                         "hit_rate_base": hit_b, "hit_rate_fsbi": hit_f})
pb4 = pd.DataFrame(rows)
pb4.to_csv(TABLES / "pb_04_direction.csv", index=False)
pb4

# %%
r = pb4.set_index(["series", "pandemic", "window"])
prim = r.loc[("ALL 12 pooled", "exclude", "Jul 2023+")]
PRIMARY[4] = dict(test="4 direction / big months (12 series pooled)",
                  stat=f"Brier {prim['Brier_base']:.3f} -> {prim['Brier_fsbi']:.3f}", p=prim["dm_p"],
                  pass_1=prim["fsbi_better"], pass_3=r.loc[("ALL 12 pooled", "exclude", "hold-out Jul 2024+"), "fsbi_better"],
                  pass_4=r.loc[("ALL 12 pooled", "dummy", "Jul 2023+"), "fsbi_better"])
PRIMARY[4]

# %% [markdown]
# ## Test 5: FSBI as an early read on retail sales
#
# FSBI for month t is out on the 1st of month t+1; the advance retail sales report comes out around the 15th. If
# FSBI predicts that report on day 5, it is a leading indicator one step removed: it leads the series that, by day 19,
# carries the information about PCE spending (Phase 2: retail sales correlates 0.88 with PCE spending).

# %%
r5 = d5.copy()
r5["y_rsafs_mom_first"], when = B.first_mom("RSAFS", r5.index)
assert (when.dropna() > r5.loc[when.dropna().index, "origin_date"]).all(), "retail sales for t known on day 5"
for k in (1, 2, 3):
    r5[f"rsafs_rt_l{k}"] = B.realtime_mom("RSAFS", r5.index, r5["origin_date"], k)
assert np.allclose(r5["rsafs_rt_l1"].dropna(), r5.loc[r5["rsafs_rt_l1"].notna(), "rsafs_mom_l1"], atol=1e-6, equal_nan=True), \
    "real-time lag 1 should match the Phase 1 column"
base5 = ["rsafs_rt_l1", "rsafs_rt_l2", "rsafs_rt_l3", "cpiaucsl_mom_l1", "cpilfesl_mom_l1"]
t5 = {}
for pandemic in ("exclude", "dummy"):
    t5[(pandemic, "core")] = run_pair(r5, "y_rsafs_mom_first", base5, FSBI_CORE_SA, pandemic=pandemic)
t5[("exclude", "retail sector")] = run_pair(r5, "y_rsafs_mom_first", base5, ["sec_44_45_sales_mom_sa"])
rows = []
for (pandemic, block), (b, f) in t5.items():
    for window, fn in (("Jul 2023+", lambda x: x), ("hold-out Jul 2024+", holdout)):
        rows.append({"pandemic": pandemic, "FSBI block": block, "window": window, **B.compare(fn(b), fn(f))})
pb5 = pd.DataFrame(rows)
pb5.to_csv(TABLES / "pb_05_retail_sales.csv", index=False)
pb5

# %%
r = pb5.set_index(["pandemic", "FSBI block", "window"])
prim = r.loc[("exclude", "core", "Jul 2023+")]
PRIMARY[5] = dict(test="5 FSBI -> advance retail sales (day 5)",
                  stat=f"RMSE {prim['RMSE_base']:.3f} -> {prim['RMSE_fsbi']:.3f}", p=prim["dm_p"],
                  pass_1=prim["fsbi_better"], pass_3=r.loc[("exclude", "core", "hold-out Jul 2024+"), "fsbi_better"],
                  pass_4=r.loc[("dummy", "core", "Jul 2023+"), "fsbi_better"])
PRIMARY[5]

# %% [markdown]
# ## Verdict: the five primary comparisons, with the Holm adjustment

# %%
pb0 = pd.DataFrame.from_dict(PRIMARY, orient="index")
pb0["p_holm"] = B.holm(pb0["p"].to_numpy())
pb0["pass_2"] = pb0["p_holm"] < 0.10
pb0["PASSES"] = pb0[["pass_1", "pass_2", "pass_3", "pass_4"]].all(axis=1)
pb0 = pb0[["test", "stat", "p", "p_holm", "pass_1", "pass_2", "pass_3", "pass_4", "PASSES"]]
pb0.to_csv(TABLES / "pb_00_verdict.csv", index=False)
pb0

# %%
fig, ax = plt.subplots(figsize=(8, 3.6))
plot = pd.DataFrame({
    "1 services → PCE services": pb1.query("date=='day19' & pandemic=='exclude' & `FSBI block`=='services'"
                                           " & window=='Jul 2023+'")["change_pct"].iloc[0],
    "3 regional → regional CPI": pb3.query("pandemic=='exclude' & window=='Jul 2023+'")["change_pct"].iloc[0],
    "4 direction / big months": pb4.query("series=='ALL 12 pooled' & pandemic=='exclude' & window=='Jul 2023+'")["change_pct"].iloc[0],
    "5 FSBI → retail sales": pb5.query("pandemic=='exclude' & `FSBI block`=='core' & window=='Jul 2023+'")["change_pct"].iloc[0],
}, index=["change"]).T["change"]
pvals = [PRIMARY[k]["p"] for k in (1, 3, 4, 5)]
colors = ["#2a7f62" if v < 0 else "#b5523b" for v in plot]
ax.barh(plot.index, plot.values, color=colors)
for i, (v, pv) in enumerate(zip(plot.values, pvals)):
    ax.text(v + (0.3 if v >= 0 else -0.3), i, f"p = {pv:.2f}", va="center", ha="left" if v >= 0 else "right",
            fontsize=9, color="#333")
ax.set_xlim(min(plot.min(), 0) - 3, max(plot.max(), 0) + 3)
ax.axvline(0, color="#444", lw=0.8)
ax.invert_yaxis()
ax.set_xlabel("change in loss from adding FSBI, % (negative = FSBI helps)")
ax.set_title("Adding FSBI to the base model, Jul 2023 onward (DM p-values, before Holm)", fontsize=11, loc="left")
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
fig.tight_layout()
fig.savefig(FIGS / "pb_01_summary.png", dpi=150)

# %% [markdown]
# ## Leakage checks
#
# The same scramble test as Phase 3: scramble every label from month t-1 onward (and every later feature row); the
# forecast for month t must not change. The last row runs the model with no gap, a deliberate leak, to show the
# check catches one.

# %%
checks = []
t_chk = pd.Timestamp("2025-03-01")
checks.append(("test 1 services ridge", *B.scramble_check(s19, "y_pces_mom_first", own + PUBLIC["day19"] + SERV, t_chk)))
checks.append(("test 3 regional panel", *B.scramble_check(rp, "y", OWN + FS_REG, t_chk, group="region",
                                                         fixed_effects=True)))
df4 = d19.assign(_e=(d19["y_pce_mom_first"] > d19["pce_mom_l1"]).astype(float).where(d19["y_pce_mom_first"].notna()))
checks.append(("test 4 logistic", *B.scramble_check(df4, "_e", ar_cols("pce") + PUBLIC["day19"] + FSBI_CORE_SA, t_chk,
                                                   kind="logit")))
checks.append(("test 5 retail ridge", *B.scramble_check(r5, "y_rsafs_mom_first", base5 + FSBI_CORE_SA, t_chk)))
leak_ok, leak_diff = B.scramble_check(s19, "y_pces_mom_first", own + PUBLIC["day19"] + SERV, t_chk, model_gap=0)
checks.append(("deliberate leak (gap 0) is caught", not leak_ok, leak_diff))
pb_checks = pd.DataFrame(checks, columns=["check", "passed", "max_abs_change"])
pb_checks.to_csv(TABLES / "pb_06_checks.csv", index=False)
assert pb_checks["passed"].all(), pb_checks
pb_checks

# %% [markdown]
# ## What this shows
#
# The numbers are in `pb_00_verdict.csv` and the write-up is `reports/bonus_report.md`. In short: **none of the five
# tests passes.** The closest is test 1 (FSBI services sectors and PCE services on day 19), where FSBI lowers the error
# in the main run, the hold-out and the pandemic-dummy variant, but not by enough to be distinguishable from chance in
# 37 months. It is the one lead worth re-checking when Fiserv's longer history arrives.
