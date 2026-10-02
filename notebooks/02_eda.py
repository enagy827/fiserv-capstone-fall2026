# ---
# jupyter:
#   jupytext:
#     text_representation:
#       extension: .py
#       format_name: percent
# ---

# %% [markdown]
# # Phase 2: Exploratory data analysis
#
# **Question this notebook answers:** does the Fiserv Small Business Index (FSBI) tell us anything about PCE and CPI
# that is not already public on the day we would forecast? Everything here feeds the Phase 3 decisions in the handoff
# notes, section 7: which PCE target, which target form, which feature families.
#
# Run top to bottom after `python run_all.py`. Figures go to `reports/figures/`, tables to `reports/tables/`.
#
# Conventions used throughout
# - **Targets are first-release values** (`_first`): what a live forecast is scored against.
# - **Growth rates only.** Levels trend, so level correlations are spurious (handoff rule 5).
# - **Pandemic window** = Mar 2020 to Jun 2022 (the Phase 1 `in_pandemic_window` flag). "Ex-pandemic" drops it.
# - **Correlation intervals** are 90% moving-block bootstrap intervals (block = 6 months), because with roughly 50
#   ex-pandemic months a correlation of 0.25 is not distinguishable from zero.
# - Full-sample statistics here are **description**. Any selection that feeds Phase 3 must be redone inside CV.

# %%
import sys
import warnings
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path.cwd().parent if Path.cwd().name == "notebooks" else Path.cwd()
sys.path.insert(0, str(ROOT / "src"))
from preprocess import load_table, feature_columns, load_dictionary  # noqa: E402
from eda_helpers import (in_pandemic, walk_forward_forecast, rmse, mae, dm_test, block_bootstrap_corr,  # noqa: E402
                         partial_corr, chow_test)

warnings.filterwarnings("ignore")
FIG, TAB = ROOT / "reports" / "figures", ROOT / "reports" / "tables"
FIG.mkdir(parents=True, exist_ok=True); TAB.mkdir(parents=True, exist_ok=True)
pd.set_option("display.width", 200, "display.max_columns", 30, "display.precision", 3)

# chart styling: validated categorical slots 1-3 (blue, orange, aqua) + neutral grey; thin marks, recessive grid
C1, C2, C3, GREY, INK, INK2 = "#2a78d6", "#eb6834", "#1baf7a", "#8a8984", "#0b0b0b", "#52514e"
plt.rcParams.update({"figure.dpi": 110, "savefig.dpi": 150, "font.size": 9.5, "axes.edgecolor": "#c9c8c2",
                     "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2, "axes.grid": True,
                     "grid.color": "#ecebe6", "grid.linewidth": 0.8, "axes.spines.top": False,
                     "axes.spines.right": False, "lines.linewidth": 1.8, "legend.frameon": False,
                     "axes.titlesize": 10.5, "axes.titleweight": "bold", "axes.titlelocation": "left"})


def shade_pandemic(ax):
    ax.axvspan(pd.Timestamp("2020-03-01"), pd.Timestamp("2022-06-01"), color="#f1f0eb", zorder=0, lw=0)


def save(fig, name):
    fig.savefig(FIG / f"{name}.png", bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("saved", f"reports/figures/{name}.png")


# %% [markdown]
# ## 0. Load
# Three views of the data:
# - `nat`: national monthly table (today's revised FSBI and FRED values), used for plots and description.
# - `d19`: PCE table, forecast made on the 19th of the next month (CPI and retail sales for month t are public).
# - `d5`: CPI table, forecast made on the 5th of the next month. Joined with the PCE targets it also gives an
#   **earlier PCE forecast date** (a suggestion, not in Fiserv's outline): on the 5th neither CPI nor retail sales for
#   month t is out, so FSBI's publication lead is at its largest. Every feature in the CPI table is real-time as of day 5,
#   and PCE for month t is not published until about day 29, so pairing them is valid.

# %%
nat = pd.read_csv(ROOT / "data/interim/monthly_national.csv", parse_dates=["date"]).set_index("date")
d19 = load_table("pce")
d5c = load_table("cpi")
pce_targets = [c for c in d19.columns if c.startswith("y_")]
d5 = d5c.join(d19[pce_targets])
print("national:", nat.shape, nat.index.min().date(), "to", nat.index.max().date())
print("day-19 PCE table:", d19.shape, " day-5 CPI table:", d5c.shape)

# first-release targets, both tables, on one frame for description
T = pd.concat([d19[[c for c in pce_targets if c.endswith("_first")]],
               d5c[[c for c in d5c.columns if c.startswith("y_") and c.endswith("_first")]]], axis=1)
LABEL = {"y_pce_mom_first": "PCE spending MoM", "y_pce_yoy_first": "PCE spending YoY",
         "y_pcepi_mom_first": "PCEPI MoM", "y_pcepi_yoy_first": "PCEPI YoY",
         "y_pcepilfe_mom_first": "Core PCEPI MoM", "y_pcepilfe_yoy_first": "Core PCEPI YoY",
         "y_cpiaucsl_mom_first": "CPI MoM", "y_cpiaucsl_yoy_first": "CPI YoY",
         "y_cpilfesl_mom_first": "Core CPI MoM", "y_cpilfesl_yoy_first": "Core CPI YoY"}
FSBI_MAIN = ["fsbi_sales_mom_sa", "fsbi_txn_mom_sa", "fsbi_sales_yoy_sa", "fsbi_txn_yoy_sa",
             "fsbi_sales_mom_nsa", "fsbi_sales_yoy_nsa", "fsbi_txn_yoy_nsa", "fsbi_realsales_mom_sa",
             "fsbi_realsales_yoy_sa"]

# %% [markdown]
# ## 1. Descriptive statistics
# Mean, spread, range and first-order autocorrelation for the main FSBI measures and every candidate target, on the full
# sample and ex-pandemic. AR(1) matters: a target with low autocorrelation is one where "same as last month" is a weak
# benchmark and the training mean is a strong one.

# %%
def describe(frame, mask):
    f = frame[mask]
    out = pd.DataFrame({"n": f.count(), "mean": f.mean(), "std": f.std(), "min": f.min(), "max": f.max(),
                        "ar1": f.apply(lambda s: s.autocorr(1))})
    return out


desc_src = pd.concat([nat[FSBI_MAIN], T], axis=1)
full = describe(desc_src, np.ones(len(desc_src), bool))
expan = describe(desc_src, ~in_pandemic(desc_src.index))
desc = pd.concat({"full sample": full, "ex-pandemic": expan}, axis=1).round(3)
desc.index = [LABEL.get(i, i) for i in desc.index]
desc.to_csv(TAB / "01_descriptive_stats.csv")
desc

# %% [markdown]
# ### Stationarity
# ADF (null: unit root) and KPSS (null: stationary) on index levels versus growth rates, ex-pandemic where possible.
# A series is treated as stationary when ADF rejects (p < 0.05) and KPSS does not (p > 0.05).

# %%
from statsmodels.tsa.stattools import adfuller, kpss

level_cols = {"FSBI sales index (SA)": nat["fsbi_sales_idx_sa"], "FSBI txn index (SA)": nat["fsbi_txn_idx_sa"],
              "PCE spending level": nat["pce"], "PCEPI level": nat["pcepi"], "CPI level": nat["cpiaucsl"]}
growth_cols = {"FSBI sales MoM (SA)": nat["fsbi_sales_mom_sa"], "FSBI txn MoM (SA)": nat["fsbi_txn_mom_sa"],
               "FSBI sales YoY (SA)": nat["fsbi_sales_yoy_sa"], "FSBI sales YoY (NSA)": nat["fsbi_sales_yoy_nsa"],
               "PCE spending MoM": T["y_pce_mom_first"], "PCEPI MoM": T["y_pcepi_mom_first"],
               "Core PCEPI MoM": T["y_pcepilfe_mom_first"], "CPI MoM": T["y_cpiaucsl_mom_first"],
               "PCEPI YoY": T["y_pcepi_yoy_first"], "CPI YoY": T["y_cpiaucsl_yoy_first"]}
rows = []
for kind, group in [("level", level_cols), ("growth", growth_cols)]:
    for name, s in group.items():
        s = s.dropna()
        adf_p = adfuller(s, autolag="AIC")[1]
        kpss_p = kpss(s, regression="c", nlags="auto")[1]
        rows.append({"series": name, "form": kind, "n": len(s), "ADF p": adf_p, "KPSS p": kpss_p,
                     "stationary?": "yes" if (adf_p < 0.05 and kpss_p > 0.05) else
                     ("no" if (adf_p >= 0.05 and kpss_p <= 0.05) else "mixed")})
stat_tab = pd.DataFrame(rows).round(3)
stat_tab.to_csv(TAB / "02_stationarity.csv", index=False)
stat_tab

# %% [markdown]
# ## 2. Trends, seasonality and structural breaks
# ### 2a. Year-over-year: FSBI sales against spending and prices

# %%
fig, axes = plt.subplots(1, 2, figsize=(11, 3.6), sharey=False)
ax = axes[0]; shade_pandemic(ax)
ax.plot(nat.index, nat["fsbi_sales_yoy_sa"], color=C1, label="FSBI sales YoY (SA)")
ax.plot(T.index, T["y_pce_yoy_first"], color=C2, label="PCE spending YoY (first release)")
ax.set_title("Spending: FSBI sales vs PCE spending, YoY %"); ax.legend(loc="upper right"); ax.set_ylim(-25, 35)
ax = axes[1]; shade_pandemic(ax)
ax.plot(T.index, T["y_pcepi_yoy_first"], color=C2, label="PCEPI YoY")
ax.plot(T.index, T["y_cpiaucsl_yoy_first"], color=C3, label="CPI YoY")
ax.plot(nat.index, nat["fsbi_sales_yoy_sa"], color=C1, lw=1.2, alpha=0.8, label="FSBI sales YoY (SA)")
ax.set_title("Prices: FSBI sales vs PCEPI and CPI, YoY %"); ax.legend(loc="upper left"); ax.set_ylim(-5, 15)
for a in axes: a.axhline(0, color=GREY, lw=0.8)
fig.text(0.01, -0.03, "Shaded: pandemic window (Mar 2020 to Jun 2022). Left panel clipped at -25% / +35%.", color=INK2,
         fontsize=8)
save(fig, "01_yoy_overview")

# %% [markdown]
# ### 2b. Month-over-month after the pandemic
# MoM is what monthly prediction-market contracts settle on, and it is where any FSBI edge has to show up.

# %%
post = T.index >= "2022-07-01"
fig, axes = plt.subplots(2, 1, figsize=(11, 5.2), sharex=True)
ax = axes[0]
ax.plot(nat.index[nat.index >= "2022-07-01"], nat.loc["2022-07-01":, "fsbi_sales_mom_sa"], color=C1,
        label="FSBI sales MoM (SA)")
ax.plot(T.index[post], T.loc[post, "y_pce_mom_first"], color=C2, label="PCE spending MoM (first release)")
ax.plot(d19.index[d19.index >= "2022-07-01"], d19.loc["2022-07-01":, "rsafs_mom_l0"], color=GREY, lw=1.2,
        label="Retail sales MoM (public by day 19)")
ax.axhline(0, color=GREY, lw=0.8); ax.legend(loc="upper left", ncol=3); ax.set_title("Spending, MoM %")
ax = axes[1]
ax.plot(nat.index[nat.index >= "2022-07-01"], nat.loc["2022-07-01":, "fsbi_sales_mom_sa"], color=C1,
        label="FSBI sales MoM (SA)")
ax.plot(T.index[post], T.loc[post, "y_pcepi_mom_first"], color=C2, label="PCEPI MoM")
ax.plot(T.index[post], T.loc[post, "y_cpiaucsl_mom_first"], color=C3, label="CPI MoM")
ax.axhline(0, color=GREY, lw=0.8); ax.legend(loc="upper left", ncol=3); ax.set_title("Prices, MoM %")
save(fig, "02_mom_post_pandemic")

# %% [markdown]
# ### 2c. Seasonality
# STL on the log NSA sales index gives the seasonal strength (share of detrended variance that is seasonal). Then two
# checks on the SA series: is any month-of-year pattern left (a one-way ANOVA of SA MoM by calendar month,
# ex-pandemic), and does NSA YoY move with SA YoY (it should, if seasonal adjustment is not inventing the signal)?

# %%
from scipy import stats as sstats
from statsmodels.tsa.seasonal import STL

season_rows = []
for name, col in [("sales", "fsbi_sales_idx_nsa"), ("transactions", "fsbi_txn_idx_nsa")]:
    s = np.log(nat[col].dropna())
    res = STL(s, period=12, robust=True).fit()
    strength = max(0.0, 1 - np.var(res.resid) / np.var(res.resid + res.seasonal))
    peak = res.seasonal.groupby(res.seasonal.index.month).mean()
    season_rows.append({"series": f"FSBI {name} NSA", "seasonal strength (0-1)": round(strength, 2),
                        "highest month": int(peak.idxmax()), "lowest month": int(peak.idxmin()),
                        "peak-to-trough %": round(100 * (peak.max() - peak.min()), 1)})
for name, col in [("sales", "fsbi_sales_mom_sa"), ("transactions", "fsbi_txn_mom_sa")]:
    s = nat[col][~in_pandemic(nat.index)].dropna()
    groups = [g.values for _, g in s.groupby(s.index.month)]
    F, p = sstats.f_oneway(*groups)
    season_rows.append({"series": f"FSBI {name} SA MoM: residual seasonality ANOVA", "F": round(F, 2),
                        "p": round(p, 3)})
r_sa_nsa = nat[["fsbi_sales_yoy_sa", "fsbi_sales_yoy_nsa"]][~in_pandemic(nat.index)].corr().iloc[0, 1]
season_rows.append({"series": "corr(sales YoY SA, sales YoY NSA), ex-pandemic", "value": round(r_sa_nsa, 3)})
season = pd.DataFrame(season_rows)
season.to_csv(TAB / "03_seasonality.csv", index=False)

s = np.log(nat["fsbi_sales_idx_nsa"].dropna()); res = STL(s, period=12, robust=True).fit()
fig, axes = plt.subplots(1, 2, figsize=(11, 3.2))
axes[0].plot(s.index, 100 * res.seasonal, color=C1); axes[0].set_title("FSBI sales NSA: seasonal component (%)")
axes[0].axhline(0, color=GREY, lw=0.8)
m = res.seasonal.groupby(res.seasonal.index.month).mean() * 100
axes[1].bar(m.index, m.values, color=C1, width=0.7); axes[1].axhline(0, color=GREY, lw=0.8)
axes[1].set_xticks(range(1, 13), list("JFMAMJJASOND")); axes[1].set_title("Average seasonal effect by month (%)")
save(fig, "03_seasonality")
season

# %% [markdown]
# ### 2d. Structural breaks
# Two dates from the handoff notes: **Mar 2020** (pandemic) and **Jan 2026** (outlet counts moved to newer census data;
# the Dec 2025 rebuild restated history). The Chow test asks whether the relationship between FSBI sales growth and each
# target changes at the date. The Jan 2026 test has only about 7 months after the break, so it can only catch a large
# shift; a non-rejection there is not evidence of stability.
#
# A data-driven search (PELT, `ruptures`) on FSBI sales MoM looks for mean shifts without being told the dates.

# %%
import ruptures as rpt

brk = []
for tgt, x in [("y_pce_mom_first", "fsbi_sales_mom_sa"), ("y_pce_yoy_first", "fsbi_sales_yoy_sa"),
               ("y_pcepi_mom_first", "fsbi_sales_mom_sa"), ("y_cpiaucsl_mom_first", "fsbi_sales_mom_sa")]:
    for date in ["2020-03-01", "2022-07-01", "2026-01-01"]:
        d = pd.concat([T[tgt], nat[[x]]], axis=1)
        if date == "2026-01-01":
            d = d[d.index >= "2022-07-01"]  # compare Jan 2026 onward against the post-pandemic regime only
        F, p, n0, n1 = chow_test(d[tgt], d[[x]], pd.Timestamp(date))
        brk.append({"target": LABEL[tgt], "FSBI regressor": x, "break": date[:7], "F": F, "p": p,
                    "n before": n0, "n after": n1})
breaks = pd.DataFrame(brk).round(3)
breaks.to_csv(TAB / "04_chow_tests.csv", index=False)

sig = nat["fsbi_sales_mom_sa"].dropna()
algo = rpt.Pelt(model="rbf", min_size=4).fit(sig.to_numpy().reshape(-1, 1))
cps = [sig.index[i - 1] for i in algo.predict(pen=6)[:-1]]
print("PELT change points in FSBI sales MoM (SA):", [c.strftime("%Y-%m") for c in cps])

# Jan 2026: did the FSBI-to-PCE gap move? (descriptive; 7 months after)
gap = (nat["fsbi_sales_yoy_sa"] - T["y_pce_yoy_first"]).dropna()
jan26 = pd.DataFrame({"window": ["Jul 2022 - Dec 2025", "Jan 2026 onward"],
                      "mean gap (FSBI sales YoY minus PCE YoY), pp": [gap["2022-07":"2025-12"].mean(),
                                                                       gap["2026-01":].mean()],
                      "std": [gap["2022-07":"2025-12"].std(), gap["2026-01":].std()],
                      "n": [gap["2022-07":"2025-12"].count(), gap["2026-01":].count()]}).round(2)
jan26.to_csv(TAB / "05_jan2026_gap.csv", index=False)
display(breaks); display(jan26)

# %% [markdown]
# ### 2e. Is the relationship stable after the pandemic? Rolling 24-month correlation

# %%
fig, ax = plt.subplots(figsize=(11, 3.2))
roll = pd.concat([nat["fsbi_sales_mom_sa"], T], axis=1)
for tgt, col, lab in [("y_pce_mom_first", C2, "with PCE spending MoM"), ("y_pcepi_mom_first", C3, "with PCEPI MoM"),
                      ("y_cpiaucsl_mom_first", C1, "with CPI MoM")]:
    rc = roll["fsbi_sales_mom_sa"].rolling(24, min_periods=20).corr(roll[tgt])
    ax.plot(rc.index, rc, color=col, label=lab)
shade_pandemic(ax); ax.axhline(0, color=GREY, lw=0.8); ax.set_ylim(-1, 1)
ax.set_title("Rolling 24-month correlation of FSBI sales MoM (SA) with each target"); ax.legend(ncol=3,
                                                                                                   loc="lower left")
save(fig, "04_rolling_corr")

# %% [markdown]
# ## 3. Lead/lag analysis
# ### 3a. Cross-correlations
# corr(FSBI(t - k), target(t)) for k = 0..6, ex-pandemic, first-release targets. **k = 0 already counts as a lead in
# calendar time:** FSBI for month t is published on the 1st of the next month, CPI for t around day 12 and PCE for t
# around day 29. Positive k asks whether older FSBI months still carry information.

# %%
FS_X = {"sales MoM SA": "fsbi_sales_mom_sa", "txn MoM SA": "fsbi_txn_mom_sa", "sales YoY SA": "fsbi_sales_yoy_sa",
        "sales YoY NSA": "fsbi_sales_yoy_nsa"}
MOM_T = ["y_pce_mom_first", "y_pcepi_mom_first", "y_pcepilfe_mom_first", "y_cpiaucsl_mom_first",
         "y_cpilfesl_mom_first"]
YOY_T = [t.replace("_mom_", "_yoy_") for t in MOM_T]
ccf_rows = []
for tgt in MOM_T + YOY_T:
    for xl, xc in FS_X.items():
        if ("yoy" in tgt) != ("YoY" in xl):
            continue  # match MoM with MoM, YoY with YoY
        for k in range(0, 7):
            x = nat[xc].shift(k)
            for sample, mask in [("ex-pandemic", ~in_pandemic(T.index)), ("full", np.ones(len(T), bool))]:
                r, lo, hi, n = block_bootstrap_corr(x[mask], T[tgt][mask], reps=1000)
                ccf_rows.append({"target": LABEL[tgt], "FSBI": xl, "k (months FSBI leads)": k, "sample": sample,
                                 "r": r, "lo90": lo, "hi90": hi, "n": n})
ccf = pd.DataFrame(ccf_rows)
ccf.round(3).to_csv(TAB / "06_cross_correlations.csv", index=False)
piv = ccf[(ccf["sample"] == "ex-pandemic")].pivot_table(index=["target", "FSBI"], columns="k (months FSBI leads)",
                                                          values="r", sort=False).round(2)
order = [LABEL[t] for t in MOM_T + YOY_T]
piv = piv.loc[sorted(piv.index, key=lambda ix: (order.index(ix[0]), ix[1]))]
piv

# %%
# heatmap: ex-pandemic CCF, diverging blue-grey-orange
from matplotlib.colors import LinearSegmentedColormap
cmap = LinearSegmentedColormap.from_list("div", ["#2a78d6", "#f4f3ef", "#eb6834"])
fig, ax = plt.subplots(figsize=(8.5, 6.2))
im = ax.imshow(piv.to_numpy(), cmap=cmap, vmin=-0.8, vmax=0.8, aspect="auto")
ax.set_yticks(range(len(piv)), [f"{a}  |  {b}" for a, b in piv.index]); ax.set_xticks(range(7), range(7))
ax.set_xlabel("k: months by which FSBI leads the target month"); ax.grid(False)
for i in range(piv.shape[0]):
    for j in range(piv.shape[1]):
        ax.text(j, i, f"{piv.iat[i, j]:.2f}", ha="center", va="center", fontsize=7.5, color=INK)
ax.set_title("Cross-correlation, FSBI(t-k) vs target(t), ex-pandemic, first release")
fig.colorbar(im, ax=ax, fraction=0.03, pad=0.02)
save(fig, "05_ccf_heatmap")

# %% [markdown]
# ### 3b. The question that matters: does FSBI add anything beyond what is already public?
# Partial correlation of FSBI(t) with target(t) after removing what the target's own last three published values
# explain (**AR**), and then after also removing the other indicators that are public on the forecast date
# (**AR + public**):
#
# | forecast date | public indicators for month t besides FSBI |
# |---|---|
# | day 19 (PCE table) | CPI and core CPI for month t, retail sales for month t |
# | day 5 (CPI table) | CPI, core CPI and retail sales for month t-1 only |
#
# Ex-pandemic only. If FSBI's partial correlation collapses to zero once the public set is controlled for, FSBI has no
# independent information for that target on that date, whatever its raw correlation.

# %%
AR = {"y_pce_mom_first": "pce_mom", "y_pcepi_mom_first": "pcepi_mom", "y_pcepilfe_mom_first": "pcepilfe_mom",
      "y_cpiaucsl_mom_first": "cpiaucsl_mom", "y_cpilfesl_mom_first": "cpilfesl_mom",
      "y_pce_yoy_first": "pce_yoy", "y_pcepi_yoy_first": "pcepi_yoy", "y_pcepilfe_yoy_first": "pcepilfe_yoy",
      "y_cpiaucsl_yoy_first": "cpiaucsl_yoy", "y_cpilfesl_yoy_first": "cpilfesl_yoy"}
PUBLIC = {"day19": ["cpiaucsl_mom_l0", "cpilfesl_mom_l0", "rsafs_mom_l0"],
          "day5": ["cpiaucsl_mom_l1", "cpilfesl_mom_l1", "rsafs_mom_l1"]}
SETUPS = [("day19", d19, ["y_pce_mom_first", "y_pcepi_mom_first", "y_pcepilfe_mom_first"]),
          ("day5", d5, ["y_pce_mom_first", "y_pcepi_mom_first", "y_pcepilfe_mom_first", "y_cpiaucsl_mom_first",
                        "y_cpilfesl_mom_first"])]


def ar_cols(tgt):
    return [f"{AR[tgt]}_l{k}" for k in (1, 2, 3)]


def public_cols(date, tgt):
    # on day 5, the CPI targets' own lags already are the "CPI t-1" public columns; avoid duplicating them
    return [c for c in PUBLIC[date] if c not in ar_cols(tgt)]


pc_rows = []
for date, df, tgts in SETUPS:
    dfx = df[~in_pandemic(df.index)]
    for tgt in tgts:
        for xl, xc in [("sales MoM SA", "fsbi_sales_mom_sa"), ("txn MoM SA", "fsbi_txn_mom_sa"),
                       ("sales YoY NSA", "fsbi_sales_yoy_nsa")]:
            for ctrl_name, ctrl in [("none", []), ("AR", ar_cols(tgt)),
                                    ("AR + public", ar_cols(tgt) + public_cols(date, tgt))]:
                r, lo, hi, n = partial_corr(dfx, xc, tgt, ctrl, reps=1000)
                pc_rows.append({"date": date, "target": LABEL[tgt], "FSBI": xl, "controls": ctrl_name, "r": r,
                                "lo90": lo, "hi90": hi, "n": n})
pcorr = pd.DataFrame(pc_rows)
pcorr.round(3).to_csv(TAB / "07_partial_correlations.csv", index=False)
pcorr_p = pcorr.pivot_table(index=["date", "target", "FSBI"], columns="controls", values="r",
                            sort=False)[["none", "AR", "AR + public"]].round(2)
pcorr_p

# %%
# chart: FSBI sales MoM partial correlation by control set, with 90% intervals
sub = pcorr[pcorr.FSBI == "sales MoM SA"].copy()
sub["row"] = sub["date"] + "  |  " + sub["target"]
rows_order = list(dict.fromkeys(sub["row"]))
fig, ax = plt.subplots(figsize=(9, 4.6))
for j, (ctrl, col) in enumerate([("none", GREY), ("AR", C1), ("AR + public", C2)]):
    s = sub[sub.controls == ctrl].set_index("row").loc[rows_order]
    y = np.arange(len(rows_order)) + (j - 1) * 0.25
    ax.errorbar(s["r"], y, xerr=[s["r"] - s["lo90"], s["hi90"] - s["r"]], fmt="o", ms=5, color=col, ecolor=col,
                elinewidth=1.2, capsize=0, label=f"controls: {ctrl}")
ax.axvline(0, color=INK2, lw=0.8); ax.set_yticks(range(len(rows_order)), rows_order); ax.invert_yaxis()
ax.set_xlim(-0.8, 1); ax.set_xlabel("correlation (90% block-bootstrap interval)")
ax.set_title("FSBI sales MoM vs target: raw and partial correlations, ex-pandemic"); ax.legend(loc="lower right")
save(fig, "06_partial_corr")

# %% [markdown]
# ## 4. How hard is each target to beat, and does FSBI help out of sample?
# Walk-forward, one month at a time, expanding window, one-row gap (as in `preprocess.walk_forward_splits`). Every
# regression is ridge with imputer, scaler and penalty fitted on the training rows only. Two training variants:
# **exclude** (pandemic rows dropped from training; the default) and **dummy** (kept, with a pandemic indicator).
#
# Test window: **Jul 2023 to the latest month** (so even the ex-pandemic training window has at least about 20 rows).
# Every model in a comparison is scored on exactly the same months.
#
# Models
# - `naive`: the last published value of the target, as known on the forecast date (handoff rule 4)
# - `mean`: training-window mean
# - `AR`: own last three published values
# - `AR+public`: AR plus the public indicators in the table above
# - `AR+FSBI`, `AR+public+FSBI`: adding FSBI sales MoM SA, transactions MoM SA and sales YoY NSA

# %%
TEST_START = "2023-07-01"
FSBI_CORE = ["fsbi_sales_mom_sa", "fsbi_txn_mom_sa", "fsbi_sales_yoy_nsa"]


def naive_series(df, tgt):
    own = AR[tgt]
    return df[f"{own}_l1"].fillna(df[f"{own}_l2"])  # shutdown months: fall back to the latest value published


def bakeoff(df, tgt, date, train_pandemic="exclude", extra_sets=None):
    sets = {"mean": [], "AR": ar_cols(tgt), "AR+public": ar_cols(tgt) + public_cols(date, tgt),
            "AR+FSBI": ar_cols(tgt) + FSBI_CORE, "AR+public+FSBI": ar_cols(tgt) + public_cols(date, tgt) + FSBI_CORE}
    if extra_sets:
        sets.update(extra_sets)
    preds = {k: walk_forward_forecast(df, tgt, f, TEST_START, train_pandemic=train_pandemic) for k, f in sets.items()}
    P = pd.DataFrame(preds)
    P["naive"] = naive_series(df, tgt).reindex(P.index)
    P = P.dropna()
    y = df.loc[P.index, tgt]
    E = P.sub(y, axis=0)
    return E


bench_rows, err_store = [], {}
for date, df, tgts in SETUPS:
    for tgt in tgts:
        for tp in ["exclude", "dummy"]:
            E = bakeoff(df, tgt, date, tp)
            err_store[(date, tgt, tp)] = E
            best_nofsbi = min(["mean", "AR", "AR+public", "naive"], key=lambda k: rmse(E[k]))
            for k in E.columns:
                stat, p = dm_test(E[k], E[best_nofsbi]) if k != best_nofsbi else (np.nan, np.nan)
                bench_rows.append({"date": date, "target": LABEL[tgt], "training": tp, "model": k, "n": len(E),
                                   "RMSE": rmse(E[k]), "MAE": mae(E[k]),
                                   "RMSE / naive": rmse(E[k]) / rmse(E["naive"]),
                                   "vs best non-FSBI": best_nofsbi, "DM stat": stat, "DM p": p})
bench = pd.DataFrame(bench_rows)
bench.round(4).to_csv(TAB / "08_benchmarks.csv", index=False)
bench_p = bench[bench.training == "exclude"].pivot_table(index=["date", "target"], columns="model", values="RMSE",
                                                         sort=False)
bench_p = bench_p[["naive", "mean", "AR", "AR+public", "AR+FSBI", "AR+public+FSBI"]].round(3)
bench_p.to_csv(TAB / "08b_benchmarks_rmse_pivot.csv")
bench_p

# %%
# chart: RMSE relative to the naive forecast (lower is better), exclude-pandemic training
sub = bench[(bench.training == "exclude")].copy()
sub["row"] = sub["date"] + "  |  " + sub["target"]
rows_order = list(dict.fromkeys(sub["row"]))
models = [("mean", GREY), ("AR", "#b7b6b0"), ("AR+public", C1), ("AR+public+FSBI", C2)]
fig, ax = plt.subplots(figsize=(9, 4.4))
h = 0.2
for j, (mname, col) in enumerate(models):
    s = sub[sub.model == mname].set_index("row").loc[rows_order]
    ax.barh(np.arange(len(rows_order)) + (j - 1.5) * h, s["RMSE / naive"], height=h - 0.03, color=col, label=mname)
ax.axvline(1, color=INK2, lw=0.9); ax.text(1.005, -0.7, "naive = 1", color=INK2, fontsize=8)
ax.set_yticks(range(len(rows_order)), rows_order); ax.invert_yaxis(); ax.set_xlabel("RMSE relative to naive")
ax.set_title(f"Out-of-sample error, {TEST_START[:7]} onward (lower is better)", pad=24)
ax.legend(loc="lower left", bbox_to_anchor=(0, 1.0), ncol=4, fontsize=8.5)
save(fig, "07_benchmarks")

# %% [markdown]
# ### 4b. Feature-family ablation
# Starting from the best information set without FSBI on each date, add one FSBI family at a time. Families come from
# `feature_dictionary.csv` (via `feature_columns`), with leakage-flagged columns removed. Ridge handles the larger
# families. This is a **screen** to shortlist families for Phase 3, not a selection: Phase 3 must repeat the choice
# inside cross-validation.

# %%
def fam_cols(key, fams, sa="all"):
    return feature_columns(key, baseline_only=True, families=fams, sa=sa)


FAMILIES = {
    "FSBI core (3 cols)": None,
    "FSBI headline (SA)": ["FSBI"],
    "FSBI NSA only": ["FSBI NSA", "FSBI NSA lag", "FSBI NSA change", "FSBI NSA moving average"],
    "FSBI lags/MA/changes (SA)": ["FSBI lag", "FSBI moving average", "FSBI change"],
    "FSBI state breadth": ["FSBI breadth"],
    "FSBI sectors": ["FSBI sector"],
}
abl_rows = []
for date, df, tgts in SETUPS:
    key = "pce" if date == "day19" else "cpi"
    for tgt in tgts:
        base = ar_cols(tgt) + public_cols(date, tgt)
        extra = {}
        for fname, fams in FAMILIES.items():
            cols = FSBI_CORE if fams is None else fam_cols(key, fams)
            cols = [c for c in cols if c in df.columns and c not in base]
            extra[fname] = base + cols
        E = bakeoff(df, tgt, date, "exclude", extra_sets=extra)
        ref = rmse(E["AR+public"])
        for fname in FAMILIES:
            stat, p = dm_test(E[fname], E["AR+public"])
            abl_rows.append({"date": date, "target": LABEL[tgt], "family added to AR+public": fname,
                             "n cols": len(extra[fname]) - len(base), "RMSE": rmse(E[fname]),
                             "change vs AR+public %": 100 * (rmse(E[fname]) / ref - 1), "DM p": p, "n": len(E)})
abl = pd.DataFrame(abl_rows)
abl.round(4).to_csv(TAB / "09_family_ablation.csv", index=False)
abl.pivot_table(index=["date", "target"], columns="family added to AR+public", values="change vs AR+public %",
                sort=False).round(1)

# %% [markdown]
# ### 4c. The one partial correlation that survived, tested out of sample
# In 3b, FSBI sales YoY (NSA) kept a partial correlation of about 0.2 with core CPI MoM on day 5 after controlling for
# AR and public data. Here it is on its own (AR + that one column) against AR, over two test windows. The cross-
# correlations in 3a are a warning: YoY correlations of 0.6 to 0.9 that stay flat from k = 0 to k = 6 are the signature
# of a shared slow trend (the 2022 to 2024 disinflation), not of a lead.

# %%
lead_rows = []
for tgt in ["y_cpilfesl_mom_first", "y_pcepilfe_mom_first", "y_cpiaucsl_mom_first"]:
    for start in ["2023-07-01", "2024-07-01"]:
        sets = {"AR": ar_cols(tgt), "AR + FSBI sales YoY NSA": ar_cols(tgt) + ["fsbi_sales_yoy_nsa"],
                "AR + FSBI sales YoY SA": ar_cols(tgt) + ["fsbi_sales_yoy_sa"]}
        P = pd.DataFrame({k: walk_forward_forecast(d5, tgt, f, start) for k, f in sets.items()}).dropna()
        E = P.sub(d5.loc[P.index, tgt], axis=0)
        for k in sets:
            stat, p = dm_test(E[k], E["AR"]) if k != "AR" else (np.nan, np.nan)
            lead_rows.append({"target (day 5)": LABEL[tgt], "test from": start[:7], "model": k, "n": len(E),
                              "RMSE": rmse(E[k]), "DM stat vs AR": stat, "DM p": p})
lead = pd.DataFrame(lead_rows).round(4)
lead.to_csv(TAB / "09b_yoy_lead_check.csv", index=False)
lead

# %% [markdown]
# ### 4d. Revision noise versus signal
# If revisions are as large as the month-to-month movement a model is trying to predict, the target is mostly noise.
# Ratio = std(first release - latest) / std(first release), ex-pandemic.

# %%
rev_rows = []
for tgt_first in MOM_T + YOY_T:
    latest = tgt_first.replace("_first", "_latest")
    src = d19 if tgt_first in d19.columns else d5c
    d = src[[tgt_first, latest]][~in_pandemic(src.index)].dropna()
    rev = d[tgt_first] - d[latest]
    rev_rows.append({"target": LABEL[tgt_first], "std first release": d[tgt_first].std(), "std revision": rev.std(),
                     "noise ratio": rev.std() / d[tgt_first].std(),
                     "corr(first, latest)": d.corr().iloc[0, 1], "n": len(d)})
rev = pd.DataFrame(rev_rows).round(3)
rev.to_csv(TAB / "10_revision_noise.csv", index=False)
rev

# %% [markdown]
# ## 5. Granular panel: does matching FSBI sectors to PCE categories look promising? (suggestion)
# Team 3 added eight sector series and CPI forecasts got worse. A narrower idea: match sectors to the PCE component they
# should track. Ex-pandemic YoY correlations, today's revised data (description only, not a forecast test).

# %%
SECT = {"sec_44_45_sales_yoy_sa": "Retail (44-45)", "sec_72_sales_yoy_sa": "Food services (72)",
        "sec_81_sales_yoy_sa": "Other services (81)", "sec_62_sales_yoy_sa": "Health care (62)",
        "sec_71_sales_yoy_sa": "Arts and recreation (71)", "sec_23_sales_yoy_sa": "Construction (23)"}
comp = pd.DataFrame({"PCE goods: durables": nat["pcedg"].pct_change(12) * 100,
                     "PCE goods: nondurables": nat["pcend"].pct_change(12) * 100,
                     "PCE services": nat["pces"].pct_change(12) * 100,
                     "Retail sales": nat["rsafs"].pct_change(12) * 100})
sec = d19[list(SECT)].rename(columns=SECT)
m = pd.concat([sec, comp], axis=1)
m = m[(m.index >= "2022-07-01")]
bridge = m.corr().loc[list(SECT.values()), list(comp.columns)].round(2)
bridge.to_csv(TAB / "11_sector_bridge.csv")
bridge

# %% [markdown]
# ## 6. Headline numbers for the report
# Pulled from the tables above so the report text can be checked against them.

# %%
def b(date, tgt, model, tp="exclude", col="RMSE"):
    r = bench[(bench.date == date) & (bench.target == tgt) & (bench.model == model) & (bench.training == tp)]
    return float(r[col].iloc[0])


summary = {}
for date, _, tgts in SETUPS:
    for tgt in tgts:
        L = LABEL[tgt]
        summary[f"{date} {L}"] = {m: round(b(date, L, m), 3) for m in
                                  ["naive", "mean", "AR", "AR+public", "AR+public+FSBI"]}
        summary[f"{date} {L}"]["DM p (AR+public+FSBI vs best non-FSBI)"] = round(
            b(date, L, "AR+public+FSBI", col="DM p"), 3)
        summary[f"{date} {L}"]["n test months"] = int(b(date, L, "naive", col="n"))
summary = pd.DataFrame(summary).T
summary.to_csv(TAB / "00_headline.csv")
summary
