#!/usr/bin/env python3
"""H1 and H2, corrected: revision 2 analysis.

Revision 1 computed both tests with three implementation defects and one protocol defect,
found in external review and reproduced here before anything was changed:

1. H2's verification numerator was deduplicated per edit rather than per boundary window,
   so one verification command following three edits entered the count three times. The
   denominator counts tool calls, which made the rate unbounded; 135 runs exceeded 100 per
   100 tool calls. The introspection window also ran past the boundary's own 40 turns.
2. The registered comparison is matched by run-maturity decile; revision 1 pooled all runs
   and reported a stratified figure as a secondary line. The pooled estimate mixes
   populations: only 74 of 712 runs contribute to both arms.
3. The maturity stratum used `int(20 * i / T)`, which is twenty bins, not ten deciles.
   H2 was not stratified at all.

What revision 2 changes, and what it does not:

* Primary population is now the same-run matched set: runs that contribute both a
  compaction-boundary window and a placebo window. Pooled estimates remain, labelled.
* The verification numerator is the number of distinct verification calls issued after at
  least one edit and inside the boundary's window. It cannot exceed the tool-call
  denominator, and a command shared by three edits is counted once.
* Maturity strata are ten deciles of run maturity, `min(9, int(10 * i / T))`, and the
  stratified difference is the primary; the pooled difference is reported beside it.
* H1 and H2 definitions are otherwise untouched. This is an implementation and protocol
  correction, not a re-specification of the hypotheses.

Outputs receipts/h1h2-rev2.json. Revision 1's receipts are preserved and are not
regenerated, so the published revision keeps reproducing.
"""
import collections
import json
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from rediscovery import pinned_files                      # noqa: E402
from h1h2 import scan, edits, reads_before, read_since, tool_calls   # noqa: E402

SEED, REPS = 7, 2000
H1_WINDOW, H2_WINDOW, EDIT_LOOKAHEAD = 20, 40, 20


def decile(i, total_turns):
    """Ten maturity deciles. Revision 1 used int(20*i/T): twenty bins labelled deciles."""
    if total_turns <= 0:
        return 0
    return min(9, max(0, int(10 * i / total_turns)))


def h1_window(turns, i):
    """Edits inside [i, i+20) with no read of the target since the boundary."""
    end = min(i + H1_WINDOW, len(turns))
    hits = 0
    for t, _cid, p in edits(turns, i, end):
        if reads_before(turns, p, i) is None:
            continue
        if not read_since(turns, p, i, t):
            hits += 1
    return hits, tool_calls(turns, i, end)


def h2_window(turns, i, errors):
    """Post-edit correction activity inside [i, i+40), bounded by the window."""
    end = min(i + H2_WINDOW, len(turns))
    out = collections.Counter()
    edited = False
    for t, cid, p in edits(turns, i, end):
        edited = True
        if cid in errors:
            out['edit_error'] += 1
        inner_end = min(t + EDIT_LOOKAHEAD, end)
        if read_since(turns, p, t + 1, inner_end):
            out['reread'] += 1
        again = False
        for u in range(t + 1, inner_end):
            for nm, _a, _bid, q in turns[u]['calls']:
                if q == p and nm in ('edit', 'write', 'apply_patch', 'multiedit'):
                    again = True
        if again:
            out['reedit'] += 1
    # a verification command counts once per window, and only inside the window
    seen = set()
    if edited:
        for u in range(i, end):
            for _nm, _a, bid, _tgt in turns[u]['calls']:
                if bid in seen or bid not in turns[u].get('verify_ids', []):
                    continue
                seen.add(bid)
                out['verify'] += 1
                if bid in errors:
                    out['verify_failed'] += 1
    return out, tool_calls(turns, i, end)


def collect():
    runs = []
    for path in pinned_files()[0]:
        try:
            turns, comps, errors = scan(path)
        except Exception:
            continue
        if not comps or len(turns) < 60:
            continue
        T = len(turns)
        rec = {'run': os.path.basename(path), 'turns': T, 'compactions': len(comps),
               'real': collections.Counter(), 'plac': collections.Counter(),
               'real_calls': 0, 'plac_calls': 0,
               'dec_real': collections.defaultdict(lambda: [0, 0]),
               'dec_plac': collections.defaultdict(lambda: [0, 0])}
        for i in comps:
            hits, calls = h1_window(turns, i)
            out, c2 = h2_window(turns, i, errors)
            d = decile(i, T)
            rec['real']['h1'] += hits
            rec['real_calls'] += calls
            for k, v in out.items():
                rec['real'][k] += v
            rec['dec_real'][d][0] += hits
            rec['dec_real'][d][1] += calls
        for p in range(20, max(21, T - H2_WINDOW), 7):
            if any(abs(p - i) <= 60 for i in comps):
                continue
            hits, calls = h1_window(turns, p)
            out, c2 = h2_window(turns, p, errors)
            d = decile(p, T)
            rec['plac']['h1'] += hits
            rec['plac_calls'] += calls
            for k, v in out.items():
                rec['plac'][k] += v
            rec['dec_plac'][d][0] += hits
            rec['dec_plac'][d][1] += calls
        runs.append(rec)
    return runs


def rates(runs, side, metric):
    hits = sum(r[side][metric] for r in runs)
    calls = sum(r[f'{side}_calls'] for r in runs)
    return hits, calls, (100.0 * hits / calls if calls else None)


def stratified(runs, metric='h1'):
    """Ten-decile matched difference, weighted by the real-arm tool calls per decile."""
    num = 0.0
    weight = 0
    per = {}
    for d in range(10):
        rh = sum(r['dec_real'].get(d, [0, 0])[0] for r in runs)
        rc = sum(r['dec_real'].get(d, [0, 0])[1] for r in runs)
        ph = sum(r['dec_plac'].get(d, [0, 0])[0] for r in runs)
        pc = sum(r['dec_plac'].get(d, [0, 0])[1] for r in runs)
        if not rc or not pc:
            continue
        diff = 100.0 * rh / rc - 100.0 * ph / pc
        per[d] = {'real_calls': rc, 'plac_calls': pc,
                  'real_rate': 100.0 * rh / rc, 'plac_rate': 100.0 * ph / pc,
                  'diff': diff}
        num += rc * diff
        weight += rc
    return (num / weight if weight else None), per


def main():
    runs = collect()
    matched = [r for r in runs if r['real_calls'] and r['plac_calls']]
    doc = {
        'schema': 'agent-compaction-study/h1h2/2',
        '_doc': [
            'Revision 2: same-run matched primary population, ten maturity deciles, and a',
            'verification numerator that cannot exceed its denominator. Revision 1 receipts',
            'are untouched; this file is additive.',
            'Primary = matched runs (both arms populated), stratified across ten deciles.',
            'Pooled = every run with a populated arm, reported for continuity with revision 1.',
            'Bootstrap resamples runs, seed %d, %d reps.' % (SEED, REPS),
        ],
        'runs_total': len(runs),
        'runs_matched': len(matched),
        'runs_real_only': sum(1 for r in runs if r['real_calls'] and not r['plac_calls']),
        'runs_plac_only': sum(1 for r in runs if r['plac_calls'] and not r['real_calls']),
        'h1': {}, 'h2': {},
    }
    for label, pop in (('pooled', runs), ('matched', matched)):
        a = rates(pop, 'real', 'h1'); b = rates(pop, 'plac', 'h1')
        doc['h1'][label] = {'real_hits': a[0], 'real_calls': a[1], 'real_rate': a[2],
                            'plac_hits': b[0], 'plac_calls': b[1], 'plac_rate': b[2],
                            'diff': (a[2] - b[2]) if a[2] is not None and b[2] is not None else None}
        for m in ('edit_error', 'verify', 'verify_failed', 'reread', 'reedit'):
            x = rates(pop, 'real', m); y = rates(pop, 'plac', m)
            doc['h2'].setdefault(label, {})[m] = {
                'real_rate': x[2], 'plac_rate': y[2], 'real_hits': x[0], 'plac_hits': y[0],
                'diff': (x[2] - y[2]) if x[2] is not None and y[2] is not None else None}

    strat, per_decile = stratified(matched)
    doc['h1']['matched_stratified'] = strat
    doc['h1']['deciles'] = per_decile

    random.seed(SEED)
    diffs = []
    for _ in range(REPS):
        s = [matched[random.randrange(len(matched))] for _ in matched] if matched else []
        if not s:
            break
        st, _ = stratified(s)
        if st is not None:
            diffs.append(st)
    diffs.sort()
    doc['h1']['stratified_ci_lo'] = diffs[int(.025 * len(diffs))] if diffs else None
    doc['h1']['stratified_ci_hi'] = diffs[int(.975 * len(diffs))] if diffs else None
    doc['h1']['p_le_zero'] = (sum(1 for x in diffs if x <= 0) / len(diffs)) if diffs else None
    doc['per_run'] = [{k: (dict(v) if isinstance(v, collections.Counter) else
                           {str(dk): dv for dk, dv in v.items()} if isinstance(v, collections.defaultdict) else v)
                       for k, v in r.items()} for r in runs]

    from receipts_io import write as write_receipt
    payload = json.dumps(doc, indent=1, sort_keys=True) + '\n'
    out = write_receipt('h1h2-rev2', payload, overwrite='--overwrite' in sys.argv[1:])
    print('wrote:', os.path.relpath(out, ROOT))
    import hashlib
    print(f"runs={len(runs)} matched={len(matched)} real-only={doc['runs_real_only']} placebo-only={doc['runs_plac_only']}")
    for label in ('pooled', 'matched'):
        h = doc['h1'][label]
        print(f"H1 {label:8s} real={h['real_rate']:.3f} placebo={h['plac_rate']:.3f} diff={h['diff']:+.3f}")
    print(f"H1 matched stratified(10 deciles)={strat:+.3f} 95% CI [{doc['h1']['stratified_ci_lo']:+.3f}, {doc['h1']['stratified_ci_hi']:+.3f}]")
    for m in ('edit_error', 'verify', 'verify_failed', 'reread', 'reedit'):
        p = doc['h2']['pooled'][m]; mt = doc['h2']['matched'][m]
        print(f"H2 {m:14s} pooled {p['real_rate']:7.3f}/{p['plac_rate']:7.3f} ({p['diff']:+.3f})   "
              f"matched {mt['real_rate']:6.3f}/{mt['plac_rate']:6.3f} ({mt['diff']:+.3f})")
    print('sha256:', hashlib.sha256(open(out, 'rb').read()).hexdigest())


if __name__ == '__main__':
    main()
