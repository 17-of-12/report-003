#!/usr/bin/env python3
"""Does environmental friction / brief quality co-vary with the size of the
compaction-boundary reacquisition effect, per run?

Per compacted run:
  brief features        - length, explicit paths, read-first list, acceptance
                          criteria, verification commands, inlined skill markers
  realized friction     - tool error rate, repeated failed commands, distinct
                          command families, distinct targets, turns
  delta                 - across-boundary reacquisition minus matched pre-pair
                          reacquisition, pooled within the run

Outputs csv/friction_runs.tsv and prints Spearman correlations, tercile
comparison and a run-level bootstrap of the high-vs-low friction difference.
"""
import os, glob, re, sys, csv, random, collections, statistics as st

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rediscovery import pinned_files  # noqa: E402

ROOT = os.path.expandproject-53('~/.pi/agent/sessions/subagents')
MUT = {'edit', 'write', 'apply_patch', 'multiedit'}
VERIFY_RE = re.compile(r'\b(test|pytest|make|build|cargo|go test|npm|node experiment|lean|verify|proof|gate)\b', re.I)
FAMILY_RE = re.compile(r'^\s*(?:cd\s+\S+\s*&&\s*)?([a-z0-9_./-]+)')


def norm_cmd(a):
    c = a.get('command') or ''
    return re.sub(r'\s+', ' ', c.strip()) if isinstance(c, str) else ''


def brief_features(text):
    t = text or ''
    return dict(
        brief_len=len(t),
        brief_paths=len(re.findall(r'(?:/home/|~/)[\w./-]{4,}', t)),
        brief_read_first=1 if re.search(r'read first|in this order|start by reading', t, re.I) else 0,
        brief_acceptance=1 if re.search(r'acceptance|definition of done|success criteria|must pass', t, re.I) else 0,
        brief_verify=1 if re.search(r'\b(test|pytest|make check|verify|verification|npm test|gate)\b', t, re.I) else 0,
        brief_skill=1 if re.search(r'^##\s+\w+', t, re.M) and re.search(r'operating rules|instructions|workflow', t, re.I) else 0,
        brief_numbered=len(re.findall(r'^\s*\d+[.)]\s', t, re.M)),
    )


def scan(path):
    cwd = None
    turns = []
    comps = []
    brief = None
    pending = {}
    failed_cmds = collections.Counter()
    with open(path, 'r', errors='replace') as fh:
        for line in fh:
            if '"type":"session"' in line:
                try: cwd = __import__('json').loads(line).get('cwd')
                except Exception: pass
                continue
            if '"type":"compaction"' in line:
                try: comps.append((len(turns), __import__('json').loads(line).get('tokensBefore')))
                except Exception: pass
                continue
            if '"type":"message"' not in line:
                continue
            try: rec = __import__('json').loads(line)
            except Exception: continue
            m = rec.get('message') or {}
            r = m.get('role')
            if r == 'project-53' and brief is None:
                c = m.get('content')
                brief = c if isinstance(c, str) else __import__('json').dumps(c)
                continue
            if r == 'assistant':
                cur = {'calls': [], 'mut': set(), 'err': False, 'verify': 0}
                turns.append(cur)
                c = m.get('content')
                if isinstance(c, list):
                    for b in c:
                        if not isinstance(b, dict) or b.get('type') != 'toolCall':
                            continue
                        nm = (b.get('name') or '').lower()
                        a = b.get('arguments') or {}
                        if not isinstance(a, dict): a = {}
                        key = None
                        if nm in ('read', 'grep', 'find', 'rg', 'ls'):
                            key = a.get('path') or a.get('pattern')
                        elif nm in ('bash', 'shell'):
                            cmd = norm_cmd(a)
                            key = cmd
                            if VERIFY_RE.search(cmd): cur['verify'] += 1
                        elif nm in MUT:
                            p = a.get('path') or a.get('file_path')
                            if isinstance(p, str):
                                turns[-1]['mut'].add(os.path.normpath(p if p.startswith('/') else os.path.join(cwd or '', p)))
                        if isinstance(key, str) and key:
                            cur['calls'].append((nm, key))
                            pending[b.get('id')] = len(turns) - 1
            elif r == 'toolResult':
                ti = pending.get(m.get('toolCallId'))
                if ti is not None and m.get('isError'):
                    turns[ti]['err'] = True
                    for nm, key in turns[ti]['calls']:
                        if nm in ('bash', 'shell'): failed_cmds[key] += 1
    return cwd, turns, comps, brief or '', failed_cmds


def targets(turns, lo, hi):
    s = set()
    for i in range(lo, min(hi, len(turns))):
        for nm, key in turns[i]['calls']:
            if nm in ('read', 'grep', 'find', 'rg', 'ls'): s.add(key)
    return s


def muts(turns, lo, hi):
    s = set()
    for i in range(lo, min(hi, len(turns))): s |= turns[i]['mut']
    return s


ALIAS = {}


def load_aliases():
    """Load the local working-directory -> pseudonym map (tmp/project-aliases.tsv).

    The published table must not carry the names of the project-09 the corpus came from:
    worktree paths in this corpus name in-flight CVE identifiers. Aliases are assigned by
    corpus frequency, so the ranking stays visible and only the name is dropped. The map
    itself is local and gitignored.
    """
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        'tmp', 'project-aliases.tsv')
    if not os.path.exists(path):
        return
    with open(path) as fh:
        for line in fh:
            if line.startswith('#') or '\t' not in line:
                continue
            cwd, alias = line.rstrip('\n').split('\t', 1)
            ALIAS[cwd] = alias


def main():
    load_aliases()
    rows = []
    for path in pinned_files()[0]:
        try: cwd, turns, comps, brief, failed = scan(path)
        except Exception: continue
        if not comps or not turns: continue
        A = [0, 0]; B = [0, 0]
        for i, _tb in comps:
            if i >= 40:
                a = targets(turns, i - 40, i - 20); b = targets(turns, i - 20, i) - muts(turns, i - 40, i - 20)
                if b: A[0] += len(a & b); A[1] += len(b)
            a = targets(turns, max(0, i - 20), i); b = targets(turns, i, i + 20) - muts(turns, max(0, i - 20), i)
            if b: B[0] += len(a & b); B[1] += len(b)
        if not (A[1] and B[1]): continue
        base = A[0] / A[1]; across = B[0] / B[1]
        tools = sum(len(t['calls']) for t in turns)
        errs = sum(1 for t in turns if t['err'])
        fams = {FAMILY_RE.match(k).group(1) for t in turns for nm, k in t['calls'] if nm in ('bash', 'shell') and FAMILY_RE.match(k)}
        rep_fail = sum(v - 1 for v in failed.values() if v > 1)
        row = dict(run=os.path.basename(path), cwd=ALIAS.get(cwd, 'project-other'), comps=len(comps), turns=len(turns),
                   tools=tools, errors=errs, err_rate=errs / max(tools, 1), rep_failed=rep_fail,
                   families=len(fams), targets=len(targets(turns, 0, len(turns))),
                   verify=sum(t['verify'] for t in turns),
                   base=round(base, 4), across=round(across, 4), delta=round(across - base, 4))
        row.update(brief_features(brief))
        rows.append(row)
    keys = list(rows[0].keys())
    with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'csv', 'friction_runs.tsv'), 'w', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=keys, delimiter='\t'); w.writeheader(); w.writerows(rows)
    print(f"runs with defined delta={len(rows)}  mean delta={st.mean(r['delta'] for r in rows):+.4f}")

    def ranks(v):
        o = sorted(range(len(v)), key=lambda i: v[i]); r = [0.] * len(v)
        for p, i in enumerate(o): r[i] = p
        return r

    def pearson(x, y):
        n = len(x); mx = sum(x) / n; my = sum(y) / n
        num = sum((a - mx) * (b - my) for a, b in zip(x, y))
        dx = sum((a - mx) ** 2 for a in x) ** .5; dy = sum((b - my) ** 2 for b in y) ** .5
        return num / (dx * dy) if dx and dy else 0.

    d = [r['delta'] for r in rows]
    rd = ranks(d)
    print("\nrank correlation with run-level delta:")
    for k in ('err_rate', 'rep_failed', 'errors', 'families', 'targets', 'turns', 'tools',
              'verify', 'brief_len', 'brief_paths', 'brief_read_first', 'brief_acceptance',
              'brief_verify', 'brief_skill', 'brief_numbered', 'comps'):
        print(f"   {k:18s} {pearson(ranks([r[k] for r in rows]), rd):+.3f}")

    print("\ndelta by realized error-rate tercile:")
    s = sorted(rows, key=lambda r: r['err_rate'])
    n = len(s) // 3
    for lbl, grp in (('low', s[:n]), ('mid', s[n:2 * n]), ('high', s[2 * n:])):
        print(f"   {lbl:4s} runs={len(grp):3d} err_rate mean={st.mean(r['err_rate'] for r in grp):.3f} "
              f"delta mean={st.mean(r['delta'] for r in grp):+.4f}")

    lo = [r for r in rows if r['err_rate'] <= 0.05]
    hi = [r for r in rows if r['err_rate'] >= 0.15]
    print(f"\nclean runs (err_rate<=0.05)={len(lo)} delta={st.mean(r['delta'] for r in lo):+.4f}")
    print(f"friction runs (err_rate>=0.15)={len(hi)} delta={st.mean(r['delta'] for r in hi):+.4f}")
    if lo and hi:
        obs = st.mean(r['delta'] for r in hi) - st.mean(r['delta'] for r in lo)
        pool = rows; diffs = []
        random.seed(11)
        for _ in range(2000):
            L = [r for r in pool if r['err_rate'] <= 0.05]; H = [r for r in pool if r['err_rate'] >= 0.15]
            sample = [pool[random.randrange(len(pool))] for _ in pool]
            L = [r for r in sample if r['err_rate'] <= 0.05]; H = [r for r in sample if r['err_rate'] >= 0.15]
            if not L or not H: continue
            diffs.append(st.mean(r['delta'] for r in H) - st.mean(r['delta'] for r in L))
        diffs.sort()
        print(f"observed diff(high-clean)={obs:+.4f} bootstrap 95% CI=[{diffs[int(.025*len(diffs))]:+.4f}, {diffs[int(.975*len(diffs))]:+.4f}]  P(diff>=0)={sum(1 for x in diffs if x>=0)/len(diffs):.3f}")


if __name__ == '__main__':
    main()
