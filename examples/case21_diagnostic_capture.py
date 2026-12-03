# -*- coding: utf-8 -*-
"""Case 21 (recipes §41, v3.6.0): COMPLETE error/warning capture.

Demonstrates the v3.6.0 diagnostic surface on a live V11.0 document:

  Part A  build FEED -> Heater H1 with NO specification, Run2
          -> input-translation SEVERE ERROR.  Every "classic" surface is EMPTY
             (Run-Status\\Output does not even exist, BLKSTAT/BLKMSG are None,
             ExportReport produces nothing) -- yet the exported History file
             carries the verbatim message AND the node's COMPSTATUS bitmask
             flags INPUT_INCOMPLETE.  This is precisely the class of message the
             pre-3.6.0 recipe could not see.

  Part B  supply the missing spec, Reinit + Run2
          -> clean; the same collector now reports CLEAN and prints the
             Run-Status matrix.

  Part C  add ACETONE and switch to PENG-ROB, Reinit + Run2
          -> the flowsheet CONVERGES (every block BLKSTAT=0, BLKMSG=None,
             UOSSTAT=0) yet the property system raises
             `*   WARNING IN PHYSICAL PROPERTY SYSTEM (LCLIMS.4)` /
             `UPPER BOUND VIOLATED FOR COMPONENT ACETONE`.  Demonstrates the
             warning-only path: `ITSTAT=4`, the global PER_ERROR LIST node, and
             the `.his` warnings bucket -- none of which a BLKSTAT-based check
             would ever see.

Run:  python case21_diagnostic_capture.py
      (artifacts go to <outputs_root()>/case21_diagnostics/, OUTSIDE the skill)
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from common_aspen import (connect, setval, getval, add_comps, add_stream,
                          add_block, port, set_feed, run_and_wait,
                          collect_diagnostics, report_diagnostics,
                          export_as, set_diagnostics, com_error_str,
                          HAP_EXPORT, HAP_REPORT, HAP_COMPSTATUS, outputs_root)

# artifacts go to a per-user directory OUTSIDE the skill (see `_paths.py`)
OUT = os.path.join(outputs_root(), "case21_diagnostics")


def build(app):
    tree = app.Tree
    setval(tree, r"\Data\Setup\Global\Input\INSET", "MET")
    setval(tree, r"\Data\Setup\Global\Input\OUTSET", "MET")
    add_comps(tree, ["WATER"])
    setval(tree, r"\Data\Properties\Specifications\Input\GBASEOPSET", "STEAMNBS")
    add_stream(tree, "FEED")
    add_stream(tree, "HOUT")
    add_block(tree, "H1", "Heater")
    set_feed(tree, "FEED", 300.0, 1.0, {"WATER": 100.0})
    # NOTE: deliberately do NOT write H1's Input\TEMP / \PRES here.
    port(tree, "H1", "F(IN)", "FEED")
    port(tree, "H1", "P(OUT)", "HOUT")
    return tree


def main():
    os.makedirs(OUT, exist_ok=True)
    app = connect()
    tree = build(app)

    # Ask for a deep trace BEFORE the run so the .his of THIS run is detailed.
    set_diagnostics(tree, level=6, limit=200)

    print("=" * 78)
    print("PART A -- H1 has no specification: input-translation SEVERE ERROR")
    print("=" * 78)
    run_and_wait(app)

    print("\nclassic surfaces:")
    print("  Run-Status\\Output node exists : %s"
          % (tree.FindNode(r"\Data\Results Summary\Run-Status\Output") is not None))
    print("  H1 \\Output\\BLKSTAT            : %r"
          % getval(tree, r"\Data\Blocks\H1\Output\BLKSTAT"))
    print("  H1 \\Output\\BLKMSG             : %r"
          % getval(tree, r"\Data\Blocks\H1\Output\BLKMSG"))
    print("  H1 \\Output\\PER_ERROR          : %r"
          % getval(tree, r"\Data\Blocks\H1\Output\PER_ERROR"))
    try:
        cs = int(tree.FindNode(r"\Data\Blocks\H1").AttributeValue(12))
        print("  H1 HAP_COMPSTATUS              : 0x%X  %s"
              % (cs, [n for n, b in HAP_COMPSTATUS.items() if cs & b]))
    except Exception as e:
        print("  H1 HAP_COMPSTATUS              : %s" % com_error_str(e))

    diag_a = collect_diagnostics(app, tree, outdir=OUT, stem="part_a",
                                 export=True)
    print("\n" + report_diagnostics(diag_a))
    print("\n.his SEVERE-ERROR lines:")
    for x in (diag_a.get("history", {}).get("severe") or [])[:8]:
        print("   > " + x)

    print("\n" + "=" * 78)
    print("PART B -- supply H1 TEMP/PRES, re-run")
    print("=" * 78)
    setval(tree, r"\Data\Blocks\H1\Input\TEMP", 350.0)
    setval(tree, r"\Data\Blocks\H1\Input\PRES", 1.0)
    app.Engine.Reinit()
    run_and_wait(app)
    diag_b = collect_diagnostics(app, tree, outdir=OUT, stem="part_b",
                                 export=True)
    print("\n" + report_diagnostics(diag_b))

    print("\n" + "=" * 78)
    print("PART C -- add ACETONE + PENG-ROB: converges, yet the property system warns")
    print("=" * 78)
    add_comps(tree, ["ACETONE"])
    setval(tree, r"\Data\Properties\Specifications\Input\GBASEOPSET", "PENG-ROB")
    setval(tree, r"\Data\Streams\FEED\Input\FLOW\MIXED\WATER", 50.0)
    setval(tree, r"\Data\Streams\FEED\Input\FLOW\MIXED\ACETONE", 50.0)
    app.Engine.Reinit()
    run_and_wait(app)
    diag_c = collect_diagnostics(app, tree, outdir=OUT, stem="part_c",
                                 export=True)
    print("\n" + report_diagnostics(diag_c))
    print("\n  >> every classic surface looks healthy here:")
    blocks = tree.FindNode(r"\Data\Blocks")
    names = []
    try:
        for i in range(blocks.Elements.Count):
            el = blocks.Elements(i)
            if el is not None:
                names.append(el.Name)
    except Exception:
        names = []
    for b in names:
        try:
            cs = int(tree.FindNode(r"\Data\Blocks\%s" % b).AttributeValue(12))
            csn = [n for n, bit in HAP_COMPSTATUS.items() if cs & bit]
        except Exception:
            csn = ["<n/a>"]
        print("     %-4s BLKSTAT=%-5r BLKMSG=%-6r PER_ERROR=%-4r COMPSTATUS=%s"
              % (b, getval(tree, r"\Data\Blocks\%s\Output\BLKSTAT" % b),
                 getval(tree, r"\Data\Blocks\%s\Output\BLKMSG" % b),
                 getval(tree, r"\Data\Blocks\%s\Output\PER_ERROR" % b), csn))
    print("     yet ITSTAT=%r and the PER_ERROR list yields %d row(s)"
          % (diag_c["status"].get("ITSTAT"), len(diag_c["per_error"])))

    print("\nfiles written:")
    for f in sorted(os.listdir(OUT)):
        print("   %-24s %8d B" % (f, os.path.getsize(os.path.join(OUT, f))))

    app.Quit()


if __name__ == "__main__":
    main()
