-- name: late_cause
SELECT CASE WHEN to_carrier > ship_limit THEN 'Seller handed over late' ELSE 'Seller on time, late after handoff' END AS cause,
       COUNT(*) AS late_orders
FROM o WHERE status = 'delivered' AND delivered IS NOT NULL AND days_late > 0
  AND to_carrier IS NOT NULL AND ship_limit IS NOT NULL
GROUP BY 1 ORDER BY 2 DESC;
-- name: late_state
SELECT state, COUNT(*) AS orders, AVG((days_late > 0)::INT) AS late_rate, SUM((days_late > 0)::INT) AS late_orders
FROM o WHERE status = 'delivered' AND delivered IS NOT NULL
GROUP BY 1 HAVING COUNT(*) >= 1000 ORDER BY late_rate DESC;
