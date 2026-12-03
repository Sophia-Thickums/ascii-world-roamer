#!/usr/bin/env python3
"""Proves the two properties the journal is supposed to have.

1. A record carries BOTH moments — when the action was decided and when the world was read — so
   the lag is a field and not something a reader has to reconstruct.
2. A failed read is not recordable. `record()` refuses a null state, so a dead read cannot be
   written down as an observation that looks real.

Run:  python3 test_record.py
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

try:
    import roam
except SystemExit:
    print("skip: websocket-client not installed (record() itself needs nothing, the import does)")
    sys.exit(0)

STATE = {"x": 1.0, "y": 2.0, "yaw": 0.5, "walked": 3.0, "t": 4.0,
         "district": "harbour", "found": 5, "peds": 6, "cars": 7}


def test_two_moments():
    r = roam.record(STATE, "W", 1000.0, 1006.25)
    assert r["gap_s"] == 6.25, r["gap_s"]
    assert r["clock"] == r["read"], "clock is the read time, kept for older readers"
    assert r["decided"] and r["read"], "both must be present and readable"
    print("ok  two moments: decided -> read =", r["gap_s"], "s")


def test_null_read_raises():
    try:
        roam.record(None, "W", 1000.0, 1001.0)  # type: ignore[arg-type]  # the point of the test
    except AttributeError:
        print("ok  a null state raises instead of becoming a row")
        return
    raise AssertionError("a null state must not produce a record")


if __name__ == "__main__":
    test_two_moments()
    test_null_read_raises()
    print("both properties hold")
