"""Synthetic regression tests for the corrected H1/H2 window functions.

Each test pins one defect found in external review of revision 1, so the defect cannot
return silently:

* verification counted once per edit rather than once per window (R003-01);
* a verification numerator that ran past the boundary's own window (R003-01);
* twenty maturity bins labelled deciles (R003-03);
* H1 edits counted outside the boundary window (window truncation, R003-04/R003-05).
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'scripts'))

import h1h2_rev2 as rev2        # noqa: E402


def turn(calls=(), reads=(), muts=(), verify=()):
    return {'calls': list(calls), 'read': list(reads), 'mut': list(muts),
            'verify_ids': list(verify)}


def edit(cid, path):
    return ('edit', {'path': path}, cid, path)


def read(cid, path):
    return ('read', {'path': path}, cid, path)


def verify(cid, cmd='make test'):
    return ('bash', {'command': cmd}, cid, None)


def test_a_verification_command_is_counted_once_per_window_not_once_per_edit():
    turns = [turn(calls=[edit(f'e{k}', f'/p/f{k}') for k in range(3)]),
             turn(calls=[verify('v1')], verify=['v1'])]
    out, calls = rev2.h2_window(turns, 0, set())
    assert out['edit_error'] == 0
    assert out['verify'] == 1, f"three edits, one verification: got {out['verify']}"
    assert calls == 4


def test_a_verification_past_the_window_is_not_counted():
    # window is turns [0, 40); the verification sits at turn 45
    turns = [turn() for _ in range(60)]
    turns[0]['calls'] = [edit('e1', '/p/f')]
    turns[45]['calls'] = [verify('v1')]
    turns[45]['verify_ids'] = ['v1']
    out, _ = rev2.h2_window(turns, 0, set())
    assert out['verify'] == 0, "a command 45 turns out is outside the 40-turn window"


def test_verification_without_an_edit_in_the_window_is_not_counted():
    turns = [turn() for _ in range(10)]
    turns[2]['calls'] = [verify('v1')]
    turns[2]['verify_ids'] = ['v1']
    out, _ = rev2.h2_window(turns, 0, set())
    assert out['verify'] == 0, "H2 measures verification after an edit"


def test_maturity_bins_are_ten_deciles():
    # revision 1 used int(20*i/T), which spread positions over twenty bins
    assert rev2.decile(0, 100) == 0
    assert rev2.decile(9, 100) == 0
    assert rev2.decile(10, 100) == 1
    assert rev2.decile(99, 100) == 9
    assert rev2.decile(150, 100) == 9, "clamped, never a tenth-plus bin"
    assert {rev2.decile(i, 100) for i in range(100)} == set(range(10))


def test_h1_edits_outside_the_twenty_turn_window_are_not_counted():
    turns = [turn(reads=['/p/f']) for _ in range(40)]
    turns[25]['calls'] = [edit('e1', '/p/f')]
    hits, _ = rev2.h1_window(turns, 0)
    assert hits == 0, "turn 25 is outside [0, 20)"


def test_h1_requires_no_read_since_the_boundary():
    turns = [turn(), turn(reads=['/p/f']), turn(), turn(), turn(calls=[edit('e1', '/p/f')])]
    hits, _ = rev2.h1_window(turns, 0)
    assert hits == 0, "the target was read after the boundary"

    # boundary at turn 1: the read sits before it, the edit after it, and nothing reads in between
    turns2 = [turn(reads=['/p/f']), turn(), turn(), turn(calls=[edit('e1', '/p/f')])]
    hits2, _ = rev2.h1_window(turns2, 1)
    assert hits2 == 1, "read before the boundary, not since: a hit"


def test_h1_ignores_a_target_never_read_before_the_boundary():
    turns = [turn() for _ in range(10)]
    turns[3]['calls'] = [edit('e1', '/p/never')]
    hits, _ = rev2.h1_window(turns, 0)
    assert hits == 0


def test_verification_numerator_cannot_exceed_the_denominator():
    turns = []
    for k in range(40):
        t = turn()
        if k % 2 == 0:
            t['calls'] = [edit(f'e{k}', f'/p/f{k}'), verify(f'v{k}')]
            t['verify_ids'] = [f'v{k}']
        turns.append(t)
    out, calls = rev2.h2_window(turns, 0, set())
    assert out['verify'] <= calls, "a rate above 100 per 100 tool calls is impossible now"
