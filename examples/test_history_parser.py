# -*- coding: utf-8 -*-
"""Offline regression test for `common_aspen.parse_history_messages()` (v3.6.0).

**Runs without Aspen.** It replays the three `.his` fixtures for §41 -- the only way to
regression-test the `.his` grammar without a live COM session.

**No `.his` ships inside the skill.** A `.his` is Aspen *output* (GBK bytes, form feeds,
CRLF), i.e. runtime scratch, so instead of file fixtures the three captures are embedded
-- zlib-compressed and base64-encoded -- in `examples/_gen_his_fixtures.py`, which
materialises them on demand under `<outputs_root()>/case21_diagnostics/` (outside the
skill; see `_paths.py`). This test calls `ensure_fixtures()` for you, so it is still a
one-command, fully offline check. The skill ships source only: no `.his`, no `.bkp`.

Refresh the embedded corpus from a real run with:

    python case21_diagnostic_capture.py     # writes fresh .his into <outputs_root()>/case21_diagnostics/
    python _gen_his_fixtures.py --verify    # print the embedded sha256 status

Expected result per fixture (measured on V11.0, 2026-10-09):

    part_a_history.his   block paragraph missing  -> 3 records, 2 severe, 1 info,
                                                     2 fatal, 1 banner
    part_b_history.his   clean converged run      -> 0 records, 3 banners
    part_c_history.his   +ACETONE/PENG-ROB, warm  -> 1 warning (LCLIMS.4), 12 banners
    synthetic (in-memory) Wegstein trace table    -> 0 errors, 1 warning, 7 banners

The synthetic case #4 is the regression guard for the **star-count false positive**:
the Wegstein convergence-history table brackets its label with asterisks
(`*** OUTSIDE LOOP ***    1    1    9  0.67490E-01`), so a rule that reads severity
from the leading asterisk run counts every iteration row as an ERROR. A real
8-block recycle flowsheet emitted 37 of them and buried its single genuine
warning. The fixture is inline text -- no customer flowsheet is embedded.

Usage:  python test_history_parser.py     (exit 0 = all pass, 1 = failures)
"""
import os
import sys

# Keep the skill a payload: importing the helpers below must not drop a __pycache__ here.
sys.dont_write_bytecode = True

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common_aspen import parse_history_messages      # noqa: E402
from _gen_his_fixtures import ensure_fixtures        # noqa: E402

# No .his is shipped inside the skill: ensure_fixtures() decodes the embedded blobs and
# writes them under <outputs_root()>/case21_diagnostics/ (see _paths.py).
RUNTIME = ensure_fixtures()
print("fixtures materialised in: %s" % RUNTIME)

_ok = True


def check(cond, msg):
    global _ok
    print(("  PASS  " if cond else "  FAIL  ") + msg)
    _ok = _ok and bool(cond)


def show(tag, h):
    print("=" * 78)
    print(tag)
    print("  sections   :", list(h["sections"].keys()))
    print("  banners    :", len(h["banners"]))
    for b in h["banners"][:4]:
        print("      ~", b[:88])
    print("  records    :", len(h["records"]))
    for r in h["records"]:
        print("      L%-5d %-9s %-12s tag=%-11s %s"
              % (r["line"], r["severity"], r["kind"], r["tag"], r["text"][:110]))
    print("  severe=%d errors=%d warnings=%d info=%d fatal=%d"
          % (len(h["severe"]), len(h["errors"]), len(h["warnings"]),
             len(h["info"]), len(h["fatal"])))


def load(name):
    p = os.path.join(RUNTIME, name)
    if os.path.isfile(p):
        return parse_history_messages(p)
    return None


# ---------------------------------------------------------------------------
# Synthetic fixture #4 (no file needed): the Wegstein convergence-history table.
# Its rows bracket their label in asterisks -- "*** OUTSIDE LOOP ***  1  1  9
# 0.67490E-01", "** INSIDE LOOP **  1  0.50701" -- so a star-count severity rule
# reads them as ERRORs.  A converging recycle flowsheet emits dozens of them and
# they drown the single genuine warning.  These strings are generic Aspen trace
# output; no customer flowsheet is embedded here.
# ---------------------------------------------------------------------------
SYNTH = """ *** FLOWSHEET ANALYSIS MESSAGES ***
        ** INSIDE LOOP **    1  0.50701
        ** INSIDE LOOP **    2  0.25542
 *** OUTSIDE LOOP ***    1    1    9  0.67490E-01
        ** INSIDE LOOP **    1  0.95896E-01
 *** OUTSIDE LOOP ***    2    1    6  0.26513E-01
      *** OUTSIDE LOOP ITER NO.  1      RMS ERROR: 3.894083E-02 *********
      *** OUTSIDE LOOP ITER NO.  2      RMS ERROR:  0.00000     *********
   *   WARNING WHILE EXECUTING UNIT OPERATIONS BLOCK: "C3" (MODEL: "RADFRAC")      (UDL03A.7260)
      FEED PRESSURE  0.12159E+06 (N/SQM) OF STREAM B1 IS LOWER THAN STAGE  27
      PRESSURE  0.40530E+06 (N/SQM).

"""
import tempfile  # noqa: E402
_fd, _tmpp = tempfile.mkstemp(suffix=".his")
with os.fdopen(_fd, "w", encoding="latin-1") as _f:
    _f.write(SYNTH)
s = parse_history_messages(_tmpp)
os.remove(_tmpp)
show("SYNTHETIC  (Wegstein trace table: '*** OUTSIDE LOOP ***' is NOT an error)", s)


a = load("part_a_history.his")
b = load("part_b_history.his")
c = load("part_c_history.his")
if not any((a, b, c)):
    print("No .his fixtures found in:\n  %s\n"
          "-- _gen_his_fixtures.ensure_fixtures() failed to materialise them." % RUNTIME)
    sys.exit(2)

if a:
    show("PART A  (.his captured when H1 had NO specification)", a)
if b:
    show("PART B  (.his captured after supplying TEMP/PRES -- clean run)", b)
if c:
    show("PART C  (.his captured with WATER+ACETONE -- converges but warns)", c)

print("=" * 78)
check(not s["errors"],
      "SYN: the Wegstein trace table produces NO errors -> %r" % (s["errors"],))
check(len(s["warnings"]) == 1,
      "SYN: exactly one genuine WARNING survives -> %r" % (s["warnings"],))
check(any("LOWER THAN STAGE" in x for x in s["warnings"]),
      "SYN: the warning body is intact")
check(any(r["tag"] == "UDL03A.7260" for r in s["records"]),
      "SYN: tag (UDL03A.7260) extracted")
check(len(s["banners"]) >= 5,
      "SYN: all trace rows routed to banners (%d)" % len(s["banners"]))
check(all("LOOP" in x for x in s["banners"]),
      "SYN: banners are convergence-trace rows only")

if a:
    check(any("SEVERE ERROR" in x for x in a["severe"]), "A: SEVERE ERROR captured")
    check(any(r["tag"] == "EDBSEM.1" for r in a["records"]),
          "A: tag (EDBSEM.1) extracted")
    check(any("NO BLOCK PARAGRAPH HAS BEEN ENTERED" in r["text"] for r in a["records"]),
          "A: continuation lines merged into the message text")
    check(any(r["severity"] == "info" and r["tag"] == "DELDAN.1" for r in a["records"]),
          "A: INFORMATION (DELDAN.1) captured (it carries NO asterisks)")
    check(len(a["fatal"]) == 2, "A: 2 FATAL markers captured -> %r" % (a["fatal"],))
    check(not a["warnings"], "A: no warnings reported for this fixture")
if b:
    check(not b["errors"], "B: no errors -> got %r" % (b["errors"],))
    check(not b["warnings"], "B: no warnings -> got %r" % (b["warnings"],))
    check(not b["messages"], "B: no messages at all -> got %r" % (b["messages"],))
    check(len(b["banners"]) >= 2,
          "B: trace rows routed to banners (%d)" % len(b["banners"]))
    check(all("LOOP ITER" in x or "DATABASE" in x for x in b["banners"]),
          "B: banners are trace/PEDB rows only (RMS ERROR is NOT a message)")
if c:
    check(len(c["warnings"]) == 1, "C: exactly one WARNING -> %r" % (c["warnings"],))
    check(c["records"][0]["tag"] == "LCLIMS.4", "C: tag (LCLIMS.4) extracted")
    check("UPPER BOUND VIOLATED FOR COMPONENT ACETONE" in c["records"][0]["text"],
          "C: warning body merged")
    check("STREAM HOUT HAS BEEN ASSIGNED" not in c["records"][0]["text"],
          "C: 'STREAM ... HAS BEEN ASSIGNED TO' group NOT swallowed into the message")
    check(c["records"][0]["section"] == "INPUT TRANSLATOR MESSAGES",
          "C: attributed to the translator section -> %r" % c["records"][0]["section"])
    check(len(c["banners"]) >= 10,
          "C: property-trace rows suppressed (%d)" % len(c["banners"]))

print("=" * 78)
print("RESULT:", "ALL PASS" if _ok else "FAILURES PRESENT")
sys.exit(0 if _ok else 1)
