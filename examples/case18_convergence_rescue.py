# -*- coding: utf-8 -*-
r"""case18_convergence_rescue.py
=============================
Convergence rescue for a *trending-but-unconverged* tear loop  (recipes section 38), v3.4.0.

SCENARIO
--------
A recycle loop whose tear-stream error is clearly heading for convergence -- either
monotonically decreasing, or oscillating with a shrinking envelope ("Wegstein hunting")
-- but the run stops before it closes because it ran out of iterations.  This is NOT
divergence: more passes (and a better restart guess) will close it.

TWO LEVERS (apply in this order; recipes section 38)
---------------------------------------------------
  LEVER 1  raise the iteration cap to 200 for EVERY tear method
           `\Data\Convergence\Conv-Options\Input\{WEG,BR,NEW,SEC,DIR,BOBY}_MAXIT = 200`
           (global node -- `$OLVER01` has no Input node, errors section 1.10).
           Cheap, no modelling change, zero risk.  Always do this first.

  LEVER 2  REPLACE the tear stream  ("撕裂流股复制")
           After a (partially converged) run, copy the tear stream's own
           `Output` (T / P / per-component MOLEFLOW) back into that stream's `Input`,
           then re-run.  Aspen now restarts the tear variable from the
           partially-converged state instead of the original estimate -> the loop
           closes in a few passes instead of dozens.
           (This is recipes section 33.3 Path A, but the estimate comes from the
           engine, not from engineering judgement.)

WHAT THIS TEMPLATE BUILDS
-------------------------
A deliberately "slow-starting" recycle loop so the rescue has something to rescue:

    FEED --+
           |
          M1 Mixer -- H1 Heater -- F1 Flash2 -- SP1 FSplit
           ^                                       |
           |                                       +-- PURGE  (20 %)
           |                                       |
           +-------------- RREC (80 % recycle) ----+

The recycle stream RREC is given a *deliberately poor* initial estimate (far from the
converged value) and the tear caps are lowered, so round 0 is expected NOT to close.
The driver then (a) raises the caps and (b) replaces the tear stream round by round,
logging ROWSTAT3 / TOT_ITER / ERR_TOL / seconds each round, and stops the moment
ROWSTAT3 == 0.

VALIDATION
----------
The run prints, side by side:
  * the round-by-round rescue log (round 0 = the capped/starved baseline),
  * the converged RREC composition reached by the rescue,
  * a "long-run" cross-check: a second pass with a loose cap and the ORIGINAL poor
    estimate, to prove the rescue converged to the SAME steady state (recipes 38.5
    item 4 -- the acceleration claim is only valid if the answer does not move).

VERIFY ON A REAL ASPEN PLUS V11 MACHINE before production use: the global cap nodes and
the Output->Input stream copy are the same verified surface as recipes sections 30/33,
but the round-by-round speed-up is case-dependent -- measure it, do not assume it.

Usage:
    python case18_convergence_rescue.py
Dependencies: pywin32 (managed venv or system python with pywin32).
"""

import json
import os
import sys
import time

import win32com.client

HERE = os.path.dirname(os.path.abspath(__file__))

# make the shared helpers importable when run from anywhere
sys.path.insert(0, HERE)
from _paths import outputs_root                          # noqa: E402  (stdlib only)
from common_aspen import add_comps as _ca_add_comps   # noqa: E402  (v3.7.0 verified writes)

# artifacts go to a per-user directory OUTSIDE the skill (see `_paths.py`)
OUT_DIR = os.path.join(outputs_root(), "case18_convergence_rescue")
os.makedirs(OUT_DIR, exist_ok=True)

try:
    from common_aspen import (find_solver, set_iter_caps, replace_tear_from_result,
                              rowstat3, run_with_watchdog)
except Exception:                                        # self-contained fallback
    find_solver = set_iter_caps = replace_tear_from_result = rowstat3 = None
    def run_with_watchdog(app, timeout=600, proc_names=("apmain.exe", "AspenPlus.exe")):
        app.Engine.Run2()
        t0 = time.time()
        while True:
            try:
                if not app.Engine.IsRunning:
                    break
            except Exception:
                break
            if time.time() - t0 > timeout:
                break
            time.sleep(1)
        time.sleep(2)

# --------------------------------------------------------------------------
# parameters
# --------------------------------------------------------------------------
COMPS = ["WATER", "METHANOL"]
PROP_METHOD = "NRTL"
SOLVER_HINT = "$OLVER01"

# a deliberately WRONG initial estimate for the recycle stream: the converged value of
# RREC here is ~64 kmol/h H2O + ~16 kmol/h MeOH (80 % split of the fresh feed).
BAD_ESTIMATE = {"WATER": 5.0, "METHANOL": 1.0}
GOOD_ESTIMATE = {"WATER": 64.0, "METHANOL": 16.0}

STARVED_CAP = 5          # round-0 cap: low enough that the loop is expected to run out
RESCUE_CAP = 200         # rescue cap (V11 ceiling)
MAX_ROUNDS = 5


# --------------------------------------------------------------------------
# minimal COM helpers
# --------------------------------------------------------------------------
def connect():
    app = win32com.client.DispatchEx("Apwn.Document")     # fresh instance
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
        v = n.Value
        return round(v, 6) if isinstance(v, float) else v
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
    setval(tree, r"\Data\Streams\%s\Input\TEMP\MIXED" % name, temp_k)
    setval(tree, r"\Data\Streams\%s\Input\PRES\MIXED" % name, pres_atm)
    for cid, flow in comp_flows.items():
        setval(tree, r"\Data\Streams\%s\Input\FLOW\MIXED\%s" % (name, cid), flow)


def set_cap(tree, cap):
    """Fallback local cap setter if common_aspen is unavailable."""
    if set_iter_caps is not None:
        set_iter_caps(tree, cap)
        return
    for k in ("WEG_MAXIT", "BR_MAXIT", "NEW_MAXIT", "SEC_MAXIT", "DIR_MAXIT", "BOBY_MAXIT"):
        n = tree.FindNode(r"\Data\Convergence\Conv-Options\Input\%s" % k)
        if n is not None:
            try:
                n.Value = cap
            except Exception:
                pass


def solver_name(tree):
    if find_solver is not None:
        return find_solver(tree)
    return SOLVER_HINT


def read_convergence(tree, solver):
    base = r"\Data\Convergence\Convergence\%s\Output" % solver
    return {"ROWSTAT3": getval(tree, base + r"\ROWSTAT3"),
            "TOT_ITER": getval(tree, base + r"\TOT_ITER"),
            "ERR_TOL": getval(tree, base + r"\ERR_TOL"),
            "BLKSTAT": getval(tree, base + r"\BLKSTAT"),
            "CVSTAT": getval(tree, r"\Data\Results Summary\Run-Status\Output\CVSTAT")}


def regex_stream(tree, name):
    """Read the recycle stream's converged T / P / component mole flows + total."""
    o = r"\Data\Streams\%s\Output" % name
    d = {"T_K": getval(tree, o + r"\TEMP_OUT\MIXED"),
         "P_atm": getval(tree, o + r"\PRES_OUT\MIXED"),
         "mole_kmolh": getval(tree, o + r"\MOLEFLMX\MIXED")}
    for c in COMPS:
        d["f_" + c] = getval(tree, o + r"\MOLEFLOW\MIXED\%s" % c)
    return d


# --------------------------------------------------------------------------
# flowsheet
# --------------------------------------------------------------------------
def build_flowsheet(app, recycle_estimate):
    tree = app.Tree
    setval(tree, r"\Data\Setup\Global\Input\INSET", "MET")
    setval(tree, r"\Data\Properties\Specifications\Input\GOPSETNAME", PROP_METHOD)
    add_comps(tree, COMPS)

    for s in ("FEED", "MIXED", "HOT", "VAP", "BOT", "RREC", "PURGE"):
        add_stream(tree, s)
    for b, m in (("M1", "Mixer"), ("H1", "Heater"), ("F1", "Flash2"), ("SP1", "FSplit")):
        add_block(tree, b, m)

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

    set_feed(tree, "FEED", 298.15, 1.01325, {"WATER": 80.0, "METHANOL": 20.0})
    # the recycle stream's OWN Input is the tear estimate (recipes section 33.3 Path A)
    set_feed(tree, "RREC", 353.15, 1.01325, recycle_estimate)

    setval(tree, r"\Data\Blocks\M1\Input\PRES", 1.01325)     # Mixer MUST set PRES
    setval(tree, r"\Data\Blocks\H1\Input\TEMP", 353.15)      # heat to 80 C
    setval(tree, r"\Data\Blocks\H1\Input\PRES", 1.01325)
    setval(tree, r"\Data\Blocks\F1\Input\PRES", 1.01325)
    setval(tree, r"\Data\Blocks\SP1\Input\FRAC\RREC", 0.8)
    setval(tree, r"\Data\Blocks\SP1\Input\FRAC\PURGE", 0.2)
    return tree


# --------------------------------------------------------------------------
# rescue driver  (recipes section 38.4)
# --------------------------------------------------------------------------
def rescue(app, tree, solver, cap, max_rounds=MAX_ROUNDS, replace=True):
    """Run with `cap`, and if ROWSTAT3 != 0, replace the tear stream and re-run.
    Records the round-by-round history. Returns (log, converged)."""
    log = []
    converged = False
    for rnd in range(max_rounds):
        set_cap(tree, cap)                                  # re-pin EVERY round
        t0 = time.time()
        run_with_watchdog(app, timeout=600)
        c = read_convergence(tree, solver)
        c["round"] = rnd
        c["sec"] = round(time.time() - t0, 1)
        log.append(c)
        print("  round %d: ROWSTAT3=%s TOT_ITER=%s ERR_TOL=%s BLKSTAT=%s (%.1fs)"
              % (rnd, c["ROWSTAT3"], c["TOT_ITER"], c["ERR_TOL"], c["BLKSTAT"], c["sec"]))
        if c["ROWSTAT3"] == 0:
            converged = True
            break
        if not replace:
            break
        # REPLACE: copy the tear stream's current Output back into its Input
        if replace_tear_from_result is not None:
            replace_tear_from_result(tree, solver, COMPS)
        else:
            o = r"\Data\Streams\RREC\Output"
            i = r"\Data\Streams\RREC\Input"
            T, P = getval(tree, o + r"\TEMP_OUT\MIXED"), getval(tree, o + r"\PRES_OUT\MIXED")
            if T is not None:
                setval(tree, i + r"\TEMP\MIXED", T)
            if P is not None:
                setval(tree, i + r"\PRES\MIXED", P)
            for cc in COMPS:
                f = getval(tree, o + r"\MOLEFLOW\MIXED\%s" % cc)
                if f is not None:
                    setval(tree, i + r"\FLOW\MIXED\%s" % cc, f)
            print("    (replaced RREC estimate from its own Output)")
    return log, converged


# --------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------
def main():
    app = connect()
    print("=" * 68)
    print("CASE18  convergence rescue for a trending-but-unconverged tear loop")
    print("=" * 68)

    tree = build_flowsheet(app, BAD_ESTIMATE)

    # --- PHASE 0: starved baseline -- low cap + poor estimate -> expected NOT to close
    print("\n[PHASE 0] starved baseline: cap=%d, deliberately poor RREC estimate %s"
          % (STARVED_CAP, BAD_ESTIMATE))
    set_cap(tree, STARVED_CAP)
    run_with_watchdog(app, timeout=600)
    solver = solver_name(tree)
    print("  solver:", solver)
    if solver is None:
        print("!! no convergence block appeared -- this flowsheet has no tear loop?")
        app.Quit()
        return
    base = read_convergence(tree, solver)
    base["RREC"] = regex_stream(tree, "RREC")
    print("  PHASE 0:", base)

    # --- PHASE 1: LEVER 1 (raise caps to 200) + LEVER 2 (replace the tear stream)
    print("\n[PHASE 1] rescue: cap=%d + tear-stream replacement" % RESCUE_CAP)
    log1, ok1 = rescue(app, tree, solver, RESCUE_CAP, max_rounds=MAX_ROUNDS, replace=True)
    rrec_rescue = regex_stream(tree, "RREC")
    final1 = read_convergence(tree, solver)
    print("  PHASE 1 converged:", ok1)
    print("  PHASE 1 RREC:", rrec_rescue)

    # --- PHASE 2: cross-check -- same loop, loose cap, ORIGINAL poor estimate.
    #     The rescue answer must match this "long-run" answer (recipes 38.5 item 4).
    print("\n[PHASE 2] cross-check: loose cap + original poor estimate (no rescue)")
    app2 = connect()
    tree2 = build_flowsheet(app2, BAD_ESTIMATE)
    set_cap(tree2, RESCUE_CAP)                     # only lever 1 -- let it grind it out
    run_with_watchdog(app2, timeout=600)
    solver2 = solver_name(tree2)
    long_run = read_convergence(tree2, solver2) if solver2 else {}
    rrec_long = regex_stream(tree2, "RREC")
    print("  PHASE 2:", long_run)
    print("  PHASE 2 RREC:", rrec_long)
    app2.Quit()

    # --- verdict
    def close(a, b, tol=1e-3):
        if a is None or b is None:
            return None
        return abs(a - b) <= tol * max(1.0, abs(a))

    verdict = {
        "phase0_starved": base,
        "phase1_rescue_log": log1,
        "phase1_converged": ok1,
        "phase1_RREC": rrec_rescue,
        "phase1_final": final1,
        "phase2_long_run": long_run,
        "phase2_RREC": rrec_long,
        "same_steady_state": {c: close(rrec_rescue.get("f_" + c), rrec_long.get("f_" + c))
                              for c in COMPS},
        "speedup_rounds": len(log1),
    }
    out = os.path.join(OUT_DIR, "case18_results.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(verdict, f, ensure_ascii=False, indent=1, default=str)
    print("\nSAVED:", out)
    print("VERDICT: rescue converged = %s ; same steady state = %s"
          % (ok1, verdict["same_steady_state"]))

    app.Quit()
    print("CASE18 DONE")


if __name__ == "__main__":
    main()
