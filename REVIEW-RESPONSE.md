# Review response (revision 1 → revision 2)

External review of the published revision 1 raised twelve findings plus a meta-finding
about research-gate. Every one was checked against this repository's own receipts and code
before anything was changed. The results are below, with the disposition of each.

Nothing here is a rebuttal. Twelve findings were correct, two of them material (the H2
counting unit and the missing same-run matching), and one is worse than the reviewer
stated: the corrected H2 numerator reverses the failed-verification effect rather than
shrinking it.

## Verified first, by measurement

| reviewer finding | verified how | result |
|---|---|---|
| R003-01 H2 counts verification per edit, not per window | read `scripts/h1h2.py:135-145`; the `seen` set is created inside `for t, cid, p in edits(...)` | confirmed |
| R003-01 verification escapes the 40-turn window | inner loop is `range(t, t+20)`, so an edit at the window edge reaches past `i+40` | confirmed |
| R003-02 only 74 of 712 runs populate both arms | computed from `receipts/h1h2.json` per-run rows | confirmed: 74 both, 625 real-only, 3 placebo-only |
| R003-03 maturity stratum has twenty bins | `d = int(20 * i / T)` in `scripts/h1h2.py` | confirmed |
| R003-04 compaction-count analysis uses a different population | `aggregate.py` second pass truncates windows; 426 vs 409 runs | confirmed |
| R003-06 conditioned baseline mixes populations | `curve` merges 159 placebo and 1,832 non-compacted windows | confirmed |
| R003-07 manuscript says 461 excluded events | receipt says `dropped_run_end: 460` | confirmed |
| R003-09 blanket threshold claim | `csv/compaction_events.tsv`: 1,215 of 2,126 events below 143,616 | confirmed, and the claim is plainly false |
| reviewer's H1 same-run estimate | recomputed independently | confirmed: -2.434 |
| reviewer's ten-bin H1 stratification | recomputed independently | confirmed: about -2.17 |

R003-08, R003-10, R003-11 and R003-12 are documentation defects and were also confirmed:
the corpus description conflates 2,452 transcripts with local models, `HANDOFF.md` still
carried `157/190` and a dead preregistration hash, the manuscript has no related work, and
the reproduction instructions assume the private corpus.

One more measurement defect, found by the reviewer and not previously noticed: in
`scripts/rediscovery.py` a `grep`/`find`/`rg` target is the *search pattern*, not the
searched path. So the "target set" is read paths plus search strings. The paper describes
it as file access, which overstates the observable.

## What revision 2 changes

`scripts/h1h2_rev2.py`, with `receipts/h1h2-rev2.json` as its receipt. Revision 1's
receipts are untouched and still reproduce, so the published revision keeps its own
numbers.

1. **Verification numerator is per window, not per edit.** A command is counted once if it
   lands inside the boundary's 40 turns and follows at least one edit. The numerator can no
   longer exceed the denominator.
2. **Primary population is the same-run matched set** (74 runs). Pooled estimates are
   retained and labelled as such.
3. **Ten maturity deciles**, `min(9, int(10 * i / T))`, applied to both H1 and H2, with a
   run-level bootstrap of the stratified difference.

Corrected results:

| estimate | revision 1 | revision 2 (matched, stratified) |
|---|---|---|
| H1 edit without reacquisition | -1.931 pooled, -2.180 (20 bins) | **-2.175, 95% CI [-4.570, -0.085]** |
| H2 edit errors | +0.516 per 100 calls | **+0.076 matched** (pooled +0.974) |
| H2 failed verification | **+1.330**, CI [+0.458, +2.074] | **-0.170 matched** (pooled -0.025) |
| H2 re-reads after edit | +0.341 | -0.405 matched |
| H2 re-edits | -0.683 | -3.360 matched |

The H1 reversal survives every calculation the reviewer could run and the one made here;
its interval now excludes zero narrowly, on 74 runs, which is thinner than revision 1
implied. The H2 conclusions do not survive: with a numerator that cannot double-count a
command, failed verification does not rise after a boundary, and edit errors flatten under
same-run matching. Revision 1's H2 paragraph is therefore withdrawn rather than softened.

## What revision 2 has not done yet

- The manuscript still carries revision 1's numbers. It must be rewritten against
  `receipts/h1h2-rev2.json` and re-gated; the claims affected are the H2 paragraph and the
  H1 interval.
- `data/corrections.json` needs entries for the withdrawn H2 measurements and for the 461
  count.
- R003-05 (recovery wording), R003-06 (separate baseline populations), R003-08, R003-09,
  R003-10, R003-11 and R003-12 are text and registry work, not analysis work.
- The `grep`/`find`/`rg` target defect changes the definition of the primary exploratory
  metric. It is recorded here and must be handled as a definition change with its own
  correction, not as a silent fix.

## The meta-finding, accepted

research-gate reported zero blocking defects on a manuscript that quotes a number its
receipt disagrees with, and on a registered procedure that the code does not implement.
Both are outside what it checks: the rendering layer binds table cells, and manuscript
prose is unbound by design; nothing binds a pre-registration's stated procedure to the
code that runs it.

That is a scope statement, not an excuse. The reviewer's list maps onto concrete
extensions: prose coverage for manuscript numbers, population identifiers on measurements,
statistical invariants (a rate above its denominator is impossible), and a
protocol-to-implementation binding. This is the same class of gap the `hygiene` layer just
closed for disclosure: the gate verified what it was asked to and said nothing about what
it was not.

## Reproduce

```
python3 scripts/h1h2.py        # revision 1 receipt, unchanged:  2619775b…
python3 scripts/h1h2_rev2.py   # revision 2 receipt:            69ec603c…
python3 -m pytest tests/ -q    # 8 synthetic regression tests for the corrected windows
```


# Round 2: review of revision 2, and what it changed

Revision 2 was reviewed and rejected. Five findings, all reproduced here before anything
was rewritten:

| finding | verified how | result |
|---|---|---|
| R2-01 H2 divided by H1's 20-turn denominator | `collect()` unpacks `out, c2` and never uses `c2` | confirmed; 37 runs had a metric count above their recorded denominator |
| R2-02 verification before the first edit counted as post-edit | `h2_window()` scans `range(i, end)` once `edited` is true | confirmed |
| R2-03 only 2 runs carry both arms in the same decile | recomputed from `receipts/h1h2-rev2.json` | confirmed: 74 runs have both arms, 2 share a decile |
| R2-04 H2 was never stratified | `stratified()` and `boot()` are called with H1 only | confirmed, and revision 2's own summary claimed otherwise — that claim was wrong and is retracted here |
| R2-05 isError vs exit status | `dist/core/tools/bash.js`: `isError: true` iff `exitCode !== 0` | **not a defect**: the mapping is exact for bash. For edit tools it means the edit failed, which is what H2's edit_error intends |

## Why this round matters more than the last one

Revision 2 passed eight tests and produced plausible numbers with a 40-turn numerator over
a 20-turn denominator. The tests exercised the window functions; the defect lived in the
line between them. That is the same failure mode as revision 1, one layer up: a checker,
a test or a gate can only see the invariants it states.

## Revision 3

`scripts/h1h2_rev3.py`, receipt `receipts/h1h2-rev3.json`, 15 tests including seven
end-to-end ones that build synthetic sessions on disk and run them through `collect()`.
Invariant violations after aggregation: **0**.

| estimate | population | value |
|---|---|---|
| H1 reacquisition, pooled | all 712 runs | -1.931 |
| H1, decile-stratified | all 712 runs | -2.164, CI [-4.684, -0.480] |
| H1, decile-stratified | 74 same-run runs | -2.175, CI [-4.570, -0.085] |
| H2 edit errors, stratified | all runs | +0.711, CI [+0.293, +1.073] |
| H2 edit errors, stratified | 74 same-run runs | +0.163, CI [-0.368, +0.772] |
| H2 failed verification, stratified | all runs | +0.068, CI [-0.356, +0.401] |
| H2 failed verification, stratified | 74 same-run runs | -0.158, CI [-0.752, +0.256] |

**The registered estimator is not estimable on this corpus.** Same-run and same-decile
joint support is 2 runs. That is a finding about the corpus, not a licence to relax the
match: both reported populations are labelled exploratory in the receipt, and the paper
must say so.

Consequences for the claims:

- H1's direction and magnitude survive every population and every estimator tried, with
  intervals excluding zero. That is now the firmest number in the study.
- H2 is a null. Revision 1's positive failed-verification result was a counting artefact;
  revision 2's reversal was a denominator artefact; with both fixed the effect is
  indistinguishable from zero in the matched population and small in the pooled one.

## Still open

The manuscript still carries revision 1's numbers, and the corrections registry has no
entries for the retracted H2 results, the 461/460 count, or the grep/find/rg target
definition. R003-04 through R003-12 remain open as before. Manuscript revision 2 is not
started, and per the reviewer it should not start until this analysis is accepted.
