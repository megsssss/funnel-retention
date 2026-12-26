-- One row per order: customer, value, latest review score, lateness, seller handoff.
CREATE TABLE o AS
WITH paid AS (SELECT order_id, SUM(payment_value) AS value FROM pay GROUP BY 1),
rev AS (SELECT order_id, arg_max(review_score, review_answer_timestamp) AS score FROM reviews GROUP BY 1),
ship AS (SELECT order_id, MAX(shipping_limit_date::TIMESTAMP) AS ship_limit FROM items GROUP BY 1)
SELECT r.order_id, c.customer_unique_id AS cid, c.customer_state AS state, r.order_status AS status,
       r.order_purchase_timestamp::TIMESTAMP AS bought,
       r.order_delivered_customer_date::TIMESTAMP AS delivered,
       r.order_delivered_carrier_date::TIMESTAMP AS to_carrier,
       s.ship_limit, p.value, v.score,
       date_diff('day', r.order_estimated_delivery_date::DATE, r.order_delivered_customer_date::DATE) AS days_late
FROM orders r
JOIN customers c USING (customer_id)
LEFT JOIN paid p USING (order_id)
LEFT JOIN rev v USING (order_id)
LEFT JOIN ship s USING (order_id);
