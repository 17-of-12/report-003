#!/usr/bin/env python3
"""H1 and H2 exactly as pre-registered in PRE-REGISTRATION.md (commit 4c703ed8).

H1  edit without reacquisition: an edit/write in [i, i+20) whose target was read at
    least once before i and was not read again from i up to the edit's own turn.
    Files never read before i are excluded. Rate per 100 tool calls in the window,
    at compaction boundaries vs placebo boundaries, matched by run-maturity decile
    (decile = int(20 * position / turns), as used by checks.py).

H2  for each edit in [i, i+40): verification commands run after it and their status,
    the target re-read within 20 turns, the target re-edited within 20 turns, and
    edit-tool errors on the target. Rates per 100 tool calls in the window, same
    comparison.

Interpretations recorded here because the registration left them implicit:
  * "read" is the `read` tool only (not grep/find/ls: their path argument is a
    directory as often as a file);
  * "[i-pre-read-clear, target turn)" is read as [i, turn of the edit);
  * "verification command" is the same command regex friction.py uses;
  * placebo positions step by 7 turns and must be >= 60 turns from any compaction.

Cluster bootstrap resamples runs, seed 7, 2000 reps, as registered.
"""
import os, glob, sys, json, re, random, collections, hashlib

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from rediscovery import ROOT as CORPUS, pinned_files

SEED, REPS = 7, 2000
VERIFY = re.compile(r'\b(test|pytest|make|build|cargo|go test|npm|lean|verify|gate)\b', re.I)
MUT = {'edit', 'write', 'apply_patch', 'multiedit'}


def scan(path):
    """Return turns: [{calls:[(name, args, id)], mut:[path], read:[path]}], plus comps."""
    import json as J
    cwd = None
    turns = []
    comps = []
    pending = {}
    errors = set()
    with open(path, 'r', errors='replace') as fh:
        for line in fh:
            if '"type":"session"' in line:
                try: cwd = J.loads(line).get('cwd')
                except Exception: pass
                continue
            if '"type":"compaction"' in line:
                try: comps.append(len(turns))
                except Exception: pass
                continue
            if '"type":"message"' not in line:
                continue
            try: rec = J.loads(line)
            except Exception: continue
            m = rec.get('message') or {}
            r = m.get('role')
            if r == 'assistant':
                cur = {'calls': [], 'mut': [], 'read': [], 'verify_ids': []}
                turns.append(cur)
                c = m.get('content')
                if isinstance(c, list):
                    for b in c:
                        if not isinstance(b, dict) or b.get('type') != 'toolCall':
                            continue
                        nm = (b.get('name') or '').lower()
                        a = b.get('arguments') or {}
                        if not isinstance(a, dict): a = {}
                        tgt = None
                        if nm == 'read':
                            p = a.get('path')
                            if isinstance(p, str):
                                tgt = os.path.normpath(p if p.startswith('/') else os.path.join(cwd or '', p))
                                cur['read'].append(tgt)
                        elif nm in MUT:
                            p = a.get('path') or a.get('file_path')
                            if isinstance(p, str):
                                tgt = os.path.normpath(p if p.startswith('/') else os.path.join(cwd or '', p))
                                cur['mut'].append(tgt)
                        elif nm in ('bash', 'shell'):
                            cmd = a.get('command') or ''
                            if isinstance(cmd, str) and VERIFY.search(cmd):
                                cur['verify_ids'].append(b.get('id'))
                        cur['calls'].append((nm, a, b.get('id'), tgt))
                        pending[b.get('id')] = len(turns) - 1
            elif r == 'toolResult':
                if m.get('isError'):
                    errors.add(m.get('toolCallId'))
    return turns, comps, errors


def tool_calls(turns, lo, hi):
    hi = min(hi, len(turns))
    return sum(len(turns[i]['calls']) for i in range(max(0, lo), hi))


def edits(turns, lo, hi):
    hi = min(hi, len(turns))
    for i in range(max(0, lo), hi):
        for nm, a, cid, tgt in turns[i]['calls']:
            if tgt and nm in MUT:
                yield i, cid, tgt


def reads_before(turns, path, i):
    for t in range(0, min(i, len(turns))):
        if path in turns[t]['read']:
            return t
    return None


def read_since(turns, path, start, end):
    for t in range(max(0, start), min(end, len(turns))):
        if path in turns[t]['read']:
            return True
    return False


def h1_window(turns, i, errors):
    n_tools = tool_calls(turns, i, i + 20)
    hits = 0
    for t, cid, p in edits(turns, i, i + 20):
        first = reads_before(turns, p, i)
        if first is None:
            continue
        if not read_since(turns, p, i, t):
            hits += 1
    return hits, n_tools


def h2_window(turns, i, errors):
    n_tools = tool_calls(turns, i, i + 40)
    out = collections.Counter()
    for t, cid, p in edits(turns, i, i + 40):
        if cid in errors:
            out['edit_error'] += 1
        # verification after the edit, within the window; each call id counted once
        seen = set()
        for u in range(t, min(t + 20, len(turns))):
            for nm, a, bid, tgt in turns[u]['calls']:
                if bid in seen or bid not in turns[u].get('verify_ids', []):
                    continue
                seen.add(bid)
                out['verify'] += 1
                if bid in errors:
                    out['verify_failed'] += 1
        if read_since(turns, p, t + 1, t + 21):
            out['reread'] += 1
        if any(q == p for u in range(t + 1, min(t + 21, len(turns))) for _, _, _, q in turns[u]['calls'] if q and any(
                nm in MUT for nm, _, _, _ in turns[u]['calls'])):
            out['reedit'] += 1
    return out, n_tools


def main():
    runs = []
    import time
    now = time.time()
    for path in pinned_files()[0]:
        try:
            turns, comps, errors = scan(path)
        except Exception:
            continue
        if not comps or len(turns) < 60:
            continue
        ct = comps
        real = collections.defaultdict(lambda: [0, 0])
        plac = collections.defaultdict(lambda: [0, 0])
        h1r = collections.Counter(); h1p = collections.Counter()
        h2r = collections.Counter(); h2p = collections.Counter()
        n1r = n1p = n2r = n2p = 0
        T = max(len(turns), 1)
        for i in ct:
            d = int(20 * i / T)
            h, n = h1_window(turns, i, errors)
            h1r['hits'] += h; n1r += n
            h1r[('d', d)] += h; h1r[('n', d)] += n
            out, n2 = h2_window(turns, i, errors)
            h2r.update(out); n2r += n2
        for p in range(20, len(turns) - 40, 7):
            if any(abs(p - i) <= 60 for i in ct):
                continue
            d = int(20 * p / T)
            h, n = h1_window(turns, p, errors)
            h1p['hits'] += h; n1p += n
            h1p[('d', d)] += h; h1p[('n', d)] += n
            out, n2 = h2_window(turns, p, errors)
            h2p.update(out); n2p += n2
        runs.append(dict(run=os.path.basename(path), comps=len(comps), turns=len(turns),
                         h1_dec={str(k[1]): h1r[k] for k in h1r if isinstance(k, tuple) and k[0] == 'd'},
                         h1_dec_calls={str(k[1]): h1r[k] for k in h1r if isinstance(k, tuple) and k[0] == 'n'},
                         h1_plac_dec={str(k[1]): h1p[k] for k in h1p if isinstance(k, tuple) and k[0] == 'd'},
                         h1_plac_dec_calls={str(k[1]): h1p[k] for k in h1p if isinstance(k, tuple) and k[0] == 'n'},
                         h1_real=h1r['hits'], h1_real_calls=n1r,
                         h1_plac=h1p['hits'], h1_plac_calls=n1p,
                         h2_real=dict(h2r), h2_real_calls=n2r,
                         h2_plac=dict(h2p), h2_plac_calls=n2p))

    def rate(hits, calls):
        return 100.0 * hits / calls if calls else None

    CALLS = {'h1_real': 'h1_real_calls', 'h1_plac': 'h1_plac_calls',
             'h2_real': 'h2_real_calls', 'h2_plac': 'h2_plac_calls'}

    def agg(rs, field, metric=None):
        h = 0; c = 0
        for r in rs:
            h += r[field] if metric is None else r[field].get(metric, 0)
            c += r[CALLS[field]]
        return h, c

    h1_rh, h1_rc = agg(runs, 'h1_real')
    h1_ph, h1_pc = agg(runs, 'h1_plac')

    def stratified(rs):
        hits = collections.Counter(); calls = collections.Counter()
        phits = collections.Counter(); pcalls = collections.Counter()
        for r in rs:
            for d, v in r['h1_dec'].items():
                hits[d] += v
            for d, v in r['h1_dec_calls'].items():
                calls[d] += v
            for d, v in r['h1_plac_dec'].items():
                phits[d] += v
            for d, v in r['h1_plac_dec_calls'].items():
                pcalls[d] += v
        num = 0.0; w = 0
        for d in sorted(calls):
            if not calls[d] or not pcalls[d]:
                continue
            num += calls[d] * (rate(hits[d], calls[d]) - rate(phits[d], pcalls[d]))
            w += calls[d]
        return num / w if w else None
    print(f"runs={len(runs)}")
    strat = stratified(runs)
    print(f"H1 edit-without-reacquisition: real {h1_rh}/{h1_rc} = {rate(h1_rh,h1_rc):.3f} per 100 calls | "
          f"placebo {h1_ph}/{h1_pc} = {rate(h1_ph,h1_pc):.3f}")

    h2 = {}
    for metric in ('edit_error', 'verify', 'verify_failed', 'reread', 'reedit'):
        rh, rc = agg(runs, 'h2_real', metric)
        ph, pc = agg(runs, 'h2_plac', metric)
        h2[metric] = dict(real=rh, real_calls=rc, placebo=ph, placebo_calls=pc,
                          real_rate=rate(rh, rc), placebo_rate=rate(ph, pc))
        print(f"H2 {metric:14s}: real {rh:6d}/{rc:7d} = {rate(rh,rc):7.3f} | placebo {ph:6d}/{pc:7d} = {rate(ph,pc):7.3f}")

    # bootstrap over runs for the H1 difference and for each H2 metric
    def boot(field, metric=None):
        obs = []
        random.seed(SEED)
        for _ in range(REPS):
            s = [runs[random.randrange(len(runs))] for _ in runs]
            rh, rc = agg(s, field, metric)
            pf = 'h1_plac' if field.startswith('h1_real') else 'h2_plac'
            ph, pc = agg(s, pf, metric)
            if rc and pc:
                obs.append(rate(rh, rc) - rate(ph, pc))
        obs.sort()
        return (obs[int(.025 * len(obs))], obs[int(.975 * len(obs))], sum(1 for x in obs if x <= 0) / len(obs)) if obs else (None, None, None)

    lo, hi, p = boot('h1_real')
    print(f"H1 decile-stratified (registered primary) = {strat:+.3f}")
    print(f"H1 bootstrap diff = {rate(h1_rh,h1_rc)-rate(h1_ph,h1_pc):+.3f}  95% CI [{lo:+.3f}, {hi:+.3f}]  P(<=0)={p:.3f}")
    for metric in ('edit_error', 'verify', 'verify_failed', 'reread', 'reedit'):
        blo, bhi, bp = boot('h2_real', metric)
        h2[metric].update(ci_lo=blo, ci_hi=bhi, p_le_zero=bp,
                          diff=h2[metric]['real_rate'] - h2[metric]['placebo_rate'])
        print(f"   {metric:14s} diff={h2[metric]['diff']:+.3f}  95% CI [{blo:+.3f}, {bhi:+.3f}]  P(<=0)={bp:.3f}")
    # post-hoc ratio, labelled exploratory in the receipt
    fv_r = 100.0 * h2['verify_failed']['real'] / h2['verify']['real'] if h2['verify']['real'] else None
    fv_p = 100.0 * h2['verify_failed']['placebo'] / h2['verify']['placebo'] if h2['verify']['placebo'] else None
    print(f"   exploratory: failed verify per 100 verify calls  real={fv_r:.2f} placebo={fv_p:.2f}")

    doc = {
        "schema": "agent-compaction-study/h1h2/1",
        "_doc": [
            "H1 and H2 as pre-registered, computed once on the frozen corpus.",
            "Rates are per 100 tool calls in the window. Placebo positions step 7 turns",
            "and are at least 60 turns from any compaction. Bootstrap resamples runs,",
            "seed %d, %d reps." % (SEED, REPS),
            "Interpretations the registration left implicit are recorded in the docstring",
            "of scripts/h1h2.py: read means the read tool; the post-boundary read-free",
            "interval is [i, turn of the edit); verify uses the same regex as friction.py.",
        ],
        "runs": len(runs),
        "h1": {"real_hits": h1_rh, "real_calls": h1_rc, "real_rate": rate(h1_rh, h1_rc),
               "placebo_hits": h1_ph, "placebo_calls": h1_pc, "placebo_rate": rate(h1_ph, h1_pc),
               "diff": rate(h1_rh, h1_rc) - rate(h1_ph, h1_pc), "ci_lo": lo, "ci_hi": hi, "p_le_zero": p,
               "decile_stratified": strat},
        "h2": h2,
        "exploratory": {
            "failed_verify_per_100_verify_real": fv_r,
            "failed_verify_per_100_verify_placebo": fv_p,
        },
        "per_run": runs,
    }
    from receipts_io import write as write_receipt
    payload = json.dumps(doc, indent=1, sort_keys=True) + '\n'
    out = write_receipt('h1h2', payload, overwrite='--overwrite' in sys.argv[1:])
    print('wrote:', os.path.relpath(out, ROOT))
    print('sha256:', hashlib.sha256(open(out, 'rb').read()).hexdigest())


if __name__ == '__main__':
    main()
