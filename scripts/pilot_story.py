"""Milestone 3, step 1: one story x one language per arm, real token counts.

    AUDIOREL_BACKEND=~/Developer/cuentautor-full-stack/cuentautor-backend-unified \\
      uv run --extra run python scripts/pilot_story.py

Keys come from the backend's .env (OPENAI_API_KEY, ANTHROPIC_API_KEY) and are
never written anywhere. Outputs go to runs/ (git-ignored). Prints the cost of the
pilot and the projected cost of the full run (60 cases per arm).
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from audiorel_evals import stories, story_arms  # noqa: E402
from audiorel_evals.runner import run  # noqa: E402

CASE = sys.argv[1] if len(sys.argv) > 1 else "odysseus-and-the-sirens/es"  # median length, high dialogue, the labelled language


def load_keys() -> None:
    env = Path(os.environ["AUDIOREL_BACKEND"]).expanduser() / ".env"
    for line in env.read_text().splitlines():
        k, _, v = line.partition("=")
        if k.strip() in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY") and k.strip() not in os.environ:
            os.environ[k.strip()] = v.strip().strip('"').strip("'")


def main() -> None:
    load_keys()
    cases = stories.load_cases()
    case = next(c for c in cases if c.id == CASE)
    total_chars = sum(len(s["text"]) for c in cases for s in c.source["scenes"])
    scale = total_chars / sum(len(s["text"]) for s in case.source["scenes"])
    arms = [story_arms.make_arm(n) for n in story_arms.MODELS]
    outs = run(arms, [case], Path(__file__).resolve().parents[1] / "runs" / "pilot")
    src_len = sum(len(s["text"]) for s in case.source["scenes"])
    print(f"case {CASE}; full run = {scale:.1f}x this case's text\n")
    print("arm  model               in    out   $pilot   s     scenes  ratio   $full(60)")
    spent = 0.0
    for o in outs:
        cfg = story_arms.MODELS[o.arm]
        if o.error:
            print(f"{o.arm}    {cfg['model']:<18} ERROR {o.error[:120]}")
            continue
        sc = o.result.get("scenes") or []
        ratio = sum(len(s.get("text", "")) for s in sc) / src_len
        spent += o.usage.cost_usd
        print(f"{o.arm}    {cfg['model']:<18} {o.usage.input_tokens:<5} {o.usage.output_tokens:<5} "
              f"{o.usage.cost_usd:<8.4f} {o.usage.seconds:<5.0f} {len(sc):>2}/{len(case.source['scenes']):<4} "
              f"{ratio:<7.2f} {o.usage.cost_usd * scale:.2f}")
    print(f"\npilot spent ${spent:.4f}")


if __name__ == "__main__":
    main()
