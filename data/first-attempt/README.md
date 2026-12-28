# Historical failure · do not use as a schedule

The first local run used two long English prompts and a constrained JSON choice. The second presented the options in reverse order. The model, quantization, device, same week, 32-token cap and Harness revision were held fixed. The early review policy treated agreement on cancellation as sufficient.

The swim note says “Pool exit at 16:50 as usual. Please check the lost and found.” The model selected `off` twice. See [both raw replies](votes.json), [the unreviewed CSV](review.csv) and [the original receipt](proof.json). Jazz split between 16:40 and `off`. The failure is visible even though the files passed their structural checks.

The implementation changed both the prompting and the review policy. It now asks for a short time or status and checks cancellation language separately. It can abstain. This comparison cannot isolate the contribution of either change.

The files here are retained to document the early outcome. They have their own executor digest. The [current result](../week/) includes the original swim pickup and the correct Monday conflict. Run `python3 tests/evaluate.py data/first-attempt data/week` to compare the two saved ledgers. Only the final guarded decisions in the historical run are comparable. The early prompt and skill differed from the current ones.
