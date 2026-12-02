# Compaction reacquisition study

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

## What this does not show

Re-reading a file is not proof of forgotten content. It is equally consistent with
deliberate working-state reconstruction, which would be favourable to the compaction
implementation rather than unfavourable. Nothing here measures task quality,
completion rate, or correctness. The literal-repetition detectors (identical read
range on an unmodified file, identical bash string with no intervening mutation,
identical search key) found nothing: rates are ~0.3 events per 100 turns before and
after the boundary, and post-5 turns are the lowest of any window.

## Files

- `scripts/rediscovery.py` - corpus walk, literal-repetition detectors, event windows
- `scripts/reacq.py` - reacquisition metric and matched windows
- `scripts/checks.py` - the six method checks above
- `csv/subagent_census.tsv` - one row per run: model, turns, tokens, peak input, brief
  size, compaction records
- `csv/compaction_events.tsv` - event index, turn index, tokensBefore
- `csv/reacq_events.tsv`, `csv/rediscovery_windows.tsv` - per-event and per-window rows

## Reproduce

```
python3 scripts/rediscovery.py   # ~9 s, writes csv/rediscovery_windows.tsv
python3 scripts/reacq.py         # ~9 s, writes csv/reacq_events.tsv
python3 scripts/checks.py        # ~19 s, prints the six checks
```

Scripts read the corpus from `~/.pi/agent/sessions/subagents` and skip files whose
mtime is within 300 s (in-flight runs), which is why the live 69-compaction run is
absent from these numbers.
