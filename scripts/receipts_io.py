"""Where a script writes its receipt.

A receipt is evidence. Once it is committed, a later run must not silently replace it: the
correction history in this publication only means something if revision 1's numbers can
still be read after revision 3 exists. So the default output path is the committed one when
nothing is there, and a numbered sibling when something is:

    receipts/h1h2-rev3.json            first run, or an explicit --overwrite
    receipts/h1h2-rev3.rerun-1.json    a rerun over an existing receipt

Nothing is deleted, and the script prints where it wrote. Pass ``--overwrite`` when you mean
to replace a receipt, which is a decision to make deliberately and to record in the commit
message.
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RECEIPTS = ROOT / "receipts"


def path(name: str, overwrite: bool = False) -> Path:
    """Resolve the output path for a receipt called *name* (without ``.json``)."""
    target = RECEIPTS / f"{name}.json"
    if overwrite or not target.exists():
        return target
    i = 1
    while True:
        candidate = RECEIPTS / f"{name}.rerun-{i}.json"
        if not candidate.exists():
            return candidate
        i += 1


def write(name: str, payload: str, overwrite: bool = False) -> Path:
    """Write *payload* to a non-destructive path and return it."""
    target = path(name, overwrite)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(payload)
    return target
