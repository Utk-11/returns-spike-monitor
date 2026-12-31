-- 08. Did the fix work? Items delivered in the 14 days before the fix against
--     the 14 days from the fix, and how many came back for that reason. The
--     same numbers for all other brands show what would have changed anyway:
--     the October sale falls right after the first fix, for example.
--     A fix is left out until its 14 days, plus 14 days to return, are over.
WITH fixes AS (
    SELECT * FROM action_tracker
    WHERE live_on IS NOT NULL
      AND date(live_on, '+27 day') <= (SELECT MAX(delivered_on) FROM orders)
),
items AS (
    SELECT f.spike_id, f.reason, f.live_on,
           CASE WHEN o.brand = f.brand THEN f.brand ELSE 'Other brands' END AS who,
           COALESCE(f.category, f.warehouse)                                AS compared_on,
           CASE WHEN o.delivered_on < f.live_on THEN 'before' ELSE 'after' END AS period,
           COALESCE(o.return_reason = f.reason, 0)                          AS came_back
    FROM fixes f
    JOIN orders o ON o.delivered_on BETWEEN date(f.live_on, '-14 day') AND date(f.live_on, '+13 day')
                 AND (f.category IS NULL OR o.category = f.category)
                 AND (f.warehouse IS NULL OR o.warehouse = f.warehouse)
)
SELECT spike_id, reason, compared_on, live_on, who,
       SUM(period = 'before')                                                         AS delivered_before,
       SUM(CASE WHEN period = 'before' THEN came_back ELSE 0 END)                     AS returned_before,
       SUM(period = 'after')                                                          AS delivered_after,
       SUM(CASE WHEN period = 'after' THEN came_back ELSE 0 END)                      AS returned_after,
       ROUND(100.0 * SUM(CASE WHEN period = 'before' THEN came_back ELSE 0 END) / SUM(period = 'before'), 1) AS pct_before,
       ROUND(100.0 * SUM(CASE WHEN period = 'after' THEN came_back ELSE 0 END) / SUM(period = 'after'), 1)   AS pct_after
FROM items
GROUP BY spike_id, who
ORDER BY spike_id, who;
