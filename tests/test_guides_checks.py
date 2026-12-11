from audiorel_evals.core import Case, Output
from audiorel_evals.metrics.guides import extra_quotes, linked_title, named_title, norm, speech_quotes, title_head

CAT_EN = [{"baseSlug": "fox", "seoSlug": "the-fox-and-the-grapes", "title": "The Fox and the Grapes"},
          {"baseSlug": "hare", "seoSlug": "the-hare-and-the-tortoise", "title": "The Hare and the Tortoise"}]
CAT_FR = [{"baseSlug": "fox", "seoSlug": "le-renard", "title": "Le Renard et les Raisins : une fable"},
          {"baseSlug": "hare", "seoSlug": "le-lievre", "title": "Le Lièvre et la Tortue"}]
MASTER = {"title": "Fables", "lead": "Read The Fox and the Grapes and The Hare and the Tortoise.", "answer": "He says they were sour."}


def case(lang="fr", linked=("fox",)):
    return Case("g/" + lang, "en", lang, MASTER, {"catalog": CAT_FR, "catalog_en": CAT_EN,
                                                 "mentioned": ["fox", "hare"], "linked": list(linked)})


def out(**fields):
    return Output("X", "g/fr", {"title": "Fables", **fields})


def test_title_head_and_norm():
    assert title_head("Le Renard et les Raisins : une fable") == "Le Renard et les Raisins"
    assert title_head("Sans séparateur") == "Sans séparateur"
    assert norm("L'Œuf  d’Or!") == "l œuf d or"


def test_linked_and_named_titles_positive_and_negative():
    good = out(lead="Lisez Le Renard et les Raisins et Le Lièvre et la Tortue.")
    assert linked_title(case(), good) == [] and named_title(case(), good) == []
    bad = out(lead="Lisez Le Goupil et le Raisin et La Tortue et le Lièvre.")
    assert [f.where for f in linked_title(case(), bad)] == ["g/fr/fox"]   # linked: the model saw the title
    assert [f.where for f in named_title(case(), bad)] == ["g/fr/hare"]   # named only: it didn't


def test_speech_quotes_thresholds():
    assert speech_quotes("Il dit « elles sont trop vertes » et part.", "fr") == ["elles sont trop vertes"]
    assert speech_quotes("le mot « fable » seul", "fr") == []                  # one word: a mention, not speech
    assert speech_quotes("「あのぶどうはすっぱいんだ」と言う", "ja") == ["あのぶどうはすっぱいんだ"]
    assert speech_quotes("『イソップ寓話集』をよむ", "ja") == []                 # 『』 = title of a work
    assert speech_quotes("「すっぱい」", "ja") == []                            # under 10 characters


def test_extra_quotes_counts_beyond_master_and_skips_catalog_titles():
    c = case()
    assert extra_quotes(c, out(answer="Il dit qu'ils étaient trop verts.")) == []
    added = extra_quotes(c, out(answer="Il dit « ces raisins sont trop verts ».", lead="« Le Lièvre et la Tortue » est connue."))
    assert [f.where for f in added] == ["g/fr/answer#0"]   # the quoted catalog title in the lead doesn't count
