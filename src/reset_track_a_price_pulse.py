"""
Strategy reset, Track A (docs/strategy_reset_oct28.md): does FSBI's average ticket (sales / transactions) in a sector
predict the matching CPI component before CPI is published?

    # 1. pull the CPI components once (same key setup as src/acquire_fred.py; never put the key in a file)
    python src/reset_track_a_price_pulse.py pull
    # 2. run the test
    python src/reset_track_a_price_pulse.py run --cpi-dir data/fred_raw/<date>_reset

Rules fixed before running (written Oct 28, before any of these numbers existed):
  - Pairs (FSBI national sub-sector -> CPI-U component, NSA): see PAIRS. Sub-sector series if FSBI has it at the US
    level, else the 2-digit sector (the fallback used is printed and saved). Gasoline is a POSITIVE CONTROL: its
    price is public daily, so ticket must track gasoline CPI; if it doesn't, the signal is broken and nothing else
    is read.
  - Transform (both sides): change in YoY growth, NSA, in percentage points: dYoY_t = YoY_t - YoY_{t-1}. NSA avoids
    seasonal adjustment and its revisions; CPI NSA is never revised, so current values are first releases.
  - Signal: ticket_t = sales index NSA / transactions index NSA for month t (FSBI out on the 1st of t+1). FSBI
    features: dYoY of ticket and dYoY of transactions for month t. Nominal series only (the real index contains CPI).
  - Forecast date: day 5 of t+1, before CPI for t (released around the 10th to 13th). Base features: the target's own
    dYoY at t-1, t-2, t-3 and headline CPI dYoY at t-1, all public by day 5.
  - Model: one pooled ridge over the 7 primary pairs with a fixed effect per pair, penalty chosen by RidgeCV on
    training rows only, standardization fitted on training rows only. Walk-forward from Jul 2023, training on
    target months <= t - 2 (one-row gap, house rule). Pandemic months (Mar 2020 to Jun 2022) dropped from training
    (primary) or kept with a dummy (robustness).
  - Loss: for each test month, squared errors summed over the 7 primary pairs. DM test (HLN) on the monthly loss
    difference, so correlated pairs don't count as extra evidence.
  - Pass (all five): pooled DM p < 0.10 with FSBI better; FSBI better on the Jul 2024 hold-out; FSBI better with the
    pandemic dummy; FSBI better in at least 5 of 7 pairs; gas control: ticket model beats base by >= 20% RMSE.

Writes reports/tables/ra_01_pairs.csv (fallbacks used), ra_02_forecasts.csv, ra_03_results.csv,
ra_04_correlations.csv and reports/ra_results_summary.md.
"""
import argparse
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import RidgeCV
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

# FSBI (sector, sub-sector) -> CPI-U component (FRED id, words that must appear in FRED's title)
PAIRS = [
    dict(name="restaurants", sector="72", sub="722", cpi="CUUR0000SEFV", check="away from home", role="primary"),
    dict(name="personal care", sector="81", sub="812", cpi="CUUR0000SEGD", check="personal care services", role="primary"),
    dict(name="auto repair", sector="81", sub="811", cpi="CUUR0000SETD", check="maintenance and repair", role="primary"),
    dict(name="lodging", sector="72", sub="721", cpi="CUUR0000SEHB", check="lodging away from home", role="primary"),
    dict(name="recreation", sector="71", sub="71X", cpi="CUUR0000SERF02", check="admissions", role="primary"),
    dict(name="apparel", sector="44-45", sub="458", cpi="CPIAPPNS", check="apparel", role="primary"),
    dict(name="groceries", sector="44-45", sub="445", cpi="CUUR0000SAF11", check="food at home", role="primary"),
    dict(name="gasoline", sector="44-45", sub="457", cpi="CUUR0000SETB01", check="gasoline", role="control"),
]
# Oct 29, before any CPI component was pulled: the FSBI panel uses 2022 NAICS codes (dim_industry.csv), so gasoline
# stations are 457 (not 447), clothing 458 (not 448), and arts/recreation exists only as 71X (no 713). Mapping fixed
# to those codes; the sub-sector is now required (no silent fallback to the 2-digit sector, which for gasoline would
# have been all of retail).
# Oct 29, still before any CPI data was looked at: recreation services (SARS) is only semiannual on FRED (the
# monthly id 404s), so the recreation pair uses CPI Admissions (SERF02: movies, theaters, concerts, sporting events),
# the closest monthly match to NAICS 71. A series FRED doesn't have is skipped at pull and its pair dropped at run;
# the pair-count criterion is then 'better in >= ceil(0.7 x pairs)' (5 of 7, 5 of 6).
# Oct 29 pull: FRED doesn't serve CUUR0000SA0 or CUUR0000SAA; the same BLS series are on FRED as CPIAUCNS (all
# items, NSA) and CPIAPPNS (apparel, NSA), so the ids are switched. SERF02 isn't on FRED either, so the recreation
# pair is dropped under the rule above. Decided before running anything on the pulled data.
HEADLINE = dict(cpi="CPIAUCNS", check="all items")
TEST_START, HOLDOUT = pd.Timestamp("2023-07-01"), pd.Timestamp("2024-07-01")
PANDEMIC = (pd.Timestamp("2020-03-01"), pd.Timestamp("2022-06-01"))
ALPHAS = np.logspace(-2, 3, 30)


# ------------------------------------------------------------------ data
def pull_nokey(out):
    """No FRED key: FRED's public CSV download (no title check possible, so titles are printed for a manual look)."""
    import io
    import urllib.error
    import urllib.request
    for p in PAIRS + [HEADLINE]:
        url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={p['cpi']}"
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                df = pd.read_csv(io.StringIO(r.read().decode("utf-8")))
        except urllib.error.HTTPError as e:
            print(f"{p['cpi']} SKIPPED (FRED says {e.code}) -- was: {p['check']}")
            continue
        df.columns = ["date", "value"]
        df.to_csv(out / f"{p['cpi']}.csv", index=False)
        print(f"{p['cpi']} ({len(df)} obs) -- should be: {p['check']}")
        time.sleep(1)
    print(f"wrote {out}")


def pull(root):
    out = Path(root) / "data" / "fred_raw" / f"{datetime.now(timezone.utc):%Y-%m-%d}_reset"
    if out.exists() and any(out.iterdir()):
        sys.exit(f"{out} already has files; raw snapshots are never overwritten.")
    out.mkdir(parents=True)
    key = os.environ.get("FRED_API_KEY", "").strip()
    if not key:
        print("FRED_API_KEY not set: using FRED's public CSV download instead.")
        return pull_nokey(out)
    from acquire_fred import PAUSE_SECONDS, api_get, clean_value, fetch_observations, write_csv
    for p in PAIRS + [HEADLINE]:
        meta = api_get("series", key, series_id=p["cpi"])["seriess"][0]
        if p["check"].lower() not in meta["title"].lower():
            sys.exit(f"{p['cpi']} is '{meta['title']}', expected '{p['check']}'. Fix PAIRS before running.")
        rows = fetch_observations(p["cpi"], key, "2018-01-01")
        write_csv(out / f"{p['cpi']}.csv", ["date", "value"], [[r["date"], clean_value(r["value"])] for r in rows])
        print(f"{p['cpi']}: {meta['title']} ({len(rows)} obs)")
        time.sleep(PAUSE_SECONDS)
    print(f"wrote {out}")


def load_cpi(cpi_dir, sid):
    s = pd.read_csv(Path(cpi_dir) / f"{sid}.csv", parse_dates=["date"]).set_index("date")["value"]
    return pd.to_numeric(s, errors="coerce")


def load_panel(root):
    p = Path(root) / "data" / "interim"
    if (p / "fsbi_panel.parquet").exists():
        try:
            d = pd.read_parquet(p / "fsbi_panel.parquet")
            return d.astype({"sector_code": str, "subsector_code": str})
        except ImportError:                                 # no pyarrow: use the csv copy
            pass
    return pd.read_csv(p / "fsbi_panel.csv.gz", parse_dates=["date"], low_memory=False,
                       dtype={"sector_code": str, "subsector_code": str})


def fsbi_series(panel, sector, sub):
    us = panel[(panel["geo_code"] == "US") & (panel["sector_code"] == sector) & (panel["subsector_code"] == sub)]
    g = us[us["row_status"] == "observed"] if "row_status" in us else us
    if len(g) < 48:
        sys.exit(f"FSBI US sub-sector {sector}/{sub} has {len(g)} months; fix PAIRS (see dim_industry.csv).")
    g = g.assign(date=pd.to_datetime(g["date"])).sort_values("date").set_index("date")
    return g["fsbi_sales_idx_nsa"].astype(float), g["fsbi_txn_idx_nsa"].astype(float), "subsector"


def dyoy(s):
    yoy = 100 * (s / s.shift(12) - 1)
    return yoy - yoy.shift(1)


def build(root, cpi_dir):
    panel = load_panel(root)
    head = dyoy(load_cpi(cpi_dir, HEADLINE["cpi"]).asfreq("MS"))
    frames, info = [], []
    for p in PAIRS:
        if not (Path(cpi_dir) / f"{p['cpi']}.csv").exists():
            print(f"pair {p['name']} dropped: {p['cpi']} not in {cpi_dir}")
            info.append(dict(pair=p["name"], role=p["role"], fsbi_level="dropped (no CPI series)", cpi=p["cpi"]))
            continue
        sales, txn, lvl = fsbi_series(panel, p["sector"], p["sub"])
        info.append(dict(pair=p["name"], role=p["role"], fsbi_level=lvl, cpi=p["cpi"]))
        if sales is None:
            continue
        sales, txn = sales.asfreq("MS"), txn.asfreq("MS")      # gaps stay blank, never filled
        y = dyoy(load_cpi(cpi_dir, p["cpi"]).asfreq("MS"))
        f = pd.DataFrame({"y": y, "ticket": dyoy(sales / txn), "txn": dyoy(txn),
                          "y_l1": y.shift(1), "y_l2": y.shift(2), "y_l3": y.shift(3), "head_l1": head.shift(1)})
        f["pair"], f["role"] = p["name"], p["role"]
        frames.append(f.reset_index(names="t"))
    return pd.concat(frames, ignore_index=True), pd.DataFrame(info)


# ------------------------------------------------------------------ model
BASE = ["y_l1", "y_l2", "y_l3", "head_l1"]
FSBI = ["ticket", "txn"]


def design(df, feats, pairs, pandemic):
    X = df[feats].copy()
    for p in pairs[1:]:
        X[f"fe_{p}"] = (df["pair"] == p).astype(float)
    if pandemic == "dummy":
        X["pandemic"] = df["t"].between(*PANDEMIC).astype(float)
    return X


def walk_forward(df, feats, pandemic="exclude"):
    df = df.dropna(subset=["y"] + feats).sort_values(["t", "pair"])
    pairs = sorted(df["pair"].unique())
    out = []
    for t in sorted(df.loc[df["t"] >= TEST_START, "t"].unique()):
        tr = df[df["t"] <= t - pd.DateOffset(months=2)]
        if pandemic == "exclude":
            tr = tr[~tr["t"].between(*PANDEMIC)]
        te = df[df["t"] == t]
        if tr["t"].nunique() < 12 or te.empty:
            continue
        Xtr, Xte = design(tr, feats, pairs, pandemic), design(te, feats, pairs, pandemic)
        sc = StandardScaler().fit(Xtr)
        m = RidgeCV(alphas=ALPHAS).fit(sc.transform(Xtr), tr["y"])
        out.append(te[["t", "pair", "y"]].assign(pred=m.predict(sc.transform(Xte))))
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame(columns=["t", "pair", "y", "pred"])


def dm_monthly(lb, lf):
    """HLN Diebold-Mariano on per-month summed losses (negative stat = FSBI better)."""
    from scipy import stats
    d = np.asarray(lf - lb, float)
    n = len(d)
    if n < 8 or np.allclose(d, 0):
        return np.nan, np.nan
    var = np.var(d) / n
    stat = d.mean() / np.sqrt(var) * np.sqrt((n - 1) / n)
    return float(stat), float(2 * stats.t.sf(abs(stat), df=n - 1))


def compare(df, pairs, pandemic, start=TEST_START):
    sub = df[df["pair"].isin(pairs)]
    b = walk_forward(sub, BASE, pandemic).rename(columns={"pred": "base"})
    f = walk_forward(sub, BASE + FSBI, pandemic).rename(columns={"pred": "fsbi"})
    m = b.merge(f, on=["t", "pair", "y"]).query("t >= @start")
    m["e_base"], m["e_fsbi"] = m["y"] - m["base"], m["y"] - m["fsbi"]
    by_month = m.groupby("t")[["e_base", "e_fsbi"]].apply(lambda g: (g ** 2).sum())
    stat, p = dm_monthly(by_month["e_base"], by_month["e_fsbi"])
    per_pair = m.groupby("pair").apply(lambda g: pd.Series({
        "rmse_base": np.sqrt((g.e_base ** 2).mean()), "rmse_fsbi": np.sqrt((g.e_fsbi ** 2).mean())}), include_groups=False)
    per_pair["change_pct"] = 100 * (per_pair["rmse_fsbi"] / per_pair["rmse_base"] - 1)
    return m, dict(months=len(by_month), rmse_base=np.sqrt((m.e_base ** 2).mean()), rmse_fsbi=np.sqrt((m.e_fsbi ** 2).mean()),
                   dm_stat=stat, dm_p=p, pairs_better=int((per_pair["change_pct"] < 0).sum())), per_pair


def run(root, cpi_dir):
    tab = Path(root) / "reports" / "tables"
    df, info = build(root, cpi_dir)
    info.to_csv(tab / "ra_01_pairs.csv", index=False)
    prim = [p["name"] for p in PAIRS if p["role"] == "primary" and p["name"] in set(df["pair"])]

    corr = df.dropna(subset=["y", "ticket"]).query("t >= '2022-07-01'").groupby("pair").apply(
        lambda g: pd.Series({"n": len(g), "corr_ticket_y": g["ticket"].corr(g["y"]),
                             "corr_txn_y": g["txn"].corr(g["y"])}), include_groups=False)
    corr.to_csv(tab / "ra_04_correlations.csv")

    rows, fc = [], []
    for label, pairs, pand, start in [(f"primary ({len(prim)} pairs, Jul 2023 on)", prim, "exclude", TEST_START),
                                      ("hold-out (Jul 2024 on)", prim, "exclude", HOLDOUT),
                                      ("pandemic dummy", prim, "dummy", TEST_START),
                                      ("gas control", ["gasoline"], "exclude", TEST_START)]:
        m, s, pp = compare(df, pairs, pand, start)
        rows.append(dict(test=label, **s))
        fc.append(m.assign(test=label))
        if label.startswith("primary"):
            per_pair = pp
    res = pd.DataFrame(rows)
    res.to_csv(tab / "ra_03_results.csv", index=False)
    pd.concat(fc).to_csv(tab / "ra_02_forecasts.csv", index=False)

    r = res.set_index("test")
    gas = r.loc["gas control"]
    crit = {
        "pooled DM p < 0.10, FSBI better": bool(r.iloc[0]["dm_stat"] < 0 and r.iloc[0]["dm_p"] < 0.10),
        "better on the Jul 2024 hold-out": bool(r.iloc[1]["rmse_fsbi"] < r.iloc[1]["rmse_base"]),
        "better with the pandemic dummy": bool(r.iloc[2]["rmse_fsbi"] < r.iloc[2]["rmse_base"]),
        f"better in >= {int(np.ceil(0.7 * len(prim)))} of {len(prim)} pairs": bool(r.iloc[0]["pairs_better"] >= np.ceil(0.7 * len(prim))),
        "gas control: >= 20% lower RMSE": bool(gas["rmse_fsbi"] <= 0.8 * gas["rmse_base"]),
    }
    verdict = "PASS" if all(crit.values()) else f"no pass ({sum(crit.values())}/5)"
    if not crit["gas control: >= 20% lower RMSE"]:
        verdict += " -- gas control failed: fix the signal before reading anything else"
    lines = ["# Track A: FSBI price pulse (auto-generated)", "", f"Verdict: **{verdict}**", ""]
    lines += [f"- {k}: {'yes' if v else 'no'}" for k, v in crit.items()]
    lines += ["", "## Pooled results", "", res.round(4).to_markdown(index=False), "",
              "## Per pair (primary)", "", per_pair.round(4).to_markdown(), "",
              "## FSBI level used", "", info.to_markdown(index=False), "",
              "## Correlations (Jul 2022 on, descriptive only)", "", corr.round(3).to_markdown()]
    (Path(root) / "reports" / "ra_results_summary.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines[:10]))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["pull", "run"])
    ap.add_argument("--cpi-dir")
    ap.add_argument("--root", default=str(ROOT))
    a = ap.parse_args(argv)
    if a.what == "pull":
        pull(a.root)
    else:
        if not a.cpi_dir:
            sys.exit("give --cpi-dir (the folder made by 'pull')")
        run(a.root, a.cpi_dir)


if __name__ == "__main__":
    main()
