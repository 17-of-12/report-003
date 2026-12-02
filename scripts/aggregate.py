#!/usr/bin/env python3
"""Emit receipts/aggregates.json: every aggregate this publication prints, as raw
counts plus the fixed-seed bootstrap it came from. No value in the paper is typed
by hand from this file alone; the measurement registry derives each printed number
from these raw fields and the provenance layer pins the file by sha256.

Buckets:
  windows           pooled overlap counts across compaction, matched pre-pair,
                    post-pair, placebo
  conditioned       observed vs expected overlap given pre-window target-set size,
                    expectation taken from the placebo windows
  bootstrap         run-level cluster bootstrap of the across-minus-pre-pair delta
  compaction_count  delta by compactions in run, single vs 3+
"""
import os, glob, sys, json, random, hashlib, collections

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from rediscovery import extract, ROOT as CORPUS, pinned_files

SEED = 7
REPS = 2000
OUT = os.path.join(ROOT, 'receipts')


def fr(turns, lo, hi):
    hi = min(hi, len(turns))
    s = set()
    for i in range(max(0, lo), hi):
        for name, key, _ in turns[i]['tool_calls']:
            if key[0] in ('read', 'grep', 'find', 'rg') and key[1]:
                s.add(key[1])
    return s


def mut(turns, lo, hi):
    hi = min(hi, len(turns))
    s = set()
    for i in range(max(0, lo), hi):
        s |= turns[i]['mutations']
    return s


def main():
    runs = []          # per compacted run: [pre_ov, pre_post, across_ov, across_post]
    events = dict(total=0, usable=0, dropped_run_end=0, dropped_no_read=0)
    windows = collections.Counter()
    comp_bucket = collections.defaultdict(list)   # bucket -> [delta sums]
    deltas = []
    conditioned_real = []          # (pre_count, ov, post)
    placebo_bins = collections.defaultdict(list)   # pre count -> [ov, post]
    baseline_bins = collections.defaultdict(list)  # same, non-compacted runs
    corpus = dict(session_files=0, parsed_runs=0, local_runs=0, remote_runs=0,
                  local_output_tokens=0, volatile_skipped=0)
    LOCAL = ('the local inference host', 'the local inference host', 'project-03', 'the local inference host', 'the local inference host')

    import time
    now = time.time()
    files, _missing, _drift = pinned_files()
    print(f'corpus: {len(files)} pinned files, {len(_missing)} absent, {len(_drift)} drifted')
    corpus['session_files'] = len(files)
    for path in files:
        if os.path.getmtime(path) > now - 300:
            corpus['volatile_skipped'] += 1
            continue
        try:
            cwd, turns, comps = extract(path)
        except Exception:
            continue
        if not turns:
            continue
        corpus['parsed_runs'] += 1
        # local/remote by dominant model id is not available here; census file holds it.
        if not comps:
            # baseline: adjacent 20-turn windows in runs that never compacted
            for p in range(0, len(turns) - 40, 7):
                a = fr(turns, p, p + 20); b = fr(turns, p + 20, p + 40) - mut(turns, p, p + 20)
                if not b:
                    continue
                windows['baseline_ov'] += len(a & b); windows['baseline_post'] += len(b)
                baseline_bins[min(len(a), 10)].append((len(a & b), len(b)))
            continue
        events['total'] += len(comps)
        ct = [i for i, _ in comps]
        A = [0, 0]; B = [0, 0]
        for i, tb in comps:
            if i >= 40:
                a = fr(turns, i - 40, i - 20); b = fr(turns, i - 20, i) - mut(turns, i - 40, i - 20)
                A[0] += len(a & b); A[1] += len(b)
                windows['prepair_ov'] += len(a & b); windows['prepair_post'] += len(b)
            if i + 20 <= len(turns):
                a = fr(turns, i, i + 20); b = fr(turns, i + 20, i + 40) - mut(turns, i, i + 20)
                windows['postpair_ov'] += len(a & b); windows['postpair_post'] += len(b)
            if i + 20 > len(turns):
                events['dropped_run_end'] += 1
                continue
            pre = fr(turns, i - 20, i); post = fr(turns, i, i + 20) - mut(turns, i - 20, i)
            if not post:
                events['dropped_no_read'] += 1
                continue
            events['usable'] += 1
            B[0] += len(pre & post); B[1] += len(post)
            windows['across_ov'] += len(pre & post); windows['across_post'] += len(post)
            conditioned_real.append((min(len(pre), 10), len(pre & post), len(post)))
            deltas.append((A[0] / A[1] if A[1] else None, B[0] / B[1]))
        if A[1] and B[1]:
            runs.append([A[0], A[1], B[0], B[1]])
        # placebo positions in this run
        for p in range(20, len(turns) - 20, 7):
            if any(abs(p - i) <= 60 for i in ct):
                continue
            pre = fr(turns, p - 20, p); post = fr(turns, p, p + 20) - mut(turns, p - 20, p)
            if not post:
                continue
            windows['placebo_ov'] += len(pre & post); windows['placebo_post'] += len(post)
            placebo_bins[min(len(pre), 10)].append((len(pre & post), len(post)))

    # delta per run for the compaction-count split
    per_run = []
    for path in files:
        if os.path.getmtime(path) > now - 300:
            continue
        try:
            cwd, turns, comps = extract(path)
        except Exception:
            continue
        if not comps or not turns:
            continue
        A = [0, 0]; B = [0, 0]
        for i, _tb in comps:
            if i >= 40:
                a = fr(turns, i - 40, i - 20); b = fr(turns, i - 20, i) - mut(turns, i - 40, i - 20)
                A[0] += len(a & b); A[1] += len(b)
            a = fr(turns, i - 20, i); b = fr(turns, i, i + 20) - mut(turns, i - 20, i)
            B[0] += len(a & b); B[1] += len(b)
        if A[1] and B[1]:
            per_run.append((len(comps), B[0] / B[1] - A[0] / A[1]))

    def stats(rs):
        a = sum(r[0] for r in rs) / sum(r[1] for r in rs)
        b = sum(r[2] for r in rs) / sum(r[3] for r in rs)
        return a, b, b - a

    random.seed(SEED)
    diffs = []
    for _ in range(REPS):
        s = [runs[random.randrange(len(runs))] for _ in runs]
        a = sum(r[0] for r in s) / sum(r[1] for r in s)
        b = sum(r[2] for r in s) / sum(r[3] for r in s)
        diffs.append(b - a)
    diffs.sort()
    base, across, diff = stats(runs)

    single = [d for n, d in per_run if n == 1]
    multi = [d for n, d in per_run if n >= 3]
    pdiff = []
    pool = per_run
    for _ in range(REPS):
        s = [pool[random.randrange(len(pool))] for _ in pool]
        a = [d for n, d in s if n == 1]; b = [d for n, d in s if n >= 3]
        if a and b:
            pdiff.append(sum(b) / len(b) - sum(a) / len(a))
    pdiff.sort()

    # conditioned expectation from the placebo size curve
    exp_num = 0.0; exp_den = 0
    curve = collections.defaultdict(list)
    for src in (placebo_bins, baseline_bins):
        for k, v in src.items():
            curve[k].extend(v)
    for pre_n, ov, post in conditioned_real:
        b = curve.get(pre_n)
        if not b:
            continue
        bf = sum(x for x, _ in b) / sum(y for _, y in b)
        exp_num += bf * post; exp_den += post
    observed = windows['across_ov'] / windows['across_post']
    expected = exp_num / exp_den

    doc = {
        "schema": "agent-compaction-study/aggregates/1",
        "_doc": [
            "Raw counts behind every number printed in publication/paper/main.tex.",
            "Computed by scripts/aggregate.py from the frozen corpus in MANIFEST.tsv;",
            "bootstrap is run-level, seed %d, %d resamples." % (SEED, REPS),
            "Buckets by pre-window target-set size are capped at 10 (min(len(pre),10)).",
        ],
        "corpus": corpus,
        "events": events,
        "windows": dict(windows),
        "conditioned": {
            "observed": observed, "expected": expected,
            "excess": observed - expected,
            "real_events": sum(1 for r in conditioned_real),
            "placebo_windows": sum(len(v) for v in placebo_bins.values()),
            "baseline_windows": sum(len(v) for v in baseline_bins.values()),
            "curve_windows": sum(len(v) for v in curve.values()),
        },
        "bootstrap": {
            "runs": len(runs), "reps": REPS, "seed": SEED,
            "base": base, "across": across, "diff": diff,
            "ci_lo": diffs[int(.025 * len(diffs))], "ci_hi": diffs[int(.975 * len(diffs))],
            "p_le_zero": sum(1 for x in diffs if x <= 0) / len(diffs),
        },
        "compaction_count": {
            "runs": len(pool),
            "single_runs": len(single), "single_delta": sum(single) / len(single),
            "multi_runs": len(multi), "multi_delta": sum(multi) / len(multi),
            "diff": sum(multi) / len(multi) - sum(single) / len(single),
            "ci_lo": pdiff[int(.025 * len(pdiff))], "ci_hi": pdiff[int(.975 * len(pdiff))],
            "buckets": {str(n): sum(d for m, d in per_run if m == n) / max(len([1 for m, _ in per_run if m == n]), 1)
                        for n in range(1, 6)},
        },
    }
    os.makedirs(OUT, exist_ok=True)
    p = os.path.join(OUT, 'aggregates.json')
    with open(p, 'w') as fh:
        json.dump(doc, fh, indent=1, sort_keys=True)
        fh.write('\n')
    sha = hashlib.sha256(open(p, 'rb').read()).hexdigest()
    print(json.dumps({k: doc[k] for k in ('events', 'conditioned')}, indent=1))
    print('windows:', doc['windows'])
    print('bootstrap:', doc['bootstrap'])
    print('compaction_count:', {k: v for k, v in doc['compaction_count'].items() if k != 'buckets'})
    print('sha256:', sha)


if __name__ == '__main__':
    main()
