"""
Figures for the Phase 6 dashboard. Each function takes plain inputs and returns a Plotly figure, so the Dash app
(`dashboard/app.py`) and the static export use exactly the same charts.

Colour rules, kept the same on every tab so a colour always means the same thing:
  blue    the main arm / the model without FSBI
  orange  the FSBI arm / the model with FSBI
  grey    benchmarks (training mean, always-long, do-nothing) and reference lines
  black   the actual, published value (drawn in the near-black ink colour)
Green and red are used once, for the optimistic and pessimistic PCE markers on the scenario chart, where the marker
shape (triangle up or down) says the same thing.
The oracle (trading on the actual value) is never drawn as a strategy; it only appears as lambda = 0 on the skill dial,
where it's labelled as a perfect forecast.
"""
import numpy as np
import pandas as pd
import plotly.graph_objects as go

from . import data as D

BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"
GREY, INK, MUTED, GRID, SURFACE = "#8b93a1", "#16202e", "#5a6578", "#e3e7ee", "#ffffff"
NAVY, PAGE_BG = "#0f1e36", "#f3f5f8"                      # header band and page background (see assets/style.css)
GOOD, BAD, NEUTRAL = "#1f7a4d", "#a3352b", "#5b5f6b"      # scenario markers only: optimistic, pessimistic, other
FONT = "'IBM Plex Sans', -apple-system, 'Segoe UI', Helvetica, Arial, sans-serif"


def _style(fig, title, ytitle=None, xtitle=None, height=380, hovermode="x unified"):
    fig.update_layout(
        title=dict(text=title, x=0, xanchor="left", font=dict(size=15, color=INK)),
        font=dict(family=FONT, size=12, color=MUTED), paper_bgcolor=SURFACE, plot_bgcolor=SURFACE,
        height=height, margin=dict(l=56, r=24, t=64, b=48), hovermode=hovermode,
        legend=dict(orientation="h", yanchor="bottom", y=1.0, xanchor="right", x=1, title=None),
        hoverlabel=dict(bgcolor="white", bordercolor=GRID, font=dict(family=FONT, size=12, color=INK)),
    )
    fig.update_xaxes(title=xtitle, showgrid=False, linecolor=GRID, ticks="outside", tickcolor=GRID)
    fig.update_yaxes(title=ytitle, gridcolor=GRID, zeroline=True, zerolinecolor="#c3cad6", zerolinewidth=1)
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
        fig.add_scatter(x=panel.index, y=panel["mean"], name="Using the average (benchmark)", mode="lines",
                        line=dict(color=GREY, width=2, dash="dot"), hovertemplate="%{y:.3f}")
    if "without_fsbi" in panel:
        fig.add_scatter(x=panel.index, y=panel.without_fsbi, name=f"{family}, official data and recent history", mode="lines",
                        line=dict(color=BLUE, width=2), hovertemplate="%{y:.3f}")
    if "with_fsbi" in panel:
        fig.add_scatter(x=panel.index, y=panel.with_fsbi, name=f"{family}, plus FSBI", mode="lines",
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
    fig.add_scatter(x=fam.without_fsbi, y=fam.family, mode="markers", name="Official data and recent history",
                    marker=dict(color=BLUE, size=11, line=dict(color=SURFACE, width=2)),
                    hovertemplate="%{y}: RMSE %{x:.3f}<extra>without FSBI</extra>")
    fig.add_scatter(x=fam.with_fsbi, y=fam.family, mode="markers", name="Same, plus FSBI",
                    marker=dict(color=ORANGE, size=14, symbol="diamond-open", line=dict(color=ORANGE, width=2)),
                    hovertemplate="%{y}: RMSE %{x:.3f}<extra>with FSBI</extra>")
    mean = fam["mean"].iloc[0]
    if pd.notna(mean):
        fig.add_vline(x=mean, line=dict(color=GREY, width=1.5, dash="dot"),
                      annotation_text=f"using the average {mean:.3f}", annotation_position="bottom right",
                      annotation_font=dict(size=11, color=MUTED))
    fig = _style(fig, f"{target_label}: does adding FSBI lower the error? (left is better)",
                 xtitle="RMSE, percentage points", height=400, hovermode="closest")
    fig.update_xaxes(showgrid=True, gridcolor=GRID, rangemode="tozero")
    fig.update_yaxes(showgrid=False, zeroline=False)
    return fig


def headline_rmse():
    """Phase 2's eight target and date combinations: history + public data, with and without the FSBI core."""
    h = D.table("00_headline").rename(columns={"Unnamed: 0": "case"}).iloc[::-1]
    h["case"] = h.case.map(D.case_name)
    fig = go.Figure()
    for _, r in h.iterrows():
        fig.add_scatter(x=[r["AR+public"], r["AR+public+FSBI"]], y=[r.case, r.case], mode="lines",
                        line=dict(color=GRID, width=3), showlegend=False, hoverinfo="skip")
    fig.add_scatter(x=h["mean"], y=h.case, mode="markers", name="Average-based forecast",
                    marker=dict(color=GREY, size=10, symbol="line-ns", line=dict(color=GREY, width=2)),
                    hovertemplate="%{y}: RMSE %{x:.3f}<extra>average-based forecast</extra>")
    fig.add_scatter(x=h["AR+public"], y=h.case, mode="markers", name="Official data and recent history",
                    marker=dict(color=BLUE, size=11, line=dict(color=SURFACE, width=2)),
                    hovertemplate="%{y}: RMSE %{x:.3f}<extra>without FSBI</extra>")
    fig.add_scatter(x=h["AR+public+FSBI"], y=h.case, mode="markers", name="Same, plus FSBI",
                    marker=dict(color=ORANGE, size=14, symbol="diamond-open", line=dict(color=ORANGE, width=2)),
                    hovertemplate="%{y}: RMSE %{x:.3f}<extra>with FSBI</extra>")
    fig = _style(fig, "Forecast error with and without FSBI, all eight cases (left is better)",
                 xtitle="forecast error (RMSE, percentage points; 36 test months)", height=400,
                 hovermode="closest")
    fig.update_xaxes(showgrid=True, gridcolor=GRID, rangemode="tozero")
    fig.update_yaxes(showgrid=False, zeroline=False)
    fig.update_layout(margin=dict(l=230))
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


def lead_heatmap():
    """Simple view of the lead question: year-over-year correlation of FSBI sales growth with each target, by months
    of lead, pandemic months excluded (table 06). A real lead would be darkest at one lead time; here every row is
    about the same from 1 to 6 months."""
    c = D.table("06_cross_correlations")
    k = "k (months FSBI leads)"
    c = c[(c.FSBI == "sales YoY SA") & (c["sample"] == "ex-pandemic") & c.target.str.endswith("YoY")]
    order = ["PCE spending YoY", "PCEPI YoY", "Core PCEPI YoY", "CPI YoY", "Core CPI YoY"]
    z = c.pivot_table(index="target", columns=k, values="r").reindex(order)
    names = [D.target_growth_name(t) if hasattr(D, "target_growth_name") else t for t in order]
    fig = go.Figure(go.Heatmap(
        z=z.values, x=[str(int(v)) for v in z.columns], y=names, zmin=0, zmax=1,
        colorscale=[[0, "#f3f5f8"], [1, BLUE]], text=np.round(z.values, 2), texttemplate="%{text:.2f}",
        textfont=dict(size=12), xgap=2, ygap=2, colorbar=dict(title="correlation", thickness=12),
        hovertemplate="%{y}, FSBI %{x} months earlier: r = %{z:.2f}<extra></extra>"))
    fig = _style(fig, "Correlation of FSBI sales growth with each target (year over year), by months of lead",
                 xtitle="months FSBI leads the target (0 = same month)", height=340, hovermode="closest")
    fig.update_yaxes(autorange="reversed", showgrid=False, zeroline=False)
    return fig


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
    fig = _style(fig, f"Does FSBI {D.measure_name(fsbi)} move before {D.target_growth_name(target)}?",
                 ytitle="correlation",
                 xtitle="months FSBI leads the target (0 = same month)")
    fig.update_xaxes(dtick=1)
    fig.update_yaxes(range=[-1, 1])
    return fig


# ---------------------------------------------------------------- trading

def strategy_returns():
    """Every scored row from Phase 5, grouped into the two strategy sets Fiserv asked for (before and after CPI) and
    the Oct 28 reset: cumulative return against its naive or historical benchmark. The two 'public data only (same as
    main)' rows equal their main arm exactly, so they're left out of the chart (they stay in the table)."""
    c = D.plain_comparison()
    c = c[~c.duplicate].copy()
    c["label"] = c.strategy.str.replace("Core PCE contracts on Kalshi, ", "Core PCE contracts, ", regex=False) \
        + ", " + c.arm_plain
    order = []                                             # top to bottom: a bold header per set, then its rows
    for st in D.SETS:
        order.append(f"<b>{st}</b>")
        order += list(c[c.set == st].label)
    fig = go.Figure()
    for _, r in c.iterrows():
        fig.add_scatter(x=[r.benchmark_cum_return_pct, r.cum_return_pct], y=[r.label, r.label], mode="lines",
                        line=dict(color=GRID, width=3), showlegend=False, hoverinfo="skip")
    fig.add_scatter(x=c.benchmark_cum_return_pct, y=c.label, mode="markers", name="Its naive or historical benchmark",
                    marker=dict(color=GREY, size=10, symbol="line-ns", line=dict(color=GREY, width=2)),
                    customdata=c[["benchmark_plain"]], hovertemplate="%{x:+.1f}%<extra>%{customdata[0]}</extra>")
    is_fsbi = c.arm_plain == "with FSBI"
    for mask, colour, symbol, name in [(~is_fsbi, BLUE, "circle", "Strategy without FSBI"),
                                       (is_fsbi, ORANGE, "diamond", "Strategy with FSBI")]:
        sub = c[mask]
        fig.add_scatter(x=sub.cum_return_pct, y=sub.label, mode="markers", name=name,
                        marker=dict(color=colour, size=11, symbol=symbol, line=dict(color=SURFACE, width=2)),
                        customdata=sub[["sharpe", "max_drawdown_pct", "significant", "benchmark_plain"]],
                        hovertemplate="%{x:+.1f}% · Sharpe %{customdata[0]:.2f} · max drawdown %{customdata[1]:.1f}%"
                                      "<br>benchmark: %{customdata[3]}<br>significant after allowing for the number "
                                      "of tests: %{customdata[2]}<extra></extra>")
    fig = _style(fig, "Every strategy against its benchmark: cumulative return after costs",
                 xtitle="cumulative return after costs, %", height=720, hovermode="closest")
    fig.update_xaxes(showgrid=True, gridcolor=GRID, zeroline=True, zerolinecolor="#c3cad6", ticksuffix="%")
    fig.update_yaxes(showgrid=False, zeroline=False, categoryorder="array", categoryarray=order[::-1],
                     tickfont=dict(size=12), range=[-0.6, len(order) - 0.4])
    fig.update_layout(margin=dict(l=440))
    return fig


EQUITY_CHOICES = {                                  # grouped as on the summary tab: before CPI, after CPI, other
    "S1|day5": "Before CPI · Core PCE contracts on Kalshi (day 5)",
    "S4C|CPI MoM": "Before CPI · CPI contracts on Kalshi (day 5)",
    "S4C|Core CPI MoM": "Before CPI · Core CPI contracts on Kalshi (day 5)",
    "S5|retail: XRT-SPY": "Before CPI · Sector pair: retail vs market (XRT − SPY)",
    "S5|total: XLY-XLP": "Before CPI · Sector pair: consumer discretionary vs staples (XLY − XLP)",
    "S5|construction: XHB-SPY": "Before CPI · Sector pair: homebuilders vs market (XHB − SPY)",
    "S5|construction: ITB-SPY": "Before CPI · Sector pair: homebuilders vs market (ITB − SPY, robustness)",
    "S1|day19": "After CPI · Core PCE contracts on Kalshi (day 19)",
    "S3|XLY-XLP": "After CPI · Sector tilt: consumer discretionary vs staples (XLY − XLP)",
    "S3|XRT-XLP": "After CPI · Sector tilt: retail vs staples (XRT − XLP)",
    "TC|primary": "Other · Selling long-shot contracts on Kalshi (no forecast)",
    "TB|primary": "Other · Earnings trade on FSBI sub-sector trends (quarterly)",
}

EQUITY_CAPTIONS = {
    "S1": "Growth of 100 trading Kalshi core PCE contracts, one point per traded release (x is the target month), "
          "net of fees. From p4_01_trades. Blue is the main arm, orange the FSBI arm, grey the training-mean arm "
          "(the benchmark). Without FSBI, the model for core PCE is simply the average, so those two share one line.",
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
        for arm, colour, name in [("main", BLUE, "Without FSBI (public data only)"), ("FSBI", ORANGE, "With FSBI")]:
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
        shown = [("main", BLUE, "Without FSBI = average-based forecast (the benchmark)" if same else "Without FSBI"),
                 ("FSBI", ORANGE, "With FSBI")]
        if not same:
            shown.append(("mean", GREY, "Average-based forecast (benchmark)"))
        for arm, colour, name in shown:
            a = arms[arm]
            fig.add_scatter(x=pd.to_datetime(a.t), y=a.equity_after / 100, name=name, mode="lines+markers",
                            line=dict(color=colour, width=2), marker=dict(size=5),
                            customdata=a[["side", "strike", "price", "won"]],
                            hovertemplate="%{y:.1f} (%{customdata[0]} >%{customdata[1]}% at %{customdata[2]:.2f}, "
                                          "won %{customdata[3]})")
        fig.add_hline(y=100, line=dict(color=GREY, width=1, dash="dot"))
        note = "one point per traded release, net of fees; x is the target month"
    return _pair_layout(_style(fig, f"{EQUITY_CHOICES[choice].split(' · ', 1)[1]}<br><sup>growth of 100; {note}</sup>",
                               ytitle="equity"))


def _pair_layout(fig):
    """Equity and drawdown sit side by side, so the legend goes under the plot instead of next to the title."""
    fig.update_layout(height=440, margin=dict(t=72, b=110),
                      legend=dict(orientation="h", yanchor="top", y=-0.16, xanchor="left", x=0))
    fig.update_xaxes(nticks=8, tickangle=0)               # quarter labels (Track B) otherwise rotate into the legend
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
    fig = _style(fig, f"{EQUITY_CHOICES[choice].split(' · ', 1)[1]}<br><sup>drawdown: % below the line's running peak</sup>",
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


def skill_dial(strategy, case, height=380):
    """P&L as the forecast error is scaled: 0 is a perfect forecast (a reference, never a result), 1 is our model,
    2 doubles the error (table p5_03)."""
    d = D.table("p5_03_skill_dial")
    d = d[(d.strategy == strategy) & (d.case == case)]
    fig = go.Figure()
    for arm, colour, name in [("main", BLUE, "Without FSBI"), ("FSBI", ORANGE, "With FSBI")]:
        a = d[d.arm == arm].sort_values("lambda")
        if a.empty:
            continue
        fig.add_scatter(x=a["lambda"], y=a.return_pct, name=name, mode="lines+markers",
                        line=dict(color=colour, width=2), marker=dict(size=8), customdata=a[["rmse"]],
                        hovertemplate="%{y:+.1f}% (forecast RMSE %{customdata[0]:.3f})")
    fig.add_vline(x=1, line=dict(color=GREY, width=1.5, dash="dot"), annotation_text="our forecast",
                  annotation_position="top", annotation_font=dict(size=11, color=MUTED))
    title = D.DIAL_NAMES.get((strategy, case), f"{strategy}, {case}")
    fig = _style(fig, f"{title}: return as the forecast gets better or worse", ytitle="cumulative return, %",
                 xtitle="forecast error relative to ours: 0 = perfect (reference only), 1 = ours, 2 = twice ours",
                 height=height)
    fig.update_xaxes(tickvals=[0, 0.25, 0.5, 0.75, 1, 1.25, 1.5, 2],
                     ticktext=["0", "¼", "½", "¾", "1", "1¼", "1½", "2"])
    fig.update_yaxes(ticksuffix="%")
    return fig


def monte_carlo():
    """Sector tilt Monte Carlo: the 5th to 95th percentile range, the median and the actual result (p5_02)."""
    m = D.table("p5_02_monte_carlo").copy()
    sims = {"PCE forecast uncertainty": "forecast noise", "forecast uncertainty + market volatility":
            "forecast noise + market swings", "market volatility": "market swings"}
    m["label"] = m.pair.str.replace("-", " − ") + ", " + m.arm.map({"main": "without FSBI", "FSBI": "with FSBI"}) \
        + ": " + m.simulation.map(sims)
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
    fig = _style(fig, "Sector tilt: range of outcomes under forecast noise and market swings",
                 xtitle="cumulative return over 24 months, %", height=480, hovermode="closest")
    fig.update_xaxes(showgrid=True, gridcolor=GRID, zeroline=True, zerolinecolor="#c3cad6", ticksuffix="%")
    fig.update_yaxes(showgrid=False, zeroline=False)
    fig.update_layout(margin=dict(l=330))
    return fig


# ---------------------------------------------------------------- tables (plain frames; the app renders them)

def comparison_table():
    """The comparison as a plain table for the static export: the eight columns the app shows by default."""
    c = D.plain_comparison()
    return pd.DataFrame({
        "Window": c.window,
        "Strategy": c.strategy, "Signal": c.arm_plain,
        "Return": c.cum_return_pct.map("{:+.1f}%".format),
        "Benchmark": c.benchmark_plain + " " + c.benchmark_cum_return_pct.map("({:+.1f}%)".format),
        "Sharpe": c.sharpe.map("{:.2f}".format), "Max drawdown": c.max_drawdown_pct.map("{:.1f}%".format),
        "Win rate": (c.win_rate * 100).map("{:.0f}%".format),
        "Beats benchmark by more than luck?": c.significant, "Own pre-set criteria": c.own_criteria,
    })


# (column, header, kind, shown by default): kind is text, int, pct (1 dp), spct (signed, 1 dp), ratio (2 dp),
# share (x100, 0 dp). Hidden columns can be switched on with the table's "Toggle columns" button.
COMPARISON_COLUMNS = [
    ("window", "Window", "text", True), ("strategy", "Strategy", "text", True), ("arm_plain", "Signal", "text", True),
    ("cum_return_pct", "Return after costs", "spct", True),
    ("benchmark_plain", "Benchmark", "text", True),
    ("benchmark_cum_return_pct", "Benchmark return", "spct", True),
    ("sharpe", "Sharpe", "ratio", True), ("max_drawdown_pct", "Max drawdown", "pct", True),
    ("win_rate", "Win rate", "share", True),
    ("significant", "Beats benchmark by more than luck?", "text", True),
    ("own_criteria", "Own pre-set criteria", "text", True),
    ("periods", "Periods", "int", False), ("ann_vol_pct", "Volatility (annual)", "pct", False),
    ("sortino", "Sortino", "ratio", False), ("win_loss_ratio", "Win/loss ratio", "ratio", False),
    ("payoff_ratio", "Payoff ratio", "ratio", False), ("family", "Internal name", "text", False),
]


def comparison_records():
    """Phase 5's scored rows for the interactive table: numbers stay numeric (so sorting is by value) and the
    rounding is done by the table's display format. Returns (columns, records, hidden column ids)."""
    from dash.dash_table.Format import Format, Scheme, Sign, Symbol

    def pct(dp, sign=Sign.default):
        return Format(precision=dp, scheme=Scheme.fixed, sign=sign).symbol(Symbol.yes).symbol_suffix("%")

    fmt = {"int": Format(precision=0, scheme=Scheme.fixed), "pct": pct(1), "spct": pct(1, Sign.positive),
           "ratio": Format(precision=2, scheme=Scheme.fixed), "share": pct(0)}
    c = D.plain_comparison()
    c["win_rate"] = c.win_rate * 100
    columns = []
    for col, name, kind, _ in COMPARISON_COLUMNS:
        spec = {"id": col, "name": name, "hideable": True}
        if kind != "text":
            spec.update(type="numeric", format=fmt[kind])
        columns.append(spec)
    keep = [col for col, _, _, _ in COMPARISON_COLUMNS]
    records = c[keep].astype(object).where(c[keep].notna(), None).to_dict("records")
    hidden = [col for col, _, _, shown in COMPARISON_COLUMNS if not shown]
    return columns, records, hidden


def scenario_table():
    s = D.table("p5_04_scenarios").copy()
    s["Strategy"] = [D.DIAL_NAMES.get((a, b), f"{a}, {b}") for a, b in zip(s.strategy, s.case)]
    s["Strategy"] = s.Strategy + ", " + s.arm.map({"main": "without FSBI", "FSBI": "with FSBI"})
    s["scenario"] = s.scenario.map(lambda v: "Base case" if v == "base" else D.SCENARIO_LABELS.get(v, v))
    wide = s.pivot_table(index="Strategy", columns="scenario", values="cum_return_pct", sort=False)
    order = [c for c in s.scenario.unique() if c in wide.columns]
    wide = wide[order].map(lambda v: "" if pd.isna(v) else f"{v:+.1f}%")
    return wide.reset_index()


def fresh_table():
    f = D.table("p5_05_fresh")
    arms = {"main": "without FSBI", "FSBI": "with FSBI", "mean": "average-based forecast",
            "always long (benchmark)": "always long (benchmark)"}
    out = pd.DataFrame({
        "Strategy": [D.DIAL_NAMES.get((a, b), f"{a}, {b}") for a, b in zip(f.strategy, f.case)],
        "Signal": f.arm.map(arms).fillna(f.arm),
        "Data month": pd.to_datetime(f.t).dt.strftime("%b %Y"),
        "Trade": [D.fresh_trade(t, sd) for t, sd in zip(f.trade, f.side)],
        "Return": f.return_pct.map("{:+.1f}%".format),
        "Status": f.status.str.replace(r"open, marked to (\S+) \(stops not applied\)", r"still open (valued \1)",
                                       regex=True),
    })
    return out


# ---------------------------------------------------------------- key factors (forecasts tab)

def key_factors(info, f, target_label, date_label):
    """The columns Lasso keeps for one target and forecast date, with standardised coefficients (table p3_09).
    Blue bars are public data or the target's own history; orange bars are FSBI columns."""
    if info is None:
        return empty("This view covers the PCE targets only: Phase 3 ran it for PCE, not CPI.")
    if f.empty:
        return empty(f"Before CPI is out, the model keeps none of the {info['n_candidates']} candidate "
                     "columns: its forecast is simply the average. No public or FSBI column carries usable signal "
                     "this early in the month.")
    f = f.iloc[::-1]
    fig = go.Figure()
    for mask, colour, name in [(~f.fsbi, BLUE, "Public data or the target's own history"),
                               (f.fsbi, ORANGE, "FSBI column")]:
        s = f[mask]
        if s.empty:
            continue
        fig.add_bar(x=s.coef, y=s.label, orientation="h", name=name, marker=dict(color=colour, cornerradius=3),
                    width=0.55, text=s.coef.map("{:+.3f}".format), textposition="outside",
                    textfont=dict(color=MUTED, size=12), cliponaxis=False,
                    customdata=s[["column"]],
                    hovertemplate="%{y}<br>coefficient %{x:+.3f} pp per 1 SD<extra>%{customdata[0]}</extra>")
    shown = len(f)
    listed = "all" if info["n_kept"] == shown else f"the {shown} largest"
    fig = _style(fig, f"{D.TARGET_PLAIN.get(target_label, target_label)}: what the forecast is built from"
                      f"<br><sup>the model keeps {info['n_kept']} of "
                      f"{info['n_candidates']} candidate columns; {listed} shown</sup>",
                 xtitle="effect on the forecast, pp per 1 standard deviation of the column", height=150 + 44 * shown,
                 hovermode="closest")
    fig.update_xaxes(showgrid=True, gridcolor=GRID, zeroline=True, zerolinecolor="#c3cad6")
    fig.update_yaxes(showgrid=False, zeroline=False, categoryorder="array", categoryarray=list(f.label))
    fig.update_yaxes(range=[-0.7, shown - 0.3])               # keeps a single bar from filling the plot
    span = float(f.coef.abs().max())
    fig.update_xaxes(range=[min(0, float(f.coef.min())) - 0.22 * span, float(f.coef.max()) + 0.22 * span])
    fig.update_layout(margin=dict(l=330, t=78), showlegend=True, bargap=0.3)
    return fig


def key_factors_caption(info, f):
    if info is None or f is None:
        return ""
    base = (f"One Lasso fit on all {info['n_rows']} labelled months outside the pandemic, choosing among every "
            "public and FSBI column available on the forecast date (table p3_09). It describes what the model "
            "leans on; it isn't an out-of-sample test. Coefficients are on standardised columns, so bar lengths "
            "are comparable.")
    if "fsbi_implied_mom_sa" in info["fsbi_kept"]:
        base += (" The FSBI implied price index is FSBI's nominal sales divided by its real sales, and the real "
                 "index is deflated with CPI, so this column largely repeats CPI: it isn't independent FSBI signal.")
    elif not f.empty and not info["fsbi_kept"]:
        base += " No FSBI column is kept."
    return base


# ---------------------------------------------------------------- predictor vs target relationships (FSBI tab)

def relationship_scatter(pair, fsbi_label, public_label, form_label, lead):
    """Each month as a point: FSBI growth (optionally k months earlier) against the public series' growth, with a
    least-squares line and the plain correlation. Descriptive only; computed here from monthly_national.csv."""
    if pair is None:
        return empty("The scatter needs data/interim/monthly_national.csv (Phase 1 output, not in git). "
                     "Copy the team's data/ folder into the repo root and reload.")
    if len(pair) < 3:
        return empty("Too few months with both values for this combination.")
    fig = go.Figure()
    for mask, colour, name in [(~pair.pandemic, ORANGE, "Month"), (pair.pandemic, GREY, "Pandemic month (Mar 2020 to Dec 2021)")]:
        s = pair[mask]
        if s.empty:
            continue
        fig.add_scatter(x=s.fsbi, y=s.public, mode="markers", name=name,
                        marker=dict(color=colour, size=9, opacity=0.85, line=dict(color=SURFACE, width=1.5)),
                        customdata=s.index.strftime("%b %Y"),
                        hovertemplate="%{customdata}<br>FSBI %{x:.2f}% · " + public_label + " %{y:.2f}%<extra></extra>")
    x, y = pair.fsbi.to_numpy(float), pair.public.to_numpy(float)
    r = float(np.corrcoef(x, y)[0, 1])
    slope, intercept = np.polyfit(x, y, 1)
    xs = np.array([x.min(), x.max()])
    fig.add_scatter(x=xs, y=intercept + slope * xs, mode="lines", name="Least-squares line",
                    line=dict(color=INK, width=1.5, dash="dot"), hoverinfo="skip")
    when = "same month" if lead == 0 else f"FSBI {lead} month{'s' if lead > 1 else ''} earlier"
    fig = _style(fig, f"FSBI {fsbi_label.lower()} against {public_label}, {when}<br><sup>correlation r = {r:+.2f} "
                      f"over {len(pair)} months (descriptive, no controls)</sup>",
                 xtitle=f"FSBI {fsbi_label.lower()}, {form_label}", ytitle=f"{public_label}, % growth",
                 height=440, hovermode="closest")
    fig.update_xaxes(showgrid=True, gridcolor=GRID, zeroline=True, zerolinecolor="#c3cad6", ticksuffix="%")
    fig.update_yaxes(ticksuffix="%")
    fig.update_layout(margin=dict(t=78))
    return fig


def partial_correlation(pc, target_label, date_label):
    """Table 07: FSBI's correlation with a target as controls are added, with 90% bootstrap intervals. The point of
    the chart is the right-hand group: what is left of FSBI once the target's own lags and public data are known."""
    if pc.empty:
        return empty("No partial correlations for this target and date.")
    order = ["none", "AR", "AR + public"]
    names = {"none": "FSBI on its own", "AR": "After the target's recent history",
             "AR + public": "After recent history and official data"}
    shades = {"sales MoM SA": ORANGE, "txn MoM SA": "#b8481c", "sales YoY NSA": "#f3a37f"}
    symbols = {"sales MoM SA": "circle", "txn MoM SA": "diamond", "sales YoY NSA": "square"}
    fig = go.Figure()
    measures = list(pc.FSBI.unique())
    for i, m in enumerate(measures):
        s = pc[pc.FSBI == m].set_index("controls").reindex(order).dropna(subset=["r"])
        xpos = [order.index(c) + (i - (len(measures) - 1) / 2) * 0.2 for c in s.index]
        fig.add_scatter(x=xpos, y=s.r, mode="markers", name=f"FSBI {D.measure_name(m)}", meta=m,
                        marker=dict(color=shades.get(m, ORANGE), size=11, symbol=symbols.get(m, "circle"),
                                    line=dict(color=SURFACE, width=1.5)),
                        error_y=dict(type="data", symmetric=False, array=s.hi90 - s.r, arrayminus=s.r - s.lo90,
                                     color=shades.get(m, ORANGE), thickness=1.5, width=4),
                        customdata=np.column_stack([s.lo90, s.hi90, s.n, [names[c] for c in s.index]]),
                        hovertemplate="%{customdata[3]}<br>r = %{y:+.2f} (90%: %{customdata[0]} to "
                                      "%{customdata[1]}, n = %{customdata[2]})")
    fig = _style(fig, f"FSBI and {D.TARGET_PLAIN.get(target_label, target_label)}: what is left once public "
                      "data is known",
                 ytitle="correlation with the target (90% range)", height=420, hovermode="closest")
    fig.update_xaxes(tickmode="array", tickvals=[0, 1, 2], ticktext=[names[c] for c in order], range=[-0.5, 2.5])
    fig.update_yaxes(range=[-0.8, 0.8])
    return fig


# ---------------------------------------------------------------- scenarios (trading tab)

def scenario_chart(group, metric="cum_return_pct"):
    """Base case against the scenarios of one group for every strategy, case and arm in p5_04. For the PCE group
    the optimistic and pessimistic cases sit either side of the base; rows a scenario doesn't apply to show only
    their base value."""
    scenarios = D.SCENARIO_GROUPS[group]
    f = D.scenario_frame(scenarios, metric).iloc[::-1]
    unit = "%" if metric != "sharpe" else ""
    fmt = "%{x:+.1f}%" if metric == "cum_return_pct" else ("%{x:.1f}%" if metric == "max_drawdown_pct" else "%{x:.2f}")
    fig = go.Figure()
    for _, r in f.iterrows():
        vals = [r["base"]] + [r[s] for s in scenarios if pd.notna(r[s])]
        fig.add_scatter(x=[min(vals), max(vals)], y=[r.label, r.label], mode="lines", showlegend=False,
                        line=dict(color=GRID, width=3), hoverinfo="skip")
    symbols = ["triangle-up", "triangle-down", "square", "diamond", "cross"]
    if group == "PCE forecast accuracy":                  # optimistic green, pessimistic red; shape says it too
        palette = list(zip(symbols, [GOOD, BAD]))
    else:
        palette = [(sym, NEUTRAL) for sym in symbols]
    for sc, (symbol, colour) in zip(scenarios, palette):
        s = f[f[sc].notna()]
        if s.empty:
            continue
        fig.add_scatter(x=s[sc], y=s.label, mode="markers", name=D.SCENARIO_LABELS[sc],
                        marker=dict(color=colour, size=15, symbol=symbol, line=dict(color=SURFACE, width=1.5)),
                        customdata=s[["base"]],
                        hovertemplate=f"{fmt} (base " + fmt.replace("%{x", "%{customdata[0]") + ")<extra>"
                                      + D.SCENARIO_LABELS[sc] + "</extra>")
    for arm, colour, name in [("main", BLUE, "Base case, main arm"), ("FSBI", ORANGE, "Base case, FSBI arm")]:
        s = f[f.arm == arm]                                # drawn last so a scenario that equals the base can't hide it
        fig.add_scatter(x=s["base"], y=s.label, mode="markers", name=name,
                        marker=dict(color=colour, size=10, line=dict(color=SURFACE, width=2)),
                        hovertemplate=f"base {fmt}<extra></extra>")
    fig = _style(fig, f"{group}: {D.SCENARIO_METRICS[metric].split(',')[0].lower()} in each scenario against the "
                      "base case", xtitle=f"{D.SCENARIO_METRICS[metric]} (table p5_04)", height=470,
                 hovermode="closest")
    fig.update_xaxes(showgrid=True, gridcolor=GRID, zeroline=True, zerolinecolor="#c3cad6", ticksuffix=unit)
    fig.update_yaxes(showgrid=False, zeroline=False)
    fig.update_layout(margin=dict(l=270, b=120),
                      legend=dict(orientation="h", yanchor="top", y=-0.2, xanchor="left", x=-0.3))
    return fig


SCENARIO_CAPTIONS = {
    "PCE forecast accuracy": "What a better or worse PCE forecast would have earned, with the market and every "
                             "rule unchanged: Phase 5 halves each forecast error (optimistic) or makes it 50% "
                             "larger (pessimistic). Green triangles are the optimistic case, red the pessimistic.",
    "Trading costs": "The same trades at higher or lower costs. Fee and spread scenarios apply to the Kalshi "
                     "contracts, costs per leg to the sector tilt; a row shows only its base value where a scenario "
                     "doesn't apply.",
    "Risk controls": "The sector tilt with its stop-loss and trailing stop turned off, and at half its volatility "
                     "target. The contracts have no stops (they're held to settlement), so they show only the base.",
}
