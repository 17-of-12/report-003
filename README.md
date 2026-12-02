# Working-state reacquisition after context compaction

An observational study of what autonomous local coding agents do immediately after a
context-compaction boundary, plus the paper that reports it.

The publication is gated by [project-22](https://github.com/17-of-12/project-22):
`gate.json` at the repository root, registries under `data/`, the manuscript in
`paper/main.tex`. Every printed result is a registered measurement derived from
`receipts/aggregates.json`, and that file's sha256 is recorded in `data/receipts.json`.
Nothing in the paper is a hand-typed number: `scripts/build_measurements.py` generates
the registry from the aggregates, so a value cannot drift from its receipt without the
measurements layer failing.

## What was measured

The corpus is every subagent session transcript on this host, frozen by sha256 in
`MANIFEST.tsv`. Each run is a single-brief autonomous trajectory: one project-53 message,
then assistant turns and tool calls until the run ends. Runs are included regardless of
project, model, or outcome.

A *target* is a file path the agent read or searched. Windows are 20 turns. The
measured quantity is the overlap between the target set of the window before a boundary
and the target set of the window after it, as a fraction of the latter. Files the agent
edited inside the pre-window are removed from the post-window set.

Windows are compared at three kinds of boundary: a compaction boundary, the same
comparison one window earlier in the same run (ordinary continuity), and turn positions
at least 60 turns from any compaction (placebo). Runs that never compacted provide a
further baseline.

## Results

| window | already-read fraction |
|---|---|
| across a compaction boundary | 0.265 |
| matched pre-window, same runs | 0.168 |
| placebo positions, same runs | 0.121 |
| runs that never compacted | 0.117 |

Conditioned on the size of the pre-window working set, the observed overlap is 0.135
above what the same working set predicts. A run-level cluster bootstrap over 409 runs
puts the across-minus-pre difference at 0.093, 95% interval 0.071 to 0.113.

The effect is not uniform: runs that compact exactly once show -0.022 mean within-run
difference (69 runs), while runs that compact three or more times show 0.123 (241 runs).
The publication's second table carries that split.

Of 2126 compaction events in the corpus, 1198 are usable; the rest are excluded because
fewer than twenty turns remain in the run, or because the following twenty turns contain
no read or search at all. 928 events are excluded in total, and the second group is the
study's main blind spot: an agent that resumes by editing and testing leaves this metric
nothing to observe.

## What this does not show

Re-reading a file is not evidence of lost content. It is equally consistent with
deliberate navigation, which would be a favourable outcome. Nothing here measures
correctness, completion, or task quality. The friction analysis is not reported as a
null result because the corpus has almost no variance in realized friction to test.

Two discriminating hypotheses (edit without reacquisition, post-edit correction
activity) are registered in `PRE-REGISTRATION.md` and in `data/protocol.json`; neither
has been measured.

## Layout

`MANIFEST.tsv` frozen corpus hashes. `receipts/` the aggregate receipt the paper derives
from. `csv/` per-event and per-run tables. `scripts/` extraction, aggregation, registry
generation and the method checks. `data/` the gate registries. `paper/` the manuscript.
`tmp/` scratch, ignored by git.

The earlier exploratory notes and the six method checks are in `README-EXPLORATORY.md`,
which is not gated and is kept for the audit trail.

## Reproduce

```
python3 scripts/aggregate.py           # receipts/aggregates.json  (~20 s)
python3 scripts/build_measurements.py  # data/measurements.json from that receipt
python3 scripts/checks.py              # the six method checks
python3 scripts/friction.py            # friction and brief-feature associations
```

Verification of the publication:

```
python3 -c "from research_gate.cli import main; import sys; sys.argv=['project-22','check','.']; main()"
```
