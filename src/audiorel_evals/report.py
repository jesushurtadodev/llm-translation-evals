"""Per-arm table: findings by check, errors inherited from the source, cost."""
from __future__ import annotations

from collections import Counter, defaultdict

from .core import Case, Finding, Output


def evaluate(cases: list[Case], outputs: list[Output], checks) -> dict[str, list[Finding]]:
    by_id = {c.id: c for c in cases}
    findings: dict[str, list[Finding]] = defaultdict(list)
    for out in outputs:
        for check in checks:
            findings[out.arm].extend(check(by_id[out.case_id], out))
    return findings


def inherited(findings: dict[str, list[Finding]]) -> set[tuple[str, str]]:
    """(check, where) present in EVERY arm: usually the source's fault, not the model's."""
    sets = [{(f.check, f.where) for f in fs} for fs in findings.values()]
    return set.intersection(*sets) if len(sets) > 1 else set()


def table(cases: list[Case], outputs: list[Output], checks) -> str:
    findings = evaluate(cases, outputs, checks)
    shared = inherited(findings)
    names = [c.__name__ for c in checks]
    arms = sorted({o.arm for o in outputs})
    head = "| Arm | " + " | ".join(names) + " | inherited | errors | cost $ |"
    rows = [head, "|" + "---|" * (len(names) + 4)]
    for arm in arms:
        own = [f for f in findings[arm] if (f.check, f.where) not in shared]
        n = Counter(f.check for f in own)
        outs = [o for o in outputs if o.arm == arm]
        cost = sum(o.usage.cost_usd for o in outs)
        errs = sum(o.error is not None for o in outs)
        rows.append(f"| {arm} | " + " | ".join(str(n[c]) for c in names) + f" | {len(findings[arm]) - len(own)} | {errs} | {cost:.2f} |")
    return "\n".join(rows)
