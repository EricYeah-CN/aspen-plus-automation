# -*- coding: utf-8 -*-
"""Chapter 8 Case 3 (HYSYS -> Aspen Plus reproduction): gas-phase alkylation of propylene with benzene to cumene  [official version]

PPT specification
  Properties: Peng-Robinson
  Main reaction C6H6 + C3H6 -> C9H12  r1 = 2.8e7 exp(-104174/RT)[C6H6][C3H6]
  Side reaction C9H12 + C3H6 -> C12H18 r2 = 2.32e9 exp(-136742/RT)[C9H12][C3H6]
      Activation energy kJ/kmol, concentration kmol/m3, gas phase
  Propylene feed 110 kmol/h fixed (C3H6:C3H8 = 0.95:0.05), 25C, 2500 kPa
  Benzene initially 210 kmol/h, 25C, 2500 kPa; after recycle stabilizes reactor benzene feed = 210 kmol/h
  E100 outlet vapor fraction 1; E101 outlet 360C
  PFR isothermal 360C, tube length 8.0 m, tube diameter 8 cm, 345 tubes, wall thickness 4 mm
      catalyst particle diameter 2 mm, sphericity 1, particle density 2000 kg/m3, bed voidage 0.5
  V-100 -> 175 kPa; E102 -> 90C
  T100 15 stages/feed 7/overhead 170kPa/bottom 175kPa/partial condenser 50C/reflux ratio 0.4/bottom benzene mole fraction <5e-4
  P100 -> 2500 kPa
  V-101 -> 110 kPa
  T101 25 stages/feed 10/overhead 100kPa/bottom 120kPa/total condenser/top cumene>=0.999/bottom diisopropylbenzene>=0.995

Aspen implementation notes (solved in this case, verified)
  A) RPlug: TYPE required; CHK_NTUBE=YES enables the tube count; CAT-RHO can only be added by text editing
  B) Reaction set: course-native POWERLAW syntax + fold() wrapping; REACTIONS RXN-ID attached after PRODUCTS
  C) All block parameters must be written before the COM export, otherwise the bkp block sections are
     empty and the text surgery has no anchors
  D) **Partial condenser**: Aspen RadFrac's CONDENSER="PARTIAL-V" produces only a "vapor distillate (VD)",
     the liquid distillate (LD) is always 0 -- cross-verified with 8 specification variants + the native
     Cumene example:
       * BASIS_D is the vapor distillate rate, reflux = RR x BASIS_D, LD is always = 0
       * OPT_COND_SPC only accepts VFRAC/TEMP; COND_HEATOPT only accepts CONST-DUTY/CONST-TEMP
       * COND_TMED is the "cooling medium temperature", not a condensing-temperature spec; setting 50C has no binding effect
       * PARTIAL-VL is not a valid value
     Hence HYSYS's "partial condenser (vapor vent + liquid distillate)" is equivalently written in Aspen as:
       **RadFrac total condenser + Flash2 (same overhead pressure, 50C)**: Flash2 vapor = vent (OFFGAS),
       liquid = recycle benzene (BREC). This is equivalent to the PPT's "overhead condenser is a partial
       condenser, temperature 50C".
  E) **RadFrac pressure profile**: write only a single PRES1 pressure. The PPT gives overhead/bottom dual
     pressures, but verified that writing PRES2 always triggers BLKSTAT=2 and the results are identical to
     using PRES1 alone (PRES2 has no effect); OPT_PRES accepts DP-COL / DP-STAGE but does not improve
     PRES2 -> use PRES1 uniformly.
"""
import json
import math
import os
import re
import sys
import time

import win32com.client as win32

# Runtime artifacts go to `_paths.outputs_root()` -- a per-user directory OUTSIDE the
# skill, so running a template never dirties the installed skill. Override the root
# with $ASPEN_AUTOMATION_OUTDIR; nothing written there is committed.
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
from _paths import outputs_root               # noqa: E402
from common_aspen import table_fill   # noqa: E402  (v3.7.0 verified writes)
OUT = outputs_root()
os.makedirs(OUT, exist_ok=True)
BKP = os.path.join(OUT, "case11b_cumene.bkp")   # self-generated working file (Export -> edit -> InitFromFile)
RES = {"log": []}
K = lambda c: c + 273.15
ATM = lambda kpa: kpa / 101.325
COMPS = ("C3H6", "C3H8", "C6H6", "CUMENE", "DIPB")
R_GAS = 8.314462
T_RX = 633.15
PP_FEED = 110.0
PP_RATIO = 0.95
BZ_REACTOR_TARGET = 210.0
BZ_BOTTOM_TARGET = 5.0e-4
CU_TOP_TARGET = 0.999
DP_BOT_TARGET = 0.995


def log(m):
    print(m, flush=True)
    RES["log"].append(str(m))


def fold(s, width=68):
    toks = re.findall(r'"[^"]*"|\S+', s)
    lines, cur = [], ""
    for w in toks:
        cand = (cur + " " + w) if cur else w
        if len(cand) > width and cur:
            lines.append(cur); cur = w
        else:
            cur = cand
    if cur:
        lines.append(cur)
    return "\n".join(lines)


# ==================== Stage 1: COM skeleton + write all parameters ====================
app = win32.Dispatch("Apwn.Document")
app.SuppressDialogs = 1
app.InitNew()
tree = app.Tree


def sv(p, v):
    n = tree.FindNode(p)
    if n is None:
        raise RuntimeError("no node " + p)
    n.Value = v
    return n.Value


def trysv(p, v):
    n = tree.FindNode(p)
    if n is None:
        return False
    try:
        n.Value = v
        return True
    except Exception:
        return False


def conn(b, p_, s):
    tree.FindNode(r"\Data\Blocks\%s\Ports\%s" % (b, p_)).Elements.Add(s)


sv(r"\Data\Setup\Global\Input\INSET", "MET")
tb = tree.FindNode(r"\Data\Components\Specifications\Input\TYPE").Elements
# v3.7.0: was InsertRow + time.sleep(0.3) x2 per component (blind sleep);
# table_fill() polls the table for each write instead -- worst case == old timing.
table_fill(tb, COMPS)
for cid, nm in (("C3H6", "PROPYLENE"), ("C3H8", "PROPANE"), ("C6H6", "BENZENE"),
                ("CUMENE", "ISOPROPYLBENZENE"), ("DIPB", "P-DIISOPROPYLBENZENE")):
    sv(r"\Data\Components\Specifications\Input\DBNAME1\%s" % cid, nm)
sv(r"\Data\Properties\Specifications\Input\GOPSETNAME", "PENG-ROB")

streams = ["C3FEED", "BZFEED", "RECYCLE", "RPUMP", "MIXOUT", "E100OUT", "E101OUT",
           "RPOUT", "V100OUT", "E102OUT", "T100OVH", "OFFGAS", "BREC", "T100B",
           "V101OUT", "CUMENE", "DIPBP"]
for s in streams:
    tree.FindNode(r"\Data\Streams").Elements.Add(s + "!MATERIAL")
for n_, m_ in (("MX", "Mixer"), ("P100", "Pump"), ("E100", "Heater"),
               ("E101", "Heater"), ("RP", "RPlug"), ("V100", "Valve"),
               ("E102", "Heater"), ("T100", "RadFrac"), ("FL50", "Flash2"),
               ("V101", "Valve"), ("T101", "RadFrac")):
    tree.FindNode(r"\Data\Blocks").Elements.Add("%s!%s" % (n_, m_))
conn("MX", "F(IN)", "C3FEED"); conn("MX", "F(IN)", "BZFEED")
conn("MX", "F(IN)", "RPUMP"); conn("MX", "P(OUT)", "MIXOUT")
conn("P100", "F(IN)", "RECYCLE"); conn("P100", "P(OUT)", "RPUMP")
conn("E100", "F(IN)", "MIXOUT"); conn("E100", "P(OUT)", "E100OUT")
conn("E101", "F(IN)", "E100OUT"); conn("E101", "P(OUT)", "E101OUT")
conn("RP", "F(IN)", "E101OUT"); conn("RP", "P(OUT)", "RPOUT")
conn("V100", "F(IN)", "RPOUT"); conn("V100", "P(OUT)", "V100OUT")
conn("E102", "F(IN)", "V100OUT"); conn("E102", "P(OUT)", "E102OUT")
conn("T100", "F(IN)", "E102OUT")
conn("T100", "LD(OUT)", "T100OVH")
conn("T100", "B(OUT)", "T100B")
conn("FL50", "F(IN)", "T100OVH")
conn("FL50", "V(OUT)", "OFFGAS")
conn("FL50", "L(OUT)", "BREC")
conn("V101", "F(IN)", "T100B"); conn("V101", "P(OUT)", "V101OUT")
conn("T101", "F(IN)", "V101OUT")
conn("T101", "LD(OUT)", "CUMENE"); conn("T101", "B(OUT)", "DIPBP")
log("stage 1: skeleton 11 blocks / %d streams" % len(streams))


def apply_all(bz_fresh, rec, d100, d101, rr101):
    for name, comp, tc, pk in (
            ("C3FEED", {"C3H6": PP_FEED * PP_RATIO, "C3H8": PP_FEED * (1 - PP_RATIO)}, 25, 2500),
            ("BZFEED", {"C6H6": bz_fresh}, 25, 2500),
            ("RECYCLE", rec, 50, 175)):
        trysv(r"\Data\Streams\%s\Input\TEMP\MIXED" % name, K(tc))
        trysv(r"\Data\Streams\%s\Input\PRES\MIXED" % name, ATM(pk))
        for c in COMPS:
            trysv(r"\Data\Streams\%s\Input\FLOW\MIXED\%s" % (name, c), comp.get(c, 0.0))
    trysv(r"\Data\Blocks\P100\Input\OPT_SPEC", "PRES")
    trysv(r"\Data\Blocks\P100\Input\PRES", ATM(2500))
    trysv(r"\Data\Blocks\V100\Input\P_OUT", ATM(175))
    trysv(r"\Data\Blocks\V101\Input\P_OUT", ATM(110))
    trysv(r"\Data\Blocks\E100\Input\SPEC_OPT", "PV")
    trysv(r"\Data\Blocks\E100\Input\PRES", ATM(2500))
    trysv(r"\Data\Blocks\E100\Input\VFRAC", 1.0)
    trysv(r"\Data\Blocks\E101\Input\SPEC_OPT", "TP")
    trysv(r"\Data\Blocks\E101\Input\TEMP", T_RX)
    trysv(r"\Data\Blocks\E101\Input\PRES", ATM(2500))
    trysv(r"\Data\Blocks\E102\Input\SPEC_OPT", "TP")
    trysv(r"\Data\Blocks\E102\Input\TEMP", K(90))
    trysv(r"\Data\Blocks\E102\Input\PRES", ATM(175))
    # RPlug: TYPE is required; CHK_NTUBE enables the tube count
    trysv(r"\Data\Blocks\RP\Input\TYPE", "T-SPEC")
    trysv(r"\Data\Blocks\RP\Input\OPT_TSPEC", "CONST-TEMP")
    trysv(r"\Data\Blocks\RP\Input\REAC_TEMP", T_RX)
    trysv(r"\Data\Blocks\RP\Input\PRES", ATM(2500))
    trysv(r"\Data\Blocks\RP\Input\LENGTH", 8.0)
    trysv(r"\Data\Blocks\RP\Input\DIAM", 0.08)
    trysv(r"\Data\Blocks\RP\Input\NTUBE", 345)
    trysv(r"\Data\Blocks\RP\Input\CHK_NTUBE", "YES")
    trysv(r"\Data\Blocks\RP\Input\PDROP", 0.0)
    trysv(r"\Data\Blocks\RP\Input\NPHASE", 1)
    trysv(r"\Data\Blocks\RP\Input\PHASE", "V")
    trysv(r"\Data\Blocks\RP\Input\CAT_PRESENT", "YES")
    trysv(r"\Data\Blocks\RP\Input\BED_VOIDAGE", 0.5)
    trysv(r"\Data\Blocks\RP\Input\DIA_PART", 0.002)
    trysv(r"\Data\Blocks\RP\Input\SPHERICITY", 1.0)
    # T100: 15 stages / feed 7 / overhead 170kPa / total condenser + 50C flash drum (= partial condenser) / RR 0.4
    trysv(r"\Data\Blocks\T100\Input\NSTAGE", 15)
    trysv(r"\Data\Blocks\T100\Input\FEED_STAGE\E102OUT", 7)
    trysv(r"\Data\Blocks\T100\Input\CONDENSER", "TOTAL")
    trysv(r"\Data\Blocks\T100\Input\REBOILER", "KETTLE")
    # pressure profile: single PRES1 pressure only (verified: writing PRES2 triggers BLKSTAT=2 with unchanged results)
    trysv(r"\Data\Blocks\T100\Input\PRES1", ATM(170))
    trysv(r"\Data\Blocks\T100\Input\BASIS_RR", 0.4)
    trysv(r"\Data\Blocks\T100\Input\RR_BASIS", "MOLE")
    trysv(r"\Data\Blocks\T100\Input\BASIS_D", float(d100))
    trysv(r"\Data\Blocks\T100\Input\D_BASIS", "MOLE")
    # partial-condenser equivalent block: overhead pressure 170 kPa, 50C
    trysv(r"\Data\Blocks\FL50\Input\TEMP", K(50))
    trysv(r"\Data\Blocks\FL50\Input\PRES", ATM(170))
    # T101: 25 stages / feed 10 / overhead 100kPa / total condenser
    trysv(r"\Data\Blocks\T101\Input\NSTAGE", 25)
    trysv(r"\Data\Blocks\T101\Input\FEED_STAGE\V101OUT", 10)
    trysv(r"\Data\Blocks\T101\Input\CONDENSER", "TOTAL")
    trysv(r"\Data\Blocks\T101\Input\REBOILER", "KETTLE")
    # pressure profile: single PRES1 pressure only (verified: writing PRES2 triggers BLKSTAT=2 with unchanged results)
    trysv(r"\Data\Blocks\T101\Input\PRES1", ATM(100))
    trysv(r"\Data\Blocks\T101\Input\BASIS_RR", float(rr101))
    trysv(r"\Data\Blocks\T101\Input\RR_BASIS", "MOLE")
    trysv(r"\Data\Blocks\T101\Input\BASIS_D", float(d101))
    trysv(r"\Data\Blocks\T101\Input\D_BASIS", "MOLE")


apply_all(210.0, {"C6H6": 130.0, "C3H6": 2.0, "C3H8": 2.0, "CUMENE": 1.0, "DIPB": 0.1},
          180.0, 70.0, 15.0)
app.Export(1, BKP)
app.Quit()
log("stage 1b: all parameters written and bkp exported")

# ==================== Stage 2: bkp text surgery (reaction set + CAT-RHO + attach) ====================
txt = open(BKP, encoding="gbk", errors="replace").read()
i = txt.find("? BLOCK RPLUG RP ?")
RES["rplug_pre"] = txt[i:i + 320]
print("RPLUG pre-surgery section:", repr(RES["rplug_pre"][:280]))

reac = fold(
    '? REACTIONS POWERLAW "R-1" ? ; "MET_MOLE" ; \\ '
    "REAC-DATA R-D-REACNO = 1 PHASE = V R-D-CBASIS = MOLARITY "
    "PRE-EXP = 28000000. <0> <0> ACT-ENERGY = 104174. <39> <10> \\ \\ "
    "REAC-DATA R-D-REACNO = 2 PHASE = V R-D-CBASIS = MOLARITY "
    "PRE-EXP = 2320000000. <0> <0> ACT-ENERGY = 136742. <39> <10> \\ \\ "
    "STOIC REACNO = 1 STOIC-CID = C6H6 STOIC-SUBS = MIXED COEF = -1. <0> <0> "
    "EXPONENT = 1. <0> <0> /  REACNO = 1 STOIC-CID = C3H6 STOIC-SUBS = MIXED "
    "COEF = -1. <0> <0> EXPONENT = 1. <0> <0> /  REACNO = 2 STOIC-CID = CUMENE "
    "STOIC-SUBS = MIXED COEF = -1. <0> <0> EXPONENT = 1. <0> <0> /  REACNO = 2 "
    "STOIC-CID = C3H6 STOIC-SUBS = MIXED COEF = -1. <0> <0> EXPONENT = 1. <0> <0> \\ \\ "
    "STOIC1 REACNO1 = 1 STOIC-CID1 = CUMENE STOIC-SUBS1 = MIXED COEF1 = 1. <0> <0> /  "
    "REACNO1 = 2 STOIC-CID1 = DIPB STOIC-SUBS1 = MIXED COEF1 = 1. <0> <0> \\ \\ "
    "FORCONTROL FCVAR1 = C3H6 \\ ") + "\n"
m = re.search(r"\? BLOCK RPLUG RP \?", txt)
if not m:
    raise SystemExit("RPLUG section not found")
txt = txt[:m.start()] + reac + txt[m.start():]
m3 = re.search(r"(\? BLOCK RPLUG RP \?.*?CAT-PRESENT\s*=\s*YES)", txt, re.S)
if m3:
    txt = txt[:m3.end()] + " CAT-RHO = 2000. <3> <1>" + txt[m3.end():]
    log("CAT-RHO text insert OK")
else:
    raise SystemExit("CAT-PRESENT anchor not found")
m2 = re.search(r"(\? BLOCK RPLUG RP \?.*?PRODUCTS\s+SID\s*=\s*\n?\s*RPOUT)", txt, re.S)
if not m2:
    m2 = re.search(r"(\? BLOCK RPLUG RP \?.*?PRODUCTS[^\n]*)", txt, re.S)
if not m2:
    raise SystemExit("RPlug PRODUCTS anchor not found")
txt = txt[:m2.end()] + ' \\ \\ REACTIONS RXN-ID = ( "R-1" )' + txt[m2.end():]
if re.search(r"\\\?", txt):
    log("!! found \\? concatenation")
open(BKP, "w", encoding="gbk", errors="replace").write(txt)
log("stage 2: POWERLAW reaction set + CAT-RHO + reaction-set attach done")

# ==================== Stage 3: reopen + iterate ====================
app = win32.Dispatch("Apwn.Document")
app.SuppressDialogs = 1
app.InitFromFile(BKP)
tree = app.Tree


def gv(p):
    try:
        n = tree.FindNode(p)
        return None if n is None else n.Value
    except Exception:
        return None


RES["rxn_check"] = {
    "PRE_EXP": [gv(r"\Data\Reactions\Reactions\R-1\Input\PRE_EXP\1"),
                gv(r"\Data\Reactions\Reactions\R-1\Input\PRE_EXP\2")],
    "ACT_ENERGY": [gv(r"\Data\Reactions\Reactions\R-1\Input\ACT_ENERGY\1"),
                   gv(r"\Data\Reactions\Reactions\R-1\Input\ACT_ENERGY\2")],
    "CBASIS": gv(r"\Data\Reactions\Reactions\R-1\Input\R_D_CBASIS\1"),
    "RPlug_TYPE": gv(r"\Data\Blocks\RP\Input\TYPE"),
    "CHK_NTUBE": gv(r"\Data\Blocks\RP\Input\CHK_NTUBE"),
    "FL50_T": gv(r"\Data\Blocks\FL50\Input\TEMP"),
    "FL50_P": gv(r"\Data\Blocks\FL50\Input\PRES"),
    "T100_OPT_PRES": gv(r"\Data\Blocks\T100\Input\OPT_PRES"),
    "T100_PRES1": gv(r"\Data\Blocks\T100\Input\PRES1"),
    "T101_OPT_PRES": gv(r"\Data\Blocks\T101\Input\OPT_PRES"),
    "T101_PRES1": gv(r"\Data\Blocks\T101\Input\PRES1"),
}
log("stage 3 readback: " + json.dumps(RES["rxn_check"], ensure_ascii=False))


def run():
    app.Engine.Run2()
    t0 = time.time()
    while time.time() - t0 < 300:
        try:
            if not app.Engine.IsRunning:
                break
        except Exception:
            break
        time.sleep(1)
    time.sleep(1)


def mf(name, c):
    return gv(r"\Data\Streams\%s\Output\MOLEFLOW\MIXED\%s" % (name, c))


def yf(name, c):
    return gv(r"\Data\Streams\%s\Output\MOLEFRAC\MIXED\%s" % (name, c))


BLKS = ("MX", "P100", "E100", "E101", "RP", "V100", "E102", "T100", "FL50", "V101", "T101")
blk = lambda: {b: gv(r"\Data\Blocks\%s\Output\BLKSTAT" % b) for b in BLKS}

bz_fresh = 210.0
rec = {"C6H6": 130.0, "C3H6": 2.0, "C3H8": 2.0, "CUMENE": 1.0, "DIPB": 0.1}
d100, d101, rr101 = 180.0, 70.0, 15.0
iters = []
for it in range(0, 45):
    apply_all(bz_fresh, rec, d100, d101, rr101)
    run()
    st = blk()
    bz_rx = mf("E100OUT", "C6H6")
    bz_bot = yf("T100B", "C6H6")
    cu_y = yf("CUMENE", "CUMENE")
    dp_y = yf("DIPBP", "DIPB")
    br = {c: (mf("BREC", c) or 0.0) for c in COMPS}
    bz_in = mf("E102OUT", "C6H6") or 0.0
    c3_in = (mf("E102OUT", "C3H6") or 0.0) + (mf("E102OUT", "C3H8") or 0.0)
    cum_in = mf("V101OUT", "CUMENE") or 0.0
    delta = max(abs(br[c] - rec.get(c, 0.0)) for c in COMPS)
    o = {"it": it, "bz_fresh": round(bz_fresh, 3),
         "bz_rx": round(bz_rx, 3) if bz_rx else None,
         "d100": round(d100, 2), "d101": round(d101, 2), "rr101": round(rr101, 2),
         "bz_bottom": bz_bot, "cumene_top": cu_y, "dipb_bottom": dp_y,
         "recycle_kmolh": round(sum(br.values()), 3), "delta": round(delta, 4),
         "offgas_kg_h": gv(r"\Data\Streams\OFFGAS\Output\MASSFLMX\MIXED"),
         "cumene_kg_h": gv(r"\Data\Streams\CUMENE\Output\MASSFLMX\MIXED"),
         "dipb_kg_h": gv(r"\Data\Streams\DIPBP\Output\MASSFLMX\MIXED"),
         "T100_condT_C": (lambda x: round(x - 273.15, 2) if isinstance(x, float) else x)(
             gv(r"\Data\Blocks\T100\Output\TOP_TEMP")),
         "FL50_T_C": (lambda x: round(x - 273.15, 2) if isinstance(x, float) else x)(
             gv(r"\Data\Streams\OFFGAS\Output\TEMP_OUT\MIXED")),
         "X_C3H6": (lambda x: round(1 - x / (PP_FEED * PP_RATIO), 5)
                    if isinstance(x, float) else None)(mf("RPOUT", "C3H6")),
         "blkstat": st}
    iters.append(o)
    log("it%-2d freshBz=%.2f reactorBz=%.1f | T100_D=%.1f botBz=%.2e condT=%.1f | "
        "T101_D=%.1f RR=%.2f cumene=%.5f dipbBot=%.5f | recycle=%.1f delta=%.3f | X=%.4f | %s" % (
            it, bz_fresh, bz_rx or 0, d100, bz_bot or 0, o["T100_condT_C"] or 0,
            d101, rr101, cu_y or 0, dp_y or 0, sum(br.values()), delta,
            o["X_C3H6"] or 0, st))
    ok1 = bz_rx is not None and abs(bz_rx - BZ_REACTOR_TARGET) < 0.5
    ok2 = bz_bot is not None and 0.0 < bz_bot <= BZ_BOTTOM_TARGET
    ok3 = cu_y is not None and cu_y >= CU_TOP_TARGET
    ok4 = dp_y is not None and dp_y >= DP_BOT_TARGET
    ok5 = delta < 0.5
    ok6 = all(v == 0 for v in st.values())
    if it > 4 and ok1 and ok2 and ok3 and ok4 and ok5 and ok6:
        log(">>> all specifications met (it=%d)" % it)
        break
    rec = {c: 0.5 * rec.get(c, 0.0) + 0.5 * br[c] for c in COMPS}
    if bz_rx is not None:
        bz_fresh = max(1.0, bz_fresh + 0.6 * (BZ_REACTOR_TARGET - bz_rx))
    if bz_in > 0:
        d100 = min(320.0, max(30.0, bz_in + c3_in + 3.0))          # mass balance pins the overhead draw-off
    if cum_in > 0:
        d101 = min(200.0, max(5.0, 0.6 * d101 + 0.4 * cum_in))
    if cu_y is not None and cu_y > 1e-9:
        rr101 = min(60.0, max(0.5, rr101 * (0.9995 / cu_y) ** 0.35))

RES["iterations"] = iters
RES["final"] = iters[-1] if iters else None
STREAMS = ["C3FEED", "BZFEED", "RECYCLE", "RPUMP", "MIXOUT", "E100OUT", "E101OUT", "RPOUT",
           "V100OUT", "E102OUT", "T100OVH", "OFFGAS", "BREC", "T100B", "V101OUT", "CUMENE", "DIPBP"]
tbl = {}
for s in STREAMS:
    d = {"T_C": (lambda x: round(x - 273.15, 2) if isinstance(x, float) else x)(
        gv(r"\Data\Streams\%s\Output\TEMP_OUT\MIXED" % s)),
        "mass_kg_h": gv(r"\Data\Streams\%s\Output\MASSFLMX\MIXED" % s),
        "kmol_h": gv(r"\Data\Streams\%s\Output\MOLEFLMX\MIXED" % s)}
    for c in COMPS:
        d["n_" + c] = gv(r"\Data\Streams\%s\Output\MOLEFLOW\MIXED\%s" % (s, c))
        d["y_" + c] = gv(r"\Data\Streams\%s\Output\MOLEFRAC\MIXED\%s" % (s, c))
    tbl[s] = d
RES["streams"] = tbl
RES["reactor"] = {"RES_TIME_h": gv(r"\Data\Blocks\RP\Output\RES_TIME"),
                  "TMAX_C": (lambda x: round(x - 273.15, 2) if isinstance(x, float) else x)(
                      gv(r"\Data\Blocks\RP\Output\TMAX")),
                  "LENGTH_m": gv(r"\Data\Blocks\RP\Input\LENGTH"),
                  "DIAM_m": gv(r"\Data\Blocks\RP\Input\DIAM"),
                  "NTUBE": gv(r"\Data\Blocks\RP\Input\NTUBE")}
app.Export(1, os.path.join(OUT, "case11b_cumene_final.bkp"))
app.Export(4, os.path.join(OUT, "case11b_cumene_final.inp"))
app.Quit()
with open(os.path.join(OUT, "case11b_cumene.json"), "w", encoding="utf-8") as f:
    json.dump(RES, f, ensure_ascii=False, indent=1, default=str)
print("CASE3 DONE")
