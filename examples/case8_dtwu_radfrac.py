# -*- coding: utf-8 -*-
"""Chapter 8 column equipment (PPT case reproduction) v5 -- fully mechanism-verified fix version
Stage1 DSTWU: OPT_NTRR='RR' (key! the default NSTAGE makes RR be ignored) + RR=-1.2 (1.2xRmin)
      -> case8_dstwu.bkp; read ACT_REFLUX/ACT_STAGES/FEED_LOCATN/DIST_VS_FEED/MIN_REFLUX
Stage2 RadFrac: PPT constants NSTAGE=22 FEED_STAGE=14 RR=2.902 D=75.9745 -> case8_radfrac.bkp
Stage3 S-1 sensitivity (before DS, to avoid RR double manipulation): VARY MOLE-RR+COL-SPECS 2.0-4.0/0.2;
      WD/WT stream rows + QC/QB block result rows (COND-DUTY/REB-DUTY, RESULTS sentence, FVN_UOM cal/sec)
      after VARY is written, rewrite bounds to trigger form completion -> run -> grab the SENSVAR table -> export case8_sensitivity.bkp -> Remove
Stage4 DS-1/DS-2: VARYVARIABLE=MOLE-RR/MOLE-D + VARYSENTENCE=COL-SPECS (proven with official Cumene)
      -> run -> FINAL_VAL + streams + B2 COND_DUTY/REB_DUTY (underscore keys) -> case8_radfrac_ds.bkp
PPT data: 15000 kg/h benzene 40 wt% / toluene 60 wt%, 90 C, 1 atm, PENG-ROB; recovery 0.9849/0.0033;
      DS targets distillate benzene 0.995 / bottoms toluene 0.99 (manipulated: reflux ratio, distillate rate)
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
                          dump_node, outputs_root, table_row)

OUT_DIR = outputs_root()          # artifacts never land inside the skill (see _paths.py)
# Example: runs standalone; produces case8_dstwu.bkp / case8_radfrac.bkp / case8_radfrac_ds.bkp + case8_result.json under OUT_DIR
R = {}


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


def read_out(tree, path):
    v = getval(tree, path)
    return round(v, 6) if isinstance(v, float) else v


app = win32com.client.dynamic.Dispatch(win32com.client.DispatchEx("Apwn.Document"))
app.SuppressDialogs = 1
try:
    app.InitNew()
    tree = app.Tree
    setval(tree, r"\Data\Setup\Global\Input\INSET", "MET")
    setval(tree, r"\Data\Properties\Specifications\Input\GOPSETNAME", "PENG-ROB")
    add_comps(tree, ["BENZENE", "TOLUENE"])
    add_stream(tree, "FEED")
    add_stream(tree, "DIST")
    add_stream(tree, "BTMS")

    # ============ Stage1: DSTWU (OPT_NTRR='RR' fix) ============
    add_block(tree, "B1", "DSTWU")
    port(tree, "B1", "F(IN)", "FEED")
    port(tree, "B1", "D(OUT)", "DIST")
    port(tree, "B1", "B(OUT)", "BTMS")
    set_feed(tree, "FEED", 363.15, 1.01325, {"BENZENE": 76.812, "TOLUENE": 97.682})
    b1 = r"\Data\Blocks\B1\Input"
    setval(tree, b1 + r"\PTOP", 1.01325)
    setval(tree, b1 + r"\PBOT", 1.01325)
    setval(tree, b1 + r"\LIGHTKEY", "BENZENE")
    setval(tree, b1 + r"\HEAVYKEY", "TOLUENE")
    setval(tree, b1 + r"\RECOVL", 0.9849)
    setval(tree, b1 + r"\RECOVH", 0.0033)
    setval(tree, b1 + r"\RR", -1.2)
    setval(tree, b1 + r"\COND", "NO")
    # Key fix: free-variable selector -> supply RR, engine back-calculates the stage count
    setval(tree, b1 + r"\OPT_NTRR", "RR")
    R["b1_inc"], ok1 = inc_check(tree, r"\Data\Blocks\B1")
    run_and_wait(app)
    R["b1_blkstat"] = blkstat(tree, "B1")
    out = {}
    for k in ("MIN_REFLUX", "ACT_REFLUX", "ACT_STAGES", "MIN_STAGES",
              "FEED_LOCATN", "RECT_STAGES", "DIST_VS_FEED",
              "COND_DUTY", "REB_DUTY", "DISTIL_TEMP", "BOTTOM_TEMP"):
        out[k] = read_out(tree, r"\Data\Blocks\B1\Output" + "\\" + k)
    R["b1_out"] = out
    R["b1_dist"] = stream_res(tree, "DIST", ["BENZENE", "TOLUENE"])
    R["b1_btms"] = stream_res(tree, "BTMS", ["BENZENE", "TOLUENE"])
    R["b1_ppt_check"] = {
        "PPT_D:F": 0.4354, "calc_D:F": out.get("DIST_VS_FEED"),
        "PPT_NSTAGE": 22, "calc_NSTAGE": out.get("ACT_STAGES"),
        "PPT_FEED_STAGE": 14, "calc_FEED_STAGE": out.get("FEED_LOCATN"),
        "Rmin_x_1.2": (round(1.2 * out["MIN_REFLUX"], 4)
                       if isinstance(out.get("MIN_REFLUX"), float) else None),
        "calc_ACT_REFLUX": out.get("ACT_REFLUX"),
    }
    bkp1 = os.path.join(OUT_DIR, "case8_dstwu.bkp")
    app.Export(1, bkp1)
    R["bkp_dstwu"] = bkp1
    # Remove DSTWU, switch to RadFrac (DSTWU results already captured in JSON/bkp)
    tree.FindNode(r"\Data\Blocks").Elements.Remove("B1")

    # ============ Stage2: RadFrac baseline (PPT constants) ============
    add_block(tree, "B2", "RadFrac")
    port(tree, "B2", "F(IN)", "FEED")
    port(tree, "B2", "LD(OUT)", "DIST")
    port(tree, "B2", "B(OUT)", "BTMS")
    b2 = r"\Data\Blocks\B2\Input"
    D_USE = round(0.9849 * 76.812 + 0.0033 * 97.682, 4)  # 75.9745 kmol/h
    setval(tree, b2 + r"\NSTAGE", 22)
    setval(tree, b2 + r"\FEED_STAGE\FEED", 14)
    setval(tree, b2 + r"\CONDENSER", "TOTAL")
    setval(tree, b2 + r"\PRES1", 1.01325)
    setval(tree, b2 + r"\BASIS_RR", 2.902)
    setval(tree, b2 + r"\BASIS_D", D_USE)
    setval(tree, b2 + r"\D_BASIS", "MOLE")
    setval(tree, b2 + r"\RR_BASIS", "MOLE")
    R["b2_inc"], _ = inc_check(tree, r"\Data\Blocks\B2")
    R["radfrac_inputs"] = {"RR": 2.902, "NSTAGE": 22, "FEED_STAGE": 14, "D_mole": D_USE}
    run_and_wait(app)
    R["b2_blkstat"] = blkstat(tree, "B2")
    R["b2_dist"] = stream_res(tree, "DIST", ["BENZENE", "TOLUENE"])
    R["b2_btms"] = stream_res(tree, "BTMS", ["TOLUENE", "BENZENE"])
    R["b2_QCOND_kW"] = (lambda v: round(v * 4.1868 / 1000.0, 2)
                        if isinstance(v, float) else v)(
        read_out(tree, r"\Data\Blocks\B2\Output\COND_DUTY"))
    R["b2_QREB_kW"] = (lambda v: round(v * 4.1868 / 1000.0, 2)
                       if isinstance(v, float) else v)(
        read_out(tree, r"\Data\Blocks\B2\Output\REB_DUTY"))
    bkp2 = os.path.join(OUT_DIR, "case8_radfrac.bkp")
    app.Export(1, bkp2)
    R["bkp_radfrac"] = bkp2

    # ============ Stage3: S-1 sensitivity (COL-SPECS recipe, before DS) ============
    sen = tree.FindNode(r"\Data\Model Analysis Tools\Sensitivity")
    sen.Elements.Add("S-1", "Sensitivity")
    sb = r"\Data\Model Analysis Tools\Sensitivity\S-1\Input"
    rows = (
        ("WD", "MASS-FRAC", ("STREAM", "DIST", "BENZENE")),
        ("WT", "MASS-FRAC", ("STREAM", "BTMS", "TOLUENE")),
        ("QC", None, ("BLOCK", "B2", "COND-DUTY")),
        ("QB", None, ("BLOCK", "B2", "REB-DUTY")),
    )
    for vid, vt, spec in rows:
        fe = tree.FindNode(sb + r"\FVN_VARTYPE").Elements
        table_row(fe, vid, cap=0.2)   # v3.7.0: verified write (was InsertRow + sleep 0.2 x2)
        if spec[0] == "STREAM":
            setval(tree, sb + r"\FVN_VARTYPE\%s" % vid, vt)
            setval(tree, sb + r"\FVN_STREAM\%s" % vid, spec[1])
            setval(tree, sb + r"\FVN_SUBS\%s" % vid, "MIXED")
            setval(tree, sb + r"\FVN_COMPONEN\%s" % vid, spec[2])
        else:
            setval(tree, sb + r"\FVN_VARTYPE\%s" % vid, "BLOCK-VAR")
            setval(tree, sb + r"\FVN_BLOCK\%s" % vid, spec[1])
            setval(tree, sb + r"\FVN_VARIABLE\%s" % vid, spec[2])
            setval(tree, sb + r"\FVN_SENTENCE\%s" % vid, "RESULTS")
            try:
                setval(tree, sb + r"\FVN_UOM\%s" % vid, "cal/sec")
            except Exception:
                pass
    for i, vid in enumerate(("WD", "WT", "QC", "QB"), start=1):
        ex = tree.FindNode(sb + r"\EXPR").Elements
        table_row(ex, str(i), cap=0.2)   # v3.7.0: verified write
        setval(tree, sb + r"\EXPR\%d" % i, vid)
        try:
            setval(tree, sb + r"\LINE1\%d" % i, vid)
        except Exception:
            pass
    for i, u in enumerate(("MASSFR", "MASSFR", "CAL/SEC", "CAL/SEC"), start=1):
        try:
            setval(tree, sb + r"\LINE2\%d" % i, u)
        except Exception:
            pass
    # VARY: BLOCK-VAR B2 MOLE-RR COL-SPECS
    # probe19 winning sequence: write all fields -> inc_check (triggers validation scan) -> rewrite bounds -> inc_check
    setval(tree, sb + r"\VARY_VARTYPE\#0", "BLOCK-VAR")
    setval(tree, sb + r"\VARYBLOCK\#0", "B2")
    setval(tree, sb + r"\VARYVARIABLE\#0", "MOLE-RR")
    setval(tree, sb + r"\VARYSENTENCE\#0", "COL-SPECS")
    setval(tree, sb + r"\LOWER\#0", 2.0)
    setval(tree, sb + r"\UPPER\#0", 4.0)
    setval(tree, sb + r"\INCR\#0", 0.2)
    setval(tree, sb + r"\OPT_LIST\#0", "RANGE")
    setval(tree, sb + r"\OPT_RANGE\#0", "INCR")
    R["s1_inc_ladder"] = []
    ok_s1 = False
    for _att in range(3):
        _ic, ok_s1 = inc_check(tree,
            r"\Data\Model Analysis Tools\Sensitivity\S-1")
        R["s1_inc_ladder"].append(_ic)
        if ok_s1:
            break
        time.sleep(0.3)
        setval(tree, sb + r"\LOWER\#0", 2.0)
        setval(tree, sb + r"\UPPER\#0", 4.0)
        setval(tree, sb + r"\INCR\#0", 0.2)
    R["s1_inc"] = R["s1_inc_ladder"][-1]
    run_and_wait(app)
    R["sens_blkstat"] = blkstat(tree, "B2")
    try:
        R["sens_table"] = dump_node(tree,
            r"\Data\Model Analysis Tools\Sensitivity\S-1\Output\SENSVAR", 2)
        R["sens_varid"] = dump_node(tree,
            r"\Data\Model Analysis Tools\Sensitivity\S-1\Output\VARID", 1)
        R["sens_stat"] = getval(tree,
            r"\Data\Model Analysis Tools\Sensitivity\S-1\Output\BLKMSG")
    except Exception as e:
        R["sens_err"] = str(e)[:120]
    bkp3 = os.path.join(OUT_DIR, "case8_sensitivity.bkp")
    app.Export(1, bkp3)
    R["bkp_sensitivity"] = bkp3
    sen.Elements.Remove("S-1")
    R["s1_removed"] = True

    # ============ Stage4: DS-1/DS-2 design specs (COL-SPECS) ============
    ds = tree.FindNode(r"\Data\Flowsheeting Options\Design-Spec")

    def build_ds(name, varid, stream, comp, target, var, snt, lo, up):
        ds.Elements.Add(name, "Design-Spec")
        base = r"\Data\Flowsheeting Options\Design-Spec\%s\Input" % name
        fvn = tree.FindNode(base + r"\FVN_VARTYPE").Elements
        table_row(fvn, varid, cap=0.2)   # v3.7.0: verified write
        setval(tree, base + r"\FVN_VARTYPE\%s" % varid, "MASS-FRAC")
        setval(tree, base + r"\FVN_STREAM\%s" % varid, stream)
        setval(tree, base + r"\FVN_SUBS\%s" % varid, "MIXED")
        setval(tree, base + r"\FVN_COMPONEN\%s" % varid, comp)
        setval(tree, base + r"\EXPR1", varid)
        setval(tree, base + r"\EXPR2", target)
        setval(tree, base + r"\TOL", 0.0005)
        setval(tree, base + r"\VARY_VARTYPE", "BLOCK-VAR")
        setval(tree, base + r"\VARYBLOCK", "B2")
        setval(tree, base + r"\VARYVARIABLE", var)
        setval(tree, base + r"\VARYSENTENCE", snt)
        try:
            R["varyuom_auto_" + name] = getval(tree, base + r"\VARYUOM")
        except Exception:
            R["varyuom_auto_" + name] = "NO-NODE"
        setval(tree, base + r"\LOWER", lo)
        setval(tree, base + r"\UPPER", up)

    build_ds("DS-1", "WD", "DIST", "BENZENE", 0.995, "MOLE-RR", "COL-SPECS", 1.0, 10.0)
    build_ds("DS-2", "WT", "BTMS", "TOLUENE", 0.99, "MOLE-D", "COL-SPECS", 40.0, 120.0)
    R["ds1_inc"], ok_ds = inc_check(tree,
        r"\Data\Flowsheeting Options\Design-Spec\DS-1")
    R["ds2_inc"], _ = inc_check(tree,
        r"\Data\Flowsheeting Options\Design-Spec\DS-2")
    run_and_wait(app)
    R["ds_blkstat"] = blkstat(tree, "B2")
    R["ds_dist"] = stream_res(tree, "DIST", ["BENZENE", "TOLUENE"])
    R["ds_btms"] = stream_res(tree, "BTMS", ["TOLUENE", "BENZENE"])
    R["ds1_out"] = dump_node(tree,
        r"\Data\Flowsheeting Options\Design-Spec\DS-1\Output", 2)
    R["ds2_out"] = dump_node(tree,
        r"\Data\Flowsheeting Options\Design-Spec\DS-2\Output", 2)
    R["ds_QCOND_kW"] = (lambda v: round(v * 4.1868 / 1000.0, 2)
                        if isinstance(v, float) else v)(
        read_out(tree, r"\Data\Blocks\B2\Output\COND_DUTY"))
    R["ds_QREB_kW"] = (lambda v: round(v * 4.1868 / 1000.0, 2)
                       if isinstance(v, float) else v)(
        read_out(tree, r"\Data\Blocks\B2\Output\REB_DUTY"))
    bkp4 = os.path.join(OUT_DIR, "case8_radfrac_ds.bkp")
    app.Export(1, bkp4)
    R["bkp_final"] = bkp4
finally:
    with open(os.path.join(OUT_DIR, "case8_result.json"), "w", encoding="utf-8") as f:
        json.dump(R, ensure_ascii=False, fp=f, indent=1, default=str)
    try:
        app.Quit()
    except Exception:
        pass
    time.sleep(5)

slim = {}
for k, v in R.items():
    s = json.dumps(v, ensure_ascii=False, default=str)
    slim[k] = ("...(%d chars)" % len(s)) if len(s) > 800 else v
print(json.dumps(slim, ensure_ascii=False, indent=1, default=str))
