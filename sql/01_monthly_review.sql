-- 01. What a monthly review would see: return % by brand and delivery month,
--     and the change from the month before.
WITH monthly AS (
    SELECT brand, substr(delivered_on, 1, 7) AS month,
           COUNT(*) AS delivered,
           100.0 * COUNT(returned_on) / COUNT(*) AS return_pct
    FROM orders
    WHERE delivered_on BETWEEN '2026-08-01' AND '2026-11-30'
    GROUP BY brand, month
)
SELECT month, brand, delivered,
       ROUND(return_pct, 1) AS return_pct,
       ROUND(return_pct - LAG(return_pct) OVER (PARTITION BY brand ORDER BY month), 1) AS change_from_last_month,
       RANK() OVER (PARTITION BY month ORDER BY return_pct DESC) AS rank_in_month
FROM monthly
ORDER BY month, brand;
