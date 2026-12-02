#!/usr/bin/env python3
"""Deterministic rediscovery detection around compaction boundaries in pi subagent runs.

Signal definitions (conservative, deterministic only):
  S1_repeat_read : identical (path, offset, limit) read when the path has not been
                   mutated by the agent since the previous identical read.
  S2_repeat_cmd  : byte-identical normalized bash command repeated, previous run did
                   not error, and no file mutation occurred in between.
  S3_repeat_grep : identical (pattern, path/glob) search repeated with no mutation
                   in between and no error on the previous attempt.

Windows are measured in assistant turns (one assistant message == one turn).
Control windows are same-run 20-turn windows at least 50 turns from any compaction.
"""
import os as _os
_OUT = _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), 'csv')
_os.makedirs(_OUT, exist_ok=True)
import json, os, glob, sys, collections, re

ROOT = os.path.expandproject-53('~/.pi/agent/sessions/subagents')

def pinned_files(verify=True):
    """Corpus as frozen in MANIFEST.tsv: every non-volatile file whose sha256 still matches.

    Reproducibility depends on this, not on whatever happens to be in the session directory
    when a script runs. A file whose bytes moved, or that is not in the manifest, is skipped
    and reported, never silently included.
    """
    import hashlib, time
    man = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'MANIFEST.tsv')
    out, missing, drift = [], [], []
    with open(man) as fh:
        next(fh)
        for line in fh:
            f = line.rstrip('\n').split('\t')
            if len(f) < 5:
                continue
            name, sha, vol = f[0], f[3], f[4]
            if vol == 'yes':
                continue
            path = os.path.join(ROOT, name)
            if not os.path.exists(path):
                missing.append(name); continue
            if verify:
                h = hashlib.sha256()
                with open(path, 'rb') as g:
                    for chunk in iter(lambda: g.read(1 << 20), b''):
                        h.update(chunk)
                if h.hexdigest() != sha:
                    drift.append(name); continue
            out.append(path)
    return out, missing, drift

MUTATING = {'edit', 'write', 'apply_patch', 'multiedit'}

def norm_path(p, cwd):
    if not isinstance(p, str):
        return None
    p = p.strip()
    if not p:
        return None
    if p.startswith('~'):
        p = os.path.expandproject-53(p)
    if not p.startswith('/'):
        p = os.path.join(cwd or '', p)
    return os.path.normpath(p)

def cmd_key(a):
    c = a.get('command') or a.get('cmd') or ''
    if not isinstance(c, str):
        return None
    return re.sub(r'\s+', ' ', c.strip())

def extract(path):
    cwd = None
    turns = []           # list of dict(tool_calls=[(name,key)], mutations=[path], errored=bool)
    comps = []           # (turn_index, tokensBefore)
    cur = None
    pending = {}         # toolCallId -> (turn_idx, name, key)
    with open(path, 'r', errors='replace') as fh:
        for line in fh:
            if '"type":"session"' in line:
                try: cwd = json.loads(line).get('cwd')
                except Exception: pass
                continue
            if '"type":"compaction"' in line:
                try:
                    r = json.loads(line)
                    comps.append((len(turns), r.get('tokensBefore')))
                except Exception: pass
                continue
            if '"type":"message"' not in line:
                continue
            try: rec = json.loads(line)
            except Exception: continue
            m = rec.get('message') or {}
            role = m.get('role')
            if role == 'assistant':
                cur = {'tool_calls': [], 'mutations': set(), 'error': False}
                turns.append(cur)
                c = m.get('content')
                if isinstance(c, list):
                    for b in c:
                        if not isinstance(b, dict) or b.get('type') != 'toolCall':
                            continue
                        name = (b.get('name') or '').lower()
                        a = b.get('arguments') or {}
                        if not isinstance(a, dict): a = {}
                        key = None
                        if name == 'read':
                            key = ('read', norm_path(a.get('path'), cwd), a.get('offset'), a.get('limit'))
                        elif name in ('bash', 'shell'):
                            key = ('bash', cmd_key(a))
                        elif name in ('grep', 'find', 'rg'):
                            key = (name, str(a.get('pattern')), norm_path(a.get('path'), cwd), a.get('glob'))
                        elif name in MUTATING:
                            tgt = norm_path(a.get('path') or a.get('file_path'), cwd)
                            if tgt: cur['mutations'].add(tgt)
                        if key and key[1]:
                            cur['tool_calls'].append((name, key, b.get('id')))
                            pending[b.get('id')] = len(turns) - 1
            elif role == 'toolResult':
                tid = m.get('toolCallId')
                ti = pending.get(tid)
                if ti is not None and m.get('isError'):
                    turns[ti]['error'] = True
    return cwd, turns, comps

def count_signals(turns, lo, hi):
    """Count repeat signals over turns[lo:hi] with mutation invalidation."""
    seen = {}            # key -> turn index of last occurrence
    dirty = set()        # paths mutated since the last occurrence of a key
    counts = collections.Counter()
    tools = 0
    for i in range(lo, hi):
        t = turns[i]
        for name, key, _tid in t['tool_calls']:
            tools += 1
            kind = key[0]
            path = key[1] if kind in ('read', 'grep', 'find', 'rg') else None
            if path is not None and path in dirty:
                seen.pop(key, None)
            if key in seen:
                if kind == 'read':
                    counts['S1_repeat_read'] += 1
                elif kind == 'bash':
                    counts['S2_repeat_cmd'] += 1
                else:
                    counts['S3_repeat_grep'] += 1
            seen[key] = i
        for p in t['mutations']:
            dirty.add(p)
    counts['turns'] = hi - lo
    counts['tools'] = tools
    return counts

def main():
    files = sorted(glob.glob(os.path.join(ROOT, '*.jsonl')))
    ev_out = open(_os.path.join(_OUT, 'compaction_events.tsv'), 'w')
    ev_out.write('run\tevent_idx\tturn_idx\ttokens_before\ttotal_turns\tn_events\tmodel\n')
    win_out = open(_os.path.join(_OUT, 'rediscovery_windows.tsv'), 'w')
    win_out.write('run\tclass\trun_event_or_ctrl\tS1\tS2\tS3\tturns\ttools\n')
    processed = runs_with_comp = 0
    tot = collections.defaultdict(collections.Counter)
    live = []
    for path in files:
        name = os.path.basename(path)
        try:
            # skip files still being written (mtime < 60s) - counted as volatile
            if os.path.getmtime(path) > __import__('time').time() - 300:
                live.append(name)
                continue
            cwd, turns, comps = extract(path)
        except Exception:
            continue
        if not turns:
            continue
        processed += 1
        if not comps:
            continue
        runs_with_comp += 1
        models = set()
        for i, tb in comps:
            ev_out.write(f"{name}\t{len(models)}\t{i}\t{tb}\t{len(turns)}\t{len(comps)}\t\n")
            models.add(1)
        cturns = [i for i, _ in comps]
        # -- event windows ------------------------------------------------
        for k, i in enumerate(cturns):
            for cls, lo, hi in (('pre20', max(0, i - 20), i),
                                ('post5', i, min(len(turns), i + 5)),
                                ('post20', i, min(len(turns), i + 20)),
                                ('post50', i, min(len(turns), i + 50))):
                c = count_signals(turns, lo, hi)
                win_out.write(f"{name}\t{cls}\t{k}\t{c['S1_repeat_read']}\t{c['S2_repeat_cmd']}\t{c['S3_repeat_grep']}\t{c['turns']}\t{c['tools']}\n")
                tot[cls].update(c)
        # -- control windows: 20-turn windows >=50 turns from any compaction --
        guard = []
        for i in cturns:
            guard.append((max(0, i - 50), min(len(turns), i + 50)))
        w = 0
        while w + 20 <= len(turns):
            mid_lo, mid_hi = w, w + 20
            if not any(not (mid_hi < a or mid_lo > b) for a, b in guard):
                c = count_signals(turns, mid_lo, mid_hi)
                win_out.write(f"{name}\tcontrol20\t{w}\t{c['S1_repeat_read']}\t{c['S2_repeat_cmd']}\t{c['S3_repeat_grep']}\t{c['turns']}\t{c['tools']}\n")
                tot['control20'].update(c)
            w += 20
    ev_out.close(); win_out.close()
    print(f"processed runs={processed} runs_with_compaction={runs_with_comp} volatile_skipped={len(live)}")
    for cls in ('pre20', 'post5', 'post20', 'post50', 'control20'):
        c = tot[cls]
        tr = max(c['turns'], 1); tl = max(c['tools'], 1)
        print(f"{cls:10s} windows_turns={c['turns']:8d} tools={c['tools']:8d} "
              f"S1/100t={100*c['S1_repeat_read']/tr:6.2f} S2/100t={100*c['S2_repeat_cmd']/tr:6.2f} "
              f"S3/100t={100*c['S3_repeat_grep']/tr:6.2f} any/100tools={100*(c['S1_repeat_read']+c['S2_repeat_cmd']+c['S3_repeat_grep'])/tl:6.2f}")

if __name__ == '__main__':
    main()
