# -*- coding: utf-8 -*-
"""case24 — Unified iteration-cap strategy: set_all_iter_caps + detect_trending (field-verified V11).

Demonstrates the §38 / §40 convergence-rescue strategy end to end:

  1. set_all_iter_caps(200) pins EVERY convergence cap in ONE call:
       - global tear-method caps: WEG/BR/NEW/SEC/DIR/SQP/BOBY _MAXIT
       - block-level convergence-block MAXIT (named blocks, not $OLVERxx)
       - RadFrac MAXOL/RS_MAXIT -> 200, MAXIL -> 50, LL_MAXIT -> 100 (legal ceilings)
       - EO-mode MAXIT (if present)
       - per-block FLASH_MAXIT -> 200
  2. detect_trending(tree) reads every solver (CVSTAT / ROWSTAT3 / TOT_ITER) AND the global
     run status, and reports whether the loop is *trending* (would converge given more
     passes) vs *divergent*.
  3. Rescue loop: starve the caps (cap=1) -> detect_trending=True (global CVSTAT != 0) ->
     set_all_iter_caps(200) + re-run -> converged.

The flowsheet deliberately mixes a recycle tear loop (WATER), a binary RadFrac
(METHANOL/WATER) and a Design-Spec (DS-1: PROD2 MeOH mass-frac target by varying B1 RR)
so every cap surface above is exercised.
Artifacts go to OUTPUT_DIR (outside the skill, never committed).

NOTE on block-level MAXIT: this model's only convergence blocks are the auto-tear solvers
($OLVERxx), which have no Input\\MAXIT of their own -- their cap IS the global WEG/BR/...
_MAXIT that step 1 already pins.  User-created "Convergence" blocks (named, non-$OLVER)
would additionally get their Input\\MAXIT pinned by the same call.
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common_aspen import (connect, setval, getval, add_comps, add_stream, add_block,
                          port, run_and_wait, blkstat, set_all_iter_caps, detect_trending,
                          table_row, export_bkp, collect_diagnostics, OUTPUT_DIR)

COMPS = ["METHANOL", "WATER"]
FEED_T_K = 298.15
FEED_P = 1.01325          # bar


def build(app):
    tree = app.Tree
    setval(tree, r"\Data\Setup\Global\Input\INSET", "MET")
    setval(tree, r"\Data\Properties\Specifications\Input\GOPSETNAME", "NRTL")
    add_comps(tree, COMPS)

    # ---- sub-flow 1: WATER recycle (Heater + Mixer + FSplit) -> creates $OLVERxx tear solvers ----
    for s in ("FEED1", "H1OUT", "M1OUT", "REC", "PROD1"):
        add_stream(tree, s)
    add_block(tree, "H1", "Heater")
    add_block(tree, "M1", "Mixer")
    add_block(tree, "FS1", "FSplit")
    port(tree, "H1", "F(IN)", "FEED1")
    port(tree, "H1", "P(OUT)", "H1OUT")
    port(tree, "M1", "F(IN)", "H1OUT")
    port(tree, "M1", "F(IN)", "REC")
    port(tree, "M1", "P(OUT)", "M1OUT")
    port(tree, "FS1", "F(IN)", "M1OUT")
    port(tree, "FS1", "P(OUT)", "PROD1")
    port(tree, "FS1", "P(OUT)", "REC")
    setval(tree, r"\Data\Streams\FEED1\Input\TEMP\MIXED", FEED_T_K)
    setval(tree, r"\Data\Streams\FEED1\Input\PRES\MIXED", FEED_P)
    setval(tree, r"\Data\Streams\FEED1\Input\FLOW\MIXED\WATER", 100.0)
    # block inputs (each block MUST have >=1 Input written or its paragraph is never
    # entered -> input-translation SEVERE ERROR; see case20):
    setval(tree, r"\Data\Blocks\H1\Input\TEMP", 320.0)        # heater, TP spec
    setval(tree, r"\Data\Blocks\H1\Input\PRES", FEED_P)
    setval(tree, r"\Data\Blocks\M1\Input\PRES", FEED_P)       # Mixer MUST set PRES
    setval(tree, r"\Data\Blocks\FS1\Input\FRAC\REC", 0.5)     # 50% recycled, PROD1 free
    # recycle stream gets a DELIBERATELY BAD tear estimate so the auto-tear solver needs
    # many iterations -> the cap=1 -> trending -> cap=200 -> converge rescue demo fires.
    setval(tree, r"\Data\Streams\REC\Input\TEMP\MIXED", 450.0)
    setval(tree, r"\Data\Streams\REC\Input\PRES\MIXED", 5.0)
    setval(tree, r"\Data\Streams\REC\Input\FLOW\MIXED\WATER", 10.0)

    # ---- sub-flow 2: METHANOL/WATER binary RadFrac (exercises RadFrac caps) ----
    for s in ("FEED2", "PROD2", "BOTT"):
        add_stream(tree, s)
    add_block(tree, "B1", "RadFrac")
    port(tree, "B1", "F(IN)", "FEED2")
    port(tree, "B1", "LD(OUT)", "PROD2")
    port(tree, "B1", "B(OUT)", "BOTT")
    setval(tree, r"\Data\Streams\FEED2\Input\TEMP\MIXED", FEED_T_K)
    setval(tree, r"\Data\Streams\FEED2\Input\PRES\MIXED", FEED_P)
    setval(tree, r"\Data\Streams\FEED2\Input\FLOW\MIXED\METHANOL", 50.0)
    setval(tree, r"\Data\Streams\FEED2\Input\FLOW\MIXED\WATER", 50.0)
    setval(tree, r"\Data\Blocks\B1\Input\NSTAGE", 10)
    setval(tree, r"\Data\Blocks\B1\Input\CONDENSER", "TOTAL")
    setval(tree, r"\Data\Blocks\B1\Input\FEED_STAGE\FEED2", 5)
    setval(tree, r"\Data\Blocks\B1\Input\PRES1", FEED_P)
    setval(tree, r"\Data\Blocks\B1\Input\BASIS_D", 40.0)
    setval(tree, r"\Data\Blocks\B1\Input\BASIS_RR", 1.5)

    # ---- Design-Spec DS-1: PROD2 (distillate) methanol mass fraction = 0.95
    #      by varying B1 reflux ratio (field-verified case8 pattern:
    #      MASS-FRAC define + BLOCK-VAR/MOLE-RR/COL-SPECS vary).
    #      NOTE: FVN_VARTYPE must be a *variable type* (MASS-FRAC / BLOCK-VAR / ...);
    #      a physical quantity like "TEMP" (or STREAM-VAR) is REJECTED by V11 COM. ----
    try:
        ds = tree.FindNode(r"\Data\Flowsheeting Options\Design-Spec")
        ds.Elements.Add("DS-1", "Design-Spec")
        base = r"\Data\Flowsheeting Options\Design-Spec\DS-1\Input"
        fvn = tree.FindNode(base + r"\FVN_VARTYPE").Elements
        table_row(fvn, "XD")
        setval(tree, base + r"\FVN_VARTYPE\XD", "MASS-FRAC")
        setval(tree, base + r"\FVN_STREAM\XD", "PROD2")
        setval(tree, base + r"\FVN_SUBS\XD", "MIXED")
        setval(tree, base + r"\FVN_COMPONEN\XD", "METHANOL")
        for p, v in [("EXPR1", "XD"), ("EXPR2", 0.95),
                     ("TOL", 0.001),
                     ("VARY_VARTYPE", "BLOCK-VAR"), ("VARYBLOCK", "B1"),
                     ("VARYVARIABLE", "MOLE-RR"), ("VARYSENTENCE", "COL-SPECS"),
                     ("LOWER", 0.5), ("UPPER", 10.0)]:
            setval(tree, base + "\\" + p, v)
        print("  [ok] DS-1 built (PROD2 MeOH mass-frac -> 0.95 via B1 MOLE-RR)")
    except Exception as e:
        print("  [warn] DS-1 build failed: %s" % str(e)[:80])
    return tree


def run_status(tree):
    o = r"\Data\Results Summary\Run-Status\Output"
    try:
        return {"CVSTAT": getval(tree, o + r"\CVSTAT"),
                "PER_ERROR": getval(tree, o + r"\PER_ERROR")}
    except Exception:
        return {"CVSTAT": None, "PER_ERROR": None}


def read_caps(tree):
    """Read back every cap set_all_iter_caps wrote, for verification."""
    out = {}
    B = r"\Data\Convergence\Conv-Options\Input"
    for k in ("WEG_MAXIT", "BR_MAXIT", "NEW_MAXIT", "SEC_MAXIT", "DIR_MAXIT",
              "SQP_MAXIT", "BOBY_MAXIT"):
        out["Conv-Options\\" + k] = getval(tree, B + "\\" + k)
    out["block_MAXIT"] = {}
    cv = tree.FindNode(r"\Data\Convergence\Convergence")
    if cv is not None:
        for i in range(cv.Elements.Count):
            nm = cv.Elements(i).Name
            if nm.startswith("$OLVER"):
                continue
            out["block_MAXIT"][nm] = getval(tree,
                r"\Data\Convergence\Convergence\%s\Input\MAXIT" % nm)
    out["radfrac"] = {}
    blocks = tree.FindNode(r"\Data\Blocks")
    for i in range(blocks.Elements.Count):
        nm = blocks.Elements(i).Name
        base = r"\Data\Blocks\%s\Input" % nm
        if tree.FindNode(base + r"\MAXOL") is None:
            continue
        out["radfrac"][nm] = {k: getval(tree, base + "\\" + k)
                              for k in ("MAXOL", "MAXIL", "LL_MAXIT", "RS_MAXIT")}
    out["EO_MAXIT"] = getval(tree, r"\Data\Convergence\EO-Conv-Options\Input\MAXIT")
    out["flash"] = {}
    for i in range(blocks.Elements.Count):
        nm = blocks.Elements(i).Name
        base = r"\Data\Blocks\%s\Input" % nm
        if tree.FindNode(base + r"\FLASH_MAXIT") is not None:
            out["flash"][nm] = getval(tree, base + r"\FLASH_MAXIT")
    return out


def main():
    app = connect()
    tree = build(app)
    run_and_wait(app)
    rs = run_status(tree)
    print("baseline run: CVSTAT=%s PER_ERROR=%s | H1.BLKSTAT=%s B1.BLKSTAT=%s"
          % (rs["CVSTAT"], rs["PER_ERROR"], blkstat(tree, "H1"), blkstat(tree, "B1")))

    # ---- 1) pin every cap to 200 ----
    set_all_iter_caps(tree, 200)
    caps = read_caps(tree)
    print("\n== caps after set_all_iter_caps(200) ==")
    for k, v in caps.items():
        if isinstance(v, dict):
            print("  %s: %s" % (k, v))
        else:
            print("  %-34s = %s" % (k, v))

    ok_global = all(caps["Conv-Options\\" + k] == 200 for k in
                    ("WEG_MAXIT", "BR_MAXIT", "NEW_MAXIT", "SEC_MAXIT",
                     "DIR_MAXIT", "SQP_MAXIT", "BOBY_MAXIT"))
    ok_radfrac = caps["radfrac"].get("B1") == {"MAXOL": 200, "MAXIL": 50,
                                              "LL_MAXIT": 100, "RS_MAXIT": 200}
    ok_eo = caps["EO_MAXIT"] == 200
    ok_flash = caps["flash"].get("B1") == 200

    # ---- 2) trend gate (baseline, should be converged) ----
    diag = detect_trending(tree)
    print("\ndetect_trending (cap=200 run):", diag["trending"], "divergent=", diag["divergent"],
          "| global CVSTAT=", diag["global_cvstat"])

    # ---- 3) rescue demo: starve -> trending -> cap 200 -> converged ----
    print("\n== rescue demo ==")
    set_all_iter_caps(tree, 1)               # starve every cap
    run_and_wait(app)
    d1 = detect_trending(tree, cap=1)
    rs1 = run_status(tree)
    print("  starved (cap=1): trending=%s divergent=%s | global CVSTAT=%s PER_ERROR=%s"
          % (d1["trending"], d1["divergent"], rs1["CVSTAT"], rs1["PER_ERROR"]))

    set_all_iter_caps(tree, 200)             # re-pin before the rescue run
    run_and_wait(app)
    d2 = detect_trending(tree, cap=200)
    rs2 = run_status(tree)
    print("  rescued (cap=200): trending=%s divergent=%s | global CVSTAT=%s PER_ERROR=%s"
          % (d2["trending"], d2["divergent"], rs2["CVSTAT"], rs2["PER_ERROR"]))

    passed = (ok_global and ok_radfrac and ok_eo and ok_flash
              and rs["CVSTAT"] == 0 and rs2["CVSTAT"] == 0 and d2["trending"] is False
              and d1["trending"] is True)
    print("\nassertions: global_caps=%s radfrac=%s eo=%s flash=%s "
          "baseline_cvstat0=%s rescued_cvstat0=%s starved_trending=%s"
          % (ok_global, ok_radfrac, ok_eo, ok_flash,
             rs["CVSTAT"] == 0, rs2["CVSTAT"] == 0, d1["trending"]))
    print("case24 %s: every cap pinned to 200; trend gate + rescue loop verified."
          % ("VERIFIED" if passed else "INCOMPLETE"))

    export_bkp(app, "case24_iter_caps.bkp")
    app.Quit()
    time.sleep(8)


if __name__ == "__main__":
    main()
