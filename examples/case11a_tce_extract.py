# -*- coding: utf-8 -*-
"""Chapter 8 Case 1 full flowsheet (final): 1,1,2-trichloroethane extraction of water/acetone + acetone distillation + TCE recycle
PPT spec: acetone-water (acetone 40wt%, 2000kg/h, 25C, 100kPa) fed at top; TCE 3900kg/h (initial, 25C, 110kPa) fed at bottom;
          extractor 5 theoretical stages 100/110kPa; pump outlet 110kPa;
          distillation column 20 stages / feed 10 / top 100kPa / RR 0.7 / overhead acetone 99.9wt%; NRTL
Implementation: Extract -> 5-stage Mixer+Decanter countercurrent cascade; recycle = distillation bottoms pumped back to extractor bottom (Python manual tear iteration)
"""
import json
import os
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
RES = {"log": []}


def log(m):
    print(m, flush=True)
    RES["log"].append(str(m))


K = lambda c: c + 273.15
ATM = lambda kpa: kpa / 101.325
MW = {"ACETONE": 58.0804, "TCE": 133.4052, "WATER": 18.01528}
COMPS = ("ACETONE", "TCE", "WATER")
FEED_ACET_KMOLH = 800.0 / MW["ACETONE"]      # 13.774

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


def gv(p):
    try:
        return tree.FindNode(p).Value
    except Exception:
        return None


sv(r"\Data\Setup\Global\Input\INSET", "MET")
tbl = tree.FindNode(r"\Data\Components\Specifications\Input\TYPE").Elements
# v3.7.0: was InsertRow + time.sleep(0.3) x2 per component (blind sleep);
# table_fill() polls the table for each write instead -- worst case == old timing.
table_fill(tbl, COMPS)
sv(r"\Data\Components\Specifications\Input\DBNAME1\TCE", "1,1,2-TRICHLOROETHANE")
sv(r"\Data\Properties\Specifications\Input\GOPSETNAME", "NRTL")

streams = ["FEED", "SOLV", "SOLVP", "S4", "S5", "ACETONE", "RECY"]
streams += ["MX%d" % i for i in range(1, 6)]
streams += ["W%d" % i for i in range(1, 5)]
streams += ["O%d" % i for i in range(2, 6)]
for s in streams:
    tree.FindNode(r"\Data\Streams").Elements.Add(s + "!MATERIAL")
for i in range(1, 6):
    tree.FindNode(r"\Data\Blocks").Elements.Add("M%d!Mixer" % i)
    tree.FindNode(r"\Data\Blocks").Elements.Add("D%d!Decanter" % i)
tree.FindNode(r"\Data\Blocks").Elements.Add("P1!Pump")
tree.FindNode(r"\Data\Blocks").Elements.Add("T101!RadFrac")


def conn(block, port, stream):
    tree.FindNode(r"\Data\Blocks\%s\Ports\%s" % (block, port)).Elements.Add(stream)


conn("M1", "F(IN)", "FEED"); conn("M1", "F(IN)", "O2"); conn("M1", "P(OUT)", "MX1")
conn("M2", "F(IN)", "W1");   conn("M2", "F(IN)", "O3"); conn("M2", "P(OUT)", "MX2")
conn("M3", "F(IN)", "W2");   conn("M3", "F(IN)", "O4"); conn("M3", "P(OUT)", "MX3")
conn("M4", "F(IN)", "W3");   conn("M4", "F(IN)", "O5"); conn("M4", "P(OUT)", "MX4")
conn("M5", "F(IN)", "W4");   conn("M5", "F(IN)", "SOLVP"); conn("M5", "P(OUT)", "MX5")
conn("D1", "F(IN)", "MX1"); conn("D1", "L1(OUT)", "W1"); conn("D1", "L2(OUT)", "S4")
conn("D2", "F(IN)", "MX2"); conn("D2", "L1(OUT)", "W2"); conn("D2", "L2(OUT)", "O2")
conn("D3", "F(IN)", "MX3"); conn("D3", "L1(OUT)", "W3"); conn("D3", "L2(OUT)", "O3")
conn("D4", "F(IN)", "MX4"); conn("D4", "L1(OUT)", "W4"); conn("D4", "L2(OUT)", "O4")
conn("D5", "F(IN)", "MX5"); conn("D5", "L1(OUT)", "S5"); conn("D5", "L2(OUT)", "O5")
conn("P1", "F(IN)", "SOLV"); conn("P1", "P(OUT)", "SOLVP")
conn("T101", "F(IN)", "S4"); conn("T101", "LD(OUT)", "ACETONE")
conn("T101", "B(OUT)", "RECY")

sv(r"\Data\Streams\FEED\Input\TEMP\MIXED", K(25))
sv(r"\Data\Streams\FEED\Input\PRES\MIXED", ATM(100))
sv(r"\Data\Streams\FEED\Input\FLOW\MIXED\ACETONE", 800.0 / MW["ACETONE"])
sv(r"\Data\Streams\FEED\Input\FLOW\MIXED\WATER", 1200.0 / MW["WATER"])

for i in range(1, 6):
    p = ATM(100 + 10.0 * (i - 1) / 4.0)
    sv(r"\Data\Blocks\M%d\Input\PRES" % i, p)
    sv(r"\Data\Blocks\D%d\Input\TEMP" % i, K(25))
    sv(r"\Data\Blocks\D%d\Input\PRES" % i, p)

sv(r"\Data\Blocks\P1\Input\OPT_SPEC", "PRES")
sv(r"\Data\Blocks\P1\Input\PRES", ATM(110))

b = r"\Data\Blocks\T101\Input"
sv(b + r"\NSTAGE", 20)
sv(b + r"\FEED_STAGE\S4", 10)
sv(b + r"\CONDENSER", "TOTAL")
sv(b + r"\PRES1", ATM(100))
# DP_STAGE nonzero -> BLKSTAT=2 (measured), so use a uniform top-pressure profile; the 110kPa bottom is handled by the pump
sv(b + r"\BASIS_RR", 0.7)
sv(b + r"\RR_BASIS", "MOLE")
sv(b + r"\BASIS_D", FEED_ACET_KMOLH)
sv(b + r"\D_BASIS", "MOLE")
log("flowsheet built: 5 Mixer + 5 Decanter + Pump + RadFrac (STAGE=20, RR=0.7)")


def set_stream(name, temp_c, pres_kpa, mass):
    sv(r"\Data\Streams\%s\Input\TEMP\MIXED" % name, K(temp_c))
    sv(r"\Data\Streams\%s\Input\PRES\MIXED" % name, ATM(pres_kpa))
    for c in COMPS:
        sv(r"\Data\Streams\%s\Input\FLOW\MIXED\%s" % (name, c), mass.get(c, 0.0) / MW[c])


def run():
    app.Engine.Run2()
    t0 = time.time()
    while True:
        try:
            if not app.Engine.IsRunning:
                break
        except Exception:
            break
        if time.time() - t0 > 300:
            log("!! timeout")
            break
        time.sleep(2)
    time.sleep(2)


def smass(name):
    """Component mass flow (kg/h) from total mass flow x mass fraction"""
    tot = gv(r"\Data\Streams\%s\Output\MASSFLMX\MIXED" % name)
    if not isinstance(tot, float):
        return {c: 0.0 for c in COMPS}, 0.0
    d = {}
    for c in COMPS:
        w = gv(r"\Data\Streams\%s\Output\MASSFRAC\MIXED\%s" % (name, c))
        d[c] = (w or 0.0) * tot
    return d, tot


def blkstats():
    st = {"T101": gv(r"\Data\Blocks\T101\Output\BLKSTAT"),
          "P1": gv(r"\Data\Blocks\P1\Output\BLKSTAT")}
    for i in range(1, 6):
        st["D%d" % i] = gv(r"\Data\Blocks\D%d\Output\BLKSTAT" % i)
    return st


# ================= Manual tear iteration (recycle solvent = distillation bottoms + TCE makeup) =================
iters = []
solv_mass = {"TCE": 3900.0}
for it in range(0, 12):
    set_stream("SOLV", 25, 100, solv_mass)
    run()
    s4, s4t = smass("S4")
    s5, s5t = smass("S5")
    pr, prt = smass("ACETONE")
    rc, rct = smass("RECY")
    st = blkstats()
    rec = {
        "iter": it,
        "solvent_in_kg_h": round(sum(solv_mass.values()), 3),
        "blkstat": st,
        "S4_extract_kg_h": round(s4t, 3),
        "S5_raffinate_kg_h": round(s5t, 3),
        "product_kg_h": round(prt, 3),
        "product_acetone_wt": round(pr["ACETONE"] / prt, 6) if prt else None,
        "product_acetone_kg_h": round(pr["ACETONE"], 3),
        "recycle_kg_h": round(rct, 3),
        "recycle_wt": {c: round(rc[c] / rct, 5) for c in COMPS} if rct else None,
        "acetone_recovery": round(pr["ACETONE"] / 800.0, 5),
        "T101_cond_kW": (lambda v: round(v * 4.1868 / 1000, 2)
                         if isinstance(v, float) else v)(
            gv(r"\Data\Blocks\T101\Output\COND_DUTY")),
        "T101_reb_kW": (lambda v: round(v * 4.1868 / 1000, 2)
                        if isinstance(v, float) else v)(
            gv(r"\Data\Blocks\T101\Output\REB_DUTY")),
    }
    if it > 0:
        rec["max_rel_change_vs_prev"] = round(
            max(abs(rc.get(c, 0) - solv_mass.get(c, 0)) for c in COMPS)
            / max(sum(solv_mass.values()), 1e-9), 6)
    iters.append(rec)
    log("iter%d: SOLV=%.1f kg/h -> S4=%.1f S5=%.1f product=%.1f kg/h (acetone %.4f wt%%) "
        "recovery=%.4f recycle=%.1f kg/h %s" % (
            it, sum(solv_mass.values()), s4t, s5t, prt,
            rec["product_acetone_wt"] or 0, rec["acetone_recovery"], rct, st))
    if rct < 1e-6:
        break
    # Steady-state closure: TCE makeup = TCE lost in product + raffinate
    makeup = pr["TCE"] + s5["TCE"]
    solv_mass = {c: rc[c] for c in COMPS}
    solv_mass["TCE"] += makeup
    RES["makeup_last_kg_h"] = round(makeup, 3)
RES["iterations"] = iters

# ================= Reflux ratio sensitivity: can acetone purity reach 99.9 wt% =================
sens = []
for rr in (1.5, 3.0, 6.0, 12.0):
    sv(b + r"\BASIS_RR", rr)
    run()
    pr, prt = smass("ACETONE")
    rc, rct = smass("RECY")
    sens.append({"RR": rr, "blkstat": gv(r"\Data\Blocks\T101\Output\BLKSTAT"),
                 "product_kg_h": round(prt, 3) if prt else None,
                 "acetone_wt": round(pr["ACETONE"] / prt, 6) if prt else None,
                 "acetone_kg_h": round(pr["ACETONE"], 3),
                 "water_wt": round(pr["WATER"] / prt, 6) if prt else None,
                 "TCE_wt": round(pr["TCE"] / prt, 6) if prt else None,
                 "cond_kW": (lambda v: round(v * 4.1868 / 1000, 2)
                             if isinstance(v, float) else v)(
                     gv(r"\Data\Blocks\T101\Output\COND_DUTY"))})
    log("RR=%.1f -> product %.1f kg/h acetone %.4f wt%% (water %.4f TCE %.4f)" % (
        rr, prt, sens[-1]["acetone_wt"] or 0,
        sens[-1]["water_wt"] or 0, sens[-1]["TCE_wt"] or 0))
RES["RR_sensitivity"] = sens

# ================= Stage count sensitivity (RR=6, find stages needed for 99.9wt%) =================
sv(b + r"\BASIS_RR", 6.0)
nst = []
for n in (30, 40, 60, 80):
    sv(b + r"\NSTAGE", n)
    sv(b + r"\FEED_STAGE\S4", max(2, int(round(n * 0.5))))
    run()
    pr, prt = smass("ACETONE")
    nst.append({"NSTAGE": n, "blkstat": gv(r"\Data\Blocks\T101\Output\BLKSTAT"),
                "product_kg_h": round(prt, 3) if prt else None,
                "acetone_wt": round(pr["ACETONE"] / prt, 6) if prt else None,
                "water_wt": round(pr["WATER"] / prt, 6) if prt else None})
    log("NSTAGE=%d (RR=6) -> product %.1f kg/h acetone %.4f wt%% (water %.4f)" % (
        n, prt, nst[-1]["acetone_wt"] or 0, nst[-1]["water_wt"] or 0))
RES["NSTAGE_sensitivity"] = nst
sv(b + r"\NSTAGE", 20)
sv(b + r"\FEED_STAGE\S4", 10)
sv(b + r"\BASIS_RR", 0.7)

RES["T101_output"] = {k: gv(r"\Data\Blocks\T101\Output\%s" % k) for k in
                      ("MOLE_RR", "MOLE_D", "MASS_D", "COND_DUTY", "REB_DUTY",
                       "BOTTOM_TEMP", "DISTIL_TEMP", "BLKSTAT")}
RES["run_status"] = {k: gv(r"\Data\Results Summary\Run-Status\Output\%s" % k)
                     for k in ("CSSTAT", "PPSTAT", "ITSTAT", "RSTAT")}

app.Export(1, os.path.join(OUT, "case11a_full.bkp"))
app.Export(4, os.path.join(OUT, "case11a_full.inp"))
app.Quit()
with open(os.path.join(OUT, "case11a_full.json"), "w", encoding="utf-8") as f:
    json.dump(RES, f, ensure_ascii=False, indent=1, default=str)
print("CASE1 DONE", flush=True)
