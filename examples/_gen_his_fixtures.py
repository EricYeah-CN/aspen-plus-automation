# -*- coding: utf-8 -*-
"""Regenerates the three §41 `.his` parser fixtures used by `test_history_parser.py`.

Why this module exists
----------------------
A `.his` file is Aspen Plus **output**, not source: GBK-encoded bytes, form feeds
(`0x0C`), CRLF line endings. That is exactly the class of runtime scratch that must
never travel inside the skill (see `_paths.py`). The three fixtures are nevertheless
still needed as a **byte-exact** regression corpus for
`common_aspen.parse_history_messages()`, because the grammar they exercise can only be
tested against real engine output:

  * a real message header -- severity keyword immediately after the asterisk run
    (`  *** SEVERE ERROR        (EDBSEM.1)`);
  * `INFORMATION` / `NOTE`, which carry **no asterisks at all**;
  * the Wegstein trace table (` *** OUTSIDE LOOP ***    1    1    9  0.67490E-01`),
    whose asterisks used to be misread as errors;
  * the **form feed** in front of `*** INPUT TRANSLATOR MESSAGES ***`;
  * the `STREAM ... HAS BEEN ASSIGNED TO` group that trails a warning with no blank line.

So the raw bytes are embedded here zlib-compressed + base64 and written out on demand --
the same pattern `_gen_case10_skel.py` uses for the case10 `.bkp` skeletons. The skill
ships source only: **no `.his`, no `.bkp`, no `.apw`**.

The embedded text is generic Aspen Plus message output from the `case21_diagnostic_capture.py`
template; no third-party flowsheet is reproduced.

Usage
-----
    python _gen_his_fixtures.py                 # write to <outputs_root()>/case21_diagnostics/
    python _gen_his_fixtures.py D:/some/dir     # write to an explicit directory
    python _gen_his_fixtures.py --verify        # check the embedded hashes only

    from _gen_his_fixtures import ensure_fixtures
    d = ensure_fixtures()                       # auto-called by test_history_parser.py
"""
import base64
import hashlib
import os
import sys
import zlib

# Keep the skill a payload: importing `_paths` below must not drop a __pycache__ here.
sys.dont_write_bytecode = True

# `_paths.py` is the SINGLE authority for the artifact root -- do not reimplement it here.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _paths import outputs_root                      # noqa: E402

# name -> (base64(zlib(raw_bytes)), sha256(raw_bytes))
FIXTURES = {
    "part_a_history.his": (
        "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"
        , "36317d94fee9cc566f35341518abba6c6215fdc30b605360d692fcc68648e0ea"),
    "part_b_history.his": (
        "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"),
    "part_c_history.his": (
        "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"
        , "d725feef540db4b7fa50fdffdb680e8f0c473049d57b6bf91bfea50ffd540f91"),
}


def _decode(name):
    """Return the exact original bytes for `name`."""
    b64, _sha = FIXTURES[name]
    return zlib.decompress(base64.b64decode(b64))


def verify():
    """Check every embedded blob against its recorded sha256."""
    bad = []
    for name, (_b64, sha) in sorted(FIXTURES.items()):
        got = hashlib.sha256(_decode(name)).hexdigest()
        ok = (got == sha)
        print("  %-22s %s  %d bytes" % (name, "OK  " if ok else "FAIL", len(_decode(name))))
        if not ok:
            bad.append(name)
    return not bad


def ensure_fixtures(dest=None, force=False, quiet=True):
    """Write the three `.his` fixtures into `dest` (default: `<outputs_root()>/case21_diagnostics/`).

    Idempotent: an existing file with the right sha256 is left alone unless `force=True`.
    Returns the directory. Never writes inside the skill.
    """
    if dest is None:
        dest = os.path.join(outputs_root(), "case21_diagnostics")
    os.makedirs(dest, exist_ok=True)
    for name, (_b64, sha) in sorted(FIXTURES.items()):
        p = os.path.join(dest, name)
        if not force and os.path.isfile(p):
            try:
                if hashlib.sha256(open(p, "rb").read()).hexdigest() == sha:
                    continue
            except Exception:
                pass
        data = _decode(name)
        with open(p, "wb") as f:
            f.write(data)
        if not quiet:
            print("  wrote %s (%d bytes)" % (p, len(data)))
    return dest


def paths(dest=None):
    """Return {name: full path} for the fixture set (does not write anything)."""
    if dest is None:
        dest = os.path.join(outputs_root(), "case21_diagnostics")
    return {n: os.path.join(dest, n) for n in sorted(FIXTURES)}


if __name__ == "__main__":
    args = [a for a in sys.argv[1:]]
    if "--verify" in args:
        sys.exit(0 if verify() else 1)
    target = args[0] if args else None
    d = ensure_fixtures(target, force=True, quiet=False)
    print("fixtures written to:", d)
    print("outside the skill :", "yes" if os.path.abspath(d).lower().find(
        os.path.dirname(os.path.abspath(__file__)).lower()) != 0 else "NO -- BUG")
