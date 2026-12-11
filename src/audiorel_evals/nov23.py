"""Load the frozen 23 Nov 2026 run (data/2026-11-23) as cases + outputs."""
from __future__ import annotations

import json
from pathlib import Path

from .core import Case, Output, Usage

DATA = Path(__file__).resolve().parents[2] / "data" / "2026-11-23"


def _read(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def load(data: Path = DATA) -> tuple[list[Case], list[Output]]:
    run = _read(data / "run.json")
    catalogs = {lang: _read(data / "catalog" / f"{lang}.json") for lang in ["en", *run["langs"]]}
    mentioned = _read(data / "mentioned.json")
    cases, outputs = [], []
    for g in run["guides"]:
        master = _read(data / "masters" / f"{g}.json")
        for lang in run["langs"]:
            files = {a: _read(data / "outputs" / a / g / f"{lang}.json") for a in run["arms"]}
            # The deterministic part (which stories get a link) was resolved once and shared.
            seo_to_base = {x["seoSlug"]: x["baseSlug"] for x in catalogs[lang]}
            linked = [seo_to_base.get(s["href"].strip("/").split("/")[2]) for s in files["A"]["linked"]]
            case = Case(id=f"{g}/{lang}", source_lang="en", target_lang=lang, source=master,
                        refs={"catalog": catalogs[lang], "catalog_en": catalogs["en"],
                              "mentioned": mentioned[g], "linked": [b for b in linked if b]})
            cases.append(case)
            for a, d in files.items():
                pin, pout = run["prices_usd_per_mtok"][a]
                cost = (d["input_tokens"] * pin + d["output_tokens"] * pout) / 1e6
                outputs.append(Output(
                    arm=a, case_id=case.id,
                    # Where assembly failed, the 23 Nov metrics read the raw output; same here.
                    result=d["assembled"] or {**d["raw"], "stories": []},
                    usage=Usage(d["input_tokens"], d["output_tokens"], cost, d["seconds"]),
                    error=d["assembleError"]))
    return cases, outputs
