"""Re-score the 23 Nov 2026 run with this harness and print the report.

    uv run python scripts/reproduce_2026_11_23.py
"""
from collections import Counter

from audiorel_evals import nov23
from audiorel_evals.metrics.guides import CHECKS
from audiorel_evals.report import evaluate, inherited, table

cases, outputs = nov23.load()
print(table(cases, outputs, CHECKS))
findings = evaluate(cases, outputs, CHECKS)
shared = inherited(findings)
print("\nOwn extra quotes by language:")
for arm in sorted(findings):
    own = [f for f in findings[arm] if f.check == "extra_quotes" and (f.check, f.where) not in shared]
    print(f"  {arm}: {dict(Counter(f.where.split('/')[1] for f in own))}")
