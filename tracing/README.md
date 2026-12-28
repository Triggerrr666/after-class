# The correction the cache missed

[Inspect nine recorded traces](https://triggerrr666.github.io/after-class/traces/) · [Watch the running planner](https://triggerrr666.github.io/after-class/demo/) · [Read the filtered span data](../docs/traces/spans.json)

A Monday trip from Maple Hall to East Gym needs 25 minutes. The jazz pickup is initially at 16:00 and swimming ends at 16:50. A correction moves the first pickup to 16:40. One person is now 15 minutes short. A second caregiver can take swim club. This is a controlled regression experiment with fictional notices.

## How to read the traces

Three policies run the same three snapshots, with one conversation per policy. A scripted user request describes each change. Structured input applies it. The model extracts the time from the club notice. The host owns the tool order and travel checks.

| Policy | Calls by turn | Input + output tokens | Sum of root spans | Correct turns |
|---|---|---|---:|---:|
| By activity ID, deliberately faulty | 2 / 0 / 0 | 181 + 12 | 2.455 s | 1/3 |
| Read everything | 2 / 2 / 2 | 559 + 36 | 4.112 s | 3/3 |
| By notice content | 2 / 1 / 0 | 278 + 18 | 2.445 s | 3/3 |

These are single sequential runs with a warm local server. The elapsed values sum the three root durations, so they differ from the rounded timespan in the Conversations list. The local model has no per-token provider charge. No estimate for this model appeared in Sentry. Power and hardware costs were not measured.

![Conversations for the three policies, all with zero errors](../docs/evidence/conversations.jpg)

### Inspect the missing call first

The deliberately faulty control uses a stable activity ID as its entire cache key. Turn two shows an updated evidence fingerprint but returns the old 16:00. The fingerprint here is a short display label. The control ignores it. The production cache compares the full digest.

![Sentry shows a stale cache hit returning 16:00](../docs/evidence/cache.jpg)

The source guard sees the explicit negation in the corrected note and rejects the old value. That prevents a wrong time from being approved. The side effect is an unresolved pickup with no computable route conflict. The host marks `pickup.correct=false` even though the tool returned successfully.

![The ID-only correction has an unresolved jazz time and no travel conflict](../docs/evidence/missed.jpg)

### Cache readings and recompute the trip

The actual key depends on the model prompts, allowed choices, Harness revision, model alias, sampling settings, seed and token cap. The caregiver is deliberately outside it. The correction adds exactly one local model call. The next handoff reuses both readings. The planning skill still runs.

![The corrected notice is the input to turn two](../docs/evidence/waterfall.jpg)
![Spark outputs 16:40 in 368.20 ms using 97 input and 6 output tokens](../docs/evidence/model.jpg)
![The second turn now has one conflict and a 15-minute shortfall](../docs/evidence/resolved.jpg)
![The third turn has two caregivers and no model call](../docs/evidence/handoff.jpg)

## Instrumentation

[The experiment](experiment.mjs) wraps the real [runner](../engine.mjs) with manual spans following [Sentry's Node instrumentation guide](https://docs.sentry.io/platforms/javascript/guides/node/agent-tracing/manual-instrumentation/). The Node SDK version is 11.29.0. The synthetic traces use 100% sampling. Default integrations and automatic personal information collection are disabled.

- Each `gen_ai.invoke_agent` span represents a turn. A conversation ID links three related turns. The stage, policy, expected-result check and measured shortfall are attributes.
- Each `gen_ai.execute_tool` represents `select_notice`, `check_cache` or `review_pickups`. The review span covers the structured skill invocation and reading the plan. File checks finish within the parent.
- `gen_ai.chat` covers the actual local gateway request. Input and output token counts come from llama.cpp. The cost dashboard shows no price data.
- The run produced 9 agent spans, 11 model spans and 39 tool spans. All nine batch submissions returned HTTP 200. The explorer is built from a local copy of those SDK spans, reduced to the relevant attributes. Screenshots are from Sentry Conversations and its Timeline.

## Repeat without sending data

Prepare the [model and environment](../RUN.md) first. Run from the project root with a fresh output path.

```sh
npm ci --prefix tracing --ignore-scripts
node tracing/experiment.mjs runs/experiment
```

This defaults to a local transport. It writes a report and intermediate files under `runs/experiment`. The experiment accepts only the bundled week with its original digest and never accepts your own club messages. It intentionally includes the broken cache as a control. That policy is unavailable in the editor.

To send that synthetic experiment to **your own** Sentry project, supply your project's public ingestion DSN in `AFTERCLASS_DEMO_DSN` in the process environment, then use the explicit send flag. This exports fictional inputs, replies, tool arguments, results, token counts and timings. It uses the receiving project's quota. Never paste a private API token or account password. Leave this step out for a local-only run.

```sh
node tracing/experiment.mjs runs/sent --send
node tracing/publish.mjs runs/sent/report.json runs/trace-view
```

Open Explore → Agents → Conversations and choose Timeline. Inspect the second agent span, the jazz cache result and any chat span. The static viewer expects the bundled scenario, the original policy order, and screenshots in a sibling `evidence` folder. Its captions refer to the recorded run. For a different run use the new report and corresponding screenshots. Recheck data and remove private information before sharing.
