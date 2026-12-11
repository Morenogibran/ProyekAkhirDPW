-- Dimensi star schema. Dibangun dari tabel staging (stg_*) hasil cleaning.
-- CREATE OR REPLACE membuat skrip idempotent (aman dijalankan ulang).

CREATE OR REPLACE TABLE dim_customer AS
SELECT
    ROW_NUMBER() OVER (ORDER BY customer_id) AS customer_key,
    customer_id,
    customer_unique_id,
    customer_zip_code_prefix AS zip_code_prefix,
    customer_city AS city,
    customer_state AS state
FROM stg_customers;

CREATE OR REPLACE TABLE dim_seller AS
SELECT
    ROW_NUMBER() OVER (ORDER BY seller_id) AS seller_key,
    seller_id,
    seller_zip_code_prefix AS zip_code_prefix,
    seller_city AS city,
    seller_state AS state
FROM stg_sellers;

CREATE OR REPLACE TABLE dim_product AS
SELECT
    ROW_NUMBER() OVER (ORDER BY product_id) AS product_key,
    product_id,
    product_category_name AS category_name_pt,
    product_category_name_english AS category_name,
    product_photos_qty,
    product_weight_g,
    product_length_cm,
    product_height_cm,
    product_width_cm,
    product_length_cm * product_height_cm * product_width_cm AS volume_cm3
FROM stg_products;

CREATE OR REPLACE TABLE dim_date AS
WITH bounds AS (
    SELECT
        CAST(MIN(order_purchase_timestamp) AS DATE) AS d_min,
        CAST(GREATEST(
            MAX(order_purchase_timestamp),
            MAX(order_estimated_delivery_date),
            MAX(order_delivered_customer_date)
        ) AS DATE) AS d_max
    FROM stg_orders
),
days AS (
    SELECT UNNEST(generate_series(d_min, d_max, INTERVAL 1 DAY)) AS d FROM bounds
)
SELECT
    CAST(strftime(d, '%Y%m%d') AS INTEGER) AS date_key,
    CAST(d AS DATE) AS full_date,
    year(d) AS year,
    quarter(d) AS quarter,
    month(d) AS month,
    strftime(d, '%B') AS month_name,
    day(d) AS day,
    isodow(d) AS day_of_week,
    isodow(d) >= 6 AS is_weekend
FROM days;
