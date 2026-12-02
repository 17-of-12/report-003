# Provenance

What happened, in the order it happened, and what can be checked. The commit and receipt
references are the record; anything not traceable to one is recollection and is labelled
as such at the bottom.

## Sequence

1. **Corpus census.** Counted the subagent session corpus and its model mix. Established
   that the long *main* sessions were driven by remote models (deepseek-v4-pro,
   deepseek-flash), while the local 27B's footprint is the subagent population: 1,863 of
   2,444 runs local, 76.2%.
2. **Compaction event extraction and the reacquisition metric.** A target is a file path
   read or searched; overlap across a boundary is compared with a same-run pre-window and
   with placebo positions. First pass: 1,344 events.
3. **Six method checks** (selection, file-set size, mutation cleaning, project dependence,
   placebo boundaries, event accounting). The conditioned estimate (+0.104 at first pass)
   is the one that moved the finding from "opportunity" to "effect".
4. **Friction null.** Brief features and realized friction do not co-vary with the effect,
   and cannot: error-rate quartiles are 1.7 / 3.2 / 5.2% and repeated failed commands are
   zero at the median. Recorded as untestable here, not as a negative result.
5. **Compaction-count split.** Effect absent in single-compaction runs (-0.022, n=69),
   present at three or more (0.123, n=241). This characterised the population in which
   the effect is observed; selection bias still limits any reading outside it.
   Checked against run length on the pinned corpus: restricting the multi-compaction runs
   to the turn range spanned by the single-compaction runs (58-202 turns, n=104) gives
   +0.134 against the unrestricted +0.123. Restricting to overlapping run lengths did not
   eliminate the observed gap. Residual confounding by run length and by task complexity
   remains possible: restricting a range is not the same as balancing the distributions
   inside it, and task complexity is not controlled at all.
6. **Repository separation.** The study moved out of `project-01` after it was pointed
   out that a service repository is the wrong home for research data.
7. **Publication under project-22.** `gate.json`, `data/`, `paper/main.tex`; every
   number derived from `receipts/aggregates.json`, which is pinned by sha256.
8. **H1 and H2 run once**, as registered. Retractions of two script bugs before the
   results left the script (see below).
9. **Corpus pinned to `MANIFEST.tsv`**, and H1 recomputed with the decile matching the
   registration actually names.

Commits: `a68019c` corpus and checks, `7318f6f` pre-registration, `9e0750b` count
dependence and friction null, `228b080` repo separation, `b4a58d9` publication,
`0ca1db6` H1/H2, `620abbe` pinning and stratification, `c73abfc` handoff,
`37c35b4` and `c2e9afb` the scrub. The history in this repository was rewritten once
before first publication to remove internal paths, so the hashes above are the only
ones that ever left this host; earlier hashes quoted in conversation are dead.

Receipts of record: `receipts/aggregates.json` (sha256 `18fdedac…`),
`receipts/h1h2.json` (sha256 `2619775b…`).

## One defect in the scrub itself

The pre-publication scrub replaced project basenames wherever they appeared, which also
rewrote the English word "user": `os.path.expanduser` became `os.path.expandproject-53`
and a paper sentence lost its noun. Two published commits carry that. The rule is now
full paths plus an explicit name list, the working tree is repaired, and re-running
`aggregate.py` on the repaired scripts reproduces the receipt byte for byte
(`18fdedac…`), which is what proves the repair did not change a number.

## Statements retracted in this work, and what replaced them

| retracted | replacement | why |
|---|---|---|
| 50,954 assistant turns on the local 27B in one session | 4,991 assistant messages, 3,484 deepseek-v4-pro, 1,507 deepseek-flash, **zero** local | the turn count came from 652 tool-result records embedding the model id as text |
| 1,344 usable events | 1,198 | eligibility now requires a complete twenty-turn post-window |
| ~1,590 compaction events | 2,125 | the old figure halved the record count; one record per event |
| across-boundary reacquisition 0.2575 | 0.265 | pooling consolidated into one script, then corpus pinned |
| H1 difference -2.081 | -1.931 pooled, -2.180 decile-stratified | placebo denominators took the real window's call count; H1 was pooled when the registration names decile matching |
| "the default provider is the session model" | sessions ran on whatever the `model_change` records say | inferred from a config default instead of reading the sessions |

Two of these were script bugs that produced plausible numbers. They are listed because a
provenance record that only shows the surviving figures is a press release.

## Related discussions not included in the empirical study

Two kinds of provenance are being kept apart here. **Empirical provenance** is what this
repository can show: commits, receipts with sha256, measurements bound to both. **Intellectual
provenance** is what was discussed, which is recollected rather than recorded, and which no
number here rests on.

The items below are reported by the coordinating conversation as having been discussed there.
That claim cannot be checked from this repository, and this session saw only excerpts of that
conversation, so it is recorded as reported and not adopted as fact:

| activity | reported in the coordinating conversation | in this study |
|---|---|---|
| Qwen Flash-Next versus Inkling 2 Mini comparison | yes, reported | no |
| literature review of context compaction | yes, reported | no |
| clean-room VM experiment | proposed, reported | never conducted |
| analysis of a 1,953-turn REPORT-002 trajectory | yes, reported | not incorporated |
| progress retention versus knowledge retention | hypothesis, reported | not formally measured |
| corpus-wide reacquisition analysis | discussed and reviewed | conducted |
| pre-registered H1 and H2 | methodology discussed | conducted |

None of the reported discussions produced a number in this repository, and none is cited as
evidence for one. If intellectual provenance matters to a reader, the honest form is an export
of that conversation labelled as historical material, next to this file, not a summary of it.

## The one hypothesis this study does not test

That reducing environmental friction makes an agent's history more suitable for
task-preserving compaction. The current corpus cannot test it: realized friction barely
varies across runs. Characterising the boundary and explaining what makes a history
compaction-friendly are separate questions, and only the first has data behind it here.
