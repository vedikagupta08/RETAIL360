
CREATE SCHEMA IF NOT EXISTS analytics;


-- 1. DELIVERED SALES BASE VIEW

CREATE OR REPLACE VIEW analytics.v_sales AS
SELECT
    s.sales_key,
    s.order_id,
    s.order_item_id,
    c.customer_unique_id,
    c.customer_city,
    c.customer_state,
    p.product_id,
    p.category_english AS category,
    sl.seller_id,
    sl.seller_state,
    d.full_date AS purchase_date,
    d.year,
    d.month,
    d.month_name,
    d.quarter,
    s.price,
    s.freight_value,
    s.total_item_value
FROM warehouse.fact_sales s
JOIN warehouse.fact_orders o
    ON s.order_id = o.order_id
JOIN warehouse.dim_customer c
    ON s.customer_key = c.customer_key
JOIN warehouse.dim_product p
    ON s.product_key = p.product_key
JOIN warehouse.dim_seller sl
    ON s.seller_key = sl.seller_key
JOIN warehouse.dim_date d
    ON s.date_key = d.date_key
WHERE o.order_status = 'delivered';


-- 2. EXECUTIVE SALES KPIs

CREATE OR REPLACE VIEW analytics.v_kpi_summary AS
SELECT
    COUNT(DISTINCT order_id) AS total_orders,
    COUNT(DISTINCT customer_unique_id)
        AS total_customers,
    COUNT(*) AS total_items_sold,
    ROUND(SUM(price), 2) AS total_sales,
    ROUND(SUM(freight_value), 2)
        AS total_freight,
    ROUND(SUM(total_item_value), 2)
        AS total_item_value,
    ROUND(
        SUM(price) /
        NULLIF(COUNT(DISTINCT order_id), 0),
        2
    ) AS average_order_value
FROM analytics.v_sales;


-- 3. MONTHLY SALES TRENDS

CREATE OR REPLACE VIEW analytics.v_monthly_sales AS
WITH monthly AS (
    SELECT
        DATE_TRUNC('month', purchase_date)::date
            AS sales_month,
        COUNT(DISTINCT order_id) AS total_orders,
        COUNT(*) AS items_sold,
        SUM(price) AS total_sales
    FROM analytics.v_sales
    GROUP BY 1
),
growth AS (
    SELECT
        *,
        LAG(total_sales) OVER (
            ORDER BY sales_month
        ) AS previous_month_sales
    FROM monthly
)
SELECT
    sales_month,
    total_orders,
    items_sold,
    ROUND(total_sales, 2) AS total_sales,
    ROUND(
        (total_sales - previous_month_sales)
        * 100 /
        NULLIF(previous_month_sales, 0),
        2
    ) AS monthly_growth_pct
FROM growth;


-- 4. PRODUCT CATEGORY PERFORMANCE

CREATE OR REPLACE VIEW analytics.v_category_sales AS
SELECT
    category,
    COUNT(DISTINCT order_id) AS total_orders,
    COUNT(*) AS items_sold,
    ROUND(SUM(price), 2) AS total_sales,
    ROUND(AVG(price), 2) AS average_item_price,
    ROUND(
        SUM(price) * 100 /
        NULLIF(SUM(SUM(price)) OVER (), 0),
        2
    ) AS sales_contribution_pct
FROM analytics.v_sales
GROUP BY category;


-- 5. CUSTOMER PURCHASE BEHAVIOUR

CREATE OR REPLACE VIEW analytics.v_customer_analytics AS
SELECT
    customer_unique_id,
    COUNT(DISTINCT order_id) AS total_orders,
    COUNT(*) AS items_purchased,
    ROUND(SUM(price), 2) AS total_spending,
    MIN(purchase_date) AS first_purchase,
    MAX(purchase_date) AS last_purchase,
    CASE
        WHEN COUNT(DISTINCT order_id) > 1
            THEN 'Repeat Customer'
        ELSE 'One-time Customer'
    END AS customer_type
FROM analytics.v_sales
GROUP BY customer_unique_id;


-- 6. DELIVERY PERFORMANCE

CREATE OR REPLACE VIEW analytics.v_delivery_summary AS
SELECT
    COUNT(*) AS total_orders,

    COUNT(*) FILTER (
        WHERE order_status = 'delivered'
    ) AS delivered_orders,

    COUNT(*) FILTER (
        WHERE delivery_status = 'On Time'
    ) AS on_time_orders,

    COUNT(*) FILTER (
        WHERE delivery_status = 'Delayed'
    ) AS delayed_orders,

    ROUND(
        (
            AVG(delivery_days) FILTER (
                WHERE order_status = 'delivered'
            )
        )::numeric,
        2
    ) AS average_delivery_days,

    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE delivery_status = 'On Time'
        ) /
        NULLIF(
            COUNT(*) FILTER (
                WHERE delivery_status
                    IN ('On Time', 'Delayed')
            ), 0
        ),
        2
    ) AS on_time_delivery_pct

FROM warehouse.fact_orders;


-- 7. PAYMENT METHOD ANALYSIS

CREATE OR REPLACE VIEW analytics.v_payment_analysis AS
SELECT
    p.payment_type,
    COUNT(*) AS payment_transactions,
    COUNT(DISTINCT p.order_id) AS total_orders,
    ROUND(SUM(p.payment_value), 2)
        AS total_payment_value,
    ROUND(AVG(p.payment_value), 2)
        AS average_payment_value
FROM warehouse.fact_payments p
JOIN warehouse.fact_orders o
    ON p.order_id = o.order_id
WHERE o.order_status = 'delivered'
GROUP BY p.payment_type;


-- 8. SELLER PERFORMANCE

CREATE OR REPLACE VIEW analytics.v_seller_performance AS
SELECT
    seller_id,
    seller_state,
    COUNT(DISTINCT order_id) AS total_orders,
    COUNT(*) AS items_sold,
    ROUND(SUM(price), 2) AS total_sales
FROM analytics.v_sales
GROUP BY seller_id, seller_state;


-- 9. CUSTOMER SATISFACTION

CREATE OR REPLACE VIEW analytics.v_review_summary AS
SELECT
    COUNT(*) AS total_reviews,
    ROUND(AVG(review_score), 2)
        AS average_rating,

    COUNT(*) FILTER (
        WHERE review_score >= 4
    ) AS positive_reviews,

    COUNT(*) FILTER (
        WHERE review_score = 3
    ) AS neutral_reviews,

    COUNT(*) FILTER (
        WHERE review_score <= 2
    ) AS negative_reviews,

    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE review_score >= 4
        ) / NULLIF(COUNT(*), 0),
        2
    ) AS satisfaction_pct

FROM warehouse.fact_reviews;


-- 10. STATE-WISE SALES ANALYSIS

CREATE OR REPLACE VIEW analytics.v_state_sales AS
SELECT
    customer_state AS state,
    COUNT(DISTINCT customer_unique_id)
        AS total_customers,
    COUNT(DISTINCT order_id) AS total_orders,
    COUNT(*) AS items_sold,
    ROUND(SUM(price), 2) AS total_sales
FROM analytics.v_sales
GROUP BY customer_state;


-- 11. ORDER STATUS DISTRIBUTION

CREATE OR REPLACE VIEW analytics.v_order_status AS
SELECT
    order_status,
    COUNT(*) AS total_orders,
    ROUND(
        COUNT(*) * 100.0 /
        NULLIF(SUM(COUNT(*)) OVER (), 0),
        2
    ) AS percentage
FROM warehouse.fact_orders
GROUP BY order_status;


-- 12. RATING DISTRIBUTION

CREATE OR REPLACE VIEW analytics.v_rating_distribution AS
SELECT
    review_score,
    COUNT(*) AS total_reviews
FROM warehouse.fact_reviews
GROUP BY review_score;
