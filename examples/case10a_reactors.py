# -*- coding: utf-8 -*-
"""Chapter 10 reactor examples: four reactors (RStoic/RYield/REquil/RGibbs) line-fold surgery + run; verified S1 hits the PPT target (delta=0).
Original v8: line-fold surgery resolves the swallow bug (conclusive) + RE1 REQUIL surgery
v7 defect: RY1 yields / RS1 STOIC1 swallowed by the .inp parser
probe43 conclusion: root cause = a single inserted line too long (400+ chars); all entries survive once folded to <=68 columns
v8: RS1 4 STOIC + RY1 5 yields + RE1 4 STOIC + EXTENT all applied via line-fold surgery
    -> load-back read-back verification -> COM fallback for RE1 -> Run2 -> verdict -> export
Flow topology: F1->RS1->S1 | F1B->RY1->S2 | F2->RE1->S3/S3L | F3->RG1->S4 (four independent demo blocks)
Feeds: F1=F1B: CH4 20 + H2O 80 kmol/h @298.15K | F2: METHANOL 20 + H2O 20 @505.15K
RE1 reaction (same as native REquil reactor.bkp): METHANOL+H2O -> CO2+3H2"""
import json
import os
import re
import sys
import time

import win32com.client
import win32com.client.dynamic

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common_aspen import (setval, getval, run_and_wait, blkstat, stream_res,
                          dump_node, outputs_root, table_row)

OUT_DIR = outputs_root()          # artifacts never land inside the skill (see _paths.py)
# Skeleton bkp is not committed to the repo; if missing it is rebuilt by the generator from embedded base64 (no functional impact)
from _gen_case10_skel import ensure_skel
ensure_skel("case10_skel.bkp")
# Dependency: <outputs_root()>/case10_skel.bkp (COM skeleton: four blocks + ports + feeds + T/P); auto-rebuilt if missing
R = {"ppt_target": {"S1_S2_kmolh": {"CH4": 5.4, "H2O": 50.8, "CO2": 14.6,
                                    "H2": 58.4}}}


def _dump(name="case10_result_a.json"):
    with open(os.path.join(OUT_DIR, name), "w", encoding="utf-8") as f:
        json.dump(R, ensure_ascii=False, fp=f, indent=1, default=str)


def fold(s, width=68):
    """Greedy line folding; hard rule: a line's trailing token must not be a backslash (bkp lexer: trailing \\+\\n = escaped newline)"""
    words = [w for w in s.split(" ") if w]
    lines, cur = [], ""
    for w in words:
        cand = (cur + " " + w) if cur else w
        if len(cand) > width and cur and not cur.endswith("\\"):
            lines.append(cur)
            cur = w
        else:
            cur = cand
    if cur:
        lines.append(cur)
    for ln in lines:
        assert not ln.endswith("\\"), "fold bug: line ends with backslash"
    return "\n".join(lines)


# ================= Phase 1: line-fold surgery =================
skel_path = os.path.join(OUT_DIR, "case10_skel.bkp")
with open(skel_path, encoding="gbk", errors="replace") as f:
    txt = f.read()

# RS1 (RSTOIC): CH4+2H2O -> CO2+4H2, CONV(CH4)=0.73 (skel already has CONV/KEY placeholders)
P_RS = r"PRES = 1\. <20> <3>\s+\\\s*\\\s+CONVEX EXT-REACNO = 1"
R_RS = ("PRES = 1. <20> <3> \\ "
        "STOIC REACNO = 1 STOIC-CID = CH4 STOIC-SSID = MIXED COEF = -1. <0> <0> \\ "
        "STOIC REACNO = 1 STOIC-CID = H2O STOIC-SSID = MIXED COEF = -2. <0> <0> \\ "
        "STOIC1 REACNO1 = 1 STOIC-CID1 = CO2 STOIC-SSID1 = MIXED COEF1 = 1. <0> <0> \\ "
        "STOIC1 REACNO1 = 1 STOIC-CID1 = H2 STOIC-SSID1 = MIXED COEF1 = 4. <0> <0> \\ "
        "CONVEX EXT-REACNO = 1")

# RY1 (RYIELD): yield basis = total feed mass 1762.06 kg/h, yield sum = 1
P_RY = r"SPEC-OPT = TP\s+\\\s*\\\s+PRODUCTS SID = S2"
R_RY = ("SPEC-OPT = TP \\ "
        "MOLE-YIELD CID = CH4 SSID = MIXED MOLE-YIELD = 0.04916 <0> <0> BASIS = MASS / "
        "CID = H2O SSID = MIXED MOLE-YIELD = 0.51931 <0> <0> BASIS = MASS / "
        "CID = CO2 SSID = MIXED MOLE-YIELD = 0.36465 <0> <0> BASIS = MASS / "
        "CID = H2 SSID = MIXED MOLE-YIELD = 0.0668 <0> <0> BASIS = MASS / "
        "CID = CO SSID = MIXED MOLE-YIELD = 0.0 <0> <0> BASIS = MASS \\ "
        "PRODUCTS SID = S2")

# RE1 (REQUIL): METHANOL+H2O -> CO2+3H2, native format = one separate sentence per entry + "\ \" separator + EXTENT-SPEC terminator
P_RE = r"SPEC-OPT = TP\s*\\\s*\?\s*BLOCK\s+RGIBBS\s+RG1"
R_RE = ("SPEC-OPT = TP \\ "
        "STOIC REACNO = 1 STOIC-CID = METHANOL COEF = -1. <0> <0> \\ "
        "STOIC REACNO = 1 STOIC-CID = H2O COEF = -1. <0> <0> \\ "
        "STOIC1 REACNO1 = 1 STOIC-CID1 = H2 COEF1 = 3. <0> <0> \\ "
        "STOIC1 REACNO1 = 1 STOIC-CID1 = CO2 COEF1 = 1. <0> <0> \\ "
        "EXTENT-SPEC EXT-SPREACNO = 1 "
        "\\ ? BLOCK RGIBBS RG1")

surg_path = os.path.join(OUT_DIR, "case10_v8.bkp")
try:
    for pat, rep, tag in ((P_RS, R_RS, "RS1"), (P_RY, R_RY, "RY1"),
                          (P_RE, R_RE, "RE1")):
        n = len(re.findall(pat, txt))
        if n != 1:
            raise RuntimeError("anchor %s x%d" % (tag, n))
        txt = re.sub(pat, lambda m: fold(rep), txt, count=1)
    with open(surg_path, "w", encoding="gbk", errors="replace") as f:
        f.write(txt)
    R["phase1_surgery"] = "OK(folded)"
except Exception as e:
    R["phase1_surgery"] = "ERR:" + str(e)[:150]
    _dump()
    sys.exit(1)

# ================= Phase 2: load back + verify + fallback + run =================
app = win32com.client.dynamic.Dispatch(
    win32com.client.DispatchEx("Apwn.Document"))
app.SuppressDialogs = 1
try:
    app.InitFromFile(surg_path)
    t = app.Tree
    R["load_n_blocks"] = t.FindNode(r"\Data\Blocks").Elements.Count
    try:
        app.Reinit()
        R["reinit"] = "OK"
    except Exception as e:
        R["reinit"] = "ERR:" + str(e)[:80]

    # ---- read-back verification: whether the surgery content entered the COM tree ----
    R["rs_readback"] = {
        "CONV": getval(t, r"\Data\Blocks\RS1\Input\CONV\1"),
        "KEY_CID": getval(t, r"\Data\Blocks\RS1\Input\KEY_CID\1"),
        "COEF_CH4": getval(t, r"\Data\Blocks\RS1\Input\COEF\1\CH4"),
        "COEF_H2O": getval(t, r"\Data\Blocks\RS1\Input\COEF\1\H2O"),
        "COEF1_CO2": getval(t, r"\Data\Blocks\RS1\Input\COEF1\1\CO2"),
        "COEF1_H2": getval(t, r"\Data\Blocks\RS1\Input\COEF1\1\H2")}
    R["ry_readback"] = {
        "TEMP": getval(t, r"\Data\Blocks\RY1\Input\TEMP"),
        "PRES": getval(t, r"\Data\Blocks\RY1\Input\PRES"),
        "Y_CH4": getval(t, r"\Data\Blocks\RY1\Input\MOLE_YIELD\1\CH4"),
        "Y_H2O": getval(t, r"\Data\Blocks\RY1\Input\MOLE_YIELD\1\H2O"),
        "Y_CO2": getval(t, r"\Data\Blocks\RY1\Input\MOLE_YIELD\1\CO2"),
        "Y_H2": getval(t, r"\Data\Blocks\RY1\Input\MOLE_YIELD\1\H2"),
        "Y_CO": getval(t, r"\Data\Blocks\RY1\Input\MOLE_YIELD\1\CO")}
    _dump()

    # ---- RE1: surgery read-back; if missing, COM stepwise fallback (proven effective in v7) ----
    b = r"\Data\Blocks\RE1\Input"
    re1_rb = {"TEMP": getval(t, b + r"\TEMP"), "PRES": getval(t, b + r"\PRES"),
              "COEF_MEOH": getval(t, b + r"\COEF\1\METHANOL"),
              "COEF_H2O": getval(t, b + r"\COEF\1\H2O"),
              "COEF1_H2": getval(t, b + r"\COEF1\1\H2"),
              "COEF1_CO2": getval(t, b + r"\COEF1\1\CO2")}
    R["re1_readback_initial"] = re1_rb
    if not all(isinstance(v, (int, float)) and v
               for v in (re1_rb["COEF_MEOH"], re1_rb["COEF_H2O"],
                         re1_rb["COEF1_H2"], re1_rb["COEF1_CO2"])):
        R["re1_fallback"] = "COM stepwise fallback"
        try:
            setval(t, b + r"\NREAC", 1)
            setval(t, b + r"\TEMP", 505.15)
            setval(t, b + r"\PRES", 1.0)
            cn = t.FindNode(b + r"\COEF")
            if cn.Elements.Count == 0:
                table_row(cn.Elements, "1")   # v3.7.0: verified write
            c1 = t.FindNode(b + r"\COEF\1")
            for comp, coef in (("METHANOL", -1.0), ("H2O", -1.0)):
                if t.FindNode(b + r"\COEF\1" + "\\" + comp) is None:
                    table_row(c1.Elements, comp)   # v3.7.0: verified write
                setval(t, b + r"\COEF\1" + "\\" + comp, coef)
            cn1 = t.FindNode(b + r"\COEF1")
            if cn1.Elements.Count == 0:
                table_row(cn1.Elements, "1")   # v3.7.0: verified write
            c11 = t.FindNode(b + r"\COEF1\1")
            for comp, coef in (("CO2", 1.0), ("H2", 3.0)):
                if t.FindNode(b + r"\COEF1\1" + "\\" + comp) is None:
                    table_row(c11.Elements, comp)   # v3.7.0: verified write
                setval(t, b + r"\COEF1\1" + "\\" + comp, coef)
        except Exception as e:
            R["re1_fallback_err"] = str(e)[:150]
    R["re1_readback_final"] = {
        "COEF_MEOH": getval(t, b + r"\COEF\1\METHANOL"),
        "COEF_H2O": getval(t, b + r"\COEF\1\H2O"),
        "COEF1_H2": getval(t, b + r"\COEF1\1\H2"),
        "COEF1_CO2": getval(t, b + r"\COEF1\1\CO2")}
    _dump()

    # ---- RG1 T/P read-back (already in skel) ----
    R["rg1_readback"] = {
        "TEMP": getval(t, r"\Data\Blocks\RG1\Input\TEMP"),
        "PRES": getval(t, r"\Data\Blocks\RG1\Input\PRES")}

    # ---- run ----
    try:
        run_and_wait(app)
        R["run"] = "OK"
    except Exception as e:
        R["run"] = "ERR:" + str(e)[:120]
    _dump()

    # ---- verdict ----
    for blk in ("RS1", "RY1", "RE1", "RG1"):
        R["stat_" + blk] = blkstat(t, blk)
        R["duty_" + blk] = getval(t, r"\Data\Blocks\%s\Output\DUTY" % blk)
    R["S1"] = stream_res(t, "S1", ["CH4", "H2O", "CO2", "H2"])
    R["S2"] = stream_res(t, "S2", ["CH4", "H2O", "CO2", "H2"])
    R["S3"] = stream_res(t, "S3", ["METHANOL", "H2O", "CO2", "H2"])
    R["S3L"] = stream_res(t, "S3L", ["METHANOL", "H2O", "CO2", "H2"])
    R["S4"] = stream_res(t, "S4", ["CO", "H2O", "CO2", "H2"])
    for s in ("S1", "S2"):
        tgt = R["ppt_target"]["S1_S2_kmolh"]
        got = {c: R[s].get("f_" + c) for c in tgt}
        R["check_" + s] = {
            "got_kmolh": got, "target_kmolh": tgt,
            "delta": {c: (round(got[c] - tgt[c], 4)
                          if isinstance(got.get(c), (int, float)) else None)
                      for c in tgt}}
    R["run_status"] = dump_node(t, r"\Data\Results Summary\Run-Status", depth=2)

    out_bkp = os.path.join(OUT_DIR, "case10_reactors.bkp")
    app.Export(1, out_bkp)
    R["final_bkp"] = out_bkp
    out_inp = os.path.join(OUT_DIR, "case10_reactors.inp")
    app.Export(4, out_inp)
    R["final_inp"] = out_inp
except Exception as e:
    R["fatal"] = str(e)[:250]
finally:
    _dump()
    try:
        app.Quit()
    except Exception:
        pass
    time.sleep(5)
print("case10a v8 done: run=%s stat_RS1=%s S1=%s" % (
    R.get("run"), R.get("stat_RS1"),
    {c: R.get("S1", {}).get("f_" + c) for c in ("CH4", "H2O", "CO2", "H2")}))
