-- name: cohort
WITH c AS (SELECT cid, date_trunc('month', MIN(bought)) AS cohort FROM o GROUP BY 1),
size AS (SELECT cohort, COUNT(*) AS n FROM c GROUP BY 1),
a AS (SELECT c.cohort, date_diff('month', c.cohort, date_trunc('month', o.bought)) AS m, COUNT(DISTINCT o.cid) AS active
      FROM o JOIN c USING (cid) GROUP BY 1, 2)
SELECT strftime(a.cohort, '%Y-%m') AS cohort, a.m AS month_number, s.n AS cohort_size, a.active
FROM a JOIN size s USING (cohort)
WHERE a.cohort >= '2017-01-01' AND a.cohort <= '2018-07-01' AND a.m BETWEEN 1 AND 6
ORDER BY 1, 2;
