# -*- coding: utf-8 -*-
"""Chapter 6 heat exchange unit simulation (PPT case reproduction)
Heater: water 45 C->90 C, 1 atm, 10000 kg/h, no pressure drop, IAPWS-95, utility 125 C steam
HeatX:  hot stream = 90 C outlet vs cold stream 25 C/1 atm/5000 kg/h water, DUTY=300kW; variant: cold stream outlet 80 C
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
                          dump_node, outputs_root)

OUT_DIR = outputs_root()          # artifacts never land inside the skill (see _paths.py)
# Template: run standalone, produce case6_heat_exchangers.bkp + case6_result.json under OUT_DIR
os.makedirs(OUT_DIR, exist_ok=True)
R = {}

# MET unit set: TEMP=K, PRES=atm, FLOW=kmol/h, duty=cal/s (1 kW = 238.8459 cal/s)
MW_H2O = 18.01528
F1_KGH = 10000.0
F1_KMOLH = F1_KGH / MW_H2O          # 555.085
C1_KGH = 5000.0
C1_KMOLH = C1_KGH / MW_H2O          # 277.542
DUTY_300KW = 300.0 * 238.8459       # cal/s


def kw(v_cal_s):
    return round(v_cal_s * 4.1868 / 1000.0, 3) if isinstance(v_cal_s, (int, float)) else None


def try_set(tree, path, candidates, value):
    """Try enumeration candidates in order, return the successful value"""
    for c in candidates:
        try:
            tree.FindNode(path).Value = c
            if getval(tree, path) == c:
                return c
        except Exception:
            continue
    return None


def main():
    pythoncom_ok = True
    app = win32com.client.dynamic.Dispatch(win32com.client.DispatchEx("Apwn.Document"))
    app.SuppressDialogs = 1
    app.InitNew()
    tree = app.Tree

    # ---- Global settings ----
    setval(tree, r"\Data\Setup\Global\Input\INSET", "MET")
    m = try_set(tree, r"\Data\Properties\Specifications\Input\GOPSETNAME",
                ["IAPWS95", "IAPWS-95", "IAPWS"], None)
    R["method"] = m
    assert m, "IAPWS95 method not accepted"

    # ---- Components ----
    add_comps(tree, ["WATER"])
    R["comp_dbname"] = getval(tree, r"\Data\Components\Specifications\Input\DBNAME\WATER")

    # ---- Streams ----
    add_stream(tree, "F1"); add_stream(tree, "F2")          # Heater in/out
    add_stream(tree, "C1"); add_stream(tree, "HOTOUT"); add_stream(tree, "COLDOUT")

    # ---- Heater H1 ----
    add_block(tree, "H1", "Heater")
    port(tree, "H1", "F(IN)", "F1")
    port(tree, "H1", "P(OUT)", "F2")
    set_feed(tree, "F1", 318.15, 1.01325, {"WATER": round(F1_KMOLH, 4)})  # 45C 1atm
    setval(tree, r"\Data\Blocks\H1\Input\TEMP", 363.15)     # 90C
    setval(tree, r"\Data\Blocks\H1\Input\PRES", 1.01325)    # no pressure drop

    # ---- Utility U-STEAM (125 C steam) ----
    try:
        tree.FindNode(r"\Data\Utilities").Elements.Add("U-STEAM", "STEAM")
        setval(tree, r"\Data\Utilities\U-STEAM\Input\TIN", 398.15)    # 125C
        setval(tree, r"\Data\Utilities\U-STEAM\Input\TOUT", 398.15)   # saturated condensation
        setval(tree, r"\Data\Utilities\U-STEAM\Input\CALOPT", "DUTY")
        # Heater utility association: find keys in Input containing UTIL
        util_keys = []
        n = tree.FindNode(r"\Data\Blocks\H1\Input")
        for i in range(n.Elements.Count):
            nm = n.Elements(i).Name
            if nm and "UTIL" in nm.upper():
                util_keys.append(nm)
        R["h1_util_keys"] = util_keys
        if util_keys:
            setval(tree, r"\Data\Blocks\H1\Input\%s" % util_keys[0], "U-STEAM")
    except Exception as e:
        R["usteam_err"] = str(e)[:200]

    # ---- HeatX X1 ----
    add_block(tree, "X1", "HeatX")
    port(tree, "X1", "H(IN)", "F2")
    port(tree, "X1", "H(OUT)", "HOTOUT")
    port(tree, "X1", "C(IN)", "C1")
    port(tree, "X1", "C(OUT)", "COLDOUT")
    set_feed(tree, "C1", 298.15, 1.01325, {"WATER": round(C1_KMOLH, 4)})  # 25C 1atm
    setval(tree, r"\Data\Blocks\X1\Input\MODE", "SHORTCUT")
    setval(tree, r"\Data\Blocks\X1\Input\TYPE", "COUNTERCURRENT")

    # ===== Run A: DUTY = 300 kW =====
    setval(tree, r"\Data\Blocks\X1\Input\SPEC", "DUTY")
    setval(tree, r"\Data\Blocks\X1\Input\VALUE", DUTY_300KW)
    run_and_wait(app)
    R["A_blkstat_H1"] = blkstat(tree, "H1")
    R["A_blkstat_X1"] = blkstat(tree, "X1")
    R["A_H1_duty_kW"] = kw(getval(tree, r"\Data\Blocks\H1\Output\QNET"))
    R["A_X1_duty_kW"] = kw(getval(tree, r"\Data\Blocks\X1\Output\QNET"))
    R["A_HOTOUT"] = stream_res(tree, "HOTOUT", ["WATER"])
    R["A_COLDOUT"] = stream_res(tree, "COLDOUT", ["WATER"])
    # Utility results (steam consumption)
    try:
        n = tree.FindNode(r"\Data\Utilities\U-STEAM\Output")
        if n is not None:
            R["usteam_output"] = dump_node(tree, r"\Data\Utilities\U-STEAM\Output", 2)
    except Exception as e:
        R["usteam_out_err"] = str(e)[:150]

    # ===== Run B: cold stream outlet 80 C =====
    spec_b = try_set(tree, r"\Data\Blocks\X1\Input\SPEC",
                     ["COLD-TEMP", "COLD_TEMP", "COLOUT-TEMP"], None)
    R["B_spec"] = spec_b
    if spec_b:
        setval(tree, r"\Data\Blocks\X1\Input\VALUE", 353.15)  # 80C -> K
        run_and_wait(app)
        R["B_blkstat_X1"] = blkstat(tree, "X1")
        R["B_X1_duty_kW"] = kw(getval(tree, r"\Data\Blocks\X1\Output\QNET"))
        R["B_HOTOUT"] = stream_res(tree, "HOTOUT", ["WATER"])
        R["B_COLDOUT"] = stream_res(tree, "COLDOUT", ["WATER"])

    # ---- Save ----
    bkp = os.path.join(OUT_DIR, "case6_heat_exchangers.bkp")
    app.Export(1, bkp)
    R["bkp"] = bkp
    app.Quit()
    time.sleep(5)

    with open(os.path.join(OUT_DIR, "case6_result.json"), "w", encoding="utf-8") as f:
        json.dump(R, f, ensure_ascii=False, indent=1, default=str)
    print(json.dumps(R, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        traceback.print_exc()
        with open(os.path.join(OUT_DIR, "case6_result.json"), "w", encoding="utf-8") as f:
            json.dump(R, f, ensure_ascii=False, indent=1, default=str)
