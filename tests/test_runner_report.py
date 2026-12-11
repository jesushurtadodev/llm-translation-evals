from audiorel_evals.core import Arm, Case, Usage
from audiorel_evals.metrics import CHECKS
from audiorel_evals.report import table
from audiorel_evals.runner import run

CASE = Case("c1", "en", "fr", {"scenes": [{"text": "Ten birds sang at dawn, and the girl counted every one of them twice before breakfast."}]})


def test_cache_means_a_rerun_never_calls_the_model_again(tmp_path):
    calls = []

    def gen(case):
        calls.append(case.id)
        return {"scenes": [{"text": "Dix oiseaux chantaient à l'aube, et la fille les compta tous deux fois."}]}, Usage(cost_usd=0.01)

    arm = Arm("A", {"model": "m1"}, gen)
    run([arm], [CASE], tmp_path)
    run([arm], [CASE], tmp_path)
    assert calls == ["c1"]


def test_failed_call_is_reported_not_raised(tmp_path):
    def boom(case):
        raise TimeoutError("slow")

    outs = run([Arm("B", {"model": "m2"}, boom)], [CASE], tmp_path)
    assert outs[0].error == "TimeoutError: slow"


def test_report_separates_inherited_from_own_findings(tmp_path):
    # Both arms add the same number (the source's fault, inherited); only B drops nothing else.
    a = Arm("A", {"m": 1}, lambda c: ({"scenes": [{"text": "Dix oiseaux chantaient à l'aube en 1999, la fille les compta tous deux fois."}]}, Usage()))
    b = Arm("B", {"m": 2}, lambda c: ({"scenes": [{"text": "Dix oiseaux en 1999."}]}, Usage()))
    report = table([CASE], run([a, b], [CASE], tmp_path), CHECKS)
    row_a = next(r for r in report.splitlines() if r.startswith("| A "))
    row_b = next(r for r in report.splitlines() if r.startswith("| B "))
    assert row_a.split("|")[4].strip() == "0" and row_a.split("|")[6].strip() == "1"  # added_numbers own=0, inherited=1
    assert row_b.split("|")[5].strip() == "1"  # B: length_ratio flags the omission
