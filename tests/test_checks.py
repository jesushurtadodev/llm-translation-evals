"""Every check has a positive control: a case it MUST flag. A check that finds nothing proves nothing."""
from audiorel_evals.core import Case, Output, Usage
from audiorel_evals.metrics import added_numbers, extra_quotes, length_ratio, structure

SRC = "The fox walked away, saying the grapes were sour. He had tried ten times to reach them."


def case(target="fr", scenes=(SRC, "The end of the story, told slowly so the child can fall asleep.")):
    return Case("fox", "en", target, {"scenes": [{"text": t} for t in scenes]})


def out(*texts, error=None):
    return Output("A", "fox", None if error else {"scenes": [{"text": t} for t in texts]}, Usage(), error)


GOOD_FR = "Le renard s'éloigna en disant que les raisins étaient trop verts. Il avait essayé dix fois de les attraper."
END_FR = "La fin de l'histoire, racontée lentement pour que l'enfant puisse s'endormir."


def test_clean_translation_has_no_findings():
    c, o = case(), out(GOOD_FR, END_FR)
    assert [f for chk in (structure, extra_quotes, added_numbers, length_ratio) for f in chk(c, o)] == []


def test_structure_flags_missing_scene_duplicate_and_failed_call():
    assert "2 scenes in source, 1 in output" in structure(case(), out(GOOD_FR))[0].detail
    assert "duplicates scene 1" in structure(case(), out(GOOD_FR, GOOD_FR))[0].detail
    assert "no output" in structure(case(), out(error="Timeout"))[0].detail


def test_extra_quotes_flags_reported_speech_turned_into_a_quote():
    # 23-Nov: in Japanese, "saying they were sour" became 「あのぶどうはすっぱいんだ」.
    ja = "きつねは「あのぶどうはすっぱいんだ」と言って去っていきました。十回も取ろうとしたのです。"
    found = extra_quotes(case("ja"), out(ja, "おしまい。"))
    assert len(found) == 1 and "すっぱい" in found[0].detail


def test_added_numbers_flags_a_changed_count_including_non_ascii_digits():
    assert added_numbers(case(), out(GOOD_FR.replace("dix", "5"), END_FR))[0].detail == "not in source: [5]"
    hi = "लोमड़ी ने ५ बार कोशिश की।"  # Devanagari 5
    assert added_numbers(case("hi"), out(hi, END_FR))[0].detail == "not in source: [5]"


def test_length_ratio_flags_an_omission():
    found = length_ratio(case(), out("Le renard partit.", END_FR))
    assert len(found) == 1 and found[0].where == "fox#scene1"
