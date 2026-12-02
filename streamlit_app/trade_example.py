"""
"How a trade works": one real Kalshi trade from the backtest, followed from forecast to settlement, then the whole run.

Everything shown is read from reports/tables/p4_01_trades.csv (Phase 4, fixed models, Nov 8 re-run): the after-CPI
core PCE contracts on Kalshi (day 19), FSBI arm, with the average-based arm as its benchmark. Nothing here is a new
result. The bell curve is drawn from the trade's own forecast and scale; its degrees of freedom are the value that
reproduces the stored probability (trading.prob_above), so the shaded area equals model_prob in the table.
"""
from functools import lru_cache

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from scipy import optimize, stats

from fsbi_core import data as D
from fsbi_core import figures as F

EXAMPLE_MONTH = "2025-05-01"          # target month of the worked example (May 2025, traded Jun 19, 2025)
START_CASH = 10_000


@lru_cache(maxsize=None)
def trades(arm="FSBI"):
    t = D.table("p4_01_trades")
    t = t[(t.market == "kalshi") & (t.date == "day19") & (t.arm == arm)].copy()
    t["t"] = pd.to_datetime(t["t"])
    return t.sort_values("t").reset_index(drop=True)


def reported(y):
    """The value as first reported, rounded half-up to one decimal (trading.settle)."""
    return float(np.floor(y / 0.1 + 0.5 + 1e-9) * 0.1)


@lru_cache(maxsize=None)
def example():
    r = trades().set_index("t").loc[pd.Timestamp(EXAMPLE_MONTH)]
    k, mu, s, p = float(r.strike), float(r.forecast), float(r.scale), float(r.model_prob)
    z = (k + 0.05 - mu) / s
    try:
        dof = optimize.brentq(lambda d: stats.t.sf(z, d) - p, 1.0, 500.0)
    except ValueError:
        dof = 30.0
    t = pd.Timestamp(EXAMPLE_MONTH)
    trade_day = (t + pd.DateOffset(months=1)).replace(day=19)
    fee_per = float(r.fee) / float(r.contracts)
    return {
        "month": t.strftime("%B %Y"), "month_short": t.strftime("%b %Y"),
        "trade_day": f"{trade_day:%B} {trade_day.day}, {trade_day.year}", "next_month": trade_day.strftime("%B"),
        "strike": k, "side": r.side, "forecast": mu, "scale": s, "dof": dof,
        "prob": p, "price": float(r.price), "fair": float(r.market_fair_yes), "edge": float(r.edge),
        "contracts": int(r.contracts), "cost": float(r.cost), "fee": float(r.fee), "fee_per": fee_per,
        "won": bool(r.won), "pnl": float(r.pnl), "actual": float(r.actual), "reported": reported(float(r.actual)),
        "payout": float(r.contracts) * (1.0 if r.won else 0.0),
    }


def run_numbers():
    f, m = trades("FSBI"), trades("mean")
    p5 = D.table("p5_01_comparison")
    row = p5[(p5.family.str.startswith("S1")) & (p5.row == "day19") & (p5.arm == "FSBI")].iloc[0]
    h = D.headline_counts()
    return {
        "n": len(f), "wins": int(f.won.sum()), "losses": int((1 - f.won).sum()),
        "end": float(f.equity_after.iloc[-1]), "ret": (float(f.equity_after.iloc[-1]) / START_CASH - 1) * 100,
        "bench_end": float(m.equity_after.iloc[-1]),
        "bench_ret": (float(m.equity_after.iloc[-1]) / START_CASH - 1) * 100,
        "first": f.t.iloc[0].strftime("%b %Y"), "last": f.t.iloc[-1].strftime("%b %Y"),
        "holm_p": float(row.p_excess_holm), "p5_ret": float(row.cum_return_pct),
        "kalshi_rmse": h["kalshi_rmse"], "our_rmse": h["our_rmse"],
        "best_win": float(f.pnl.max()), "worst_loss": float(f.pnl.min()),
    }


# ---------------------------------------------------------------- figures

def _base(fig, title, height=330, **kw):
    return F._style(fig, title, height=height, **kw)


def fig_question():
    """The contract question as a simple number line: where 'above 0.1%' starts once rounding is allowed for."""
    e = example()
    fig = go.Figure()
    for v in np.round(np.arange(0.0, 0.41, 0.1), 1):
        win = v > e["strike"] + 1e-9
        fig.add_trace(go.Scatter(x=[v], y=[0], mode="markers+text", text=[f"{v:.1f}%"], textposition="top center",
                                 marker=dict(size=26, color=F.ORANGE if win else F.GRID,
                                             line=dict(color="white", width=2)),
                                 textfont=dict(size=14, color=F.INK), hoverinfo="skip", showlegend=False))
    fig.add_annotation(x=0.05, y=-0.55, text="NO pays $1", showarrow=False, font=dict(size=13, color=F.MUTED))
    fig.add_annotation(x=0.3, y=-0.55, text="YES pays $1", showarrow=False, font=dict(size=13, color=F.ORANGE))
    fig.add_vline(x=e["strike"] + 0.05, line=dict(color=F.INK, width=1.5, dash="dot"))
    fig = _base(fig, f"Possible official results for {e['month']} core PCE (as reported, one decimal)", height=230,
                hovermode=False)
    fig.update_xaxes(visible=False, range=[-0.06, 0.46])
    fig.update_yaxes(visible=False, range=[-0.9, 0.9])
    return fig


def fig_distribution():
    e = example()
    x = np.linspace(e["forecast"] - 4.2 * e["scale"], e["forecast"] + 4.2 * e["scale"], 400)
    y = stats.t.pdf((x - e["forecast"]) / e["scale"], e["dof"]) / e["scale"]
    cut = e["strike"] + 0.05
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x, y=y, mode="lines", line=dict(color=F.ORANGE, width=2.5), hoverinfo="skip",
                             name="our range of likely results"))
    m = x >= cut
    fig.add_trace(go.Scatter(x=np.r_[cut, x[m], x[m][-1]], y=np.r_[0, y[m], 0], fill="toself", mode="none",
                             fillcolor="rgba(235,104,52,0.28)", hoverinfo="skip",
                             name=f"rounds to above {e['strike']:.1f}%: {e['prob']:.0%}"))
    fig.add_vline(x=e["forecast"], line=dict(color=F.ORANGE, width=1.5),
                  annotation_text=f"our forecast {e['forecast']:.2f}%", annotation_position="top right",
                  annotation_yshift=-28)
    fig.add_vline(x=cut, line=dict(color=F.INK, width=1.5, dash="dot"),
                  annotation_text=f"{cut:.2f}% (rounds up to {e['strike'] + 0.1:.1f}%)",
                  annotation_position="bottom left")
    fig = _base(fig, f"Our forecast for {e['month']} core PCE, as a range of likely results", xtitle="monthly change, %",
                hovermode=False)
    fig.update_yaxes(visible=False)
    fig.update_xaxes(ticksuffix="%")
    fig.update_layout(legend=dict(orientation="h", yanchor="top", y=-0.28, xanchor="left", x=0))
    fig.update_layout(height=370, margin=dict(b=90))
    return fig


def fig_price():
    e = example()
    labels = ["Kalshi's price for YES", "Our estimated chance"]
    vals = [e["price"] * 100, e["prob"] * 100]
    fig = go.Figure(go.Bar(y=labels, x=vals, orientation="h", marker_color=[F.GREY, F.ORANGE],
                           text=[f"{e['price'] * 100:.0f}¢", f"{e['prob'] * 100:.0f}%"], textposition="outside",
                           textfont=dict(size=15, color=F.INK), hoverinfo="skip", width=0.55))
    fig = _base(fig, f"Is YES (above {e['strike']:.1f}%) cheap?", height=240, hovermode=False)
    fig.update_xaxes(range=[0, 100], ticksuffix="", title="cents per $1 contract  /  chance in %")
    fig.update_yaxes(showgrid=False, zeroline=False, tickfont=dict(size=14, color=F.INK))
    return fig


def fig_equity():
    f, m = trades("FSBI"), trades("mean")
    e = example()
    fig = go.Figure()
    for df, name, colour, dash in [(m, "Average-based forecast (benchmark)", F.GREY, "dot"),
                                   (f, "With FSBI (the strategy we followed)", F.ORANGE, "solid")]:
        x = [df.t.iloc[0] - pd.DateOffset(months=1)] + list(df.t)
        y = [START_CASH] + list(df.equity_after)
        fig.add_trace(go.Scatter(x=x, y=y, mode="lines+markers", name=name, line=dict(color=colour, width=2.5,
                                                                                     dash=dash),
                                 marker=dict(size=6), hovertemplate="%{x|%b %Y}: $%{y:,.0f}<extra></extra>"))
    ex = f[f.t == pd.Timestamp(EXAMPLE_MONTH)].iloc[0]
    fig.add_annotation(x=ex.t, y=ex.equity_after, text=f"our example: +${e['pnl']:,.0f}", showarrow=True,
                       arrowhead=2, ax=0, ay=-46, font=dict(size=13, color=F.INK), bgcolor="white",
                       bordercolor=F.ORANGE)
    fig.add_hline(y=START_CASH, line=dict(color=F.GREY, width=1, dash="dot"))
    fig = _base(fig, "Account value, one point per monthly trade (starting at $10,000)", height=380,
                xtitle="data month traded")
    fig.update_yaxes(tickprefix="$", tickformat=",.0f")
    return fig


def fig_pnl():
    f = trades("FSBI")
    colours = [F.ORANGE if w else "#f3c3ad" for w in f.won]
    fig = go.Figure(go.Bar(x=f.t, y=f.pnl, marker_color=colours,
                           hovertemplate="%{x|%b %Y}: %{y:+$,.0f}<extra></extra>"))
    fig = _base(fig, "Profit or loss on each trade (dark = won, light = lost)", height=260, xtitle="data month traded")
    fig.update_yaxes(tickprefix="$")
    return fig
