# -*- coding: utf-8 -*-
"""case23 — Pump input template (standalone; all 4 OPT_SPEC modes + explicit EFF).

Field-verified on Aspen Plus V11 (2026-10). Copy the marked "pump input" block into
any flowsheet to add a pump correctly and fast. This template builds four pumps, one
per spec mode, all on identical liquid feeds, and asserts every block reaches
BLKSTAT=0.

It also documents the three recurring pump-input errors so you never hit them again:

  1. ZUPC01.3 "NO PRESSURE SPECIFICATIONS ARE GIVEN"
       -> OPT_SPEC was left at its default None, OR the value node
          (PRES / DELP / PRATIO / POWER) was never written. Both are required.
  2. "无效符号值" (invalid symbol value)
       -> Pump OPT_SPEC was given a Valve value such as 'P-OUT' / 'P-DROP'.
          Pump uses plain words only; 'P-OUT' belongs to Valve OPT_DESIGN.
  3. BRAKE_POWER disagrees with your hand calculation
       -> EFF was left unwritten. The engine default is a FLOW-DEPENDENT internal
          correlation (observed ~0.30 at 100 kmol/h, ~0.51 at 1000 kmol/h),
          NOT 1.0 and NOT the fixed 0.72 (0.72 is Compr's SEFF default).
          Always set EFF explicitly.

MET units: TEMP=K, PRES=atm, FLOW=kmol/h, POWER=kW.

Runtime artifacts (bkp/his) go to OUTPUT_DIR — outside the skill, never committed.
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common_aspen import (connect, setval, getval, add_comps, add_stream, add_block,
                          port, run_and_wait, blkstat, collect_diagnostics,
                          export_bkp, OUTPUT_DIR)

# ---- tweakables ----
COMPS = ["WATER"]
FEED_T_K = 298.15        # 25 C
FEED_P_ATM = 1.0         # 1 atm
FEED_FLOW = 100.0        # kmol/h
EFF = 0.7               # ALWAYS set explicitly (see error #3 above)

# (block, OPT_SPEC, value_node, value) — one pump per mode
# P1 outlet = 3 atm ; P2 rise 2 atm -> 3 atm ; P3 ratio 3 -> 3 atm ; P4 brake 0.2 kW
SPECS = [
    ("P1", "PRES",   "PRES",   3.0),
    ("P2", "DELP",   "DELP",   2.0),
    ("P3", "PRATIO", "PRATIO", 3.0),
    ("P4", "POWER",  "POWER",  0.2),
]


def build(app):
    """Build the flowsheet and write every pump input (this is the part to copy)."""
    tree = app.Tree
    setval(tree, r"\Data\Setup\Global\Input\INSET", "MET")
    setval(tree, r"\Data\Properties\Specifications\Input\GOPSETNAME", "PENG-ROB")
    add_comps(tree, COMPS)

    for i, (blk, mode, vnode, val) in enumerate(SPECS, 1):
        feed, prod = "FEED%d" % i, "PROD%d" % i
        add_stream(tree, feed)
        add_stream(tree, prod)
        add_block(tree, blk, "Pump")
        port(tree, blk, "F(IN)", feed)
        port(tree, blk, "P(OUT)", prod)

        # liquid feed: 25 C, 1 atm, 100 kmol/h (MET: TEMP=K, PRES=atm, FLOW=kmol/h)
        setval(tree, r"\Data\Streams\%s\Input\TEMP\MIXED" % feed, FEED_T_K)
        setval(tree, r"\Data\Streams\%s\Input\PRES\MIXED" % feed, FEED_P_ATM)
        setval(tree, r"\Data\Streams\%s\Input\FLOW\MIXED\%s" % (feed, COMPS[0]), FEED_FLOW)

        # ---- pump input (copy from here) ----
        setval(tree, r"\Data\Blocks\%s\Input\EFF" % blk, EFF)            # explicit, not default
        setval(tree, r"\Data\Blocks\%s\Input\OPT_SPEC" % blk, mode)      # pick ONE mode FIRST
        setval(tree, r"\Data\Blocks\%s\Input\%s" % (blk, vnode), val)    # then its value node
        # ---- (copy to here) ----
    return tree


def _fmt(x, w=9, d=4):
    if x is None:
        return "None".rjust(w)
    return "%*.*f" % (w, d, x)


def report(tree):
    # NOTE: Output\EFF is always None (EFF is an input-only parameter, not echoed
    # to Output) — so we print the EFF you set, and you can verify BRAKE*EFF≈FLUID.
    print("\n%-4s %-8s %9s %9s %10s %10s %7s %9s %9s"
          % ("BLK", "OPT_SPEC", "POC[atm]", "DELP", "BRAKE[kW]", "FLUID[kW]", "EFF(in)",
             "NPSH", "BLKSTAT"))
    for i, (blk, mode, _, _) in enumerate(SPECS, 1):
        g = lambda n: getval(tree, r"\Data\Blocks\%s\Output\%s" % (blk, n))
        poc, delp = g("POC"), g("DELP_CAL")
        bp, fp, npsh = g("BRAKE_POWER"), g("FLUID_POWER"), g("NPSH-AVAIL")
        bs = blkstat(tree, blk)
        print("%-4s %-8s %s %s %s %s %s %s %9s"
              % (blk, mode, _fmt(poc), _fmt(delp), _fmt(bp, 10, 5), _fmt(fp, 10, 5),
                 _fmt(EFF, 7, 4), _fmt(npsh), bs))


def main():
    app = connect()
    tree = build(app)
    run_and_wait(app)
    diag = collect_diagnostics(app, tree, outdir=OUTPUT_DIR, stem="case23_pump",
                               history="always", export=False, report=False)
    report(tree)
    export_bkp(app, "case23_pump_input.bkp")
    print("\nclean =", diag["clean"], "| reasons =", diag.get("reasons", [])[:4])

    fails = [(b, blkstat(tree, b)) for (b, _, _, _) in SPECS if blkstat(tree, b) != 0]
    if fails or not diag["clean"]:
        print("FAILED blocks:", fails)
        print("per_error:", diag.get("per_error", [])[:8])
        print("his_errors:", diag.get("history", {}).get("errors", [])[:8])
        app.Quit()
        time.sleep(8)
        sys.exit(1)

    print("ALL 4 PUMPS BLKSTAT=0 — case23 template verified.")
    app.Quit()
    time.sleep(8)


if __name__ == "__main__":
    main()
