# -*- coding: utf-8 -*-
"""Kinetic RPlug from-scratch reproduction example (verified: five components delta=0.0, hit on the first try)
=====================================================================
Route (recipes §28.7): COM skeleton (case10c_skel.bkp under outputs_root(), auto-rebuilt by _gen_case10_skel if missing,
UNIFAC + 5 components + S1/S2 + RPlug block) -> bkp text surgery: whole-sentence transplant of the LHHW reaction set
+ text-level fill-in of 5 block parameters not exposed by COM + hook after PRODUCTS -> token-level audit
-> single COM Run2 -> cross-check against native baseline (chloroform oxidation, UNIFAC, isothermal 100 C, 1 atm).

RPLUG-specific lessons (see recipes §28.7 for details):
1. The native LHHW sentence is the last top-level sentence (followed by the GRAPHICS_BACKUP graphics section) --
   extraction must stop at GRAPHICS_BACKUP; truncating on "\\ ? " would swallow the graphics section;
2. hook inserts `\\ \\ REACTIONS RXN-ID = ( "R-1" )` after `PRODUCTS SID = S2`
   (RCSTR inserts before, between PHASE=L and PRODUCTS -- opposite direction);
3. COM tree does not expose OPT-TSPEC/REAC-TEMP/BED-VOIDAGE/CAT-PRESENT/CAT-RHO
   -- written in at the text level; the anchor contains DIAM so it is unique (the feed sentence's PRES is untouched);
4. UNIFAC systems have zero PROP-DATA in the native .inp -- no property-parameter transplant needed;
5. Streams with no user input (S2, heat stream M0-1) are not written as stream sentences in the COM-exported bkp;
   they are auto-generated from the FLOWSHEET sentence on load, so no fill-in needed.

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
from common_aspen import run_and_wait, blkstat, stream_res, getval, dump_node, outputs_root

OUT_DIR = outputs_root()          # artifacts never land inside the skill (see _paths.py)
# Skeleton bkp is not committed to the repo; if missing it is rebuilt by the generator from embedded base64 (no functional impact)
from _gen_case10_skel import ensure_skel
ensure_skel("case10c_skel.bkp")
# NOTE (do not "translate"): NATIVE is a real on-disk Windows path whose folder/file names are
# Chinese (course material shipped that way). Changing these characters breaks the open() call.
NATIVE = (r"C:\Users\Eric Ye\Desktop\Aspen Plus课程提纲\第10章 反应器单元模拟"
          r"\3.12. 反应器：基于动力学的反应器Rplug.bkp")  # native reference, adjust as needed
SKEL = os.path.join(OUT_DIR, "case10c_skel.bkp")
R = {"baseline": {"H2O": 0.520125, "CHCL3": 0.520125, "HCL": 118.439626,
                  "O2": 0.260062, "CO2": 39.479875}}
P_RXN = r'\? REACTIONS\s+LHHW\s+"R-1"\s+\?'   # FLEX: fold-safe
P_BLKA = r'\? BLOCK\s+RPLUG\s+RPLUG\s+\?'
tok = lambda s: re.findall(r'"[^"]*"|\S+', s)


def _dump():
    with open(os.path.join(OUT_DIR, "case10c_rplug_result.json"), "w",
              encoding="utf-8") as f:
        json.dump(R, f, ensure_ascii=False, indent=1, default=str)


def fold(s, width=68):
    """Quote-atomized greedy line folding (v8 final): a quoted string is a complete token and never spans lines"""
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


def core(s):
    """Strip the trailing clause separator (backslash/whitespace) so token comparison is not affected by the ending form"""
    s = s.rstrip()
    while s.endswith("\\"):
        s = s[:-1].rstrip()
    return s


try:
    ntv = open(NATIVE, encoding="gbk", errors="replace").read()
    n_hits = len(re.findall(P_RXN, ntv))
    if n_hits != 1:
        raise RuntimeError("native LHHW header x%d" % n_hits)
    m = re.search(P_RXN, ntv)
    gb = ntv.find("GRAPHICS_BACKUP", m.start())
    if gb < 0:
        raise RuntimeError("native GRAPHICS_BACKUP not found")
    seg_reac = ntv[m.start():gb].rstrip() + " "
    ntv_toks = tok(core(seg_reac))
    R["extract"] = "OK(reac=%d chars, %d tokens)" % (len(seg_reac),
                                                     len(ntv_toks))

    skel_txt = open(SKEL, encoding="gbk", errors="replace").read()
    if "MET_MOLE" not in skel_txt:
        raise RuntimeError("skel is not MET_MOLE")

    # ---- Surgery 1: block parameter fill-in (5 nodes not exposed by COM; anchor contains DIAM=0.038 so it is unique) ----
    P_PAR = r"(DIAM = 0\.038 <17> <3> PRES\s*=\s*1\. <20> <3>)"
    n_par = len(re.findall(P_PAR, skel_txt))
    if n_par != 1:
        raise RuntimeError("param anchor x%d" % n_par)
    add_par = ('OPT-TSPEC = "CONST-TEMP" CAT-PRESENT = YES '
               "BED-VOIDAGE = 0.5 <0> <0> CAT-RHO = 2000. <3> <1> "
               "REAC-TEMP = 100. <22> <4>")
    skel_txt = re.sub(P_PAR, lambda mm: mm.group(1) + "\n" + fold(add_par),
                      skel_txt, count=1)
    R["param_add"] = "OK"

    # ---- Surgery 2: hook the reaction set after PRODUCTS (same position as native) ----
    A_HOOK = 'PRODUCTS SID = S2 \\ ? "EO-CONV-OPTI"'
    if skel_txt.count(A_HOOK) != 1:
        raise RuntimeError("hook anchor x%d" % skel_txt.count(A_HOOK))
    skel_txt = skel_txt.replace(
        A_HOOK,
        'PRODUCTS SID = S2 \\ \\ REACTIONS RXN-ID = ( "R-1" ) \\ '
        '? "EO-CONV-OPTI"', 1)
    R["hook_insert"] = "OK"

    # ---- Surgery 3: transplant the whole LHHW sentence before the block sentence (no closing token) ----
    if len(re.findall(P_BLKA, skel_txt)) != 1:
        raise RuntimeError("block anchor x%d" %
                           len(re.findall(P_BLKA, skel_txt)))
    skel_txt = re.sub(P_BLKA, lambda mm: fold(seg_reac) + "\n\\ \n" +
                      mm.group(0), skel_txt, count=1)
    R["reac_insert"] = "OK"

    # ---- Surgery 4: purebank PURE37 -> PURE35 (align with native; same as case10b precedent) ----
    if skel_txt.count("purebank APV110 PURE37") == 1:
        skel_txt = skel_txt.replace("purebank APV110 PURE37",
                                    "purebank APV110 PURE35", 1)
        R["purebank_fix"] = "OK"
    else:
        R["purebank_fix"] = "SKIP"
    _dump()
except Exception as e:
    R["prep"] = "ERR:" + str(e)[:200]
    print("PREP-ERR:", R["prep"])
    _dump()
    sys.exit(1)

surg_bkp = os.path.join(OUT_DIR, "case10c_surg.bkp")
with open(surg_bkp, "w", encoding="gbk", errors="replace") as f:
    f.write(skel_txt)

# ---- Audit: token level (LHHW segment) + key-string counts ----
surg_txt = open(surg_bkp, encoding="gbk", errors="replace").read()
m1 = re.search(P_RXN, surg_txt)
m2 = re.search(P_BLKA, surg_txt)
if not m1 or not m2 or m2.start() <= m1.start():
    R["audit_toks"] = "FAIL(seg bounds m1=%s m2=%s)" % (bool(m1), bool(m2))
else:
    surg_toks = tok(core(surg_txt[m1.start():m2.start()]))
    R["audit_toks"] = ("OK(%d tokens)" % len(surg_toks)
                       if surg_toks == ntv_toks else
                       "FAIL(%d vs %d)" % (len(surg_toks), len(ntv_toks)))
R["audit_key"] = "OK"
for key in ['OPT-TSPEC = "CONST-TEMP"', "CAT-PRESENT = YES",
            "BED-VOIDAGE = 0.5 <0> <0>", "CAT-RHO = 2000. <3> <1>",
            "REAC-TEMP = 100. <22> <4>", 'REACTIONS RXN-ID = ( "R-1" )']:
    c = surg_txt.count(key)
    if c != 1:
        R["audit_key"] = "FAIL x%d: %s" % (c, key)
        break
if R["audit_toks"].startswith("FAIL") or R["audit_key"].startswith("FAIL"):
    print("AUDIT-FAIL:", R["audit_toks"], "|", R["audit_key"])
    _dump()
    sys.exit(1)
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
    R["blkstat"] = blkstat(t, "RPLUG")
    out = stream_res(t, "S2", ["CHCL3", "H2O", "HCL", "O2", "CO2"])
    R["S2"] = out
    got = {c: out.get("f_" + c) for c in R["baseline"]}
    R["check"] = {c: (round(got[c] - R["baseline"][c], 4)
                      if isinstance(got.get(c), (int, float)) else None)
                  for c in got}
    inp = os.path.join(OUT_DIR, "case10c_surg.inp")
    app.Export(4, inp)
    R["final_inp"] = inp
    out_bkp = os.path.join(OUT_DIR, "case10c_rplug.bkp")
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
print("case10c done: run=%s stat=%s check=%s" % (
    R.get("run"), R.get("blkstat"), R.get("check")))
