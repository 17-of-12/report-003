# Exploratory notes and method checks (audit trail, not gated)

This is the working notes file from the exploratory phase, kept because the publication's

corrections registry refers to it. Some figures here are superseded: see data/corrections.json

for what was withdrawn and why. The publication of record is paper/main.tex.


Retrospective measurement of what pi subagent runs do at a compaction boundary, using
the on-disk session corpus in `~/.pi/agent/sessions/subagents/` (2,452 files, 2.2 GB,
2026-08-16 to 2026-12-02). No model calls, no new inference is required to reproduce
any number here; a full pass over the corpus takes about 9 seconds.

Frozen corpus: `MANIFEST.tsv` (per-file sha256, bytes, mtime; 3 files marked volatile
because they were being written when hashed).

## Metrics

A *target* is a file path read (`read`), or a search key (`grep`/`find`/`rg` path).
A *turn* is one assistant message. Windows are 20 consecutive turns.

- `across compaction` = |targets(pre-20) & targets(post-20)| / |targets(post-20)|
- `matched pre-pair` = the same quantity at the boundary (i-20) of the same run, i.e.
  ordinary continuity immediately before the compaction
- `post-pair` = the boundary at (i+20), i.e. ordinary continuity immediately after
- `placebo` = the same quantity at turn positions in the same runs that are at least
  60 turns away from any compaction
- mutation cleaning: targets mutated by the agent inside the pre-window are removed
  from the post-window set, so re-reading a file the agent just edited does not count

## Compaction threshold (settled, not assumed)

- server `max_model_len` on the local inference host: 200,000
- pi configured `contextWindow` for `Qwen3.6-27B-the local inference host`: 160,000
  (`~/.pi/agent/extensions/custom-provider.ts`, with the reason inline)
- `reserveTokens`: 16,384 (`~/.pi/agent/settings.json`)
- trigger (`dist/core/compaction/compaction.js`, `shouldCompact`):
  `contextTokens > contextWindow - reserveTokens` = **143,616**
- observed `tokensBefore` across 2,126 events: typically 143,974-150,127, range
  105,653-159,195

## Results

Headline, 1,344 events with a populated post-window:

| comparison | pairs | post targets | already read |
|---|---:|---:|---:|
| across compaction | 1,344 | 5,465 | 0.2575 |
| matched pre-pair | 992 | 3,898 | 0.1680 |
| post-pair | 925 | 3,168 | 0.1676 |
| non-compacted runs, adjacent 20s | 775 | 1,781 | 0.1291 |
| placebo boundaries | 2,143 | - | 0.1214 |

Run-level with cluster bootstrap (2,000 resamples over 426 runs): matched-pre 0.1718,
across 0.2607, difference +0.0890, 95% CI [+0.0671, +0.1111].

Conditioned on the size of the pre-window target set (baseline curve from placebo
windows), observed 0.2574 vs expected 0.1531, excess **+0.1043**. The effect is
absent at 0-2 targets (+0.00 to +0.01) and rises to +0.09..+0.18 at 3-10 targets, so
it is not an artefact of opportunity.

### The effect depends on compaction count

Run-level delta by how many times the run compacted (n=427):

| compactions in run | runs | mean delta |
|---|---:|---:|
| 1 | 69 | -0.0331 |
| 2 | 117 | +0.0591 |
| 3 | 93 | +0.1525 |
| 4 | 71 | +0.1464 |
| 5 | 23 | +0.1391 |
| 6+ | 54 | +0.1032 |

Runs with 3+ compactions minus runs with exactly one: +0.1715, bootstrap 95% CI
[+0.0915, +0.2534], P(<=0) < 0.0003. Restricted to the turn range spanned by the
single-compaction runs (58-202 turns, n=104) the figure is +0.1534, so this is not
run length alone. The headline result therefore applies to multi-compaction runs;
runs that compact once show nothing. This also resolves the selection question in
check 1: the 556 excluded runs were 82% single-compaction, and single-compaction
runs have no effect to lose.

### Method checks

1. Selection: 426 of 982 compacted runs are eligible (43.4%). Eligible runs are longer
   (median 158.5 turns vs 64) and have more compactions (median 3 vs 1); 82% of
   excluded runs have exactly one compaction.
2. File-set size: rank correlation(pre-set size, overlap) = +0.453, but conditioning on
   it leaves +0.104 excess (above).
3. Modification: raw 0.2597 vs mutation-cleaned 0.2575; 269 of 1,345 events affected.
4. Project: `project-01` contributes 310 of 426 eligible runs (diff +0.0936);
   leave-one-project-out without it is +0.0671; one project (project-05, 13 runs)
   is negative.
5. Placebo boundaries: 0.2580 vs 0.1214, and real exceeds placebo in 9 of 10 maturity
   deciles.
6. Event accounting: 2,126 compaction events in the corpus; 1,344 usable, 146 dropped
   for <20 turns remaining, 636 dropped because the agent performed no read or search
   in the following 20 turns.

## The friction hypothesis is not testable in this corpus

Run-level delta against realized-friction proxies (n=427, rank correlations):
`err_rate` +0.067, `rep_failed` +0.100, `errors` +0.098, `families` +0.089,
`targets` +0.125, `turns` +0.106, `tools` +0.125, `verify` +0.092. Brief features:
`brief_len` +0.122, `brief_paths` +0.030, `brief_read_first` +0.130,
`brief_acceptance` +0.036, `brief_verify` +0.096, `brief_skill` +0.097,
`brief_numbered` +0.097.

The reason is variance, not absence of effect: tool error rate quartiles are
1.7% / 3.2% / 5.2%, and the repeated-failed-command count is 0 at both the median
and the 75th percentile. These runs are already low-friction, so there is almost no
spread for the hypothesis to work against, and an association of the size hypothesised
would be attenuated below detectability by the noise in a per-run delta built from
~3 windows. Report this as untestable here, not as a null result. The only strong
correlate is `comps` (+0.211), the compaction-count effect above.

## What this does not show

Re-reading a file is not proof of forgotten content. It is equally consistent with
deliberate working-state reconstruction, which would be favourable to the compaction
implementation rather than unfavourable. Nothing here measures task quality,
completion rate, or correctness. The literal-repetition detectors (identical read
range on an unmodified file, identical bash string with no intervening mutation,
identical search key) found nothing: rates are ~0.3 events per 100 turns before and
after the boundary, and post-5 turns are the lowest of any window.

## Conventions

Scratch files go in `tmp/` inside this directory (gitignored). Nothing this
study produces lives in `/tmp` or in another project's tree.

## Files

- `scripts/rediscovery.py` - corpus walk, literal-repetition detectors, event windows
- `scripts/reacq.py` - reacquisition metric and matched windows
- `scripts/checks.py` - the six method checks above
- `scripts/friction.py` - per-run brief features, realized friction, and the
  friction/delta association (`csv/friction_runs.tsv`)
- `csv/subagent_census.tsv` - one row per run: model, turns, tokens, peak input, brief
  size, compaction records
- `csv/compaction_events.tsv` - event index, turn index, tokensBefore
- `csv/reacq_events.tsv`, `csv/rediscovery_windows.tsv` - per-event and per-window rows

## Reproduce

```
python3 scripts/rediscovery.py   # ~9 s, writes csv/rediscovery_windows.tsv
python3 scripts/reacq.py         # ~9 s, writes csv/reacq_events.tsv
python3 scripts/checks.py        # ~19 s, prints the six checks
python3 scripts/friction.py      # ~11 s, writes csv/friction_runs.tsv
```

Scripts read the corpus from `~/.pi/agent/sessions/subagents` and skip files whose
mtime is within 300 s (in-flight runs), which is why the live 69-compaction run is
absent from these numbers.
