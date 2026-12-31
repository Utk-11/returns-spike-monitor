#!/usr/bin/env python3
"""
flag_spikes.py - decides which days count as a return spike.

For each brand and return reason, every day is compared with what is normal
for that brand:

  1. vs_others = the brand's return % divided by the return % of all other
     brands. In a sale everyone's returns go up together, so this barely moves.
  2. normal = the average of vs_others over the last 28 normal days. The most
     recent week is left out, so a new problem can't hide inside its own
     baseline, and days that were flagged never count as normal.
  3. A day is flagged when it is more than 3 standard deviations above normal
     (z above 3) and the jump is worth at least 5 extra returns a day.

run_analysis.py calls this after the daily return % has been worked out in SQL.
"""
from statistics import mean, pstdev

BASELINE_DAYS = 28
SKIP_DAYS = 7                 # leave out the most recent week
Z_LIMIT = 3
MIN_EXTRA = 5                 # extra returns a day
MONITOR_FROM = "2026-09-01"   # the weeks before this only build the baseline


def flag_spikes(con, z_limit=Z_LIMIT, min_extra=MIN_EXTRA, compare_with_others=True):
    """reads the daily_returns table and writes the spike_flags table"""
    con.execute("DROP TABLE IF EXISTS spike_flags")
    con.execute("""CREATE TABLE spike_flags (day TEXT, brand TEXT, reason TEXT, delivered_7d INT,
                   returned_7d INT, return_pct REAL, expected_pct REAL, sd_pct REAL, z REAL,
                   extra_per_day REAL, flagged INT)""")
    rows = con.execute("""SELECT brand, reason, day, delivered_7d, returned_7d, return_pct, others_pct
                          FROM daily_returns ORDER BY brand, reason, day""").fetchall()
    out = []
    current, history = None, []
    for brand, reason, day, delivered, returned, pct, others in rows:
        if (brand, reason) != current:
            current, history = (brand, reason), []           # start again for the next brand or reason
        scale = others if compare_with_others else 1
        vs_others = pct / scale
        flagged = 0
        past = [value for value, was_flagged in history[:-(SKIP_DAYS - 1)] if not was_flagged][-BASELINE_DAYS:]
        if day >= MONITOR_FROM and len(past) == BASELINE_DAYS:
            normal, sd = mean(past), pstdev(past)
            z = round((vs_others - normal) / sd, 2) if sd else 0
            extra = round(delivered / 7 * (vs_others - normal) * scale / 100, 2)
            flagged = int(z > z_limit and extra >= min_extra)
            out.append((day, brand, reason, delivered, returned, round(pct, 2), round(normal * scale, 2),
                        round(sd * scale, 3), z, extra, flagged))
        history.append((vs_others, flagged))
    out.sort()
    con.executemany("INSERT INTO spike_flags VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", out)
    con.commit()
