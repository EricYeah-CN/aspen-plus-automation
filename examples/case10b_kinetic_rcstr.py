# -*- coding: utf-8 -*-
"""Kinetic RCSTR from-scratch reproduction example (verified: four components delta=0.0, QNET exactly matches native)
=====================================================================
Route (recipes §28.7): COM skeleton (case10b_skel.bkp under outputs_root(), auto-rebuilt by _gen_case10_skel if missing)
-> bkp text surgery: NRTL-1 replacement-style transplant (component record fix) + POWERLAW reaction set transplant
+ in-block hooking + volume unit fix -> quote-atomized fold + reference-count audit -> single COM Run2
-> cross-check against native baseline (ethyl acetate esterification, NRTL, 1 m3, 100 C, 1 atm).

Four pitfalls (see recipes §28.7 for details):
1. A same-named parameter set must be replaced, not appended (no closing token added; the original "\\ ? " right after the replacement point happens to terminate it);
2. Component record ambiguity: C4H8O2 is resolved by the databank as 2-BUTENE-1,4-DIOL instead of
   ETHYL-ACETATE -- do whole-sentence surgery on the component line, leave CID untouched (reaction-set CID references are unaffected);
3. fold quote atomization: `"APV110 VLE-HOC"` gets split -> reference breaks -> must be tokenized-folded with
   re.findall(r'"[^"]*"|\\S+'), then reference-count / token audit after transplant;
4. MET/MET_MOLE default volume = litre (not m3)! VOL=1 is 1 litre -- residence time off by a thousandfold.

Dependencies: examples/common_aspen.py; adjust the native reference bkp path as needed.
"""
import json
import os
import re
import sys
import time

import win32com.client
import win32com.client.dynamic

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
from common_aspen import run_and_wait, blkstat, stream_res, getval, setval, outputs_root

OUT_DIR = outputs_root()          # artifacts never land inside the skill (see _paths.py)
# Skeleton bkp is not committed to the repo; if missing it is rebuilt by the generator from embedded base64 (no functional impact)
from _gen_case10_skel import ensure_skel
ensure_skel("case10b_skel.bkp")
# NOTE (do not "translate"): NATIVE is a real on-disk Windows path whose folder/file names are
# Chinese (course material shipped that way). Changing these characters breaks the open() call.
NATIVE = (r"C:\Users\Eric Ye\Desktop\Aspen Plus课程提纲\第10章 反应器单元模拟"
          r"\3.11. 反应器：基于动力学的反应器RCSTR.bkp")  # native reference, adjust as needed
SKEL = os.path.join(OUT_DIR, "case10b_skel.bkp")
R = {"baseline": {"CH3COOH": 14.838892, "C2H5OH": 14.838892,
                  "C4H8O2": 15.161108, "H2O": 55.161108}}

FLEX = r'\? PROPERTIES\s+PARAMETERS\s+BINARY\s+"T-DEPENDENT"\s+"NRTL-1"'


def _dump():
    with open(os.path.join(OUT_DIR, "case10b_rcstr_result.json"), "w",
              encoding="utf-8") as f:
        json.dump(R, f, ensure_ascii=False, indent=1, default=str)


def fold(s, width=68):
    """Quote-atomized greedy line folding: a quoted string is a complete token and never spans lines.
    bkp string continuation rule = balanced quotes per line (native: "...TemplateN" \\n "ame>...")"""
    tokens = re.findall(r'"[^"]*"|\S+', s)
    lines, cur = [], ""
    for w in tokens:
        cand = (cur + " " + w) if cur else w
        if len(cand) > width and cur:
            lines.append(cur)
            cur = w
        else:
            cur = cand
    if cur:
        lines.append(cur)
    return "\n".join(lines)


def extract_seg(txt, start_pat):
    m = re.search(start_pat, txt)
    if not m:
        raise RuntimeError("seg not found: " + start_pat[:40])
    seg = txt[m.start():]
    k = seg.find("\\ ? ", 10)
    end = k if 0 < k < len(seg) else len(seg)
    return seg[:end].rstrip() + " "


try:
    ntv = open(NATIVE, encoding="gbk", errors="replace").read()
    seg_props = extract_seg(ntv, FLEX)
    seg_reac = extract_seg(ntv, r'\? REACTIONS POWERLAW "R-1" \?')
    R["extract"] = "OK(props=%d reac=%d)" % (len(seg_props), len(seg_reac))
    # Native-segment baseline reference counts (self-audit criterion)
    R["ntv_refs"] = [seg_props.count("APV110 VLE-HOC"),
                     seg_props.count("APV110 LLE-ASPEN")]

    skel_txt = open(SKEL, encoding="gbk", errors="replace").read()
    if "MET_MOLE" not in skel_txt:
        raise RuntimeError("skel is not MET_MOLE")

    # ---- Surgery A: component C4H8O2 -> ETHYL-ACETATE (C4H8O2-3), CID untouched ----
    P_COMP = (r'ANAME = C4H8O2 OUTNAME = C4H8O2\s+'
              r'DBNAME1 = "2-BUTENE-1,4-DIOL" ANAME1 = "C4H8O2"')
    if len(re.findall(P_COMP, skel_txt)) != 1:
        raise RuntimeError("comp anchor x%d"
                           % len(re.findall(P_COMP, skel_txt)))
    rep_comp = fold('ANAME = C4H8O2-3 OUTNAME = C4H8O2 '
                    'DBNAME1 = "ETHYL-ACETATE" ANAME1 = "C4H8O2-3"')
    skel_txt = re.sub(P_COMP, lambda m: rep_comp, skel_txt, count=1)
    R["comp_fix"] = "OK"

    # ---- Surgery A2: RCSTR volume 1 (litre) -> 1000 (litre) = 1 m3 ----
    # MET/MET_MOLE default volume = LIT (litre); native 1 m3 = 1000 litres
    P_VOL = r"VOL\s*=\s*1\. <27> <3>"
    n_vol = len(re.findall(P_VOL, skel_txt))
    if n_vol == 1:
        skel_txt = re.sub(P_VOL, lambda m: "VOL = 1000. <27> <3>",
                          skel_txt, count=1)
        R["vol_fix"] = "OK(1000L)"
    else:
        raise RuntimeError("vol anchor x%d" % n_vol)

    # ---- Surgery B: purebank footer PURE37 -> PURE35 (align with native) ----
    if skel_txt.count("purebank APV110 PURE37") == 1:
        skel_txt = skel_txt.replace("purebank APV110 PURE37",
                                    "purebank APV110 PURE35", 1)
        R["purebank_fix"] = "OK"
    else:
        R["purebank_fix"] = "SKIP"

    # ---- Surgery C: full-segment replacement of NRTL-1 (same-named parameter set: replace, do not append; no closing token) ----
    old_seg = extract_seg(skel_txt, FLEX)
    if skel_txt.count(old_seg) != 1:
        raise RuntimeError("old NRTL-1 not unique")
    skel_txt = skel_txt.replace(old_seg, fold(seg_props) + " ", 1)
    R["props_replace"] = "OK"
    _dump()
except Exception as e:
    R["prep"] = "ERR:" + str(e)[:200]
    print("PREP-ERR:", R["prep"])
    _dump()
    sys.exit(1)

# ---- POWERLAW reaction set insertion + in-block hooking ----
try:
    ANCH = "? BLOCK RCSTR RCSTR ?"
    if len(re.findall(r"\? BLOCK RCSTR RCSTR \?", skel_txt)) != 1:
        raise RuntimeError("anchor count != 1")
    txt = skel_txt.replace(ANCH, fold(seg_reac) + "\n\\ \n" + ANCH, 1)
    R["reac_insert"] = "OK"
    # RCSTR: reaction set is hooked between PHASE=L and PRODUCTS (inserted before)
    P_HOOK = r"PHASE = L \\ \n\\ PRODUCTS"
    R_HOOK = ('PHASE = L \\ \n\\ REACTIONS RXN-ID = ( "R-1" ) \\ '
              '\n\\ PRODUCTS')
    if len(re.findall(P_HOOK, txt)) != 1:
        raise RuntimeError("hook anchor x%d" % len(re.findall(P_HOOK, txt)))
    txt = re.sub(P_HOOK, lambda m: R_HOOK, txt, count=1)
    R["hook_insert"] = "OK"
except Exception as e:
    R["surgery"] = "ERR:" + str(e)[:150]
    print("SURGERY-ERR:", R["surgery"])
    _dump()
    sys.exit(1)

surg_bkp = os.path.join(OUT_DIR, "case10b_surg.bkp")
with open(surg_bkp, "w", encoding="gbk", errors="replace") as f:
    f.write(txt)

# ---- Post-transplant self-audit: NRTL-1 reference counts must match the native segment ----
surg_txt = open(surg_bkp, encoding="gbk", errors="replace").read()
seg_s = extract_seg(surg_txt, FLEX)
R["surg_refs"] = [seg_s.count("APV110 VLE-HOC"),
                  seg_s.count("APV110 LLE-ASPEN")]
if R["surg_refs"] != R["ntv_refs"]:
    R["audit"] = "FAIL refs %s vs %s" % (R["surg_refs"], R["ntv_refs"])
    print("AUDIT-FAIL:", R["audit"])
    _dump()
    sys.exit(1)
R["audit"] = "OK"
_dump()

# ---- single COM session ----
app = win32com.client.dynamic.Dispatch(
    win32com.client.DispatchEx("Apwn.Document"))
app.SuppressDialogs = 1
try:
    app.InitFromFile(surg_bkp)
    t = app.Tree
    R["load_n_blocks"] = t.FindNode(r"\Data\Blocks").Elements.Count
    try:
        setval(t, r"\Data\Blocks\RCSTR\Input\FREE-WATER", "NO")
        R["freewater"] = "OK"
    except Exception as e:
        R["freewater"] = "SKIP:" + str(e)[:60]
    try:
        app.Reinit()
        R["reinit"] = "OK"
    except Exception as e:
        R["reinit"] = "ERR:" + str(e)[:80]
    _dump()
    try:
        run_and_wait(app)
        R["run"] = "OK"
    except Exception as e:
        R["run"] = "ERR:" + str(e)[:120]
    R["blkstat"] = blkstat(t, "RCSTR")
    R["QNET"] = getval(t, r"\Data\Blocks\RCSTR\Output\QNET")
    out = stream_res(t, "PRODUCT", ["CH3COOH", "C2H5OH", "C4H8O2", "H2O"])
    R["PRODUCT"] = out
    got = {c: out.get("f_" + c) for c in R["baseline"]}
    R["check"] = {c: (round(got[c] - R["baseline"][c], 4)
                      if isinstance(got.get(c), (int, float)) else None)
                  for c in got}
    inp = os.path.join(OUT_DIR, "case10b_surg.inp")
    app.Export(4, inp)
    R["final_inp"] = inp
    out_bkp = os.path.join(OUT_DIR, "case10b_rcstr.bkp")
    app.Export(1, out_bkp)
    R["final_bkp"] = out_bkp
except Exception as e:
    R["fatal"] = str(e)[:250]
finally:
    _dump()
    try:
        app.Quit()
    except Exception:
        pass
    time.sleep(5)
print("case10b done: run=%s stat=%s QNET=%s check=%s" % (
    R.get("run"), R.get("blkstat"), R.get("QNET"), R.get("check")))
