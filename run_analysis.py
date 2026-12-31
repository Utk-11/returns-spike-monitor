#!/usr/bin/env python3
"""
run_analysis.py - runs the whole analysis on data/returns.db, in this order:

    sql/01, 02         monthly view, then daily return % by brand and reason
    flag_spikes.py     flags the days that are far above normal
    sql/04 onwards     spikes, drill-down, repeat claims, effect of the fixes

Each result is printed, saved as a CSV in results/ and kept as a table
(04_spikes.sql -> spikes), so a later step can build on an earlier one.

    python3 run_analysis.py
"""
import csv
import math
import sqlite3
import sys
from pathlib import Path

from flag_spikes import flag_spikes

ROOT = Path(__file__).parent


def connect(db):
    con = sqlite3.connect(db)
    # some SQLite builds have no sqrt(), so this adds Python's
    con.create_function("sqrt", 1, lambda x: math.sqrt(x) if x is not None and x >= 0 else None)
    return con


def run_sql(con, path):
    """runs one .sql file and keeps the result as a table"""
    name = path.stem[3:]
    con.execute(f"DROP TABLE IF EXISTS {name}")
    con.execute(f"CREATE TABLE {name} AS\n{path.read_text()}")
    return name


def load_action_tracker(con):
    """the action tracker is typed by hand, so it comes from a CSV"""
    with open(ROOT / "data" / "action_tracker.csv") as f:
        headers, *rows = csv.reader(f)
    con.execute("DROP TABLE IF EXISTS action_tracker")
    con.execute(f"CREATE TABLE action_tracker ({', '.join(headers)})")
    con.executemany(f"INSERT INTO action_tracker VALUES ({', '.join('?' * len(headers))})",
                    [[value or None for value in row] for row in rows])


def show_and_save(con, name, file_name, title):
    cur = con.execute(f"SELECT * FROM {name}")
    headers = [d[0] for d in cur.description]
    rows = [[0.0 if v == 0 and isinstance(v, float) else v for v in row] for row in cur]   # "-0.0" becomes "0.0"
    with open(ROOT / "results" / f"{file_name}.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(headers)
        w.writerows(rows)
    print(f"\n{title}")
    widths = [max([len(str(h))] + [len(str(r[i])) for r in rows[:15]]) for i, h in enumerate(headers)]
    print("  ".join(str(h).ljust(w) for h, w in zip(headers, widths)))
    for r in rows[:15]:
        print("  ".join(str(v).ljust(w) for v, w in zip(r, widths)))
    if len(rows) > 15:
        print(f"... {len(rows) - 15:,} more rows in results/{file_name}.csv")


def main():
    db = ROOT / "data" / "returns.db"
    if not db.exists():
        sys.exit("data/returns.db not found: run  python3 generate_data.py  first")
    (ROOT / "results").mkdir(exist_ok=True)
    con = connect(db)
    load_action_tracker(con)
    for path in sorted((ROOT / "sql").glob("*.sql")):
        if path.stem.startswith("04"):
            flag_spikes(con)
            show_and_save(con, "spike_flags", "03_spike_flags", "03. Every day compared with normal (flag_spikes.py)")
        name = run_sql(con, path)
        show_and_save(con, name, path.stem, path.read_text().splitlines()[0].lstrip("- "))
    con.commit()
    con.close()


if __name__ == "__main__":
    main()
