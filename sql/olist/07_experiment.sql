-- name: experiment_base
-- Orders the seller had not handed to the carrier by the shipping limit.
SELECT COUNT(*) AS orders, AVG((delivered IS NULL OR delivered > ship_limit + INTERVAL 45 DAY)::INT) AS undelivered_rate, COUNT(*) / 52.0 AS per_week
FROM o
WHERE ship_limit IS NOT NULL AND (to_carrier IS NULL OR to_carrier > ship_limit)
  AND bought >= '2017-07-01' AND bought < '2018-07-01';
