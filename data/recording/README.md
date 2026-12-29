# A reply from the club

[Play the 56-second run](https://triggerrr666.github.io/after-class/scope/reply.html#en) · [Try the same scenario](https://triggerrr666.github.io/after-class/scope/week.html#en/stage/reply) · [Read the captions](../../docs/scope/reply-en.vtt)

The [capture script](../../tests/reply_movie.py) loads the five activities in [input.json](input.json) into a fresh local editor. This recording uses real local inference on fictional input. The yellow dot follows the scripted pointer. The input loader's first 0.8 seconds and a short trailing hold were trimmed. There is no speed change or audio.

1. Open [Theatre](input.json). The new club note cancels the parent meeting, keeps practice and promises pickup instructions later. The old note said 16:15. A group comment asks if nobody has to go.
2. [Spark's two raw readings](votes.json) are `ask` and `off`. [The executor receipt](proof.json) covers the input files, review operation, outputs and delivery checks. The five activities took eight calls, with zero reused readings and 2,971 ms elapsed on the already running model.
3. The [unreviewed CSV](review.csv) keeps `stage` on `ask`. The [plan](week.json) highlights the words “parent meeting”. Only the club can settle the pickup time. No direct reply appears in the input or model output.
4. The script enters a fictional reply by hand, Monday at 16:55, North Gate. Alex needs 25 minutes to reach the pool for 17:05. Confirmation is blocked. It moves Swim to Jo, approves each trip separately and downloads the file.
5. Python `icalendar` reads the actual download. It checks two private entries, no attendees, the names, dates, locations, times and manual-entry note. The last frame is a report built from those events. Nothing is imported or sent. The [browser regression](../../tests/reply_browser.py) also exercises cancellation, undo, changing a reviewed time and removing an earlier approval after a new conflict.

The interactive [practice page](../../docs/scope/week.html) uses [a separate run](../scope/demo/) and adds a fictional reply hint. Both executions returned the same plan and raw texts. Timings differ. Neither run is a scored example. See [the reproduction steps](../../RUN.md#6-check-the-reply-and-the-larger-study).
