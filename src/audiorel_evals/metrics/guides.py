"""Checks for translated guides, ported from the AudioRel guide gate (guides-fidelity.mjs).

Each check takes (case, output) and returns Findings. `case.refs` carries the target
catalog, the English catalog, the stories the master mentions and the linked stories.
"""
from __future__ import annotations

import re
import unicodedata

from ..core import Case, Finding, Output

_SEPARATOR = re.compile(r"\s*[:：]\s*|\s+[–—-]\s+")
_QUOTE_RE = re.compile(
    r"“([^”]{1,300})”|«\s?([^»]{1,300}?)\s?»|„([^“”]{1,300})[“”]|»([^«»]{1,300})«|\"([^\"]{1,300})\""
    r"|「([^」]{1,300})」|『([^』]{1,300})』|‹([^›]{1,300})›|‘([^’]{3,300})’"
)
_NO_SPACES = {"ja", "zh-Hans"}
MIN_QUOTE_WORDS = 4
MIN_QUOTE_CHARS = 10
META_TITLE_MAX = 65
DESCRIPTION_MAX = 160


def _wordchar(ch: str) -> bool:
    return unicodedata.category(ch)[0] in "LMN"


def norm(s: str | None, lang: str = "") -> str:
    """NFKC, lowercase, every run of non letter/mark/number becomes one space."""
    t = unicodedata.normalize("NFKC", s or "").lower()
    if lang == "en":
        t = re.sub(r"\s*&\s*", " and ", t)
    return " ".join("".join(c if _wordchar(c) else " " for c in t).split())


def words(s: str) -> list[str]:
    return norm(s).split()


def title_head(title: str) -> str:
    """«Title: tagline» → «Title». A title with no separator is returned whole."""
    m = _SEPARATOR.search(title)
    if not m or m.start() == 0 or not title[: m.start()].strip():
        return title.strip()
    return title[: m.start()].strip()


def text_fields(t: dict, *, hero_alt: bool = True) -> list[tuple[str, str]]:
    """(path, text) for every prose field of a guide translation, in reading order."""
    out: list[tuple[str, str]] = []

    def add(path: str, text) -> None:
        if isinstance(text, str) and text.strip():
            out.append((path, text))

    for k in ("title", "metaTitle", "description", *(("heroAlt",) if hero_alt else ()), "lead", "answer"):
        add(k, t.get(k))
    add("verdict.heading", (t.get("verdict") or {}).get("heading"))
    add("verdict.body", (t.get("verdict") or {}).get("body"))
    for i, s in enumerate(t.get("sections") or []):
        add(f"sections[{i}].heading", s.get("heading"))
        for j, p in enumerate(s.get("paragraphs") or []):
            add(f"sections[{i}].paragraphs[{j}]", p)
        for j, p in enumerate(s.get("steps") or []):
            add(f"sections[{i}].steps[{j}]", p)
    for i, f in enumerate(t.get("faq") or []):
        add(f"faq[{i}].q", f.get("q"))
        add(f"faq[{i}].a", f.get("a"))
    return out


def body(t: dict) -> str:
    # The 23 Nov metrics left heroAlt out of the body; kept so the numbers reproduce.
    return "\n".join(text for _, text in text_fields(t, hero_alt=False))


def speech_quotes(text: str, lang: str) -> list[str]:
    """Quoted phrases long enough to be something a character says: 4+ words, 10+ chars in ja/zh."""
    text = re.sub(r"『[^』]*』", "", text or "")  # 『』 marks titles of works in Japanese
    phrases = [next(g for g in m.groups() if g is not None).strip() for m in _QUOTE_RE.finditer(text)]
    if lang in _NO_SPACES:
        return [q for q in phrases if sum(1 for c in q if not c.isspace() and unicodedata.category(c)[0] != "P") >= MIN_QUOTE_CHARS]
    return [q for q in phrases if len(words(q)) >= MIN_QUOTE_WORDS]


def _catalog_title(catalog: list[dict], base_slug: str) -> str | None:
    return next((x["title"] for x in catalog if x["baseSlug"] == base_slug and x.get("title")), None)


def _named(case: Case) -> list[str]:
    """Stories the English master names by their catalog title."""
    en_body = norm(body(case.source))
    out = []
    for b in case.refs["mentioned"]:
        t = _catalog_title(case.refs["catalog_en"], b)
        if t and norm(title_head(t)) in en_body:
            out.append(b)
    return out


def _title_misses(case: Case, out: Output, linked: bool) -> list[Finding]:
    if out.result is None:
        return []
    nb = norm(body(out.result))
    linked_set = set(case.refs["linked"])
    found = []
    for b in _named(case):
        if (b in linked_set) != linked:
            continue
        ct = _catalog_title(case.refs["catalog"], b)
        if ct and norm(title_head(ct)) not in nb:
            check = "linked_title" if linked else "named_title"
            found.append(Finding(check, f"{case.id}/{b}", f"catalog title «{title_head(ct)}» not in the text"))
    return found


def linked_title(case: Case, out: Output) -> list[Finding]:
    """A linked story (the model sees its catalog title) named with another title."""
    return _title_misses(case, out, linked=True)


def named_title(case: Case, out: Output) -> list[Finding]:
    """A story named without a link (the model never sees its catalog title) named with another title."""
    return _title_misses(case, out, linked=False)


def extra_quotes(case: Case, out: Output) -> list[Finding]:
    """Per field, quoted phrases beyond what the master quotes. Catalog titles in quotes don't count."""
    if out.result is None:
        return []
    lang = case.target_lang
    heads = set()
    for x in case.refs["catalog"]:
        if x.get("title"):
            heads |= {norm(title_head(x["title"]), lang), norm(x["title"], lang)}
    heads.discard("")
    master = {f: len([q for q in speech_quotes(t, "en") if norm(q, "en") not in heads]) for f, t in text_fields(case.source)}
    found = []
    for field, text in text_fields(out.result):
        if field not in master:
            continue
        qs = [q for q in speech_quotes(text, lang) if norm(q, lang) not in heads]
        for i, q in enumerate(qs[master[field]:]):
            found.append(Finding("extra_quotes", f"{case.id}/{field}#{i}", q))
    return found


def broken_structure(case: Case, out: Output) -> list[Finding]:
    """The output could not be assembled onto the master (lists changed length): the language is dropped."""
    if out.error:
        return [Finding("broken_structure", case.id, out.error)]
    return []


def field_length(case: Case, out: Output) -> list[Finding]:
    if out.result is None:
        return []
    found = []
    for k, limit in (("metaTitle", META_TITLE_MAX), ("description", DESCRIPTION_MAX)):
        n = len(out.result.get(k) or "")
        if n > limit:
            found.append(Finding("field_length", f"{case.id}/{k}", f"{n} > {limit}"))
    return found


CHECKS = [linked_title, named_title, extra_quotes, broken_structure, field_length]
