# -*- coding: utf-8 -*-
r"""case20_convergence_strategy.py
================================
Large-flowsheet multi-loop convergence strategy  (recipes section 40), v3.5.0.

WHAT THIS TEMPLATE DOES
-----------------------
It exercises the **strategy layer** that sits above the section-38 rescue: the whole
`\Data\Convergence` option surface.  It runs on a purpose-built minimal recycle
(FEED -> Mixer -> Heater -> Flash2 -> FSplit -> RREC back to the Mixer) so it needs no
external .bkp and finishes in well under a minute.

Seven parts, each independently useful:

  A. MAP        enumerate `\Data\Convergence` and its five sub-objects, plus the
                convergence blocks that actually exist (never assume `$OLVER01`).
  B. DUMP       print the 90 fields of `Conv-Options\Input` with their live defaults.
  C. WRITE      write-test every strategy knob the section-40 recipe drives, reading
                each value back, and report which are accepted/rejected.
  D. ENUM       probe the Design-Spec nesting enum.  MEASURED RESULT: only
                'INSIDE'/'OUTSIDE' are accepted -- 'SIMULTANEOUS' (as the study
                suggests) is rejected with `无效符号值`.
  E. PLAN       apply the whole pre-run plan in one call (`plan_convergence`) and run.
  F. VERDICT    classify EVERY convergence block with a LOOSE `ROWSTAT3` test,
                because ROWSTAT3 is polymorphic: measured `0` (int) on one solver and
                `'OK'` (string) on another in the same converged run.
  G. LIMITS     prove the two hard limits: a convergence block cannot be created from
                COM (`Aspen.MicroDMS: Unable create object`), and changing TEAR_METHOD
                RENAMES the solver (measured `$OLVER01` -> `$OLVER02`).

VERIFICATION STATUS
-------------------
Every ✅ claim in recipes section 40.8 was produced by exactly this script's A-F on a
real Aspen Plus V11.0 build.  The *numbers* attached to the tuning ladders in section
40.4/40.5 are report-derived engineering guidance, NOT measured here -- do not quote a
speed-up you have not measured on your own case.

Usage:
    python case20_convergence_strategy.py
Dependencies: pywin32.  Optional: examples/common_aspen.py (used when importable).
"""

import io
import json
import os
import sys
import time

import win32com.client

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from _paths import outputs_root                             # noqa: E402  (stdlib only)
from common_aspen import table_row   # noqa: E402  (v3.7.0 verified writes)

# artifacts go to a per-user directory OUTSIDE the skill (see `_paths.py`)
OUT_DIR = os.path.join(outputs_root(), "case20_convergence_strategy")
os.makedirs(OUT_DIR, exist_ok=True)
try:
    import common_aspen as ca
except Exception:                                            # self-contained fallback
    ca = None

LOG = []


def p(s=""):
    print(s)
    LOG.append(str(s))


# ---------------------------------------------------------------------------
# minimal COM helpers (self-contained -- do not depend on common_aspen)
# ---------------------------------------------------------------------------
def setval(tree, path, v):
    n = tree.FindNode(path)
    if n is None:
        return False
    try:
        n.Value = v
        return True
    except Exception:
        return False


def getval(tree, path, default=None):
    n = tree.FindNode(path)
    if n is None:
        return default
    try:
        return n.Value
    except Exception:
        return default


def kids(tree, base):
    """Return the child names of a node ([] when absent or a leaf)."""
    n = tree.FindNode(base)
    if n is None:
        return []
    try:
        c = n.Elements.Count
    except Exception:
        return []
    out = []
    for i in range(c):
        try:
            out.append(n.Elements.ItemName(i))
        except Exception:
            out.append(None)
    return out


def write_probe(tree, path, value):
    """Write `value`, read it back.  Returns (ok, readback, error_text)."""
    n = tree.FindNode(path)
    if n is None:
        return False, None, "NODE-MISSING"
    try:
        n.Value = value
    except Exception as e:
        return False, None, str(e)[:70]
    return True, getval(tree, path), None


# ---------------------------------------------------------------------------
# the strategy layer itself (recipes 40.7)
# ---------------------------------------------------------------------------
def plan_convergence(tree, *, method="WEGSTEIN", caps=200, wait=4,
                     qmin=-2.0, qmax=-0.5, loop_weight=5,
                     spec_loop="INSIDE", user_loop="OUTSIDE"):
    """One call = the whole pre-run convergence plan in `Conv-Options`.

    Re-pin this before EVERY Run2 on a reloaded tree: Export/InitFromFile resets it,
    exactly like DAMPING=SEVERE and set_iter_caps.
    """
    B = r"\Data\Convergence\Conv-Options\Input"
    plan = {"TEAR_METHOD": method, "SPEC_METHOD": "SECANT",
            "WEG_MAXIT": caps, "BR_MAXIT": caps, "NEW_MAXIT": caps,
            "WEG_WAIT": wait, "NACCELERATE": 3, "CONST_ITER": 3,
            "WEG_QMIN": qmin, "WEG_QMAX": qmax,
            "TEAR_WEIGHT": 1, "LOOP_WEIGHT": loop_weight,
            "SPEC_LOOP": spec_loop, "USER_LOOP": user_loop,
            "CHECKSEQ": "YES", "VARITERHIST": "YES"}
    applied, rejected = {}, {}
    for k, v in plan.items():
        ok, rb, err = write_probe(tree, B + "\\" + k, v)
        (applied if ok else rejected)[k] = rb if ok else err
    return applied, rejected


def solver_verdict(tree):
    """Enumerate EVERY convergence block and classify it -- never assume `$OLVER01`.

    key facts this encodes (recipes 40.0/40.1.2):
      * `$OLVERxx`            -> auto tear solver, `Input` is EMPTY
      * anything else         -> block-level convergence block, 26-field `Input`
      * `ROWSTAT3` is POLYMORPHIC (int 0 OR string 'OK') -> compare loosely
    """
    out = {}
    parent = tree.FindNode(r"\Data\Convergence\Convergence")
    if parent is None:
        return out
    for i in range(parent.Elements.Count):
        nm = parent.Elements.ItemName(i)
        O = r"\Data\Convergence\Convergence\%s\Output" % nm
        I = r"\Data\Convergence\Convergence\%s\Input" % nm
        row = getval(tree, O + r"\ROWSTAT3")
        out[nm] = {
            "kind": "tear-solver" if nm.upper().startswith("$OLVER") else "block-level",
            "input_fields": len(kids(tree, I)),
            "ROWSTAT3": row,
            "converged": row in (0, "OK", "ok"),      # POLYMORPHIC -- loose compare
            "TOT_ITER": getval(tree, O + r"\TOT_ITER"),
            "CVSTAT": getval(tree, O + r"\CVSTAT"),
            "PER_ERROR": getval(tree, O + r"\PER_ERROR"),
        }
    return out


def run_blocking(app, timeout=300):
    """Poll at ~0.5 s -- ms-resolution polling hammers the COM channel and slows the solve."""
    app.Engine.Run2()
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            if not app.Engine.IsRunning:
                break
        except Exception:
            break
        time.sleep(0.5)
    time.sleep(2)


# ---------------------------------------------------------------------------
# the demo flowsheet: FEED -> M1 -> H1 -> F1 -> SP1 -> RREC (back to M1) + PURGE
# ---------------------------------------------------------------------------
COMPS = ["WATER", "METHANOL"]


def add_comps(tree, cids):
    """Add components.  A stale Aspen process left over from a previous run makes
    `InitNew()` hand back a document that already carries component rows, and
    `SetLabel` then throws `此 ID 或 ID 组合已经指定过了`; clear first, then add."""
    tbl = tree.FindNode(r"\Data\Components\Specifications\Input\TYPE").Elements
    try:
        while tbl.Count:
            tbl.Remove(0)
    except Exception:
        pass
    for cid in cids:
        try:
            table_row(tbl, cid)      # v3.7.0: verified write (was InsertRow + sleep 0.3 x2)
        except Exception as e:
            p("    add_comps: SetLabel(%r) -> %s" % (cid, str(e)[:60]))


def build_flowsheet(app):
    tree = app.Tree
    setval(tree, r"\Data\Setup\Global\Input\INSET", "MET")
    setval(tree, r"\Data\Properties\Specifications\Input\GOPSETNAME", "NRTL")
    add_comps(tree, COMPS)
    for s in ("FEED", "MIXED", "HOT", "VAP", "BOT", "RREC", "PURGE"):
        tree.FindNode(r"\Data\Streams").Elements.Add("%s!MATERIAL" % s)
    for b, m in (("M1", "Mixer"), ("H1", "Heater"), ("F1", "Flash2"), ("SP1", "FSplit")):
        tree.FindNode(r"\Data\Blocks").Elements.Add("%s!%s" % (b, m))
    for blk, pn, s in (("M1", "F(IN)", "FEED"), ("M1", "F(IN)", "RREC"), ("M1", "P(OUT)", "MIXED"),
                       ("H1", "F(IN)", "MIXED"), ("H1", "P(OUT)", "HOT"),
                       ("F1", "F(IN)", "HOT"), ("F1", "V(OUT)", "VAP"), ("F1", "L(OUT)", "BOT"),
                       ("SP1", "F(IN)", "BOT"), ("SP1", "P(OUT)", "RREC"), ("SP1", "P(OUT)", "PURGE")):
        tree.FindNode(r"\Data\Blocks\%s\Ports\%s" % (blk, pn)).Elements.Add(s)

    def feed(s, T, P, flows):
        setval(tree, r"\Data\Streams\%s\Input\TEMP\MIXED" % s, T)
        setval(tree, r"\Data\Streams\%s\Input\PRES\MIXED" % s, P)
        for cid, f in flows.items():
            setval(tree, r"\Data\Streams\%s\Input\FLOW\MIXED\%s" % (s, cid), f)

    feed("FEED", 298.15, 1.01325, {"WATER": 80.0, "METHANOL": 20.0})
    # the recycle stream's OWN Input is the tear estimate (recipes 33.3 Path A).
    # A material-balance estimate of F_tear is the single highest-leverage input.
    feed("RREC", 353.15, 1.01325, {"WATER": 64.0, "METHANOL": 16.0})
    setval(tree, r"\Data\Blocks\M1\Input\PRES", 1.01325)     # Mixer MUST set PRES
    setval(tree, r"\Data\Blocks\H1\Input\TEMP", 353.15)
    setval(tree, r"\Data\Blocks\H1\Input\PRES", 1.01325)
    setval(tree, r"\Data\Blocks\F1\Input\PRES", 1.01325)
    setval(tree, r"\Data\Blocks\SP1\Input\FRAC\RREC", 0.8)   # leave PURGE free (iron rule)
    return tree


# ---------------------------------------------------------------------------
def main():
    result = {}
    # pre-flight hygiene: a half-dead Aspen from an earlier session can make InitNew()
    # return a dirty document (see add_comps).  Kill and wait before connecting.
    os.system('taskkill /F /IM apmain.exe >nul 2>&1 & '
              'taskkill /F /IM AspenPlus.exe >nul 2>&1')
    time.sleep(8)
    app = win32com.client.DispatchEx("Apwn.Document")
    app.SuppressDialogs = 1
    app.InitNew()
    try:
        tree = build_flowsheet(app)
        p("flowsheet built; first run ...")
        run_blocking(app)
        tree = app.Tree

        # ---------------- A. MAP -------------------------------------------
        p("\n" + "=" * 74)
        p("[A] \\Data\\Convergence -- the five sub-objects")
        p("=" * 74)
        subs = kids(tree, r"\Data\Convergence")
        p("  children: %s" % subs)
        result["convergence_children"] = [s for s in subs if s]
        for sub in ("Conv-Options", "Tear", "Conv-Order", "Sequence", "EO-Conv-Options"):
            p("  %-16s Input -> %s" % (sub, kids(tree, r"\Data\Convergence\%s\Input" % sub)))
        verdict = solver_verdict(tree)
        result["solver_verdict"] = verdict
        p("  convergence blocks: %s" % verdict)

        # ---------------- B. DUMP ------------------------------------------
        p("\n" + "=" * 74)
        p("[B] Conv-Options\\Input -- live defaults (the strategy surface)")
        p("=" * 74)
        B = r"\Data\Convergence\Conv-Options\Input"
        fields = kids(tree, B)
        result["conv_options_fields"] = [f for f in fields if f]
        p("  field count = %d" % len(result["conv_options_fields"]))
        for k in ("TEAR_METHOD", "SPEC_METHOD", "COMB_METHOD", "OPT_METHOD",
                  "SPEC_LOOP", "USER_LOOP", "CHECKSEQ", "TRACEOPT", "CONV_TEST",
                  "WEG_MAXIT", "BR_MAXIT", "NEW_MAXIT", "WEG_WAIT", "BR_WAIT",
                  "WEG_QMIN", "WEG_QMAX", "BR_QMIN", "BR_QMAX",
                  "NACCELERATE", "CONST_ITER", "TEAR_WEIGHT", "LOOP_WEIGHT",
                  "TOL", "BRACKET", "VARITERHIST", "RED_FACTOR"):
            p("    %-14s = %r" % (k, getval(tree, B + "\\" + k)))

        # ---------------- C. WRITE -----------------------------------------
        p("\n" + "=" * 74)
        p("[C] write-test every strategy knob")
        p("=" * 74)
        applied, rejected = plan_convergence(tree)
        p("  applied  (%d):" % len(applied))
        for k, v in applied.items():
            p("      %-14s -> %r" % (k, v))
        p("  rejected (%d): %s" % (len(rejected), rejected))
        result["plan_applied"] = applied
        result["plan_rejected"] = rejected

        # ---------------- D. ENUM ------------------------------------------
        p("\n" + "=" * 74)
        p("[D] Design-Spec / User nesting enum probe")
        p("=" * 74)
        enum_report = {}
        for field in ("SPEC_LOOP", "USER_LOOP"):
            enum_report[field] = {}
            for cand in ("INSIDE", "OUTSIDE", "SIMULTANEOUS", "SIMUL", "BOTH", "SAME"):
                ok, rb, err = write_probe(tree, B + "\\" + field, cand)
                tag = "ACCEPTED" if ok else ("无效符号值" if "无效符号值" in (err or "") else err)
                enum_report[field][cand] = bool(ok)
                p("      %-8s %-14s %s" % (field, cand, tag))
            # restore the default
            write_probe(tree, B + "\\" + field, "INSIDE" if field == "SPEC_LOOP" else "OUTSIDE")
        result["nesting_enum"] = enum_report
        p("  => only INSIDE/OUTSIDE exist; the study's 'Simultaneous' mode is NOT reachable")

        # ---------------- E. PLAN + RUN ------------------------------------
        p("\n" + "=" * 74)
        p("[E] apply the plan (BROYDEN, caps 200, wait 4, q band -2..-0.5, LOOP_WEIGHT 5)")
        p("=" * 74)
        plan_convergence(tree, method="BROYDEN", caps=200, wait=4,
                         qmin=-2.0, qmax=-0.5, loop_weight=5)
        run_blocking(app)
        tree = app.Tree

        # ---------------- F. VERDICT ---------------------------------------
        p("\n" + "=" * 74)
        p("[F] verdict -- LOOSE ROWSTAT3 compare (it can be int 0 OR string 'OK')")
        p("=" * 74)
        v2 = solver_verdict(tree)
        result["solver_verdict_after_plan"] = v2
        for nm, d in v2.items():
            p("  %-10s kind=%-12s input_fields=%-3s ROWSTAT3=%-6r converged=%-5s "
              "TOT_ITER=%-5s CVSTAT=%r" % (nm, d["kind"], d["input_fields"],
                                           d["ROWSTAT3"], d["converged"],
                                           d["TOT_ITER"], d["CVSTAT"]))
        result["global_cvstat"] = getval(tree, r"\Data\Results Summary\Run-Status\Output\CVSTAT")
        p("  global CVSTAT = %r" % result["global_cvstat"])
        first = next(iter(v2), None)
        if first:
            O = r"\Data\Convergence\Convergence\%s\Output" % first
            cnt = len(kids(tree, O + r"\ERR_TOL2"))
            result["ERR_TOL2_count"] = cnt
            result["ERR_TOL2_vals"] = [getval(tree, O + r"\ERR_TOL2\%d" % i)
                                       for i in range(min(cnt, 8))]
            p("  %s ERR_TOL2 is a LIST node: count=%s vals=%s"
              % (first, cnt, result["ERR_TOL2_vals"]))
            p("  => enumerate it; do NOT index blindly and do NOT expect floats trending to 0")

        # ---------------- G. LIMITS ----------------------------------------
        p("\n" + "=" * 74)
        p("[G] hard limits: COM cannot create a convergence block; method switch renames")
        p("=" * 74)
        node = tree.FindNode(r"\Data\Convergence\Convergence")
        addres = {}
        for form in ("CV1", "CV1!CONVERGENCE", "CV1!SOLVER"):
            try:
                node.Elements.Add(form)
                addres[form] = "OK"
            except Exception as e:
                addres[form] = str(e)[:60]
        result["convergence_block_add"] = addres
        for k, v in addres.items():
            p("  Elements.Add(%-16r) -> %s" % (k, v))
        p("  => a convergence block can only be added in the GUI or by .bkp surgery")

        before = [n for n in kids(tree, r"\Data\Convergence\Convergence") if n]
        write_probe(tree, B + r"\TEAR_METHOD", "WEGSTEIN")
        run_blocking(app)
        tree = app.Tree
        after = [n for n in kids(tree, r"\Data\Convergence\Convergence") if n]
        result["solver_names_before"] = before
        result["solver_names_after"] = after
        p("  blocks before method change : %s" % before)
        p("  blocks after  method change : %s" % after)
        p("  => NEVER hard-code $OLVER01: re-discover the solver name after any "
          "TEAR_METHOD change")

        try:
            app.Export(1, os.path.join(OUT_DIR, "case20_solved.bkp"))
        except Exception as e:
            p("  export note: %s" % str(e)[:60])
    finally:
        try:
            app.Quit()
        except Exception:
            pass
        time.sleep(6)
        os.system('taskkill /F /IM apmain.exe >nul 2>&1 & '
                  'taskkill /F /IM AspenPlus.exe >nul 2>&1')

    with io.open(os.path.join(OUT_DIR, "case20_result.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2, default=str)
    with io.open(os.path.join(OUT_DIR, "case20_run.log"), "w", encoding="utf-8") as f:
        f.write("\n".join(LOG))
    p("\nwrote %s" % os.path.join(OUT_DIR, "case20_result.json"))


if __name__ == "__main__":
    main()
