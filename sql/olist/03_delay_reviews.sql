-- name: delay_reviews
SELECT CASE WHEN days_late <= -7 THEN '1. 7+ days early'
            WHEN days_late <= 0  THEN '2. 0-6 days early'
            WHEN days_late <= 3  THEN '3. 1-3 days late'
            WHEN days_late <= 7  THEN '4. 4-7 days late'
            WHEN days_late <= 14 THEN '5. 8-14 days late'
            ELSE '6. 15+ days late' END AS bucket,
       COUNT(*) AS orders, AVG(score) AS avg_score, AVG((score <= 2)::INT) AS low_share,
       SUM((score <= 2)::INT) AS low_reviews
FROM o WHERE status = 'delivered' AND delivered IS NOT NULL
GROUP BY 1 ORDER BY 1;
