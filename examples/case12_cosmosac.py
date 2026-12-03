# -*- coding: utf-8 -*-
r"""Aspen Plus V11 example: end-to-end COSMO-SAC predictive thermodynamic method (verified)

Demonstration goal
==================
COSMO-SAC (COSMOSAC) is a *predictive* activity-coefficient model -- it needs no binary
interaction parameters, and each component's COSMO (sigma) profile is loaded automatically
from Aspen's built-in 1400+ compound database.
This case uses the classic ethanol-water non-ideal system to show:
  Part A  Flash2 two-phase flash (85 degC / 1 atm, 50/50 mol) -> read back the vapor-liquid
          equilibrium, verifying that COSMOSAC correctly computes the non-ideal VLE
          (ethanol enriched in the vapor, gamma_EtOH>1);
  Part B  RadFrac distillation (20+ stages, total condenser) -> verifying that COSMOSAC can
          drive a rigorous separation calculation; ethanol-water is a minimum-boiling
          azeotrope (~78.2 degC / 95.6 wt% / 89.4 mol% ethanol @1 atm), the ceiling of
          ordinary distillation -- COSMOSAC, with no binary parameters at all, predicts the
          overhead close to the azeotropic composition, which this case uses to demonstrate
          the power of a "predictive" method.

The only difference from the NRTL/UNIFAC examples: GOPSETNAME is set to "COSMOSAC"; everything
else in building/reading results is identical.

Usage
=====
  python case12_cosmosac.py
Dependencies: pywin32 (managed venv: C:\Users\Eric Ye\.workbuddy\binaries\python\envs\default)
Measured: about 60 s for both parts (two independent sessions of about 30 s each).
"""
import json
import os
import sys
import time
import traceback

import pythoncom
import win32com.client

# Outputs go to <outputs_root()>/cosmosac_case12/ -- a per-user directory OUTSIDE the
# skill (see `_paths.py`), overridable with $ASPEN_AUTOMATION_OUTDIR. The skill folder
# itself is a read-only payload: no template ever writes artifacts into it.
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
from _paths import outputs_root               # noqa: E402
from common_aspen import add_comps as _ca_add_comps   # noqa: E402  (v3.7.0 verified writes)
OUT_DIR = os.path.join(outputs_root(), "cosmosac_case12")
COMPONENTS = ("ETHANOL", "WATER")   # both are present in Aspen's built-in COSMO profile database


# ---------------- COM helpers ----------------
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


def run_and_wait(app, timeout=300):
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


def add_comps(tree, cids):
    """v3.7.0: delegate to `common_aspen.add_comps` -- the two
    `sleep(0.3)` per component became read-back polls (worst case ==
    the old timing, so a slow engine still behaves exactly as before)."""
    return _ca_add_comps(tree, cids)


def set_feed(tree, name, t_c, p_atm, flows):
    setval(tree, r"\Data\Streams\%s\Input\TEMP\MIXED" % name, t_c + 273.15)  # K
    setval(tree, r"\Data\Streams\%s\Input\PRES\MIXED" % name, p_atm)
    for cid, f in flows.items():
        setval(tree, r"\Data\Streams\%s\Input\FLOW\MIXED\%s" % (name, cid), f)


def stream_res(tree, name):
    b = r"\Data\Streams\%s\Output" % name
    def g(sub):
        return val(tree, b + "\\" + sub)
    return {
        "T_C": (lambda x: round(x - 273.15, 2) if isinstance(x, (int, float)) else x)(g("TEMP_OUT\\MIXED")),
        "P_atm": g("PRES_OUT\\MIXED"),
        "VFRAC": g("VFRAC_OUT\\MIXED"),
        "mol_kmolh": g("MOLEFLMX\\MIXED"),
        "x_ETOH_mol": g("MOLEFRAC\\MIXED\\ETHANOL"),
        "x_H2O_mol": g("MOLEFRAC\\MIXED\\WATER"),
    }


# ---------------- Part A: Flash2 two-phase VLE ----------------
def run_flash():
    res = {}
    app = win32com.client.DispatchEx("Apwn.Document")
    app.SuppressDialogs = 1
    app.InitNew()
    tree = app.Tree

    setval(tree, r"\Data\Setup\Global\Input\INSET", "MET")
    setval(tree, r"\Data\Properties\Specifications\Input\GOPSETNAME", "COSMOSAC")  # the only difference
    add_comps(tree, COMPONENTS)

    for s in ("FEED", "V", "L"):
        tree.FindNode(r"\Data\Streams").Elements.Add(s + "!MATERIAL")
    tree.FindNode(r"\Data\Blocks").Elements.Add("F1!Flash2")
    tree.FindNode(r"\Data\Blocks\F1\Ports\F(IN)").Elements.Add("FEED")
    tree.FindNode(r"\Data\Blocks\F1\Ports\V(OUT)").Elements.Add("V")
    tree.FindNode(r"\Data\Blocks\F1\Ports\L(OUT)").Elements.Add("L")

    set_feed(tree, "FEED", 85.0, 1.01325, {"ETHANOL": 50.0, "WATER": 50.0})
    setval(tree, r"\Data\Blocks\F1\Input\TEMP", 85.0 + 273.15)   # K
    setval(tree, r"\Data\Blocks\F1\Input\PRES", 1.01325)

    t0 = time.time()
    run_and_wait(app)
    res["elapsed_s"] = round(time.time() - t0, 1)
    res["BLKSTAT_F1"] = val(tree, r"\Data\Blocks\F1\Output\BLKSTAT")
    res["FEED"] = stream_res(tree, "FEED")
    res["VAP"] = stream_res(tree, "V")
    res["LIQ"] = stream_res(tree, "L")
    print("[Part A result]", json.dumps(res, ensure_ascii=False, indent=1, default=str))
    try:
        os.makedirs(OUT_DIR, exist_ok=True)
        app.Export(1, OUT_DIR + r"\case12_flash.bkp")
    except Exception as e:
        print("  (export skip:", e, ")")
    app.Quit()
    return res


# ---------------- Part B: RadFrac distillation (azeotrope ceiling demo) ----------------
def run_radfrac():
    res = {}
    app = win32com.client.DispatchEx("Apwn.Document")
    app.SuppressDialogs = 1
    app.InitNew()
    tree = app.Tree

    setval(tree, r"\Data\Setup\Global\Input\INSET", "MET")
    setval(tree, r"\Data\Properties\Specifications\Input\GOPSETNAME", "COSMOSAC")  # the only difference
    add_comps(tree, COMPONENTS)

    for s in ("FEED", "D", "B"):
        tree.FindNode(r"\Data\Streams").Elements.Add(s + "!MATERIAL")
    tree.FindNode(r"\Data\Blocks").Elements.Add("B1!RadFrac")
    tree.FindNode(r"\Data\Blocks\B1\Ports\F(IN)").Elements.Add("FEED")
    tree.FindNode(r"\Data\Blocks\B1\Ports\LD(OUT)").Elements.Add("D")
    tree.FindNode(r"\Data\Blocks\B1\Ports\B(OUT)").Elements.Add("B")

    set_feed(tree, "FEED", 25.0, 1.01325, {"ETHANOL": 50.0, "WATER": 50.0})
    b = "B1"
    for path, v in [
        (r"\Data\Blocks\%s\Input\NSTAGE" % b, 25),
        (r"\Data\Blocks\%s\Input\CONDENSER" % b, "TOTAL"),
        (r"\Data\Blocks\%s\Input\FEED_STAGE\%s" % (b, "FEED"), 13),
        (r"\Data\Blocks\%s\Input\PRES1" % b, 1.01325),
        (r"\Data\Blocks\%s\Input\FLASH_MAXIT" % b, 200),
        (r"\Data\Blocks\%s\Input\FEED_CONVEN\%s" % (b, "FEED"), "ON-STAGE"),
        (r"\Data\Blocks\%s\Input\BASIS_D" % b, 56.0),   # near a "full-recovery" design point -> overhead approaches the azeotrope (~89.4 mol%)
        (r"\Data\Blocks\%s\Input\BASIS_RR" % b, 3.0),
    ]:
        setval(tree, path, v)
    # DAMPING=SEVERE (required for rigorous-column convergence; see recipes section 9 / aspen_errors_warnings section 1.3)
    setval(tree, r"\Data\Blocks\%s\Input\DAMPING" % b, "SEVERE")

    t0 = time.time()
    run_and_wait(app, timeout=400)
    res["elapsed_s"] = round(time.time() - t0, 1)
    res["B1_BLKSTAT"] = val(tree, r"\Data\Blocks\B1\Output\BLKSTAT")
    res["D_top"] = stream_res(tree, "D")
    res["B_bot"] = stream_res(tree, "B")
    # azeotrope reference: literature value 89.4 mol% / 95.6 wt% ethanol @1 atm (78.2 degC minimum boiling point)
    res["AZEOTROPE_REF_mol"] = 0.894
    res["AZEOTROPE_REF_wt"] = 0.956
    print("[Part B result]", json.dumps(res, ensure_ascii=False, indent=1, default=str))
    try:
        os.makedirs(OUT_DIR, exist_ok=True)
        app.Export(1, OUT_DIR + r"\case12_radfrac.bkp")
    except Exception as e:
        print("  (export skip:", e, ")")
    app.Quit()
    return res


def main():
    out = {}
    os.makedirs(OUT_DIR, exist_ok=True)
    pythoncom.CoInitialize()
    try:
        print("===== Part A: Flash2 two-phase VLE (COSMOSAC) =====")
        out["flash"] = run_flash()
        print(json.dumps(out["flash"], ensure_ascii=False, indent=1, default=str))

        print("\n===== Part B: RadFrac distillation (azeotrope ceiling demo, COSMOSAC) =====")
        out["radfrac"] = run_radfrac()
        print(json.dumps(out["radfrac"], ensure_ascii=False, indent=1, default=str))

        os.makedirs(OUT_DIR, exist_ok=True)
        with open(OUT_DIR + r"\results.json", "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=1, default=str)
        print("\n[OK] results written to", OUT_DIR + r"\results.json")
    finally:
        pythoncom.CoUninitialize()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
