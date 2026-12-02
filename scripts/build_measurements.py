#!/usr/bin/env python3
"""Build data/measurements.json from receipts/aggregates.json.

Every value is computed from the receipt's raw fields, so `value` and `derivation`
always agree and no printed number is typed by hand. Renders are the rounded forms
the manuscript prints; the gate matches them cell by cell.

Contexts are shared strings: a measurement's context must equal the context of any
claim that quotes it, so the context constants live here once.
"""
import json, os, math

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
AGG = os.path.join(ROOT, 'receipts', 'aggregates.json')
OUT = os.path.join(ROOT, 'data', 'measurements.json')

R = 'r.aggregates'
CTX = {
    'windows': '1,198 usable boundaries, frozen corpus of 2,452 subagent transcripts, local models',
    'conditioned': 'expectation curve built on 1,991 non-boundary windows',
    'bootstrap': 'seed 7, 2,000 resamples over runs',
    'count': '69 single-compaction runs, 241 runs with three or more',
    'events': '2,126 compaction records in the frozen corpus',
}

SPEC = [
    # block, id, expr, fmt, denominator key, context
    ('windows', 'w.across', 'raw.across_ov / raw.across_post', '%.3f', 'across_post'),
    ('windows', 'w.prepair', 'raw.prepair_ov / raw.prepair_post', '%.3f', 'prepair_post'),
    ('windows', 'w.postpair', 'raw.postpair_ov / raw.postpair_post', '%.3f', 'postpair_post'),
    ('windows', 'w.placebo', 'raw.placebo_ov / raw.placebo_post', '%.3f', 'placebo_post'),
    ('windows', 'w.baseline', 'raw.baseline_ov / raw.baseline_post', '%.3f', 'baseline_post'),
    ('conditioned', 'c.observed', 'raw.observed', '%.3f', None),
    ('conditioned', 'c.expected', 'raw.expected', '%.3f', None),
    ('conditioned', 'c.excess', 'raw.observed - raw.expected', '%.3f', None),
    ('bootstrap', 'b.runs', 'raw.runs', '%d', None),
    ('bootstrap', 'b.base', 'raw.base', '%.3f', None),
    ('bootstrap', 'b.across', 'raw.across', '%.3f', None),
    ('bootstrap', 'b.diff', 'raw.diff', '%.3f', None),
    ('bootstrap', 'b.ci_lo', 'raw.ci_lo', '%.3f', None),
    ('bootstrap', 'b.ci_hi', 'raw.ci_hi', '%.3f', None),
    ('compaction_count', 'k.single_runs', 'raw.single_runs', '%d', None),
    ('compaction_count', 'k.single', 'raw.single_delta', '%.3f', None),
    ('compaction_count', 'k.multi_runs', 'raw.multi_runs', '%d', None),
    ('compaction_count', 'k.multi', 'raw.multi_delta', '%.3f', None),
    ('compaction_count', 'k.diff', 'raw.diff', '%.3f', None),
    ('compaction_count', 'k.ci_lo', 'raw.ci_lo', '%.3f', None),
    ('compaction_count', 'k.ci_hi', 'raw.ci_hi', '%.3f', None),
    ('events', 'e.total', 'raw.total', '%d', None),
    ('events', 'e.usable', 'raw.usable', '%d', None),
    ('events', 'e.dropped', 'raw.drop_end + raw.drop_read', '%d', None),
]

TITLES = {
    'windows': 'Pooled 20-turn target overlap by window type',
    'conditioned': 'Overlap conditioned on the size of the pre-window target set',
    'bootstrap': 'Run-level cluster bootstrap, across-boundary minus matched pre-window',
    'compaction_count': 'Boundary effect by how many times the run compacted',
    'events': 'Compaction event accounting',
}


class Dot(dict):
    """Attribute access over nested dicts, so a derivation can read raw.h1.real_hits."""
    def __getattr__(self, k):
        v = self[k]
        return Dot(v) if isinstance(v, dict) else v


def main():
    agg = json.load(open(AGG))
    w, c, b, k, e = (agg['windows'], agg['conditioned'], agg['bootstrap'],
                     agg['compaction_count'], agg['events'])
    windows_raw = {kk: w[kk] for kk in ('across_ov', 'across_post', 'prepair_ov', 'prepair_post',
                                        'postpair_ov', 'postpair_post', 'placebo_ov', 'placebo_post',
                                        'baseline_ov', 'baseline_post')}
    cond_raw = {kk: c[kk] for kk in ('observed', 'expected', 'real_events', 'placebo_windows',
                                     'baseline_windows', 'curve_windows')}
    boot_raw = {kk: b[kk] for kk in ('runs', 'reps', 'seed', 'base', 'across', 'diff', 'ci_lo',
                                     'ci_hi', 'p_le_zero')}
    count_raw = {kk: k[kk] for kk in ('runs', 'single_runs', 'single_delta', 'multi_runs',
                                      'multi_delta', 'diff', 'ci_lo', 'ci_hi')}
    events_raw = {'total': e['total'], 'usable': e['usable'],
                  'drop_end': e['dropped_run_end'], 'drop_read': e['dropped_no_read']}
    raws = {'windows': windows_raw, 'conditioned': cond_raw, 'bootstrap': boot_raw,
            'compaction_count': count_raw, 'events': events_raw}
    ctx_of = {'windows': CTX['windows'], 'conditioned': CTX['conditioned'],
              'bootstrap': CTX['bootstrap'], 'compaction_count': CTX['count'],
              'events': CTX['events']}

    blocks = {}
    for block, mid, expr, fmt, denom in SPEC:
        raw = raws[block]
        value = eval(expr, {'raw': type('R', (), raw)()})
        if fmt == '%d':
            value = int(value)
            renders = [str(value)]
            unit = 'runs' if 'runs' in mid else 'events'
        else:
            value = float(value)
            renders = [fmt % value]
            unit = 'fraction'
        blocks.setdefault(block, {'block': block, 'title': TITLES[block], 'receipt': R,
                                  'raw': raw, 'numbers': []})
        num = {'id': mid, 'value': value, 'derivation': expr, 'renders': renders,
               'receipt': R, 'unit': unit, 'exploratory': True, 'context': ctx_of[block]}
        if denom and denom in raw:
            num['denominator'] = raw[denom]
        blocks[block]['numbers'].append(num)

    superseded = {'block': 'superseded', 'title': 'Withdrawn first-pass figures', 'receipt': R,
                  'raw': {}, 'numbers': [
        {'id': 'x.usable_first_pass', 'value': 1344, 'derivation': None, 'renders': ['1344'],
         'receipt': R, 'unit': 'events', 'exploratory': True, 'review': 'withdrawn, see data/corrections.json',
         'context': 'first pass: post-window contained any read, no full-window requirement'},
        {'id': 'x.across_first_pass', 'value': 0.2575, 'derivation': None, 'renders': ['0.2575'],
         'receipt': R, 'unit': 'fraction', 'exploratory': True, 'review': 'withdrawn, see data/corrections.json',
         'context': 'first pass: pooled across analyses rather than by one aggregation'},
        {'id': 'x.events_estimated', 'value': 1590, 'derivation': None, 'renders': ['1590'],
         'receipt': R, 'unit': 'events', 'exploratory': True, 'review': 'withdrawn, see data/corrections.json',
         'context': 'estimate that halved the record count'},
    ]}

    # --- registered tests H1/H2, from their own receipt -----------------------
    h1h2 = json.load(open(os.path.join(ROOT, 'receipts', 'h1h2.json')))
    R2 = 'r.h1h2'
    h1raw = {'h1': h1h2['h1'], 'runs': h1h2['runs']}
    h2raw = {k: h1h2['h2'][k] for k in ('edit_error', 'verify_failed', 'reread', 'reedit')}
    h2raw['runs'] = h1h2['runs']
    CTX_H1 = 'H1 as registered: every compaction boundary against placebo positions in the same runs, 721 runs'
    CTX_H2 = 'H2 as registered: post-edit correction activity per 100 tool calls, 721 runs'
    H = [
        ('h1', 'h1.real', 'raw.h1.real_hits / raw.h1.real_calls * 100', '%.3f', CTX_H1),
        ('h1', 'h1.placebo', 'raw.h1.placebo_hits / raw.h1.placebo_calls * 100', '%.3f', CTX_H1),
        ('h1', 'h1.diff', 'raw.h1.diff', '%.3f', CTX_H1),
        ('h1', 'h1.ci_lo', 'raw.h1.ci_lo', '%.3f', CTX_H1),
        ('h1', 'h1.ci_hi', 'raw.h1.ci_hi', '%.3f', CTX_H1),
        ('h1', 'h1.stratified', 'raw.h1.decile_stratified', '%.3f', CTX_H1),
        ('h2', 'h2.edit_error.real', 'raw.edit_error.real_rate', '%.3f', CTX_H2),
        ('h2', 'h2.edit_error.placebo', 'raw.edit_error.placebo_rate', '%.3f', CTX_H2),
        ('h2', 'h2.edit_error.diff', 'raw.edit_error.diff', '%.3f', CTX_H2),
        ('h2', 'h2.verify_failed.real', 'raw.verify_failed.real_rate', '%.3f', CTX_H2),
        ('h2', 'h2.verify_failed.placebo', 'raw.verify_failed.placebo_rate', '%.3f', CTX_H2),
        ('h2', 'h2.verify_failed.diff', 'raw.verify_failed.diff', '%.3f', CTX_H2),
        ('h2', 'h2.verify_failed.ci_lo', 'raw.verify_failed.ci_lo', '%.3f', CTX_H2),
        ('h2', 'h2.verify_failed.ci_hi', 'raw.verify_failed.ci_hi', '%.3f', CTX_H2),
    ]
    hblocks = {}
    for block, mid, expr, fmt, ctx in H:
        raw = h1raw if block == 'h1' else h2raw
        value = float(eval(expr, {'raw': Dot(raw)}))
        hblocks.setdefault(block, {'block': block,
                                   'title': 'H1 edit without reacquisition' if block == 'h1'
                                            else 'H2 post-edit correction activity',
                                   'receipt': R2, 'raw': raw, 'numbers': []})
        hblocks[block]['numbers'].append({'id': mid, 'value': value, 'derivation': expr,
                                          'renders': [fmt % value], 'receipt': R2,
                                          'unit': 'per 100 tool calls', 'context': ctx})

    order = ['windows', 'conditioned', 'bootstrap', 'compaction_count', 'events']
    doc = {'schema': 'project-22/measurements/1',
           '_doc': ['Generated by scripts/build_measurements.py from receipts/aggregates.json.',
                    'Do not edit by hand: any value typed here would drift from the receipt and the',
                    'measurements layer would fail. Re-run the generator after aggregate.py.'],
           'blocks': [blocks[b] for b in order] + [hblocks['h1'], hblocks['h2'], superseded]}
    json.dump(doc, open(OUT, 'w'), indent=1)
    open(OUT, 'a').write('\n')
    print(f"wrote {OUT}: "
          f"{sum(len(b['numbers']) for b in doc['blocks'])} measurements, "
          f"{len(doc['blocks'])} blocks")


if __name__ == '__main__':
    main()
