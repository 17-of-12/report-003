#!/usr/bin/env python3
"""Reacquisition after compaction: fraction of files read in a window that the agent
had already read in the immediately preceding window of the same length.

  overlap = |files_read(post) & files_read(pre)| / |files_read(post)|

For a compaction event: pre window = 20 turns before it, post = next 20 turns.
Baseline: every adjacent 20-turn window pair that is >=50 turns from any compaction,
same run. A high post-compaction overlap means the agent is re-reading material it
already had; the baseline says how much of that is ordinary work.
"""
import os as _os
_OUT = _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), 'csv')
_os.makedirs(_OUT, exist_ok=True)
import json, os, glob, collections, sys
sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from rediscovery import extract, ROOT

def files_read(turns, lo, hi):
    s = set()
    for i in range(lo, hi):
        for name, key, _ in turns[i]['tool_calls']:
            if key[0] in ('read', 'grep', 'find', 'rg') and key[1]:
                s.add(key[1])
        for name, key, _ in turns[i]['tool_calls']:
            if key[0] in ('edit', 'write') and key[1]:
                s.discard(key[1]) if False else None
    return s

def mutated(turns, lo, hi):
    s = set()
    for i in range(lo, hi):
        s |= turns[i]['mutations']
    return s

def main():
    ev = open(_os.path.join(_OUT, 'reacq_events.tsv'), 'w')
    ev.write('run\tevent\ttokens_before\tpre_files\tpost_files\toverlap\tfrac\tpost_new\n')
    bl = open(_os.path.join(_OUT, 'reacq_baseline.tsv'), 'w')
    bl.write('run\twindow\tpre_files\tpost_files\toverlap\tfrac\n')
    agg_ev = collections.Counter(); agg_bl = collections.Counter()
    per_event = collections.defaultdict(list)
    events = 0
    for path in sorted(glob.glob(os.path.join(ROOT, '*.jsonl'))):
        if os.path.getmtime(path) > __import__('time').time() - 300:
            continue
        try: cwd, turns, comps = extract(path)
        except Exception: continue
        if not comps or len(turns) < 10: continue
        name = os.path.basename(path)
        ct = [i for i, _ in comps]
        for k, (i, tb) in enumerate(comps):
            pre = files_read(turns, max(0, i - 20), i)
            post = files_read(turns, i, min(len(turns), i + 20))
            mut = mutated(turns, max(0, i - 20), i)
            post -= mut
            if not post: continue
            ov = len(pre & post)
            ev.write(f"{name}\t{k}\t{tb}\t{len(pre)}\t{len(post)}\t{ov}\t{ov/len(post):.3f}\t{len(post-pre)}\n")
            agg_ev['pre'] += len(pre); agg_ev['post'] += len(post); agg_ev['ov'] += ov; agg_ev['n'] += 1
            per_event[name].append((k, ov / len(post)))
            events += 1
        guard = [(max(0, i - 50), min(len(turns), i + 50)) for i in ct]
        w = 0
        while w + 40 <= len(turns):
            if not any(not (w + 40 < a or w > b) for a, b in guard):
                a1 = files_read(turns, w, w + 20); a2 = files_read(turns, w + 20, w + 40)
                mut = mutated(turns, w, w + 20); a2 -= mut
                if a2:
                    ov = len(a1 & a2)
                    bl.write(f"{name}\t{w}\t{len(a1)}\t{len(a2)}\t{ov}\t{ov/len(a2):.3f}\n")
                    agg_bl['pre'] += len(a1); agg_bl['post'] += len(a2); agg_bl['ov'] += ov; agg_bl['n'] += 1
            w += 20
    ev.close(); bl.close()
    for label, a in (('COMPACTION POST-20 vs PRE-20', agg_ev), ('BASELINE ADJACENT WINDOWS', agg_bl)):
        if a['post']:
            print(f"{label}: n={a['n']} pre_files={a['pre']} post_files={a['post']} "
                  f"overlap={a['ov']} frac_of_post={a['ov']/a['post']:.4f}")
    top = sorted(per_event.items(), key=lambda kv: -len(kv[1]))[:3]
    for name, series in top:
        xs = [f for _, f in series]
        print(f"  {name[:28]}: events={len(xs)} frac mean={sum(xs)/len(xs):.3f} first3={['%.2f'%v for v in xs[:3]]} last3={['%.2f'%v for v in xs[-3:]]}")

if __name__ == '__main__':
    main()
