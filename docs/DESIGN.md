# Design

## 1. What we evaluate first

AudioRel runs several LLM pipelines: story generation, literary translation into
20 languages, guide translation, image validation with a vision model, SEO
metadata and comprehension quizzes. We start where a decision is waiting and
the output can be checked.

| # | Pipeline | Today | Open question |
|---|---|---|---|
| 1 | Guide translation | Opus 5.5, measured on 23 Nov | Port it as the reference case: the harness has to reproduce that verdict |
| 2 | **Story literary translation** | `gpt-4o`, temperature 0.3, one JSON call per story, never compared | Would a newer or cheaper model translate as faithfully, keep the structure and cost less? |
| 3 | In-pipeline translation validator (an LLM that flags duplicates and hallucinations) | Runs in production, never measured | How often is it right? It is a judge, so it gets calibrated like one |

Story translation is the first new question. It has a clear decision attached (which
model), stable inputs (the published English masters) and references (the
published translations, which were reviewed).

## 2. Principles, from the 23-Nov eval

1. **Change one variable per arm.** The 23-Nov run used three arms. Arm C (old
   model + new prompt) is what separated "the model" from "the prompt". Without
   it, the two effects were confounded.
2. **Freeze inputs and context once, then pass them to every arm.** Deterministic
   context (catalog titles, links) was resolved once and passed unchanged to all
   three arms.
3. **Deterministic checks first.** Structure, counts, added numbers, quotes the
   source doesn't have, titles that don't match the catalog. They are cheap,
   exact and explainable, and they caught most of what mattered.
4. **A judge is a model, so it gets evaluated too.** An LLM judge is only trusted
   on a criterion after it agrees with reference labels on a held-out set, and
   that agreement is reported next to every score it produces. Where the labels
   come from matters: see PLAN.md, "Who labels".
5. **Blind review on a sample.** Labels shuffled, key stored apart. On 23 Nov
   the reviewers were agents, and they found 38 meaning errors in one arm and 5
   in another, which no automatic check measured. A model reviewing models is a
   known weakness: a human-labelled subset is planned (PLAN.md).
6. **Separate inherited errors from new ones.** An error present in all arms
   usually comes from the source. It is reported apart, because changing the
   model won't fix it.
7. **Cost and latency are columns, not footnotes.** The decision is quality per
   dollar.
8. **A check that finds nothing needs a positive control.** Each check ships with
   a test case it must flag, so "0 failures" can't mean "the check didn't run".

## 3. Architecture

```
cases/            frozen inputs: source text + references (catalog, published translation)
src/audiorel_evals/
  core.py         Case, Arm, Output, Finding: plain dataclasses, JSON-serialisable
  runner.py       arms × cases → outputs, cached on disk by (arm, case) hash
  metrics/        one module per family of checks; each returns Findings
  report.py       per-arm table: findings by type, inherited vs new, cost
runs/             outputs and reports (git-ignored; a report is committed when it backs a decision)
```

- **Providers stay outside the core.** An arm names a callable that takes a case
  and returns text plus usage. That keeps the harness testable without network
  calls, and lets the guide arms reuse the production script's own call.
- **Outputs are cached.** A rerun never regenerates by accident; that is how the
  23-Nov run stayed at $4.47.
- **Findings, not scores.** A check returns concrete findings (where, what,
  evidence). Scores are counts of findings, so every number in a report can be
  opened and read.

## 4. Checks (first set)

| Check | Catches | Origin |
|---|---|---|
| `structure` | scene count changed, empty or duplicated scenes, broken lists | 23-Nov (e): GPT-4o broke structure 2 times out of 24 |
| `extra_quotes` | quotes in the translation that the source doesn't have | 23-Nov (b): Japanese reported speech turned into quotes |
| `added_numbers` | numbers that are not in the source | 23-Nov (d): "5 examples" instead of 10 |
| `length_ratio` | output length out of the band for the language pair | cheap signal for omissions |
| `catalog_titles` | a named story whose title is not the catalog's title in that language | 23-Nov (c) |
| `language_leak` | source-language words left in the output | 23-Nov reviews: "retell" left inside Japanese |

Judged criteria (after calibration): faithfulness of meaning, naturalness for
a native reader, age-appropriateness.

## 5. Data and what can be public

- Stories, guides and catalog titles are already public on audiorel.com. They
  can be evaluation data.
- Production prompts live in a private repository. Arms that need them read
  them from a local path that is not committed. Public reports show results,
  not prompts.
- No user data. Nothing here touches accounts, listening or payments.

## 6. Milestones

1. **Skeleton** (this commit): types, runner with cache, four checks with
   positive controls, report.
2. **Reproduce 23 Nov**: load those 72 outputs as a finished run and check the
   harness reaches the same verdict. If it doesn't, the harness is wrong.
3. **Story translation**: 10 stories × 6 languages × arms
   (`gpt-4o` as today, two candidates), plus a cost estimate before running.
4. **Judge**: one criterion (faithfulness), calibrated on labels from
   milestone 3, agreement reported.
5. **Validator audit**: measure the in-production translation validator
   against the same labels.
