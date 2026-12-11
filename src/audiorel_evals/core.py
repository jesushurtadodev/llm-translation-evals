"""Plain, JSON-serialisable types shared by the runner, checks and report."""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from typing import Any, Callable


@dataclass(frozen=True)
class Case:
    """A frozen input: what the model receives, plus references to check against."""
    id: str
    source_lang: str
    target_lang: str
    source: dict[str, Any]          # e.g. {"title": ..., "scenes": [{"id": ..., "text": ...}]}
    refs: dict[str, Any] = field(default_factory=dict)  # catalog titles, published translation...


@dataclass
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    seconds: float = 0.0


@dataclass
class Output:
    arm: str
    case_id: str
    result: dict[str, Any] | None   # same shape as Case.source when it worked
    usage: Usage = field(default_factory=Usage)
    error: str | None = None


@dataclass(frozen=True)
class Finding:
    """One concrete problem. Scores are counts of these, so every number can be opened."""
    check: str
    where: str
    detail: str


# An arm is a name plus a callable. Providers live outside the core, so tests need no network.
Generate = Callable[[Case], tuple[dict[str, Any], Usage]]


@dataclass(frozen=True)
class Arm:
    name: str
    config: dict[str, Any]          # model, prompt version, context: change ONE per arm
    generate: Generate

    def key(self, case: Case) -> str:
        blob = json.dumps({"arm": self.config, "case": asdict(case)}, sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(blob.encode()).hexdigest()[:16]
