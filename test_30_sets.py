"""Creates 30 new sets of made-up data and checks every planted mistake is found, with no false alarms."""
import json, os, subprocess, sys, tempfile
from run_checks import load, found, walk
passed = 0
with tempfile.TemporaryDirectory() as t:
    for seed in range(1, 31):
        for name, extra in (('errors', []), ('clean', ['--clean'])):
            subprocess.run([sys.executable, 'make_data.py'] + extra, check=True, capture_output=True, env={**os.environ, 'SEED': str(seed), 'OUT': f'{t}/{name}'})
        db = load(f'{t}/errors'); w = walk(db)
        key = {k: sorted(v) for k, v in json.load(open(f'{t}/errors/answer_key.json')).items()}
        passed += found(db) == key and not found(load(f'{t}/clean')) and abs(w['left1']) < 0.05 and abs(w['left2']) < 0.05
print('Passed', passed, 'of 30')
