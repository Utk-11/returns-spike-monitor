-- 02. Return % by day, brand and return reason, over a rolling 7 days
--     (7 days, so every weekday is counted once). others_pct is the same
--     number for all other brands put together.
WITH RECURSIVE days(day) AS (
    SELECT MIN(delivered_on) FROM orders
    UNION ALL
    SELECT date(day, '+1 day') FROM days WHERE day < (SELECT MAX(delivered_on) FROM orders)
),
brands AS (SELECT DISTINCT brand FROM orders),
reasons AS (SELECT DISTINCT return_reason AS reason FROM orders WHERE return_reason IS NOT NULL),
delivered AS (
    SELECT brand, delivered_on AS day, COUNT(*) AS items
    FROM orders
    GROUP BY brand, delivered_on
),
returned AS (
    SELECT brand, returned_on AS day, return_reason AS reason, COUNT(*) AS items
    FROM orders
    WHERE returned_on IS NOT NULL
    GROUP BY brand, returned_on, return_reason
),
grid AS (              -- one row per day, brand and reason, even when nothing came back
    SELECT d.day, b.brand, r.reason,
           COALESCE(dl.items, 0) AS delivered,
           COALESCE(rt.items, 0) AS returned
    FROM days d
    CROSS JOIN brands b
    CROSS JOIN reasons r
    LEFT JOIN delivered dl ON dl.brand = b.brand AND dl.day = d.day
    LEFT JOIN returned rt ON rt.brand = b.brand AND rt.day = d.day AND rt.reason = r.reason
),
rolling AS (
    SELECT day, brand, reason,
           SUM(delivered) OVER last7 AS delivered_7d,
           SUM(returned) OVER last7  AS returned_7d,
           COUNT(*) OVER last7       AS days_counted
    FROM grid
    WINDOW last7 AS (PARTITION BY brand, reason ORDER BY day ROWS 6 PRECEDING)
)
SELECT day, brand, reason, delivered_7d, returned_7d,
       ROUND(100.0 * returned_7d / delivered_7d, 3) AS return_pct,
       ROUND(100.0 * (SUM(returned_7d) OVER everyone - returned_7d)
                   / (SUM(delivered_7d) OVER everyone - delivered_7d), 3) AS others_pct
FROM rolling
WHERE days_counted = 7
WINDOW everyone AS (PARTITION BY day, reason)
ORDER BY day, brand, reason;
