"""How concentrated is the eligible population in one project?

The manuscript says "one project supplies N% of the eligible runs" and a reader cannot check
it from this repository: the census is scrubbed to pseudonyms and carries no project column.
This script rebuilds the figure from the pinned corpus and the local alias map, and writes
the count as a receipt so the sentence is bound like every other number.

It is corpus-bound, not publicly reproducible, and the receipt says so: it needs the session
transcripts and tmp/project-aliases.tsv.

Output: receipts/project-share.json
"""
from __future__ import annotations

import collections
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from receipts_io import write as write_receipt      # noqa: E402
from rediscovery import ROOT as CORPUS              # noqa: E402

ALIASES = os.path.join(ROOT, 'tmp', 'project-aliases.tsv')


def load_aliases() -> dict[str, str]:
    out = {}
    if not os.path.exists(ALIASES):
        return out
    with open(ALIASES) as fh:
        for line in fh:
            if line.startswith('#') or not line.strip():
                continue
            cwd, alias = line.rstrip('\n').split('\t')[:2]
            out[cwd] = alias
    return out


def cwd_of(path: str) -> str | None:
    """The working directory recorded on the run's first message."""
    try:
        with open(path, errors='replace') as fh:
            for line in fh:
                if '"cwd"' not in line:
                    continue
                try:
                    rec = json.loads(line)
                except ValueError:
                    continue
                if isinstance(rec, dict) and rec.get('cwd'):
                    return rec['cwd']
    except OSError:
        return None
    return None


def main() -> None:
    aliases = load_aliases()
    rev = json.load(open(os.path.join(ROOT, 'receipts', 'h1h2-rev3.json')))
    runs = [p['run'] for p in rev['per_run']]

    counts = collections.Counter()
    unmapped = 0
    for name in runs:
        path = os.path.join(CORPUS, name)
        cwd = cwd_of(path) if os.path.exists(path) else None
        alias = aliases.get(cwd) if cwd else None
        if alias is None:
            unmapped += 1
            counts['unmapped'] += 1
        else:
            counts[alias] += 1

    total = sum(counts.values())
    top_alias, top_n = counts.most_common(1)[0]
    doc = {
        'schema': 'agent-compaction-study/project-share/1',
        '_doc': [
            'Corpus-bound: needs the session transcripts and tmp/project-aliases.tsv.',
            'Population: the %d runs in receipts/h1h2-rev3.json per_run.'  % total,
            'Aliases are the pseudonyms used in csv/; unmapped runs have no recorded cwd.',
        ],
        'runs': total,
        'top_project': top_alias,
        'top_runs': top_n,
        'share_percent': 100.0 * top_n / total,
        'by_project': dict(counts.most_common()),
        'unmapped': unmapped,
    }
    out = write_receipt('project-share', json.dumps(doc, indent=1, sort_keys=True) + '\n',
                        overwrite='--overwrite' in sys.argv[1:])
    print('wrote:', os.path.relpath(out, ROOT))
    print('runs=%d top=%s %d (%.1f%%) unmapped=%d' % (total, top_alias, top_n,
                                                      doc['share_percent'], unmapped))
    print('by project:', doc['by_project'])


if __name__ == '__main__':
    main()
