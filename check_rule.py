#!/usr/bin/env python3
"""
check_rule.py - is the spike rule any good, or did it just suit this dataset?

Makes 20 other random versions of the data (same setup, different dice), runs
a few versions of the rule on each, and counts:
  - how many of the three hidden problems it caught, and how fast
  - how many false alarms it raised

Saves results/rule_check.csv. Takes about 4 minutes.

    python3 check_rule.py
"""
import csv
from datetime import date
from pathlib import Path

import generate_data as gen
from flag_spikes import flag_spikes
from run_analysis import connect, run_sql

ROOT = Path(__file__).parent
RUNS = 20

# name, z above, extra returns a day, compare with other brands?
RULES = [
    ("Own history only", 3, 5, False),
    ("Against other brands, 3 extra a day", 3, 3, True),
    ("Against other brands, 5 extra a day (used)", 3, 5, True),
    ("Against other brands, 8 extra a day", 3, 8, True),
]
HIDDEN = [("Brand 07", "Size / fit", gen.SIZE_CHART), ("Brand 15", "Wrong item", gen.MIS_PICK),
          ("Brand 22", "Wrong item", gen.CLAIMS)]


def score(con):
    """compares the spikes found with the hidden problems"""
    days_to_catch, false_alarms = {}, 0
    for brand, reason, first in con.execute("SELECT brand, reason, first_flagged FROM spikes ORDER BY first_flagged"):
        first = date.fromisoformat(first)
        for hidden_brand, hidden_reason, problem in HIDDEN:
            if (brand, reason) == (hidden_brand, hidden_reason) and problem["from"] <= first <= problem["to"]:
                days_to_catch.setdefault(brand, (first - problem["from"]).days)
                break
        else:
            false_alarms += 1
    return days_to_catch, false_alarms


def main():
    totals = {name: {"days": [], "false": []} for name, *_ in RULES}
    for seed in range(1, RUNS + 1):
        con = connect(":memory:")
        gen.load(con, gen.make_orders(seed))
        run_sql(con, ROOT / "sql" / "02_daily_returns.sql")
        for name, z_limit, min_extra, others in RULES:
            flag_spikes(con, z_limit, min_extra, others)
            run_sql(con, ROOT / "sql" / "04_spikes.sql")
            days, false_alarms = score(con)
            totals[name]["days"] += days.values()
            totals[name]["false"].append(false_alarms)
        con.close()
        print(f"run {seed} of {RUNS} done", flush=True)

    with open(ROOT / "results" / "rule_check.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["rule", "problems_caught", "problems_hidden", "average_days_to_catch",
                    "slowest_days_to_catch", "false_alarms_per_run", "fewest_false_alarms", "most_false_alarms"])
        for name, t in totals.items():
            row = [name, len(t["days"]), 3 * RUNS, round(sum(t["days"]) / len(t["days"]), 1), max(t["days"]),
                   round(sum(t["false"]) / RUNS, 1), min(t["false"]), max(t["false"])]
            w.writerow(row)
            print(row)


if __name__ == "__main__":
    main()
