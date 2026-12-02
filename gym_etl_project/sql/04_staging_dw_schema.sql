-- Step 3b: Staging DW Schema (staging_db, schema: dw)
-- Same structure as final dw_db star schema.

CREATE SCHEMA IF NOT EXISTS dw;

CREATE TABLE IF NOT EXISTS dw.dim_date (
    date_key INT PRIMARY KEY,
    full_date DATE NOT NULL,
    day INT NOT NULL,
    month INT NOT NULL,
    month_name VARCHAR(20) NOT NULL,
    quarter INT NOT NULL,
    year INT NOT NULL,
    day_of_week VARCHAR(15) NOT NULL,
    is_weekend BOOLEAN NOT NULL
);

CREATE TABLE IF NOT EXISTS dw.dim_member (
    member_key INT PRIMARY KEY,
    member_id VARCHAR(10) NOT NULL,
    member_name VARCHAR(100) NOT NULL,
    zip_code VARCHAR(10)
);

CREATE TABLE IF NOT EXISTS dw.dim_item (
    item_key INT PRIMARY KEY,
    item_type VARCHAR(20) NOT NULL,
    source_id VARCHAR(20) NOT NULL,
    item_name VARCHAR(100) NOT NULL,
    unit_price NUMERIC(10, 2) NOT NULL
);

CREATE TABLE IF NOT EXISTS dw.fact_gym_revenue (
    revenue_id INT PRIMARY KEY,
    date_key INT NOT NULL REFERENCES dw.dim_date(date_key),
    member_key INT NOT NULL REFERENCES dw.dim_member(member_key),
    item_key INT NOT NULL REFERENCES dw.dim_item(item_key),
    quantity INT NOT NULL,
    total_amount NUMERIC(10, 2) NOT NULL
);
