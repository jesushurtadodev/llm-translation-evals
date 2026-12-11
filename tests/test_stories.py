"""Milestone 2: the selection rule, and the frozen dataset it produced."""
import json

from audiorel_evals import stories as S

SEL = json.loads((S.DATA / "selection.json").read_text(encoding="utf-8"))


def _story(text, slug="x", age="age-6-8", scenes=6):
    return {"baseSlug": slug, "ageRange": age, "author": slug,
            "scenes": [{"sceneId": f"s{i}", "text": text} for i in range(scenes)]}


def test_dialogue_share_counts_speech_not_apostrophes():
    assert S.dialogue_share("'A lady!' he whispered. 'A mysterious lady!'") > 0.5
    assert S.dialogue_share('He said, "Come here, little one." Then he left.') > 0.4
    assert S.dialogue_share("“Run,” said the hare.") > 0.2
    # Positive control for the negative: apostrophes in words are not speech.
    assert S.dialogue_share("The dog's bone wasn't there, and the hare's nap didn't end.") == 0
    # Scare quotes are not speech: the closing quote must follow punctuation.
    assert S.dialogue_share("He missed the 'old days' and the 'good times' by the river.") == 0


def test_listed_in_translations_is_not_published():
    # Real case: the EN document lists es, but es serves 404 (11 Dec 2026).
    text = "'Hello there, friend!' said the lamb. " * 12
    st = _story(text)
    everywhere = {l: {"x"} for l in S.TARGET_LANGS}
    assert S.metrics(st, everywhere) is not None          # positive control
    assert S.metrics(st, {**everywhere, "es": set()}) is None


def test_mid_dialogue_and_out_of_range_are_excluded():
    pub = {l: {"x"} for l in S.TARGET_LANGS}
    mid = "Plain narration goes on and on here. " * 10 + "'Yes, indeed!' " * 3
    assert 0.06 <= S.dialogue_share(S.scene_text(_story(mid))) < 0.17
    assert S.metrics(_story(mid), pub) is None
    assert S.metrics(_story("Short. " * 10), pub) is None  # under MIN_CHARS
    assert S.metrics(_story("Plain narration. " * 40, age="age-0-2"), pub) is None


def test_rule_reproduces_the_frozen_ten():
    assert S.select(SEL["eligible"]) == SEL["picked"]
    assert len(SEL["picked"]) == 10
    assert len({p["author"] for p in SEL["picked"]}) == 10
    cells = {(p["age"], p["dialogue"]) for p in SEL["picked"]}
    assert cells == {(a, d) for a in ["3-5", "6-8", "9+"] for d in ["low", "high"]}


def test_frozen_cases():
    cases = S.load_cases()
    assert len(cases) == 60
    assert {c.target_lang for c in cases} == set(S.TARGET_LANGS) and "es" in S.TARGET_LANGS
    for c in cases:
        src, ref = c.source, c.refs["published"]
        assert [s["sceneNumber"] for s in src["scenes"]] == list(range(1, len(src["scenes"]) + 1))
        assert set(src) == {"baseSlug", "title", "synopsis", "ageRange", "author", "scenes", "updatedAt"}
        assert ref["scenes"] and ref["title"]
        own = [r for r in c.refs["catalog"] if r["baseSlug"] == src["baseSlug"]]
        assert own and own[0]["title"] == ref["title"]
