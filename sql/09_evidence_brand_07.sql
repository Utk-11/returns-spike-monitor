-- 09. For the Brand 07 evidence pack: when did it start? The four tops by
--     delivery day, and how many had come back for size or fit by 26 Sep, the
--     day the pack was written.
SELECT delivered_on,
       COUNT(*)                                                             AS delivered,
       SUM(COALESCE(return_reason = 'Size / fit' AND returned_on <= '2026-09-26', 0)) AS returned_for_fit,
       ROUND(100.0 * SUM(COALESCE(return_reason = 'Size / fit' AND returned_on <= '2026-09-26', 0)) / COUNT(*), 1) AS return_pct
FROM orders
WHERE style IN ('B07-TOP-1', 'B07-TOP-2', 'B07-TOP-3', 'B07-TOP-4')
  AND delivered_on BETWEEN '2026-09-11' AND '2026-09-22'
GROUP BY delivered_on
ORDER BY delivered_on;
