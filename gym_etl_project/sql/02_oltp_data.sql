-- Step 2b: OLTP Sample Data (oltp_db)
-- Data from Source 1 & Source 2 screenshots

TRUNCATE TABLE soldvia, saletransact, onedaypass, member, membership, passcategory, merchandise, special_events RESTART IDENTITY CASCADE;

INSERT INTO membership (mshpid, mshpname, mshpprice) VALUES
('M1', 'Platinum', 1000.00),
('M2', 'Gold', 800.00),
('M3', 'Value', 300.00);

INSERT INTO member (membid, membname, membzip, mshpid, msdate_payed) VALUES
('111', 'Joe', '60611', 'M1', '2004-01-01'),
('222', 'Mary', '60640', 'M3', '2004-01-01'),
('333', 'Sue', '60611', 'M3', '2004-01-01');

INSERT INTO passcategory (passcatid, catname, price) VALUES
('PSA', 'Adult', 20.00),
('PSS', 'Senior', 10.00),
('PSK', 'Kid', 3.00);

INSERT INTO onedaypass (passid, passdate, passcatid, membid) VALUES
('1-001', '2004-01-01', 'PSA', '111'),
('1-002', '2004-01-01', 'PSA', '333'),
('1-003', '2004-01-02', 'PSK', '333');

INSERT INTO merchandise (mrchid, mrchname, mrchprice) VALUES
('AP1', 'T-shirt', 11.00),
('AP2', 'Hat', 9.00),
('EQ1', 'Jump Rope', 12.00);

INSERT INTO saletransact (strid, trans_date, membid) VALUES
('11111', '2004-01-01', '333'),
('11112', '2004-01-02', '222'),
('11113', '2004-01-03', '111');

INSERT INTO soldvia (strid, mrchid, quantity) VALUES
('11111', 'AP1', 1),
('11111', 'AP2', 1),
('11112', 'AP2', 1),
('11113', 'EQ1', 3);

-- Source 2: Special Events
INSERT INTO special_events (corp_cust_id, corp_name_location, event_type_code, event_type, event_date, amount_charged) VALUES
('CC1', 'Sears, Chicago 60640', 'L-A', 'All Day Rental,', '2004-01-04', 3500.00),
('CC2', 'Boeing, Chicago 60611', 'L-H', 'Half Day Rental,', '2004-01-05', 2200.00);
