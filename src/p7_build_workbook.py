"""
Builds reports/FSBI_forecast_and_trade_errors.xlsx from the p7_* tables (run src/p7_error_tables.py first).

The month-by-month sheet holds the inputs (forecast and actual monthly change, and the YoY base); the YoY values,
errors and every summary number are Excel formulas on them, so the workbook shows its own working.

    python src/p7_build_workbook.py
"""
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "reports" / "tables"
OUT = ROOT / "reports" / "FSBI_forecast_and_trade_errors.xlsx"

FONT = "Arial"
HEAD = Font(name=FONT, bold=True, color="FFFFFF")
HEAD_FILL = PatternFill("solid", fgColor="0F1E36")
BODY = Font(name=FONT)
INPUT = Font(name=FONT, color="0000FF")
BOLD = Font(name=FONT, bold=True)
BEST = PatternFill("solid", fgColor="FDF1D8")
THIN = Border(bottom=Side(style="thin", color="E3E7EE"))
WRAP = Alignment(wrap_text=True, vertical="top")


def header(ws, row, names, widths):
    for j, (n, w) in enumerate(zip(names, widths), 1):
        c = ws.cell(row=row, column=j, value=n)
        c.font, c.fill, c.alignment = HEAD, HEAD_FILL, Alignment(wrap_text=True, vertical="center")
        ws.column_dimensions[get_column_letter(j)].width = w
    ws.row_dimensions[row].height = 45
    ws.freeze_panes = ws.cell(row=row + 1, column=1)


def readme(wb):
    ws = wb.active
    ws.title = "Read me"
    ws.column_dimensions["A"].width = 120
    lines = [
        ("Forecast and trade error tables", Font(name=FONT, bold=True, size=14)),
        ("Georgia Tech QCF capstone with Fiserv, fall 2026. Every number comes from the project's committed results; "
         "nothing was re-fitted.", BODY),
        ("", BODY),
        ("Sheets", BOLD),
        ("Forecast errors: one row per method, with and without FSBI, for each target and forecast date. Average "
         "forecast, average actual and MAPE, plus MAE and RMSE. The lowest MAPE in each group is shaded.", BODY),
        ("Forecast errors by month: every forecast behind the summary, month by month.", BODY),
        ("Trade errors: for each Kalshi contract strategy, how often trades won, the chance we gave them against "
         "Kalshi's prices (Brier score: lower is better), and our forecast error against Kalshi's implied forecast.",
         BODY),
        ("Strategy results: every scored strategy's win rate, return after costs and benchmark.", BODY),
        ("", BODY),
        ("How MAPE is computed", BOLD),
        ("Our models forecast the monthly change (about 0.2%). Actual monthly changes are sometimes 0.0% or negative, "
         "so MAPE on the monthly change divides by numbers near zero and isn't meaningful. Each monthly forecast is "
         "turned into a year-over-year forecast using the eleven months already published:", BODY),
        ("   YoY forecast = L(t-1) / L(t-12) x (1 + forecast) - 1      YoY actual = L(t-1) / L(t-12) x (1 + actual) - 1",
         Font(name="Courier New")),
        ("L is the level of the series. MAPE = average of |YoY forecast - YoY actual| / |YoY actual|. The base "
         "L(t-1)/L(t-12) is the same for forecast and actual, so the ranking of methods is the same as on the monthly "
         "change. MAE and RMSE are in percentage points of monthly change.", BODY),
        ("", BODY),
        ("What the rows cover", BOLD),
        ("Test months from Jul 2023 (35 to 36 months per group), forecasts made walk-forward with only data public on "
         "the forecast date, scored against the first-published value. Pandemic months are excluded from training. "
         "Every method in a group is scored on the same months. Months whose year-ago base touches Oct 2025 (no CPI "
         "release during the shutdown) are left out, not filled.", BODY),
        ("Without FSBI = the method on the series' own history plus the official data out by the forecast date (CPI, "
         "core CPI and retail sales once published). With FSBI = the same plus FSBI sales and transactions growth. "
         "Naive (same as last month) and the historical average have no FSBI version.", BODY),
        ("Before CPI (day 5): forecast made on the 5th, when FSBI is out and CPI isn't. After CPI (day 19): made on "
         "the 19th, when CPI and retail sales for the month are public.", BODY),
        ("Lasso picks its own inputs; where it leaves the FSBI columns out, its two rows are identical.", BODY),
        ("", BODY),
        ("Blue numbers on the month-by-month sheet are inputs from the results tables; every other number is a "
         "formula. Sources: reports/tables/p3_predictions.csv, p3_cpi_predictions.csv, p4_01_trades.csv, "
         "p4b_05_trades.csv, p4_02_summary.csv, p4b_06_summary.csv, p5_01_comparison.csv; built by "
         "src/p7_error_tables.py and src/p7_build_workbook.py.", BODY),
    ]
    for i, (text, font) in enumerate(lines, 1):
        c = ws.cell(row=i, column=1, value=text)
        c.font, c.alignment = font, Alignment(wrap_text=True, vertical="top")


def monthly_sheet(wb, m):
    ws = wb.create_sheet("Forecast errors by month")
    names = ["Target", "Forecast date", "Method", "FSBI", "Month", "YoY base L(t-1)/L(t-12)",
             "Forecast, monthly change %", "Actual, monthly change %", "Forecast, YoY %", "Actual, YoY %",
             "Absolute % error (YoY)", "Absolute error, monthly (pp)", "Squared error, monthly"]
    header(ws, 1, names, [16, 18, 26, 13, 10, 13, 13, 13, 12, 12, 13, 13, 13])
    for i, r in enumerate(m.itertuples(index=False), 2):
        vals = [r[0], r[1], r[2], r[3], r[4], r[5], r[6], r[7]]
        for j, v in enumerate(vals, 1):
            c = ws.cell(row=i, column=j, value=v)
            c.font = INPUT if j >= 6 else BODY
        ws.cell(row=i, column=9, value=f"=(F{i}*(1+G{i}/100)-1)*100")
        ws.cell(row=i, column=10, value=f"=(F{i}*(1+H{i}/100)-1)*100")
        ws.cell(row=i, column=11, value=f"=ABS(I{i}-J{i})/ABS(J{i})*100")
        ws.cell(row=i, column=12, value=f"=ABS(G{i}-H{i})")
        ws.cell(row=i, column=13, value=f"=(G{i}-H{i})^2")
        ws.cell(row=i, column=6).number_format = "0.000000"
        for j in (7, 8):
            ws.cell(row=i, column=j).number_format = "0.000"
        for j in (9, 10, 11):
            ws.cell(row=i, column=j).number_format = "0.00"
        for j in (12, 13):
            ws.cell(row=i, column=j).number_format = "0.0000"
        for j in range(9, 14):
            ws.cell(row=i, column=j).font = BODY
    ws.auto_filter.ref = f"A1:M{len(m) + 1}"
    return len(m) + 1


def summary_sheet(wb, s, last):
    ws = wb.create_sheet("Forecast errors", 1)
    names = ["Target", "Forecast date", "Method", "FSBI", "Months", "Average forecast, YoY %",
             "Average actual, YoY %", "MAPE, YoY %", "MAE, monthly change (pp)", "RMSE, monthly change (pp)"]
    header(ws, 1, names, [16, 18, 26, 13, 9, 13, 13, 11, 13, 13])
    rng = lambda col: f"'Forecast errors by month'!${col}$2:${col}${last}"
    crit = lambda i: (f"{rng('A')},$A{i},{rng('B')},$B{i},{rng('C')},$C{i},{rng('D')},$D{i}")
    for i, r in enumerate(s.itertuples(index=False), 2):
        for j, v in enumerate([r.Target, r[1], r.Method, r.FSBI], 1):
            ws.cell(row=i, column=j, value=v).font = BODY
        ws.cell(row=i, column=5, value=f"=COUNTIFS({crit(i)})")
        ws.cell(row=i, column=6, value=f"=AVERAGEIFS({rng('I')},{crit(i)})")
        ws.cell(row=i, column=7, value=f"=AVERAGEIFS({rng('J')},{crit(i)})")
        ws.cell(row=i, column=8, value=f"=AVERAGEIFS({rng('K')},{crit(i)})")
        ws.cell(row=i, column=9, value=f"=AVERAGEIFS({rng('L')},{crit(i)})")
        ws.cell(row=i, column=10, value=f"=SQRT(AVERAGEIFS({rng('M')},{crit(i)}))")
        for j, fmt in zip(range(5, 11), ["0", "0.00", "0.00", "0.00", "0.000", "0.000"]):
            c = ws.cell(row=i, column=j)
            c.number_format, c.font = fmt, BODY
        if r[-1] == "yes":
            for j in range(1, 11):
                ws.cell(row=i, column=j).fill = BEST
        nxt = s.iloc[i - 1] if i - 1 < len(s) else None
        if nxt is None or (nxt.Target, nxt["Forecast date"]) != (r.Target, r[1]):
            for j in range(1, 11):
                ws.cell(row=i, column=j).border = Border(bottom=Side(style="thin", color="8B93A1"))
    n = len(s) + 3
    ws.cell(row=n, column=1, value="Shaded row = lowest MAPE in its target and forecast date. FSBI 'n/a' = method has "
                                   "no FSBI version. See 'Read me' for how MAPE is computed.").font = Font(
        name=FONT, italic=True, color="5A6578")
    ws.auto_filter.ref = f"A1:J{len(s) + 1}"


def table_sheet(wb, name, df, widths, fmts, note):
    ws = wb.create_sheet(name)
    header(ws, 1, list(df.columns), widths)
    for i, r in enumerate(df.itertuples(index=False), 2):
        for j, v in enumerate(r, 1):
            c = ws.cell(row=i, column=j, value=None if pd.isna(v) else v)
            c.font = BODY
            if fmts.get(df.columns[j - 1]):
                c.number_format = fmts[df.columns[j - 1]]
    ws.cell(row=len(df) + 3, column=1, value=note).font = Font(name=FONT, italic=True, color="5A6578")


def main():
    s = pd.read_csv(TABLES / "p7_01_forecast_errors.csv", keep_default_na=False, na_values=[""]).fillna({"Best in group (lowest MAPE)": ""})
    m = pd.read_csv(TABLES / "p7_02_forecast_errors_monthly.csv", keep_default_na=False, na_values=[""])
    tr = pd.read_csv(TABLES / "p7_03_trade_errors.csv")
    sr = pd.read_csv(TABLES / "p7_04_strategy_results.csv")
    wb = Workbook()
    readme(wb)
    last = monthly_sheet(wb, m)
    summary_sheet(wb, s, last)
    table_sheet(wb, "Trade errors", tr, [44, 30, 8, 9, 14, 14, 13, 13, 12, 13, 11],
                {c: "0.0" for c in tr.columns if "%" in c} | {c: "0.000" for c in tr.columns
                                                               if "Brier" in c or "RMSE" in c},
                "Brier score = average of (predicted chance of winning - outcome)^2, outcome 1 for a win and 0 for a "
                "loss; lower is better. Kalshi's chance = its mid price for the side we bought. Forecast RMSE in "
                "percentage points of monthly change, on the months traded. Core PCE: the forecast without FSBI is "
                "the historical average, which is also the benchmark.")
    table_sheet(wb, "Strategy results", sr, [58, 34, 8, 9, 12, 38, 12, 12, 9, 14],
                {"Win rate %": "0.0", "Return after costs %": "0.0", "Benchmark return %": "0.0",
                 "Max drawdown %": "0.0", "Sharpe ratio": "0.00", "Periods": "0"},
                "'Beats benchmark by more than luck' = positive, beats its benchmark, 10+ periods and a bootstrap "
                "p-value below 0.10 after a Holm correction for testing all 20 scored results together (two duplicates of the without-FSBI rows are not listed).")
    wb.save(OUT)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
