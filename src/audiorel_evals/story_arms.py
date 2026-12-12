"""Arms for the story-translation run (milestone 3).

One variable per arm: the model. Prompt, input and parsing are production's own,
loaded through scripts/prod_prompt.mjs from a local backend checkout, so the prompt
is never copied here.

Two things cannot be held constant, and the report says so:
- temperature: production sends 0.3 to gpt-4o; current Claude models reject any
  non-default sampling value, so Claude arms run at the default.
- thinking: Claude Opus 5.5 cannot turn it off. All Claude arms run at effort
  "medium" (Opus and Haiku's default) and get room for thinking on top of
  production's output cap; thinking tokens are billed and counted as output.
"""
from __future__ import annotations

import json
import os
import subprocess
import time
from pathlib import Path

from .core import Arm, Case, Usage

ROOT = Path(__file__).resolve().parents[2]
SHIM = ROOT / "scripts" / "prod_prompt.mjs"
THINKING_ROOM = 16000

# USD per million tokens, input / output. gpt-4o as billed on 23 Nov; Claude from
# the Anthropic price table (cached 2026-11-03).
MODELS = {
    "A": {"provider": "openai", "model": "gpt-4o", "price": [2.5, 10.0], "temperature": 0.3},
    "B": {"provider": "anthropic", "model": "claude-opus-5-5", "price": [4.0, 20.0], "effort": "medium"},
    "C": {"provider": "anthropic", "model": "claude-sonnet-5-5", "price": [2.0, 10.0], "effort": "medium"},
    "D": {"provider": "anthropic", "model": "claude-haiku-5-5", "price": [0.1, 0.5], "effort": "medium"},
    # #3434: arm A minus the flat character-ratio lines of the first prompt. The
    # "do not summarize" lines stay, so the only change is the 0.95x-1.15x target.
    "E": {"provider": "openai", "model": "gpt-4o", "price": [2.5, 10.0], "temperature": 0.3,
          "drop": ["- Output text MUST be between 0.95x and 1.15x the length of source text\n",
                   "- If source scene has 100 words, target should have 95-115 words\n"]},
}


def apply_drops(prompt: str, drops: list[str]) -> str:
    """Remove each line exactly once; a line that is missing or repeated is an error."""
    for line in drops:
        n = prompt.count(line)
        if n != 1:
            raise RuntimeError(f"drop: expected 1 match, got {n}: {line!r}")
        prompt = prompt.replace(line, "")
    return prompt


def _node(mode: str, stdin: str) -> dict:
    env = {**os.environ}
    if "AUDIOREL_BACKEND" not in env:
        raise RuntimeError("set AUDIOREL_BACKEND to the cuentautor-backend-unified checkout")
    r = subprocess.run(["node", str(SHIM), mode], input=stdin, capture_output=True,
                       text=True, env=env, timeout=60)
    if r.returncode != 0:
        raise RuntimeError(f"prod_prompt.mjs {mode} failed: {r.stderr.strip()[-500:]}")
    return json.loads(r.stdout)


def flow_input(case: Case) -> dict:
    """What translate-literary hands to translateStoryLiterary."""
    m = case.source
    return {"storyTitle": m["title"], "synopsis": m["synopsis"],
            "scenes": [{k: s[k] for k in ("sceneId", "sceneNumber", "text", "keyMoment")}
                       for s in m["scenes"]],
            "sourceLang": case.source_lang, "targetLang": case.target_lang,
            "ageRange": m["ageRange"], "preserveTiming": True}


def build_prompt(case: Case) -> dict:
    return _node("prompt", json.dumps(flow_input(case), ensure_ascii=False))


def parse_reply(text: str) -> dict:
    return _node("parse", text)


def _call_openai(cfg, prompt, max_out):
    from openai import OpenAI
    r = OpenAI().chat.completions.create(
        model=cfg["model"], messages=[{"role": "user", "content": prompt}],
        temperature=cfg["temperature"], max_tokens=max_out)
    ch = r.choices[0]
    if ch.finish_reason != "stop":
        raise RuntimeError(f"finish_reason={ch.finish_reason}")
    return ch.message.content, r.usage.prompt_tokens, r.usage.completion_tokens


def _call_anthropic(cfg, prompt, max_out):
    import anthropic
    client = anthropic.Anthropic()
    with client.messages.stream(
            model=cfg["model"], max_tokens=max_out + THINKING_ROOM,
            output_config={"effort": cfg["effort"]},
            messages=[{"role": "user", "content": prompt}]) as stream:
        msg = stream.get_final_message()
    if msg.stop_reason != "end_turn":
        raise RuntimeError(f"stop_reason={msg.stop_reason}")
    text = "".join(b.text for b in msg.content if b.type == "text")
    return text, msg.usage.input_tokens, msg.usage.output_tokens


def make_arm(name: str) -> Arm:
    cfg = MODELS[name]

    def generate(case: Case):
        p = build_prompt(case)
        t0 = time.monotonic()
        call = _call_openai if cfg["provider"] == "openai" else _call_anthropic
        prompt = apply_drops(p["prompt"], cfg.get("drop", []))
        text, tin, tout = call(cfg, prompt, p["maxOutputTokens"])
        secs = round(time.monotonic() - t0, 2)
        parsed = parse_reply(text)
        pin, pout = cfg["price"]
        usage = Usage(tin, tout, round((tin * pin + tout * pout) / 1e6, 5), secs)
        if "error" in parsed:
            raise RuntimeError(f"parse: {parsed['error']}")
        return {**parsed, "_promptSha": p["sha"]}, usage

    # The prompt's fingerprint is part of the cache key: a prompt change reruns.
    return Arm(name=name, config={**cfg, "promptSha": prompt_sha()}, generate=generate)


def prompt_sha() -> str:
    """Same fingerprint as prod_prompt.mjs: the flow file plus the authors config."""
    import hashlib
    b = Path(os.environ["AUDIOREL_BACKEND"]).expanduser()
    h = hashlib.sha256((b / "src/genkit/literary-translation-flow.js").read_bytes())
    h.update((b / "src/config/literary-authors.json").read_bytes())
    return h.hexdigest()[:12]
