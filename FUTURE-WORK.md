# Future work

Parked design, not a promise. Written 2026-12-02 when the report closed, so that the next
person does not re-derive the design, the confound or the cost.

## The question this report leaves open

REPORT-003 establishes that an agent reacquires working state after a compaction boundary.
It does not establish **what a compaction summary keeps**, and it does not establish that a
fact dropped by the summary causes a later error. The paper says so in its limitations; this
file is the design that would answer both.

## Why the obvious experiment is wrong

Two arms — one run to completion in a single context, one forced to compact — differ in
**available context**, not in summarisation. Any difference between them is context loss,
which the observational study already conflates and admits. Run that and you have a
peer-review defect on page one.

The controlled version holds context loss constant and varies only whether what is lost is
summarised. That is a different, subtler question.

## Three-arm retention design

Task: a synthetic coding task whose correct completion depends on K = 12 non-obvious facts
planted early in the session (config flags, magic constants, an ordering constraint). The
final answer is checkable mechanically, so scoring needs no model judgement.

| arm | context budget | what happens at the boundary |
|---|---|---|
| A ceiling | large enough never to compact | nothing |
| B summarising compaction | forced at a fixed token budget | transcript summarised |
| C summarising compaction + pinned facts | same budget as B | summary plus an explicit pinned-facts block, or a retrieval tool that the agent can call |

Arm C is the intervention: if forgetting is the mechanism, C should recover most of the gap
between A and B, and that is a testable prediction rather than a post-hoc explanation.

Per run, three outcomes:

1. **summary fidelity** — how many of the 12 facts survive in the summary text (mechanical,
   no model judgement);
2. **task outcome** — how many the final answer applies correctly;
3. **behaviour** — re-reads of the source file, comparable with this report's reacquisition
   measure.

Outcome 1 is the contribution. Outcomes 2 and 3 are where the causal claim would live.

## Power

Fact counts are continuous, which is why this design beats a binary success study.
With SD ≈ 3 facts and n = 40 per arm, the detectable difference at 80% power is roughly
1.9 facts. A binary task-success study at n = 40 detects about 30 percentage points and
would need several hundred runs per arm for a subtle effect.

Minimum useful: n = 40 per arm, 120 runs. A 20-turn run on the 27B model takes 2–5 minutes,
four slots available, so 120 runs is roughly 3–5 hours of wall clock once the harness works.

## Container or VM

**Container first.** What the science needs per run is a fresh home directory and an
identical starting state. `podman run --rm -v fresh:/root` gives that in about a second and
needs no infrastructure. The VM buys the claim "identical VM snapshot" and OS-level
isolation, not better control of the variable.

Blockers if the VM route is taken later:

- XCP-ng at `192.168.4.11` is up but refuses key auth for this account; the credential
  fields in the XCP-ng skill are literal `CREDENTIAL_REDACTED` placeholders, so the VM route
  starts with a credential being supplied.
- `xe vm-copy` from a snapshot produces a *template*; `xe template-param-set is-a-template=false`
  is required before `vm-start` works. Documented in the skill, easy to lose an hour to.

## The zero-compute subset

Worth doing first, and it needs no agent runs at all. Every compaction record in the corpus
carries its `summary` text inside the transcript that produced it, so summary fidelity
(outcome 1 above) is measurable retrospectively over the existing 2,125 boundaries:

- identifiers, paths and decisions present in the twenty turns before a boundary;
- which of them appear in the summary text;
- which of them the agent re-reads or re-derives afterwards.

A 60-file sample showed summaries of 7.5–10.7k characters mentioning between 0 and 17 file
paths, so the data supports the measurement. It would establish the rate at which summaries
drop working state — the quantity any intervention has to condition on — for an afternoon of
scripting and no inference. It cannot show that a dropped fact caused an error; only an
intervention can.

## Cheap and high value

Send the published report to the Pi-Blackhole developer. They can read a summary and say
whether the reacquisition pattern is an artefact of how Pi constructs summaries, which is
invisible from outside the implementation. No compute. Either strengthens the interpretation
or kills it before any experiment is built.

## Not prerequisites for any of this

Joining pi-dispatch outcome records, comparing alternative compaction systems, Qwen against
Inkling, the friction hypothesis, semantic rediscovery detectors, more projects in the
corpus. Those are separate investigations. None of them should reopen REPORT-003, which is
published at tag `report-003-rev2`.
