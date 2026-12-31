-- 07. Are a few accounts behind the spike? For each spike, count the accounts
--     that sent back 3 or more items for the same reason, and their share of
--     all returns for that reason.
WITH claims AS (
    SELECT s.spike_id, s.brand, s.reason, o.customer_id, COUNT(*) AS returns
    FROM spikes s
    JOIN orders o ON o.brand = s.brand
                 AND o.return_reason = s.reason
                 AND o.returned_on BETWEEN date(s.first_flagged, '-6 day') AND s.last_flagged
    GROUP BY s.spike_id, o.customer_id
)
SELECT spike_id, brand, reason,
       COUNT(*)                                                          AS accounts_in_all,
       SUM(returns)                                                      AS returns_in_all,
       SUM(CASE WHEN returns >= 3 THEN 1 ELSE 0 END)                     AS repeat_accounts,
       SUM(CASE WHEN returns >= 3 THEN returns ELSE 0 END)               AS returns_from_repeat_accounts,
       ROUND(100.0 * SUM(CASE WHEN returns >= 3 THEN returns ELSE 0 END) / SUM(returns), 1) AS pct_from_repeat_accounts,
       MAX(returns)                                                      AS most_from_one_account
FROM claims
GROUP BY spike_id
ORDER BY spike_id;
