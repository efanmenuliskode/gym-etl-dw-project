-- Step 3a: Staging OLTP Schema (staging_db, schema: oltp)
-- Only needed tables and columns from Step 0 mapping. No foreign key constraints.

CREATE SCHEMA IF NOT EXISTS oltp;

CREATE TABLE IF NOT EXISTS oltp.membership (
    mshpid VARCHAR(10),
    mshpname VARCHAR(50),
    mshpprice NUMERIC(10, 2),
    etl_loaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS oltp.member (
    membid VARCHAR(10),
    membname VARCHAR(100),
    membzip VARCHAR(10),
    mshpid VARCHAR(10),
    msdate_payed DATE,
    etl_loaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS oltp.passcategory (
    passcatid VARCHAR(10),
    catname VARCHAR(50),
    price NUMERIC(10, 2),
    etl_loaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS oltp.onedaypass (
    passdate DATE,
    passcatid VARCHAR(10),
    membid VARCHAR(10),
    etl_loaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS oltp.merchandise (
    mrchid VARCHAR(10),
    mrchname VARCHAR(100),
    mrchprice NUMERIC(10, 2),
    etl_loaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS oltp.saletransact (
    strid VARCHAR(20),
    trans_date DATE,
    membid VARCHAR(10),
    etl_loaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS oltp.soldvia (
    strid VARCHAR(20),
    mrchid VARCHAR(10),
    quantity INT,
    etl_loaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS oltp.special_events (
    corp_cust_id VARCHAR(10),
    corp_name_location VARCHAR(150),
    event_type_code VARCHAR(10),
    event_type VARCHAR(100),
    event_date DATE,
    amount_charged NUMERIC(10, 2),
    etl_loaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
