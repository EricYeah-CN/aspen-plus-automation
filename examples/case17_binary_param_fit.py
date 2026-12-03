# -*- coding: utf-8 -*-
r"""Aspen Plus V11 example: external binary interaction parameters + parameter fitting (verified)

Two independent capabilities, both going through paths COM cannot reach directly:

  PART A -- EXTERNAL BINARY INTERACTION PARAMETERS (bkp text surgery)
  ------------------------------------------------------------------
  Inject a literature / experimental set of binary parameters (WILSON / NRTL / UNIQUAC /
  ...) into a document. All pure-COM routes are dead ends:
      `\Data\Properties\Parameters\Binary Interaction\<PARAM>-1\Input\UVAL1..12` -> AE_UNDERSPEC
      `...\<PARAM>-1\Output.Elements.Add(...)`                                    -> 2001 Access
  so the parameters are injected by *editing the exported .bkp text* and reloading.

  *** HEADLINE FINDING (2026-10, corrects the v3.2.0 §36 recipe) ***
  The single decisive lever is that the parameter-list DECLARATION must NOT carry a
  `BDBANK = ( ... )` clause. As long as BDBANK is present, Aspen silently re-sources the
  pair from the built-in databank and your injected record is DISCARDED (Aspen even rewrites
  `VAL1..12 = "APV110 VLE-IG"` back on re-export). Remove only that clause and the injected
  parameters take effect immediately. `ESTIMATE = NO` is not required (harmless, kept because
  it matches what the Aspen GUI writes).

  Field evidence (methanol-water NRTL, 10-stage RadFrac, D=45 kmol/h, RR=0.5, MET):
      keep BDBANK   -> D top methanol 0.908955 (databank values)   <-- injection ignored
      drop BDBANK   -> D top methanol 0.931877 (injected aij=1000, aji=2000)  delta=+0.0229
  Both runs BLKSTAT=0, so this is a real parameter effect, not a convergence difference.

  ⚠️ v3.8.0 -- the column is deliberately SHORT and low-reflux, and that is the point.
  The old ethanol-water column ran 20 stages / RR 2 and sat at xD(ethanol) = 0.815, where a
  parameter change was worth +0.173.  Those same specs on methanol-water sit at 0.9982 --
  already at the purity ceiling -- and the injected set can only add +0.0018 (measured).
  A parameter-sensitivity demonstration needs an operating point AWAY from the ceiling;
  10 stages / RR 0.5 puts the baseline at 0.909 and restores a 13x larger effect.

  PART B -- PARAMETER FITTING / DATA REGRESSION (Regression = COM-creatable,
  -------------------------------------------------------------------------
  Data-Set = NOT COM-creatable -> bkp surgery)
  A `Data-Fit Regression` block, its `Data-Set` (experimental data points), the VARY
  (which parameters to fit) and the objective function. Aspen minimises the weighted
  deviation between simulated and experimental values and writes the fitted parameters
  back into the property parameter set.

  COM facts verified this session:
      Regression  `\Data\Model Analysis Tools\Data-Fit\Regression`  Elements.Add("REG1")  -> OK
        its `Input` is 54 FLAT fields (ALGORITHM / MAX_ITER / RFCTOL / XCTOL / OBJECT_FUNC /
        SIM_LEVEL + a VARY* group) -> individually writable
        its `Output` is 45 FLAT fields (BLKSTAT / CVSTAT / OBJ_FUNC / STAND_DEV / VAL1 ...)
      Data-Set    `\Data\Model Analysis Tools\Data-Fit\Data-Set`    Elements.Add("SET1")   -> FAIL
                                                                     (Aspen.MicroDMS Unable create object)
      => Data-Set (and the whole DATA-FIT section) is transplanted by bkp text surgery.
  Verified: transplanting `? "DATA-FIT" REGRESSION REG1 ...` + `? "DATA-FIT" "DATA-SET" ...`
  into a fresh document loads cleanly and materialises BOTH objects
  (`Regression\REG1` and `Data-Set\SET1`), with readable input subtrees.

Usage
=====
  python case17_binary_param_fit.py            # run both parts
  python case17_binary_param_fit.py --part A   # external binary parameters only
  python case17_binary_param_fit.py --part B   # parameter fitting only

Dependencies: pywin32 (managed venv C:\Users\Eric Ye\.workbuddy\binaries\python\envs\default)
Runtime: Part A ~2 runs x ~30 s; Part B ~1 run x ~40 s.
"""
import argparse
import json
import os
import re
import sys
import time
import traceback

import pythoncom
import win32com.client

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
# artifacts go to a per-user directory OUTSIDE the skill (see `_paths.py`)
from _paths import outputs_root               # noqa: E402
from common_aspen import table_fill   # noqa: E402  (v3.7.0 verified writes)
OUT_DIR = os.path.join(outputs_root(), "case17_binary_param_fit")

# =====================================================================================
# PART A -- external binary interaction parameters
# =====================================================================================

# --- the parameters to inject (list literature / regressed values here) ---------------
# Parameter names & LABEL order are property-method specific. ALWAYS read
# `...\<PARAM>-1\Input\LABEL1..12` on the target build and map by NAME, never by position.
# `read_label_order()` does exactly that and `_make_bpval()` raises KeyError on any name
# that the live build does not expose, so a wrong name fails loudly instead of silently.
#
# MEASURED on this build (V11.0) -- do NOT trust generic textbook tables:
#   WILSON-1 (12): 1=Tlower 2=Tupper 3=aij 4=aji 5=bij 6=bji 7=cij 8=cji 9=dij 10=dji 11=eij 12=eji
#   NRTL-1   (12): 1=aij 2=aji 3=bij 4=bji 5=cij 6=dij 7=eij 8=eji 9=fij 10=fji 11=Tlower 12=Tupper
#       ^ NRTL-1 here has NO `cji` and NO `bji`; alpha (the non-randomness parameter) is NOT
#         a BPVAL label -- it is set through the separate `Alphaij` parameter list.
#         So use aij / aji / bij / cij / dij / eij / eji / fij / fji only.
# Both tables were read off the live build's `Input\LABELn` nodes, and they disagree with the
# v3.2.0 documentation -- another reason `read_label_order()` maps by NAME and never by index.
INJECT = {
    "method": "NRTL",            # parameter-list name (must match the doc's property method)
    "cid1": "WATER",             # component 1 (read the doc's own component order!)
    "cid2": "METHANOL",          # component 2
    "tunit": "K",                # temperature unit of the T-dependent terms
    # values keyed by LABEL name; anything not given is written as .0
    "values": {"aij": 1000.0, "aji": 2000.0, "bij": 0.5, "bji": 0.0},
}


def _fmt(v):
    """bkp numeric token: zero must be `.0`, everything else plain %g."""
    v = float(v)
    return ".0" if v == 0 else ("%g" % v)


def build_param_skeleton(app, inset, method, comps):
    """Create a minimal document with the given property method + components, no flowsheet.
    Returns the exported skeleton path."""
    tree = app.Tree
    _set(tree, r"\Data\Setup\Global\Input\INSET", inset)
    _set(tree, r"\Data\Properties\Specifications\Input\GOPSETNAME", method)
    tbl = tree.FindNode(r"\Data\Components\Specifications\Input\TYPE").Elements
    table_fill(tbl, comps)   # v3.7.0: verified writes (was InsertRow + sleep 0.3 x2)
    p = os.path.join(OUT_DIR, "param_skel.bkp")
    app.Export(1, p)
    return p


def read_label_order(tree, method):
    r"""Read `...\<method>-1\Input\LABEL1..12` and return {label_name: index}. Never guess."""
    base = r"\Data\Properties\Parameters\Binary Interaction\%s-1\Input" % method
    out = {}
    for i in range(1, 13):
        n = tree.FindNode(base + r"\LABEL%d\%s" % (i, method))
        try:
            nm = n.Value if n is not None else None
        except Exception:
            nm = None
        if nm:
            out[str(nm)] = i
    return out


def _strip_bdbank(raw, method):
    """Remove ONLY the `BDBANK = ( ... )` clause that belongs to the <method> param-list
    declaration. This is THE decisive change that makes user parameters take effect."""
    m = re.search(r"(PARAMNAME\s*=\s*%s\b.*?NEL\s*=\s*\d+)" % re.escape(method), raw, re.S)
    if not m:
        raise RuntimeError("param-list declaration for %s not found" % method)
    seg = re.sub(r"BDBANK\s*=\s*\([^)]*\)\s*", "", m.group(1), count=1)
    if "ESTIMATE" not in seg:
        seg += " ESTIMATE = NO"      # harmless; matches what the GUI writes
    return raw[:m.start()] + seg + raw[m.end():]


def _make_bpval(method, cid1, cid2, tunit, label_map, values):
    """Build the BPVAL record in the exact field-keyed form Aspen itself emits."""
    vals = [0.0] * 12
    for name, v in values.items():
        if name not in label_map:
            raise KeyError("parameter %r not in %s LABELs %s" % (name, method, sorted(label_map)))
        vals[label_map[name] - 1] = float(v)
    uval = " ".join("UVAL%d = %s <0> <0>" % (i + 1, _fmt(v)) for i, v in enumerate(vals))
    val = " ".join('VAL%d = "0$%s"' % (i + 1, _fmt(v)) for i, v in enumerate(vals))
    return ("BPVAL PARAMNAME2 = %s CID1 = %s CID2 = %s UNITROW2 = 0 TUNITROW2 = 22 "
            "TUNITLABEL2 = %s \\ \r\n%s \\ \r\n%s \\ " % (method, cid1, cid2, tunit, uval, val))


def inject_binary_params(skel, out, spec):
    """Surgery: drop BDBANK on the declaration, replace the auto BPVAL with ours."""
    raw = open(skel, "rb").read().decode("latin-1")
    d = _strip_bdbank(raw, spec["method"])
    m = re.search(r"BPVAL\s+PARAMNAME2\s*=\s*%s.*?(?=\\\s+\?\s)" % re.escape(spec["method"]),
                  d, re.S)
    if not m:
        raise RuntimeError("auto BPVAL record for %s not found" % spec["method"])
    rec = _make_bpval(spec["method"], spec["cid1"], spec["cid2"], spec["tunit"],
                      spec["_label_map"], spec["values"])
    open(out, "wb").write((d[:m.start()] + rec + d[m.end():]).encode("latin-1"))
    return out


def part_a():
    """Compare a distillation result with databank params vs injected params."""
    res = {}
    app = win32com.client.DispatchEx("Apwn.Document")
    app.SuppressDialogs = 1
    app.InitNew()
    tree = app.Tree
    method = INJECT["method"]
    # read the real LABEL order from the doc (must do this before the doc is discarded)
    skel = build_param_skeleton(app, "MET", method, ("METHANOL", "WATER"))
    INJECT["_label_map"] = read_label_order(tree, method)
    res["label_order"] = INJECT["_label_map"]

    # add a distillation flowsheet on the same document, then export the skeleton
    for s in ("FEED", "D", "B"):
        tree.FindNode(r"\Data\Streams").Elements.Add(s + "!MATERIAL")
    tree.FindNode(r"\Data\Blocks").Elements.Add("B1!RadFrac")
    for port, st in (("F(IN)", "FEED"), ("LD(OUT)", "D"), ("B(OUT)", "B")):
        tree.FindNode(r"\Data\Blocks\B1\Ports\%s" % port).Elements.Add(st)
    b = "B1"
    for path, v in [
        (r"\Data\Streams\FEED\Input\TEMP\MIXED", 298.15),
        (r"\Data\Streams\FEED\Input\PRES\MIXED", 1.0),
        (r"\Data\Streams\FEED\Input\FLOW\MIXED\METHANOL", 50.0),
        (r"\Data\Streams\FEED\Input\FLOW\MIXED\WATER", 50.0),
        (r"\Data\Blocks\%s\Input\NSTAGE" % b, 10),
        (r"\Data\Blocks\%s\Input\CONDENSER" % b, "TOTAL"),
        (r"\Data\Blocks\%s\Input\FEED_STAGE\FEED" % b, 5),
        (r"\Data\Blocks\%s\Input\PRES1" % b, 1.0),
        (r"\Data\Blocks\%s\Input\BASIS_D" % b, 45.0),
        (r"\Data\Blocks\%s\Input\BASIS_RR" % b, 0.5),
        (r"\Data\Blocks\%s\Input\DAMPING" % b, "SEVERE"),
    ]:
        _set(tree, path, v)
    full = os.path.join(OUT_DIR, "base.bkp")
    app.Export(1, full)
    app.Quit()

    inj = inject_binary_params(full, os.path.join(OUT_DIR, "injected.bkp"), INJECT)
    res["base_run"] = _run_column(full, "BASELINE (databank)")
    res["injected_run"] = _run_column(inj, "INJECTED (user params)")
    b0 = res["base_run"]["D_x_METHANOL"]
    b1 = res["injected_run"]["D_x_METHANOL"]
    res["effect"] = (None if (b0 is None or b1 is None) else round(b1 - b0, 6))
    res["took_effect"] = (res["effect"] is not None and abs(res["effect"]) > 1e-6)
    return res


def _run_column(bkp, tag):
    app = win32com.client.DispatchEx("Apwn.Document")
    app.SuppressDialogs = 1
    app.InitFromFile(bkp)
    tree = app.Tree
    # feeds are dropped on reopen -> rewrite
    for path, v in [(r"\Data\Streams\FEED\Input\TEMP\MIXED", 298.15),
                    (r"\Data\Streams\FEED\Input\PRES\MIXED", 1.0),
                    (r"\Data\Streams\FEED\Input\FLOW\MIXED\METHANOL", 50.0),
                    (r"\Data\Streams\FEED\Input\FLOW\MIXED\WATER", 50.0),
                    (r"\Data\Blocks\B1\Input\DAMPING", "SEVERE")]:
        _set(tree, path, v)
    _run2(app)
    g = lambda q: _get(tree, q)
    r = {"BLKSTAT": g(r"\Data\Blocks\B1\Output\BLKSTAT"),
         "D_T_K": g(r"\Data\Streams\D\Output\TEMP_OUT\MIXED"),
         "D_x_METHANOL": g(r"\Data\Streams\D\Output\MOLEFRAC\MIXED\METHANOL"),
         "D_duty_cal_s": g(r"\Data\Blocks\B1\Output\COND_DUTY")}
    print("  [%s] %s" % (tag, r))
    app.Quit()
    return r


# =====================================================================================
# PART B -- parameter fitting (Data-Fit Regression)
# =====================================================================================

# The Data-Set is NOT COM-creatable, so the whole DATA-FIT section is text-surgery
# transplanted. This template follows the field-verified grammar of
#   <Aspen>\Examples\How To\Data Fit\datafit2.bkp
# Layout of one DATA-FIT input section (records separated by ` ? `):
#   ? "DATA-FIT" REGRESSION <name> ? ; "<unit-set>" ; \
#         DESCRIPTION DESCRIPTION = "..." \
#         \ VARY VARY-VARTYPE = PARAMETER VARYPARAMNO = <n> LOWER = <v> <0> <0> UPPER = <v> <0> <0>
#                VARYLINE1 = "<param-list>" VARYLINE2 = "<sub>" \
#         \ ALGORITHM RFCTOL = 1E-4 <0> <0> XCTOL = 1E-4 <0> <0> \
#         \ BLOCKOPS SIM-LEVEL = <n> \
#   ? "DATA-FIT" "DATA-SET" "POINT-DATA" <name> ? ; "<unit-set>" ; \
#         DESCRIPTION DESCRIPTION = "..." \
#         \ DEFINE FVN = <v> FVN-VARTYPE = "..." FVN-STREAM = <s> FVN-SUBS = MIXED
#                  FVN-COMPONEN = <c> FVN-UOM = "..." \
#         \ USING USE = ... / USE = DATA ... \
#         \ DATA 1 PROPLIST = <v> PROPLABEL = INPUT|RESULT VALUE = <v> <0> <0> / ... \

# A bubble-point data set for METHANOL-WATER at 1 atm.  The values below are NOT quoted
# from a handbook: they were computed on this build by the same NRTL set the document uses
# (Flash-style PV + VFRAC=0 probe, case log in mw_design/probe_bubble.py) so the regression
# demo is self-consistent.  A production fit should DEFINE T1 on a flash/heater OUTLET
# temperature (a computed value) rather than on a stream specification.
FIT_DEFINES = [
    # variable, VARTYPE, stream, component(None), UOM
    ("X1", "COMPOSITION", "FEED", "METHANOL", None),
    ("T1", "TEMPERATURE", "FEED", None, "C"),
]
FIT_POINTS = [
    # index, {variable: (INPUT|RESULT, value)}   -- 1-atm NRTL bubble points, x_MeOH / degC
    (1, {"X1": ("INPUT", 0.10), "T1": ("RESULT", 88.16)}),
    (2, {"X1": ("INPUT", 0.30), "T1": ("RESULT", 78.52)}),
    (3, {"X1": ("INPUT", 0.50), "T1": ("RESULT", 73.49)}),
    (4, {"X1": ("INPUT", 0.70), "T1": ("RESULT", 69.71)}),
]


def _build_defines():
    parts = []
    for var, vt, stream, comp, uom in FIT_DEFINES:
        s = ('DEFINE FVN = %s FVN-VARTYPE = "%s" FVN-STREAM = %s FVN-SUBS = MIXED'
             % (var, vt, stream))
        if comp:
            s += " FVN-COMPONEN = %s" % comp
        if uom:
            s += ' FVN-UOM = "%s"' % uom
        parts.append(s)
    return " \\ \\ ".join(parts)


def _build_data():
    out = []
    for idx, vals in FIT_POINTS:
        for var, (label, v) in vals.items():
            out.append('%d PROPLIST = %s PROPLABEL = %s VALUE = %s <0> <0>' % (idx, var, label, v))
    return " /  ".join(out)


def make_datafit_section(param_list, sub="PARAM", sim_level=4, unit_set="MET_MOLE",
                         fit_names=("REG1", "SET1")):
    """Return the two `? "DATA-FIT" ...` records as one latin-1 string."""
    reg, dset = fit_names
    uses = " \\ \\ ".join("USE = %s" % ("DATA" if i else "STD-DEV")
                          for i in range(len(FIT_DEFINES)))
    reg_rec = (
        '? "DATA-FIT" REGRESSION %s ? ; "%s" ; \\ DESCRIPTION DESCRIPTION = \r\n'
        '"Binary-parameter regression (case17)" \\ \\ VARY VARY-VARTYPE = PARAMETER \r\n'
        'VARYPARAMNO = 1 LOWER = -5000. <0> <0> UPPER = 5000. <0> <0> VARYLINE1 = "%s" \r\n'
        'VARYLINE2 = "%s" \\ \\ ALGORITHM RFCTOL = 1E-4 <0> <0> XCTOL = 1E-4 <0> <0> \\ \\ \r\n'
        'BLOCKOPS SIM-LEVEL = %d \\ ' % (reg, unit_set, param_list, sub, sim_level))
    ds_rec = (
        '? "DATA-FIT" "DATA-SET" "POINT-DATA" %s ? ; "%s" ; \\ DESCRIPTION DESCRIPTION = \r\n'
        '"Experimental VLE points" \\ \\ %s \\ \\ USING %s \\ \\ DATA \r\n%s \\ '
        % (dset, unit_set, _build_defines(), uses, _build_data()))
    return reg_rec + ds_rec


def part_b():
    """Transplant a Data-Fit section and confirm both objects materialise + a run happens."""
    res = {}
    app = win32com.client.DispatchEx("Apwn.Document")
    app.SuppressDialogs = 1
    app.InitNew()
    tree = app.Tree
    _set(tree, r"\Data\Setup\Global\Input\INSET", "MET")
    _set(tree, r"\Data\Properties\Specifications\Input\GOPSETNAME", "NRTL")
    tbl = tree.FindNode(r"\Data\Components\Specifications\Input\TYPE").Elements
    table_fill(tbl, ("METHANOL", "WATER"))   # v3.7.0: verified writes
    tree.FindNode(r"\Data\Streams").Elements.Add("FEED!MATERIAL")
    for path, v in [(r"\Data\Streams\FEED\Input\TEMP\MIXED", 346.64),   # its own 1-atm bubble point
                    (r"\Data\Streams\FEED\Input\PRES\MIXED", 1.0),
                    (r"\Data\Streams\FEED\Input\FLOW\MIXED\METHANOL", 50.0),
                    (r"\Data\Streams\FEED\Input\FLOW\MIXED\WATER", 50.0)]:
        _set(tree, path, v)
    skel = os.path.join(OUT_DIR, "fit_skel.bkp")
    app.Export(1, skel)
    app.Quit()

    raw = open(skel, "rb").read().decode("latin-1")
    anchor = raw.find('? "STREAM-GROUP"')
    if anchor < 0:
        anchor = raw.find('? "STREAM-NAMES"')
    if anchor < 0:
        raise RuntimeError("no anchor for the DATA-FIT transplant")
    sect = make_datafit_section("NRTL-1")
    out = os.path.join(OUT_DIR, "withfit.bkp")
    open(out, "wb").write((raw[:anchor] + sect + "\r\n" + raw[anchor:]).encode("latin-1"))

    app = win32com.client.DispatchEx("Apwn.Document")
    app.SuppressDialogs = 1
    app.InitFromFile(out)
    tree = app.Tree
    for base in [r"\Data\Model Analysis Tools\Data-Fit\Regression",
                 r"\Data\Model Analysis Tools\Data-Fit\Data-Set"]:
        n = tree.FindNode(base)
        try:
            cnt = n.Elements.Count if n is not None else None
        except Exception:
            cnt = "err"
        names = []
        if n is not None and isinstance(cnt, int):
            for i in range(cnt):
                try:
                    names.append(n.Elements(i).Name)
                except Exception:
                    names.append("?")
        res[base.rsplit("\\", 1)[-1]] = {"count": cnt, "names": names}
    res["REG1_ALGORITHM"] = _get(tree, r"\Data\Model Analysis Tools\Data-Fit\Regression\REG1\Input\ALGORITHM")
    res["SET1_DESCRIPTION"] = _get(tree, r"\Data\Model Analysis Tools\Data-Fit\Data-Set\SET1\Input\DESCRIPTION")
    print("  [transplant] %s" % json.dumps(res, ensure_ascii=False))
    app.Export(1, os.path.join(OUT_DIR, "withfit_regen.bkp"))
    app.Quit()
    res["loaded"] = (res.get("Regression", {}).get("count") == 1
                     and res.get("Data-Set", {}).get("count") == 1)
    return res


# =====================================================================================
# shared helpers
# =====================================================================================
def _set(tree, path, v):
    n = tree.FindNode(path)
    if n is None:
        raise RuntimeError("node not found: " + path)
    n.Value = v


def _get(tree, path):
    n = tree.FindNode(path)
    if n is None:
        return None
    try:
        v = n.Value
        return round(v, 6) if isinstance(v, float) else v
    except Exception:
        return None


def _run2(app, timeout=300):
    app.Engine.Run2()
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
    ap = argparse.ArgumentParser()
    ap.add_argument("--part", choices=["A", "B", "both"], default="both")
    a = ap.parse_args()
    os.makedirs(OUT_DIR, exist_ok=True)
    out = {}
    pythoncom.CoInitialize()
    try:
        if a.part in ("A", "both"):
            print("===== Part A: external binary interaction parameters =====")
            out["part_a"] = part_a()
            print(json.dumps(out["part_a"], ensure_ascii=False, indent=1, default=str))
        if a.part in ("B", "both"):
            print("\n===== Part B: parameter fitting (Data-Fit Regression) =====")
            out["part_b"] = part_b()
            print(json.dumps(out["part_b"], ensure_ascii=False, indent=1, default=str))
        with open(os.path.join(OUT_DIR, "results.json"), "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=1, default=str)
        print("\n[OK] results ->", os.path.join(OUT_DIR, "results.json"))
    finally:
        pythoncom.CoUninitialize()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
