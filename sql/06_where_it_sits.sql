-- 06. Which split explains each spike best? Add up the segments that stand out.
--     The best split covers most of the extra returns with a small part of the
--     brand's deliveries. If the segments that stand out are the whole
--     business, that split explains nothing.
SELECT s.spike_id, s.brand, s.reason, d.split,
       SUM(d.stands_out)                                                  AS segments_that_stand_out,
       COUNT(*)                                                           AS segments_in_all,
       ROUND(SUM(d.stands_out * d.pct_of_deliveries), 1)                  AS pct_of_deliveries,
       ROUND(SUM(d.stands_out * d.pct_of_extra), 1)                       AS pct_of_extra,
       ROUND(SUM(d.stands_out * (d.pct_of_extra - d.pct_of_deliveries)), 1) AS gap,
       GROUP_CONCAT(CASE WHEN d.stands_out = 1 THEN d.segment END, ', ')  AS which
FROM drilldown d
JOIN spikes s ON s.spike_id = d.spike_id
GROUP BY s.spike_id, d.split
ORDER BY s.spike_id, gap DESC, segments_that_stand_out;
