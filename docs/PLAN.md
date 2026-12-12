# Plan

Two outcomes, in this order:

1. **A real decision for AudioRel.** Story translation runs on `gpt-4o`, hard-coded,
   and has never been compared with anything. The eval answers: keep it, or switch,
   at what quality and cost per story across 20 languages.
2. **A portfolio piece for AI Engineer roles.** It should show that I can do the
   things job ads ask for: build an eval harness in Python, design arms that
   isolate one variable, calibrate an LLM judge against labels, and wire a
   regression eval into CI. A public repo, a short write-up and a result table.

The second outcome only counts if the first one is real. A demo harness on toy
data proves less than one decision on production data.

## Milestones

| # | Milestone | Deliverable | Done when | API cost |
|---|---|---|---|---|
| 0 | Skeleton | types, cached runner, 4 checks, report, tests | done (8 tests, two checks broken on purpose to confirm they go red) | $0 |
| 1 | **Reproduce 23 Nov** | loader for the 72 stored outputs, `catalog_titles` check, report | the harness reaches the same verdict: 0 linked-title misses in arm A vs 6–7 in B and C, all extra quotes in Japanese for A, 2 broken structures in B. If it doesn't, the harness is wrong, not the old eval | $0 |
| 2 | **Story dataset** | 10 English masters frozen from the public API, chosen across age ranges, lengths and dialogue density; 6 target languages, **Spanish among them** (the human-labelled language) | cases committed with their source; selection criteria written down | $0 |
| 3 | **Story run** | 3 arms × 10 stories × 6 languages = 180 translations | report with findings per arm, inherited errors apart, cost per story | estimated before running, see Budget |
| 4 | **Labels** | blind labels on a sample (see Who labels) | ≥ 40 labelled outputs, with the key stored apart | small |
| 5 | **Judge** | one judged criterion: faithfulness of meaning | judge agreement with labels reported next to every judged number; the judge comes from a different provider than the arm it grades, or both are reported | small |
| 6 | **Decision + write-up** | recommendation for AudioRel, cost at 20 languages, public report | Jesús decides; if the model changes, the PR that changes it links the report | $0 |
| 7 | **Regression in CI** | GitHub Action: deterministic checks on every change to the translation prompt, on a fixed 1 story × 3 languages subset | a prompt change that breaks structure fails the PR (broken on purpose once to see it red) | cents per run |
| 8 | **Audit the production validator** | the in-pipeline LLM that flags duplicates and hallucinations, measured against the same labels | precision and recall on the labelled set | small |

Milestones 1 and 2 cost nothing and can start now. Nothing that spends API money
runs without an estimate and an OK first.

## Milestone 1 result (11 Dec 2026)

The 72 outputs are frozen in `data/2026-11-23/` (public guides, catalog titles and
model outputs; no prompts). `scripts/reproduce_2026_11_23.py` re-scores them and
`tests/test_reproduce_nov23.py` pins the numbers.

| Check | A · Opus 5.5 | B · gpt-4o old prompt | C · gpt-4o current | Published 23 Nov |
|---|---|---|---|---|
| Linked story, title not the catalog's | 0 | 6 | 7 | 0 / 6 / 7 ✓ |
| Named-only story, title not the catalog's (own + 18 inherited) | 3 + 18 | 7 + 18 | 6 + 18 | 21 / 25 / 24 ✓ |
| Broken structure | 0 | 2 | 0 | 0 / 2 / 0 ✓ |
| metaTitle > 65 or description > 160 | 0 | 2 | 4 | 0 / 2 / 4 ✓ |
| Cost | $3.08 | $0.69 | $0.70 | ✓ |
| Extra quotes, own | 12 (11 ja) | 5 | 3 | 10 (all ja) / 0 / 2 ✗ |

The quote row does not match, and the rule was left as it is rather than tuned to
the old numbers. Opening the findings shows why:

- B's 5 are **quoted invented titles** (お菓子の逃げたおじいさん). The 23 Nov manual
  count filed them under titles, not quotes.
- A's one non-Japanese finding is «das, was erzählt wird», a phrase mentioned as a
  phrase: a false positive.
- 4 quotes in fr and hi appear in all three arms, so the report sets them apart as
  inherited from the master.

A deterministic rule cannot tell a quoted invented title from invented speech.
That distinction needs the labels (milestone 4) and the judge (milestone 5).

## Milestone 2 result (11 Dec 2026)

`data/stories-2026-12-11/` holds 10 English masters, their published translations in
6 languages and the 7 catalogs (id, slug, title), all from the public API.
`scripts/freeze_stories.py` rebuilds it; `audiorel_evals.stories` holds the rule;
`tests/test_stories.py` re-runs the rule on the saved metrics and must pick the same ten.

**Target languages**: es, fr, de, ja, ar, hi. Spanish is the human-labelled one; the
other five keep the scripts of the 23 Nov run (Latin, Japanese, Arabic RTL,
Devanagari). Turkish from that run made room for Spanish.

**Selection rule** (code, not judgement):

1. Eligible: published in English and in all 6 languages (checked against each
   language's catalog), age 3+, 2,000–8,000 characters of scene text, 4+ scenes,
   and clearly low (< 6 %) or clearly high (≥ 17 %) dialogue: the bottom and top
   third of the catalog. 242 of 674 stories.
2. Six cells: age 3–5, 6–8, 9+ × low/high dialogue. Each cell takes the story
   closest to its median length; 3–5 and 6–8, the two big groups, also take their
   longest. One story per author. Ties break by slug.

| Age | Dialogue | Story | Chars | Scenes |
|---|---|---|---|---|
| 3–5 | low | annie-oakley | 3,882 | 12 |
| 3–5 | low | mother-hulda | 5,478 | 8 |
| 3–5 | high | the-pie-and-the-patty-pan | 4,139 | 5 |
| 3–5 | high | the-velveteen-rabbit | 6,807 | 10 |
| 6–8 | low | how-odin-got-wisdom | 5,209 | 12 |
| 6–8 | low | a-study-in-scarlet | 7,563 | 12 |
| 6–8 | high | odysseus-and-the-sirens | 4,652 | 16 |
| 6–8 | high | the-little-prince | 7,966 | 25 |
| 9+ | low | legend-of-sleepy-hollow | 6,024 | 12 |
| 9+ | high | bluebeard | 5,132 | 15 |

60 cases from about 57,000 characters of English, so about 340,000 characters
translated per arm.

**Each master is exactly what production sends** to `translateStoryLiterary`:
title, synopsis (short, else long), age range and scenes with id, number, text and
`keyMoment`. Published scenes carry no `keyMoment` or `summary`, so production
sends none and neither does the dataset. `the-little-prince` has no synopsis in
production; it is kept that way.

**Found while freezing**: an English document can list a language in
`translations` whose document is not published (`the-lambkin-and-the-little-fish`,
es: 404). The first draft of the rule trusted `translations`; it now reads each
language catalog, and a test keeps it that way.

**What was checked**: 23 tests pass. Three parts were broken on purpose after
committing, and each turned a test red: the published-in-every-language check, the
median-length choice, and the closing-punctuation rule of the dialogue detector.
The last one stayed green the first time, because no test covered scare quotes
('old days'); the test was added and the break repeated until it went red.

## Arms for milestone 3

One variable per arm, everything else frozen (prompt, glossary, author style,
temperature, input):

| Arm | Model | Why |
|---|---|---|
| A | `gpt-4o` | production today: the baseline |
| B | Claude Opus 5.5 | won the guide-translation eval; is it also better on literary stories, and at what cost? |
| C | a cheaper model (Claude Sonnet 5.5 or Haiku 5.5) | is the quality gap worth the price at 20 languages? |

If B or C wins, a fourth arm can test a prompt change on the winner, never on
two variables at once.

## Who labels

On 23 Nov the blind reviewers were agents. That is cheap and fast, but it is a
model grading models, and a judge calibrated against it would be calibrated
against another model. Options, best first:

1. **Spanish is one of the target languages, labelled by Jesús** (native,
   decided 11 Dec 2026). About 20 outputs, roughly an hour. That gives a human
   gold set for one language.
2. **Native readers from AudioRel's network** for one or two more languages,
   if anyone agrees.
3. **An agent panel** for the remaining languages, with its disagreement reported
   and the human subset used to measure how far it can be trusted.

The report states which labels came from whom.

## Budget

Measured story sizes: 3.6k–5.1k characters of English (6–15 scenes). From the
23-Nov run, one guide translation cost about $0.03 on `gpt-4o` and $0.13 on Opus
5.5. Stories are a similar size, so a rough order of magnitude for milestone 3
is **$10–30**. Before running: one story × one language per arm with real
token counts, then a firm estimate. Labels and judge add a few dollars.
Whole plan: **under $50**.

### Pilot (11 Dec 2026): real token counts

One story (`odysseus-and-the-sirens`, 4,652 characters, 16 scenes) through the
production prompt, loaded by `scripts/prod_prompt.mjs` from the backend checkout
(the prompt is not copied here). Spanish and Hindi, the cheapest and the
costliest language. All four models returned 16/16 scenes at 1.0–1.07× the source
length. Pilot cost: **$0.44**.

| Arm | Model | $ es | $ hi | Full run, 60 cases (es → hi pace) |
|---|---|---|---|---|
| A | gpt-4o | 0.021 | 0.026 | $1.57 – 1.87 |
| B | Claude Opus 5.5 | 0.125 | 0.180 | $9.20 – 13.22 |
| C | Claude Sonnet 5.5 | 0.033 | 0.049 | $2.42 – 3.57 |
| D | Claude Haiku 5.5 | 0.003 | 0.004 | $0.22 – 0.31 |

Half the languages are Latin-script (es, fr, de) and half are not (ja, ar, hi),
so the full run sits near the middle: **about $16 for all four arms**, and under
**$20** with room for variance. Claude arms run with thinking (Opus 5.5 cannot turn
it off), which is why their output tokens are 2–4× gpt-4o's: that is the real cost.

Not held constant, and reported: temperature (0.3 on gpt-4o as in production;
Claude models only accept the default) and production's retry when a translation
comes back under 0.85× the source length (not triggered in the pilot; the full
run reports how often each arm would have needed it).

First signal, not a finding yet: the Spanish title. The catalog says «Odiseo y las
Sirenas»; B and D kept «Odiseo», A and C wrote «Ulises y las sirenas». The
catalog-title check will count it.

### Full run (11 Dec 2026): 240 translations, $13.21

`scripts/run_stories.py`, 4 arms x 60 cases, 3 calls at a time per arm, hard ceiling $20
(never reached). Every call is in `runs/stories/calls.jsonl` (git-ignored) with wall-clock
times; the charts for the write-up are drawn from that file.

| arm | model | $ (60) | median s | p90 s | errors | scene count off | ratio < 0.85 |
|---|---|---|---|---|---|---|---|
| A | gpt-4o | 1.56 | 17.7 | 23.4 | 0 | 0 | 20 |
| B | claude-opus-5-5 | 8.62 | 48.3 | 77.4 | 0 | 0 | 13 |
| C | claude-sonnet-5-5 | 2.78 | 25.2 | 37.8 | 0 | 0 | 17 |
| D | claude-haiku-5-5 | 0.25 | 26.7 | 39.0 | 0 | 0 | 20 |

Wall clock 17 min. Total under the $16 estimate (Opus wrote less than in the pilot).

**Finding about production, not about the arms.** The length retry in
`literary-translation-flow.js` compares raw character counts with a flat 0.85. All the
"ratio < 0.85" above are Japanese (all 10 cases, every arm: 0.41-0.70) and Arabic
(3-10 per arm: 0.74-0.95). es/fr/de/hi never go below 0.93. Japanese and Arabic script
use fewer characters for the same text, so with gpt-4o production would retry **every**
Japanese translation and nearly every Arabic one: paying twice and telling the model its
translation was "TOO SHORT". Not checked against production logs; the next step is to
read them before proposing a per-language threshold.

### Arm E (12 Dec 2026, #3434): the flat length line does nothing to length, $1.56

Arm A minus the two first-prompt lines that ask for 0.95x-1.15x the source length
(the "do not summarize" lines stay). Same 60 cases, same flow commit (a5d814d0).

| | A (with line) | E (without) |
|---|---|---|
| Median length ratio, ja | 0.45 | 0.46 |
| Median length ratio, ar | 0.79 | 0.79 |
| Median length ratio, es/fr/de/hi | 0.99-1.12 | 0.99-1.12 |
| Median paired difference E-A | | +0.002 (E shorter in 23/60) |
| Below the new per-language minimum (#3433) | 0 | 0 |
| Scene mismatches / errors | 0 / 0 | 0 / 0 |

gpt-4o ignores the line: Japanese comes out at 0.45 with or without being asked
for 0.95. Latency differed (p50 17.7 s vs 9.6 s) but A ran beside three other arms
on another day, so that is not attributed to the prompt. Quality is not judged yet
(milestone 4).

## Risks and how the plan handles them

| Risk | Handling |
|---|---|
| The published translations were made by `gpt-4o`, the baseline | they are not used as a gold standard, only for structure, names and catalog titles |
| A judge prefers outputs from its own family | judge from another provider than the graded arm, or both judges reported |
| Small samples | counts with every finding readable, no claims of statistical significance |
| Production prompts are private | arms read them from a local path that is not committed; public reports show results, not prompts |
| Inherited errors blamed on a model | findings present in every arm are reported apart |

## What gets published

- Public repo, once the name is chosen. Code, design, plan, cases made from
  public content and reports. No prompts, no keys, no user data.
- A write-up when milestone 6 lands, linked from jesushurtado.dev/how-i-build/
  (it is announced there as "Next: evals in Python").
- A LinkedIn post with the result table.

## Order

Milestone 1 → 2 can run now at no cost. Milestone 3 waits for the budget OK.
Milestone 4 needs about an hour from Jesús. Milestones 7 and 8 can go after the
decision.

## How the judge is shown: knitting

The engineering guides on audiorel.com are illustrated in a knitted style. The
judge uses the same visual language, because a translation checked against its
source maps closely onto knitting checked against its pattern:

| Knitting | Translation eval |
|---|---|
| The pattern | the English master |
| The knitted piece | a translation |
| A dropped stitch | an omission (`length_ratio`, judge: missing meaning) |
| An extra stitch | something added (`added_numbers`, `extra_quotes`, judge: invented content) |
| The wrong colour of yarn | a wrong term or a catalog title that doesn't match |
| A pattern repeat that comes out a row short | broken structure (`structure`) |
| A flaw that is in the pattern itself | an inherited error: every knitter copies it |
| Two inspectors comparing notes | judge calibration against labels |

What gets made:

- **The report as a knitted swatch.** Each arm is a strip: one row per scene,
  each finding a visible flaw in the stitch where it happened. Hovering on a flaw
  shows the finding (scene, check, evidence). A clean arm is a clean strip.
- **The judge as an inspector** holding a magnifying glass over the swatch,
  with its agreement with the labels shown as "agrees with the human inspector
  N of M times".
- **One image per milestone result** for the write-up and the LinkedIn post, in
  the same style as the guide diagrams.

It is a presentation layer over the same findings, never a replacement: every
flaw in the swatch opens to the exact finding behind it.
