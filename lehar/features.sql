-- What a careful credit officer would work out from a bank statement and GST returns.
-- Tables: bank(biz, n, day, type, mode, narration, party, amount, balance), gst(biz, month, sales)

-- 1. Circular money: the same party pays in and gets nearly the same amount back within 3 days.
CREATE OR REPLACE TABLE circular AS
SELECT i.biz, i.n AS n_in, o.n AS n_out, i.day, i.amount
FROM bank i JOIN bank o
  ON o.biz = i.biz AND o.party = i.party AND o.type = 'DEBIT'
 AND o.day BETWEEN i.day AND i.day + 3 AND o.amount >= 0.9 * i.amount
WHERE i.type = 'CREDIT' AND i.party > 0 AND i.narration = 'NEFT CR';

CREATE OR REPLACE VIEW real_entries AS
SELECT * FROM bank WHERE n NOT IN (SELECT n_in FROM circular UNION ALL SELECT n_out FROM circular);

-- 2. Each month: sales in, running costs out, and what is left before the family is paid.
CREATE OR REPLACE TABLE months AS
SELECT biz, day // 30 AS month,
       SUM(amount) FILTER (type = 'CREDIT') AS sales,
       COALESCE(SUM(amount) FILTER (narration IN ('NEFT DR SUPPLIER', 'RENT', 'SALARY', 'NACH EMI')), 0) AS costs,
       COALESCE(SUM(amount) FILTER (narration = 'NEFT DR SUPPLIER'), 0) AS goods,
       COALESCE(SUM(amount) FILTER (narration = 'NACH EMI'), 0) AS old_emi
FROM real_entries GROUP BY ALL;

-- 3. What the family needs in a normal month. The median ignores the big withdrawals after a good month.
CREATE OR REPLACE TABLE family AS
SELECT biz, MEDIAN(amount) * 30 / 7 AS need FROM bank WHERE narration = 'UPI SELF' GROUP BY biz;

-- 4. Closing balance each day, carried forward on days with no entries.
CREATE OR REPLACE TABLE closing AS
SELECT biz, day, LAST(balance ORDER BY n) AS balance FROM bank GROUP BY ALL;

CREATE OR REPLACE TABLE features AS
WITH m AS (SELECT biz, AVG(sales) AS avg_sales, AVG(costs) AS avg_costs, AVG(old_emi) AS old_emi FROM months GROUP BY biz),
returned AS (SELECT biz, COUNT(*) FILTER (day >= 180) AS returns_6m, COUNT(*) AS returns_12m
             FROM bank WHERE narration LIKE 'RETURN CHARGES%' GROUP BY biz),
cash AS (SELECT c.biz, MEDIAN(c.balance) FILTER (day >= 270) AS usual_balance,
                AVG((c.balance < 0.1 * (m.avg_costs + f.need))::INT) AS low_days
         FROM closing c JOIN m USING (biz) JOIN family f USING (biz) GROUP BY c.biz),
buyers AS (SELECT biz, MAX(total) AS biggest FROM
             (SELECT biz, party, SUM(amount) AS total FROM real_entries WHERE narration = 'NEFT CR' GROUP BY ALL) GROUP BY biz),
notes AS (SELECT biz, SUM(amount) FILTER (narration = 'CASH DEPOSIT') AS cash_in, SUM(amount) FILTER (type = 'CREDIT') AS credits
          FROM real_entries GROUP BY biz),
ring AS (SELECT biz, SUM(amount) FILTER (day >= 270) AS late_ring, COUNT(*) AS rings FROM circular GROUP BY biz),
late AS (SELECT biz, SUM(amount) AS late_credits FROM bank WHERE type = 'CREDIT' AND day >= 270 GROUP BY biz),
tax AS (SELECT a.biz, SUM(a.sales) AS gst_year, SUM(a.sales) / SUM(p.sales) - 1 AS growth,
               STDDEV(LN(a.sales / p.sales)) AS erratic
        FROM gst a JOIN gst p ON p.biz = a.biz AND p.month = a.month - 12 WHERE a.month >= 0 GROUP BY a.biz)
SELECT m.biz, m.avg_sales, m.avg_costs, f.need AS family_need, m.old_emi,
       COALESCE(r.returns_6m, 0) AS returns_6m, COALESCE(r.returns_12m, 0) AS returns_12m,
       c.usual_balance, c.low_days,
       COALESCE(b.biggest, 0) / n.credits AS buyer_share,
       COALESCE(n.cash_in, 0) / n.credits AS cash_share,
       COALESCE(k.late_ring, 0) / l.late_credits AS circular_share, COALESCE(k.rings, 0) AS circular_times,
       t.growth, t.erratic, t.gst_year / (12 * m.avg_sales) AS gst_to_bank
FROM m JOIN family f USING (biz) JOIN cash c USING (biz) JOIN notes n USING (biz) JOIN late l USING (biz) JOIN tax t USING (biz)
LEFT JOIN returned r USING (biz) LEFT JOIN buyers b USING (biz) LEFT JOIN ring k USING (biz)
ORDER BY m.biz;
