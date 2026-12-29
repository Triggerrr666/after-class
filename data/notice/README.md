# When the ride is cancelled

[Compare the two notices](https://triggerrr666.github.io/after-class/notices/#en/r07a) · [中文对照](https://triggerrr666.github.io/after-class/notices/#zh/r07a) · [See the remaining error](https://triggerrr666.github.io/after-class/notices/#en/r15a)

Two fictional clubs cancel a shuttle. One adds that teachers will stay. Spark reads `ask`, then `off`. Removing a family pickup on that evidence would be premature. The other explicitly asks guardians to collect at 17:31. Spark reads `17:31`. Treating every cancellation as uncertain would lose that pickup.

[Open the review](https://triggerrr666.github.io/after-class/notices/week.html#en/r07a). Select the question for Session 13. It asks whether the activity is on and whether a parent is needed. Leave it out and select Session 14. Check who can go and confirm it. Download the calendar snapshot. Only the 17:31 event is present. Set the suggestion aside to revoke that selection. This is a static local replay with no sending or calendar account access.

## What changed

The [review skill](../../skill/review.py) checks the occasion, approval language, endpoints, simple gate labels and what a cancellation applies to. A cancelled ride needs an explicit family instruction, exactly one clock and agreement from every usable pass with no missing pass before producing a time. It cannot obtain that time from a rule alone. Follow-up drafts include the date and a targeted question. The app does not insert labels or messages into the draft.

The prompts, choice parser, local model and Harness configuration stayed fixed. We changed the deterministic review. Each score counts a time, `off` or `ask` before the adult takes any action. Wrong times and wrong cancellations count separately from unnecessary questions.

| Self-authored batch | First reading | Original review | Revision at that run | Wrong time or cancellation, old → revised | Extra questions, old → revised | Both sides correct, revised | Calls |
|---|---:|---:|---:|---:|---:|---:|---:|
| [Development](updated/plan.json) | 18/24 | 20/24 | 24/24 | 3 → 0 | 1 → 0 | 12/12 | 30 |
| [First follow-up](followup/plan.json) | 23/32 | 27/32 | 31/32 | 4 → 1 | 1 → 0 | 15/16 | 41 |
| [Last check](check/plan.json) | 20/36 | 28/36 | 35/36 | 6 → 0 | 2 → 1 | 17/18 | 45 |

- **24 notices.** Input and answers were saved before running the [submitted version](https://github.com/Triggerrr666/after-class/tree/bc61905eb7d0e876b947b41cf6bbe0928f783c64). It returned three premature times and deferred a real pickup. [Original readings](original/votes.json) and [new readings](updated/votes.json) came from two local runs. Text, parsed choices, finish states and token counts matched, elapsed times differed. This set guided development. [Key](updated/key.json) · [Receipt](updated/proof.json)
- **32 notices.** Written after freezing [revision one](https://github.com/Triggerrr666/after-class/tree/b3ecb6a4ce58799765d2cf10e84857f139f18ed5). It treated a Chinese proposal as final even though someone still needed to agree. [F08B](https://triggerrr666.github.io/after-class/notices/#en/f08b) remains a miss here. We then added an approval check. [Key](followup/key.json) · [Readings](followup/votes.json) · [Receipt](followup/proof.json)
- **36 notices.** Written after freezing [revision two](https://github.com/Triggerrr666/after-class/tree/9dbf8066034132185b888d187b22de6dbe8acf5a). The reviewer stayed fixed for this final batch. The remaining miss was R15A. The note said the activity began at 15:40 and ended at 17:20. Spark returned an unsupported usual time and then an invalid response. The final review asked the parent. [Input](check/input.json) · [Key](check/key.json) · [Readings](check/votes.json) · [Receipt](check/proof.json) · [Unreviewed ledger](check/review.csv)

For the last two batches we replayed the original review against the same saved readings from the corresponding local run. The first-reading column maps a missing, invalid or skipped choice to `ask`. Each group-chat-only case is included and costs no inference. A pair counts only when both rows match. The plans record locally prepared input and key digests. The development team recorded these locally. There was no independent preregistration. Each batch tests related language patterns. No third party supplied or labeled the data. These counts support no estimate of accuracy in real families.

The original 48 published decisions are unchanged on replay. Free-form location names, nuanced negation, multilingual shorthand, context in earlier messages and instructions applying to different groups can still fool the reviewer. It compares six common gate labels in English and Chinese and does no geocoding. A missed follow-up can matter. Always inspect the original message and confirm arrangements with a person.

## Reproduce without inference

From the repository root, use Node 24 and Python 3.11 or later.

```sh
node tests/verify.mjs
python3 -B tests/notices.py
python3 -B -m unittest discover -s tests
```

The checks compare the model settings, skill sources and saved file digests, rerun the archived and revised Python reviewers, compare the CSV bytes and plan, and verify the review pages. [Archived code](../../tests/archive/) is used only to reproduce historical runs. [Fresh inference and browser tests](../../RUN.md#5-notice-comparison) are optional. The sample screenshots, video and Sentry traces in the original submission are unchanged.
