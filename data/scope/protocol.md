# Last evaluation protocol

We have used the targeted examples and rounds A through L for development, including changes after seeing errors. They are no longer validation data. Preserve each round's original result separately from a replay.

Use M and N once, after freezing the reviewer, and publish both, whatever the outcome. Each consists of 42 new fictional cases with a key written by a separate AI author. The test authors receive a task definition and no implementation, model outputs, previous cases or scores. M uses six fictional adults over one week, includes weekday mentions and allows several messages and lines. N uses one gym, one usual time and unrelated English and Chinese notices. The differing designs are deliberate. These are neither population samples nor independent human judgments.

Run the unchanged local reader through the pinned Harness with reuse disabled. Compare the previous public reviewer at `8423e45` and this revision **on the same readings**. No case removal, relabeling or retries beyond the reader's existing retry rule. Only the final time, `off` or `ask` is scored. A missing time cannot be credited for being close.

Report separately for each set and in total.

* Exact matches include correct requests for clarification.
* A wrong proposal is any other clock or `off` than the key. Include the number of each. These are proposals, all subject to manual review.
* An extra question is `ask` when a time or `off` was expected.
* Show the number of questions in the key and how often an answerable notice received a correct proposal. Also show what asking about every note would achieve.

There is no weighted score that trades an incorrect time for a number of questions. A change can improve one measure at the expense of another. Keep the reviewer's first score visible if a serious defect warrants a subsequent correction. Do not use M or N to select among alternative versions. Record the offline follow-up and calendar tests separately from inference accuracy.

Each answer key, input and plan has a SHA-256 digest. The commit containing this protocol precedes opening the two answer keys in the development workflow. The digests can detect a changed file. They do not prove the timing of a local experiment or certify the labels.
