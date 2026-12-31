-- 05. Break each spike down by category, style, size, warehouse, pincode,
--     payment mode and customer type, using the 7 days up to checked_on.
--     Every segment is compared with its own usual rate (the 28 days that
--     ended a week before the first flag), because some things always come
--     back more: dresses more than tops, for example.
--     A segment stands out if it is more than 3 standard deviations above
--     usual (for a count, that is about the square root of what you expect)
--     and has at least 5 extra returns. Without this, a few of the 60 pincodes
--     always look bad by chance.
WITH items AS (        -- 1 or 0 for each item: delivered / returned, this week / before
    SELECT s.spike_id, o.*,
           o.delivered_on BETWEEN date(s.checked_on, '-6 day') AND s.checked_on              AS delivered,
           o.delivered_on BETWEEN date(s.first_flagged, '-34 day')
                              AND date(s.first_flagged, '-7 day')                            AS delivered_before,
           COALESCE(o.return_reason = s.reason
                    AND o.returned_on BETWEEN date(s.checked_on, '-6 day') AND s.checked_on, 0) AS returned,
           COALESCE(o.return_reason = s.reason
                    AND o.returned_on BETWEEN date(s.first_flagged, '-34 day')
                                          AND date(s.first_flagged, '-7 day'), 0)            AS returned_before
    FROM spikes s
    JOIN orders o ON o.brand = s.brand
                 AND o.delivered_on BETWEEN date(s.first_flagged, '-48 day') AND s.checked_on
),
long AS (              -- the same items once per split
    SELECT spike_id, 'Category' AS split, category AS segment, delivered, returned, delivered_before, returned_before FROM items
    UNION ALL SELECT spike_id, 'Style',     style,         delivered, returned, delivered_before, returned_before FROM items
    UNION ALL SELECT spike_id, 'Size',      size,          delivered, returned, delivered_before, returned_before FROM items
    UNION ALL SELECT spike_id, 'Warehouse', warehouse,     delivered, returned, delivered_before, returned_before FROM items
    UNION ALL SELECT spike_id, 'Pincode',   pincode,       delivered, returned, delivered_before, returned_before FROM items
    UNION ALL SELECT spike_id, 'Payment',   payment,       delivered, returned, delivered_before, returned_before FROM items
    UNION ALL SELECT spike_id, 'Customer',  customer_type, delivered, returned, delivered_before, returned_before FROM items
),
by_segment AS (
    SELECT spike_id, split, segment,
           SUM(delivered) AS delivered,
           SUM(returned)  AS returned,
           COALESCE(1.0 * SUM(delivered) * SUM(returned_before) / SUM(delivered_before), 0) AS expected
    FROM long
    GROUP BY spike_id, split, segment
)
SELECT spike_id, split, segment, delivered, returned,
       ROUND(expected, 1)                                             AS expected,
       ROUND(returned - expected, 1)                                  AS extra,
       ROUND(100.0 * delivered / SUM(delivered) OVER one_split, 1)    AS pct_of_deliveries,
       ROUND(100.0 * (returned - expected) / SUM(returned - expected) OVER one_split, 1) AS pct_of_extra,
       CASE WHEN returned - expected > 3 * sqrt(expected)
             AND returned - expected >= 5 THEN 1 ELSE 0 END           AS stands_out
FROM by_segment
WINDOW one_split AS (PARTITION BY spike_id, split)
ORDER BY spike_id, split, extra DESC, segment;
