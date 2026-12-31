"""Creates made-up payroll data for November 2026, with planted errors.
Everything is invented: staff IDs, salaries, exchange rates and deduction rates.
The answer key is saved separately. The checks never read it."""
import csv, json, os, random, sys
random.seed(int(os.environ.get('SEED', 2611)))
CLEAN = '--clean' in sys.argv            # same data with no planted errors, used to test for false alarms
OUT = os.environ.get('OUT') or ('data_clean' if CLEAN else 'data')
os.makedirs(OUT, exist_ok=True)

COUNTRIES = {'Senegal': ('XOF', 560.0, 110), 'Uganda': ('UGX', 3600.0, 80), 'Sierra Leone': ('SLE', 23.5, 50)}
OLD_RATE = {'Uganda': 3690.0}
CENTERS = ['Operations', 'Support', 'Engineering', 'Finance']
DEDUCT, EMPLOYER = 0.12, 0.15            # simple made-up rates, not real tax rules
r2 = lambda x: round(x + 1e-9, 2)

hris, n = [], 1000
for c, (cur, rate, size) in COUNTRIES.items():
    for _ in range(size):
        n += 1
        usd = random.choice([420, 480, 560, 650, 780, 920, 1150, 1400, 1800, 2300])
        step = 1000 if cur != 'SLE' else 50
        hris.append(dict(employee_id=f'E{n}', country=c, currency=cur, cost_center=random.choices(CENTERS, [45, 30, 15, 10])[0],
            hire_date=f'20{random.randint(22,25)}-{random.randint(1,12):02d}-01', termination_date='',
            monthly_salary=float(round(usd * rate / step) * step)))
pool = hris[:]; random.shuffle(pool)
take = lambda k, f=lambda e: True: [pool.remove(e) or e for e in [e for e in pool if f(e)][:k]]
key = {}
# Normal situations that must NOT be flagged
for e in take(6): e['hire_date'] = f'2026-11-{random.choice([4, 6, 9, 11, 16]):02d}'
for e in take(3): e['termination_date'] = f'2026-11-{random.choice([10, 13, 20]):02d}'
late = take(4)
for e in late: e['hire_date'] = f'2026-11-{random.choice([23, 24, 25]):02d}'
# People chosen for the planted errors
left = take(2); missing = take(3); raised = take(4); double = take(1); net = take(2); moved = take(5)
if not CLEAN:
    for e in left: e['termination_date'] = '2026-10-30'
    for e in missing: e['hire_date'] = f'2026-11-{random.choice([2, 5, 9]):02d}'

def days(e):
    a = int(e['hire_date'][8:]) if e['hire_date'] >= '2026-11-01' else 1
    b = int(e['termination_date'][8:]) if e['termination_date'] >= '2026-11-01' else 30
    return b - a + 1
def line(e, salary=None, center=None, d=None):
    g = r2((salary or e['monthly_salary']) * (d or days(e)) / 30)
    if e['currency'] != 'SLE': g = float(round(g))
    k = lambda x: float(round(x)) if e['currency'] != 'SLE' else r2(x)
    ded = k(g * DEDUCT)
    return dict(employee_id=e['employee_id'], country=e['country'], cost_center=center or e['cost_center'],
                gross=g, deductions=ded, net=r2(g - ded), employer_cost=k(g * EMPLOYER))
pay = []
for e in hris:
    if e in late or (not CLEAN and e in missing): continue
    if not CLEAN and e in left: pay.append(line(e, d=30)); continue
    if not CLEAN and e in raised: pay.append(line(e, salary=round(e['monthly_salary'] / 1.1, 0))); continue
    if not CLEAN and e in moved: pay.append(line(e, center=random.choice([x for x in CENTERS if x != e['cost_center']]))); continue
    p = line(e); pay.append(p)
    if not CLEAN and e in double: pay.append(dict(p))
    if not CLEAN and e in net: p['net'] = r2(p['net'] - round(p['gross'] * 0.05))
if not CLEAN:
    ghost = dict(employee_id='E9001', country='Uganda', currency='UGX', cost_center='Operations', hire_date='2025-01-01', termination_date='', monthly_salary=2340000.0)
    pay.append(line(ghost))
random.shuffle(pay)

# General ledger: one line per country, cost center and account, in USD
gl = []
for c, (cur, rate, _) in COUNTRIES.items():
    used = rate if CLEAN else OLD_RATE.get(c, rate)
    for cc in CENTERS:
        rows = [p for p in pay if p['country'] == c and p['cost_center'] == cc]
        for acct in ('gross', 'employer_cost'):
            gl.append(dict(country=c, cost_center=cc, account=acct, fx_rate=used, amount_usd=r2(sum(r2(p[acct] / used) for p in rows))))
if not CLEAN:
    gl = [g for g in gl if not (g['country'] == 'Senegal' and g['cost_center'] == 'Support' and g['account'] == 'employer_cost')]
    a = next(g for g in gl if (g['country'], g['cost_center'], g['account']) == ('Sierra Leone', 'Engineering', 'gross'))
    b = next(g for g in gl if (g['country'], g['cost_center'], g['account']) == ('Sierra Leone', 'Operations', 'gross'))
    amt = 1400.0; a['amount_usd'] = r2(a['amount_usd'] - amt); b['amount_usd'] = r2(b['amount_usd'] + amt)
    ids = lambda L: sorted(e['employee_id'] for e in L)
    key = {'Left, but still paid': ids(left), 'New starter not paid': ids(missing), 'Pay differs from HR record': ids(raised), 'Paid twice': ids(double),
           'Take-home pay does not add up': ids(net), 'Wrong cost center': ids(moved), 'Not in HR records': ['E9001'],
           'GL: old exchange rate': ['Uganda'], 'GL: line missing': ['Senegal/Support/employer_cost'],
           'GL: wrong cost center': ['Sierra Leone/Engineering/gross', 'Sierra Leone/Operations/gross']}
def save(name, rows):
    with open(f'{OUT}/{name}.csv', 'w', newline='', encoding='utf8') as f:
        w = csv.DictWriter(f, rows[0].keys()); w.writeheader(); w.writerows(rows)
save('hr_records', hris); save('payroll_report', pay); save('general_ledger', gl)
save('agreed_rates', [dict(country=c, currency=v[0], rate_per_usd=v[1]) for c, v in COUNTRIES.items()])
json.dump(key, open(f'{OUT}/answer_key.json', 'w'), indent=1)
print(OUT, len(hris), 'staff', len(pay), 'payroll lines', len(gl), 'ledger lines')
