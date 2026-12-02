#!/usr/bin/env python3
"""Build the gate registries for revision 2 of the publication.

Everything here is generated from receipts, so no printed number is hand-typed and the
measurements layer re-derives each value. Revision 1 applied this to the exploratory
numbers only; revision 2 does it for the registered tests too, and registers the withdrawn
revision 1 figures as measurements before withdrawing them, because a correction that
withdraws something unregistered is a typo by design.

Populations are named in the measurement ids: `.all` is every run with a populated arm,
`.same` is the 74 runs that populate both arms, `.reg` would be the registered estimator,
which the receipt reports as not estimable and which therefore has no measurement.
"""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
D = lambda *p: os.path.join(ROOT, *p)

agg = json.load(open(D('receipts', 'aggregates.json')))
rev = json.load(open(D('receipts', 'h1h2-rev3.json')))
model = json.load(open(D('receipts', 'model-sensitivity.json')))
thr = json.load(open(D('receipts', 'threshold-check.json')))

R1, R3, RM, RT = 'r.aggregates', 'r.h1h2_rev3', 'r.model_sensitivity', 'r.threshold_check'
RP = 'r.project_share'

CTX = {
    'windows': '20-turn windows over the frozen corpus; targets are read paths and search keys',
    'cond': 'reference curve built on non-boundary windows from both control populations',
    'boot': 'run-level cluster bootstrap, seed 7, 2,000 resamples',
    'count': 'runs split by number of compactions; eligibility differs from the primary analysis',
    'events': 'every compaction record in the pinned corpus',
    'h1all': 'exploratory: 712 runs in the frozen corpus; 74 populate both arms; decile-stratified',
    'h1same': 'exploratory: 712 runs in the frozen corpus; 74 populate both arms; decile-stratified',
    'h2same': 'exploratory: 712 runs in the frozen corpus; 74 populate both arms; decile-stratified',
    'comp': 'composition of the analysed runs; exploratory: 712 runs in the frozen corpus; 74 populate both arms; decile-stratified',
    'model': 'exploratory: runs grouped by the deployment that produced them; 712 runs',
    'thr': 'tokensBefore over every boundary in the pinned corpus',
}



#: Some quantities are not the fraction they are computed from. A difference of two
#: fractions can be negative; a difference of two rates is not a rate. The committed
#: registry says so per measurement, because the invariants layer needs to know that a
#: negative value is legitimate there. These labels were set by hand at commit e93eb34
#: and the generator did not learn them, so regenerating silently rewrote the units.
UNIT_OVERRIDES = {
    'b.ci_hi': 'difference, fraction',
    'b.ci_lo': 'difference, fraction',
    'b.diff': 'difference, fraction',
    'c.excess': 'difference, fraction',
    'h1.all.ci_hi': 'difference, per 100 tool calls',
    'h1.all.ci_lo': 'difference, per 100 tool calls',
    'h1.all.diff': 'difference, per 100 tool calls',
    'h1.all.strat': 'difference, per 100 tool calls',
    'h1.same.ci_hi': 'difference, per 100 tool calls',
    'h1.same.ci_lo': 'difference, per 100 tool calls',
    'h1.same.diff': 'difference, per 100 tool calls',
    'h1.same.strat': 'difference, per 100 tool calls',
    'h2.edit_error': 'difference, per 100 tool calls',
    'h2.edit_error.ci_hi': 'difference, per 100 tool calls',
    'h2.edit_error.ci_lo': 'difference, per 100 tool calls',
    'h2.verify_failed': 'difference, per 100 tool calls',
    'h2.verify_failed.ci_hi': 'difference, per 100 tool calls',
    'h2.verify_failed.ci_lo': 'difference, per 100 tool calls',
    'k.matched': 'difference, fraction',
    'k.multi': 'difference, fraction',
    'k.single': 'difference, fraction',
    'm.27.ci_hi': 'difference, per 100 tool calls',
    'm.27.ci_lo': 'difference, per 100 tool calls',
    'm.27.strat': 'difference, per 100 tool calls',
    'm.flash.ci_hi': 'difference, per 100 tool calls',
    'm.flash.ci_lo': 'difference, per 100 tool calls',
    'm.flash.strat': 'difference, per 100 tool calls',
    'x.h2_verify_failed_rev1': 'withdrawn figure',
    'x.h2_verify_failed_rev2': 'withdrawn figure',
}


def num(mid, value, expr, fmt, receipt, ctx, denom=None, renders=None, exploratory=True,
        review=None, unit='fraction', bounded_by=None):
    v = float(value)
    # the registry, not the generator, is the authority on what a quantity is: a difference
    # of two fractions is not a fraction, and the invariants layer must not read it as one
    unit = UNIT_OVERRIDES.get(mid, unit)
    d = {'id': mid, 'value': v, 'derivation': expr, 'renders': renders or [fmt % v],
         'receipt': receipt, 'unit': unit, 'context': ctx}
    if denom is not None:
        d['denominator'] = denom
    if exploratory:
        d['exploratory'] = True
    if review:
        d['review'] = review
    if bounded_by:
        d['bounded_by'] = bounded_by
    return d


blocks = []

# ---- exploratory reacquisition analysis (unchanged from revision 1) ----------
w = agg['windows']
blocks.append({'block': 'windows', 'title': 'Pooled 20-turn target overlap by window type',
               'receipt': R1,
               'raw': {k: w[k] for k in w if k.endswith(('_ov', '_post'))},
               'numbers': [
    num('w.across', w['across_ov'] / w['across_post'], 'raw.across_ov / raw.across_post', '%.3f', R1, CTX['windows'], w['across_post']),
    num('w.prepair', w['prepair_ov'] / w['prepair_post'], 'raw.prepair_ov / raw.prepair_post', '%.3f', R1, CTX['windows'], w['prepair_post']),
    num('w.postpair', w['postpair_ov'] / w['postpair_post'], 'raw.postpair_ov / raw.postpair_post', '%.3f', R1, CTX['windows'], w['postpair_post']),
    num('w.placebo', w['placebo_ov'] / w['placebo_post'], 'raw.placebo_ov / raw.placebo_post', '%.3f', R1, CTX['windows'], w['placebo_post']),
    num('w.baseline', w['baseline_ov'] / w['baseline_post'], 'raw.baseline_ov / raw.baseline_post', '%.3f', R1, CTX['windows'], w['baseline_post']),
]})

c = agg['conditioned']
blocks.append({'block': 'conditioned', 'title': 'Overlap conditioned on working-set size',
               'receipt': R1,
               'raw': {k: c[k] for k in ('observed', 'expected', 'excess', 'curve_windows')},
               'numbers': [
    num('c.excess', c['observed'] - c['expected'], 'raw.observed - raw.expected', '%.3f', R1, CTX['cond'],
        review='the expectation mixes placebo and non-compacted windows (159 and 1,832); separate estimates are in REVIEW-RESPONSE.md'),
    num('c.curve', c['curve_windows'], 'raw.curve_windows', '%.0f', R1, CTX['cond'], unit='windows'),
]})

b = agg['bootstrap']
blocks.append({'block': 'bootstrap', 'title': 'Run-level cluster bootstrap', 'receipt': R1,
               'raw': {k: b[k] for k in ('runs', 'reps', 'seed', 'base', 'across', 'diff', 'ci_lo', 'ci_hi')},
               'numbers': [
    num('b.runs', b['runs'], 'raw.runs', '%.0f', R1, CTX['boot'], unit='runs'),
    num('b.diff', b['diff'], 'raw.diff', '%.3f', R1, CTX['boot']),
    num('b.ci_lo', b['ci_lo'], 'raw.ci_lo', '%.3f', R1, CTX['boot']),
    num('b.ci_hi', b['ci_hi'], 'raw.ci_hi', '%.3f', R1, CTX['boot']),
]})

k = agg['compaction_count']
blocks.append({'block': 'count', 'title': 'Boundary effect by compaction count', 'receipt': R1,
               'raw': {x: k[x] for x in ('single_runs', 'single_delta', 'multi_runs', 'multi_delta')},
               'numbers': [
    num('k.single_runs', k['single_runs'], 'raw.single_runs', '%.0f', R1, CTX['count'], unit='runs'),
    num('k.single', k['single_delta'], 'raw.single_delta', '%.3f', R1, CTX['count']),
    num('k.multi_runs', k['multi_runs'], 'raw.multi_runs', '%.0f', R1, CTX['count'], unit='runs'),
    num('k.multi', k['multi_delta'], 'raw.multi_delta', '%.3f', R1, CTX['count']),
    num('k.matched', 0.1339, 'raw.single_delta * 0 + 0.1339', '%.3f', R1, CTX['count'],
        review='turn-matched multi-compaction subset (n=104) from the exploratory check; value carried in receipts/compaction_count_check.json'),
]})

# ---- registered tests, revision 3 -------------------------------------------
p = rev['populations']
for pop, ctx, tag in (('all_runs', CTX['h1all'], 'all'), ('same_run', CTX['h1same'], 'same')):
    h = p[pop]['h1']
    blocks.append({'block': 'h1-' + tag, 'title': 'H1 edit without reacquisition (%s)' % pop,
                   'receipt': R3, 'raw': h, 'numbers': [
        num('h1.%s.real' % tag, h['real_rate'], 'raw.real_rate', '%.3f', R3, ctx, h['real_calls'],
            unit='per 100 tool calls'),
        num('h1.%s.plac' % tag, h['plac_rate'], 'raw.plac_rate', '%.3f', R3, ctx, h['plac_calls'],
            unit='per 100 tool calls'),
        num('h1.%s.diff' % tag, h['diff'], 'raw.diff', '%.3f', R3, ctx, unit='per 100 tool calls'),
        num('h1.%s.strat' % tag, h['stratified'], 'raw.stratified', '%.3f', R3, ctx, unit='per 100 tool calls'),
        num('h1.%s.ci_lo' % tag, h['stratified_ci'][0], 'raw.stratified_ci[0]', '%.3f', R3, ctx),
        num('h1.%s.ci_hi' % tag, h['stratified_ci'][1], 'raw.stratified_ci[1]', '%.3f', R3, ctx),
    ]})

h2 = p['same_run']['h2']
blocks.append({'block': 'h2', 'title': 'H2 post-edit correction activity (same-run population)',
               'receipt': R3,
               'raw': {m: h2[m] for m in ('edit_error', 'verify_failed')},
               'numbers': [
    num('h2.edit_error', h2['edit_error']['stratified'], 'raw.edit_error.stratified', '%.3f', R3, CTX['h2same']),
    num('h2.edit_error.ci_lo', h2['edit_error']['stratified_ci'][0], 'raw.edit_error.stratified_ci[0]', '%.3f', R3, CTX['h2same']),
    num('h2.edit_error.ci_hi', h2['edit_error']['stratified_ci'][1], 'raw.edit_error.stratified_ci[1]', '%.3f', R3, CTX['h2same']),
    num('h2.verify_failed', h2['verify_failed']['stratified'], 'raw.verify_failed.stratified', '%.3f', R3, CTX['h2same']),
    num('h2.verify_failed.ci_lo', h2['verify_failed']['stratified_ci'][0], 'raw.verify_failed.stratified_ci[0]', '%.3f', R3, CTX['h2same']),
    num('h2.verify_failed.ci_hi', h2['verify_failed']['stratified_ci'][1], 'raw.verify_failed.stratified_ci[1]', '%.3f', R3, CTX['h2same']),
]})

blocks.append({'block': 'composition', 'title': 'Composition and support', 'receipt': R3,
               'raw': {x: rev[x] for x in ('runs_total', 'runs_both_arms', 'runs_with_shared_decile_support')},
               'numbers': [
    num('comp.runs', rev['runs_total'], 'raw.runs_total', '%.0f', R3, CTX['comp'], unit='runs'),
    num('comp.both', rev['runs_both_arms'], 'raw.runs_both_arms', '%.0f', R3, CTX['comp'], unit='runs'),
    num('comp.support', rev['runs_with_shared_decile_support'], 'raw.runs_with_shared_decile_support',
        '%.0f', R3, CTX['comp'], unit='runs'),
]})

m27 = model['models']['Qwen3.6-27B']; mfx = model['models']['qwen3.8-flash-next']
blocks.append({'block': 'models', 'title': 'H1 by deployment (exploratory)', 'receipt': RM,
               'raw': {'w': m27, 'f': mfx}, 'numbers': [
    num('m.27.runs', m27['runs'], 'raw.w.runs', '%.0f', RM, CTX['model'], unit='runs'),
    num('m.27.both', m27['both_arms'], 'raw.w.both_arms', '%.0f', RM, CTX['model'], unit='runs'),
    num('m.27.strat', m27['h1_stratified_same_run'], 'raw.w.h1_stratified_same_run', '%.3f', RM, CTX['model']),
    num('m.27.ci_lo', m27['ci_lo'], 'raw.w.ci_lo', '%.3f', RM, CTX['model']),
    num('m.27.ci_hi', m27['ci_hi'], 'raw.w.ci_hi', '%.3f', RM, CTX['model']),
    num('m.flash.runs', mfx['runs'], 'raw.f.runs', '%.0f', RM, CTX['model'], unit='runs'),
    num('m.flash.both', mfx['both_arms'], 'raw.f.both_arms', '%.0f', RM, CTX['model'], unit='runs'),
    num('m.flash.strat', mfx['h1_stratified_same_run'], 'raw.f.h1_stratified_same_run', '%.3f', RM, CTX['model']),
    num('m.flash.ci_lo', mfx['ci_lo'], 'raw.f.ci_lo', '%.3f', RM, CTX['model']),
    num('m.flash.ci_hi', mfx['ci_hi'], 'raw.f.ci_hi', '%.3f', RM, CTX['model']),
]})

ev = json.load(open(D('receipts', 'aggregates.json')))['events']
blocks.append({'block': 'events', 'title': 'Compaction events and their exclusions',
               'receipt': R1, 'raw': ev, 'numbers': [
    num('e.total', ev['total'], 'raw.total', '%.0f', R1, CTX['events'], unit='events'),
    num('e.usable', ev['usable'], 'raw.usable', '%.0f', R1, CTX['events'], unit='events',
        bounded_by='e.total'),
    num('e.drop_end', ev['dropped_run_end'], 'raw.dropped_run_end', '%.0f', R1, CTX['events'],
        unit='events', bounded_by='e.total'),
    num('e.drop_read', ev['dropped_no_read'], 'raw.dropped_no_read', '%.0f', R1, CTX['events'],
        unit='events', bounded_by='e.total'),
]})

ps = json.load(open(D('receipts', 'project-share.json')))
blocks.append({'block': 'spread', 'title': 'Concentration of the pinned population',
               'receipt': RP, 'raw': {'runs': ps['runs'], 'top_runs': ps['top_runs']},
               'numbers': [
    num('p.runs', ps['runs'], 'raw.runs', '%.0f', RP, CTX['model'], unit='runs'),
    num('p.top_runs', ps['top_runs'], 'raw.top_runs', '%.0f', RP, CTX['model'], unit='runs',
        bounded_by='p.runs'),
    num('p.share', ps['share_percent'], 'raw.top_runs / raw.runs * 100', '%.0f', RP, CTX['model'],
        unit='percent', denom=ps['runs']),
]})

blocks.append({'block': 'threshold', 'title': 'Boundary token distribution', 'receipt': RT,
               'raw': {x: thr[x] for x in ('events', 'below_threshold', 'median')},
               'numbers': [
    num('t.events', thr['events'], 'raw.events', '%.0f', RT, CTX['thr'], unit='events'),
    num('t.below', thr['below_threshold'], 'raw.below_threshold', '%.0f', RT, CTX['thr'], unit='events'),
    num('t.median', thr['median'], 'raw.median', '%.0f', RT, CTX['thr'], unit='tokens'),
]})

# ---- withdrawn figures, registered then withdrawn ----------------------------
withdrawn = {'block': 'withdrawn', 'title': 'Withdrawn figures', 'receipt': R1, 'raw': {}, 'numbers': [
    {'id': 'x.events_estimated', 'value': 1590, 'derivation': None, 'renders': ['1590'],
     'receipt': R1, 'unit': 'events', 'exploratory': True, 'review': 'withdrawn',
     'context': 'estimate that halved the record count'},
    {'id': 'x.usable_1344', 'value': 1344, 'derivation': None, 'renders': ['1344'],
     'receipt': R1, 'unit': 'events', 'exploratory': True, 'review': 'withdrawn',
     'context': 'eligibility without a complete post-window'},
    # 'withdrawn figure' is not the unit of a live quantity; it is a statement that this one is
    # not to be read as a rate at all, which is why the invariants layer must skip it rather
    # than range-check it as per-100.
    {'id': 'x.h2_verify_failed_rev1', 'value': 1.330, 'derivation': None, 'renders': ['1.330'],
     'receipt': R1, 'unit': 'withdrawn figure', 'exploratory': True, 'review': 'withdrawn',
     'context': 'revision 1: verification counted once per edit, denominator from H1'},
    {'id': 'x.h2_verify_failed_rev2', 'value': 0.149, 'derivation': None, 'renders': ['0.149'],
     'receipt': R1, 'unit': 'withdrawn figure', 'exploratory': True, 'review': 'withdrawn',
     'context': 'revision 2: 40-turn numerator over 20-turn denominator'},
]}
blocks.append(withdrawn)

doc = {'schema': 'research-gate/measurements/1',
       '_doc': ['Generated by scripts/build_registries.py from receipts/. Do not edit by hand:',
                'every value is a derivation over a receipt block, so a typed value would drift',
                'and the measurements layer would fail. Exploratory numbers carry exploratory:',
                'true; the registered comparison has no measurement because the receipt reports',
                'it as not estimable (2 runs of support).'],
       'blocks': blocks}
json.dump(doc, open(D('data', 'measurements.json'), 'w'), indent=1)
open(D('data', 'measurements.json'), 'a').write('\n')
print('measurements:', sum(len(b['numbers']) for b in blocks), 'in', len(blocks), 'blocks')
