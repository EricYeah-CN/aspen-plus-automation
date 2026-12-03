# -*- coding: utf-8 -*-
r"""Acetone-water vacuum flash flowsheet (Aspen Plus V11 COM automation)

Flowsheet: FEED (2000 kg/h, acetone:water=1:4 by mass, 25C/1.01325bar) -> E1 Heater (80C) -> B2 Flash2 (vacuum)
Design spec: VAPOR mass flow = 500 kg/h (error < 1 kg/h), VARY = B2 pressure (vacuum level)
"""
import json
import os
import sys
import time
import traceback

import pythoncom
import win32com.client

# Runtime artifacts go to `_paths.outputs_root()` -- a per-user directory OUTSIDE the
# skill, overridable with $ASPEN_AUTOMATION_OUTDIR; never committed.
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
from _paths import outputs_root                # noqa: E402  (stdlib only)
from common_aspen import table_row, table_fill   # noqa: E402  (v3.7.0 verified writes)
OUT_DIR = os.path.join(outputs_root(), "acetone_water_flash")
os.makedirs(OUT_DIR, exist_ok=True)
MW = {"ACETONE": 58.08000, "WATER": 18.01528}   # kg/kmol


def val(tree, path):
    try:
        n = tree.FindNode(path)
        return n.Value if n is not None else None
    except Exception:
        return None


def setval(tree, path, v):
    n = tree.FindNode(path)
    if n is None:
        raise RuntimeError("NO NODE: " + path)
    n.Value = v
    return v


def dump_children(tree, base):
    """Enumerate the child node names of any node (generic tool for probing ports/input parameters)"""
    n = tree.FindNode(base)
    if n is None:
        return []
    names = []
    els = n.Elements
    for i in range(els.Count):
        names.append(els(i).Name)
    return names


def connect(tree, block, port, stream):
    """Connect a stream by port name; the port name is matched fault-tolerantly via the IN/OUT keywords"""
    path = r"\Data\Blocks\%s\Ports\%s" % (block, port)
    n = tree.FindNode(path)
    if n is None:
        raise RuntimeError("NO PORT %s for %s; actual: %s" % (port, block, dump_children(tree, r"\Data\Blocks\%s\Ports" % block)))
    n.Elements.Add(stream)


def run_and_wait(app, timeout=400):
    app.Run2()
    t0 = time.time()
    while True:
        try:
            if not app.Engine.IsRunning:
                break
        except Exception:
            break
        if time.time() - t0 > timeout:
            raise RuntimeError("run timeout")
        time.sleep(1)
    time.sleep(2)


def main():
    res = {}
    pythoncom.CoInitialize()
    app = win32com.client.DispatchEx("Apwn.Document")   # force a new instance to avoid attaching to a residual one
    app.InitNew()
    app.SuppressDialogs = 1
    tree = app.Tree

    # ---- Global: unit set MET + property method NRTL ----
    setval(tree, r"\Data\Setup\Global\Input\INSET", "MET")
    setval(tree, r"\Data\Properties\Specifications\Input\GOPSETNAME", "NRTL")

    # ---- Components ACETONE / WATER (2-D table) ----
    tbl = tree.FindNode(r"\Data\Components\Specifications\Input\TYPE").Elements
    table_fill(tbl, ("ACETONE", "WATER"))   # v3.7.0: verified writes

    # ---- Streams: FEED (feed) H2 (after heating) VAPOR (vapor) LIQUID (liquid) ----
    for s in ("FEED", "H2", "VAPOR", "LIQUID"):
        tree.FindNode(r"\Data\Streams").Elements.Add(s + "!MATERIAL")

    # ---- Blocks: E1 Heater + B2 Flash2 ----
    tree.FindNode(r"\Data\Blocks").Elements.Add("E1!Heater")
    tree.FindNode(r"\Data\Blocks").Elements.Add("B2!Flash2")

    # ---- Probe ports (record for diagnostics) ----
    res["ports_E1"] = dump_children(tree, r"\Data\Blocks\E1\Ports")
    res["ports_B2"] = dump_children(tree, r"\Data\Blocks\B2\Ports")
    res["input_E1"] = dump_children(tree, r"\Data\Blocks\E1\Input")
    res["input_B2"] = dump_children(tree, r"\Data\Blocks\B2\Input")
    print("ports_E1:", res["ports_E1"])
    print("ports_B2:", res["ports_B2"])
    print("input_E1:", res["input_E1"])
    print("input_B2:", res["input_B2"])

    # ---- Port connections (verified on V11: Heater product P(OUT); Flash2 feed F(IN)) ----
    connect(tree, "E1", "F(IN)", "FEED")
    connect(tree, "E1", "P(OUT)", "H2")
    connect(tree, "B2", "F(IN)", "H2")
    connect(tree, "B2", "V(OUT)", "VAPOR")
    connect(tree, "B2", "L(OUT)", "LIQUID")

    # ---- Feed FEED: 25C / 1.01325bar, 2000 kg/h acetone:water=1:4 (mass) ----
    f_ace = 400.0 / MW["ACETONE"]     # 6.887 kmol/h
    f_wat = 1600.0 / MW["WATER"]      # 88.815 kmol/h
    setval(tree, r"\Data\Streams\FEED\Input\TEMP\MIXED", 298.15)  # 25C -> 298.15 K (under V11 MET the temperature input unit is verified to be K)
    setval(tree, r"\Data\Streams\FEED\Input\PRES\MIXED", 1.01325)
    setval(tree, r"\Data\Streams\FEED\Input\FLOW\MIXED\ACETONE", round(f_ace, 3))
    setval(tree, r"\Data\Streams\FEED\Input\FLOW\MIXED\WATER", round(f_wat, 3))

    # ---- E1 Heater: outlet 80C, pressure 1.01325 bar (duty determined automatically by the temperature spec) ----
    # Verified on the V11 tree: the numeric nodes are TEMP/PRES (SPC_* are enums, they do not accept numbers, do not set them)
    setval(tree, r"\Data\Blocks\E1\Input\TEMP", 353.15)  # 80C -> 353.15 K
    setval(tree, r"\Data\Blocks\E1\Input\PRES", 1.01325)
    res["E1_SPEC_OPT_init"] = val(tree, r"\Data\Blocks\E1\Input\SPEC_OPT")   # verified default is TP (temperature + pressure), TEMP/PRES already satisfy it

    # ---- B2 Flash2: TP spec (T=80C fixed + P controlled by the DS), the makeup duty to hold 80C is computed automatically ----
    setval(tree, r"\Data\Blocks\B2\Input\TEMP", 353.15)  # 80C -> 353.15 K
    setval(tree, r"\Data\Blocks\B2\Input\PRES", 0.5)
    res["B2_SPEC_OPT_init"] = val(tree, r"\Data\Blocks\B2\Input\SPEC_OPT")

    # ---- Design spec DS-1: VAPOR mass flow = 500 kg/h, VARY = B2 pressure ----
    # Verified with V11 COM: the valid FVN_VARTYPE enums are MASS-FLOW/MOLE-FLOW/MASS-FRAC etc. (the whole STREAM-VAR family is invalid);
    # total stream mass flow = the sum of the two component MASS-FLOW variables, EXPR1 = "VF+VF1"
    ds = tree.FindNode(r"\Data\Flowsheeting Options\Design-Spec")
    ds.Elements.Add("DS-1", "Design-Spec")
    base = r"\Data\Flowsheeting Options\Design-Spec\DS-1\Input"
    fvn = tree.FindNode(base + r"\FVN_VARTYPE").Elements
    for vid, comp in (("VF", "WATER"), ("VF1", "ACETONE")):
        table_row(fvn, vid)   # v3.7.0: verified write (was InsertRow + sleep 0.3 x2)
        setval(tree, base + r"\FVN_VARTYPE\%s" % vid, "MASS-FLOW")
        setval(tree, base + r"\FVN_STREAM\%s" % vid, "VAPOR")
        setval(tree, base + r"\FVN_COMPONEN\%s" % vid, comp)
        setval(tree, base + r"\FVN_SUBS\%s" % vid, "MIXED")
    expr1 = "VF+VF1"
    res["DS_scheme"] = "SCHEME-B(MASS-FLOW, VF=WATER+VF1=ACETONE)"
    print("DS scheme:", res["DS_scheme"], "| EXPR1:", expr1)

    for path, v in [
        (base + r"\EXPR1", expr1),
        (base + r"\EXPR2", 500.0),       # kg/h
        (base + r"\TOL", 0.1),           # error < 0.1 kg/h, far better than the 1 kg/h requirement
        (base + r"\VARY_VARTYPE", "BLOCK-VAR"),
        (base + r"\VARYBLOCK", "B2"),
        (base + r"\VARYVARIABLE", "PRES"),
        (base + r"\VARYSENTENCE", "PARAM"),
        (base + r"\LOWER", 0.15),
        (base + r"\UPPER", 0.9),
    ]:
        setval(tree, path, v)

    # ---- Run ----
    t0 = time.time()
    run_and_wait(app, timeout=400)
    res["elapsed_s"] = round(time.time() - t0, 1)

    # ---- Read results ----
    res["DS"] = {nm: val(tree, r"\Data\Flowsheeting Options\Design-Spec\DS-1\Output\%s" % nm)
                 for nm in ("BLKSTAT", "FINAL_VAL", "PER_ERROR")}
    res["B2_BLKSTAT"] = val(tree, r"\Data\Blocks\B2\Output\BLKSTAT")
    res["E1_BLKSTAT"] = val(tree, r"\Data\Blocks\E1\Output\BLKSTAT")
    res["B2_PRES_input"] = val(tree, r"\Data\Blocks\B2\Input\PRES")   # DS initial value (atm), not the final value

    # Probe output node names (diagnostics)
    res["out_stream"] = dump_children(tree, r"\Data\Streams\H2\Output")
    res["out_E1"] = dump_children(tree, r"\Data\Blocks\E1\Output")
    res["out_B2"] = dump_children(tree, r"\Data\Blocks\B2\Output")
    print("out_stream:", res["out_stream"])
    print("out_E1:", res["out_E1"])
    print("out_B2:", res["out_B2"])

    # B2 actual operating pressure after DS convergence: under V11 MET the B_PRES output node is directly in atm (verified: 0.5 atm initial -> read 0.724)
    b_pres_atm = val(tree, r"\Data\Blocks\B2\Output\B_PRES")
    res["B2_P_act_atm"] = round(b_pres_atm, 4)
    res["B2_P_act_Pa"] = round(b_pres_atm * 101325.0, 1) if b_pres_atm else None

    def first_val(*paths):
        for p in paths:
            v = val(tree, p)
            if v is not None:
                return v
        return None

    res["T_H2_K"] = val(tree, r"\Data\Streams\H2\Output\TEMP_OUT\MIXED")     # temperature after heating (K)
    for s in ("VAPOR", "LIQUID", "H2", "FEED"):
        res["%s_kg" % s] = val(tree, r"\Data\Streams\%s\Output\MASSFLMX\MIXED" % s)
        res["%s_T_K" % s] = val(tree, r"\Data\Streams\%s\Output\TEMP_OUT\MIXED" % s)
        res["%s_vfrac" % s] = val(tree, r"\Data\Streams\%s\Output\VFRAC_OUT\MIXED" % s)
        res["%s_w_acetone" % s] = val(tree, r"\Data\Streams\%s\Output\MASSFRAC\MIXED\ACETONE" % s)
        res["%s_w_water" % s] = val(tree, r"\Data\Streams\%s\Output\MASSFRAC\MIXED\WATER" % s)
        # mass enthalpy kJ/kg (with multiple candidate paths as fallback)
        res["%s_h" % s] = first_val(
            r"\Data\Streams\%s\Output\ENTHALPY_MASS\MIXED" % s,
            r"\Data\Streams\%s\Output\ENTHALPY\MIXED" % s,
            r"\Data\Streams\%s\Output\HMX\MIXED" % s,
        )

    # ---- Duty (unit-calibration experiment conclusion: under V11 MET the unit of QNET/QCALC/HMX_FLOW = cal/s, x4.1868 -> W) ----
    res["E1_QNET_cals"] = val(tree, r"\Data\Blocks\E1\Output\QNET")
    res["B2_QNET_cals"] = val(tree, r"\Data\Blocks\B2\Output\QNET")
    res["E1_duty_kW"] = round(res["E1_QNET_cals"] * 4.1868 / 1000.0, 2) if res["E1_QNET_cals"] is not None else None
    res["B2_duty_kW"] = round(res["B2_QNET_cals"] * 4.1868 / 1000.0, 2) if res["B2_QNET_cals"] is not None else None
    print(json.dumps(res, ensure_ascii=False, indent=1))

    # ---- Save ----
    app.SaveAs(os.path.join(OUT_DIR, "acetone_water_flash.apw"))
    app.Export(1, os.path.join(OUT_DIR, "acetone_water_flash.bkp"))
    with open(os.path.join(OUT_DIR, "results.json"), "w", encoding="utf-8") as f:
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
