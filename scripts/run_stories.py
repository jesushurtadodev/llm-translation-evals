"""Milestone 3: every arm x the 60 frozen cases, with a hard spending ceiling.

    AUDIOREL_BACKEND=~/Developer/cuentautor-full-stack/cuentautor-backend-unified \\
      uv run --extra run python scripts/run_stories.py [--ceiling 20]

Each (arm, case) is cached by runner.run, so a rerun resumes and never pays twice.
Before a call starts, its estimated cost is reserved against the ceiling; a call that
would cross it is not started. Every call is logged to runs/stories/calls.jsonl with
wall-clock times, so the time and money figures in the write-up come from this file.
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
from audiorel_evals import stories, story_arms  # noqa: E402
from audiorel_evals.runner import run  # noqa: E402
from pilot_story import load_keys  # noqa: E402

OUT = ROOT / "runs" / "stories"
# Per-call reservation, about 1.5x the dearest pilot call (Hindi) of each arm.
RESERVE = {"A": 0.04, "B": 0.30, "C": 0.08, "D": 0.01, "E": 0.04}
PER_ARM = 3  # concurrent calls per arm


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ceiling", type=float, default=20.0)
    ap.add_argument("--arms", default=",".join(story_arms.MODELS), help="e.g. A,E")
    args = ap.parse_args()
    load_keys()
    cases = stories.load_cases()
    arms = {n: story_arms.make_arm(n) for n in args.arms.split(",")}
    src_len = {c.id: sum(len(s["text"]) for s in c.source["scenes"]) for c in cases}
    OUT.mkdir(parents=True, exist_ok=True)
    log = OUT / "calls.jsonl"

    lock = threading.Lock()
    state = {"spent": 0.0, "reserved": 0.0, "skipped": 0}
    rows: list[dict] = []

    def one(arm_name: str, case) -> None:
        with lock:
            if state["spent"] + state["reserved"] + RESERVE[arm_name] > args.ceiling:
                state["skipped"] += 1
                return
            state["reserved"] += RESERVE[arm_name]
        cached = any((OUT / arm_name).glob(f"{case.id}.*.json"))
        start = now()
        try:
            out = run([arms[arm_name]], [case], OUT)[0]
        finally:
            with lock:
                state["reserved"] -= RESERVE[arm_name]
        sc = (out.result or {}).get("scenes") or []
        row = {
            "arm": arm_name, "model": story_arms.MODELS[arm_name]["model"], "case": case.id,
            "started": start, "finished": now(), "cached": cached,
            "seconds": out.usage.seconds, "input_tokens": out.usage.input_tokens,
            "output_tokens": out.usage.output_tokens, "cost_usd": out.usage.cost_usd,
            "scenes": f"{len(sc)}/{len(case.source['scenes'])}",
            "ratio": round(sum(len(s.get("text", "")) for s in sc) / src_len[case.id], 3) if sc else None,
            "error": out.error,
        }
        with lock:
            if not cached:
                state["spent"] += out.usage.cost_usd
                with log.open("a") as f:
                    f.write(json.dumps(row, ensure_ascii=False) + "\n")
            rows.append(row)
            print(f"{row['finished']} {arm_name} {case.id:<40} {row['seconds']:>6.1f}s ${row['cost_usd']:.4f} "
                  f"{row['scenes']:>6} {row['ratio']} {'cached' if cached else ''}{(' ERR ' + out.error[:80]) if out.error else ''}"
                  f"  | spent ${state['spent']:.2f}", flush=True)

    t0 = time.monotonic()
    started = now()
    # One pool per arm so a slow arm (Opus) never starves the cheap ones.
    pools = [ThreadPoolExecutor(PER_ARM) for _ in arms]
    futures = [pool.submit(one, name, c) for pool, name in zip(pools, arms) for c in cases]
    for f in futures:
        f.result()
    for p in pools:
        p.shutdown()

    summary = {"started": started, "finished": now(), "wall_seconds": round(time.monotonic() - t0),
               "ceiling_usd": args.ceiling, "spent_this_run_usd": round(state["spent"], 4),
               "skipped_for_ceiling": state["skipped"], "arms": {}}
    for name in arms:
        r = [x for x in rows if x["arm"] == name]
        ok = [x for x in r if not x["error"]]
        secs = sorted(x["seconds"] for x in ok)
        summary["arms"][name] = {
            "model": story_arms.MODELS[name]["model"], "calls": len(r), "errors": len(r) - len(ok),
            "cost_usd": round(sum(x["cost_usd"] for x in r), 4),
            "input_tokens": sum(x["input_tokens"] for x in r), "output_tokens": sum(x["output_tokens"] for x in r),
            "seconds_total": round(sum(secs), 1),
            "seconds_p50": round(statistics.median(secs), 1) if secs else None,
            "seconds_p90": round(secs[int(0.9 * (len(secs) - 1))], 1) if secs else None,
            "would_retry_lt_0_85": sum(1 for x in ok if x["ratio"] is not None and x["ratio"] < 0.85),
            "scene_mismatch": sum(1 for x in ok if x["scenes"].split("/")[0] != x["scenes"].split("/")[1]),
        }
    name = "summary.json" if set(arms) == set(story_arms.MODELS) - {"E"} else f"summary-{''.join(arms)}.json"
    (OUT / name).write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
