#!/usr/bin/env python3
"""H1 and H2, revision 3: separate denominators, temporal ordering, honest matching.

Revision 2 was reviewed and rejected on five counts, all reproduced before this file was
written:

* `collect()` discarded the H2 window's tool-call count (`c2`) and divided 40-turn H2
  counts by 20-turn H1 counts. 37 runs had a verification numerator above their recorded
  denominator, which is impossible for a rate per tool call.
* `h2_window()` counted every verification in the window once any edit had occurred,
  including verification that *preceded* the edit. A failing test that motivates an edit
  was being counted as verification of that edit.
* The registered comparison is same-run, same-maturity-decile matched. On this corpus only
  2 of 712 runs supply both arms inside the same decile, so the registered estimator is
  not estimable. Revision 2 reported a decile-stratified figure pooled across runs and
  called it matched.
* H2 was never stratified, despite revision 2's own response claiming it was.
* (Checked, not a defect: pi's bash tool sets `isError` iff `exitCode !== 0`, so isError
  is an exact nonzero-exit signal for bash. Recorded in the receipt.)

Design of revision 3:

* Each metric carries its own denominator, in its own window.
* A verification call counts only if its turn is strictly after the first edit of the
  window and inside the window.
* Three populations are reported and labelled: `registered` (same run, same decile — not
  estimable here), `same_run` (both arms in the same run, pooled across deciles) and
  `all_runs`. Only the first matches the pre-registration; the others are exploratory and
  say so in the receipt.
* H1 and H2 both stratify by ten maturity deciles, and both bootstrap the stratified
  difference over runs.
"""
import collections
import hashlib
import json
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from receipts_io import path as receipt_path
from rediscovery import pinned_files                                   # noqa: E402
from h1h2 import scan, edits, reads_before, read_since, tool_calls      # noqa: E402

SEED, REPS = 7, 2000
H1_WINDOW, H2_WINDOW, LOOKAHEAD = 20, 40, 20
H2_METRICS = ('edit_error', 'verify', 'verify_failed', 'reread', 'reedit')


def decile(i, total_turns):
    if total_turns <= 0:
        return 0
    return min(9, max(0, int(10 * i / total_turns)))


def h1_window(turns, i):
    end = min(i + H1_WINDOW, len(turns))
    hits = 0
    for t, _cid, p in edits(turns, i, end):
        if reads_before(turns, p, i) is None:
            continue
        if not read_since(turns, p, i, t):
            hits += 1
    return hits, tool_calls(turns, i, end)


def h2_window(turns, i, errors):
    """Post-edit activity in [i, i+40). Verification must follow the first edit."""
    end = min(i + H2_WINDOW, len(turns))
    out = collections.Counter()
    first_edit = None
    for t, cid, p in edits(turns, i, end):
        if first_edit is None:
            first_edit = t
        if cid in errors:
            out['edit_error'] += 1
        inner_end = min(t + LOOKAHEAD, end)
        if read_since(turns, p, t + 1, inner_end):
            out['reread'] += 1
        for u in range(t + 1, inner_end):
            if any(nm in ('edit', 'write', 'apply_patch', 'multiedit') and q == p
                   for nm, _a, _bid, q in turns[u]['calls']):
                out['reedit'] += 1
                break
    if first_edit is not None:
        seen = set()
        for u in range(first_edit + 1, end):          # strictly after the first edit
            for _nm, _a, bid, _tgt in turns[u]['calls']:
                if bid in seen or bid not in turns[u].get('verify_ids', []):
                    continue
                seen.add(bid)
                out['verify'] += 1
                if bid in errors:
                    out['verify_failed'] += 1
    return out, tool_calls(turns, i, end)


def new_run(name, T, comps):
    return {'run': name, 'turns': T, 'compactions': comps,
            'real': collections.Counter(), 'plac': collections.Counter(),
            'h1_real_calls': 0, 'h1_plac_calls': 0,
            'h2_real_calls': 0, 'h2_plac_calls': 0,
            'dec': collections.defaultdict(lambda: collections.defaultdict(lambda: [0, 0, 0]))}


def collect(paths=None):
    runs = []
    for path in (paths if paths is not None else pinned_files()[0]):
        try:
            turns, comps, errors = scan(path)
        except Exception:
            continue
        if not comps or len(turns) < 60:
            continue
        T = len(turns)
        rec = new_run(os.path.basename(str(path)), T, len(comps))
        for i in comps:
            hits, c1 = h1_window(turns, i)
            out, c2 = h2_window(turns, i, errors)
            d = decile(i, T)
            rec['real']['h1'] += hits
            rec['real'].update(out)
            rec['h1_real_calls'] += c1
            rec['h2_real_calls'] += c2
            rec['dec'][d]['real'][0] += hits
            rec['dec'][d]['real'][1] += c1
            rec['dec'][d]['real'][2] += c2
            for k in H2_METRICS:
                rec['dec'][d]['real_' + k][0] += out.get(k, 0)
                rec['dec'][d]['real_' + k][1] += c2
        for p in range(20, max(21, T - H2_WINDOW), 7):
            if any(abs(p - i) <= 60 for i in comps):
                continue
            hits, c1 = h1_window(turns, p)
            out, c2 = h2_window(turns, p, errors)
            d = decile(p, T)
            rec['plac']['h1'] += hits
            rec['plac'].update(out)
            rec['h1_plac_calls'] += c1
            rec['h2_plac_calls'] += c2
            rec['dec'][d]['plac'][0] += hits
            rec['dec'][d]['plac'][1] += c1
            rec['dec'][d]['plac'][2] += c2
            for k in H2_METRICS:
                rec['dec'][d]['plac_' + k][0] += out.get(k, 0)
                rec['dec'][d]['plac_' + k][1] += c2
        runs.append(rec)
    return runs


def rate(runs, side, metric, calls_key):
    hits = sum(r[side][metric] for r in runs)
    calls = sum(r[calls_key] for r in runs)
    return hits, calls, (100.0 * hits / calls if calls else None)


def stratified(runs, metric, calls_key):
    """Decile-matched difference, weighted by the real arm's tool calls per decile."""
    num = 0.0
    weight = 0
    per = {}
    for d in range(10):
        key = 'real' if metric == 'h1' else 'real_' + metric
        pkey = 'plac' if metric == 'h1' else 'plac_' + metric
        rh = sum(r['dec'].get(d, {}).get(key, [0, 0])[0] for r in runs)
        ph = sum(r['dec'].get(d, {}).get(pkey, [0, 0])[0] for r in runs)
        rc = sum(r['dec'].get(d, {}).get(key, [0, 0])[1] for r in runs)
        pc = sum(r['dec'].get(d, {}).get(pkey, [0, 0])[1] for r in runs)
        if metric != 'h1':
            rc = sum(r['dec'].get(d, {}).get(key, [0, 0, 0])[1] for r in runs)
            pc = sum(r['dec'].get(d, {}).get(pkey, [0, 0, 0])[1] for r in runs)
        if not rc or not pc:
            continue
        diff = 100.0 * rh / rc - 100.0 * ph / pc
        per[d] = {'real_calls': rc, 'plac_calls': pc,
                  'real_rate': 100.0 * rh / rc, 'plac_rate': 100.0 * ph / pc, 'diff': diff}
        num += rc * diff
        weight += rc
    return (num / weight if weight else None), per


def boot(runs, metric, calls_key, reps=REPS):
    random.seed(SEED)
    out = []
    if not runs:
        return None, None, None
    for _ in range(reps):
        s = [runs[random.randrange(len(runs))] for _ in runs]
        v, _ = stratified(s, metric, calls_key)
        if v is not None:
            out.append(v)
    out.sort()
    if not out:
        return None, None, None
    return out[int(.025 * len(out))], out[int(.975 * len(out))], sum(1 for x in out if x <= 0) / len(out)


def common_support(runs):
    """Runs whose real and placebo arms both populate at least one shared decile."""
    n = 0
    for r in runs:
        real_d = {d for d, v in r['dec'].items() if v.get('real', [0, 0, 0])[1]}
        plac_d = {d for d, v in r['dec'].items() if v.get('plac', [0, 0, 0])[1]}
        if real_d & plac_d:
            n += 1
    return n


def main():
    runs = collect()
    matched = [r for r in runs if r['h1_real_calls'] and r['h1_plac_calls']]
    support = common_support(runs)
    write_receipt_path = receipt_path('h1h2-rev3', overwrite='--overwrite' in sys.argv[1:])
    doc = {'schema': 'agent-compaction-study/h1h2/3',
           '_doc': [
               'Revision 3. Revision 1 and 2 receipts are preserved and not regenerated.',
               'Populations: registered = same run AND same maturity decile (the pre-registered',
               'comparison); same_run = both arms in the same run, pooled across deciles;',
               'all_runs = every run with a populated arm. Only `registered` matches the',
               'registration; the others are exploratory and must be quoted as such.',
               'Each metric has its own denominator: H1 uses the 20-turn window, H2 the 40-turn',
               'window. A verification call counts once, inside the window, strictly after the',
               'first edit of that window.',
               'isError is an exact nonzero-exit signal for bash: pi sets it iff exitCode !== 0',
               '(dist/core/tools/bash.js). For edit tools it means the edit failed.',
               'Bootstrap resamples runs, seed %d, %d reps, on the reported estimator.' % (SEED, REPS),
           ],
           'runs_total': len(runs),
           'runs_both_arms': len(matched),
           'runs_with_shared_decile_support': support,
           'registered_estimator': 'not estimable: %d runs supply both arms inside one maturity decile' % support,
           'populations': {}}

    for label, pop in (('all_runs', runs), ('same_run', matched)):
        entry = {'runs': len(pop), 'h1': {}, 'h2': {}}
        a = rate(pop, 'real', 'h1', 'h1_real_calls')
        b = rate(pop, 'plac', 'h1', 'h1_plac_calls')
        s, per = stratified(pop, 'h1', 'h1_real_calls')
        lo, hi, p = boot(pop, 'h1', 'h1_real_calls')
        entry['h1'] = {'real_hits': a[0], 'real_calls': a[1], 'real_rate': a[2],
                       'plac_hits': b[0], 'plac_calls': b[1], 'plac_rate': b[2],
                       'diff': (a[2] - b[2]) if a[2] is not None and b[2] is not None else None,
                       'stratified': s, 'stratified_ci': [lo, hi], 'p_le_zero': p,
                       'deciles': per}
        for m in H2_METRICS:
            x = rate(pop, 'real', m, 'h2_real_calls')
            y = rate(pop, 'plac', m, 'h2_plac_calls')
            s2, per2 = stratified(pop, m, None)
            lo2, hi2, p2 = boot(pop, m, None)
            entry['h2'][m] = {'real_hits': x[0], 'real_calls': x[1], 'real_rate': x[2],
                              'plac_hits': y[0], 'plac_calls': y[1], 'plac_rate': y[2],
                              'diff': (x[2] - y[2]) if x[2] is not None and y[2] is not None else None,
                              'stratified': s2, 'stratified_ci': [lo2, hi2], 'p_le_zero': p2,
                              'deciles': per2}
        doc['populations'][label] = entry

    doc['per_run'] = [{k: (dict(v) if isinstance(v, collections.Counter) else
                           {str(dk): {kk: list(vv) for kk, vv in dv.items()} for dk, dv in v.items()}
                           if isinstance(v, collections.defaultdict) else v)
                       for k, v in r.items()} for r in runs]

    bad = 0
    for r in runs:
        for side, ck in (('real', 'h2_real_calls'), ('plac', 'h2_plac_calls')):
            for m in ('verify', 'verify_failed', 'edit_error', 'reread', 'reedit'):
                if r[side].get(m, 0) > r[ck] and r[ck]:
                    bad += 1
    doc['invariant_violations'] = bad

    json.dump(doc, open(write_receipt_path, 'w'), indent=1, sort_keys=True)
    open(write_receipt_path, 'a').write('\n')
    out = str(write_receipt_path)
    print('wrote:', os.path.relpath(out, ROOT))

    print(f"runs={len(runs)} both-arms={len(matched)} shared-decile-support={support}")
    print(f"registered estimator: {doc['registered_estimator']}")
    print(f"invariant violations (metric count > own denominator): {bad}")
    for label in ('all_runs', 'same_run'):
        e = doc['populations'][label]
        h = e['h1']
        print(f"H1 {label:9s} n={e['runs']:3d} real={h['real_rate']:.3f} placebo={h['plac_rate']:.3f} "
              f"pooled_diff={h['diff']:+.3f} stratified={h['stratified']:+.3f} "
              f"CI [{h['stratified_ci'][0]:+.3f}, {h['stratified_ci'][1]:+.3f}]")
        for m in ('edit_error', 'verify_failed', 'verify'):
            v = e['h2'][m]
            print(f"   H2 {m:14s} real={v['real_rate']:7.3f} placebo={v['plac_rate']:7.3f} "
                  f"pooled={v['diff']:+.3f} stratified={v['stratified']:+.3f} "
                  f"CI [{v['stratified_ci'][0]:+.3f}, {v['stratified_ci'][1]:+.3f}]")
    print('sha256:', hashlib.sha256(open(out, 'rb').read()).hexdigest())


if __name__ == '__main__':
    main()
