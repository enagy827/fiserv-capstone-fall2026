"""
Strategy reset, Track B: pull the public market data (run on a laptop with internet; Yahoo Finance, no key).

    pip install yfinance           # once
    python reset_track_b_pull.py --out ~/Desktop/trackb_pull

Writes <out>/prices.csv (daily adjusted close, 2019 on, every ticker plus SPY), <out>/earnings.csv (earnings
announcement dates with EPS estimate, reported EPS and surprise %, as Yahoo lists them) and <out>/pull_log.csv
(what worked per ticker). Nothing is computed here; src/reset_track_b_earnings.py does the test.
"""
import argparse
import sys
import time
from pathlib import Path

import pandas as pd

# Universe fixed Oct 29, 2026, before any data was pulled (spec 13.3). FSBI US sub-sector -> US-listed companies whose
# sales are mostly US stores in that sub-sector. Current listings only (survivorship bias is a known limitation).
UNIVERSE = {
    "722": ["DRI", "TXRH", "EAT", "CAKE", "BLMN", "DIN", "CBRL", "SHAK", "WING", "CMG", "JACK", "DPZ", "PZZA", "WEN",
            "BJRI", "DENN", "PLAY"],                                   # food services and drinking places
    "445": ["KR", "ACI", "SFM", "WMK", "GO", "IMKTA", "VLGEA"],          # food and beverage retailers
    "457": ["CASY", "MUSA", "ARKO"],                                     # gasoline stations
    "458": ["GAP", "ANF", "AEO", "URBN", "BURL", "ROST", "TJX", "CATO", "BKE", "ZUMZ", "DBI", "SCVL", "BOOT"],  # clothing
    "455": ["WMT", "TGT", "COST", "DG", "DLTR", "BJ", "FIVE", "OLLI"],   # general merchandise
    "456": ["ULTA", "SBH"],                                              # health and personal care retailers
    "459": ["DKS", "ASO", "BBW", "WOOF"],                                # sporting goods, hobby, misc.
    "444": ["HD", "LOW", "TSCO", "FND"],                                 # building material and garden
    "449": ["BBY", "WSM", "RH", "HVT", "ETD"],                           # furniture, electronics, appliances
    "441": ["AN", "LAD", "KMX", "GPI", "ABG", "PAG", "SAH", "AZO", "ORLY", "AAP"],  # motor vehicle and parts dealers
    "811": ["MNRO", "VVV", "DRVN"],                                      # repair and maintenance
    "812": ["SCI", "RGS"],                                               # personal and laundry services
    "721": ["CHH", "WH", "H", "MAR", "HLT"],                             # accommodation
    "71X": ["PLNT", "LTH", "FUN", "BOWL", "XPOF"],                       # arts, entertainment, recreation
}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    try:
        import yfinance as yf
    except ImportError:
        sys.exit("yfinance is not installed: run  pip install yfinance  and try again.")
    out = Path(a.out).expanduser()
    out.mkdir(parents=True, exist_ok=True)
    tickers = sorted({t for v in UNIVERSE.values() for t in v}) + ["SPY"]

    px, log = [], []
    for t in tickers:
        try:
            h = yf.Ticker(t).history(start="2019-01-01", auto_adjust=True)
            if h.empty:
                raise ValueError("no prices")
            px.append(pd.DataFrame({"date": h.index.tz_localize(None).date, "ticker": t, "close": h["Close"].values}))
            log.append(dict(ticker=t, prices=len(h)))
        except Exception as e:                                  # noqa: BLE001 - keep going, log it
            log.append(dict(ticker=t, prices=0, price_error=str(e)[:200]))
        time.sleep(0.3)
    pd.concat(px).to_csv(out / "prices.csv", index=False)

    ern = []
    for t in tickers:
        if t == "SPY":
            continue
        row = next(r for r in log if r["ticker"] == t)
        try:
            e = yf.Ticker(t).get_earnings_dates(limit=40)
            if e is None or e.empty:
                raise ValueError("no earnings dates")
            e = e.reset_index()
            e.columns = [str(c) for c in e.columns]
            e.insert(0, "ticker", t)
            ern.append(e)
            row["earnings_rows"] = len(e)
        except Exception as e:                                  # noqa: BLE001
            row["earnings_rows"] = 0
            row["earnings_error"] = str(e)[:200]
        time.sleep(0.5)
    if ern:
        pd.concat(ern).to_csv(out / "earnings.csv", index=False)
    lg = pd.DataFrame(log)
    lg.to_csv(out / "pull_log.csv", index=False)
    ok_p, ok_e = (lg["prices"] > 0).sum(), (lg.get("earnings_rows", 0) > 0).sum()
    print(f"prices for {ok_p} of {len(tickers)} tickers, earnings dates for {ok_e} of {len(tickers) - 1}. Wrote {out}")


if __name__ == "__main__":
    main()
