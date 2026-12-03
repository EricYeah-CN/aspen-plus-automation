# -*- coding: utf-8 -*-
r"""Aspen Plus V11 quick template: build a RadFrac distillation column from scratch + design spec attained automatically
Verified against: methanol-water system (NRTL, 20 stages, feed 50 wt% methanol at 10000 kg/h,
                  distillate methanol 99.5 wt% via a single Design Spec on the REFLUX RATIO).
Usage: just edit the COMPONENTS / FEED / COLUMN / DS_TARGET sections to reuse.
Dependency: pywin32 (pip install pywin32). Whole run about 40 s (startup + build 15 s + DS solve 20 s).

UNIT WARNING (v3.8.0): INSET=MET means **K / atm / kmol/h**, NOT degC/bar.  The pre-3.8.0
version of this file wrote `T = 25.0` with the comment "MET = degC", i.e. it actually fed
25 K = -248 degC; the distillation result is fairly insensitive to feed temperature so the
Design Spec still converged and the bug stayed invisible (recipes §1.6 lesson).  It is fixed
here -- write 298.15 for 25 degC.

VARY-VARIABLE CHOICE (v3.8.0, measured -- corrects the "prefer MOLE-D" rule of §9):
this separation is a NEAR-TOTAL-RECOVERY split (the whole methanol feed must go overhead to
reach 99.5 wt% from a 50 wt% feed), and in that regime the distillate purity is almost
independent of D and set by the reflux ratio.  Measured at D = 156 kmol/h (N=20, feed 10):

    RR      1.2      1.6      2.0      2.4      2.8      3.2
    xD_wt   0.99320  0.99720  0.99850  0.99907  0.99935  0.99952

    D    150.0    153.0    156.0    158.0     <- at RR = 2.4 (flat until the recovery corner)
    xD_wt 0.999055 0.999061 0.999065 0.993009

So a Design Spec on MOLE-D has no gradient to work with (a 30-stage/RR-3 column is worse still:
xD pins at 0.99995 for every D in 140..155.5), while MOLE-RR solves in one pass.  Use MOLE-D
only when the target sits well BELOW the column's capability, as in the old ethanol-water
85 wt% case.
"""
import json
import os
import sys
import time
import traceback

import pythoncom

# ================= Configurable parameters =================
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
from _paths import outputs_root                # noqa: E402  (stdlib only)
from common_aspen import (connect, setval, getval, table_row, table_fill,
                          run_and_wait)        # noqa: E402  (v3.7.0 verified writes/waits)
# runtime artifacts go OUTSIDE the skill; auto-created, never committed
OUT_DIR = os.path.join(outputs_root(), "fast_radfrac_designspec")
os.makedirs(OUT_DIR, exist_ok=True)

COMPONENTS = ("METHANOL", "WATER")    # component IDs
# MM = 32.04186 / 18.01528 kg/kmol  ->  5000 kg/h MeOH + 5000 kg/h H2O = 10000 kg/h
FEED = {                              # feed (MET unit set: K / atm / kmol/hr)
    "name": "FEED", "T": 298.15, "P": 1.01325,
    "flows": {"METHANOL": 156.046, "WATER": 277.543},   # 10000 kg/h, 50 wt% methanol
}
COLUMN = {                            # RadFrac column configuration
    "name": "B1", "nstage": 20, "feed_stage": 10,
    "pres": 1.01325, "condenser": "TOTAL",
    "basis_D": 156.0,   # FIXED distillate rate = 99.1 % methanol recovery (xB ~0.9 wt% MeOH).
                        # D must stay below the total-recovery corner F*zF/xD = 156.8 kmol/h,
                        # above which the balance alone pins xD and no purity target is solvable.
    "basis_RR": 2.0,    # initial guess only -- the Design Spec drives it to ~1.38 (R/Rmin ~1.3)
}
DS_TARGET = {                         # design spec: distillate methanol mass fraction = 0.995
    "id": "DS-1", "var": "WD", "vartype": "MASS-FRAC",
    "stream": "D", "subs": "MIXED", "component": "METHANOL",
    "target": 0.995, "tol": 0.0001,
    "vary_variable": "MOLE-RR",       # purity rises monotonically with reflux and is INERT in D
                                      # here -- see the VARY-VARIABLE note in the docstring
    "lower": 0.5, "upper": 5.0,
}


def val(tree, path):
    """Read a node, None if absent/unreadable (common_aspen.getval has the same contract)."""
    return getval(tree, path)


def main():
    res = {}
    pythoncom.CoInitialize()
    app = connect()                   # DispatchEx + SuppressDialogs + InitNew (a fresh document)
    tree = app.Tree

    # ---- Global: unit set + property method ----
    setval(tree, r"\Data\Setup\Global\Input\INSET", "MET")
    setval(tree, r"\Data\Properties\Specifications\Input\GOPSETNAME", "NRTL")

    # ---- Components (2-D table: InsertRow + SetLabel) ----
    tbl = tree.FindNode(r"\Data\Components\Specifications\Input\TYPE").Elements
    table_fill(tbl, COMPONENTS)   # v3.7.0: verified writes (was InsertRow + sleep 0.3 x2)

    # ---- Streams / blocks / ports ----
    for s in (FEED["name"], "D", "B"):
        tree.FindNode(r"\Data\Streams").Elements.Add(s + "!MATERIAL")
    tree.FindNode(r"\Data\Blocks").Elements.Add(COLUMN["name"] + "!RadFrac")
    b = COLUMN["name"]
    tree.FindNode(r"\Data\Blocks\%s\Ports\F(IN)" % b).Elements.Add(FEED["name"])
    tree.FindNode(r"\Data\Blocks\%s\Ports\LD(OUT)" % b).Elements.Add("D")
    tree.FindNode(r"\Data\Blocks\%s\Ports\B(OUT)" % b).Elements.Add("B")

    # ---- Feed ----
    setval(tree, r"\Data\Streams\%s\Input\TEMP\MIXED" % FEED["name"], FEED["T"])
    setval(tree, r"\Data\Streams\%s\Input\PRES\MIXED" % FEED["name"], FEED["P"])
    for cid, f in FEED["flows"].items():
        setval(tree, r"\Data\Streams\%s\Input\FLOW\MIXED\%s" % (FEED["name"], cid), f)

    # ---- Column specs (FLASH_MAXIT + FEED_CONVEN guard against convergence-loop recalculation crashes) ----
    for path, v in [
        (r"\Data\Blocks\%s\Input\NSTAGE" % b, COLUMN["nstage"]),
        (r"\Data\Blocks\%s\Input\CONDENSER" % b, COLUMN["condenser"]),
        (r"\Data\Blocks\%s\Input\FEED_STAGE\%s" % (b, FEED["name"]), COLUMN["feed_stage"]),
        (r"\Data\Blocks\%s\Input\PRES1" % b, COLUMN["pres"]),
        (r"\Data\Blocks\%s\Input\FLASH_MAXIT" % b, 200),
        (r"\Data\Blocks\%s\Input\FEED_CONVEN\%s" % (b, FEED["name"]), "ON-STAGE"),
        (r"\Data\Blocks\%s\Input\BASIS_D" % b, COLUMN["basis_D"]),
        (r"\Data\Blocks\%s\Input\BASIS_RR" % b, COLUMN["basis_RR"]),
    ]:
        setval(tree, path, v)

    # ---- Design spec (two-argument Add; FVN 2-D table) ----
    ds = tree.FindNode(r"\Data\Flowsheeting Options\Design-Spec")
    ds.Elements.Add(DS_TARGET["id"], "Design-Spec")
    base = r"\Data\Flowsheeting Options\Design-Spec\%s\Input" % DS_TARGET["id"]
    fvn = tree.FindNode(base + r"\FVN_VARTYPE").Elements
    table_row(fvn, DS_TARGET["var"])   # v3.7.0: verified write
    for path, v in [
        (base + r"\FVN_VARTYPE\%s" % DS_TARGET["var"], DS_TARGET["vartype"]),
        (base + r"\FVN_STREAM\%s" % DS_TARGET["var"], DS_TARGET["stream"]),
        (base + r"\FVN_SUBS\%s" % DS_TARGET["var"], DS_TARGET["subs"]),
        (base + r"\FVN_COMPONEN\%s" % DS_TARGET["var"], DS_TARGET["component"]),
        (base + r"\EXPR1", DS_TARGET["var"]),
        (base + r"\EXPR2", DS_TARGET["target"]),
        (base + r"\TOL", DS_TARGET["tol"]),
        (base + r"\VARY_VARTYPE", "BLOCK-VAR"),
        (base + r"\VARYBLOCK", b),
        (base + r"\VARYVARIABLE", DS_TARGET["vary_variable"]),
        (base + r"\VARYSENTENCE", "COL-SPECS"),
        (base + r"\LOWER", DS_TARGET["lower"]),
        (base + r"\UPPER", DS_TARGET["upper"]),
    ]:
        setval(tree, path, v)

    # ---- Run (the engine auto-generates the $OLVER SECANT convergence block to activate the DS) ----
    t0 = time.time()
    run_and_wait(app, tree=tree, timeout=400)   # v3.7.0: adaptive poll + readiness probe (cap 2 s)
    res["elapsed_s"] = round(time.time() - t0, 1)

    # ---- Results ----
    ds_out = r"\Data\Flowsheeting Options\Design-Spec\%s\Output" % DS_TARGET["id"]
    # ⚠ `Output\FINAL_VAL` / `INIT_VAL` are LIST nodes keyed by VARID row
    #   (1 = MANIPULATED, 2 = the goal expression); reading the parent's own .Value
    #   returns the row COUNTER (1), not the value -- the pre-3.8.0 version of this
    #   file did exactly that and printed a meaningless "FINAL_VAL: 1".
    res["DS"] = {"BLKSTAT": val(tree, ds_out + r"\BLKSTAT"),
                 "PER_ERROR": val(tree, ds_out + r"\PER_ERROR"),
                 "FINAL_VAL__manipulated_RR": val(tree, ds_out + r"\FINAL_VAL\1"),
                 "FINAL_VAL__achieved_wD": val(tree, ds_out + r"\FINAL_VAL\2"),
                 "INIT_VAL__manipulated_RR": val(tree, ds_out + r"\INIT_VAL\1"),
                 "INIT_VAL__achieved_wD": val(tree, ds_out + r"\INIT_VAL\2")}
    res["w_meoh_D"] = val(tree, r"\Data\Streams\D\Output\MASSFRAC\MIXED\%s" % DS_TARGET["component"])
    res["D_kmol"] = val(tree, r"\Data\Streams\D\Output\MOLEFLMX\MIXED")
    res["D_kg"] = val(tree, r"\Data\Streams\D\Output\MASSFLMX\MIXED")
    res["B_kg"] = val(tree, r"\Data\Streams\B\Output\MASSFLMX\MIXED")
    res["w_meoh_B"] = val(tree, r"\Data\Streams\B\Output\MASSFRAC\MIXED\METHANOL")
    res["T_D_K"] = val(tree, r"\Data\Streams\D\Output\TEMP_OUT\MIXED")   # K under MET
    res["T_B_K"] = val(tree, r"\Data\Streams\B\Output\TEMP_OUT\MIXED")
    res["D_spec_input"] = val(tree, r"\Data\Blocks\%s\Input\BASIS_D" % b)
    # the manipulated variable is NOT written back to Input\BASIS_RR -- after a converged
    # spec the block input keeps the value you set and the CONVERGED reflux is in
    # `Output\RR` (and in DS `FINAL_VAL\1`).  Measured: input 2.0 vs Output\RR 1.32342717.
    res["RR_spec_input"] = val(tree, r"\Data\Blocks\%s\Input\BASIS_RR" % b)
    res["RR_converged"] = val(tree, r"\Data\Blocks\%s\Output\RR" % b)
    res["QC_cal_s"] = val(tree, r"\Data\Blocks\%s\Output\COND_DUTY" % b)
    res["QR_cal_s"] = val(tree, r"\Data\Blocks\%s\Output\REB_DUTY" % b)
    res["B1_BLKSTAT"] = val(tree, r"\Data\Blocks\%s\Output\BLKSTAT" % b)
    # methanol recovery into the distillate (mass basis)
    try:
        feed_meoh_kg = FEED["flows"]["METHANOL"] * 32.04186
        d_meoh_kg = (res["D_kg"] or 0.0) * (res["w_meoh_D"] or 0.0)
        res["meoh_recovery"] = round(d_meoh_kg / feed_meoh_kg, 6)
    except Exception:
        res["meoh_recovery"] = None
    print(json.dumps(res, ensure_ascii=False, indent=1))

    # ---- Save ----
    app.SaveAs(OUT_DIR + r"\sim.apw")
    app.Export(1, OUT_DIR + r"\sim.bkp")
    with open(OUT_DIR + r"\results.json", "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1, default=str)
    app.Quit()
    print("=== done in %.1f s ===" % res["elapsed_s"])


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
    finally:
        pythoncom.CoUninitialize()
