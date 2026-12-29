
-- Clear warehouse tables for full refresh

TRUNCATE TABLE
    warehouse.fact_reviews,
    warehouse.fact_payments,
    warehouse.fact_sales,
    warehouse.fact_orders,
    warehouse.dim_customer,
    warehouse.dim_product,
    warehouse.dim_seller,
    warehouse.dim_date
RESTART IDENTITY;


-- ==========================================
-- 1. CUSTOMER DIMENSION
-- ==========================================

INSERT INTO warehouse.dim_customer (
    customer_id,
    customer_unique_id,
    customer_zip_code_prefix,
    customer_city,
    customer_state
)
SELECT
    customer_id,
    customer_unique_id,
    LPAD(customer_zip_code_prefix::text, 5, '0'),
    customer_city,
    customer_state
FROM staging.customers;


-- ==========================================
-- 2. PRODUCT DIMENSION
-- ==========================================

INSERT INTO warehouse.dim_product (
    product_id,
    category,
    category_english,
    product_weight_g,
    product_length_cm,
    product_height_cm,
    product_width_cm
)
SELECT
    p.product_id,
    COALESCE(p.product_category_name, 'unknown'),
    COALESCE(
        c.product_category_name_english,
        p.product_category_name,
        'unknown'
    ),
    p.product_weight_g,
    p.product_length_cm,
    p.product_height_cm,
    p.product_width_cm
FROM staging.products p
LEFT JOIN staging.categories c
    ON p.product_category_name =
       c.product_category_name;


-- ==========================================
-- 3. SELLER DIMENSION
-- ==========================================

INSERT INTO warehouse.dim_seller (
    seller_id,
    seller_zip_code_prefix,
    seller_city,
    seller_state
)
SELECT
    seller_id,
    LPAD(seller_zip_code_prefix::text, 5, '0'),
    seller_city,
    seller_state
FROM staging.sellers;


-- ==========================================
-- 4. DATE DIMENSION
-- ==========================================

INSERT INTO warehouse.dim_date (
    date_key,
    full_date,
    year,
    quarter,
    month,
    month_name,
    day,
    day_name,
    week_number,
    is_weekend
)
SELECT
    TO_CHAR(d, 'YYYYMMDD')::integer,
    d::date,
    EXTRACT(YEAR FROM d)::integer,
    EXTRACT(QUARTER FROM d)::integer,
    EXTRACT(MONTH FROM d)::integer,
    TO_CHAR(d, 'FMMonth'),
    EXTRACT(DAY FROM d)::integer,
    TO_CHAR(d, 'FMDay'),
    EXTRACT(WEEK FROM d)::integer,
    EXTRACT(ISODOW FROM d) IN (6, 7)
FROM generate_series(
    (
        SELECT MIN(order_purchase_timestamp)::date
        FROM staging.orders
    )::timestamp,
    (
        SELECT MAX(order_purchase_timestamp)::date
        FROM staging.orders
    )::timestamp,
    INTERVAL '1 day'
) AS dates(d);


-- ==========================================
-- 5. ORDER FACT TABLE
-- ==========================================

INSERT INTO warehouse.fact_orders (
    order_id,
    customer_key,
    date_key,
    order_status,
    purchase_timestamp,
    delivered_timestamp,
    estimated_delivery_timestamp,
    delivery_days,
    delivery_delay_days,
    delivery_status
)
SELECT
    o.order_id,
    c.customer_key,
    d.date_key,
    o.order_status,
    o.order_purchase_timestamp,
    o.order_delivered_customer_date,
    o.order_estimated_delivery_date,
    o.delivery_days,
    o.delivery_delay_days,
    CASE
        WHEN o.order_status <> 'delivered'
            THEN 'Not Delivered'
        WHEN o.order_delivered_customer_date IS NULL
          OR o.order_estimated_delivery_date IS NULL
            THEN 'Unknown'
        WHEN o.order_delivered_customer_date::date
          <= o.order_estimated_delivery_date::date
            THEN 'On Time'
        ELSE 'Delayed'
    END
FROM staging.orders o
JOIN warehouse.dim_customer c
    ON o.customer_id = c.customer_id
JOIN warehouse.dim_date d
    ON o.order_purchase_timestamp::date =
       d.full_date;


-- ==========================================
-- 6. SALES FACT TABLE
-- ==========================================

INSERT INTO warehouse.fact_sales (
    order_id,
    order_item_id,
    customer_key,
    product_key,
    seller_key,
    date_key,
    price,
    freight_value,
    total_item_value
)
SELECT
    i.order_id,
    i.order_item_id,
    o.customer_key,
    p.product_key,
    s.seller_key,
    o.date_key,
    i.price,
    i.freight_value,
    i.total_item_value
FROM staging.order_items i
JOIN warehouse.fact_orders o
    ON i.order_id = o.order_id
JOIN warehouse.dim_product p
    ON i.product_id = p.product_id
JOIN warehouse.dim_seller s
    ON i.seller_id = s.seller_id;


-- ==========================================
-- 7. PAYMENT FACT TABLE
-- ==========================================

INSERT INTO warehouse.fact_payments (
    order_id,
    customer_key,
    date_key,
    payment_sequential,
    payment_type,
    payment_installments,
    payment_value
)
SELECT
    p.order_id,
    o.customer_key,
    o.date_key,
    p.payment_sequential,
    p.payment_type,
    p.payment_installments,
    p.payment_value
FROM staging.payments p
JOIN warehouse.fact_orders o
    ON p.order_id = o.order_id;


-- ==========================================
-- 8. REVIEW FACT TABLE
-- ==========================================

INSERT INTO warehouse.fact_reviews (
    review_id,
    order_id,
    customer_key,
    date_key,
    review_score,
    review_comment_title,
    review_comment_message,
    review_creation_date,
    has_written_review
)
SELECT
    r.review_id,
    r.order_id,
    o.customer_key,
    o.date_key,
    r.review_score,
    COALESCE(r.review_comment_title, ''),
    COALESCE(r.review_comment_message, ''),
    r.review_creation_date,
    r.has_written_review::boolean
FROM staging.reviews r
JOIN warehouse.fact_orders o
    ON r.order_id = o.order_id;
