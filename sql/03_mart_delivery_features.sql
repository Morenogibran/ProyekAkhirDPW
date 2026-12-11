-- Tabel analitik utama: fitur level pesanan untuk memprediksi keterlambatan pengiriman.
-- Hanya fitur yang sudah diketahui saat pesanan dibuat/disetujui (tanpa review_score
-- dan tanggal terkirim) agar tidak terjadi data leakage.

CREATE OR REPLACE TABLE mart_delivery_features AS
WITH prod AS (
    SELECT
        i.order_id,
        SUM(p.product_weight_g) AS total_weight_g,
        AVG(p.volume_cm3) AS avg_volume_cm3,
        AVG(p.product_photos_qty) AS avg_photos
    FROM stg_order_items i
    JOIN dim_product p ON p.product_id = i.product_id
    GROUP BY i.order_id
),
sel AS (
    SELECT i.order_id, MIN(s.state) AS seller_state
    FROM stg_order_items i
    JOIN dim_seller s ON s.seller_id = i.seller_id
    GROUP BY i.order_id
)
SELECT
    f.order_id,
    f.order_purchase_timestamp,
    month(f.order_purchase_timestamp) AS purchase_month,
    isodow(f.order_purchase_timestamp) AS purchase_dow,
    hour(f.order_purchase_timestamp) AS purchase_hour,
    date_diff('second', f.order_purchase_timestamp, f.order_estimated_delivery_date)
        / 86400.0 AS estimated_days,
    date_diff('second', f.order_purchase_timestamp, f.order_approved_at) / 3600.0 AS approval_hours,
    f.n_items,
    f.n_sellers,
    f.total_price,
    f.total_freight,
    CASE WHEN f.total_price > 0 THEN f.total_freight / f.total_price END AS freight_ratio,
    pr.total_weight_g,
    pr.avg_volume_cm3,
    pr.avg_photos,
    f.max_installments,
    f.main_payment_type,
    c.state AS customer_state,
    sel.seller_state,
    CAST(c.state = sel.seller_state AS INTEGER) AS same_state,
    f.is_late AS target_is_late
FROM fact_orders f
JOIN dim_customer c ON c.customer_key = f.customer_key
JOIN prod pr ON pr.order_id = f.order_id
JOIN sel ON sel.order_id = f.order_id
WHERE f.order_status = 'delivered'
  AND f.order_delivered_customer_date IS NOT NULL
  AND f.n_items > 0;
