"""Freeze the 23 Nov 2026 guide-translation eval into data/2026-11-23/.

Reads the original working folder (outside git) once. Copies only public material:
the English masters of 4 published guides, catalog titles, and the 72 model outputs.
Prompts are not copied (they live in a private repo).

    python scripts/freeze_2026_11_23.py ~/Developer/translator-eval-2026-11-23
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

GUIDES = ["iliad-summary", "fable-examples-with-morals", "stories-with-values", "what-is-a-folktale"]
LANGS = ["fr", "de", "ja", "ar", "tr", "hi"]
ARMS = {"A": "claude-opus-5-5 + current prompt", "B": "gpt-4o + previous prompt", "C": "gpt-4o + current prompt"}


def dump(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")


def main(src: Path, dst: Path) -> None:
    commit = (src / "repo/COMMIT").read_text().strip()
    for g in GUIDES:
        guide = json.loads((src / f"repo/cuentautor-web-app/content/guides/{g}.json").read_text())
        dump(dst / "masters" / f"{g}.json", guide["translations"]["en"])
    for lang in ["en", *LANGS]:
        cat = json.loads((src / f"ref/catalog-{lang}.json").read_text())
        dump(dst / "catalog" / f"{lang}.json",
             sorted(({k: x.get(k) for k in ("baseSlug", "seoSlug", "title")} for x in cat), key=lambda x: x["seoSlug"] or ""))
    dump(dst / "mentioned.json", json.loads((src / "ref/mentioned.json").read_text()))
    n = 0
    for arm in ARMS:
        for g in GUIDES:
            for lang in LANGS:
                d = json.loads((src / f"out/{arm}/{g}/{lang}.json").read_text())
                u = d["usage"]
                dump(dst / "outputs" / arm / g / f"{lang}.json", {
                    "assembled": d["assembled"], "assembleError": d["assembleError"], "raw": d["raw"],
                    "linked": d["kept"]["stories"], "seconds": round(d["ms"] / 1000, 1),
                    "input_tokens": u.get("input_tokens", u.get("prompt_tokens")),
                    "output_tokens": u.get("output_tokens", u.get("completion_tokens")),
                })
                n += 1
    dump(dst / "run.json", {"date": "2026-11-23", "masters_commit": commit, "arms": ARMS,
                            "guides": GUIDES, "langs": LANGS, "outputs": n,
                            "prices_usd_per_mtok": {"A": [4, 20], "B": [2.5, 10], "C": [2.5, 10]}})
    print(f"froze {n} outputs into {dst}")


if __name__ == "__main__":
    main(Path(sys.argv[1]).expanduser(), Path(__file__).resolve().parent.parent / "data" / "2026-11-23")
