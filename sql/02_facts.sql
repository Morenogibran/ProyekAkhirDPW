-- Tabel fakta. Grain:
--   fact_order_items : 1 baris per item pesanan
--   fact_orders      : 1 baris per pesanan

CREATE OR REPLACE TABLE fact_order_items AS
SELECT
    i.order_id,
    i.order_item_id,
    c.customer_key,
    s.seller_key,
    p.product_key,
    CAST(strftime(o.order_purchase_timestamp, '%Y%m%d') AS INTEGER) AS purchase_date_key,
    o.order_status,
    i.price,
    i.freight_value,
    i.price + i.freight_value AS item_total
FROM stg_order_items i
JOIN stg_orders o ON o.order_id = i.order_id
JOIN dim_customer c ON c.customer_id = o.customer_id
JOIN dim_seller s ON s.seller_id = i.seller_id
JOIN dim_product p ON p.product_id = i.product_id;

CREATE OR REPLACE TABLE fact_orders AS
WITH items AS (
    SELECT
        order_id,
        COUNT(*) AS n_items,
        COUNT(DISTINCT seller_id) AS n_sellers,
        SUM(price) AS total_price,
        SUM(freight_value) AS total_freight
    FROM stg_order_items
    GROUP BY order_id
),
pay AS (
    SELECT
        order_id,
        SUM(payment_value) AS total_payment,
        MAX(payment_installments) AS max_installments,
        COUNT(*) AS n_payments,
        arg_max(payment_type, payment_value) AS main_payment_type
    FROM stg_order_payments
    GROUP BY order_id
)
SELECT
    o.order_id,
    c.customer_key,
    CAST(strftime(o.order_purchase_timestamp, '%Y%m%d') AS INTEGER) AS purchase_date_key,
    o.order_status,
    o.order_purchase_timestamp,
    o.order_approved_at,
    o.order_delivered_carrier_date,
    o.order_delivered_customer_date,
    o.order_estimated_delivery_date,
    COALESCE(i.n_items, 0) AS n_items,
    COALESCE(i.n_sellers, 0) AS n_sellers,
    i.total_price,
    i.total_freight,
    p.total_payment,
    p.max_installments,
    p.n_payments,
    p.main_payment_type,
    r.review_score,
    date_diff('second', o.order_purchase_timestamp, o.order_delivered_customer_date)
        / 86400.0 AS delivery_days,
    CASE
        WHEN o.order_delivered_customer_date IS NULL THEN NULL
        WHEN o.order_delivered_customer_date > o.order_estimated_delivery_date THEN 1
        ELSE 0
    END AS is_late
FROM stg_orders o
JOIN dim_customer c ON c.customer_id = o.customer_id
LEFT JOIN items i ON i.order_id = o.order_id
LEFT JOIN pay p ON p.order_id = o.order_id
LEFT JOIN stg_order_reviews r ON r.order_id = o.order_id;
