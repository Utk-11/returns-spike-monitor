-- 04. Join flagged days into spikes. Flagged days up to 3 days apart belong
--     to the same spike. checked_on is three days after the first flag: early
--     enough to act on, late enough for a pattern to show.
WITH flagged AS (
    SELECT *,
           julianday(day) - julianday(LAG(day) OVER (PARTITION BY brand, reason ORDER BY day)) AS days_since_last
    FROM spike_flags
    WHERE flagged = 1
),
numbered AS (
    SELECT *,
           SUM(CASE WHEN days_since_last <= 3 THEN 0 ELSE 1 END)
               OVER (PARTITION BY brand, reason ORDER BY day) AS spike_no
    FROM flagged
),
ranked AS (
    SELECT *,
           ROW_NUMBER() OVER (PARTITION BY brand, reason, spike_no ORDER BY extra_per_day DESC, day) AS worst_first
    FROM numbered
)
SELECT ROW_NUMBER() OVER (ORDER BY MIN(day), brand)         AS spike_id,
       brand, reason,
       MIN(day)                                             AS first_flagged,
       MIN(date(MIN(day), '+3 day'),
           (SELECT MAX(day) FROM spike_flags))              AS checked_on,
       MAX(day)                                             AS last_flagged,
       COUNT(*)                                             AS days_flagged,
       MAX(CASE WHEN worst_first = 1 THEN day END)          AS worst_day,
       MAX(CASE WHEN worst_first = 1 THEN return_pct END)   AS return_pct,
       MAX(CASE WHEN worst_first = 1 THEN expected_pct END) AS expected_pct,
       ROUND(MAX(extra_per_day), 1)                         AS extra_per_day,
       ROUND(SUM(extra_per_day))                            AS extra_returns
FROM ranked
GROUP BY brand, reason, spike_no
ORDER BY spike_id;
