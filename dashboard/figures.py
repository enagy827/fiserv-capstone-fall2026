"""
Figures for the Phase 6 dashboard. Each function takes plain inputs and returns a Plotly figure, so the Dash app
(`dashboard/app.py`) and the static export use exactly the same charts.

Colour rules, kept the same on every tab so a colour always means the same thing:
  blue    the main arm / the model without FSBI
  orange  the FSBI arm / the model with FSBI
  grey    benchmarks (training mean, always-long, do-nothing) and reference lines
  black   the actual, published value
The oracle (trading on the actual value) is never drawn as a strategy; it only appears as lambda = 0 on the skill dial,
where it's labelled as a perfect forecast.
"""
import numpy as np
import pandas as pd
import plotly.graph_objects as go

from . import data as D

BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"
GREY, INK, MUTED, GRID, SURFACE = "#8a8983", "#0b0b0b", "#52514e", "#e6e5e0", "#fcfcfb"
FONT = "Inter, -apple-system, Segoe UI, Helvetica, Arial, sans-serif"


def _style(fig, title, ytitle=None, xtitle=None, height=380, hovermode="x unified"):
    fig.update_layout(
        title=dict(text=title, x=0, xanchor="left", font=dict(size=15, color=INK)),
        font=dict(family=FONT, size=12, color=MUTED), paper_bgcolor=SURFACE, plot_bgcolor=SURFACE,
        height=height, margin=dict(l=56, r=24, t=64, b=48), hovermode=hovermode,
        legend=dict(orientation="h", yanchor="bottom", y=1.0, xanchor="right", x=1, title=None),
        hoverlabel=dict(bgcolor="white", font=dict(family=FONT, size=12)),
    )
    fig.update_xaxes(title=xtitle, showgrid=False, linecolor=GRID, ticks="outside", tickcolor=GRID)
    fig.update_yaxes(title=ytitle, gridcolor=GRID, zeroline=True, zerolinecolor="#c9c8c2", zerolinewidth=1)
    return fig


def empty(message, height=260):
    fig = go.Figure()
    fig.add_annotation(text=message, showarrow=False, font=dict(size=13, color=MUTED), xref="paper", yref="paper",
                       x=0.5, y=0.5)
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    return _style(fig, "", height=height)


# ---------------------------------------------------------------- forecasts vs actuals

def forecast_vs_actual(panel, target_label, family):
    """Actual against the training mean and one model with and without the FSBI core."""
    if panel.empty:
        return empty("No forecasts for this combination.")
    fig = go.Figure()
    fig.add_scatter(x=panel.index, y=panel.actual, name="Actual (published)", mode="lines+markers",
                    line=dict(color=INK, width=2), marker=dict(size=5), hovertemplate="%{y:.3f}")
    if "mean" in panel:
        fig.add_scatter(x=panel.index, y=panel["mean"], name="Training mean (benchmark)", mode="lines",
                        line=dict(color=GREY, width=2, dash="dot"), hovertemplate="%{y:.3f}")
    if "without_fsbi" in panel:
        fig.add_scatter(x=panel.index, y=panel.without_fsbi, name=f"{family}, history + public data", mode="lines",
                        line=dict(color=BLUE, width=2), hovertemplate="%{y:.3f}")
    if "with_fsbi" in panel:
        fig.add_scatter(x=panel.index, y=panel.with_fsbi, name=f"{family}, + FSBI core", mode="lines",
                        line=dict(color=ORANGE, width=2, dash="dash"), hovertemplate="%{y:.3f}")
    return _style(fig, f"{target_label}: forecast vs actual (walk-forward, out of sample)", ytitle="% month over month")


def fsbi_ablation(fam, target_label):
    """RMSE of every model family with and without the FSBI core, with the training mean as a reference line."""
    if fam.empty:
        return empty("No model has both versions for this combination.")
    fam = fam.sort_values("without_fsbi", ascending=False)
    fig = go.Figure()
    for _, r in fam.iterrows():
        fig.add_scatter(x=[r.without_fsbi, r.with_fsbi], y=[r.family, r.family], mode="lines",
                        line=dict(color=GRID, width=3), showlegend=False, hoverinfo="skip")
    fig.add_scatter(x=fam.without_fsbi, y=fam.family, mode="markers", name="History + public data",
                    marker=dict(color=BLUE, size=11, line=dict(color=SURFACE, width=2)),
                    hovertemplate="%{y}: RMSE %{x:.3f}<extra>without FSBI</extra>")
    fig.add_scatter(x=fam.with_fsbi, y=fam.family, mode="markers", name="+ FSBI core",
                    marker=dict(color=ORANGE, size=14, symbol="diamond-open", line=dict(color=ORANGE, width=2)),
                    hovertemplate="%{y}: RMSE %{x:.3f}<extra>with FSBI</extra>")
    mean = fam["mean"].iloc[0]
    if pd.notna(mean):
        fig.add_vline(x=mean, line=dict(color=GREY, width=1.5, dash="dot"),
                      annotation_text=f"training mean {mean:.3f}", annotation_position="bottom right",
                      annotation_font=dict(size=11, color=MUTED))
    fig = _style(fig, f"{target_label}: does adding FSBI lower the error? (left is better)",
                 xtitle="RMSE, percentage points", height=400, hovermode="closest")
    fig.update_xaxes(showgrid=True, gridcolor=GRID, rangemode="tozero")
    fig.update_yaxes(showgrid=False, zeroline=False)
    return fig


def headline_rmse():
    """Phase 2's eight target and date combinations: history + public data, with and without the FSBI core."""
    h = D.table("00_headline").rename(columns={"Unnamed: 0": "case"}).iloc[::-1]
    fig = go.Figure()
    for _, r in h.iterrows():
        fig.add_scatter(x=[r["AR+public"], r["AR+public+FSBI"]], y=[r.case, r.case], mode="lines",
                        line=dict(color=GRID, width=3), showlegend=False, hoverinfo="skip")
    fig.add_scatter(x=h["mean"], y=h.case, mode="markers", name="Training mean",
                    marker=dict(color=GREY, size=10, symbol="line-ns", line=dict(color=GREY, width=2)),
                    hovertemplate="%{y}: RMSE %{x:.3f}<extra>training mean</extra>")
    fig.add_scatter(x=h["AR+public"], y=h.case, mode="markers", name="History + public data",
                    marker=dict(color=BLUE, size=11, line=dict(color=SURFACE, width=2)),
                    hovertemplate="%{y}: RMSE %{x:.3f}<extra>without FSBI</extra>")
    fig.add_scatter(x=h["AR+public+FSBI"], y=h.case, mode="markers", name="+ FSBI core",
                    marker=dict(color=ORANGE, size=14, symbol="diamond-open", line=dict(color=ORANGE, width=2)),
                    hovertemplate="%{y}: RMSE %{x:.3f}<extra>with FSBI</extra>")
    fig = _style(fig, "Forecast error with and without FSBI, all eight cases (left is better)",
                 xtitle="RMSE, percentage points (ridge, 36 test months; table 00_headline)", height=400,
                 hovermode="closest")
    fig.update_xaxes(showgrid=True, gridcolor=GRID, rangemode="tozero")
    fig.update_yaxes(showgrid=False, zeroline=False)
    return fig


# ---------------------------------------------------------------- FSBI indicators

def indicator_lines(pair, fsbi_label, public_label, form_label):
    if pair is None:
        return empty("FSBI time series need data/interim/monthly_national.csv (Phase 1 output, not in git). "
                     "Copy the team's data/ folder into the repo root and reload.")
    fig = go.Figure()
    fig.add_scatter(x=pair.index, y=pair.fsbi, name=f"FSBI {fsbi_label.lower()}", mode="lines",
                    line=dict(color=ORANGE, width=2), hovertemplate="%{y:.2f}%")
    fig.add_scatter(x=pair.index, y=pair.public, name=public_label, mode="lines",
                    line=dict(color=INK, width=2), hovertemplate="%{y:.2f}%")
    return _style(fig, f"FSBI {fsbi_label.lower()} and {public_label}, {form_label}", ytitle="%")


def cross_correlation(target, fsbi):
    """Correlation of FSBI at month t - k with the target at month t, with the 90% bootstrap interval (table 06)."""
    c = D.table("06_cross_correlations")
    c = c[(c.target == target) & (c.FSBI == fsbi)]
    if c.empty:
        return empty("No cross-correlation for this pair.")
    k = "k (months FSBI leads)"
    fig = go.Figure()
    for sample, colour, name in [("full", GREY, "Full sample (incl. pandemic)"),
                                 ("ex-pandemic", ORANGE, "Excluding the pandemic")]:
        s = c[c["sample"] == sample].sort_values(k)
        fig.add_scatter(x=s[k], y=s.r, name=name, mode="lines+markers", line=dict(color=colour, width=2),
                        marker=dict(size=8),
                        error_y=dict(type="data", symmetric=False, array=s.hi90 - s.r, arrayminus=s.r - s.lo90,
                                     color=colour, thickness=1, width=3),
                        customdata=s[["lo90", "hi90", "n"]],
                        hovertemplate="r = %{y:.2f} (90%: %{customdata[0]:.2f} to %{customdata[1]:.2f}, "
                                      "n = %{customdata[2]})")
    fig = _style(fig, f"Does FSBI {fsbi} lead {target}?", ytitle="correlation",
                 xtitle="months FSBI leads the target (0 = same month)")
    fig.update_xaxes(dtick=1)
    fig.update_yaxes(range=[-1, 1])
    return fig


# ---------------------------------------------------------------- trading

def strategy_returns():
    """Every scored row from Phase 5: cumulative return against its naive or historical benchmark."""
    c = D.comparison()
    c = c[c.scored].iloc[::-1]
    fig = go.Figure()
    for _, r in c.iterrows():
        fig.add_scatter(x=[r.benchmark_cum_return_pct, r.cum_return_pct], y=[r.label, r.label], mode="lines",
                        line=dict(color=GRID, width=3), showlegend=False, hoverinfo="skip")
    fig.add_scatter(x=c.benchmark_cum_return_pct, y=c.label, mode="markers", name="Naive or historical benchmark",
                    marker=dict(color=GREY, size=10, symbol="line-ns", line=dict(color=GREY, width=2)),
                    customdata=c[["benchmark"]], hovertemplate="%{x:+.1f}%<extra>%{customdata[0]}</extra>")
    is_fsbi = c.arm.str.contains("FSBI")
    for mask, colour, symbol, name in [(~is_fsbi, BLUE, "circle", "Strategy, main or rule-based arm"),
                                       (is_fsbi, ORANGE, "diamond", "Strategy, FSBI arm")]:
        s = c[mask]
        fig.add_scatter(x=s.cum_return_pct, y=s.label, mode="markers", name=name,
                        marker=dict(color=colour, size=11, symbol=symbol, line=dict(color=SURFACE, width=2)),
                        customdata=s[["sharpe", "max_drawdown_pct", "p_excess_holm", "brief_verdict"]],
                        hovertemplate="%{x:+.1f}% · Sharpe %{customdata[0]:.2f} · max drawdown %{customdata[1]:.1f}%"
                                      "<br>Holm p vs benchmark %{customdata[2]:.2f} · brief's standard: "
                                      "%{customdata[3]}<extra></extra>")
    fig = _style(fig, "Every strategy against its benchmark: cumulative return after costs",
                 xtitle="cumulative return, % (table p5_01)", height=620, hovermode="closest")
    fig.update_xaxes(showgrid=True, gridcolor=GRID, zeroline=True, zerolinecolor="#c9c8c2", ticksuffix="%")
    fig.update_yaxes(showgrid=False, zeroline=False)
    fig.update_layout(margin=dict(l=300))
    return fig


EQUITY_CHOICES = {
    "S1|day19": "Core PCE contracts vs Kalshi, day 19",
    "S1|day5": "Core PCE contracts vs Kalshi, day 5",
    "S4C|CPI MoM": "CPI contracts vs Kalshi, day 5",
    "S4C|Core CPI MoM": "Core CPI contracts vs Kalshi, day 5",
    "S3|XLY-XLP": "Sector tilt, XLY − XLP (monthly)",
    "S3|XRT-XLP": "Sector tilt, XRT − XLP (monthly)",
    "S5|retail: XRT-SPY": "Sector pair before CPI, retail: XRT − SPY",
    "S5|total: XLY-XLP": "Sector pair before CPI, total: XLY − XLP",
    "S5|construction: XHB-SPY": "Sector pair before CPI, construction: XHB − SPY",
    "S5|construction: ITB-SPY": "Sector pair before CPI, construction: ITB − SPY (robustness)",
    "TC|primary": "Selling Kalshi longshots (rule-based)",
    "TB|primary": "Earnings trade, quarterly (Jul 2022 on)",
}

EQUITY_CAPTIONS = {
    "S1": "Growth of 100 trading Kalshi core PCE contracts, one point per traded release (x is the target month), "
          "net of fees. From p4_01_trades. Blue is the main arm, orange the FSBI arm, grey the training-mean arm "
          "(the benchmark); under the fixed rule the main arm is the training mean, so they share one line.",
    "S4C": "Growth of 100 trading Kalshi CPI contracts on day 5, before the CPI release, net of fees. Returns are "
           "rebuilt from p4b_05_trades with Phase 5's contract_returns, so the last point equals p5_01. Blue is the "
           "main arm, orange the FSBI arm, grey the training-mean arm (the benchmark). Flat steps are months with no "
           "trade.",
    "S3": "Growth of 100 for the monthly consumer-vs-staples tilt, net of 5 bps per leg (p4_07). Blue is the main "
          "arm (Lasso on public data), orange the FSBI arm; the grey dotted line is where always-long the same "
          "pair ends (the benchmark).",
    "S5": "Growth of 100 for one FSBI sector pair, traded between FSBI's release and the CPI release, Jul 2022 on "
          "(p4c_01_trades). Orange is the FSBI signal; grey is always long the same pair with the same costs, "
          "Phase 5's benchmark.",
    "TC": "Growth of 100 selling YES on Kalshi longshot contracts at the primary snapshot, one point per event "
          "(rc_04_trades). Each event's P&L is taken over the $10,000 bankroll and compounded, as in p5_01 (rc_03 "
          "reports the simple sum). The rule uses no forecast, so it's drawn as the main arm; grey is doing nothing.",
    "TB": "Growth of 100 for the earnings trade, one point per quarter: the equal-weight mean of that quarter's "
          "trades, long or short by FSBI sub-sector acceleration, net of 40 bps (rb_01_events, Jul 2022 on). "
          "Orange is the FSBI signal; grey is always long the same announcements.",
}
ROLE_COLOUR = {"main": BLUE, "fsbi": ORANGE, "bench": GREY}


def equity_caption(choice):
    return EQUITY_CAPTIONS[choice.split("|")[0]]


def _rebuilt_equity(fig, kind, case):
    """Lines for S4C, S5, Track C and Track B from data.strategy_curve. Arms with identical returns share one line."""
    series = D.strategy_curve(kind, case)
    drawn = []
    for s in series:
        twin = next((d for d in drawn if np.array_equal(d["r"], s["r"])), None)
        if twin is not None:
            twin["label"] += f" = {s['label']} (identical trades)"
            continue
        drawn.append(dict(s))
    for s in drawn:
        n = len(s["x"])                                   # padded zero periods have no date: not drawn
        r = s["r"][:n]
        eq = 100 * np.cumprod(1 + r)
        bench = s["role"] == "bench"
        fig.add_scatter(x=s["x"], y=eq, name=s["label"], mode="lines+markers",
                        line=dict(color=ROLE_COLOUR[s["role"]], width=2, dash="dot" if bench else "solid"),
                        marker=dict(size=4 if bench else 5), customdata=r * 100,
                        hovertemplate="%{y:.1f} (period %{customdata:+.2f}%)")
    fig.add_hline(y=100, line=dict(color=GREY, width=1, dash="dot"))
    notes = {"S4C": "one point per release month, net of fees; x is the target month",
             "S5": "one point per trade, x is the FSBI month", "TC": "one point per event close",
             "TB": "one point per quarter"}
    return notes[kind]


def equity_curve(choice):
    """Growth of 100 for the arms of one strategy (p4_07 for the tilt, p4_01 for the core PCE contracts, and the
    Phase 5 rebuild in data.strategy_curve for the rest)."""
    kind, case = choice.split("|")
    fig = go.Figure()
    note = ""
    if kind in ("S4C", "S5", "TC", "TB"):
        note = _rebuilt_equity(fig, kind, case)
    elif kind == "S3":
        m = D.table("p4_07_sector_months")
        m = m[(m.window == "headline") & (m.pair == case)]
        for arm, colour, name in [("main", BLUE, "Main arm (Lasso, public data)"), ("FSBI", ORANGE, "FSBI arm")]:
            a = m[m.arm == arm].sort_values("t")
            eq = 100 * (1 + a.month_ret).cumprod()
            fig.add_scatter(x=pd.to_datetime(a.exit), y=eq, name=name, mode="lines+markers",
                            line=dict(color=colour, width=2), marker=dict(size=5),
                            customdata=a[["side", "month_ret"]].assign(month_ret=a.month_ret * 100),
                            hovertemplate="%{y:.1f} (side %{customdata[0]:+d}, month %{customdata[1]:+.1f}%)")
        s = D.table("p4_06_sector_summary")
        al = s[(s.window == "headline") & (s.pair == case) & s.arm.str.startswith("always long")]
        if len(al):
            end = 100 + float(al.total_return_pct.iloc[0])
            fig.add_hline(y=end, line=dict(color=GREY, width=1.5, dash="dot"),
                          annotation_text=f"always-long ends at {end:.1f}", annotation_position="bottom right",
                          annotation_font=dict(size=11, color=MUTED))
        note = "monthly rebalance, net of 5 bps per leg"
    else:
        t = D.table("p4_01_trades")
        t = t[(t.market == "kalshi") & (t.date == case)]
        arms = {a: t[t.arm == a].sort_values("t") for a in ["main", "FSBI", "mean"]}
        same = arms["main"][["t", "equity_after"]].reset_index(drop=True).equals(
            arms["mean"][["t", "equity_after"]].reset_index(drop=True))
        shown = [("main", BLUE, "Main arm = training mean" if same else "Main arm"), ("FSBI", ORANGE, "FSBI arm")]
        if not same:
            shown.append(("mean", GREY, "Training-mean arm (benchmark)"))
        for arm, colour, name in shown:
            a = arms[arm]
            fig.add_scatter(x=pd.to_datetime(a.t), y=a.equity_after / 100, name=name, mode="lines+markers",
                            line=dict(color=colour, width=2), marker=dict(size=5),
                            customdata=a[["side", "strike", "price", "won"]],
                            hovertemplate="%{y:.1f} (%{customdata[0]} >%{customdata[1]}% at %{customdata[2]:.2f}, "
                                          "won %{customdata[3]})")
        fig.add_hline(y=100, line=dict(color=GREY, width=1, dash="dot"))
        note = "one point per traded release, net of fees; x is the target month"
    return _pair_layout(_style(fig, f"{EQUITY_CHOICES[choice]}<br><sup>growth of 100; {note}</sup>",
                               ytitle="equity"))


def _pair_layout(fig):
    """Equity and drawdown sit side by side, so the legend goes under the plot instead of next to the title."""
    fig.update_layout(height=440, margin=dict(t=72, b=110),
                      legend=dict(orientation="h", yanchor="top", y=-0.16, xanchor="left", x=0))
    return fig


def drawdown_curve(choice):
    """Percent below the running peak for every line on the equity chart, from the same drawn values (start = 100,
    as in phase5.period_metrics / trading.max_drawdown), so its lowest point is p5_01's max_drawdown_pct."""
    eq = equity_curve(choice)
    fig = go.Figure()
    for t in eq.data:
        y = np.asarray(t.y, float)
        peak = np.maximum.accumulate(np.concatenate([[100.0], y]))[1:]
        dd = 100 * (y / peak - 1)
        fig.add_scatter(x=t.x, y=dd, name=t.name, mode="lines+markers",
                        line=dict(color=t.line.color, width=2, dash=t.line.dash), marker=dict(size=4),
                        hovertemplate="%{y:.1f}% below peak")
    fig.add_hline(y=0, line=dict(color=GREY, width=1, dash="dot"))
    fig = _style(fig, f"{EQUITY_CHOICES[choice]}<br><sup>drawdown: % below the line's running peak</sup>",
                 ytitle="drawdown, %")
    fig.update_yaxes(ticksuffix="%", rangemode="tozero")
    return _pair_layout(fig)


def drawdown_caption(choice):
    kind = choice.split("|")[0]
    extra = {"S3": " Always-long has no monthly path in p4_07 (only its end point), so only the arms are shown.",
             "TC": " Doing nothing never falls, so its line stays at 0."}.get(kind, "")
    return ("How far each line on the left sits below its own highest point so far, computed from the same "
            "per-period returns as the equity curve. The lowest point of each arm is its max drawdown in the "
            "Phase 5 comparison table (p5_01)." + extra)


def skill_dial(strategy, case):
    """P&L as the forecast error is scaled: lambda 0 is a perfect forecast, 1 is our model, 2 doubles the error."""
    d = D.table("p5_03_skill_dial")
    d = d[(d.strategy == strategy) & (d.case == case)]
    fig = go.Figure()
    for arm, colour, name in [("main", BLUE, "Main arm"), ("FSBI", ORANGE, "FSBI arm")]:
        a = d[d.arm == arm].sort_values("lambda")
        if a.empty:
            continue
        fig.add_scatter(x=a["lambda"], y=a.return_pct, name=name, mode="lines+markers",
                        line=dict(color=colour, width=2), marker=dict(size=8), customdata=a[["rmse"]],
                        hovertemplate="%{y:+.1f}% (forecast RMSE %{customdata[0]:.3f})")
    fig.add_vline(x=1, line=dict(color=GREY, width=1.5, dash="dot"), annotation_text="our forecast",
                  annotation_position="top", annotation_font=dict(size=11, color=MUTED))
    fig = _style(fig, f"{strategy}, {case}: return as forecast error is scaled", ytitle="cumulative return, %",
                 xtitle="λ: 0 = perfect forecast (reference only), 1 = our forecast, 2 = twice the error")
    fig.update_yaxes(ticksuffix="%")
    return fig


def monte_carlo():
    """Sector tilt Monte Carlo: the 5th to 95th percentile range, the median and the actual result (p5_02)."""
    m = D.table("p5_02_monte_carlo").copy()
    m["label"] = m.pair + " · " + m.arm + " · " + m.simulation
    m = m.iloc[::-1]
    fig = go.Figure()
    for _, r in m.iterrows():
        fig.add_scatter(x=[r.p5_pct, r.p95_pct], y=[r.label, r.label], mode="lines", showlegend=False,
                        line=dict(color=ORANGE if r.arm == "FSBI" else BLUE, width=6), opacity=0.35, hoverinfo="skip")
    fig.add_scatter(x=[None], y=[None], mode="markers", name="Median of 2,000 runs (bar: 5th to 95th pct)",
                    marker=dict(color=GREY, size=11, symbol="line-ns", line=dict(color=GREY, width=3)))
    fig.add_scatter(x=m.p50_pct, y=m.label, mode="markers", showlegend=False,
                    marker=dict(color=[ORANGE if a == "FSBI" else BLUE for a in m.arm], size=11, symbol="line-ns",
                                line=dict(color=[ORANGE if a == "FSBI" else BLUE for a in m.arm], width=3)),
                    customdata=m[["p5_pct", "p95_pct", "p_loss"]].assign(p_loss=m.p_loss * 100),
                    hovertemplate="median %{x:+.1f}% (5th %{customdata[0]:+.1f}%, 95th %{customdata[1]:+.1f}%), "
                                  "P(loss) %{customdata[2]:.0f}%<extra></extra>")
    fig.add_scatter(x=m.actual_cum_return_pct, y=m.label, mode="markers", name="Actual backtest",
                    marker=dict(color=INK, size=9, line=dict(color=SURFACE, width=2)),
                    hovertemplate="actual %{x:+.1f}%<extra></extra>")
    fig = _style(fig, "Sector tilt under forecast and market uncertainty (blue = main arm, orange = FSBI arm)",
                 xtitle="cumulative return over 24 months, %", height=480, hovermode="closest")
    fig.update_xaxes(showgrid=True, gridcolor=GRID, zeroline=True, zerolinecolor="#c9c8c2", ticksuffix="%")
    fig.update_yaxes(showgrid=False, zeroline=False)
    fig.update_layout(margin=dict(l=330))
    return fig


# ---------------------------------------------------------------- tables (plain frames; the app renders them)

def comparison_table():
    c = D.comparison()
    c = c[c.scored]
    out = pd.DataFrame({
        "Strategy": c.family, "Row": c.row, "Arm": c.arm,
        "Cum. return": c.cum_return_pct.map("{:+.1f}%".format),
        "Volatility": c.ann_vol_pct.map("{:.1f}%".format),
        "Sharpe": c.sharpe.map("{:.2f}".format), "Sortino": c.sortino.map("{:.2f}".format),
        "Max DD": c.max_drawdown_pct.map("{:.1f}%".format), "Win rate": (c.win_rate * 100).map("{:.0f}%".format),
        "Benchmark": c.benchmark_cum_return_pct.map("{:+.1f}%".format),
        "Holm p": c.p_excess_holm.map("{:.2f}".format),
        "Brief's standard": c.brief_verdict,
        "Strict standard": c.strict_verdict.str.replace("EDGE (all 5 criteria)", "passes own 5/5", regex=False),
    })
    return out


# (column in p5_01, header, kind): kind is text, int, pct (1 dp), spct (signed, 1 dp), ratio (2 dp), share (x100, 0 dp)
COMPARISON_COLUMNS = [
    ("family", "Strategy", "text"), ("row", "Case", "text"), ("arm", "Arm", "text"),
    ("periods", "Periods", "int"),
    ("cum_return_pct", "Cumulative return", "spct"),
    ("benchmark", "Benchmark", "text"),
    ("benchmark_cum_return_pct", "Benchmark return", "spct"),
    ("ann_vol_pct", "Volatility (ann.)", "pct"),
    ("sharpe", "Sharpe", "ratio"), ("sortino", "Sortino", "ratio"),
    ("max_drawdown_pct", "Max drawdown", "pct"),
    ("win_rate", "Win rate", "share"),
    ("p_excess_holm", "Holm p vs benchmark", "ratio"),
    ("brief_verdict", "Brief's standard", "text"),
    ("strict_verdict", "Own pre-set criteria", "text"),
]


def comparison_records():
    """Phase 5's scored rows for the interactive table: numbers stay numeric (so sorting is by value) and the
    rounding is done by the table's display format. Returns (columns, records) for dash_table.DataTable."""
    from dash.dash_table.Format import Format, Scheme, Sign, Symbol

    def pct(dp, sign=Sign.default):
        return Format(precision=dp, scheme=Scheme.fixed, sign=sign).symbol(Symbol.yes).symbol_suffix("%")

    fmt = {"int": Format(precision=0, scheme=Scheme.fixed), "pct": pct(1), "spct": pct(1, Sign.positive),
           "ratio": Format(precision=2, scheme=Scheme.fixed), "share": pct(0)}
    c = D.comparison()
    c = c[c.scored].copy()
    c["win_rate"] = c.win_rate * 100
    columns = []
    for col, name, kind in COMPARISON_COLUMNS:
        spec = {"id": col, "name": name}
        if kind != "text":
            spec.update(type="numeric", format=fmt[kind])
        columns.append(spec)
    keep = [col for col, _, _ in COMPARISON_COLUMNS]
    records = c[keep].astype(object).where(c[keep].notna(), None).to_dict("records")
    return columns, records


def scenario_table():
    s = D.table("p5_04_scenarios")
    s["Strategy"] = s.strategy + ", " + s.case + ", " + s.arm
    wide = s.pivot_table(index="Strategy", columns="scenario", values="cum_return_pct", sort=False)
    order = [c for c in s.scenario.unique() if c in wide.columns]
    wide = wide[order].map(lambda v: "" if pd.isna(v) else f"{v:+.1f}%")
    return wide.reset_index()


def fresh_table():
    f = D.table("p5_05_fresh")
    out = pd.DataFrame({
        "Strategy": f.strategy, "Case": f.case, "Arm": f.arm, "Target month": f.t.str[:7],
        "Trade": f.trade.fillna(f.side.map({1.0: "long", -1.0: "short"})),
        "Return": f.return_pct.map("{:+.1f}%".format), "Status": f.status,
    })
    return out
