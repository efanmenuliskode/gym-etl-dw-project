-- Step 2a: OLTP Schema (oltp_db)
-- Source 1 (Fit-World Gym Operational Tables) + Source 2 (Special Events Table)

CREATE TABLE IF NOT EXISTS membership (
    mshpid VARCHAR(10) PRIMARY KEY,
    mshpname VARCHAR(50) NOT NULL,
    mshpprice NUMERIC(10, 2) NOT NULL
);

CREATE TABLE IF NOT EXISTS member (
    membid VARCHAR(10) PRIMARY KEY,
    membname VARCHAR(100) NOT NULL,
    membzip VARCHAR(10),
    mshpid VARCHAR(10) REFERENCES membership(mshpid),
    msdate_payed DATE NOT NULL
);

CREATE TABLE IF NOT EXISTS passcategory (
    passcatid VARCHAR(10) PRIMARY KEY,
    catname VARCHAR(50) NOT NULL,
    price NUMERIC(10, 2) NOT NULL
);

CREATE TABLE IF NOT EXISTS onedaypass (
    passid VARCHAR(20) PRIMARY KEY,
    passdate DATE NOT NULL,
    passcatid VARCHAR(10) REFERENCES passcategory(passcatid),
    membid VARCHAR(10) REFERENCES member(membid)
);

CREATE TABLE IF NOT EXISTS merchandise (
    mrchid VARCHAR(10) PRIMARY KEY,
    mrchname VARCHAR(100) NOT NULL,
    mrchprice NUMERIC(10, 2) NOT NULL
);

CREATE TABLE IF NOT EXISTS saletransact (
    strid VARCHAR(20) PRIMARY KEY,
    trans_date DATE NOT NULL,
    membid VARCHAR(10) REFERENCES member(membid)
);

CREATE TABLE IF NOT EXISTS soldvia (
    strid VARCHAR(20) REFERENCES saletransact(strid),
    mrchid VARCHAR(10) REFERENCES merchandise(mrchid),
    quantity INT NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (strid, mrchid)
);

-- Source 2: Fit-World Gym Special Events Table (raw operational format)
CREATE TABLE IF NOT EXISTS special_events (
    corp_cust_id VARCHAR(10) PRIMARY KEY,
    corp_name_location VARCHAR(150) NOT NULL,
    event_type_code VARCHAR(10) NOT NULL,
    event_type VARCHAR(100) NOT NULL,
    event_date DATE NOT NULL,
    amount_charged NUMERIC(10, 2) NOT NULL
);
