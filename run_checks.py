"""Loads the files, runs checks.sql, then compares the result with the answer key."""
import csv, json, sqlite3, sys
def load(folder):
    db = sqlite3.connect(':memory:'); db.row_factory = sqlite3.Row
    for t in ('hr_records', 'payroll_report', 'general_ledger', 'agreed_rates'):
        rows = list(csv.DictReader(open(f'{folder}/{t}.csv', encoding='utf8')))
        num = {'monthly_salary', 'gross', 'deductions', 'net', 'employer_cost', 'fx_rate', 'amount_usd', 'rate_per_usd'}
        db.execute(f"CREATE TABLE {t} ({','.join(c + (' REAL' if c in num else ' TEXT') for c in rows[0])})")
        db.executemany(f"INSERT INTO {t} VALUES ({','.join('?' * len(rows[0]))})", [list(r.values()) for r in rows])
    db.executescript(open('checks.sql', encoding='utf8').read())
    return db
def found(db):
    out = {}
    for r in db.execute("SELECT problem, employee_id item FROM people_exceptions WHERE problem <> 'Joined after the cut-off' UNION ALL SELECT problem, item FROM ledger_exceptions"):
        out.setdefault(r['problem'], []).append(r['item'])
    return {k: sorted(v) for k, v in out.items()}
def walk(db):
    q = lambda s: db.execute(s).fetchone()[0] or 0
    hr = q('SELECT SUM(ROUND(due / rate, 2)) FROM expected')
    pay = q('SELECT SUM(ROUND(gross / rate_per_usd, 2)) FROM payroll_report JOIN agreed_rates USING (country)')
    people = q("SELECT SUM(usd) FROM people_exceptions WHERE problem <> 'Take-home pay does not add up'")
    total = q('SELECT SUM(payroll_usd) FROM ledger_compare'); led = q('SELECT SUM(amount_usd) FROM general_ledger')
    gl = q('SELECT SUM(usd) FROM ledger_exceptions')
    return dict(hr=hr, pay=pay, people=people, left1=pay - hr - people, total=total, ledger=led, gl=gl, left2=led - total - gl)
if __name__ == '__main__':
    db = load('data'); got = found(db); key = json.load(open('data/answer_key.json'))
    print('Matches the answer key exactly:', got == {k: sorted(v) for k, v in key.items()})
    for r in db.execute('SELECT problem, COUNT(*) n, ROUND(SUM(usd),2) usd FROM people_exceptions GROUP BY 1 UNION ALL SELECT problem, COUNT(*), ROUND(SUM(usd),2) FROM ledger_exceptions GROUP BY 1'): print(tuple(r))
    print({k: round(v, 2) for k, v in walk(db).items()})
    c = load('data_clean'); print('Problems found in clean data:', found(c)); print({k: round(v, 2) for k, v in walk(c).items()})
