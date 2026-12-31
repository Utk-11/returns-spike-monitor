#!/usr/bin/env python3
"""
build_excel.py - builds excel/returns_dashboard.xlsx from the analysis results.

The daily numbers come from the database. The limits on the Settings sheet are
applied with Excel formulas, so changing a limit, or the day or brand on the
Dashboard, updates the flags, the table and the chart.

    python3 build_excel.py
"""
import csv
import sqlite3
from datetime import date
from pathlib import Path

from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.chart.axis import ChartLines
from openpyxl.chart.label import DataLabelList
from openpyxl.chart.shapes import GraphicalProperties
from openpyxl.drawing.line import LineProperties
from openpyxl.formatting.rule import CellIsRule, DataBarRule, FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

ROOT = Path(__file__).parent
FONT = "Arial"
BLUE, ORANGE, GREY, INK = "257DE0", "F47230", "9C9C9C", "1F2937"
TITLE = Font(name=FONT, size=16, bold=True, color=INK)
SECTION = Font(name=FONT, size=11, bold=True, color=INK)
BODY = Font(name=FONT, size=10, color=INK)
BOLD = Font(name=FONT, size=10, bold=True, color=INK)
NOTE = Font(name=FONT, size=9, italic=True, color="6B7280")
HEAD = Font(name=FONT, size=10, bold=True, color="FFFFFF")
BIG = Font(name=FONT, size=18, bold=True, color=INK)
INPUT = Font(name=FONT, size=11, bold=True, color="0000FF")
HEAD_FILL = PatternFill("solid", fgColor="334155")
CARD_FILL = PatternFill("solid", fgColor="F3F4F6")
INPUT_FILL = PatternFill("solid", fgColor="FFF2CC")
LINE = Border(bottom=Side(style="thin", color="D1D5DB"))
WRAP = Alignment(wrap_text=True, vertical="top")
CENTRE = Alignment(horizontal="center", vertical="center", wrap_text=True)
PCT, DAY, RS = "0.0%", "d mmm yyyy", '"Rs "#,##0'

# What the drill-down showed, typed up after reading results/05 to 07.
EVIDENCE = {
    1: "All four went wrong from the same delivery day, in all four warehouses. That points at the product page, not the stock.",
    2: "All 16 styles are affected, but only when they ship from WH-East. The other three warehouses are normal.",
    3: "16 accounts made {claims} of the {all_claims} claims, and one account claimed {most} times.",
    4: "The best split explains only half of it, and no account sent back more than one item.",
}
VERDICT = {1: "Real problem", 2: "Real problem", 3: "Real problem", 4: "No clear cause"}


def read(name):
    with open(ROOT / "results" / name) as f:
        return list(csv.DictReader(f))


def put(ws, ref, value, font=BODY, fmt=None, fill=None, align=None):
    cell = ws[ref]
    cell.value, cell.font = value, font
    if fmt:
        cell.number_format = fmt
    if fill:
        cell.fill = fill
    if align:
        cell.alignment = align
    return cell


def table(ws, top, left, headers, rows, formats=None, widths=None, wrap=()):
    """writes a header row and the rows under it; formats and wrap use 0-based columns"""
    for c, text in enumerate(headers):
        put(ws, f"{get_column_letter(left + c)}{top}", text, HEAD, fill=HEAD_FILL, align=CENTRE)
        if widths:
            ws.column_dimensions[get_column_letter(left + c)].width = widths[c]
    ws.row_dimensions[top].height = 44
    for r, row in enumerate(rows, top + 1):
        for c, value in enumerate(row):
            cell = ws.cell(row=r, column=left + c, value=value)
            cell.font, cell.border = BODY, LINE
            is_text = isinstance(value, str) and not value.startswith("=")
            cell.alignment = Alignment(wrap_text=c in wrap, vertical="top", indent=1 if is_text else 0,
                                       horizontal="left" if is_text else "center")
            if formats and c in formats:
                cell.number_format = formats[c]


def tidy(chart, width, height):
    chart.width, chart.height = width, height
    chart.roundedCorners = False
    chart.x_axis.delete = chart.y_axis.delete = False
    chart.y_axis.majorGridlines = ChartLines(spPr=GraphicalProperties(ln=LineProperties(solidFill="E5E7EB", w=9525)))
    chart.legend.position, chart.legend.overlay = "t", False
    for axis in (chart.x_axis, chart.y_axis):
        axis.graphicalProperties = GraphicalProperties(ln=LineProperties(solidFill="9CA3AF", w=9525))


def value_labels(series, fmt):
    series.dLbls = DataLabelList()
    series.dLbls.showVal, series.dLbls.numFmt = True, fmt
    for off in ("showSerName", "showCatName", "showLegendKey", "showPercent"):
        setattr(series.dLbls, off, False)


def as_day(text):
    return date.fromisoformat(text) if text else None


# --------------------------------------------------------------- the sheets

def daily_sheet(wb, con):
    ws = wb["Daily"]
    headers = ["Day", "Brand", "Reason", "Delivered, last 7 days", "Returned, last 7 days", "Return %",
               "Usual %", "Standard deviation", "z", "Extra returns a day", "Flagged"]
    rows = con.execute("""SELECT day, brand, reason, delivered_7d, returned_7d, return_pct / 100, expected_pct / 100,
                                 sd_pct / 100, z, extra_per_day FROM spike_flags ORDER BY day, brand, reason""").fetchall()
    for c, (text, width) in enumerate(zip(headers, [12, 11, 19, 12, 12, 10, 10, 11, 9, 11, 9]), 1):
        cell = ws.cell(row=1, column=c, value=text)
        cell.font, cell.fill, cell.alignment = HEAD, HEAD_FILL, CENTRE
        ws.column_dimensions[get_column_letter(c)].width = width
    ws.row_dimensions[1].height = 42
    for r, row in enumerate(rows, 2):
        ws.append([as_day(row[0]), *row[1:], f"=IF(AND(I{r}>Settings!$C$4,J{r}>=Settings!$C$5),1,0)"])
        for c, fmt in ((1, DAY), (6, PCT), (7, PCT), (8, "0.00%"), (9, "0.0"), (10, "0.0")):
            ws.cell(row=r, column=c).number_format = fmt
    ws.freeze_panes = "D2"
    ws.auto_filter.ref = f"A1:K{len(rows) + 1}"
    return len(rows)


def settings_sheet(wb):
    ws = wb["Settings"]
    put(ws, "B1", "Settings", TITLE)
    put(ws, "B2", "Change a yellow cell and the flags, the dashboard and the costs update.", NOTE)
    rows = [("z must be above", 3, "0.0", "How many standard deviations above the brand's own normal"),
            ("Extra returns a day, at least", 5, "0", "Stops tiny jumps at small brands from raising a flag"),
            ("Cost of one return (Rs)", 120, "0", "Assumed: pickup, checking and repacking. Replace with a real figure")]
    for r, (label, value, fmt, why) in enumerate(rows, 4):
        put(ws, f"B{r}", label, BOLD)
        put(ws, f"C{r}", value, INPUT, fmt, INPUT_FILL, CENTRE)
        put(ws, f"D{r}", why, NOTE)
    ws.column_dimensions["A"].width = 3
    ws.column_dimensions["B"].width = 32
    ws.column_dimensions["C"].width = 12
    ws.column_dimensions["D"].width = 70


def calc_sheet(wb, con, last):
    """lists for the drop-downs, and the rows behind the dashboard table and chart"""
    ws = wb["Calc"]
    days = [as_day(d) for (d,) in con.execute("SELECT DISTINCT day FROM spike_flags ORDER BY day")]
    brands = [b for (b,) in con.execute("SELECT DISTINCT brand FROM spike_flags ORDER BY brand")]
    reasons = [r for (r,) in con.execute("SELECT DISTINCT reason FROM spike_flags ORDER BY reason")]
    per_day = len(brands) * len(reasons)
    for col, title, values in (("A", "Days", days), ("B", "Brands", brands), ("C", "Reasons", reasons)):
        put(ws, f"{col}1", title, BOLD)
        for r, value in enumerate(values, 2):
            put(ws, f"{col}{r}", value, fmt=DAY if col == "A" else None)

    # every brand and reason on the chosen day, with a tiny tie-breaker so no two sizes are equal
    put(ws, "E1", "First row of the chosen day", BOLD)
    put(ws, "E2", f"=MATCH(Dashboard!C4,Daily!A2:A{last},0)")
    put(ws, "G1", "Row", BOLD)
    put(ws, "H1", "Extra a day if flagged", BOLD)
    for n in range(per_day):
        put(ws, f"G{n + 2}", f"=$E$2+{n}")
        put(ws, f"H{n + 2}", f"=IF(INDEX(Daily!K$2:K${last},G{n + 2})=1,INDEX(Daily!J$2:J${last},G{n + 2})+{n}/1000000,0)")

    # the chosen brand and reason on every day
    put(ws, "J1", "Position in the day", BOLD)
    put(ws, "J2", f"=(MATCH(Dashboard!E4,B2:B{len(brands) + 1},0)-1)*{len(reasons)}+MATCH(Dashboard!G4,C2:C{len(reasons) + 1},0)")
    for col, title in zip("LMNO", ["Day", "Return %", "Usual for this brand", "Flag level"]):
        put(ws, f"{col}1", title, BOLD)
    for n in range(len(days)):
        r, at = n + 2, f"{n * per_day}+$J$2"
        put(ws, f"L{r}", f"=INDEX(Daily!A$2:A${last},{at})", fmt="d mmm")
        put(ws, f"M{r}", f"=INDEX(Daily!F$2:F${last},{at})", fmt=PCT)
        put(ws, f"N{r}", f"=INDEX(Daily!G$2:G${last},{at})", fmt=PCT)
        # a day is flagged when the return % is above both limits, so the line is the higher of the two
        put(ws, f"O{r}", f"=N{r}+MAX(Settings!$C$4*INDEX(Daily!H$2:H${last},{at}),Settings!$C$5*7/INDEX(Daily!D$2:D${last},{at}))", fmt=PCT)
    for col, width in zip("ABCEGHJLMNO", [13, 11, 20, 26, 8, 22, 18, 10, 10, 20, 12]):
        ws.column_dimensions[col].width = width
    return len(days), len(brands), len(reasons), per_day


def log_sheet(wb, last):
    ws = wb["Anomaly log"]
    put(ws, "A1", "Anomaly log", TITLE)
    put(ws, "A2", "Every spike the rule found, with where it sits and what it turned out to be. Numbers are at the default settings.", NOTE)
    best = {}
    for row in read("06_where_it_sits.csv"):
        best.setdefault(row["spike_id"], row)
    actions = {r["spike_id"]: r for r in csv.DictReader(open(ROOT / "data" / "action_tracker.csv"))}
    claims = {r["spike_id"]: r for r in read("07_repeat_claims.csv")}
    rows = []
    for r, s in enumerate(read("04_spikes.csv"), 5):
        n, b, a, c = int(s["spike_id"]), best[s["spike_id"]], actions[s["spike_id"]], claims[s["spike_id"]]
        evidence = EVIDENCE[n].format(claims=c["returns_from_repeat_accounts"], all_claims=c["returns_in_all"],
                                      most=c["most_from_one_account"])
        rows.append([n, s["brand"], s["reason"], as_day(s["first_flagged"]), as_day(s["last_flagged"]),
                     int(s["days_flagged"]), float(s["return_pct"]) / 100, float(s["expected_pct"]) / 100,
                     f'=SUMIFS(Daily!J$2:J${last},Daily!B$2:B${last},B{r},Daily!C$2:C${last},C{r},Daily!K$2:K${last},1,'
                     f'Daily!A$2:A${last},">="&D{r},Daily!A$2:A${last},"<="&E{r})',
                     f"=I{r}*Settings!$C$6", a["where_it_sits"], float(b["pct_of_deliveries"]) / 100,
                     min(float(b["pct_of_extra"]) / 100, 1), evidence, a["likely_cause"], VERDICT[n], a["status"]])
    table(ws, 4, 1, ["#", "Brand", "Reason", "First flagged", "Last flagged", "Days flagged", "Return % at worst",
                     "Usual %", "Extra returns", "Cost", "Where it sits", "Share of the brand's deliveries",
                     "Share of the extra returns", "Evidence", "Likely cause", "Verdict", "Status"],
          rows, {3: DAY, 4: DAY, 6: PCT, 7: PCT, 8: "#,##0", 9: RS, 11: PCT, 12: PCT},
          [5, 12, 13, 13, 13, 9, 10, 9, 9, 11, 30, 14, 13, 48, 28, 16, 17], wrap=(10, 13, 14, 15, 16))
    for r in range(5, 5 + len(rows)):
        ws.row_dimensions[r].height = 54
    ws.freeze_panes = "D5"
    return len(rows)


def drilldown_sheets(wb):
    ws = wb["Drill-down"]
    put(ws, "A1", "Where does each spike sit?", TITLE)
    put(ws, "A2", "The best split covers most of the extra returns with a small part of the brand's deliveries (a big gap). "
                  "Checked three days after the first flag.", NOTE)
    rows = [[int(r["spike_id"]), r["brand"], r["reason"], r["split"], int(r["segments_that_stand_out"]),
             int(r["segments_in_all"]), float(r["pct_of_deliveries"]) / 100, float(r["pct_of_extra"]) / 100,
             f"=H{n}-G{n}", r["which"]] for n, r in enumerate(read("06_where_it_sits.csv"), 5)]
    table(ws, 4, 1, ["#", "Brand", "Reason", "Split by", "Segments that stand out", "Segments in all",
                     "Share of deliveries", "Share of extra returns", "Gap", "Which ones"], rows,
          {6: PCT, 7: PCT, 8: PCT}, [5, 12, 13, 13, 13, 11, 12, 13, 14, 72], wrap=(9,))
    ws.conditional_formatting.add(f"I5:I{len(rows) + 4}",
                                  DataBarRule("num", 0, "num", 1, color="84B9F3", showValue=True))
    ws.freeze_panes = "A5"

    ws = wb["Segments"]
    put(ws, "A1", "Drill-down detail", TITLE)
    put(ws, "A2", "Use the filters to look at one spike and one split. Usual = what the segment's own rate would give.", NOTE)
    rows = [[int(r["spike_id"]), r["split"], r["segment"], int(r["delivered"]), int(r["returned"]), float(r["expected"]),
             f"=E{n}-F{n}", float(r["pct_of_deliveries"]) / 100, float(r["pct_of_extra"]) / 100,
             "Yes" if r["stands_out"] == "1" else ""] for n, r in enumerate(read("05_drilldown.csv"), 5)]
    table(ws, 4, 1, ["#", "Split by", "Segment", "Delivered", "Returned", "Usual returns", "Extra returns",
                     "Share of deliveries", "Share of extra returns", "Stands out"], rows,
          {5: "0.0", 6: "0.0", 7: PCT, 8: PCT}, [5, 13, 15, 11, 11, 11, 11, 12, 13, 11])
    ws.auto_filter.ref = f"A4:J{len(rows) + 4}"
    ws.freeze_panes = "A5"


def tracker_sheet(wb):
    ws = wb["Action tracker"]
    put(ws, "A1", "Action tracker", TITLE)
    put(ws, "A2", "One row per spike: the fix, who owns it and where it stands. The names and dates are made up, like the data.", NOTE)
    first = {s["spike_id"]: as_day(s["first_flagged"]) for s in read("04_spikes.csv")}
    rows = []
    for n, a in enumerate(csv.DictReader(open(ROOT / "data" / "action_tracker.csv")), 5):
        rows.append([int(a["spike_id"]), a["brand"], a["reason"], a["likely_cause"], a["fix"], a["owner"],
                     first[a["spike_id"]], as_day(a["evidence_sent"]), as_day(a["agreed_on"]), as_day(a["live_on"]),
                     f'=IF(J{n}="","",J{n}-G{n})', a["status"]])
    table(ws, 4, 1, ["#", "Brand", "Reason", "Likely cause", "Fix", "Owner", "First flagged", "Evidence sent",
                     "Fix agreed", "Fix live", "Days from flag to fix", "Status"], rows,
          {6: DAY, 7: DAY, 8: DAY, 9: DAY, 10: "0"}, [5, 12, 13, 30, 44, 25, 13, 13, 13, 13, 12, 20], wrap=(3, 4, 5, 11))
    for r in range(5, 5 + len(rows)):
        ws.row_dimensions[r].height = 40
    area = f"L5:L{len(rows) + 4}"
    for text, fill, ink in (("Fixed", "D1FAE5", "065F46"), ("Live", "FEF3C7", "92400E"), ("Watching", "E5E7EB", "374151")):
        ws.conditional_formatting.add(area, FormulaRule([f'LEFT(L5,{len(text)})="{text}"'],
                                      fill=PatternFill("solid", bgColor=fill), font=Font(color=ink, bold=True)))
    ws.freeze_panes = "D5"


def impact_sheet(wb):
    ws = wb["Fix impact"]
    put(ws, "A1", "Did the fixes work?", TITLE)
    put(ws, "A2", "Items delivered in the 14 days before each fix against the 14 days from it, and how many came back for that reason.", NOTE)
    data = read("08_fix_impact.csv")
    rows = []
    for n, r in enumerate(data, 5):
        rows.append([int(r["spike_id"]), f'{r["who"]}, {r["compared_on"]}', r["reason"], as_day(r["live_on"]),
                     int(r["delivered_before"]), int(r["returned_before"]), int(r["delivered_after"]),
                     int(r["returned_after"]), f"=F{n}/E{n}", f"=H{n}/G{n}", f"=ROUND((J{n}-I{n})*100,1)"])
    table(ws, 4, 1, ["#", "Who", "Reason", "Fix live", "Delivered before", "Returned before", "Delivered after",
                     "Returned after", "Return % before", "Return % after", "Change (points)"], rows,
          {3: DAY, 4: "#,##0", 5: "#,##0", 6: "#,##0", 7: "#,##0", 8: PCT, 9: PCT, 10: "+0.0;-0.0;0.0"},
          [5, 26, 14, 13, 11, 11, 11, 11, 11, 11, 11])
    top = len(rows) + 7
    put(ws, f"A{top}", "Effect of the fix = the brand's change minus the change at all other brands", SECTION)
    for n in range(0, len(rows), 2):
        r = top + 1 + n // 2
        put(ws, f"B{r}", f"=B{5 + n}", BOLD)
        put(ws, f"C{r}", f"=K{5 + n}-K{6 + n}", BOLD, '+0.0" points";-0.0" points"')
    put(ws, f"A{top + 4}", "The first fix went live three days before the October sale, when everyone's returns went up. "
                           "Without the other brands to compare with, the fix would look smaller than it was.", NOTE)
    put(ws, f"A{top + 5}", "The data is made up, and the problems stop on the day the fix goes live. "
                           "This shows how the effect would be measured, not a real result.", NOTE)
    chart = BarChart()
    chart.type, chart.gapWidth, chart.overlap = "col", 80, -10
    chart.add_data(Reference(ws, min_col=9, max_col=10, min_row=4, max_row=4 + len(rows)), titles_from_data=True)
    chart.set_categories(Reference(ws, min_col=2, min_row=5, max_row=4 + len(rows)))
    for series, colour in zip(chart.series, (ORANGE, BLUE)):
        series.graphicalProperties.solidFill = colour
        series.graphicalProperties.line.noFill = True
        value_labels(series, "0.0%")
    chart.y_axis.number_format, chart.y_axis.scaling.min = "0%", 0
    tidy(chart, 22, 8.5)
    ws.add_chart(chart, f"B{top + 7}")


def rule_sheet(wb):
    ws = wb["Rule check"]
    put(ws, "A1", "Is the rule any good?", TITLE)
    put(ws, "A2", "Each rule was run on 20 other random versions of the data, with the same three problems hidden in each (check_rule.py).", NOTE)
    rows = [[r["rule"], int(r["problems_caught"]), int(r["problems_hidden"]), float(r["average_days_to_catch"]),
             int(r["slowest_days_to_catch"]), float(r["false_alarms_per_run"]),
             f'{r["fewest_false_alarms"]} to {r["most_false_alarms"]}'] for r in read("rule_check.csv")]
    table(ws, 4, 1, ["Rule (z above 3 in every case)", "Problems caught", "Problems hidden", "Average days to catch",
                     "Slowest, days", "False alarms per version", "Fewest to most"], rows, {3: "0.0", 5: "0.0"},
          [44, 12, 12, 13, 12, 13, 13])
    put(ws, f"A{len(rows) + 6}", "Asking for more extra returns a day means fewer false alarms but a slower catch. "
                                 "5 a day sits in the middle.", BODY)


def dashboard_sheet(wb, days, brands, reasons, per_day, last, spikes):
    ws = wb["Dashboard"]
    ws.sheet_view.showGridLines = False
    ws.column_dimensions["A"].width = 2
    for col in "BCDEFGHIJKLM":
        ws.column_dimensions[col].width = 13.5
    for r in range(1, 40 + spikes):                                  # fixed heights keep the charts in place
        ws.row_dimensions[r].height = 16
    ws.row_dimensions[1].height = 24
    put(ws, "B1", "Returns spike monitor", TITLE)
    put(ws, "B2", "Made-up data for an online fashion store with 30 brands. Pick a day, a brand and a reason in the yellow cells.", NOTE)
    for label, cell, value, fmt, source in (("Day", "C4", date(2026, 9, 26), DAY, f"Calc!$A$2:$A${days + 1}"),
                                            ("Brand", "E4", "Brand 07", None, f"Calc!$B$2:$B${brands + 1}"),
                                            ("Reason", "G4", "Size / fit", None, f"Calc!$C$2:$C${reasons + 1}")):
        put(ws, f"{chr(ord(cell[0]) - 1)}4", label, BOLD, align=Alignment(horizontal="right", vertical="center"))
        put(ws, cell, value, INPUT, fmt, INPUT_FILL, CENTRE)
        pick = DataValidation(type="list", formula1=source, allow_blank=False)
        ws.add_data_validation(pick)
        pick.add(cell)
    ws.merge_cells("G4:H4")

    day, flag, extra = f"Daily!A$2:A${last}", f"Daily!K$2:K${last}", f"Daily!J$2:J${last}"
    cards = [
        ("B", "Return %, last 7 days", f"=SUMIFS(Daily!E$2:E${last},{day},C4)/(SUMIFS(Daily!D$2:D${last},{day},C4)/{reasons})",
         PCT, "all brands and reasons"),
        ("D", "Flagged on this day", f"=COUNTIFS({day},C4,{flag},1)", "0", "brand and reason pairs"),
        ("F", "Extra returns a day", f"=SUMIFS({extra},{day},C4,{flag},1)", "0.0", "at the flagged brands"),
        ("H", "Cost of those a day", "=F7*Settings!C6", RS, "at the assumed cost per return"),
        ("J", "Spikes since 1 Sep", f"=COUNTA('Anomaly log'!B5:B{4 + spikes})", "0", "at the default settings"),
        ("L", "With a clear cause", f"=COUNTIF('Anomaly log'!P5:P{4 + spikes},\"Real problem\")", "0", "see the anomaly log"),
    ]
    for col, label, formula, fmt, note in cards:
        right = chr(ord(col) + 1)
        for r, value, font, f in ((6, label, BOLD, None), (7, formula, BIG, fmt), (8, note, NOTE, None)):
            ws.merge_cells(f"{col}{r}:{right}{r}")
            put(ws, f"{col}{r}", value, font, f, CARD_FILL, CENTRE)
            ws[f"{right}{r}"].fill = CARD_FILL
        for r in (6, 7, 8):
            ws[f"{right}{r}"].border = Border(right=Side(style="thick", color="FFFFFF"))

    put(ws, "B10", "Flagged on this day, biggest first", SECTION)
    for c, text in enumerate(["Brand", "Reason", "Return %", "Usual %", "z", "Extra a day"]):
        put(ws, f"{'BCDEFG'[c]}11", text, HEAD, fill=HEAD_FILL, align=CENTRE)
    for n in range(1, 6):
        r = 11 + n
        size = f"LARGE(Calc!$H$2:$H${per_day + 1},{n})"
        row = f"INDEX(Calc!$G$2:$G${per_day + 1},MATCH({size},Calc!$H$2:$H${per_day + 1},0))"
        for col, source, fmt in (("B", "B", None), ("C", "C", None), ("D", "F", PCT), ("E", "G", PCT), ("F", "I", "0.0"), ("G", "J", "0.0")):
            put(ws, f"{col}{r}", f'=IF({size}>0,INDEX(Daily!{source}$2:{source}${last},{row}),"")', fmt=fmt)
            ws[f"{col}{r}"].alignment = Alignment(horizontal="left" if col in "BC" else "center")
    put(ws, "B17", '=IF(D7=0,"Nothing flagged on this day.",IF(D7>5,"Showing the 5 biggest of "&D7&".",""))', NOTE)

    put(ws, "I10", "A small part of deliveries, most of the extra returns", SECTION)
    put(ws, "B20", '=E4&", "&LOWER(G4)&": return % over a rolling 7 days"', SECTION)
    calc = wb["Calc"]
    line = LineChart()
    line.add_data(Reference(calc, min_col=13, max_col=15, min_row=1, max_row=days + 1), titles_from_data=True)
    line.set_categories(Reference(calc, min_col=12, min_row=2, max_row=days + 1))
    for series, colour, width, dash in zip(line.series, (BLUE, GREY, INK), (28000, 19000, 15000), (None, None, "dash")):
        series.graphicalProperties.line.solidFill = colour
        series.graphicalProperties.line.width = width
        if dash:
            series.graphicalProperties.line.dashStyle = dash
        series.smooth = False
        series.marker.symbol = "none"
    line.y_axis.number_format, line.y_axis.scaling.min = "0%", 0
    line.x_axis.number_format = "d mmm"
    line.x_axis.tickLblSkip = line.x_axis.tickMarkSkip = 14
    tidy(line, 30.9, 8.2)
    ws.add_chart(line, "B21")
    put(ws, "B36", "The hump in late October follows the festive sale. Returns went up at every brand, so the usual line rises too and no brand is flagged for it.", NOTE)

    log = "'Anomaly log'!"
    put(ws, "B38", "All spikes so far", SECTION)
    heads = [("B", "B", "Brand"), ("C", "C", "Reason"), ("D", "D", "First flagged"), ("E", "E", "Extra returns"),
             ("F", "H", "Where it sits"), ("I", "K", "Likely cause"), ("L", "M", "Status")]
    for a, b, text in heads:
        if a != b:
            ws.merge_cells(f"{a}39:{b}39")
        put(ws, f"{a}39", text, HEAD, fill=HEAD_FILL, align=CENTRE)
    for n in range(spikes):
        r, source = 40 + n, 5 + n
        for (a, b, _), col, fmt in zip(heads, "BCDIKOQ", (None, None, DAY, "#,##0", None, None, None)):
            if a != b:
                ws.merge_cells(f"{a}{r}:{b}{r}")
            put(ws, f"{a}{r}", f"={log}{col}{source}", fmt=fmt,
                align=Alignment(wrap_text=True, vertical="center", horizontal="center" if col in "DI" else "left"))
        for col in "BCDEFGHIJKLM":
            ws[f"{col}{r}"].border = LINE
        ws.row_dimensions[r].height = 30
    ws.row_dimensions[4].height, ws.row_dimensions[7].height, ws.row_dimensions[39].height = 22, 30, 22

    # share of deliveries against share of extra returns, one pair of bars per spike
    put(calc, "Q1", "Spike", BOLD)
    put(calc, "R1", "Share of deliveries", BOLD)
    put(calc, "S1", "Share of extra returns", BOLD)
    names = {1: "Brand 07: 4 tops", 2: "Brand 15: WH-East", 3: "Brand 22: 3 pincodes"}
    for n, name in names.items():
        put(calc, f"Q{n + 1}", name)
        put(calc, f"R{n + 1}", f"={log}L{4 + n}", fmt=PCT)
        put(calc, f"S{n + 1}", f"={log}M{4 + n}", fmt=PCT)
    calc.column_dimensions["Q"].width = 24
    bars = BarChart()
    bars.type, bars.gapWidth, bars.overlap = "bar", 60, -10
    bars.add_data(Reference(calc, min_col=18, max_col=19, min_row=1, max_row=len(names) + 1), titles_from_data=True)
    bars.set_categories(Reference(calc, min_col=17, min_row=2, max_row=len(names) + 1))
    for series, colour in zip(bars.series, (GREY, ORANGE)):
        series.graphicalProperties.solidFill = colour
        series.graphicalProperties.line.noFill = True
        value_labels(series, "0%")
    bars.x_axis.scaling.orientation = "maxMin"
    bars.y_axis.scaling.min, bars.y_axis.scaling.max = 0, 1.2      # room for the "100%" label
    tidy(bars, 12.6, 5)
    bars.y_axis.delete, bars.y_axis.majorGridlines = True, None      # the bars carry their own numbers
    ws.add_chart(bars, "I11")

    ws.print_area = f"A1:M{40 + spikes}"


def read_me_sheet(wb):
    ws = wb["Read me"]
    ws.sheet_view.showGridLines = False
    ws.column_dimensions["A"].width = 3
    ws.column_dimensions["B"].width = 20
    ws.column_dimensions["C"].width = 105
    put(ws, "B1", "Returns spike monitor", TITLE)
    put(ws, "B2", "Made-up data: five months of delivered orders and returns for an online fashion store with 30 brands. No real company's data is used.", NOTE)
    put(ws, "B4", "Sheets", SECTION)
    sheets = [("Dashboard", "Pick a day to see which brands were flagged, and a brand to see its return % over time"),
              ("Anomaly log", "Every spike: when, how big, where it sits, the likely cause and the verdict"),
              ("Drill-down", "Which split (style, warehouse, pincode and so on) explains each spike best"),
              ("Segments", "The numbers behind the drill-down, with filters"),
              ("Action tracker", "The fix for each spike, who owns it, the dates and the status"),
              ("Fix impact", "Return % before and after each fix, against all other brands"),
              ("Rule check", "How the flagging rule did on 20 other versions of the data"),
              ("Settings", "The two limits and the cost per return. Change a yellow cell and everything updates"),
              ("Daily", "The daily numbers by brand and reason that everything else is built on"),
              ("Calc", "Working for the dashboard. Nothing to read here")]
    for r, (name, what) in enumerate(sheets, 5):
        put(ws, f"B{r}", name, BOLD)
        put(ws, f"C{r}", what)
    put(ws, "B17", "Terms", SECTION)
    terms = [("Return %", "Returns raised in the last 7 days, as a share of the items delivered in the last 7 days. Only orders that "
                          "reached the customer count, so parcels refused at the door (RTO) are not included"),
             ("Usual %", "What the brand would normally show that day: its average over the last 28 normal days, measured against all other brands"),
             ("z", "How many standard deviations the day is above usual. Above 3 is rare, though it still happens by chance now and then"),
             ("Extra returns a day", "Returns above what the usual rate would give"),
             ("Flagged", "z is above 3 and there are at least 5 extra returns a day")]
    for r, (name, what) in enumerate(terms, 18):
        put(ws, f"B{r}", name, BOLD, align=WRAP)
        put(ws, f"C{r}", what, align=WRAP)
    ws.row_dimensions[18].height = 27
    ws.row_dimensions[19].height = 27


def main():
    con = sqlite3.connect(ROOT / "data" / "returns.db")
    wb = Workbook()
    wb.active.title = "Read me"
    for name in ("Dashboard", "Anomaly log", "Drill-down", "Segments", "Action tracker", "Fix impact",
                 "Rule check", "Settings", "Daily", "Calc"):
        wb.create_sheet(name)
    last = daily_sheet(wb, con) + 1
    settings_sheet(wb)
    days, brands, reasons, per_day = calc_sheet(wb, con, last)
    spikes = log_sheet(wb, last)
    drilldown_sheets(wb)
    tracker_sheet(wb)
    impact_sheet(wb)
    rule_sheet(wb)
    dashboard_sheet(wb, days, brands, reasons, per_day, last, spikes)
    read_me_sheet(wb)
    for ws in wb:
        ws.page_setup.orientation, ws.page_setup.paperSize = "landscape", 9        # A4
        ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, 1 if ws.title == "Dashboard" else 0
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.page_margins.left = ws.page_margins.right = 0.4
        ws.page_margins.top = ws.page_margins.bottom = 0.4
    wb.active = 1
    out = ROOT / "excel"
    out.mkdir(exist_ok=True)
    wb.save(out / "returns_dashboard.xlsx")
    print("saved excel/returns_dashboard.xlsx")


if __name__ == "__main__":
    main()
