"""Freeze the milestone-2 story dataset from the public AudioRel API.

    uv run python scripts/freeze_stories.py

Reads the English catalog (one request), applies the selection rule in
audiorel_evals.stories, then fetches each chosen story in English and in the six
target languages, one request at a time. No auth, no bypass header: it is the
same public API the website uses. Writes data/stories-<date>/.
"""
from __future__ import annotations

import datetime as dt
import json
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from audiorel_evals import stories as S  # noqa: E402

API = "https://audiorel-platform-production.up.railway.app"
HEADERS = {"Accept": "application/json", "User-Agent": "audiorel-evals/0.1"}


def get(path: str):
    req = urllib.request.Request(API + path, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=120) as r:
        if r.status != 200:
            raise RuntimeError(f"{path}: HTTP {r.status}")
        body = json.loads(r.read())
    data = body.get("data", body)
    if not data:  # a 200 with nothing in it is not a success (rule 32, trap 3)
        raise RuntimeError(f"{path}: empty response")
    return data


def write(p: Path, obj) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    today = dt.date.today().isoformat()
    out = Path(__file__).resolve().parents[1] / "data" / f"stories-{today}"
    catalog = get("/api/phoenix/stories/en?limit=1000")
    catalog = catalog if isinstance(catalog, list) else catalog["stories"]
    catalogs = {}
    for lang in ["en", *S.TARGET_LANGS]:
        time.sleep(1)
        rows = get(f"/api/phoenix/stories/{lang}?limit=1000&fields=id,baseSlug,seoSlug,title")
        rows = rows if isinstance(rows, list) else rows["stories"]
        catalogs[lang] = sorted(({k: r[k] for k in ("id", "baseSlug", "seoSlug", "title")}
                                 for r in rows), key=lambda r: r["baseSlug"])
        write(out / "catalog" / f"{lang}.json", catalogs[lang])
    published = {l: {r["baseSlug"] for r in rows} for l, rows in catalogs.items()}
    doc_id = {l: {r["baseSlug"]: r["id"] for r in rows} for l, rows in catalogs.items()}
    eligible = [m for m in (S.metrics(st, published) for st in catalog) if m]
    picked = S.select(eligible)
    assert len(picked) == 10, f"rule picked {len(picked)}, expected 10"

    write(out / "selection.json", {
        "frozenAt": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "source": f"{API}/api/phoenix/stories/en?limit=1000",
        "catalogSize": len(catalog),
        "rule": {"minChars": S.MIN_CHARS, "maxChars": S.MAX_CHARS, "minScenes": S.MIN_SCENES,
                 "lowDialogue": S.LOW_DIALOGUE, "highDialogue": S.HIGH_DIALOGUE,
                 "ageGroups": S.AGE_GROUPS, "longestToo": sorted(S.LONGEST_TOO)},
        "targetLangs": S.TARGET_LANGS,
        "eligible": sorted(eligible, key=lambda e: e["baseSlug"]),
        "picked": picked,
    })
    for p in picked:
        slug = p["baseSlug"]
        en = get(f"/api/phoenix/stories/en/{slug}")
        assert en["baseSlug"] == slug and en["language"] == "en", slug
        write(out / "masters" / f"{slug}.json", S.master_input(en))
        for lang in S.TARGET_LANGS:
            time.sleep(1)
            doc = get(f"/api/phoenix/stories/{lang}/{doc_id[lang][slug]}")
            assert doc["baseSlug"] == slug and doc["language"] == lang, (slug, lang)
            write(out / "references" / lang / f"{slug}.json", S.reference(doc))
        print(f"{slug}: en + {len(S.TARGET_LANGS)} langs")
    print(f"frozen to {out}")


if __name__ == "__main__":
    main()
