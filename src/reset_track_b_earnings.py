"""
Strategy reset, Track B (docs/strategy_reset_oct28.md, spec 13.3): do companies in FSBI sectors whose sales are
speeding up beat the market at earnings, and those in slowing sectors lag?

    python src/reset_track_b_earnings.py --pull-dir data/market/trackb_<date>

Inputs: the FSBI panel (data/interim/fsbi_panel.csv.gz, US sub-sectors) and the Yahoo pull made on a laptop by
src/reset_track_b_pull.py (prices.csv, earnings.csv). Universe and sector map: UNIVERSE in reset_track_b_pull.py.

Rules fixed Oct 29, 2026, before any price or earnings data existed:
  - Event: each past earnings announcement with a reported EPS. Day t = the announcement date (New York), moved to
    the next trading day if needed. Abnormal return AR = stock close(t+1) / close(t-1) - SPY close(t+1) / close(t-1),
    which covers both before-open and after-close announcements.
  - Signal (only FSBI months published before the close on t-1; FSBI for month m is out on the 1st of m+1, used from
    the 2nd as in spec 12.2): for the firm's FSBI sub-sector, sales YoY (NSA index) averaged over the latest 3
    published months minus the same average over the 3 months before that ("acceleration", pp). Relative signal =
    that minus the median acceleration of all 14 sub-sectors on the same date (all are published together).
  - Primary sample: announcements from Jul 1, 2022 (signal months after the pandemic window). Robustness: from
    Jan 1, 2021.
  - Test 1 (main): slope of AR on the relative signal with calendar-quarter fixed effects (both demeaned within
    the quarter of t). p-value by permutation: within each calendar quarter, the 14 sub-sector signals are shuffled
    across sub-sectors (firms in one sub-sector keep sharing a value); 5,000 shuffles, one-sided (slope > 0).
  - Test 2 (sign check): the same slope with EPS surprise % (winsorized at 1% / 99%) in place of AR.
  - Strategy: at each announcement, long the stock and short SPY if the relative signal > 0, the reverse if < 0,
    from the close on t-1 to the close on t+1; 10 bps per leg per side (0.40% a trade). Benchmark row: always long
    the stock vs SPY. Quarter bootstrap (resample calendar quarters) for P(loss) of the mean trade.
  - Pass (all five): (1) permutation p < 0.10; (2) mean net P&L per trade > 0 with P(loss) < 0.20; (3) mean net
    P&L > 0 in both halves (split at the median announcement date); (4) within-sector correlation of signal and AR
    > 0 in at least half of the sub-sectors with >= 10 announcements; (5) EPS-surprise slope > 0.

Writes reports/tables/rb_01_events.csv, rb_02_tests.csv, rb_03_strategy.csv, rb_04_by_sector.csv and
reports/rb_results_summary.md.
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from reset_track_b_pull import UNIVERSE                          # noqa: E402

PRIMARY_START, ROBUST_START = pd.Timestamp("2022-07-01"), pd.Timestamp("2021-01-01")
COST = 0.0040
REPS = 5000
SEED = 20261029
SECTOR_OF = {t: s for s, ts in UNIVERSE.items() for t in ts}


# ------------------------------------------------------------------ data
def load_fsbi(root):
    p = Path(root) / "data" / "interim"
    d = None
    if (p / "fsbi_panel.parquet").exists():
        try:
            d = pd.read_parquet(p / "fsbi_panel.parquet")
        except ImportError:
            d = None
    if d is None:
        d = pd.read_csv(p / "fsbi_panel.csv.gz", low_memory=False, dtype={"sector_code": str, "subsector_code": str})
    d = d.astype({"subsector_code": str})
    d = d[(d["geo_code"] == "US") & (d["subsector_code"].isin(UNIVERSE.keys()))]
    d = d.assign(date=pd.to_datetime(d["date"]))
    w = d.pivot_table(index="date", columns="subsector_code", values="fsbi_sales_idx_nsa").sort_index().asfreq("MS")
    missing = set(UNIVERSE) - set(w.columns)
    if missing:
        sys.exit(f"FSBI panel has no US series for sub-sectors {sorted(missing)}")
    yoy = 100 * (w / w.shift(12) - 1)
    acc = yoy.rolling(3).mean() - yoy.shift(3).rolling(3).mean()       # gaps stay blank (no filling)
    return acc


def load_events(pull_dir):
    e = pd.read_csv(Path(pull_dir) / "earnings.csv")
    cols = {c.lower().replace(" ", "").replace("(%)", "pct"): c for c in e.columns}
    dcol = next(c for k, c in cols.items() if "earningsdate" in k or k == "date")
    rep = next((c for k, c in cols.items() if "reportedeps" in k), None)
    est = next((c for k, c in cols.items() if "epsestimate" in k), None)
    sur = next((c for k, c in cols.items() if "surprise" in k), None)
    ts = pd.to_datetime(e[dcol], utc=True, errors="coerce").dt.tz_convert("America/New_York")
    out = pd.DataFrame({"ticker": e["ticker"], "ann_date": ts.dt.tz_localize(None).dt.normalize(),
                        "eps_est": pd.to_numeric(e[est], errors="coerce") if est else np.nan,
                        "eps_rep": pd.to_numeric(e[rep], errors="coerce") if rep else np.nan,
                        "surprise_pct": pd.to_numeric(e[sur], errors="coerce") if sur else np.nan})
    out = out.dropna(subset=["ann_date", "eps_rep"]).drop_duplicates(["ticker", "ann_date"])
    out["sector"] = out["ticker"].map(SECTOR_OF)
    return out.dropna(subset=["sector"])


def add_returns(ev, pull_dir):
    px = pd.read_csv(Path(pull_dir) / "prices.csv", parse_dates=["date"]).pivot_table(index="date", columns="ticker",
                                                                                       values="close").sort_index()
    days = px.index
    rows = []
    for r in ev.itertuples():
        i = days.searchsorted(r.ann_date)                   # first trading day on or after the announcement date
        if i < 1 or i + 1 >= len(days) or r.ticker not in px:
            continue
        p0, p1 = px[r.ticker].iloc[i - 1], px[r.ticker].iloc[i + 1]
        s0, s1 = px["SPY"].iloc[i - 1], px["SPY"].iloc[i + 1]
        if np.isnan([p0, p1, s0, s1]).any():
            continue
        rows.append(dict(ticker=r.ticker, ann_date=r.ann_date, t=days[i], t_minus1=days[i - 1],
                         ar=p1 / p0 - s1 / s0))
    return ev.merge(pd.DataFrame(rows), on=["ticker", "ann_date"])


def add_signal(ev, acc):
    ev = ev.copy()
    ev["fsbi_month"] = [m_last(d) for d in ev["t_minus1"]]
    ev["acc"] = [acc.at[m, s] if m in acc.index else np.nan for m, s in zip(ev["fsbi_month"], ev["sector"])]
    med = acc.median(axis=1)
    ev["acc_rel"] = ev["acc"] - ev["fsbi_month"].map(med)
    ev["quarter"] = ev["t"].dt.to_period("Q").astype(str)
    return ev.dropna(subset=["acc_rel"])


def m_last(asof):
    """Latest month m with FSBI published by the close on asof: published on the 1st of m+1, used from the 2nd."""
    asof = pd.Timestamp(asof)
    this = asof.to_period("M").to_timestamp()
    return this - pd.DateOffset(months=1) if asof.day >= 2 else this - pd.DateOffset(months=2)


# ------------------------------------------------------------------ tests
def fe_slope(df, y, x="acc_rel"):
    d = df[[y, x, "quarter"]].dropna()
    yd = d[y] - d.groupby("quarter")[y].transform("mean")
    xd = d[x] - d.groupby("quarter")[x].transform("mean")
    return float((xd * yd).sum() / (xd ** 2).sum()) if (xd ** 2).sum() > 0 else np.nan, len(d)


def perm_p(df, y, reps=REPS, seed=SEED):
    """One value per (quarter, fsbi_month, sector) key; each shuffle permutes values among the sectors of a
    (quarter, fsbi_month) group, so firms in one sector keep sharing a value. Slope with quarter fixed effects."""
    obs, _ = fe_slope(df, y)
    rng = np.random.default_rng(seed)
    d = df[[y, "acc_rel", "quarter", "sector", "fsbi_month"]].dropna().reset_index(drop=True)
    keys = d.groupby(["quarter", "fsbi_month", "sector"])["acc_rel"].first().reset_index()
    kidx = d.merge(keys.reset_index()[["quarter", "fsbi_month", "sector", "index"]],
                   on=["quarter", "fsbi_month", "sector"], how="left")["index"].to_numpy()
    groups = [g.index.to_numpy() for _, g in keys.groupby(["quarter", "fsbi_month"])]
    qcode = pd.factorize(d["quarter"])[0]
    nq = qcode.max() + 1
    cnt = np.bincount(qcode, minlength=nq)
    yv = d[y].to_numpy(float)
    yd = yv - (np.bincount(qcode, yv, nq) / cnt)[qcode]
    base = keys["acc_rel"].to_numpy(float)
    sims = np.empty(reps)
    for k in range(reps):
        v = base.copy()
        for g in groups:
            v[g] = base[rng.permutation(g)]
        x = v[kidx]
        xd = x - (np.bincount(qcode, x, nq) / cnt)[qcode]
        sims[k] = (xd * yd).sum() / (xd ** 2).sum()
    return obs, float(np.mean(sims >= obs))


def strategy(df, label, pos):
    d = df.assign(pos=pos).query("pos != 0")
    d = d.assign(pnl=d["pos"] * d["ar"] - COST)
    if d.empty:
        return dict(label=label, trades=0), d
    q = d.groupby("quarter")["pnl"].mean()
    rng = np.random.default_rng(SEED)
    qs = list(q.index)
    g = {k: v["pnl"].to_numpy() for k, v in d.groupby("quarter")}
    boot = np.array([np.concatenate([g[qs[j]] for j in rng.integers(0, len(qs), len(qs))]).mean() for _ in range(REPS)])
    half = d["t"].median()
    return dict(label=label, trades=len(d), quarters=len(q), mean_net_bps=1e4 * d["pnl"].mean(),
                hit_rate=float((d["pnl"] > 0).mean()), t_stat=float(d["pnl"].mean() / d["pnl"].std() * np.sqrt(len(d))),
                quarter_sharpe_ann=float(q.mean() / q.std() * 2) if q.std() > 0 else np.nan,
                p_loss=float(np.mean(boot <= 0)),
                first_half_bps=1e4 * d.loc[d["t"] <= half, "pnl"].mean(),
                second_half_bps=1e4 * d.loc[d["t"] > half, "pnl"].mean()), d


def run(root, pull_dir):
    tab = Path(root) / "reports" / "tables"
    acc = load_fsbi(root)
    ev = add_signal(add_returns(load_events(pull_dir), pull_dir), acc)
    q1, q99 = ev["surprise_pct"].quantile([0.01, 0.99])
    ev["surprise_w"] = ev["surprise_pct"].clip(q1, q99)
    ev.to_csv(tab / "rb_01_events.csv", index=False)

    tests, strat, trades = [], [], []
    for label, start in [("primary (Jul 2022 on)", PRIMARY_START), ("robustness (Jan 2021 on)", ROBUST_START)]:
        s = ev[ev["t"] >= start]
        slope, p = perm_p(s, "ar")
        es, n_es = fe_slope(s, "surprise_w")
        tests.append(dict(sample=label, events=len(s), firms=s["ticker"].nunique(), quarters=s["quarter"].nunique(),
                          slope_ar_per_pp=slope, perm_p=p, slope_surprise=es, n_surprise=n_es))
        r, d = strategy(s, f"{label}: FSBI signal", np.sign(s["acc_rel"]))
        strat.append(r); trades.append(d.assign(sample=label))
        r, _ = strategy(s, f"{label}: always long vs SPY", np.ones(len(s)))
        strat.append(r)
    tests, strat = pd.DataFrame(tests), pd.DataFrame(strat)
    tests.to_csv(tab / "rb_02_tests.csv", index=False)
    strat.to_csv(tab / "rb_03_strategy.csv", index=False)

    prim = ev[ev["t"] >= PRIMARY_START]
    sec = prim.groupby("sector").apply(lambda g: pd.Series({"events": len(g), "corr_signal_ar": g["acc_rel"].corr(g["ar"]),
                                                            "mean_ar_bps": 1e4 * g["ar"].mean()}), include_groups=False)
    sec.to_csv(tab / "rb_04_by_sector.csv")
    big = sec[sec["events"] >= 10]
    t0, s0 = tests.iloc[0], strat.iloc[0]
    crit = {
        "1 permutation p < 0.10 (slope > 0)": bool(t0["slope_ar_per_pp"] > 0 and t0["perm_p"] < 0.10),
        "2 mean net P&L > 0, P(loss) < 0.20": bool(s0.get("mean_net_bps", -1) > 0 and s0.get("p_loss", 1) < 0.20),
        "3 positive in both halves": bool(s0.get("first_half_bps", -1) > 0 and s0.get("second_half_bps", -1) > 0),
        "4 corr > 0 in >= half of sectors (>= 10 events)": bool(len(big) and (big["corr_signal_ar"] > 0).mean() >= 0.5),
        "5 EPS-surprise slope > 0": bool(t0["slope_surprise"] > 0),
    }
    verdict = "PASS" if all(crit.values()) else f"no pass ({sum(crit.values())}/5)"
    lines = ["# Track B: FSBI sector acceleration and earnings reactions (auto-generated)", "",
             f"Events: {len(prim)} (primary), {prim['ticker'].nunique()} firms, {prim['quarter'].nunique()} quarters. "
             f"Verdict: **{verdict}**", ""]
    lines += [f"- {k}: {'yes' if v else 'no'}" for k, v in crit.items()]
    lines += ["", "## Tests", "", tests.round(4).to_markdown(index=False), "", "## Strategy", "",
              strat.round(3).to_markdown(index=False), "", "## By sector (primary)", "", sec.round(3).to_markdown()]
    (Path(root) / "reports" / "rb_results_summary.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines[:10]))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pull-dir", required=True)
    ap.add_argument("--root", default=str(ROOT))
    a = ap.parse_args(argv)
    run(a.root, a.pull_dir)


if __name__ == "__main__":
    main()
