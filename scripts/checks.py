#!/usr/bin/env python3
"""Six pre-write checks on the compaction reacquisition result.

1 selection bias         - eligible vs excluded compacted runs
2 file-set size          - does opportunity drive the effect
3 file modification      - raw vs mutation-cleaned reacquisition
4 project dependence     - per-cwd effect + leave-one-project-out
5 placebo boundaries     - matched non-compaction boundaries, same runs
6 event reconciliation   - where the events go
"""
import os, glob, sys, json, collections, random, statistics as st
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rediscovery import extract, ROOT

def fr(turns, lo, hi):
    s = set()
    for i in range(lo, hi):
        for name, key, _ in turns[i]['tool_calls']:
            if key[0] in ('read', 'grep', 'find', 'rg') and key[1]:
                s.add(key[1])
    return s

def mut(turns, lo, hi):
    s = set()
    for i in range(lo, hi):
        s |= turns[i]['mutations']
    return s

def cost(turns, lo, hi):
    t = 0
    for i in range(lo, hi):
        t += len(turns[i]['tool_calls'])
    return t

RUNS = []
EVENTS = []
TOT_EVENTS = 0
SKIP = 0
for path in sorted(glob.glob(os.path.join(ROOT, '*.jsonl'))):
    if os.path.getmtime(path) > __import__('time').time() - 300:
        SKIP += 1
        continue
    try: cwd, turns, comps = extract(path)
    except Exception: continue
    if not comps: continue
    name = os.path.basename(path)
    ct = [i for i, _ in comps]
    TOT_EVENTS += len(comps)
    A = [0, 0]; B = [0, 0]; Braw = [0, 0]; muthit = 0
    for i, tb in comps:
        if i >= 40:
            a = fr(turns, i - 40, i - 20); b = fr(turns, i - 20, i) - mut(turns, i - 40, i - 20)
            if b: A[0] += len(a & b); A[1] += len(b)
        pre = fr(turns, max(0, i - 20), i); postraw = fr(turns, i, min(len(turns), i + 20))
        m = mut(turns, max(0, i - 20), i)
        post = postraw - m
        if postraw - post: muthit += 1
        if post:
            B[0] += len(pre & post); B[1] += len(post)
            Braw[0] += len(pre & postraw); Braw[1] += len(postraw)
            EVENTS.append(dict(run=name, i=i, cwd=cwd or '?', pre=len(pre), post=len(post),
                               ov=len(pre & post), ncomp=len(comps), total=len(turns)))
    RUNS.append(dict(run=name, cwd=cwd or '?', turns=len(turns), comps=len(comps),
                     mpre=A[0], npre=A[1], mpost=B[0], npost=B[1],
                     rawm=Braw[0], rawn=Braw[1], muthit=muthit))

print(f"compacted runs={len(RUNS)}  total compaction events in corpus={TOT_EVENTS}  volatile skipped={SKIP}")

# 1 selection bias -----------------------------------------------------------
elig = [r for r in RUNS if r['npre'] and r['npost']]
excl = [r for r in RUNS if not (r['npre'] and r['npost'])]
def med(v): return st.median(v) if v else None
print(f"\n1 SELECTION: eligible={len(elig)} excluded={len(excl)} ({100*len(elig)/len(RUNS):.1f}% eligible)")
for k, lbl in (('turns', 'turns'), ('comps', 'compactions')):
    print(f"   {lbl:12s} eligible median={med([r[k] for r in elig])}  excluded median={med([r[k] for r in excl])}")
print(f"   eligible share with single compaction={sum(1 for r in elig if r['comps']==1)/len(elig):.2f} "
      f"excluded={sum(1 for r in excl if r['comps']==1)/max(len(excl),1):.2f}")

# 2 file-set size ------------------------------------------------------------
def ranks(v):
    order = sorted(range(len(v)), key=lambda i: v[i]); r = [0] * len(v)
    for p, i in enumerate(order): r[i] = p
    return r
def pearson(x, y):
    n = len(x)
    if n < 3: return None
    mx = sum(x)/n; my = sum(y)/n
    num = sum((a-mx)*(b-my) for a, b in zip(x, y))
    dx = sum((a-mx)**2 for a in x)**.5; dy = sum((b-my)**2 for b in y)**.5
    return num/(dx*dy) if dx and dy else None
print(f"\n2 FILE-SET SIZE: rank-corr(pre_files, overlap_frac) = {pearson(ranks([e['pre'] for e in EVENTS]), ranks([e['ov']/e['post'] for e in EVENTS])):+.3f}  n={len(EVENTS)}")
qs = sorted(EVENTS, key=lambda e: e['pre'])
for k in range(5):
    ch = qs[k*len(qs)//5:(k+1)*len(qs)//5]
    print(f"   pre_files quintile {k+1}: median pre={med([e['pre'] for e in ch])} overlap={sum(e['ov'] for e in ch)/sum(e['post'] for e in ch):.4f}")

# 3 modification -------------------------------------------------------------
print(f"\n3 MODIFICATION: raw across-compaction={sum(r['rawm'] for r in RUNS)/sum(r['rawn'] for r in RUNS):.4f} "
      f"after removing files mutated in the pre-window={sum(r['mpost'] for r in RUNS)/sum(r['npost'] for r in RUNS):.4f}")
print(f"   events where mutation-cleaning removed files: {sum(r['muthit'] for r in RUNS)}")

# 4 project dependence -------------------------------------------------------
print("\n4 PROJECT DEPENDENCE (runs with >=5 eligible runs):")
byc = collections.defaultdict(list)
for r in RUNS:
    if r['npre'] and r['npost']: byc[r['cwd']].append(r)
def eff(rs):
    a = sum(r['mpre'] for r in rs)/max(sum(r['npre'] for r in rs), 1)
    b = sum(r['mpost'] for r in rs)/max(sum(r['npost'] for r in rs), 1)
    return a, b, b - a
rows = sorted(((c, rs) for c, rs in byc.items() if len(rs) >= 5), key=lambda kv: -len(kv[1]))
for c, rs in rows:
    a, b, d = eff(rs)
    print(f"   {c[-34:]:34s} runs={len(rs):3d} base={a:.4f} across={b:.4f} diff={d:+.4f}")
allA, allB, allD = eff([r for rs in byc.values() for r in rs])
print(f"   pooled diff={allD:+.4f}")
for c, rs in rows[:6]:
    rest = [r for r2, rs2 in byc.items() if r2 != c for r in rs2 if r['npre'] and r['npost']]
    print(f"   leave-out {c[-28:]:28s} diff={eff(rest)[2]:+.4f}")

# 5 placebo boundaries -------------------------------------------------------
print("\n5 PLACEBO BOUNDARIES (same runs, no compaction within +/-60 turns, march maturity deciles):")
plac = collections.defaultdict(list); real = collections.defaultdict(list)
for path in sorted(glob.glob(os.path.join(ROOT, '*.jsonl'))):
    if os.path.getmtime(path) > __import__('time').time() - 300: continue
    try: cwd, turns, comps = extract(path)
    except Exception: continue
    if not comps or len(turns) < 80: continue
    ct = [i for i, _ in comps]
    for i, _tb in comps:
        dec = int(20 * i / max(len(turns), 1))
        pre = fr(turns, max(0, i-20), i); post = fr(turns, i, min(len(turns), i+20)) - mut(turns, max(0, i-20), i)
        if post: real[dec].append((len(pre & post), len(post)))
    for p in range(20, len(turns) - 20, 5):
        if any(abs(p - i) <= 60 for i in ct): continue
        dec = int(20 * p / max(len(turns), 1))
        pre = fr(turns, p-20, p); post = fr(turns, p, p+20) - mut(turns, p-20, p)
        if post: plac[dec].append((len(pre & post), len(post)))
rd = sum(a for v in real.values() for a, _ in v)/max(sum(b for v in real.values() for _, b in v), 1)
pd = sum(a for v in plac.values() for a, _ in v)/max(sum(b for v in plac.values() for _, b in v), 1)
print(f"   real compaction boundaries: {rd:.4f} (n={sum(len(v) for v in real.values())})")
print(f"   placebo boundaries (matched by maturity decile): {pd:.4f} (n={sum(len(v) for v in plac.values())})")
dec_rows = []
for d in sorted(set(real) & set(plac)):
    rn = sum(b for _, b in real[d]); pn = sum(b for _, b in plac[d])
    if rn and pn:
        dec_rows.append((d, sum(a for a, _ in real[d])/rn, sum(a for a, _ in plac[d])/pn, rn, pn))
for d, r_, p_, rn, pn in dec_rows[:10]:
    print(f"   decile {d:2d} real={r_:.3f} (n={rn})  placebo={p_:.3f} (n={pn})  diff={r_-p_:+.3f}")

# 6 reconciliation -----------------------------------------------------------
within20 = sum(1 for e in EVENTS if e['i'] + 20 > e['total'])
print(f"\n6 EVENTS: corpus total={TOT_EVENTS}; with a populated post-window={len(EVENTS)}; "
      f"dropped because <20 turns remained={within20}; no reads in post window={TOT_EVENTS - len(EVENTS) - within20}")
