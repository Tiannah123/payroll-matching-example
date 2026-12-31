# Payroll matching example

A work sample that compares HR records, a payroll report and the general ledger, then explains every difference.
All data is made up.

1. `python make_data.py` creates the data and the planted mistakes
2. `python run_checks.py` runs `checks.sql` and compares the result with the answer key
3. `python build_report.py` builds the page

Add `--clean` to step 1 to create data with no mistakes. The checks then find nothing.

`python test_30_sets.py` repeats the whole test on 30 new sets of data.
