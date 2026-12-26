-- name: repeat_link
-- First order only. Repeat = a later-day order placed AFTER delivery and within 180 days of it,
-- so the experience happens before the behaviour. Customers without 180 days of follow-up are excluded.
WITH first AS (SELECT * FROM o QUALIFY ROW_NUMBER() OVER (PARTITION BY cid ORDER BY bought, order_id) = 1),
f AS (
  SELECT first.*, EXISTS (SELECT 1 FROM o x WHERE x.cid = first.cid
           AND x.bought::DATE > first.delivered::DATE
           AND x.bought <= first.delivered + INTERVAL 180 DAY) AS repeated
  FROM first
  WHERE status = 'delivered' AND delivered IS NOT NULL
    AND delivered + INTERVAL 180 DAY <= TIMESTAMP '2018-08-29')
SELECT 'delivery' AS factor, CASE WHEN days_late > 0 THEN 'late' ELSE 'on time' END AS level,
       COUNT(*) AS customers, SUM(repeated::INT) AS repeats, AVG(value) AS aov
FROM f GROUP BY ALL
UNION ALL
SELECT 'review', score::VARCHAR, COUNT(*), SUM(repeated::INT), AVG(value)
FROM f WHERE score IS NOT NULL GROUP BY ALL
ORDER BY 1, 2;
