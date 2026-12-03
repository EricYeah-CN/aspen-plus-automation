# -*- coding: utf-8 -*-
"""Chapter 7 process simulation tools (PPT case reproduction) v4, single-instance sequential execution
1. Flash2 (SPEC_OPT=PD: 0.5 bar + 70 kW) baseline
2. Sensitivity S-1: DUTY 50-150 kW step 10 -> VAPOR total mass flow + EtOH mass fraction -> export case7_sensitivity.bkp -> Remove S-1
3. Design spec DS-1: VAPOR EtOH mass fraction 0.52, VARY=B2 DUTY
4. Calculator C-1: acetic acid stream = 1.1 x ethanol stream (M1 mixer) -> export case7_process_tools.bkp
v4 key lessons (proven by v3/probe13/14):
- VARYUOM is a display-only field; LOWER/UPPER/INCR are always passed to the engine in the block's native unit (cal/sec)
  -> must write 11942.3/35826.9/2388.46, not 50/150/10 just because UOM='kW'
- Sensitivity with DISABLE='YES' makes NextIncomplete report S-1 as incomplete,
  which deadlocks the whole flowsheet Run -> disable a sensitivity via Elements.Remove, not DISABLE
- After DS-1/C-1 are built, VARYUOM/VARYPHYS_QTY are auto-resolved by Aspen (cal/sec, ENTHALPY-FLO); do not overwrite
- HOCETA-1 (NRTL-HOC binary parameters empty) does not block Run (v3 sensitivity still executed)
"""
import json
import os
import sys
import time

import win32com.client
import win32com.client.dynamic

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common_aspen import (setval, getval, add_comps, add_stream, add_block,
                          port, set_feed, run_and_wait, blkstat, stream_res,
                          dump_node, outputs_root, table_row, table_open)

OUT_DIR = outputs_root()          # artifacts never land inside the skill (see _paths.py)
# Example: runs standalone; produces case7_process_tools.bkp / case7_sensitivity.bkp + case7_result.json under OUT_DIR
R = {}

MW_ETOH, MW_H2O = 46.06844, 18.01528
F_ETOH = 100.0 / MW_ETOH       # 2.1706
F_H2O = 400.0 / MW_H2O         # 22.2037
BAR = 0.98692327
KW = 238.8459                  # cal/s per kW


def kw_of(v):
    return round(v * 4.1868 / 1000.0, 3) if isinstance(v, (int, float)) else None


def add_safe(fn, *a, **kw_):
    """Skip when the element already exists (leftover from another document)"""
    try:
        fn(*a, **kw_)
    except Exception as e:
        # NOTE (do not "translate"): the literal below must stay Chinese -- it matches the text of
        # Aspen's own localized error message on a Chinese-locale install ("... already specified").
        if "已经指定" in str(e):
            return False
        raise
    return True


def inc_check(tree, path):
    node = tree.FindNode(path)
    if node is None:
        return "NO-NODE", False
    try:
        r = node.NextIncomplete()
    except Exception as e:
        return "ERR:" + str(e)[:100], False
    if r is None:
        return "NONE", True
    try:
        p, c = r[0], r[1]
        if p in (None, "") or c == 0:
            return "OK", True
        return "%s|%s" % (p, c), False
    except Exception:
        return str(r), False


app = win32com.client.dynamic.Dispatch(win32com.client.DispatchEx("Apwn.Document"))
app.SuppressDialogs = 1
try:
    app.InitNew()
    tree = app.Tree
    setval(tree, r"\Data\Setup\Global\Input\INSET", "MET")
    setval(tree, r"\Data\Properties\Specifications\Input\GOPSETNAME", "NRTL-HOC")
    R["method"] = getval(tree, r"\Data\Properties\Specifications\Input\GOPSETNAME")

    add_safe(add_comps, tree, ["ETHANOL", "WATER"])
    add_safe(add_stream, tree, "FEED")
    add_safe(add_stream, tree, "VAPOR")
    add_safe(add_stream, tree, "LIQ")
    add_safe(add_block, tree, "B2", "Flash2")
    port(tree, "B2", "F(IN)", "FEED")
    port(tree, "B2", "V(OUT)", "VAPOR")
    port(tree, "B2", "L(OUT)", "LIQ")
    set_feed(tree, "FEED", 298.15, BAR, {"ETHANOL": round(F_ETOH, 4), "WATER": round(F_H2O, 4)})
    # ---- Flash2 PD spec: tree node SPEC_OPT (underscore) ----
    R["spec_opt"] = setval(tree, r"\Data\Blocks\B2\Input\SPEC_OPT", "PD")
    setval(tree, r"\Data\Blocks\B2\Input\PRES", 0.5 * BAR)
    setval(tree, r"\Data\Blocks\B2\Input\DUTY", 70.0 * KW)

    run_and_wait(app)
    R["base_blkstat"] = blkstat(tree, "B2")
    R["base_vapor"] = stream_res(tree, "VAPOR", ["ETHANOL", "WATER"])
    R["base_B2_duty_kW"] = kw_of(getval(tree, r"\Data\Blocks\B2\Output\QNET"))

    # ================= Sensitivity S-1 =================
    sen = tree.FindNode(r"\Data\Model Analysis Tools\Sensitivity")
    sen.Elements.Add("S-1", "Sensitivity")
    sb = r"\Data\Model Analysis Tools\Sensitivity\S-1\Input"
    for vid, vt, st, sbs, cp in (
            ("VF", "MASS-FLOW", "VAPOR", "MIXED", "WATER"),
            ("VF1", "MASS-FLOW", "VAPOR", "MIXED", "ETHANOL"),
            ("WE", "MASS-FRAC", "VAPOR", "MIXED", "ETHANOL")):
        fe = tree.FindNode(sb + r"\FVN_VARTYPE").Elements
        table_row(fe, vid)        # v3.7.0: verified write (was InsertRow + sleep 0.3 x2)
        setval(tree, sb + r"\FVN_VARTYPE\%s" % vid, vt)
        setval(tree, sb + r"\FVN_STREAM\%s" % vid, st)
        setval(tree, sb + r"\FVN_SUBS\%s" % vid, sbs)
        setval(tree, sb + r"\FVN_COMPONEN\%s" % vid, cp)
    for row, expr in (("1", "VF+VF1"), ("2", "WE")):
        ex = tree.FindNode(sb + r"\EXPR").Elements
        table_row(ex, row)        # v3.7.0: verified write (was InsertRow + sleep 0.3 x2)
        setval(tree, sb + r"\EXPR\%s" % row, expr)
    setval(tree, sb + r"\LINE1\1", "VAPFL")
    setval(tree, sb + r"\LINE1\2", "ETOHW")
    setval(tree, sb + r"\LINE2\1", "KG/HR")
    setval(tree, sb + r"\LINE2\2", "MASSFR")
    setval(tree, sb + r"\VARY_VARTYPE\#0", "BLOCK-VAR")
    setval(tree, sb + r"\VARYBLOCK\#0", "B2")
    setval(tree, sb + r"\VARYVARIABLE\#0", "DUTY")
    setval(tree, sb + r"\VARYSENTENCE\#0", "PARAM")
    # v4: bounds are always written in the block's native unit cal/sec (50/150/10 kW); VARYUOM is display-only
    setval(tree, sb + r"\LOWER\#0", 50.0 * KW)
    setval(tree, sb + r"\UPPER\#0", 150.0 * KW)
    setval(tree, sb + r"\INCR\#0", 10.0 * KW)
    setval(tree, sb + r"\OPT_LIST\#0", "RANGE")
    setval(tree, sb + r"\OPT_RANGE\#0", "INCR")
    try:
        setval(tree, sb + r"\VARYUOM\#0", "cal/sec")
        R["s1_varyuom"] = "cal/sec"
    except Exception as e:
        R["s1_varyuom"] = "FAIL:" + str(e)[:90]

    s1_form = r"\Data\Model Analysis Tools\Sensitivity\S-1"
    s, ok = inc_check(tree, s1_form)
    R["s1_inc"] = s
    if not ok and "S-1" in s:
        # In a live session 'cal/sec' may leave the validation cache stale; retry with 'kW' (bounds stay native)
        try:
            setval(tree, sb + r"\VARYUOM\#0", "kW")
            R["s1_varyuom"] = "kW"
        except Exception as e:
            R["s1_varyuom"] += "|FAIL:" + str(e)[:90]
        s, ok = inc_check(tree, s1_form)
        R["s1_inc2"] = s

    run_and_wait(app)
    R["sens_blkstat"] = blkstat(tree, "B2")
    try:
        R["sens_table"] = dump_node(tree, s1_form + r"\Output", 4)
    except Exception as e:
        R["sens_err"] = str(e)[:150]

    bkp_sen = os.path.join(OUT_DIR, "case7_sensitivity.bkp")
    app.Export(1, bkp_sen)
    R["bkp_sensitivity"] = bkp_sen

    # ---- v4: remove S-1 (DISABLE='YES' makes NextIncomplete report incomplete and deadlocks Run) ----
    try:
        sen.Elements.Remove("S-1")
        R["s1_removed"] = True
    except Exception as e:
        R["s1_removed"] = "FAIL:" + str(e)[:90]

    # ================= Design spec DS-1 =================
    ds = tree.FindNode(r"\Data\Flowsheeting Options\Design-Spec")
    ds.Elements.Add("DS-1", "Design-Spec")
    base = r"\Data\Flowsheeting Options\Design-Spec\DS-1\Input"
    fvn = tree.FindNode(base + r"\FVN_VARTYPE").Elements
    table_row(fvn, "WET")         # v3.7.0: verified write (was InsertRow + sleep 0.3 x2)
    setval(tree, base + r"\FVN_VARTYPE\WET", "MASS-FRAC")
    setval(tree, base + r"\FVN_STREAM\WET", "VAPOR")
    setval(tree, base + r"\FVN_SUBS\WET", "MIXED")
    setval(tree, base + r"\FVN_COMPONEN\WET", "ETHANOL")
    # bounds are native cal/sec; VARYUOM/VARYPHYS_QTY are auto-resolved by Aspen, do not overwrite
    for p, v in [(base + r"\EXPR1", "WET"), (base + r"\EXPR2", 0.52),
                 (base + r"\TOL", 0.0005),
                 (base + r"\VARY_VARTYPE", "BLOCK-VAR"),
                 (base + r"\VARYBLOCK", "B2"),
                 (base + r"\VARYVARIABLE", "DUTY"),
                 (base + r"\VARYSENTENCE", "PARAM"),
                 (base + r"\LOWER", -100000.0), (base + r"\UPPER", 300000.0)]:
        setval(tree, p, v)
    R["ds_auto_uom"] = getval(tree, base + r"\VARYUOM")
    R["ds_auto_physqty"] = getval(tree, base + r"\VARYPHYS_QTY")

    ds_form = r"\Data\Flowsheeting Options\Design-Spec\DS-1"
    s, ok = inc_check(tree, ds_form)
    R["ds_inc"] = s

    run_and_wait(app)
    R["ds_blkstat"] = blkstat(tree, "B2")
    R["ds_vapor"] = stream_res(tree, "VAPOR", ["ETHANOL", "WATER"])
    R["ds_duty_kW"] = kw_of(getval(tree, r"\Data\Blocks\B2\Output\QNET"))
    R["ds_duty_input_kW"] = kw_of(getval(tree, r"\Data\Blocks\B2\Input\DUTY"))
    try:
        R["ds_output"] = dump_node(tree, ds_form + r"\Output", 2)
    except Exception as e:
        R["ds_output"] = "ERR:" + str(e)[:90]
    try:
        n = tree.FindNode(r"\Data\Convergence")
        R["conv_children_after_ds"] = [n.Elements(i).Name for i in range(n.Elements.Count)]
    except Exception as e:
        R["conv_children_after_ds"] = "ERR:" + str(e)[:80]

    # ================= Calculator C-1 =================
    add_safe(add_comps, tree, ["CH3COOH"])
    add_safe(add_stream, tree, "ETH")
    add_safe(add_stream, tree, "ACET")
    add_safe(add_stream, tree, "MIX")
    add_safe(add_block, tree, "M1", "Mixer")
    try:
        port(tree, "M1", "F(IN)", "ETH")
        port(tree, "M1", "F(IN)", "ACET")
        port(tree, "M1", "P(OUT)", "MIX")
    except Exception as e:
        R["m1_port"] = str(e)[:100]
    set_feed(tree, "ETH", 333.15, BAR, {"ETHANOL": 100.0})
    set_feed(tree, "ACET", 333.15, BAR, {"CH3COOH": 110.0})
    setval(tree, r"\Data\Blocks\M1\Input\PRES", 0.98692)

    calc = tree.FindNode(r"\Data\Flowsheeting Options\Calculator")
    calc.Elements.Add("C-1", "Calculator")
    cb = r"\Data\Flowsheeting Options\Calculator\C-1\Input"
    for vid, st, cp in (("ETHF", "ETH", "ETHANOL"), ("ACETF", "ACET", "CH3COOH")):
        fe = tree.FindNode(cb + r"\FVN_VARTYPE").Elements
        table_row(fe, vid)        # v3.7.0: verified write (was InsertRow + sleep 0.3 x2)
        setval(tree, cb + r"\FVN_VARTYPE\%s" % vid, "STREAM-VAR")
        setval(tree, cb + r"\FVN_STREAM\%s" % vid, st)
        setval(tree, cb + r"\FVN_SUBS\%s" % vid, "MIXED")
        setval(tree, cb + r"\FVN_VARIABLE\%s" % vid, "MOLE-FLOW")
        setval(tree, cb + r"\FVN_PHYS_QTY\%s" % vid, "MOLE-FLOW")
        setval(tree, cb + r"\FVN_UOM\%s" % vid, "kmol/hr")
    for tblname, val in (("READ_VAR", "ETHF"), ("WRITE_VAR", "ACETF")):
        tn = tree.FindNode(cb + "\\" + tblname)
        if tn.Elements.Count == 0:
            table_open(tn.Elements)   # v3.7.0: row opened, no blind sleep
        tn.Elements(0).Value = val
    fx = tree.FindNode(cb + r"\FORTRAN_EXEC")
    if fx.Elements.Count == 0:
        table_open(fx.Elements)       # v3.7.0: row opened, no blind sleep
    fx.Elements(0).Value = "F        ACETF=1.1*ETHF"

    s, ok = inc_check(tree, r"\Data\Flowsheeting Options\Calculator\C-1")
    R["c1_inc"] = s

    run_and_wait(app)
    R["calc_M1_blkstat"] = blkstat(tree, "M1")
    R["calc_MIX"] = stream_res(tree, "MIX", ["ETHANOL", "CH3COOH", "WATER"])
    R["calc_acet_input"] = getval(tree, r"\Data\Streams\ACET\Input\FLOW\MIXED\CH3COOH")
    R["ds_final_vapor_w"] = getval(tree, r"\Data\Streams\VAPOR\Output\MASSFRAC\MIXED\ETHANOL")

    bkp = os.path.join(OUT_DIR, "case7_process_tools.bkp")
    app.Export(1, bkp)
    R["bkp"] = bkp
finally:
    try:
        app.Quit()
    except Exception:
        pass
    time.sleep(5)

with open(os.path.join(OUT_DIR, "case7_result.json"), "w", encoding="utf-8") as f:
    json.dump(R, ensure_ascii=False, fp=f, indent=1, default=str)
slim = {k: ("...(table)" if k == "sens_table" else v) for k, v in R.items()}
print(json.dumps(slim, ensure_ascii=False, indent=1, default=str))
