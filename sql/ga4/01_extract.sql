-- Run in the BigQuery console (the free sandbox is enough), then: Save results > CSV (local file).
-- Save the file as data/ga4/funnel.csv. It returns aggregates only, a few thousand rows.
WITH e AS (
  SELECT user_pseudo_id AS uid,
    (SELECT value.int_value FROM UNNEST(event_params) WHERE key = 'ga_session_id') AS sid,
    (SELECT value.int_value FROM UNNEST(event_params) WHERE key = 'ga_session_number') AS session_number,
    event_name, event_timestamp, device.category AS device,
    traffic_source.medium AS medium,          -- medium that FIRST acquired the user, not per session
    ecommerce.transaction_id AS txn,
    ecommerce.purchase_revenue_in_usd AS rev
  FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
  WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
),
orders AS (  -- de-duplicate repeated purchase events
  SELECT uid, sid, SUM(rev) AS revenue
  FROM (SELECT uid, sid, IFNULL(txn, CAST(event_timestamp AS STRING)) AS t, MAX(IFNULL(rev, 0)) AS rev
        FROM e WHERE event_name = 'purchase' GROUP BY uid, sid, t)
  GROUP BY uid, sid
),
s AS (
  SELECT uid, sid,
    IF(MIN(session_number) = 1, 'new', 'returning') AS user_type,
    ANY_VALUE(device) AS device, IFNULL(ANY_VALUE(medium), '(unknown)') AS medium,
    MAX(IF(event_name = 'view_item', 1, 0)) AS view_item,
    MAX(IF(event_name = 'add_to_cart', 1, 0)) AS add_to_cart,
    MAX(IF(event_name = 'begin_checkout', 1, 0)) AS begin_checkout,
    MAX(IF(event_name = 'add_shipping_info', 1, 0)) AS add_shipping_info,
    MAX(IF(event_name = 'add_payment_info', 1, 0)) AS add_payment_info,
    MAX(IF(event_name = 'purchase', 1, 0)) AS purchase
  FROM e WHERE sid IS NOT NULL GROUP BY uid, sid
),
users AS (  -- user-level counts, needed to size experiments that randomise users
  SELECT uid, MAX(view_item) v, MAX(add_to_cart) c, MAX(begin_checkout) b, MAX(purchase) p,
    MAX(IF(view_item = 1 AND add_to_cart = 1, 1, 0)) vc,
    MAX(IF(add_to_cart = 1 AND begin_checkout = 1, 1, 0)) cb,
    MAX(IF(begin_checkout = 1 AND purchase = 1, 1, 0)) bp
  FROM s GROUP BY uid
)
SELECT 'session' AS row_type, device, medium, user_type,
  view_item, add_to_cart, begin_checkout, add_shipping_info, add_payment_info, purchase,
  COUNT(*) AS n, ROUND(SUM(IFNULL(o.revenue, 0)), 2) AS revenue
FROM s LEFT JOIN orders o USING (uid, sid)
GROUP BY device, medium, user_type, view_item, add_to_cart, begin_checkout, add_shipping_info, add_payment_info, purchase
UNION ALL
SELECT 'user_step', step, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL,
  COUNTIF(entered = 1), CAST(COUNTIF(advanced = 1) AS FLOAT64)   -- n = entered, revenue column = advanced
FROM users, UNNEST([
  STRUCT('view_item' AS step, v AS entered, vc AS advanced),
  STRUCT('add_to_cart', c, cb),
  STRUCT('begin_checkout', b, bp)])
GROUP BY step;
