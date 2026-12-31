# Returns Spike Monitor (SQL, Excel, Python)

Online stores often look at return rates once a month. By then, a wrong size chart or a packing mistake has been sending items back for weeks. This project checks returns every day, flags a brand when its returns jump above its own normal, finds where the problem sits, and checks whether the fix worked.

**The data is synthetic.** `generate_data.py` makes up five months of delivered orders and returns for a fashion store with 30 brands. No real company's data is used. Three problems are hidden in the data for the analysis to find, plus a festive sale that looks like a problem but isn't one.

```mermaid
%%{init: {"xyChart": {"width": 900, "height": 380, "xAxis": {"labelFontSize": 13}}, "themeVariables": {"xyChart": {"plotColorPalette": "#257de0, #9c9c9c, #f47230"}}}}%%
xychart-beta
    title "Brand 07: size and fit returns in the last 7 days, checked weekly"
    x-axis ["1 Sep", "8 Sep", "15 Sep", "22 Sep", "29 Sep", "6 Oct", "13 Oct", "20 Oct", "27 Oct", "3 Nov", "10 Nov", "17 Nov", "24 Nov", "1 Dec", "8 Dec"]
    y-axis "Return %" 0 --> 30
    line [11.7, 10.6, 12.3, 11.2, 22.5, 21.0, 11.1, 18.5, 15.4, 11.8, 12.0, 10.2, 10.7, 11.7, 12.1]
    line [11.7, 11.5, 11.5, 10.9, 10.7, 10.9, 7.9, 17.9, 13.8, 11.6, 11.7, 12.3, 11.6, 11.6, 11.0]
    line [14.8, 14.7, 14.6, 13.8, 13.8, 13.9, 9.5, 20.9, 16.9, 14.8, 14.8, 15.4, 14.7, 14.8, 14.0]
```

Blue is Brand 07's return %, grey is what is usual for it, and orange is the level where a day gets flagged. The jump in late September is the wrong size chart. The rise in late October follows the festive sale: every brand went up, so the usual line rises too and nothing is flagged.

## What it found

| | Result |
|---|---|
| Items delivered, 15 Jul to 15 Dec 2026 | 486,913, of which 21.4% came back |
| Hidden problems caught | 3 of 3, five or six days after each one started |
| False alarms | 1 |

| Spike | What the numbers showed | Likely cause |
|---|---|---|
| Brand 07, size / fit | 4 of its 16 styles: 30% of deliveries, 94% of the extra returns | Wrong size chart on four tops |
| Brand 15, wrong item | 1 of 4 warehouses: 26% of deliveries, all of the extra returns | Bins mixed up in that warehouse |
| Brand 22, wrong item | 3 of 60 pincodes: 16 accounts made 182 of the 200 claims, all cash on delivery | False claims |
| Brand 22, size / fit | No style, size, warehouse or pincode explains it | Probably chance (the false alarm) |

Two things worth noticing:

- **A monthly review would probably have missed two of the three.** In November, Brand 15's return rate was up 1.3 points and Brand 22's was up 0.3 (only eight days of Brand 22's problem fell in November).
- **The same return reason can have different causes.** Brand 15 and Brand 22 both spiked on "wrong item". One was a warehouse, the other was 16 accounts.

The [one-page evidence pack for Brand 07](evidence_pack_brand_07.md) shows what would go to the brand.

## How a spike is flagged

1. **Return %** is the returns raised in the last 7 days divided by the items delivered in the last 7 days. It is worked out for each brand and each return reason, because a problem shows up in one reason first. The wrong size chart more than doubled Brand 07's size returns, but raised its total by less than half.
2. **Usual %** is the brand's average over its last 28 normal days, measured against all other brands. After the October sale the whole store's return % doubled, but no brand was flagged for it, because they all went up together. The latest week and any flagged days are left out, so a problem can't become its own normal.
3. **A day is flagged** when it is more than 3 standard deviations above usual and worth at least 5 extra returns a day.

To make sure the rule doesn't just suit this one dataset, `check_rule.py` runs it on 20 other random versions of the data:

| Rule (z above 3 in each) | Problems caught | Average days to catch | False alarms per version |
|---|---|---|---|
| Compare a brand only with its own past, 5 extra returns a day | 60 of 60 | 5.6 | 54.8 |
| Compare with other brands, 3 extra returns a day | 60 of 60 | 4.6 | 24.1 |
| **Compare with other brands, 5 extra returns a day (used)** | 60 of 60 | 5.5 | 3.6 |
| Compare with other brands, 8 extra returns a day | 60 of 60 | 7.1 | 0.2 |

Comparing with other brands removes most of the false alarms. Asking for more extra returns a day cuts them further, but slows the catch. Five a day sits in the middle: about one false alarm a month.

## How it works

```
generate_data.py  ->  data/orders.csv and data/returns.db (SQLite)
run_analysis.py   ->  runs sql/01-09 and flag_spikes.py, saves results/*.csv
build_excel.py    ->  excel/returns_dashboard.xlsx
build_chart.py    ->  draws the Brand 07 numbers as a chart (charts/)
check_rule.py     ->  the 20-version test above
```

`data/action_tracker.csv` is typed by hand: the likely cause, the fix, the owner and the dates for each spike.

## Run it

You need Python 3. The analysis needs no extra packages. The Excel file needs `openpyxl` and the chart needs `matplotlib`.

```sh
python3 generate_data.py        # about 10 s, makes the orders and the database
python3 run_analysis.py         # about 5 s, runs every query and saves results/*.csv
pip3 install -r requirements.txt
python3 build_excel.py
python3 build_chart.py
python3 check_rule.py           # optional, about 4 minutes
```

## The SQL

| File | Question | SQL used |
|---|---|---|
| `01_monthly_review.sql` | What would a monthly review have seen? | `LAG()`, `RANK()` |
| `02_daily_returns.sql` | What is each brand's return % each day, by reason? | Recursive calendar, rolling `SUM() OVER` |
| `04_spikes.sql` | Which flagged days belong together? | Gaps and islands with `LAG()` and a running `SUM()` |
| `05_drilldown.sql` | How does each spike split by style, warehouse, pincode and so on? | `UNION ALL`, `SUM() OVER (PARTITION BY ...)` |
| `06_where_it_sits.sql` | Which split explains it best? | `JOIN`, conditional sums |
| `07_repeat_claims.sql` | Are a few accounts behind it? | CTE, `CASE` inside `SUM` |
| `08_fix_impact.sql` | Did the fix work, compared with other brands? | Before and after with a control group |
| `09_evidence_brand_07.sql` | On which delivery day did it start? | `GROUP BY` date |

Step 03, the flagging, is in Python (`flag_spikes.py`), because skipping flagged days in the baseline is much easier in a loop.

## The Excel dashboard

`excel/returns_dashboard.xlsx` has a dashboard, an anomaly log, the drill-down, an action tracker, the before-and-after check and the rule test. Pick a day, a brand and a reason on the dashboard, or change the limits on the Settings sheet, and the flags, table and chart update.

## Limitations

- The data is synthetic, and its problems start and stop on exact days. Real ones are messier.
- The fixes are part of the simulation. The before-and-after check shows how a fix would be measured, not a real result.
- If a brand's normal really does change, it stays flagged until someone resets it, because flagged days never count as normal.
- Very small brands (under about 25 items a day) can hardly reach 5 extra returns a day. They need a weekly check instead.
- The Rs 120 cost per return is an assumption.
