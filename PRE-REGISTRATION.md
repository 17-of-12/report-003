# Pre-registration: edit-without-reacquisition and post-edit correction

Registered before any of these measurements were computed. Basis commit: the
`experiment/compaction-study` tree committed immediately before this file. The
exploratory findings this follows from are recorded in `README.md` and were derived
from the same corpus, so this is a confirmatory registration on a corpus that has
already been explored once - it does not make the corpus out-of-sample.

The five exploratory results being built on (not re-tested here): across-boundary
target reacquisition 0.2575 vs matched pre-window 0.1680; opportunity-conditioned
excess +0.1043; cluster bootstrap +0.0890, 95% CI [+0.0671, +0.1111]; placebo
boundaries 0.1214; 2,126 total events with 1,344 usable.

## H1 - edit without reacquisition

**Definition.** For a compaction event at turn i, an *edit without reacquisition* is
an `edit`/`write` tool call in turns [i, i+20) whose target path was read at least
once before i and was not read in [i-pre-read-clear, target turn) after the boundary.
Files never read before i are excluded (the agent has no prior state to lose).

**Primary comparison.** The rate of such edits per 100 tool calls in [i, i+20) at
compaction boundaries vs the same rate at placebo boundaries (turn positions in the
same runs at least 60 turns from any compaction, matched by run-maturity decile).

**Prediction if compaction loses task-critical detail.** The rate is higher after
compaction than at matched placebo boundaries.

**Prediction if it does not.** Rates are indistinguishable. A result in either
direction is reportable; there is no preferred outcome.

**Confounds to report whatever the result.** Project composition (project-01 is 73%
of eligible mass), run maturity decile, and the size of the pre-boundary working set.

## H2 - post-edit correction activity

**Definitions.** Within [i, i+40) of each boundary, count for each edit target:
(a) tests or verification commands run after the edit and their exit status,
(b) the target re-read within 20 turns of the edit,
(c) the target edited again within 20 turns,
(d) any edit tool error on that target (content-mismatch rejection).

**Primary comparison.** Per-100-tool-call rates of (a)-(d) after compaction vs at
matched placebo boundaries, same decile matching.

**Prediction if compaction impairs working state.** Higher failure-related rates
(entries of (a) that fail, plus (c) and (d)) after compaction. Higher (b) alone is
not evidence of either reading.

**Stopping rule.** Both H1 and H2 are reported once, on the full corpus, with cluster
bootstrap over runs (2,000 resamples). If a result is null it is reported as null; the
metric definitions above are not to be revised after seeing results. Any follow-on
metric discovered while computing these is labelled exploratory.

## Out of scope here

Outcome records (verified task completion) are unavailable on this host and are not
part of H1/H2. The friction-to-reacquisition association is a separate analysis,
planned before its own results as part of this same commit series.
