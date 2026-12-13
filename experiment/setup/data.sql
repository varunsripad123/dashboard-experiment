-- Synthetic loans. Every row is made up. "Today" for the test is 2026-12-01.
-- Each loan is placed to hit one trap in the original report.
USE fineract_exp;
SET @today = DATE '2026-12-01';

INSERT INTO m_office VALUES (1,'Head Office','.'), (2,'Branch North','.2.'), (3,'Branch South','.3.');
INSERT INTO m_client VALUES (1,1),(2,1),(3,2),(4,2),(5,2),(6,3),(7,3);
INSERT INTO m_organisation_currency VALUES ('USD','US Dollar'), ('EUR','Euro');   -- GBP deliberately missing

--                      id client cur  status disbursed interest prinPaid intPaid
INSERT INTO m_loan VALUES
 ( 1, 1,'USD',300, 10000, 1200, 4000, 500),   -- active, no arrears row
 ( 2, 1,'USD',300,  5000,  600, 1000, 100),   -- 0 days overdue
 ( 3, 2,'USD',300,  8000,  900, 2000, 200),   -- 1 day
 ( 4, 2,'USD',300, 12000, 1500, 3000, 300),   -- 30 days
 ( 5, 3,'USD',300,  7000,  800, 1000, 100),   -- 31 days
 ( 6, 3,'USD',300,  9000, 1000, 2500, 250),   -- 60 days
 ( 7, 4,'USD',300,  6000,  700,  500,  50),   -- 61 days
 ( 8, 4,'USD',300, 15000, 1800, 5000, 600),   -- 90 days
 ( 9, 5,'USD',300,  4000,  400,    0,   0),   -- 91 days
 (10, 5,'USD',300, 20000, 2400, 2000, 200),   -- 180 days
 (11, 6,'USD',300,  3000,  300,    0,   0),   -- 181 days
 (12, 6,'USD',300, 11000, 1300, 1000, 100),   -- 360 days
 (13, 7,'USD',300,  2500,  250,    0,   0),   -- 361 days
 (14, 7,'USD',300,  5000,  500, 2500, 250),   -- arrears row with no date
 (15, 1,'USD',300,  6000,  600, 3000, 300),   -- overdue date in the future
 (16, 2,'USD',600,  9000,  900, 9000, 900),   -- closed loan with an old arrears row
 (17, 3,'USD',100,  4000,    0,    0,   0),   -- submitted, not yet active
 (18, 3,'EUR',300,  7000,  700, 1000, 100),   -- second currency, 15 days
 (19, 6,'EUR',300,  9000,  900,    0,   0),   -- second currency, 200 days
 (20, 1,'EUR',300,  3000,  300, 1500, 150),   -- second currency, no arrears row
 (21, 4,'GBP',300,  5000,  500,    0,   0);   -- currency not configured, 45 days

--                                   loan prinOverdue intOverdue overdue since
INSERT INTO m_loan_arrears_aging VALUES
 ( 2,  200,  20, @today),
 ( 3,  400,  40, @today - INTERVAL   1 DAY),
 ( 4,  900,  90, @today - INTERVAL  30 DAY),
 ( 5,  700,  70, @today - INTERVAL  31 DAY),
 ( 6, 1500, 150, @today - INTERVAL  60 DAY),
 ( 7, 1100, 110, @today - INTERVAL  61 DAY),
 ( 8, 3000, 300, @today - INTERVAL  90 DAY),
 ( 9, 1300, 130, @today - INTERVAL  91 DAY),
 (10, 6000, 600, @today - INTERVAL 180 DAY),
 (11, 1700, 170, @today - INTERVAL 181 DAY),
 (12, 5000, 500, @today - INTERVAL 360 DAY),
 (13, 2500, 250, @today - INTERVAL 361 DAY),
 (14,  800,  80, NULL),
 (15,  100,  10, @today + INTERVAL   5 DAY),
 (16, 1000, 100, @today - INTERVAL  45 DAY),
 (18,  600,  60, @today - INTERVAL  15 DAY),
 (19, 4000, 400, @today - INTERVAL 200 DAY),
 (21, 2000, 200, @today - INTERVAL  45 DAY);
