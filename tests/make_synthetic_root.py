"""
Builds a FAKE project root with the same file names and columns Phase 3 reads (data/processed/features_*.csv and
feature_dictionary.csv), filled with random numbers. It exists only so `src/run_phase3.py` and `src/validate_phase3.py`
can be smoke-tested without the real (gitignored) data. Nothing here says anything about FSBI, PCE or CPI.

    python tests/make_synthetic_root.py /tmp/fake_root
    python src/run_phase3.py --root /tmp/fake_root --quick
    python src/validate_phase3.py --root /tmp/fake_root

The synthetic target is built from the public columns plus noise, and FSBI is pure noise, so a working pipeline should
find that public data helps and FSBI does not.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd


def build(root, seed=0):
    rng = np.random.default_rng(seed)
    root = Path(root)
    out = root / "data" / "processed"
    out.mkdir(parents=True, exist_ok=True)
    idx = pd.date_range("2019-01-01", "2026-08-01", freq="MS")            # target months; the last has no target yet
    n = len(idx)
    pand = (idx >= "2020-03-01") & (idx <= "2022-06-01")
    amp = np.where(pand, 4.0, 1.0)

    def ar1(phi, scale):
        x = np.zeros(n)
        for i in range(1, n):
            x[i] = phi * x[i - 1] + rng.normal(0, scale)
        return x

    cpi, ccpi, rs = ar1(0.2, 0.25) * amp, ar1(0.3, 0.1), ar1(0.1, 0.6) * amp
    fs_sales, fs_txn, fs_yoy_nsa, fs_txn_yoy = rng.normal(0, 1, n), rng.normal(0, 1, n), ar1(0.9, 0.5), ar1(0.9, 0.5)
    targets = {"pce": 0.4 * rs + 0.1 * cpi + rng.normal(0, 0.15, n), "pcepi": 0.8 * cpi + rng.normal(0, 0.08, n),
               "pcepilfe": 0.15 + 0.2 * ccpi + rng.normal(0, 0.08, n), "cpiaucsl": cpi + 0.2, "cpilfesl": ccpi + 0.25}
    nat = {}
    for k, v in targets.items():
        nat[k] = pd.Series(v, index=idx)

    def frame(day):
        d = pd.DataFrame(index=idx)
        d.index.name = "date"
        d["origin_date"] = (idx + pd.offsets.MonthBegin(1)) + pd.Timedelta(days=18 if day == 19 else 4)
        for base in ("pce", "pcepi", "pcepilfe", "cpiaucsl", "cpilfesl"):
            s = nat[base].copy()
            last_pub = n - 2 if base in ("pce", "pcepi", "pcepilfe") else n - 1
            s.iloc[last_pub + 1:] = np.nan                                         # newest month not published yet
            d[f"y_{base}_mom_first"] = s.values
            d[f"y_{base}_mom_latest"] = s.values + rng.normal(0, 0.03, n) * np.isfinite(s.values)
            d[f"y_{base}_yoy_first"] = s.rolling(12).sum().values
            d[f"y_{base}_yoy_latest"] = s.rolling(12).sum().values
            stem = {"pce": "pce_mom", "pcepi": "pcepi_mom", "pcepilfe": "pcepilfe_mom", "cpiaucsl": "cpiaucsl_mom",
                    "cpilfesl": "cpilfesl_mom"}[base]
            for k in (1, 2, 3):
                d[f"{stem}_l{k}"] = nat[base].shift(k).values
        for k in ((0, 1, 2) if day == 19 else (1, 2)):
            d[f"cpiaucsl_mom_l{k}"] = nat["cpiaucsl"].shift(k).values
            d[f"cpilfesl_mom_l{k}"] = nat["cpilfesl"].shift(k).values
            d[f"rsafs_mom_l{k}"] = pd.Series(rs, index=idx).shift(k).values
        d["fsbi_sales_mom_sa"], d["fsbi_txn_mom_sa"] = fs_sales, fs_txn
        d["fsbi_sales_yoy_nsa"], d["fsbi_txn_yoy_nsa"] = fs_yoy_nsa, fs_txn_yoy
        d["fsbi_sales_yoy_sa"] = fs_yoy_nsa + rng.normal(0, 0.2, n)
        d["fsbi_sector_retail_mom"] = rng.normal(0, 1, n)
        d["fsbi_sales_mom_sa_l1"] = pd.Series(fs_sales, index=idx).shift(1).values
        d["unrate_l1"] = ar1(0.95, 0.1)
        d["month_of_year"] = idx.month
        d["in_pandemic_window"] = pand.astype(int)
        return d

    d19, d5 = frame(19), frame(5)
    # as in the real tables: PCE targets live in the day-19 table, CPI targets in the day-5 table
    d19 = d19.drop(columns=[c for c in d19.columns if c.startswith(("y_cpiaucsl", "y_cpilfesl"))])
    d5 = d5.drop(columns=[c for c in d5.columns if c.startswith(("y_pce_", "y_pcepi_", "y_pcepilfe_"))])
    d19.to_csv(out / "features_pce_day19.csv")
    d5.to_csv(out / "features_cpi_day05.csv")
    rows = []
    for table, d in (("features_pce_day19", d19), ("features_cpi_day05", d5)):
        for c in d.columns:
            if c == "origin_date":
                fam = "id"
            elif c.startswith("y_"):
                fam = "target"
            elif c in ("month_of_year", "in_pandemic_window"):
                fam = "calendar"
            elif c.startswith("fsbi_sector"):
                fam = "FSBI sector"
            elif c.endswith("_l1") and c.startswith("fsbi_"):
                fam = "FSBI lag"
            elif c.startswith("fsbi_"):
                fam = "FSBI headline"
            elif c.startswith(("pce", "pcepi", "cpi", "cpil")):
                fam = "PCE/CPI lag"
            else:
                fam = "macro"
            rows.append({"table": table, "column": c, "family": fam, "description": "synthetic", "timing_rule": "synthetic",
                         "leakage_risk": "low", "use_in_baseline": "yes", "sa_revision_risk": "yes" if c.endswith("_sa") else "no",
                         "share_nonblank": float(d[c].notna().mean()) if c != "origin_date" else 1.0})
    pd.DataFrame(rows).to_csv(out / "feature_dictionary.csv", index=False)
    return root


if __name__ == "__main__":
    print("wrote", build(sys.argv[1] if len(sys.argv) > 1 else "/tmp/fake_root"))
