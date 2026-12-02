#!/usr/bin/env python3
"""Build csv/subagent_census.tsv from the pinned corpus.

Model ids carry the serving host's name in this fleet, and a published table must not. The
host suffix is stripped here rather than in a hand-edit, so the file is reproducible and
the hygiene layer can verify it stayed stripped.
"""
import csv, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import json, collections
from rediscovery import pinned_files                     # noqa: E402

HOST_TOKENS = os.path.join(os.path.dirname(HERE), 'tmp', 'host-tokens.txt')


def clean_model(model):
    """Strip the serving host from a model id.

    The host names are not in this file on purpose: they live in a gitignored list, so the
    published script carries the rule and not the fleet inventory. Without that file the
    names are left alone and the hygiene layer fails the publication, which is the right
    outcome -- an unscrubbed table must not pass because a helper went missing.
    """
    m = model or '<none>'
    tokens = []
    if os.path.exists(HOST_TOKENS):
        with open(HOST_TOKENS) as fh:
            tokens = [t.strip() for t in fh if t.strip()]
    for h in tokens:
        m = m.replace('-' + h, '').replace(h + '/', '').replace(h + '-', '').replace(h, '')
    return m.strip('-') or '<none>'


def main():
    rows = []
    for path in pinned_files()[0]:
        models = collections.Counter(); turns = 0; comps = 0; brief = 0; outs = 0
        for line in open(path, 'r', errors='replace'):
            if '"type":"message"' in line:
                try:
                    rec = json.loads(line)
                except Exception:
                    continue
                m = rec.get('message') or {}
                if m.get('role') == 'assistant':
                    turns += 1
                    models[m.get('model') or '<none>'] += 1
                    outs += int((m.get('usage') or {}).get('output') or 0)
                elif m.get('role') == 'project-53' and not brief:
                    c = m.get('content')
                    brief = len(c if isinstance(c, str) else json.dumps(c))
            elif '"type":"compaction"' in line:
                comps += 1
        if not turns:
            continue
        rows.append(dict(run=os.path.basename(path), model=clean_model(models.most_common(1)[0][0]),
                         assistant_turns=turns, output_tokens=outs, compaction_records=comps,
                         brief_chars=brief))
    out = os.path.join(ROOT, 'csv', 'subagent_census.tsv')
    with open(out, 'w', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=['run', 'model', 'assistant_turns', 'output_tokens', 'compaction_records', 'brief_chars'], delimiter='\t')
        w.writeheader(); w.writerows(rows)
    print(f"wrote {out}: {len(rows)} runs")


if __name__ == '__main__':
    main()
