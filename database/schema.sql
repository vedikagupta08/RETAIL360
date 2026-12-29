
CREATE SCHEMA IF NOT EXISTS warehouse;

-- Remove old warehouse tables in dependency order

DROP TABLE IF EXISTS warehouse.fact_reviews;
DROP TABLE IF EXISTS warehouse.fact_payments;
DROP TABLE IF EXISTS warehouse.fact_sales;
DROP TABLE IF EXISTS warehouse.fact_orders;

DROP TABLE IF EXISTS warehouse.dim_customer;
DROP TABLE IF EXISTS warehouse.dim_product;
DROP TABLE IF EXISTS warehouse.dim_seller;
DROP TABLE IF EXISTS warehouse.dim_date;


-- 1. CUSTOMER DIMENSION

CREATE TABLE warehouse.dim_customer (
    customer_key BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id TEXT UNIQUE NOT NULL,
    customer_unique_id TEXT NOT NULL,
    customer_zip_code_prefix TEXT,
    customer_city TEXT,
    customer_state TEXT
);


-- 2. PRODUCT DIMENSION

CREATE TABLE warehouse.dim_product (
    product_key BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    product_id TEXT UNIQUE NOT NULL,
    category TEXT,
    category_english TEXT,
    product_weight_g DOUBLE PRECISION,
    product_length_cm DOUBLE PRECISION,
    product_height_cm DOUBLE PRECISION,
    product_width_cm DOUBLE PRECISION
);


-- 3. SELLER DIMENSION

CREATE TABLE warehouse.dim_seller (
    seller_key BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    seller_id TEXT UNIQUE NOT NULL,
    seller_zip_code_prefix TEXT,
    seller_city TEXT,
    seller_state TEXT
);


-- 4. DATE DIMENSION

CREATE TABLE warehouse.dim_date (
    date_key INTEGER PRIMARY KEY,
    full_date DATE UNIQUE NOT NULL,
    year INTEGER,
    quarter INTEGER,
    month INTEGER,
    month_name TEXT,
    day INTEGER,
    day_name TEXT,
    week_number INTEGER,
    is_weekend BOOLEAN
);


-- 5. ORDER FACT TABLE

CREATE TABLE warehouse.fact_orders (
    order_id TEXT PRIMARY KEY,

    customer_key BIGINT NOT NULL
        REFERENCES warehouse.dim_customer(customer_key),

    date_key INTEGER NOT NULL
        REFERENCES warehouse.dim_date(date_key),

    order_status TEXT,
    purchase_timestamp TIMESTAMP,
    delivered_timestamp TIMESTAMP,
    estimated_delivery_timestamp TIMESTAMP,
    delivery_days DOUBLE PRECISION,
    delivery_delay_days DOUBLE PRECISION,
    delivery_status TEXT
);


-- 6. SALES FACT TABLE

CREATE TABLE warehouse.fact_sales (
    sales_key BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    order_id TEXT NOT NULL
        REFERENCES warehouse.fact_orders(order_id),

    order_item_id INTEGER NOT NULL,

    customer_key BIGINT NOT NULL
        REFERENCES warehouse.dim_customer(customer_key),

    product_key BIGINT NOT NULL
        REFERENCES warehouse.dim_product(product_key),

    seller_key BIGINT NOT NULL
        REFERENCES warehouse.dim_seller(seller_key),

    date_key INTEGER NOT NULL
        REFERENCES warehouse.dim_date(date_key),

    price NUMERIC(14, 2) NOT NULL,
    freight_value NUMERIC(14, 2) NOT NULL,
    total_item_value NUMERIC(14, 2) NOT NULL,

    UNIQUE (order_id, order_item_id)
);


-- 7. PAYMENT FACT TABLE

CREATE TABLE warehouse.fact_payments (
    payment_key BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    order_id TEXT NOT NULL
        REFERENCES warehouse.fact_orders(order_id),

    customer_key BIGINT NOT NULL
        REFERENCES warehouse.dim_customer(customer_key),

    date_key INTEGER NOT NULL
        REFERENCES warehouse.dim_date(date_key),

    payment_sequential INTEGER,
    payment_type TEXT,
    payment_installments INTEGER,
    payment_value NUMERIC(14, 2),

    UNIQUE (order_id, payment_sequential)
);


-- 8. REVIEW FACT TABLE

CREATE TABLE warehouse.fact_reviews (
    review_key BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    review_id TEXT,

    order_id TEXT NOT NULL
        REFERENCES warehouse.fact_orders(order_id),

    customer_key BIGINT NOT NULL
        REFERENCES warehouse.dim_customer(customer_key),

    date_key INTEGER NOT NULL
        REFERENCES warehouse.dim_date(date_key),

    review_score INTEGER
        CHECK (review_score BETWEEN 1 AND 5),

    review_comment_title TEXT,
    review_comment_message TEXT,
    review_creation_date TIMESTAMP,
    has_written_review BOOLEAN
);


-- INDEXES FOR ANALYTICAL QUERIES

CREATE INDEX idx_sales_date
ON warehouse.fact_sales(date_key);

CREATE INDEX idx_sales_customer
ON warehouse.fact_sales(customer_key);

CREATE INDEX idx_sales_product
ON warehouse.fact_sales(product_key);

CREATE INDEX idx_sales_seller
ON warehouse.fact_sales(seller_key);

CREATE INDEX idx_sales_order
ON warehouse.fact_sales(order_id);

CREATE INDEX idx_orders_date
ON warehouse.fact_orders(date_key);

CREATE INDEX idx_orders_customer
ON warehouse.fact_orders(customer_key);

CREATE INDEX idx_payments_order
ON warehouse.fact_payments(order_id);

CREATE INDEX idx_reviews_order
ON warehouse.fact_reviews(order_id);
