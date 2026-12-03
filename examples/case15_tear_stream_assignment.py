# -*- coding: utf-8 -*-
"""
case15_tear_stream_assignment.py
================================
Tear Streams and Assignment demo  (recipes section 33), Aspen Plus V11, MET units.

Builds a simple recycle loop:

    FEED (fresh) --+
                   |
                  M1 Mixer -- H1 Heater -- F1 Flash2 -- SP1 FSplit
                   ^                                  |
                   |                                  +-- PURGE (20%, product)
                   |                                  |
                   +------------- RREC (80%, recycle)-+

and demonstrates the two halves of "tear streams and assignment":

  Part A  AUTO-TEAR
          Build the flowsheet, give the recycle stream RREC a *sensible initial
          estimate* via its own Input (TEMP / PRES / component flows), then Run2.
          Aspen auto-creates the convergence block $OLVER01 and auto-tears RREC.

  Part B  MANUAL-TEAR + ASSIGNMENT
          Take manual control of the tear set on $OLVER01: open
          \\Data\\Convergence\\Convergence\\$OLVER01\\Input\\TEARS, clear any
          explicit rows, InsertRow + SetLabel the stream we want torn ("RREC"),
          optionally set a per-tear method, Run2 again, then read back
          convergence (ROWSTAT3 / ERR_TOL2 / CVSTAT) and the converged recycle
          flow.

Pattern-derived from section 33.  VERIFY ON A REAL ASPEN PLUS V11 MACHINE
before production use: the per-tear ESTIMATE / METHOD sub-node names should be
confirmed with the shared helper dump_node on your installed build (they follow
the Aspen data tree but minor version differences exist).  Route A (write the
torn stream's own Input) is the reliable, already-practiced path (see section
19.5 / 31).
"""

import os
import sys
import time
import json
import win32com.client

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
# artifacts go to a per-user directory OUTSIDE the skill (see `_paths.py`)
from _paths import outputs_root               # noqa: E402
from common_aspen import table_row, add_comps as _ca_add_comps   # noqa: E402  (v3.7.0 verified writes)
OUT_DIR = os.path.join(outputs_root(), "case15_tear")
os.makedirs(OUT_DIR, exist_ok=True)

COMPS = ["WATER", "METHANOL"]
PROP_METHOD = "NRTL"

# --------------------------------------------------------------------------
# Minimal COM helpers (self-contained; no dependency on common_aspen paths)
# --------------------------------------------------------------------------

def connect():
    app = win32com.client.DispatchEx("Apwn.Document")  # fresh instance
    app.SuppressDialogs = 1
    app.InitNew()
    return app


def setval(tree, path, v):
    n = tree.FindNode(path)
    if n is None:
        raise RuntimeError("node not found: " + path)
    n.Value = v
    return n.Value


def getval(tree, path):
    n = tree.FindNode(path)
    if n is None:
        return None
    try:
        return n.Value
    except Exception:
        return None


def add_comps(tree, cids):
    """v3.7.0: delegate to `common_aspen.add_comps` -- the two
    `sleep(0.3)` per component became read-back polls (worst case ==
    the old timing, so a slow engine still behaves exactly as before)."""
    return _ca_add_comps(tree, cids)


def add_stream(tree, name, stype="MATERIAL"):
    tree.FindNode(r"\Data\Streams").Elements.Add("%s!%s" % (name, stype))


def add_block(tree, name, model):
    tree.FindNode(r"\Data\Blocks").Elements.Add("%s!%s" % (name, model))


def port(tree, block, portname, stream):
    tree.FindNode(r"\Data\Blocks\%s\Ports\%s" % (block, portname)).Elements.Add(stream)


def set_feed(tree, name, temp_k, pres_atm, comp_flows):
    """comp_flows: {component_id: kmol/h} (MET mole-flow input)."""
    setval(tree, r"\Data\Streams\%s\Input\TEMP\MIXED" % name, temp_k)
    setval(tree, r"\Data\Streams\%s\Input\PRES\MIXED" % name, pres_atm)
    for cid, flow in comp_flows.items():
        setval(tree, r"\Data\Streams\%s\Input\FLOW\MIXED\%s" % (name, cid), flow)


def run_and_wait(app, timeout=300):
    app.Engine.Run2()
    t0 = time.time()
    while True:
        try:
            if not app.Engine.IsRunning:
                break
        except Exception:
            break
        if time.time() - t0 > timeout:
            print("!! engine timeout after %ss" % timeout)
            break
        time.sleep(1)
    time.sleep(2)


def blkstat(tree, blk):
    return getval(tree, r"\Data\Blocks\%s\Output\BLKSTAT" % blk)


def stream_moleflow(tree, name, cid):
    return getval(tree, r"\Data\Streams\%s\Output\MOLEFLOW\MIXED\%s" % (name, cid))


def find_solver(tree):
    """Return the auto-created convergence solver name (e.g. $OLVER01)."""
    base = r"\Data\Convergence\Convergence"
    n = tree.FindNode(base)
    if n is None:
        return None
    try:
        els = n.Elements
        cnt = els.Count
    except Exception:
        return None
    if cnt == 0:
        return None
    # Prefer the one literally named $OLVER01; else the first child.
    for i in range(cnt):
        try:
            nm = els(i).Name
        except Exception:
            nm = None
        if nm == "$OLVER01":
            return nm
    try:
        return els(0).Name
    except Exception:
        return None


def set_tear_estimate(tree, s, temp_k, pres_atm, flows_mole):
    """ROUTE A (preferred): assign an initial estimate to a torn stream by
    writing its own Input. Aspen uses these values as the tear guess."""
    set_feed(tree, s, temp_k, pres_atm, flows_mole)


def manual_tear(tree, solver, stream, method=None):
    """ROUTE B: take manual control of the tear set on the solver.
    Clear any explicit tear rows, then label one row with `stream` to designate
    it as torn. Optionally set a per-tear method (verify sub-node on your build).
    """
    tears = tree.FindNode(
        r"\Data\Convergence\Convergence\%s\Input\TEARS" % solver).Elements
    # clear existing explicit rows (high -> low so indices stay valid)
    try:
        cnt = tears.Count
        for i in range(cnt - 1, -1, -1):
            tears.Remove(i)
            time.sleep(0.2)
    except Exception as e:
        print("  (clear auto tears) note:", e)
    # add the stream we want torn
    table_row(tears, stream)   # v3.7.0: verified write (was InsertRow + sleep 0.3 x2)
    if method:
        try:
            setval(tree,
                   r"\Data\Convergence\Convergence\%s\Input\TEARS\1\METHOD" % solver,
                   method)
        except Exception as e:
            print("  (per-tear METHOD) note:", e)


def read_convergence(tree, solver):
    rowstat3 = getval(tree,
                      r"\Data\Convergence\Convergence\%s\Output\ROWSTAT3" % solver)
    err_tol2 = getval(tree,
                      r"\Data\Convergence\Convergence\%s\Output\ERR_TOL2" % solver)
    cvstat = getval(tree, r"\Data\Results Summary\Run-Status\Output\CVSTAT")
    return {"solver": solver, "ROWSTAT3": rowstat3,
            "ERR_TOL2": err_tol2, "CVSTAT": cvstat}


# --------------------------------------------------------------------------
# Build the flowsheet (shared by Part A and Part B)
# --------------------------------------------------------------------------

def build_flowsheet(app):
    tree = app.Tree
    setval(tree, r"\Data\Setup\Global\Input\INSET", "MET")
    setval(tree, r"\Data\Properties\Specifications\Input\GOPSETNAME", PROP_METHOD)
    add_comps(tree, COMPS)

    streams = ["FEED", "MIXED", "HOT", "VAP", "BOT", "RREC", "PURGE"]
    for s in streams:
        add_stream(tree, s)

    for b in ("M1", "H1", "F1", "SP1"):
        add_block(tree, b, {"M1": "Mixer", "H1": "Heater",
                            "F1": "Flash2", "SP1": "FSplit"}[b])

    # ports
    port(tree, "M1", "F(IN)", "FEED")
    port(tree, "M1", "F(IN)", "RREC")
    port(tree, "M1", "P(OUT)", "MIXED")
    port(tree, "H1", "F(IN)", "MIXED")
    port(tree, "H1", "P(OUT)", "HOT")
    port(tree, "F1", "F(IN)", "HOT")
    port(tree, "F1", "V(OUT)", "VAP")
    port(tree, "F1", "L(OUT)", "BOT")
    port(tree, "SP1", "F(IN)", "BOT")
    port(tree, "SP1", "P(OUT)", "RREC")
    port(tree, "SP1", "P(OUT)", "PURGE")

    # fresh feed: 80 kmol/h H2O + 20 kmol/h MeOH, 25 C, 1 atm
    set_feed(tree, "FEED", 298.15, 1.01325, {"WATER": 80.0, "METHANOL": 20.0})

    # block inputs
    setval(tree, r"\Data\Blocks\M1\Input\PRES", 1.01325)   # Mixer MUST set PRES
    setval(tree, r"\Data\Blocks\H1\Input\TEMP", 353.15)    # heat to 80 C
    setval(tree, r"\Data\Blocks\H1\Input\PRES", 1.01325)
    setval(tree, r"\Data\Blocks\F1\Input\PRES", 1.01325)   # adiabatic flash @ 1 atm
    setval(tree, r"\Data\Blocks\SP1\Input\FRAC\RREC", 0.8)  # 80 % recycle
    setval(tree, r"\Data\Blocks\SP1\Input\FRAC\PURGE", 0.2) # 20 % purge

    return tree


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------

def main():
    app = connect()

    # ---------------- Part A : AUTO-TEAR ----------------
    print("=" * 60)
    print("PART A  AUTO-TEAR")
    print("=" * 60)
    tree = build_flowsheet(app)

    # ROUTE A: give the recycle stream RREC a sensible initial estimate
    # (approx. 80% of fresh feed, at flash outlet conditions ~ 80 C, 1 atm)
    set_tear_estimate(tree, "RREC", 353.15, 1.01325,
                      {"WATER": 64.0, "METHANOL": 16.0})

    print("Run2 (auto-tear) ...")
    run_and_wait(app)
    blocks = ("M1", "H1", "F1", "SP1")
    statsA = {b: blkstat(tree, b) for b in blocks}
    print("BLKSTAT:", statsA)
    solverA = find_solver(tree)
    print("solver:", solverA)
    convA = read_convergence(tree, solverA) if solverA else None
    print("convergence:", convA)
    rrec_A = {c: stream_moleflow(tree, "RREC", c) for c in COMPS}
    print("RREC converged (auto):", rrec_A)

    # ---------------- Part B : MANUAL-TEAR + ASSIGNMENT ----------------
    print("=" * 60)
    print("PART B  MANUAL-TEAR + ASSIGNMENT")
    print("=" * 60)
    if solverA:
        # take manual control: designate RREC as the only torn stream
        print("Designating RREC as a manual tear on %s ..." % solverA)
        manual_tear(tree, solverA, "RREC", method="BROYDEN")
        # re-assert the initial estimate (Export/InitFromFile would reset it)
        set_tear_estimate(tree, "RREC", 353.15, 1.01325,
                          {"WATER": 64.0, "METHANOL": 16.0})
        print("Run2 (manual-tear) ...")
        run_and_wait(app)
        statsB = {b: blkstat(tree, b) for b in blocks}
        print("BLKSTAT:", statsB)
        convB = read_convergence(tree, solverA)
        print("convergence:", convB)
        rrec_B = {c: stream_moleflow(tree, "RREC", c) for c in COMPS}
        print("RREC converged (manual):", rrec_B)
    else:
        print("!! no solver found; cannot demonstrate manual tear")

    # ---------------- Summary ----------------
    summary = {
        "PART_A_auto_tear": {"BLKSTAT": statsA, "convergence": convA,
                             "RREC": rrec_A},
        "PART_B_manual_tear": {
            "BLKSTAT": statsB if solverA else None,
            "convergence": convB if solverA else None,
            "RREC": rrec_B if solverA else None},
    }
    out_json = os.path.join(OUT_DIR, "case15_results.json")
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=1)
    print("SAVED:", out_json)

    app.Quit()
    print("CASE15 DONE")


if __name__ == "__main__":
    main()
