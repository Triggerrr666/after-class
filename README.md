# After Class

A local pickup planner for a family juggling several after-school clubs. A corrected end time can leave one person with ten minutes for a 25-minute trip. **After Class puts that conflict beside the original notice, before anything reaches the calendar.**

[Try the bilingual weekly review](https://triggerrr666.github.io/after-class/) · [Watch a real local run with captions](https://triggerrr666.github.io/after-class/demo/) · [Inspect nine recorded Sentry traces](https://triggerrr666.github.io/after-class/traces/) · [中文说明](GUIDE.zh.md)

**The school shuttle is cancelled. Does someone still have to drive?** [Compare two real Spark readings](https://triggerrr666.github.io/after-class/notices/#en/r07a) and try the [pickup review](https://triggerrr666.github.io/after-class/notices/week.html#en/r07b). In one notice, the planner needs to ask. In the other, a parent is explicitly due at 17:31.

On the last 36 fictional notices, applying the old and revised checks to the same local readings gave **28 and 35 exact matches**. The remaining [miss](https://triggerrr666.github.io/after-class/notices/#en/r15a) left a clear pickup for a human. [All three rounds and answer keys](data/notice/) include the mistakes that led to each change.

[![Monday's corrected 16:40 pickup leaves Alex 15 minutes short.](docs/walkthrough/week-1440.png)](https://triggerrr666.github.io/after-class/)

## Try it in under a minute

1. Open the [review](https://triggerrr666.github.io/after-class/). Select **Jazz band** and expand **Other messages**. The latest club notice says 16:40 and explicitly rules out 16:00. A group comment has no authority to override it.
2. Select **Run evidence** to see the model reading and the Harness receipt. The original two-stop plan blocks confirmation. Assign **Swim club** to Jo, verify the arrangement yourself and confirm each pickup separately.
3. Select **Drum line**. The proposed time is a question. Follow up instead of importing it. If you disagree with any proposed time or cancellation, choose **Set aside and ask the club**. Restore the proposal to review it again.
4. Save an `.ics` file or print the handoff. Only checked times enter the calendar. Three sample questions remain visible even after review. There is no bulk approval, outbound messaging or calendar account integration.

The published review is an interactive **saved result**. Download [docs/index.html](docs/index.html) and open it directly to use it offline. The [video](docs/demo/after-class.mp4) records real inference and scripted clicks on fictional data. To process a different week, use [the local editor](RUN.md).

## How it works

| Step | Responsibility | Evidence |
|---|---|---|
| Source selection | Take the last club note per activity, using the input order. Skip inference if only group chat exists. | [Example](examples/week.json) · [selector and prompts](inputs.mjs) |
| Local reading | Spark-X2.6-1.7B Q4_K_M proposes the final pickup time, a cancellation or a request for confirmation. A short second prompt handles selected ambiguous or unsupported readings. | [Raw completions, timings and tokens](data/week/votes.json) |
| Harness | A Node host uses SparkACEHarness's `createEdgeModelGateway` with local llama.cpp. `StructuredSkillExecutor` stages the two named inputs and runs the [review skill](skill/review.py) with explicit read and write permissions. | [Host](engine.mjs) · [operation contract](skill/operations.json) · [receipt](data/week/proof.json) |
| Reconciliation | Compare the model result with the source, flag uncertainty and unsupported changes, and check travel buffers between consecutive stops for the same person. Run Harness file and date checks plus an application-specific field check. | [Unreviewed CSV](data/week/review.csv) · [schedule](data/week/week.json) |
| Human review | Check the file digests before building the page. Recompute conflicts on reassignment and clear affected approvals. Only a deliberate download creates a calendar snapshot. | [Page builder](build.mjs) · [browser logic](web/client.js) · [independent readback](docs/walkthrough/09-calendar.png) |

The planner assumes a single local week, a fixed place per activity and messages supplied in chronological order. It cannot verify senders, reach a caregiver, guarantee travel times or decide who is available. A reviewed plan is a snapshot. Reimporting after changes may create duplicates. Use a separate test calendar. Keep real input files and generated pages private. The offline HTML contains the messages you provided.

## What failed

In an early version, both readings returned `off` for an ordinary 16:50 swim pickup. The original note contained no cancellation. The [saved failure](data/first-attempt/README.md) is why a cancellation now needs textual evidence. A repeated answer from one model is weak evidence on its own.

On the revised version the first model reading still proposed 16:30 for an unapproved change. The skill kept it out of the calendar. Another test produced `18:75` twice. Both readings were invalid. The project makes the raw output and the final decision inspectable separately.

| Authored examples | Last clock in the note | First Spark reading | Reviewed by the skill | Local calls | Total run time |
|---|---:|---:|---:|---:|---:|
| Family week | 6/12 | 10/12 | 12/12 | 14 | 5.233 s |
| Twelve contrast pairs | 12/24 | 19/24 | 24/24 | 28 | 10.142 s |

Scores are exact matches to a time, `ask` or `off`, before human approval. The last-clock baseline uses the final valid clock in the selected note, otherwise `ask`. A missing or invalid first choice also counts as `ask`. The family week has nine actionable entries and three deferrals. The contrast pairs have eighteen actionable entries and six deferrals. All twelve pairs matched on both sides after checks. These small fixtures were used during development. **No general accuracy estimate is implied.** Each time is one recorded run on an 8 GB Apple M1 with the server already up. [Test plan](tests/plan.md) · [reference answers](tests/answers.json) · [row-by-row results](data/scores.json)

## When the club gives a window

[Open the orchestra notice](https://triggerrr666.github.io/after-class/window/#en/range). “Please collect between 16:40 and 17:00” does not mean the family agreed to 16:40. The model chose the first time. The review now leaves it undecided. Pick 16:47 and confirm, then change it to 16:48. Notice that the approval disappears. A changed venue needs follow-up and has no time picker.

[![Manual time selection for a flexible pickup](docs/walkthrough/window-en.png)](https://triggerrr666.github.io/after-class/window/#en/range)

For this check, [twelve new examples and individual expected decisions](https://github.com/Triggerrr666/after-class/commit/3d40b07) were committed before the first run. The [original skill](data/boundary-before/) matched 4/12. It recommended six times that needed a person and deferred two answerable cases. A [second local run](data/boundary-after/) gave identical raw model answers. The revised skill matched 12/12 on the same cases. **These examples informed the fixes.** See [the comparison](tests/boundaries.md) for the limits. The video shows the original weekly workflow at [52e629a](https://github.com/Triggerrr666/after-class/tree/52e629a). The window example is a later addition.

## A trace with zero errors can still miss a pickup

[Compare the three cache policies](https://triggerrr666.github.io/after-class/traces/) on the same Monday. The ID-only version is a deliberately flawed control in a separate experiment. The real runner caches model readings by their inputs and rechecks the route on each run. It uses 296 tokens across three turns here, versus 595 for rereading everything. Each produces the same correct correction and handoff. The [trace notes](tracing/README.md) include the failure, actual screenshots, measurement details and reproducible setup.

The optional tracing experiment accepts only the bundled fictional week. The normal editor and command-line runner do not import Sentry. No Sentry account is needed to review the results.

## Reproduce

Node 24 checks the saved outputs. Python 3.11 or later replays the reviewers. Both use only the standard library.

```sh
node tests/verify.mjs
python3 -B tests/notices.py
```

[Full local instructions](RUN.md) cover the pinned Harness revision, exact GGUF source and checksum, server flags, editor, fixtures, validation and recording. All examples, names and locations are synthetic. No weights or dependencies are bundled.

## Credits and scope

One human participant, [Triggerrr666](https://github.com/Triggerrr666), set the project priorities and review requirements, authorized the resources and handled account setup. OpenAI Codex assisted with the design, implementation, synthetic examples, execution, analysis, recording, documentation and publication. The local Spark model performed the notice reading. The same underlying project supports a local workflow demonstration for Spark × SparkACEHarness and a separate Sentry tracing case study.

[Official Spark model](https://huggingface.co/XHToken/Spark-X2.6-1.7B-GGUF) · [SparkACEHarness](https://github.com/XHToken/spark-ace-harness) · [llama.cpp](https://github.com/ggml-org/llama.cpp) · [Sentry JavaScript SDK](https://github.com/getsentry/sentry-javascript). Each dependency remains under its own license. Sentry screenshots show the participant's synthetic experiment.
