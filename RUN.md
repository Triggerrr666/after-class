# Run After Class locally

## Inspect first, with no model download

Download the project or clone it. The pages in `docs` are static. The easiest starting points are [the single-file review](https://triggerrr666.github.io/after-class/), [the local screen recording](https://triggerrr666.github.io/after-class/demo/) and [the trace comparison](https://triggerrr666.github.io/after-class/traces/). To inspect the saved evidence from the repository root, run `node tests/verify.mjs` with Node 24. It checks input and output digests, the local skill source, proposed decisions, the embedded plan and nine trace summaries. It makes no network calls.

## Tested configuration

- Apple M1, 8 GB unified memory, macOS 27.3 arm64. Node 24.24.0, Python 3.13.0 and [llama.cpp b13741](https://github.com/ggml-org/llama.cpp/releases/tag/b13741).
- [SparkACEHarness at c0a82c0](https://github.com/XHToken/spark-ace-harness/tree/c0a82c0daec68be692b8feb52cf0c1d5a4240a30). After Class is a small Node host that imports core modules from that checkout. The full workbench is unnecessary for this path.
- Official [XHToken/Spark-X2.6-1.7B-GGUF at 547ea7e](https://huggingface.co/XHToken/Spark-X2.6-1.7B-GGUF/tree/547ea7e236a6021ff027eab8e393f1bc38b6de81), `Spark-X2.6-1.7B-Q4_K_M.gguf`. The demonstration used the first download from Hugging Face after a cache check and owner approval. Subsequent runs reused the same file on external storage.

The server runs on loopback in offline mode. The review page uses no network after it has loaded. The optional Sentry experiment is a separate, explicit network path. No claim is made about a machine-wide network disconnection.

## 1. Set up a clean directory

Start with Node 24, Git, npm, Python 3.13 and `llama-server` from the release above available on your PATH. The following macOS commands assume you are in a new workspace. For Linux, a CPU-only build may need a different GPU-layer count. Different runtimes and devices can change results.

```sh
git clone https://github.com/Triggerrr666/after-class.git
git clone https://github.com/XHToken/spark-ace-harness.git harness
git -C harness checkout --detach c0a82c0daec68be692b8feb52cf0c1d5a4240a30
npm install --prefix . --ignore-scripts --no-fund --no-audit fflate@0.8.3
python3.13 -m venv .venv
.venv/bin/python -m pip install jsonschema==4.26.0
export SPARK_HARNESS="$PWD/harness"
export AC_PYTHON="$PWD/.venv/bin/python"
export AC_PORT=18293
cd after-class
```

The Harness delivery checker resolves `fflate` from the parent of its checkout. The skill runs with the named Python interpreter. The script checks the Harness commit at launch. An independent environment using just these dependencies reproduced the recorded week CSV and schedule byte for byte on the test machine.

## 2. Reuse the official model or download once

Check your existing cache, available disk space and device first. **The weight file is 1,768,720,512 bytes, about 1.77 GB.** Get the device owner's approval before a first download. If the file is already present, point `MODEL` to the cached copy. Otherwise [download the pinned file](https://huggingface.co/XHToken/Spark-X2.6-1.7B-GGUF/resolve/547ea7e236a6021ff027eab8e393f1bc38b6de81/Spark-X2.6-1.7B-Q4_K_M.gguf) to a directory of your choice. The project never downloads model weights automatically.

In another terminal, replace the model path and check the digest before starting the server. Keep it private on loopback and close the process after use.

```sh
MODEL="/path/to/Spark-X2.6-1.7B-Q4_K_M.gguf"
printf '%s  %s\n' '7abd9859c10924be3c583945456fa9b25d0569484876105a7b7376f7938fffb7' "$MODEL" | shasum -a 256 -c - &&
llama-server --offline --host 127.0.0.1 --port 18293 \
  -m "$MODEL" --alias Spark-X2.6-1.7B-Q4_K_M \
  --no-webui --no-slots --jinja --reasoning off --no-context-shift \
  -c 2048 -np 1 -t 4 -ngl 99 --no-warmup
```

The [Harness gateway](https://github.com/XHToken/spark-ace-harness/blob/c0a82c0daec68be692b8feb52cf0c1d5a4240a30/packages/core/src/model/edge-model-gateway.js#L162-L183) adds temperature 0, top-p 1, top-k 1 and presence penalty 0 to the outgoing request. Each call uses seed 42, at most 32 completion tokens and thinking disabled. Inspect the [eight outgoing requests](data/recording/repeat/requests.json) in a separate run of the fictional five-club example. These show the settings requested from the local server. Check the digest of the weights separately from the runtime alias.

## 3. Process notices

Start the editor from the `after-class` directory in the first terminal.

```sh
node local.mjs
```

Open [the local editor](http://127.0.0.1:18295/). Check the Monday plan, choose **Use the club’s correction** and check again. Change swim club to Jo and run one more time. On the recorded example the sequence is two model calls, one, then zero. The review skill runs every time. **Read all again** forces fresh readings. Switch to **Full week** for the twelve activities. Choose **Review pickups** for the offline review.

**Open JSON** loads a week in the format of [examples/week.json](examples/week.json). **Save input JSON** saves the edited snapshot. Runs and embedded HTML contain messages and are kept in new directories under `runs/`. Anyone who receives a file may read its contents. Use fictional data for a public demo. Keep this single-user editor on a trusted device and stop it with Ctrl+C. Browser edits and approvals in the generated review do not survive a reload.

| Field | Meaning |
|---|---|
| `weekOf` | A Monday in YYYY-MM-DD format. |
| `adults` and `places` | Ordered unique labels. Use pseudonyms. |
| `minutes[from][to]` | Directional, positive integer travel and pickup buffers. Include a same-site allowance on the diagonal. |
| `activities` | Up to 64 scheduled activities. Give each a stable lowercase ID, name, zero-based weekday, place index, adult index and usual HH:mm pickup. |
| `notes` | Up to 16 ordered pairs like `["club","Pickup at 16:40."]`. Only the final `club` message is authoritative. A `group` message is context for a person. An empty editor field removes club notes from that snapshot. |

One time zone and one pickup per activity are assumed. A message does not change the date, location, club or responsible person. The uncertainty rules catch some changes and proposals, but they are incomplete. Check the original notice and the actual route. The CSV is the original unreviewed proposal. The calendar is a separate local snapshot of approved times with floating local timestamps and five-minute markers. Use a new calendar to avoid duplicates.

## 4. Reproduce the three example sets

Choose unused output paths. A run never overwrites an existing directory.

```sh
shasum -a 256 -c tests/fixtures.sha256
node run.mjs examples/week.json runs/week
node build.mjs runs/week
node run.mjs examples/challenge.json runs/pairs
"$AC_PYTHON" tests/evaluate.py runs/week runs/pairs
shasum -a 256 -c tests/boundaries.sha256
node run.mjs examples/boundaries.json runs/windows
node build.mjs runs/windows
"$AC_PYTHON" tests/boundaries.py data/boundary-before runs/windows
"$AC_PYTHON" tests/guard-replay.py data/boundary-before
```

Open `runs/week/index.html`. The [saved reference](data/week/) includes the input, individual completions, check receipt, CSV and plan. The [scores](data/scores.json) include each mismatch before and after the review skill. Each published elapsed time starts after input validation and includes the local model round trips, the short pause after each call and the skill and delivery work. It excludes model loading, HTML assembly and manual review.

To reuse unchanged readings in a single process, pass multiple input/output pairs, e.g. `node run.mjs first.json runs/one amended.json runs/two`. Only the latest valid readings for each ID are retained in memory. A change to an underlying prompt, permitted output choices or configured model settings invalidates the entry. The project does not fingerprint a running server's weights on every request. Restart the editor if changing the model or server.

## 5. Notice comparison

The saved [three-round review](data/notice/) can be checked with only Python 3.11+ and Node 24. The first two commands use local files. Run the next two to rebuild the pages. The last command checks keyboard use, both languages, draft questions and the downloaded calendar.

```sh
node tests/verify.mjs
python3 -B tests/notices.py
node build.mjs data/notice/check docs/notices/week.html
python3 -B tests/notices.py --build
"$AC_PYTHON" tests/notices_browser.py runs/notice-screens chromium
```

For a fresh run using the server above, use an unused directory. Compare all rows with [the locked key](data/notice/check/key.json). Hardware and inference implementations can change output.

```sh
node run.mjs data/notice/check/input.json runs/new-check
node build.mjs runs/new-check
node --input-type=module -e 'import fs from "node:fs"; const read=p=>JSON.parse(fs.readFileSync(p));const k=read("data/notice/check/key.json");const r=read("runs/new-check/week.json").rows;console.log(r.filter(x=>x.decision===k[x.id].expected).length,"of",r.length,r.filter(x=>x.decision!==k[x.id].expected).map(x=>x.id))'
```

## 6. Check the reply and the larger study

[Watch the short run](https://triggerrr666.github.io/after-class/scope/reply.html#en) or [open the five-activity exercise](https://triggerrr666.github.io/after-class/scope/week.html#en/stage/reply). The text in the yellow box is a fictional reply to type yourself. The exercise deliberately starts with a blank field. A private page does not include that hint. Use **Record a reply from the club** only for the same day and meeting point, after a direct confirmation. A change of place or day needs an updated schedule and travel allowances. Recording a reply clears affected approvals. The original readings, evidence and CSV remain unchanged. Refreshing a page clears local edits.

These commands verify the [published runs and protocol](data/scope/) without any dependencies beyond Node and Python. They include original first trials and replays of the old and new reviewers on the same local outputs. `comparisons.py` reports additional comparisons made after the main study. `movie.py` verifies [the recording run](data/recording/) separately.

```sh
node tests/scope_runs.mjs
node tests/gateway.mjs
python3 -B tests/scope.py
python3 -B tests/comparisons.py --rows
python3 -B tests/movie.py
```

For a fresh comparison on the two final batches, start the model with the pinned settings above and use two unused directories. Each command starts a separate process, so no readings carry over. Scores and elapsed times may differ from the saved runs. This is a reproduction on public data, which can no longer be treated as unseen.

```sh
node run.mjs data/scope/m/input.json runs/set-m
node run.mjs data/scope/n/input.json runs/set-n
python3 -B tests/comparisons.py --runs runs/set-m runs/set-n --rows
```

To inspect an actual request, start the model as above and run `node tests/gateway.mjs --live runs/demo-repeat` with a new directory. This optional check runs only the five fictional activities. A temporary listener on loopback compares each outgoing request with the expected prompt and settings before passing the unchanged body to the local model. It writes the [request bodies and run files](data/recording/repeat/) together and prints which activities returned different raw readings from the demo. The regular app has no such listener. It never saves request headers.

To rebuild the new pages from the saved results, run the following in a working copy. This overwrites generated HTML and caption files.

```sh
node build.mjs data/scope/demo docs/scope/week.html
python3 -B tests/scope.py --build
python3 -B tests/movie.py --build
```

## 7. Targeted checks

```sh
node --test tests/gates.mjs
"$AC_PYTHON" -B -m unittest discover -s tests
"$AC_PYTHON" -m pip install playwright==1.66.1 icalendar==7.3.3
"$AC_PYTHON" tests/browser.py runs/week runs/screens
"$AC_PYTHON" tests/window.py runs/windows/index.html runs/screens
"$AC_PYTHON" tests/site.py runs/site-check
"$AC_PYTHON" -B tests/handoff_browser.py chromium
"$AC_PYTHON" -B tests/scope_browser.py chromium
"$AC_PYTHON" -B tests/reply_browser.py chromium
```

The browser checks use local Chrome on macOS. Elsewhere set `AC_BROWSER` to the executable path or install the corresponding Playwright Chromium. The first checks six viewport widths, revocation after reassignment, deferred questions, offline operation, export gating and a calendar readback with a separate parser. The second checks both time pickers, export revocation, independent readback and a venue change. The third serves the static files on loopback, including media byte ranges, and tests both videos and all nine trace views. The last three check handoffs, all saved decision rows and recording a direct reply. They also accept `webkit` as a second argument after installing the matching Playwright engine.

To record the short walkthrough again, install the Playwright recording dependency below, start a fresh local editor with the model running, then run `"$AC_PYTHON" -B tests/reply_movie.py runs/new-recording`. The capture stops on a different call count, plan or pair of Theatre readings. This protects the scripted walkthrough from displaying an unrelated result. Use `node run.mjs data/scope/demo/input.json runs/new-demo` for an unrestricted reproduction. The resulting WebM and captions retain the timing of that particular recording.

To repeat the screen recording, run `"$AC_PYTHON" -m playwright install ffmpeg` once, start the editor, then run `"$AC_PYTHON" tests/walkthrough.py runs/movie`. It saves a WebM, caption timing, selected frames, a downloaded calendar and a readback. The published MP4 uses H.264 with English and Chinese WebVTT tracks. The local demonstration and Sentry comparison are independent live runs.

See [the trace experiment](tracing/README.md) for the optional SDK path and its data boundaries.
