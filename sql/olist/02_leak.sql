-- name: leak
-- Paid order value that never reached delivery, 12 months to 30 Jun 2018 (at least 2 months of follow-up).
SELECT status, COUNT(*) AS orders, SUM(value) AS value,
       (SELECT SUM(value) FROM o WHERE bought >= '2017-07-01' AND bought < '2018-07-01') AS total_value
FROM o
WHERE status <> 'delivered' AND bought >= '2017-07-01' AND bought < '2018-07-01'
GROUP BY 1 ORDER BY value DESC;
