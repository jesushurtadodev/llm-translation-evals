"""Milestone 1: the harness re-scores the frozen 23 Nov 2026 run and reaches its verdict."""
from collections import Counter

import pytest

from audiorel_evals import nov23
from audiorel_evals.metrics.guides import CHECKS
from audiorel_evals.report import evaluate, inherited


@pytest.fixture(scope="module")
def scored():
    cases, outputs = nov23.load()
    findings = evaluate(cases, outputs, CHECKS)
    shared = inherited(findings)
    own = {a: Counter(f.check for f in fs if (f.check, f.where) not in shared) for a, fs in findings.items()}
    total = {a: Counter(f.check for f in fs) for a, fs in findings.items()}
    return cases, outputs, findings, shared, own, total


def test_frozen_run_is_complete(scored):
    cases, outputs, *_ = scored
    assert len(cases) == 24 and len(outputs) == 72
    assert all(c.refs["linked"] for c in cases)


def test_linked_titles_0_vs_6_and_7(scored):
    *_, own, total = scored
    assert [total[a]["linked_title"] for a in "ABC"] == [0, 6, 7]


def test_named_only_titles_21_25_24_mostly_inherited(scored):
    *_, own, total = scored
    assert [total[a]["named_title"] for a in "ABC"] == [21, 25, 24]
    assert [own[a]["named_title"] for a in "ABC"] == [3, 7, 6]   # 18 shared by all arms: the context, not the model


def test_structure_and_field_lengths(scored):
    *_, own, total = scored
    assert [total[a]["broken_structure"] for a in "ABC"] == [0, 2, 0]
    assert [total[a]["field_length"] for a in "ABC"] == [0, 2, 4]


def test_arm_A_extra_quotes_are_japanese(scored):
    _, _, findings, shared, own, _ = scored
    a_own = [f for f in findings["A"] if f.check == "extra_quotes" and (f.check, f.where) not in shared]
    langs = Counter(f.where.split("/")[1] for f in a_own)
    assert langs["ja"] == 11 and sum(langs.values()) == 12   # published: 10, all ja (counted by hand)


def test_cost_matches_the_invoice(scored):
    _, outputs, *_ = scored
    cost = {a: round(sum(o.usage.cost_usd for o in outputs if o.arm == a), 2) for a in "ABC"}
    assert cost == {"A": 3.08, "B": 0.69, "C": 0.70}
