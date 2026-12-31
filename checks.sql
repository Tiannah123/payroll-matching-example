-- Payroll period: 1 to 30 November 2026. Payroll cut-off: 20 November.
-- 1. What HR says each person should be paid, in local currency (pro-rated for people who join or leave mid-month)
CREATE VIEW expected AS
SELECT h.*, r.rate_per_usd AS rate,
  h.monthly_salary * (
    CASE WHEN h.termination_date BETWEEN '2026-11-01' AND '2026-11-30' THEN CAST(SUBSTR(h.termination_date, 9) AS INT) ELSE 30 END
    - CASE WHEN h.hire_date >= '2026-11-01' THEN CAST(SUBSTR(h.hire_date, 9) AS INT) ELSE 1 END + 1) / 30.0 AS due
FROM hr_records h JOIN agreed_rates r USING (country)
WHERE h.termination_date = '' OR h.termination_date >= '2026-11-01';

-- 2. One row per person from the payroll report, so a double payment cannot hide or inflate another check
CREATE VIEW paid AS
SELECT p.employee_id, p.country, p.cost_center, COUNT(*) AS times, SUM(p.gross) AS total_gross, MIN(p.gross) AS gross,
       MIN(p.deductions) AS deductions, MIN(p.net) AS net, r.rate_per_usd AS rate
FROM payroll_report p JOIN agreed_rates r USING (country) GROUP BY p.employee_id;

-- 3. People. usd = effect on payroll gross pay compared with HR (positive means payroll paid more)
CREATE VIEW people_exceptions AS
SELECT 'New starter not paid' AS problem, e.employee_id, e.country, ROUND(-e.due / e.rate, 2) AS usd, e.due AS hr_value, 0 AS payroll_value
FROM expected e LEFT JOIN paid p USING (employee_id)
WHERE p.employee_id IS NULL AND e.hire_date <= '2026-11-20'          -- joined before the cut-off, so should be paid now
UNION ALL
SELECT 'Joined after the cut-off', e.employee_id, e.country, ROUND(-e.due / e.rate, 2), e.due, 0
FROM expected e LEFT JOIN paid p USING (employee_id)
WHERE p.employee_id IS NULL AND e.hire_date > '2026-11-20'           -- normal: paid in December
UNION ALL
SELECT 'Left, but still paid', p.employee_id, p.country, ROUND(p.gross / p.rate, 2), 0, p.gross
FROM paid p JOIN hr_records h USING (employee_id)
WHERE h.termination_date <> '' AND h.termination_date < '2026-11-01'
UNION ALL
SELECT 'Not in HR records', p.employee_id, p.country, ROUND(p.gross / p.rate, 2), 0, p.gross
FROM paid p LEFT JOIN hr_records h USING (employee_id) WHERE h.employee_id IS NULL
UNION ALL
SELECT 'Paid twice', employee_id, country, ROUND((total_gross - gross) / rate, 2), gross, total_gross FROM paid WHERE times > 1
UNION ALL
SELECT 'Pay differs from HR record', e.employee_id, e.country, ROUND((p.gross - e.due) / e.rate, 2), e.due, p.gross
FROM expected e JOIN paid p USING (employee_id) WHERE ABS(p.gross - e.due) / e.rate > 0.05
UNION ALL
SELECT 'Take-home pay does not add up', employee_id, country, ROUND((net - (gross - deductions)) / rate, 2), gross - deductions, net
FROM paid WHERE ABS(net - (gross - deductions)) / rate > 0.05
UNION ALL
SELECT 'Wrong cost center', e.employee_id, e.country, 0, e.cost_center, p.cost_center
FROM expected e JOIN paid p USING (employee_id) WHERE e.cost_center <> p.cost_center;

-- 4. Payroll against the general ledger, by country, cost center and account
CREATE VIEW payroll_lines AS
SELECT country, cost_center, 'gross' AS account, gross AS amount FROM payroll_report
UNION ALL SELECT country, cost_center, 'employer_cost', employer_cost FROM payroll_report;

CREATE VIEW ledger_compare AS
WITH used AS (SELECT country, MAX(fx_rate) AS used_rate FROM general_ledger GROUP BY country)
SELECT l.country, l.cost_center, l.account, r.rate_per_usd AS agreed_rate, u.used_rate,
  ROUND(SUM(ROUND(l.amount / r.rate_per_usd + 1e-9, 2)), 2) AS payroll_usd,      -- at the agreed rate
  ROUND(SUM(ROUND(l.amount / u.used_rate + 1e-9, 2)), 2) AS payroll_at_used_rate,
  g.amount_usd AS ledger_usd
FROM payroll_lines l JOIN agreed_rates r USING (country) JOIN used u USING (country)
LEFT JOIN general_ledger g ON g.country = l.country AND g.cost_center = l.cost_center AND g.account = l.account
GROUP BY l.country, l.cost_center, l.account;

CREATE VIEW ledger_exceptions AS
SELECT 'GL: old exchange rate' AS problem, country AS item, ROUND(SUM(payroll_at_used_rate - payroll_usd), 2) AS usd
FROM ledger_compare WHERE used_rate <> agreed_rate GROUP BY country
UNION ALL
SELECT 'GL: line missing', country || '/' || cost_center || '/' || account, ROUND(-payroll_at_used_rate, 2) FROM ledger_compare WHERE ledger_usd IS NULL
UNION ALL
SELECT 'GL: wrong cost center', a.country || '/' || a.cost_center || '/' || a.account, ROUND(a.ledger_usd - a.payroll_at_used_rate, 2)
FROM ledger_compare a JOIN ledger_compare b ON a.country = b.country AND a.account = b.account AND a.cost_center <> b.cost_center
WHERE ABS(a.ledger_usd - a.payroll_at_used_rate) > 0.05                -- one center is over by what another is under
  AND ABS((a.ledger_usd - a.payroll_at_used_rate) + (b.ledger_usd - b.payroll_at_used_rate)) < 0.05
UNION ALL
SELECT 'GL: unexplained', a.country || '/' || a.cost_center || '/' || a.account, ROUND(a.ledger_usd - a.payroll_at_used_rate, 2)
FROM ledger_compare a WHERE ABS(a.ledger_usd - a.payroll_at_used_rate) > 0.05
  AND NOT EXISTS (SELECT 1 FROM ledger_compare b WHERE a.country = b.country AND a.account = b.account AND a.cost_center <> b.cost_center
    AND ABS((a.ledger_usd - a.payroll_at_used_rate) + (b.ledger_usd - b.payroll_at_used_rate)) < 0.05);
