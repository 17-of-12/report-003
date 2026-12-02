# Handoff

State of the study as of 2026-12-02. Read this before running anything, then read
`README.md` for the method and `paper/main.tex` for what is actually claimed.

## Where the work lives

- Repository: `~/projects/report-003`, published at
  https://github.com/17-of-12/report-003 (public since 2026-12-02).
- The history was rewritten before the first push to remove internal paths, project and
  host names. Hashes quoted in earlier conversations are dead; `PROVENANCE.md` lists the
  hashes that exist.
- Corpus it reads: `~/.pi/agent/sessions/subagents/*.jsonl`, frozen by
  `MANIFEST.tsv`. Do not read the corpus directly; use `scripts/rediscovery.pinned_files()`
  so the set matches the manifest and drifted files are reported rather than included.
- Gate: `~/projects/project-22` (a separate checkout of
  github.com/17-of-12/project-22). There is no `project-22` binary on PATH; invoke
  it as a module (below).

## What is finished

- Corpus census, compaction-event extraction, the reacquisition metric and its controls.
- The six method checks (selection, file-set size, mutation cleaning, project dependence,
  placebo boundaries, event accounting).
- H1 and H2, both pre-registered in `PRE-REGISTRATION.md` and run three times: revision 1,
  revision 2 (after the first review) and revision 3 (after the second). All three receipts
  are kept; only revision 3's numbers are current.
- `report-003` publication: `gate.json`, `data/`, `paper/main.tex`, `README.md` as a
  second rendering.
- Gate result: **210/265 verified, 0 blocking defects, 54 review_required** (exploratory
  markers and the protocol amendment), 1 unbound readme prose check.
  The 30 review_required items are the exploratory markers on the reacquisition numbers.
  That is the correct report, not a defect: those numbers post-date the pre-registration.

## What is not finished

1. **Outcome records.** No verified-completion data. Everything measured here is process.
   The run records live on whichever host actually runs project-01 (`/var/lib/project-01`
   does not exist on this host). Joining runs to sessions is the highest-value next step.
2. **Project replication.** 73% of the eligible mass is one project (`project-01`).
   Leave-one-project-out moves the effect from +0.093 to +0.067; it does not die, but one
   project is not a population.
3. **The no-read population.** 467 events are dropped because the agent read nothing in
   the following twenty turns. H1 covers edits in that population indirectly; a per-event
   first-action classification would describe it directly and has not been built.

## Rules that must not be broken

- **Stopping rule.** H1 and H2 are reported once, with the metric definitions in
  `PRE-REGISTRATION.md`. Do not retune them. A better definition is a new revision with a
  new registration, and `data/protocol.json` has fields for an amendment
  (`amended`, `amendment`, `amended_before_measurement`) that the gate will report.
- **H2's verification match is a substring match** and therefore broad: about 53% of tool
  calls qualify. It is known, disclosed in the paper, and deliberately left alone. Do not
  "fix" it in place; that would invalidate the registration.
- **Numbers are generated, not typed.** `scripts/build_measurements.py` writes
  `data/measurements.json` from `receipts/`. If a value is edited by hand the measurements
  layer fails, and it should.
- **Corrections go in `data/corrections.json`**, with the superseded value registered as a
  measurement first (see the `x.*` block). A withdrawal of something that is not in the
  registry is a FAILED by design.

## Reproduce and verify

```
cd ~/projects/report-003
python3 scripts/aggregate.py            # -> receipts/aggregates.json  (~20 s)
python3 scripts/h1h2.py                 # -> receipts/h1h2.json        (~10 s)
python3 scripts/build_measurements.py   # -> data/measurements.json
python3 scripts/checks.py               # the six method checks
python3 scripts/friction.py             # friction / brief-feature associations

cd ~/projects/project-22
python3 -c "from research_gate.cli import main; import sys; \
  sys.argv=['project-22','check','~/projects/report-003']; main()"
```

`aggregate.py` and `h1h2.py` rewrite receipts that `data/receipts.json` pins by sha256.
Re-running them with an unchanged corpus reproduces the same bytes; if the corpus moved
the shas change and the gate reports the mismatch, which is the intended behaviour.

## Numbers that changed during the work, and why

Recorded in `data/corrections.json` and repeated here so nobody re-derives them:

| first reported | current | cause |
|---|---|---|
| 1,344 usable events | 1,198 | eligibility now requires a complete twenty-turn post-window |
| ~1,590 events | 2,125 | the old figure halved the record count; one record per event |
| across 0.2575 | 0.265 | pooling fixed, then corpus pinned |
| H1 diff -2.081 | -1.931 (stratified -2.180) | placebo denominator bug, then decile matching per registration |

Two bugs were caught before publication and are worth remembering: the placebo side was
denominatored with the real window's call count, and verification calls were counted once
per (edit, overlapping window) pair. Both produced plausible-looking, wrong results.

## Open question for whoever picks this up

The paper currently says the boundary cost is real, transient, and scales with boundary
count, and that the registered forgetting prediction failed. If the outcome join shows
completion rates falling with boundary count, this becomes a paper about cost. If it does
not, it is a paper about mechanism, and a much smaller one. Do not decide which until the
join is done.
