"""arms × cases → outputs, cached on disk so a rerun never regenerates by accident."""
from __future__ import annotations

import json
import time
from dataclasses import asdict
from pathlib import Path

from .core import Arm, Case, Output, Usage


def run(arms: list[Arm], cases: list[Case], out_dir: Path) -> list[Output]:
    outputs: list[Output] = []
    for arm in arms:
        for case in cases:
            path = out_dir / arm.name / f"{case.id}.{arm.key(case)}.json"
            if path.exists():
                d = json.loads(path.read_text())
                outputs.append(Output(d["arm"], d["case_id"], d["result"], Usage(**d["usage"]), d["error"]))
                continue
            t0 = time.monotonic()
            try:
                result, usage = arm.generate(case)
                usage.seconds = usage.seconds or round(time.monotonic() - t0, 2)
                out = Output(arm.name, case.id, result, usage)
            except Exception as e:  # a failed call is a result to report, not a crash
                out = Output(arm.name, case.id, None, Usage(seconds=round(time.monotonic() - t0, 2)), f"{type(e).__name__}: {e}")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(asdict(out), ensure_ascii=False, indent=2))
            outputs.append(out)
    return outputs
