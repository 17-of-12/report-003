# Working-state reacquisition after context compaction

An observational study of what autonomous local coding agents do immediately after a
context-compaction boundary, plus the paper that reports it.

The publication is gated by [research-gate](https://github.com/17-of-12/research-gate):
`gate.json` at the repository root, registries under `data/`, the manuscript in
`paper/main.tex`. Every printed result is a registered measurement derived from a receipt
under `receipts/`, and every receipt is pinned by sha256 in `data/receipts.json`. No result
is hand-typed: `scripts/build_registries.py` generates the measurement registry from the
receipts, so a value cannot drift from its provenance without the measurements layer
failing.

## The series

<!-- series:begin -->
| Work | Where |
|---|---|
| REPORT-001 — environmental knowledge accumulation during a long unattended run | [REPORT-001](https://github.com/17-of-12/report-001) |
| REPORT-002 — verified operational memory, measured against a control | [REPORT-002](https://github.com/17-of-12/report-002) |
| REPORT-003 — an observational study of autonomous local coding agents | this report (revision 2) |
| NR-001 — a pre-registered negative result on conditional-memory transplants into frozen language models | [NR-001](https://github.com/17-of-12/report-nr-001) |
<!-- series:end -->

## What was measured

The corpus is every subagent session transcript on this host from a four-month period,
frozen by sha256 in `MANIFEST.tsv`. Each run is a single-brief autonomous trajectory: one
user message, then assistant turns and tool calls until the run ends.

A *target* is a file path the agent read, or a search it issued: a `grep`, `find` or `rg`
call contributes its pattern rather than its searched path. This is a deliberately
restricted observable, and shell commands that read files are not counted, so the metric
undercounts rather than overcounts access.

Windows are 20 turns. The measured quantity is the overlap between the target set of the
window before a boundary and the target set of the window after it, as a fraction of the
latter. Files the agent edited inside the pre-window are removed from the post-window set.
Comparisons are made at compaction boundaries, at the same position one window earlier in
the same run, at placebo positions at least 60 turns from any compaction, and in runs that
never compacted.

## Results

| window | already-read fraction |
|---|---|
| across a compaction boundary | 0.265 |
| matched pre-window, same runs | 0.168 |
| placebo positions, same runs | 0.121 |
| runs that never compacted | 0.117 |

Conditioned on the size of the pre-window working set, observed overlap is 0.135 above what
the same working set predicts from a reference curve of 1991 non-boundary windows. A
run-level cluster bootstrap over 409 runs puts the across-minus-pre difference at 0.093,
interval 0.071 to 0.113.

The effect is not uniform: runs that compact exactly once show -0.022 mean within-run
difference (69 runs), while runs that compact three or more times show 0.123 (241 runs).

Of 2125 compaction events in the corpus, 1198 are usable. The rest are excluded because
fewer than 20 turns remain in the run (460), or because the following 20 turns contain no
read or search at all (467). The second group is the main blind spot: an agent that resumes
by editing and testing leaves this metric nothing to observe.

## Registered tests

Two tests were fixed before their results existed (`PRE-REGISTRATION.md`, and the rules in
`data/protocol.json`). The registered comparison — boundaries against placebo positions
matched within run and within maturity decile — is not estimable on this corpus: 2 of 712
runs supply both arms inside one decile. The comparisons below are exploratory and labelled
so.

H1 predicted that edits made without a fresh read would rise after a boundary. They fall:
-2.164 across all runs with a 95% interval of -4.684 to -0.480, and -2.175 across the 74
runs holding both arms with an interval of -4.570 to -0.085. That is the opposite direction
to the prediction, and it is consistent with the reacquisition result rather than in
tension with it. What H1 measures is narrow: edits per hundred tool calls that were not
preceded by a read of any tracked target. It is not the probability that a read happens
before an edit, and it does not show that the agent reads *the right thing*. The reading
that fits both results is a working-state reconstruction after the boundary — the agent
re-reads and, in the window studied, makes slightly fewer unreacquired edits. That reading
is an interpretation, not a measurement.

H2 measured post-edit correction activity. In the 74-run population edit errors differ by
0.163 with an interval of -0.368 to 0.772, and failed verification by -0.158 with an
interval of -0.752 to 0.256. No post-edit measure differs from its placebo counterpart by
more than the interval allows. That is not evidence of equivalence: the pooled edit-error
comparison over all runs remains positive with an interval excluding zero, so the choice of
population matters.

Both metrics normalise by tool calls in their own window. H2's verification detector matches
a command on a substring, so roughly half of all tool calls qualify; the registration fixed
that match and it was not tightened after seeing results.

## Three revisions, two reviews

Revision 1 of the analysis counted a verification command once per edit and could exceed its
denominator. Revision 2 fixed that but divided a 40-turn numerator by a 20-turn denominator,
and called a pooled comparison matched. Revision 3 fixes both and reports the registered
estimator as infeasible rather than substituting for it silently.

`REVIEW-RESPONSE.md` records both rounds finding by finding; `data/corrections.json`
withdraws each affected figure; the revision 1 and revision 2 receipts remain in
`receipts/` and are not regenerated. `PROVENANCE.md` records what was retracted and what
never happened here.

## What this does not show

Re-reading a file is not evidence of lost content: it is equally consistent with deliberate
navigation, which would be a favourable outcome. Nothing here measures correctness,
completion, or task quality. The friction analysis is not reported as a null result,
because the corpus has almost no variance in realized friction to test.

## Layout

`MANIFEST.tsv` frozen corpus hashes. `receipts/` the aggregate receipts. `csv/` per-event
and per-run tables. `scripts/` extraction, aggregation, registry generation and the tests.
`data/` the gate registries. `paper/` the manuscript. `tmp/` scratch, ignored by git.

## Reproduce

Two different things are reproducible here, and the distinction matters.

**1. From the published receipts — possible for anyone.** Every number in the manuscript is
bound to a receipt in `receipts/`, and the registry is generated from those receipts, so the
levels of the publication can be rebuilt and checked without the corpus:

```
python3 scripts/build_registries.py     # data/measurements.json from receipts/
python3 -m pytest tests/ -q             # 18 tests, 8 of them end to end
python3 -c "from research_gate.cli import main; import sys; \
  sys.argv=['research-gate','check','.']; main()"
```

**2. From the raw corpus — not possible outside the machine that holds it.** The session
transcripts are private and are not in this repository. `MANIFEST.tsv` pins all 2,452 of them
by sha256 so the corpus can be identified and drift detected, but regenerating the receipts
requires files that are not published. The analysis scripts are here for inspection; running
them over a foreign corpus would answer a different question.

**Receipts are written, not overwritten.** `scripts/receipts_io.py` sends a rerun to a
numbered sibling (`receipts/h1h2-rev3.rerun-1.json`) rather than replacing the committed
receipt, because the correction history only means something if revision 1's numbers can
still be read after revision 3 exists. Pass `--overwrite` when you mean to replace one.
