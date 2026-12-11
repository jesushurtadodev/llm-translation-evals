"""Deterministic checks for translated stories, ported from the 23-Nov guide-translation eval.

Each check takes (case, output) and returns a list of Findings. None of them calls a model.
"""
from __future__ import annotations

import re
import unicodedata

from ..core import Case, Finding, Output

# “…” «…» „…“ "…" 「…」 『…』 ‹…› ‘…’ — same set as the 23-Nov metrics script.
_QUOTE_RE = re.compile(
    r"“([^”]{2,200})”|«\s?([^»]{2,200}?)\s?»|„([^“”]{2,200})[“”]|\"([^\"]{2,200})\""
    r"|「([^」]{1,200})」|『([^』]{1,200})』|‹([^›]{2,200})›|‘([^’]{3,200})’"
)
# Arabic-Indic, Devanagari and full-width digits → ASCII, so "٥" and "5" compare equal.
_DIGITS = str.maketrans(
    "٠١٢٣٤٥٦٧٨٩०१२३४५६७८९０１２３４５６７８９", "0123456789" * 3
)
# Rough chars-per-source-char bands by target script; outside → possible omission or padding.
_RATIO_BANDS = {"ja": (0.25, 0.9), "zh-Hans": (0.2, 0.8), "ko": (0.3, 1.0)}
_DEFAULT_BAND = (0.7, 1.6)


def _scenes(d: dict | None) -> list[str]:
    return [s.get("text", "") for s in (d or {}).get("scenes", [])]


def _quotes(text: str) -> list[str]:
    return [next(g for g in m.groups() if g).strip() for m in _QUOTE_RE.finditer(text)]


def _numbers(text: str) -> set[int]:
    return {int(n) for n in re.findall(r"\d+", unicodedata.normalize("NFKC", text).translate(_DIGITS))}


def structure(case: Case, out: Output) -> list[Finding]:
    if out.result is None:
        return [Finding("structure", case.id, f"no output: {out.error}")]
    src, dst = _scenes(case.source), _scenes(out.result)
    found = []
    if len(src) != len(dst):
        found.append(Finding("structure", case.id, f"{len(src)} scenes in source, {len(dst)} in output"))
    seen: dict[str, int] = {}
    for i, t in enumerate(dst):
        key = re.sub(r"\W+", " ", t.lower()).strip()
        if not key:
            found.append(Finding("structure", f"{case.id}#scene{i + 1}", "empty scene"))
        elif key in seen:
            found.append(Finding("structure", f"{case.id}#scene{i + 1}", f"duplicates scene {seen[key] + 1}"))
        else:
            seen[key] = i
    return found


def extra_quotes(case: Case, out: Output) -> list[Finding]:
    """A quotation the source doesn't have is a sentence attributed to a story that may not say it."""
    if out.result is None:
        return []
    found = []
    for i, (s, d) in enumerate(zip(_scenes(case.source), _scenes(out.result))):
        extra = len(_quotes(d)) - len(_quotes(s))
        if extra > 0:
            found.append(Finding("extra_quotes", f"{case.id}#scene{i + 1}", f"+{extra}: {_quotes(d)[-extra:]}"))
    return found


def added_numbers(case: Case, out: Output) -> list[Finding]:
    if out.result is None:
        return []
    found = []
    for i, (s, d) in enumerate(zip(_scenes(case.source), _scenes(out.result))):
        new = sorted(_numbers(d) - _numbers(s))
        if new:
            found.append(Finding("added_numbers", f"{case.id}#scene{i + 1}", f"not in source: {new}"))
    return found


def length_ratio(case: Case, out: Output) -> list[Finding]:
    if out.result is None:
        return []
    lo, hi = _RATIO_BANDS.get(case.target_lang, _DEFAULT_BAND)
    found = []
    for i, (s, d) in enumerate(zip(_scenes(case.source), _scenes(out.result))):
        if len(s) < 80:  # too short for a ratio to mean anything
            continue
        r = len(d) / len(s)
        if not lo <= r <= hi:
            found.append(Finding("length_ratio", f"{case.id}#scene{i + 1}", f"{r:.2f} outside {lo}–{hi}"))
    return found


CHECKS = [structure, extra_quotes, added_numbers, length_ratio]
