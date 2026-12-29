# What got cancelled?

A parent meeting can be cancelled while children still have practice. A clock can be a deadline to reply. A last-minute change can concern a different group. After Class asks the family to check such notices before assigning a driver.

[Inspect every case](https://triggerrr666.github.io/after-class/scope/#en) · [Try a fictional reply](https://triggerrr666.github.io/after-class/scope/week.html#en/stage/reply) · [Watch one local run](https://triggerrr666.github.io/after-class/scope/reply.html#en)

## The comparison we set aside for last

We froze the [reviewer and protocol](https://github.com/Triggerrr666/after-class/tree/55b64013fa8d4895669fdae60d1fe79b1f3cf724) before scoring [M](m/plan.json) and [N](n/plan.json). The [protocol](protocol.md) separates a wrong time or cancellation from a needless question. The [previous public version](https://github.com/Triggerrr666/after-class/tree/8423e452a47b175e9e0b100baa44b8a0a75f2a9c) and the revised skill used **the same saved Spark readings** within each row. We changed the review logic. This comparison did not involve training the model or running it twice.

| Set | Exact, previous → revised | Wrong time | Wrong no-pickup | Extra question | Correct time or no-pickup |
|---|---:|---:|---:|---:|---:|
| [M · mixed week](m/) | 24 → 28 of 42 | 1 → 0 | 0 → 0 | 17 → 14 | 10 → 13 of 27 |
| [N · one gym](n/) | 30 → 34 of 42 | 5 → 0 | 0 → 0 | 7 → 8 | 20 → 19 of 27 |
| Together | **54 → 62 of 84** | **6 → 0** | **0 → 0** | **24 → 22** | **30 → 32 of 54** |

An exact answer matches the reference time, `off` (no family pickup) or `ask`. The keys call for 40 clocks, 14 no-pickup decisions and 30 questions. **The revised planner asked 52 times**, up from 48. It replaced six incorrect clocks with needed questions and recovered eight previously missed definite answers. It also lost six previously correct proposals. Its 22 remaining errors were all extra questions. N in particular lost one correct proposal overall. A family would have to follow up more often than the headline score might suggest.

- [M33](https://triggerrr666.github.io/after-class/scope/#en/m33) has three clocks on separate lines. Sign-in at 09:30 and cleanup at 10:50 leave a clear instruction to pick up at 11:05.
- [N37](https://triggerrr666.github.io/after-class/scope/#en/n37) assigns 16:00 to one grade and 17:00 to the others. The child's grade is missing. The planner now asks which group applies.
- [M30](https://triggerrr666.github.io/after-class/scope/#en/m30) asks the family to check lost property during a clearly stated 16:50 pickup. The revision asks unnecessarily. The other lost matches are [M26](https://triggerrr666.github.io/after-class/scope/#en/m26), [M42](https://triggerrr666.github.io/after-class/scope/#en/m42), [N11](https://triggerrr666.github.io/after-class/scope/#en/n11), [N14](https://triggerrr666.github.io/after-class/scope/#en/n14) and [N33](https://triggerrr666.github.io/after-class/scope/#en/n33).

### What was independent

We asked separate AI test writers for new synthetic messages and keys, without showing them the implementation, prior examples, readings or scores. Codex wrote M and Claude Opus 5.5 wrote N. Each had its own constraints and a deliberately limited range of places and schedules. We held both sets out of development and kept every row, including the losses. A [second Codex reading](second-reader.json) after scoring used only the inputs and plans, including M's target counts. It agreed with all 84 decisions. It did not review the software or see the keys. This is a consistency check among AI readers. There are no human annotations, real family data or population-level tests. The digests in each plan detect changed files and cannot certify independence or timing.

## Which step helped?

These additional comparisons were made **after** the main evaluation. They describe the same 84 examples and did not guide changes to the frozen reviewer. [Run the comparisons](../../tests/comparisons.py) to see the decisions and differences.

| Method | Exact / 84 | Wrong time | Wrong no-pickup | Extra question | Correct proposals / 54 |
|---|---:|---:|---:|---:|---:|
| Ask about everything | 30 | 0 | 0 | 54 | 0 |
| Last clock in the official notice | 39 | 27 | 0 | 18 | 34 |
| First Spark reading alone | 52 | 23 | 0 | 9 | 44 |
| Last clock fed into the revised reviewer | 52 | 1 | 0 | 31 | 23 |
| First Spark reading and revised reviewer | 58 | 0 | 0 | 26 | 28 |
| Saved readings including retries and revised reviewer | 62 | 0 | 0 | 22 | 32 |

The last-clock rule takes the last valid 24-hour time or asks if none is present. It cannot propose `off`. A missing or invalid first reading also counts as `ask`. The two middle replays pass one candidate to the same reviewer. The last-clock substitution is a simulated input and has no model receipt. The conditional second prompt helped on four rows ([M03](https://triggerrr666.github.io/after-class/scope/#en/m03), M07, M37 and N13). The final reviewer accepted a definite answer only if Spark had proposed it on that row. A more capable non-model rule could do better than this simple comparison.

## What the machine ran

| Evidence | M | N |
|---|---|---|
| Input and reference answers | [Week](m/input.json) · [key](m/key.json) | [Week](n/input.json) · [key](n/key.json) |
| Saved local calls | [52 calls](m/votes.json) | [56 calls](n/votes.json) |
| Harness execution, checks and file digests | [19,481 ms](m/proof.json) | [19,681 ms](n/proof.json) |
| Unapproved output | [Plan](m/week.json) · [CSV](m/review.csv) | [Plan](n/week.json) · [CSV](n/review.csv) |

Apple M1, 8 GB. The model was already loaded. These are two observed elapsed times and include the reader's per-call pause, local execution and file checks. No earlier readings were reused. The [settings and reproduction guide](../../RUN.md) cover the Spark Q4_K_M file, local gateway, prompts, retries, Harness checkout and executor. Only the fictional data and its outputs are supplied here.

## Earlier trials and failures

The [24 targeted cases](development/) were designed during review. A [second run](repeat/) of those 24 gave the same readings. A through L contain 480 further development cases. Codex test agents authored A, B, D, E, G, H, I and K. Claude Opus 5.5 authored C, F, J and L. After inspecting errors we revised the skill. The first trial is the output saved with its own version of the skill. The replay column uses today's reviewer on those same saved readings.

| Rows | Previous public reviewer | First trial | Revised replay |
|---|---:|---:|---:|
| Targeted 24 | 16 | 16 | 24 |
| A–L, 480 | 317 | 311 | 400 |
| Included in A–L, [H](h/) 42 | 30 | 26 | 32 |
| Included in A–L, [I](i/) 42 | 27 | 18 | 27 |
| Included in A–L, [K](k/) 42 | 20 | 18 | 31 |

The combined first-trial score was **lower** than the previous public version on A–L. It reflects different interim reviewers. The later 400/480 replay benefited from seeing these cases. The [interactive study](../../docs/scope/index.html) shows all 588 test rows including their first results. The [five-activity demo](demo/), the [separate recording](../recording/), earlier [notice exercise](../notice/) and repeat readings are outside those totals.

## Verify without a model

Run from the repository root with Node 24 and Python 3.11 or later. The four commands need no server or third-party dependencies.

```sh
node tests/scope_runs.mjs
python3 -B tests/scope.py
python3 -B tests/comparisons.py --rows
python3 -B tests/movie.py
```

The Node test rechecks the selected message, allowed choices, parsed outputs, token counts and retry conditions. Python checks the plans, file digests, recorded settings and skill versions, rebuilds the original outputs and compares the embedded study. It also checks that each highlighted excerpt came from the selected source. The movie check covers the raw run, media digests, chapters and bilingual captions. [Separate browser tests](../../tests/reply_browser.py) open the offline page and parse its calendar download. Always confirm actual pickup arrangements separately.
