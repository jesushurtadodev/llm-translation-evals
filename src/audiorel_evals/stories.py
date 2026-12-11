"""Milestone 2: the story dataset.

Ten English masters frozen from the public AudioRel API, chosen by a fixed rule
(below), and six target languages. The rule is code, not judgement, so anyone can
re-run it on the saved catalog metrics and get the same ten stories.
"""
from __future__ import annotations

import json
import re
import statistics
from pathlib import Path

from .core import Case

DATA = Path(__file__).resolve().parents[2] / "data" / "stories-2026-12-11"

# Spanish is the human-labelled language (Jesús, native). The other five keep the
# scripts of the 23 Nov guide run: Latin (fr, de), Japanese, Arabic (RTL) and
# Devanagari. Turkish from that run makes room for Spanish.
TARGET_LANGS = ["es", "fr", "de", "ja", "ar", "hi"]

# --- selection rule -------------------------------------------------------------
MIN_CHARS, MAX_CHARS, MIN_SCENES = 2000, 8000, 4   # drop one-scene fables and outliers
LOW_DIALOGUE, HIGH_DIALOGUE = 0.06, 0.17            # bottom and top third of the catalog
AGE_GROUPS = {"age-3-5": "3-5", "age-6-8": "6-8", "age-9-11": "9+", "age-12-99": "9+"}
# 6 cells (3 age groups x low/high dialogue). Every cell takes its median-length
# story; the two big age groups also take their longest, for length spread: 10.
LONGEST_TOO = {"3-5", "6-8"}

# A quoted span: opens after start/space/bracket/dash, closes after punctuation.
# The closing rule skips apostrophes in words ("don't", "the dog's").
_DIALOGUE = re.compile(
    r"""(?:(?<=^)|(?<=[\s(—]))(['"“‘])(.+?[.,!?;:—…])(['"”’])(?=\s|$|[)—,.;:!?])""", re.S)


def dialogue_share(text: str) -> float:
    """Share of characters inside quoted speech. A stratification heuristic, not a parser."""
    return sum(len(m.group(0)) for m in _DIALOGUE.finditer(text)) / max(len(text), 1)


def scene_text(story: dict) -> str:
    return " ".join(s["text"] for s in story.get("scenes") or [] if s.get("text"))


def metrics(story: dict, published: dict[str, set[str]]) -> dict | None:
    """Metrics for an eligible story, or None. Eligible = published in every target
    language, an age group, a usable length, and clearly low or clearly high dialogue.

    `published` maps each language to the baseSlugs in its public catalog. The
    English document's `translations` is not enough: it can list a language whose
    document is not published (the-lambkin-and-the-little-fish, es, 11 Dec 2026)."""
    age = AGE_GROUPS.get(story.get("ageRange") or "")
    if not age:
        return None
    if not all(story["baseSlug"] in published[l] for l in TARGET_LANGS):
        return None
    scenes = [s for s in story.get("scenes") or [] if s.get("text")]
    text = scene_text(story)
    if not (MIN_CHARS <= len(text) <= MAX_CHARS and len(scenes) >= MIN_SCENES):
        return None
    share = dialogue_share(text)
    level = "low" if share < LOW_DIALOGUE else "high" if share >= HIGH_DIALOGUE else None
    if not level:
        return None
    return {"baseSlug": story["baseSlug"], "age": age, "dialogue": level,
            "dialogueShare": round(share, 3), "chars": len(text), "scenes": len(scenes),
            "author": story.get("author")}


def select(eligible: list[dict]) -> list[dict]:
    """The ten stories. Deterministic: ties break by slug; one story per author."""
    picked, authors = [], set()

    def take(ordered):
        for e in ordered:
            if e["author"] not in authors and e not in picked:
                picked.append(e)
                authors.add(e["author"])
                return

    for age in ["3-5", "6-8", "9+"]:
        for level in ["low", "high"]:
            cell = [e for e in eligible if e["age"] == age and e["dialogue"] == level]
            if not cell:
                continue
            med = statistics.median(e["chars"] for e in cell)
            take(sorted(cell, key=lambda e: (abs(e["chars"] - med), e["baseSlug"])))
            if age in LONGEST_TOO:
                take(sorted(cell, key=lambda e: (-e["chars"], e["baseSlug"])))
    return picked


# --- what the model receives ------------------------------------------------------
def master_input(story: dict) -> dict:
    """Exactly the fields production passes to translateStoryLiterary
    (cuentautor-backend-unified/src/api/phoenix.js, translate-literary)."""
    scenes = [s for s in story["scenes"] if s.get("text") and s["text"] != "undefined"]
    return {
        "baseSlug": story["baseSlug"],
        "title": story["title"],
        "synopsis": story.get("synopsisShort") or story.get("synopsisLong"),
        "ageRange": story.get("ageRange") or "age-3-5",
        "author": story.get("author"),
        "scenes": [{"sceneId": s["sceneId"], "sceneNumber": i + 1, "text": s["text"],
                    # Production sends keyMoment || summary; published scenes carry neither.
                    "keyMoment": s.get("keyMoment") or s.get("summary")}
                   for i, s in enumerate(scenes)],
        "updatedAt": story.get("updatedAt"),
    }


def reference(story: dict) -> dict:
    """The published translation. Made by gpt-4o, so never a gold standard: only for
    structure (scene count and ids), names and the catalog title."""
    return {"title": story["title"], "seoSlug": story.get("seoSlug"),
            "scenes": [{"sceneId": s["sceneId"], "text": s["text"]}
                       for s in story["scenes"] if s.get("text")],
            "updatedAt": story.get("updatedAt")}


def _read(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def load_cases(data: Path = DATA) -> list[Case]:
    sel = _read(data / "selection.json")
    catalogs = {l: _read(data / "catalog" / f"{l}.json") for l in ["en", *sel["targetLangs"]]}
    cases = []
    for pick in sel["picked"]:
        slug = pick["baseSlug"]
        master = _read(data / "masters" / f"{slug}.json")
        for lang in sel["targetLangs"]:
            ref = _read(data / "references" / lang / f"{slug}.json")
            cases.append(Case(id=f"{slug}/{lang}", source_lang="en", target_lang=lang,
                              source=master, refs={"published": ref, "stratum": pick,
                                                   "catalog": catalogs[lang],
                                                   "catalog_en": catalogs["en"]}))
    return cases
