-- name: headline
SELECT COUNT(*) AS customers,
       SUM((days > 1)::INT) AS repeat_customers,
       AVG((days > 1)::INT) AS repeat_rate
FROM (SELECT cid, COUNT(DISTINCT bought::DATE) AS days FROM o GROUP BY 1);
