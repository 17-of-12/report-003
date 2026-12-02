"""End-to-end tests for the revision 3 analysis.

The previous round's tests exercised the window functions in isolation and passed while
the aggregation around them divided a 40-turn count by a 20-turn denominator. These tests
build synthetic sessions on disk, run them through `collect()` and the estimators, and
assert the invariants that failed:

* each metric divides by its own window's tool-call count (R003-R2-01);
* verification before the first edit is excluded (R003-R2-02);
* verification shared by several edits is counted once;
* no metric can exceed its own denominator, checked after aggregation and not only in a
  window function;
* common support is measured and reported rather than assumed (R003-R2-03);
* H2 is stratified and bootstrapped like H1 (R003-R2-04).
"""
import json
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'scripts'))

import h1h2_rev3 as rev3        # noqa: E402


def write_session(path, turns, compactions):
    """Turns: list of dicts {calls:[(name, args, id)], results:{id: isError}}.

    Written with the compact separators pi uses, because the scanner matches on the literal
    substring '"type":"message"' rather than parsing every line.
    """
    dump = lambda o: json.dumps(o, separators=(',', ':'))
    wanted = sorted(set(compactions))
    with open(path, 'w') as fh:
        fh.write(dump({'type': 'session', 'cwd': '/p'}) + '\n')
        written = 0          # assistant messages written so far == the turn index
        for spec in turns:
            while wanted and wanted[0] <= written:
                fh.write(dump({'type': 'compaction', 'tokensBefore': 150000}) + '\n')
                wanted.pop(0)
            blocks = [{'type': 'toolCall', 'id': cid, 'name': name, 'arguments': args}
                      for name, args, cid in spec.get('calls', [])]
            if blocks:
                fh.write(dump({'type': 'message', 'message': {
                    'role': 'assistant', 'content': blocks}}) + '\n')
            if blocks:
                written += 1
            for cid, err in (spec.get('results') or {}).items():
                fh.write(dump({'type': 'message', 'message': {
                    'role': 'toolResult', 'toolCallId': cid, 'isError': err,
                    'toolName': 'bash', 'content': [{'type': 'text', 'text': 'x'}]}}) + '\n')


def test_each_metric_uses_its_own_window_denominator(tmp_path):
    """A run whose 40-turn H2 window has more tool calls than its 20-turn H1 window."""
    turns = []
    for t in range(60):
        calls = [('read', {'path': f'/p/f{t}'}, f'r{t}')]
        if t == 25:                      # inside H2's window, outside H1's
            calls.append(('edit', {'path': '/p/f0'}, 'e25'))
            calls.append(('bash', {'command': 'make test'}, 'v25'))
        turns.append({'calls': calls, 'results': {c[2]: False for c in calls}})
    p = tmp_path / 'run1.jsonl'
    write_session(p, turns, [0])
    runs = rev3.collect([str(p)])
    assert len(runs) == 1
    r = runs[0]
    assert r['h1_real_calls'] < r['h2_real_calls'], \
        f"H1 {r['h1_real_calls']} should be smaller than H2 {r['h2_real_calls']}"
    # verification at turn 25 is inside [0,40) and after the edit at 25? no: strictly after
    assert r['real']['verify'] == 0, "a command in the same turn as the edit is not after it"


def base_turn(t):
    """A turn with one read, so a synthetic session is long enough to be collected."""
    return {'calls': [('read', {'path': f'/p/r{t}'}, f'r{t}')], 'results': {f'r{t}': False}}


def test_verification_before_the_first_edit_is_excluded(tmp_path):
    turns = [base_turn(t) for t in range(80)]
    turns[0]['calls'].append(('bash', {'command': 'make test'}, 'v0'))
    turns[0]['results']['v0'] = True
    turns[30]['calls'].append(('edit', {'path': '/p/a'}, 'e30'))
    turns[30]['results']['e30'] = False
    turns[31]['calls'].append(('bash', {'command': 'make test'}, 'v31'))
    turns[31]['results']['v31'] = False
    p = tmp_path / 'run2.jsonl'
    write_session(p, turns, [0])
    r = rev3.collect([str(p)])[0]
    assert r['real']['verify'] == 1, "only the command after the edit counts"
    assert r['real']['verify_failed'] == 0, "the earlier failing command must not count"


def test_one_verification_shared_by_three_edits_counts_once(tmp_path):
    turns = [base_turn(t) for t in range(80)]
    for k in range(3):
        turns[1]['calls'].append(('edit', {'path': f'/p/{k}'}, f'e{k}'))
        turns[1]['results'][f'e{k}'] = False
    turns[2]['calls'].append(('bash', {'command': 'make test'}, 'v2'))
    turns[2]['results']['v2'] = False
    p = tmp_path / 'run3.jsonl'
    write_session(p, turns, [0])
    r = rev3.collect([str(p)])[0]
    assert r['real']['verify'] == 1
    assert r['real']['edit_error'] + r['real']['verify'] <= r['h2_real_calls']


def test_no_metric_can_exceed_its_own_denominator(tmp_path):
    turns = []
    for t in range(90):
        calls = [('read', {'path': f'/p/base{t}'}, f'b{t}')]
        results = {f'b{t}': False}
        if t % 2 == 0:
            for k in range(3):
                calls.append(('edit', {'path': f'/p/f{k}'}, f'e{t}_{k}'))
                results[f'e{t}_{k}'] = (k == 0)
            calls.append(('bash', {'command': 'make test'}, f'v{t}'))
            results[f'v{t}'] = True
        if t % 3 == 0:
            calls.append(('read', {'path': '/p/f0'}, f'r{t}'))
            results[f'r{t}'] = False
        turns.append({'calls': calls, 'results': results})
    p = tmp_path / 'run4.jsonl'
    write_session(p, turns, [0])
    r = rev3.collect([str(p)])[0]
    for m in ('verify', 'verify_failed', 'edit_error', 'reread', 'reedit'):
        assert r['real'].get(m, 0) <= r['h2_real_calls'], \
            f"{m}={r['real'].get(m)} exceeds its 40-turn denominator {r['h2_real_calls']}"


def session_turns(n):
    return [{'calls': [('read', {'path': f'/p/{t}'}, f'r{t}')], 'results': {f'r{t}': False}}
            for t in range(n)]


def test_common_support_zero_when_deciles_do_not_overlap(tmp_path):
    # 200 turns, one boundary at turn 100 (decile 5); placebos can only be >=60 away, so
    # they land in deciles 1-2 and 8-9: no shared decile.
    p = tmp_path / 'neg.jsonl'
    write_session(p, session_turns(200), [100])
    runs = rev3.collect([str(p)])
    assert rev3.common_support(runs) == 0


def test_common_support_counts_a_run_whose_placebo_shares_a_decile(tmp_path):
    # 800 turns puts a decile at 80 turns, so a placebo 67 turns from the boundary (turn
    # 400) is both far enough away and inside the same decile.
    p = tmp_path / 'pos.jsonl'
    write_session(p, session_turns(800), [400])
    runs = rev3.collect([str(p)])
    assert rev3.common_support(runs) == 1


def test_h2_stratified_estimator_returns_the_weighted_value():
    """A numerical check on the estimator, not a search for the call site."""
    run = {'dec': {0: {'real_edit_error': [2, 100], 'plac_edit_error': [1, 100]},
                   1: {'real_edit_error': [1, 50],  'plac_edit_error': [1, 100]}}}
    value, per = rev3.stratified([run], 'edit_error', None)
    # decile 0: 2.0 - 1.0 = +1.0 ; decile 1: 2.0 - 1.0 = +1.0, weighted by real calls 100:50
    assert abs(per[0]['diff'] - 1.0) < 1e-9, per[0]
    assert abs(per[1]['diff'] - 1.0) < 1e-9, per[1]
    assert abs(value - 1.0) < 1e-9, value


def test_h2_stratified_weights_deciles_by_real_tool_calls():
    run = {'dec': {0: {'real_verify_failed': [1, 100], 'plac_verify_failed': [0, 100]},
                   1: {'real_verify_failed': [0, 300], 'plac_verify_failed': [1, 100]}}}
    value, per = rev3.stratified([run], 'verify_failed', None)
    # decile0 = +1.0 (weight 100), decile1 = -1.0 (weight 300) -> -0.5
    assert abs(value - (-0.5)) < 1e-9, (value, per)


def test_boot_returns_an_interval_for_the_h2_estimator():
    runs = [{'dec': {0: {'real_edit_error': [2, 100], 'plac_edit_error': [1, 100]}}}
            for _ in range(5)]
    lo, hi, p = rev3.boot(runs, 'edit_error', None, reps=40)
    assert lo is not None and hi is not None and lo <= hi


def test_decile_is_ten_bins():
    assert {rev3.decile(i, 200) for i in range(200)} == set(range(10))
