"""
Phase 4 market data: pull it locally, load it for the backtest.

    python src/market_data.py etf                    # daily ETF closes via yfinance -> data/market/<today>/etf_prices.csv
    python src/market_data.py kalshi                 # Kalshi KXPCECORE markets + daily quotes -> data/market/<today>/kalshi_*.csv
    python src/market_data.py kalshi --series KXPCECORE --series <another>
    python src/market_data.py check-nowcast PATH     # validate a Cleveland Fed nowcast export (schema below)

Neither needs an API key. The Oct 8, 2026 pull (data/market/2026-10-08/, shared on the team Drive) found 151
KXPCECORE markets with 7,078 daily quotes, and 12 ETFs from Jan 2019, all from Yahoo.
Kalshi: markets settled before Kalshi's historical cutoff return 404 on the live candlestick endpoint, so the script
falls back to /historical/markets/{ticker}/candlesticks (which sends prices as dollar strings).
ETFs: one ticker at a time from Yahoo, with Stooq as a fallback for any ticker Yahoo doesn't return.
New pulls go into new dated folders (CLAUDE.md: never edit raw files).

Cleveland Fed nowcast: there is no stable download URL in this script. Export it (or reuse the teammate's EDA pull)
into a CSV with these columns:
    target_month   YYYY-MM-01, the month the nowcast is for
    asof_date      YYYY-MM-DD, the day the nowcast value was shown
    series         pce | core_pce        (PCE price index and core PCE price index, MoM % change)
    nowcast_mom    float, percent
The backtest needs the value AS OF THE TRADE DATE (the 19th and the 5th of the month after target_month), so keep
one row per day, or at least one on or just before each trade date. The final nowcast before release is not enough.
"""
import argparse
import sys
import time
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
KALSHI = "https://api.elections.kalshi.com/trade-api/v2"
ETFS = ["SPY", "XLY", "XLP", "XRT", "IEF", "TLT", "SHY", "XHB", "ITB", "IWM", "WMT", "COST"]
NOWCAST_SERIES = {"pce": "pcepi", "core_pce": "pcepilfe"}   # Cleveland Fed series -> Phase 3 base


def out_dir(root):
    d = Path(root) / "data" / "market" / date.today().isoformat()
    d.mkdir(parents=True, exist_ok=True)
    return d


# ------------------------------------------------------------------ ETFs
def _yahoo(yf, ticker, start):
    """Adjusted daily closes from Yahoo via yfinance, or None. One ticker at a time: bulk downloads fail silently
    (an empty frame) when Yahoo rate-limits, which is how the first pull on Oct 8 came back empty."""
    try:
        h = yf.Ticker(ticker).history(start=start, auto_adjust=True)
    except Exception as e:
        print(f"  {ticker}: Yahoo error ({type(e).__name__}: {str(e)[:100]})")
        return None
    if h is None or h.empty or "Close" not in h:
        return None
    s = h["Close"].copy()
    s.index = pd.DatetimeIndex(s.index).tz_localize(None).normalize()
    return s


def _stooq(ticker, start):
    """Daily closes from Stooq's free CSV download (no key), or None."""
    import io
    import requests
    try:
        r = requests.get(f"https://stooq.com/q/d/l/?s={ticker.lower()}.us&i=d", timeout=30)
    except Exception as e:
        print(f"  {ticker}: Stooq error ({type(e).__name__})")
        return None
    if r.status_code != 200 or not r.text.startswith("Date"):
        return None
    df = pd.read_csv(io.StringIO(r.text), parse_dates=["Date"]).set_index("Date")
    s = df.loc[df.index >= pd.Timestamp(start), "Close"] if "Close" in df else None
    return s if s is not None and len(s) else None


def pull_etf(root, start="2019-01-01"):
    """Daily closes for ETFS -> etf_prices.csv, plus etf_prices_sources.csv saying where each ticker came from.
    Yahoo first (dividend- and split-adjusted), Stooq for any ticker Yahoo does not return. Never writes an empty file."""
    try:
        import yfinance as yf                                   # pip install -U yfinance
    except ImportError:
        yf = None
        print("yfinance is not installed, so every ticker comes from Stooq (pip install -U yfinance to try Yahoo first)")
    cols, src = {}, {}
    for t in ETFS:
        s = _yahoo(yf, t, start) if yf is not None else None
        where = "yahoo (adjusted)"
        if s is None:
            s, where = _stooq(t, start), "stooq"
        if s is None:
            print(f"  {t}: no data from either source")
            continue
        cols[t], src[t] = s, where
        print(f"  {t}: {len(s)} days from {where}")
        time.sleep(0.5)
    if not cols:
        sys.exit("No prices downloaded from Yahoo or Stooq, so nothing was written. Run `pip install -U yfinance`, "
                 "wait a few minutes in case Yahoo is rate-limiting, and try again; paste the output above if it fails.")
    px = pd.DataFrame(cols).sort_index()
    px.index.name = "Date"
    d = out_dir(root)
    px.to_csv(d / "etf_prices.csv")
    pd.Series(src, name="source").rename_axis("ticker").to_csv(d / "etf_prices_sources.csv")
    missing = [t for t in ETFS if t not in cols]
    print(f"wrote {d / 'etf_prices.csv'}: {px.shape[0]} days x {px.shape[1]} tickers, "
          f"{px.index.min().date()} to {px.index.max().date()}" + (f"; MISSING: {', '.join(missing)}" if missing else ""))


# ------------------------------------------------------------------ Kalshi
def _get(url, params=None, quiet_404=False):
    import requests
    for attempt in range(3):
        r = requests.get(url, params=params, timeout=30)
        if r.status_code == 429:
            time.sleep(2 + 2 * attempt)
            continue
        if r.status_code == 404 and quiet_404:
            return None
        if r.status_code != 200:
            print(f"  {r.status_code} from {r.url}\n  {r.text[:300]}")
            return None
        return r.json()
    return None


def _dollars(d, key):
    """A Kalshi price in dollars. The API has used three formats: integer cents (56), a '<key>_dollars'
    field, and fixed-point dollar strings ('0.5600', used by the historical endpoints)."""
    if d is None:
        return np.nan
    if f"{key}_dollars" in d and d[f"{key}_dollars"] is not None:
        return float(d[f"{key}_dollars"])
    v = d.get(key)
    if v is None:
        return np.nan
    if isinstance(v, str):
        return float(v)                                         # dollar string
    return float(v) / 100                                       # integer cents


def kalshi_markets(series):
    rows, cursor = [], None
    for path in ("/markets", "/historical/markets"):            # older settled markets may sit under /historical
        while True:
            js = _get(KALSHI + path, {"series_ticker": series, "limit": 1000, **({"cursor": cursor} if cursor else {})})
            if not js:
                break
            rows += js.get("markets", [])
            cursor = js.get("cursor")
            if not cursor:
                break
        cursor = None
    df = pd.DataFrame(rows).drop_duplicates("ticker") if rows else pd.DataFrame()
    print(f"{series}: {len(df)} markets")
    return df


def kalshi_quotes(series, markets):
    """Daily candlesticks per market. Markets settled before Kalshi's historical cutoff are only served by
    /historical/markets/{ticker}/candlesticks, so that is tried when the live endpoint says 'not found'."""
    out, n_live, n_hist, missing = [], 0, 0, []
    for m in markets.itertuples():
        params = {"start_ts": int(pd.Timestamp(getattr(m, "open_time")).timestamp()),
                  "end_ts": int(pd.Timestamp(getattr(m, "close_time")).timestamp()), "period_interval": 1440}
        js = _get(f"{KALSHI}/series/{series}/markets/{m.ticker}/candlesticks", params, quiet_404=True)
        src = "live"
        if js is None:
            js = _get(f"{KALSHI}/historical/markets/{m.ticker}/candlesticks", params, quiet_404=True)
            src = "historical"
        if js is None:
            missing.append(m.ticker)
            continue
        n_live += src == "live"
        n_hist += src == "historical"
        for c in js.get("candlesticks", []):
            out.append({"ticker": m.ticker, "date": pd.to_datetime(c["end_period_ts"], unit="s").date(),
                        "yes_bid": _dollars(c.get("yes_bid"), "close"), "yes_ask": _dollars(c.get("yes_ask"), "close"),
                        "last": _dollars(c.get("price"), "close"), "volume": c.get("volume"),
                        "open_interest": c.get("open_interest"), "source": src})
        time.sleep(0.2)
    print(f"  quotes: {n_live} markets from the live endpoint, {n_hist} from the historical endpoint, "
          f"{len(missing)} with no data" + (f" (e.g. {', '.join(missing[:5])})" if missing else ""))
    return pd.DataFrame(out)


def target_month_of(mk):
    """Target month of each contract, read from the ticker ('KXPCECORE-26JUN-T0.3' -> 2026-06-01). Falls back to
    close month - 1 when the ticker has no month code (release delays, e.g. the 2025 shutdown, break that rule)."""
    code = mk["ticker"].str.extract(r"-(\d{2})([A-Z]{3})-")
    from_ticker = pd.to_datetime("20" + code[0] + code[1].str.title(), format="%Y%b", errors="coerce")
    fallback = (pd.to_datetime(mk["close_time"], utc=True, format="ISO8601").dt.tz_localize(None).dt.to_period("M") - 1).dt.to_timestamp()
    return from_ticker.fillna(fallback)


def pull_kalshi(root, series_list):
    d = out_dir(root)
    for s in series_list:
        mk = kalshi_markets(s)
        if mk.empty:
            continue
        keep = [c for c in ["ticker", "event_ticker", "title", "subtitle", "strike_type", "floor_strike", "cap_strike",
                            "open_time", "close_time", "result", "rules_primary"] if c in mk.columns]
        mk = mk[keep].copy()
        mk["target_month"] = target_month_of(mk)
        mk.to_csv(d / f"kalshi_{s}_markets.csv", index=False)
        q = kalshi_quotes(s, mk)
        q.to_csv(d / f"kalshi_{s}_quotes.csv", index=False)
        print(f"wrote kalshi_{s}_markets.csv ({len(mk)}) and kalshi_{s}_quotes.csv ({len(q)}) to {d}")


# ------------------------------------------------------------------ loaders used by run_phase4.py
TRADE_DAY = {"day19": 19, "day5": 5, "fsbi": 2}      # 'fsbi' = the day after FSBI's release on the 1st (spec 12.2)


def trade_date(t, date_key):
    return (pd.Timestamp(t) + pd.DateOffset(months=1)).replace(day=TRADE_DAY[date_key])


def load_nowcast(path, date_key):
    """Nowcast as of the trade date, per Phase 3 base: {base: Series indexed by target month}."""
    nc = pd.read_csv(path, parse_dates=["target_month", "asof_date"])
    missing = {"target_month", "asof_date", "series", "nowcast_mom"} - set(nc.columns)
    if missing:
        raise ValueError(f"nowcast file is missing columns {missing}")
    out = {}
    for s, base in NOWCAST_SERIES.items():
        g = nc[nc.series == s]
        vals = {}
        for t, gt in g.groupby("target_month"):
            td = trade_date(t, date_key)
            ok = gt[gt.asof_date <= td]
            if len(ok):
                vals[t] = float(ok.sort_values("asof_date")["nowcast_mom"].iloc[-1])
        out[base] = pd.Series(vals, dtype=float).sort_index()
    return out


def strike_of(mk):
    """Strike in percent, read from the ticker ('-T0.3' -> 0.3, '-TN0.1' -> -0.1). Kalshi's floor_strike field is
    blank for the Dec 2024 contracts and wrong (0.1) for PCECORE-22NOV-TN0.1, so the ticker is the reliable source."""
    m = mk["ticker"].str.extract(r"-T(N|-)?([\d.]+)$")          # '-T0.3', '-TN0.1' and '-T-0.1' (newer CPI tickers)
    return np.where(m[0].isin(["N", "-"]), -1.0, 1.0) * m[1].astype(float)


def load_kalshi(markets_csv, quotes_csv, date_key, max_age_days=5, when=None):
    """As of the close on the trade date, from the pulled files:
    bid, ask   target month x strike tables of the latest quote no older than max_age_days (staler quotes are dropped)
    when       optional {target month: date} overriding the trade-date rule (e.g. the day before each CPI release)
    outcome    target month x strike table of Kalshi's settlement (1 = YES, 0 = NO; blank if not settled)"""
    mk = pd.read_csv(markets_csv)
    mk["target_month"] = target_month_of(mk)                   # recomputed from the ticker, whatever the file says
    mk["strike"] = strike_of(mk)
    q = pd.read_csv(quotes_csv, parse_dates=["date"]).merge(mk[["ticker", "target_month", "strike"]], on="ticker")
    bid, ask = {}, {}
    for (t, k), g in q.groupby(["target_month", "strike"]):
        td = when.get(t, pd.NaT) if when is not None else trade_date(t, date_key)
        if pd.isna(td):
            continue
        g = g[(g.date <= td) & (g.date >= td - pd.Timedelta(days=max_age_days))].sort_values("date")
        if len(g):
            bid.setdefault(t, {})[round(float(k), 2)] = g["yes_bid"].iloc[-1]
            ask.setdefault(t, {})[round(float(k), 2)] = g["yes_ask"].iloc[-1]
    res = mk[mk["result"].isin(["yes", "no"])]
    outcome = res.assign(v=(res["result"] == "yes").astype(int)).pivot_table(index="target_month", columns="strike",
                                                                              values="v", aggfunc="first")
    outcome.columns = [round(float(c), 2) for c in outcome.columns]
    return pd.DataFrame(bid).T.sort_index(), pd.DataFrame(ask).T.sort_index(), outcome


def implied_mean(bid, ask):
    """Market-implied expected value of the reported (0.1-rounded) print, from the mid prices of the strike ladder.
    P(reported > k) is forced to be non-increasing in k; the mass below the lowest strike sits at that strike and
    the mass above the highest strike sits 0.1 above it."""
    mid = ((bid + ask) / 2).sort_index(axis=1)
    out = {}
    for t, row in mid.iterrows():
        r = row.dropna()
        if len(r) < 2:
            continue
        k = r.index.to_numpy(float)
        p = np.minimum.accumulate(np.clip(r.to_numpy(float), 0, 1))     # P(> k), non-increasing
        vals = np.concatenate([[k[0]], k + 0.1])                        # bins: <= k0, k_i + 0.1 ...
        probs = np.concatenate([[1 - p[0]], p[:-1] - p[1:], [p[-1]]])
        out[t] = float(np.sum(vals * probs))
    return pd.Series(out, dtype=float).sort_index()


def check_nowcast(path):
    for d in ("day19", "day5"):
        nc = load_nowcast(path, d)
        for b, s in nc.items():
            print(f"{d} {b}: {len(s)} months, {s.index.min().date() if len(s) else '-'} to "
                  f"{s.index.max().date() if len(s) else '-'}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["etf", "kalshi", "check-nowcast"])
    ap.add_argument("path", nargs="?")
    ap.add_argument("--series", action="append", default=None)
    ap.add_argument("--root", default=str(ROOT))
    a = ap.parse_args(argv)
    if a.what == "etf":
        pull_etf(a.root)
    elif a.what == "kalshi":
        pull_kalshi(a.root, a.series or ["KXPCECORE"])
    else:
        if not a.path:
            sys.exit("give the nowcast CSV path")
        check_nowcast(a.path)


if __name__ == "__main__":
    main()
