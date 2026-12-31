import html
from run_checks import load, found, walk
db = load('data'); w = walk(db)
css = open('style.css', encoding='utf8').read()
P = {}
for r in db.execute('SELECT problem, COUNT(*) n, SUM(usd) usd FROM people_exceptions GROUP BY 1 UNION ALL SELECT problem, COUNT(*), SUM(usd) FROM ledger_exceptions GROUP BY 1'): P[r[0]] = (r[1], round(r[2], 2))
m = lambda x: ('−' if x < 0 else '') + f'${abs(x):,.2f}'
s = lambda x: ('−' if x < 0 else '+') + f'${abs(x):,.2f}'
A = lambda k: abs(P[k][1]); N = lambda k: P[k][0]
under_k = ['New starter not paid', 'Pay differs from HR record', 'Take-home pay does not add up']; over_k = ['Left, but still paid', 'Not in HR records', 'Paid twice']
under, un = sum(map(A, under_k)), sum(map(N, under_k)); over, on = sum(map(A, over_k)), sum(map(N, over_k))
gap = w['pay'] - w['hr']
bridge = ['New starter not paid', 'Joined after the cut-off', 'Pay differs from HR record', 'Left, but still paid', 'Not in HR records', 'Paid twice']
bridge.sort(key=lambda k: -A(k)); assert abs(sum(P[k][1] for k in bridge) - gap) < .01
mx = max(map(A, bridge)); label = {'Joined after the cut-off': 'Joined after the cut-off (paid in December)'}
rows = ''.join(f"<tr><td>{label.get(k,k)}</td><td class=n>{N(k)}</td><td class=b><i class='{'t' if 'cut-off' in k else ''}' style='width:{A(k)/mx*100:.1f}%'></i></td><td class=n>{s(P[k][1])}</td></tr>" for k in bridge)
todo = [('New starter not paid', 'Pay them now with a special run. They have had no salary'), ('Take-home pay does not add up', 'Recalculate the payslip and pay the difference'),
 ('Pay differs from HR record', 'Check the date the raise was approved, then pay the difference'), ('Left, but still paid', 'Stop the payment if it has not gone out, and close the record'),
 ('Not in HR records', 'Hold the payment until HR confirms who this is'), ('Paid twice', 'Cancel the second payment, or agree how it is returned'), ('Wrong cost center', 'Ask HR which one is right, then correct the other')]
act = ''.join(f'<tr><td><b>{k}</b></td><td class=n>{N(k)}</td><td class=n>{m(A(k)) if A(k) else "None"}</td><td>{t}</td></tr>' for k, t in todo)
g = {r['item']: r['usd'] for r in db.execute('SELECT * FROM ledger_exceptions')}
one = lambda e: db.execute("SELECT * FROM people_exceptions WHERE employee_id=?", (e,)).fetchone()
a, b, c = one('E1147'), one('E1035'), one('E1205')
assert (a['problem'], b['problem'], c['problem']) == ('New starter not paid', 'Pay differs from HR record', 'Left, but still paid')
sql = open('checks.sql', encoding='utf8').read()
q = """SELECT e.employee_id, e.country, e.due
FROM expected e
LEFT JOIN paid p ON p.employee_id = e.employee_id
WHERE p.employee_id IS NULL              -- HR has this person, payroll does not
  AND e.hire_date <= '2026-11-20';       -- and they joined before the payroll cut-off"""
page = f"""<!doctype html><html lang=en><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Payroll Matching Example</title><style>{css}@media print{{@page{{margin:10mm 16mm}}body{{font-size:9.5pt;line-height:1.34}}h2{{margin:12px 0 4px}}p{{margin:0 0 6px}}td{{padding:3px 6px}}}}</style></head><body>
<h1>Payroll looks only {m(abs(gap))} short.<br>Behind that number, {un} people were underpaid.</h1>
<p class=by>Payroll, HR and ledger check, November 2026 | Jesutofunmi Ajobo</p>
<p class=note><b>This is a work sample.</b> The company, staff, salaries, exchange rates and deductions are all made up, so no real person's pay is shown.</p>
<p>HR records say 3 countries should have paid {m(w['hr'])} in gross salaries. The payroll report shows {m(w['pay'])}. The gap is less than half a percent, so it would be easy to approve. But people who were paid too much are hiding people who were paid too little.</p>
<div class=k><div><b>{un} people</b>were underpaid by {m(under)}. {N('New starter not paid')} of them were not paid at all.</div><div><b>{on} payments</b>worth {m(over)} need to be stopped or checked.</div><div><b>{m(abs(w['gl']))}</b>of payroll cost is missing from the ledger.</div></div>
<h2>Where the {m(abs(gap))} comes from</h2>
<table><tr><th>Reason</th><th class=n>People</th><th></th><th class=n>Effect on gross pay</th></tr>{rows}<tr><td><b>Total difference</b></td><td></td><td></td><td class=n><b>{s(gap)}</b></td></tr></table>
<p>The {N('Joined after the cut-off')} people who joined after the 20 November cut-off are normal. They are paid in December, so they stay off the problem list.</p>
<h2>What I would do first</h2>
<p>People waiting for money come first, then payments that can still be stopped.</p>
<table><tr><th>Problem</th><th class=n>People</th><th class=n>Amount</th><th>Next step</th></tr>{act}</table>
<h2 class=pb>Payroll against the general ledger</h2>
<p>Salaries plus employer costs come to {m(w['total'])}. The ledger shows {m(w['ledger'])}, which is {m(abs(w['gl']))} less. Two things explain all of it, and a third hides in the detail.</p>
<table><tr><th>Problem</th><th class=n>Effect</th><th>Next step</th></tr>
<tr><td><b>Employer costs not posted</b><br>Senegal, Support</td><td class=n>{s(g['Senegal/Support/employer_cost'])}</td><td>Post the missing line before month end closes</td></tr>
<tr><td><b>Old exchange rate used</b><br>Uganda, 3,690 instead of 3,600</td><td class=n>{s(g['Uganda'])}</td><td>Repost at the agreed rate, and take rates from one shared table</td></tr>
<tr><td><b>Wrong cost center</b><br>Sierra Leone, Engineering cost posted to Operations</td><td class=n>$0.00</td><td>Move {m(abs(g['Sierra Leone/Engineering/gross']))} back. The total looks right, so only a check by cost center finds it</td></tr></table>
<h2>Three people who need three different answers</h2>
<table><tr><th>What the records show</th><th>What I would tell the team</th></tr>
<tr><td><b>E1147</b> (Uganda) joined on 5 November. HR says UGX {a['hr_value']:,.0f} is due. Payroll has no record.</td><td>This is the most urgent one. Pay this person now, then find out why the new starter never reached payroll.</td></tr>
<tr><td><b>E1035</b> (Senegal) has a salary of XOF {b['hr_value']:,.0f} in HR. Payroll paid XOF {b['payroll_value']:,.0f}.</td><td>HR is 10% higher, which looks like a raise that did not reach payroll. {N('Pay differs from HR record')} people have the same gap, so I would check how raises are sent across.</td></tr>
<tr><td><b>E1205</b> (Sierra Leone) left on 30 October, but payroll paid SLE {c['payroll_value']:,.0f}.</td><td>Stop it if the bank has not sent it. Ask HR first whether any final pay was owed.</td></tr></table>
<h2>One of the checks</h2><p>This finds new starters who should have been paid but were missed. The last line matters. Without it, {N('Joined after the cut-off')} normal cases would look like problems.</p><pre>{html.escape(q)}</pre>
<h2>How I know the numbers are right</h2>
<p><b>I planted the mistakes myself.</b> The checks found every one of them, and nothing else. The same test passed on 30 more sets of made-up data.</p>
<p><b>The totals walk to the cent.</b> HR to payroll and payroll to ledger are both fully explained. Nothing is left over.</p>
<h2>How this would work each month</h2>
<p>The three files load on their own before payroll is approved, so mistakes are fixed before anyone is paid. HR, Payroll and Finance each get a short list of what they need to act on. Every fix is written down with its cause, so the team can stop it happening again.</p>
<h2>What I would ask the payroll team first</h2>
<p>This example uses one simple deduction rate. Real rules are different in every country. Before building, I would ask each local team for their tax and social security rules, cut-off dates, approval steps, and how small a difference is safe to ignore.</p>
<p>I do this kind of matching at Flux, a payments app, where I compare wallets, partner reports and bank statements.</p>
<p><a href="https://tiannah123.github.io/portfolio">tiannah123.github.io/portfolio</a> | ajobotofunmi@gmail.com</p></body></html>"""
assert abs(w['left1']) < .01 and abs(w['left2']) < .01 and '\u2014' not in page
open('index.html', 'w', encoding='utf8').write(page)
print(m(gap), un, m(under), on, m(over), m(w['gl']))
