# -*- coding: utf-8 -*-
"""Chapter 8 Case 2 (HYSYS case -> Aspen Plus reproduction): gas-phase dehydration of methanol to dimethyl ether
PPT specification
  Feed: methanol 99wt% / water 1wt%, 10000 kg/h, 25C, 700 kPa
  Pump outlet 1400 kPa; E100 outlet 250C; reactor 360C, methanol conversion 80%
  E101 outlet vapor fraction 0 (total condensation, 1400 kPa)
  T100 (DME column): 24 stages / feed 13 / condenser 1030 kPa / reboiler 1050 kPa / RR 0.7
                 overhead DME mole purity 0.995
  T101 (methanol column): 28 stages / feed 15 / condenser 730 kPa / reboiler 760 kPa / RR 2
                 overhead methanol mass purity 0.99 (recycled to the reactor)
  Properties: UNIQ-RK
Key engineering decisions (verified rules)
  1) RStoic COEF/CONV cannot be written via COM -> bkp text surgery (order PARAM/STOIC/STOIC1/CONVEX/PRODUCTS)
  2) Aspen's own tear does not converge -> manual tearing in Python (RECYCLE fed independently, BREC is the product-side recycle stream)
  3) A design spec must not sample a "feed stream" (RECYCLE) -> that makes the engine not run at all; so outer-loop convergence is done in Python
"""
import json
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
BKP = os.path.join(OUT, "case10l_dme.bkp")   # self-generated working file (Export -> edit -> InitFromFile)
RES = {"log": []}
K = lambda c: c + 273.15
ATM = lambda kpa: kpa / 101.325
MW = {"MEOH": 32.042, "DME": 46.069, "H2O": 18.015}
COMPS = ("MEOH", "DME", "H2O")
Y_DME_T = 0.995          # target DME mole purity in DMEP
W_MEOH_T = 0.99          # target MEOH mass purity in BREC


def log(m):
    print(m, flush=True)
    RES["log"].append(str(m))


# ==================== Stage 1: COM skeleton (no design specs) ====================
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


def conn(block, portp, stream):
    tree.FindNode(r"\Data\Blocks\%s\Ports\%s" % (block, portp)).Elements.Add(stream)


sv(r"\Data\Setup\Global\Input\INSET", "MET")
tbl = tree.FindNode(r"\Data\Components\Specifications\Input\TYPE").Elements
# v3.7.0: was InsertRow + time.sleep(0.3) x2 per component (blind sleep);
# table_fill() polls the table for each write instead -- worst case == old timing.
table_fill(tbl, COMPS)
for cid, nm in (("MEOH", "METHANOL"), ("DME", "DIMETHYL-ETHER"), ("H2O", "WATER")):
    sv(r"\Data\Components\Specifications\Input\DBNAME1\%s" % cid, nm)
sv(r"\Data\Properties\Specifications\Input\GOPSETNAME", "UNIQ-RK")

streams = ["FEED", "RECYCLE", "MIXOUT", "P1OUT", "E100OUT", "RXOUT", "E101OUT",
           "DMEP", "T100B", "BREC", "WW"]
for s in streams:
    tree.FindNode(r"\Data\Streams").Elements.Add(s + "!MATERIAL")
for b_, m_ in (("MX", "Mixer"), ("P1", "Pump"), ("E100", "Heater"),
               ("RX", "RStoic"), ("E101", "Heater"), ("T100", "RadFrac"),
               ("T101", "RadFrac")):
    tree.FindNode(r"\Data\Blocks").Elements.Add("%s!%s" % (b_, m_))
conn("MX", "F(IN)", "FEED"); conn("MX", "F(IN)", "RECYCLE"); conn("MX", "P(OUT)", "MIXOUT")
conn("P1", "F(IN)", "MIXOUT"); conn("P1", "P(OUT)", "P1OUT")
conn("E100", "F(IN)", "P1OUT"); conn("E100", "P(OUT)", "E100OUT")
conn("RX", "F(IN)", "E100OUT"); conn("RX", "P(OUT)", "RXOUT")
conn("E101", "F(IN)", "RXOUT"); conn("E101", "P(OUT)", "E101OUT")
conn("T100", "F(IN)", "E101OUT"); conn("T100", "LD(OUT)", "DMEP")
conn("T100", "B(OUT)", "T100B")
conn("T101", "F(IN)", "T100B"); conn("T101", "LD(OUT)", "BREC"); conn("T101", "B(OUT)", "WW")

sv(r"\Data\Blocks\P1\Input\OPT_SPEC", "PRES")
sv(r"\Data\Blocks\P1\Input\PRES", ATM(1400))
sv(r"\Data\Blocks\E100\Input\SPEC_OPT", "TP")
sv(r"\Data\Blocks\E100\Input\TEMP", K(250))
sv(r"\Data\Blocks\E100\Input\PRES", ATM(1400))
sv(r"\Data\Blocks\E101\Input\SPEC_OPT", "PV")
sv(r"\Data\Blocks\E101\Input\PRES", ATM(1400))
sv(r"\Data\Blocks\E101\Input\VFRAC", 0.0)

rb = r"\Data\Blocks\RX\Input"
sv(rb + r"\TEMP", K(360))
sv(rb + r"\PRES", ATM(1400))
sv(rb + r"\NPHASE", 1)
sv(rb + r"\PHASE", "V")
els = tree.FindNode(rb + r"\CONV").Elements
els.SetLabel(0, 0, False, "1"); time.sleep(0.3)
sv(rb + r"\CONV\1", 0.8)

tb = r"\Data\Blocks\T100\Input"
sv(tb + r"\NSTAGE", 24)
sv(tb + r"\FEED_STAGE\E101OUT", 13)
sv(tb + r"\CONDENSER", "TOTAL")
sv(tb + r"\PRES1", ATM(1030))
sv(tb + r"\BASIS_RR", 0.7)
sv(tb + r"\RR_BASIS", "MOLE")
sv(tb + r"\BASIS_D", 124.0)
sv(tb + r"\D_BASIS", "MOLE")
sb = r"\Data\Blocks\T101\Input"
sv(sb + r"\NSTAGE", 28)
sv(sb + r"\FEED_STAGE\T100B", 15)
sv(sb + r"\CONDENSER", "TOTAL")
sv(sb + r"\PRES1", ATM(730))
sv(sb + r"\BASIS_RR", 2.0)
sv(sb + r"\RR_BASIS", "MOLE")
sv(sb + r"\BASIS_D", 62.0)
sv(sb + r"\D_BASIS", "MOLE")


def set_stream(name, comp_kg_h, temp_c=25, pres_kpa=700):
    sv(r"\Data\Streams\%s\Input\TEMP\MIXED" % name, K(temp_c))
    sv(r"\Data\Streams\%s\Input\PRES\MIXED" % name, ATM(pres_kpa))
    for c in COMPS:
        sv(r"\Data\Streams\%s\Input\FLOW\MIXED\%s" % (name, c),
           comp_kg_h.get(c, 0.0) / MW[c])


set_stream("FEED", {"MEOH": 9900.0, "H2O": 100.0}, 25, 700)
set_stream("RECYCLE", {"MEOH": 1980.0, "H2O": 20.0}, 25, 700)
app.Export(1, BKP)
app.Quit()
log("stage 1 done: skeleton MX+P1+E100+RX+E101+T100+T101 (no design specs)")

# ==================== Stage 2: RStoic text surgery ====================
txt = open(BKP, encoding="gbk", errors="replace").read()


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


rx_new = fold(
    '? BLOCK RSTOIC RX ? ; "MET_MOLE" ; \\ '
    "PARAM TEMP = 633.15 <22> <3> PRES = 13.816925734 <20> <3> "
    "NPHASE = 1 PHASE = V \\ \\ "
    "STOIC REACNO = 1 STOIC-CID = MEOH STOIC-SSID = MIXED COEF = -2. <0> <0> \\ \\ "
    "STOIC1 REACNO1 = 1 STOIC-CID1 = DME STOIC-SSID1 = MIXED COEF1 = 1. <0> <0> \\ \\ "
    "STOIC1 REACNO1 = 1 STOIC-CID1 = H2O STOIC-SSID1 = MIXED COEF1 = 1. <0> <0> \\ \\ "
    "CONVEX EXT-REACNO = 1 KEY-SSID = MIXED KEY-CID = MEOH CONV = 0.8 <0> <0> \\ \\ "
    "PRODUCTS SID = RXOUT \\ ")
txt2, n = re.subn(r"\? BLOCK RSTOIC RX \?.*?(?=\? BLOCK )",
                  lambda m: rx_new + "\n", txt, count=1, flags=re.S)
if n != 1:
    raise SystemExit("RStoic surgery failed n=%s" % n)
if re.search(r"\\\?", txt2):
    log("!! WARNING: \\? concatenation still present")
open(BKP, "w", encoding="gbk", errors="replace").write(txt2)
log("stage 2 done: RStoic text surgery (STOIC/STOIC1/CONVEX/PRODUCTS)")

# ==================== Stage 3: reopen + Python triple iteration ====================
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


RES["blocks"] = tree.FindNode(r"\Data\Blocks").Elements.Count
RES["coef_n"] = tree.FindNode(r"\Data\Blocks\RX\Input\COEF").Elements.Count
RES["conv_n"] = tree.FindNode(r"\Data\Blocks\RX\Input\CONV").Elements.Count
log("stage 3: reopened blocks=%d coef_n=%d conv_n=%d" % (RES["blocks"], RES["coef_n"], RES["conv_n"]))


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


def smass(name):
    tot = gv(r"\Data\Streams\%s\Output\MASSFLMX\MIXED" % name)
    if not isinstance(tot, float):
        return {c: 0.0 for c in COMPS}, 0.0
    return ({c: (gv(r"\Data\Streams\%s\Output\MASSFRAC\MIXED\%s" % (name, c)) or 0.0) * tot
             for c in COMPS}, tot)


def set_d(blk, v):
    tree.FindNode(r"\Data\Blocks\%s\Input\BASIS_D" % blk).Value = float(v)


set_stream("FEED", {"MEOH": 9900.0, "H2O": 100.0}, 25, 700)
rec = {"MEOH": 1980.0, "DME": 0.0, "H2O": 20.0}
d100, d101 = 124.0, 90.0
iters = []
for it in range(0, 30):
    set_stream("RECYCLE", rec, 25, 700)
    set_d("T100", d100); set_d("T101", d101)
    run()
    y_dme = gv(r"\Data\Streams\DMEP\Output\MOLEFRAC\MIXED\DME")
    brec_m, brec_t = smass("BREC")
    w_meoh = brec_m["MEOH"] / brec_t if brec_t else 0.0
    dp_m, dp_t = smass("DMEP")
    ww_m, ww_t = smass("WW")
    rx_in = gv(r"\Data\Streams\E100OUT\Output\MOLEFLOW\MIXED\MEOH") or 0.0
    rx_out = gv(r"\Data\Streams\RXOUT\Output\MOLEFLOW\MIXED\MEOH") or 0.0
    dme_rx = gv(r"\Data\Streams\RXOUT\Output\MOLEFLOW\MIXED\DME") or 0.0
    bl = {b: gv(r"\Data\Blocks\%s\Output\BLKSTAT" % b) for b in
          ("MX", "P1", "E100", "RX", "E101", "T100", "T101")}
    delta = max(abs(brec_m[c] - rec[c]) for c in COMPS)
    rec_new = {c: 0.5 * rec[c] + 0.5 * brec_m[c] for c in COMPS}
    iters.append({"iter": it, "d100": round(d100, 3), "d101": round(d101, 3),
                  "y_DME": y_dme, "w_MEOH_recycle": round(w_meoh, 6),
                  "recycle_kg_h": round(brec_t, 3), "delta_kg_h": round(delta, 4),
                  "DME_product_kg_h": round(dp_t, 3),
                  "WW_kg_h": round(ww_t, 3),
                  "RX_conversion": round(1 - rx_out / rx_in, 5) if rx_in else None,
                  "RX_DME_kmolh": round(dme_rx, 4), "blkstat": bl})
    log("it%-2d D100=%-8.3f D101=%-8.3f | DME purity=%.6f recycle MEOH purity=%.6f recycle=%.1fkg/h delta=%.3f | product=%.1f kg/h wastewater=%.1f kg/h conversion=%s %s" % (
        it, d100, d101, y_dme or 0, w_meoh, brec_t, delta, dp_t, ww_t,
        ("%.4f" % (1 - rx_out / rx_in)) if rx_in else "n/a", bl))
    # convergence criteria
    ok_y = y_dme is not None and abs(y_dme - Y_DME_T) < 5e-4
    ok_w = abs(w_meoh - W_MEOH_T) < 1e-3
    ok_r = delta < 1.0
    if it > 3 and ok_y and ok_w and ok_r:
        log(">>> triple convergence achieved (it=%d)" % it)
        break
    rec = rec_new
    d100 = min(200.0, max(50.0, d100 * (y_dme / Y_DME_T) ** 1.0 if y_dme else d100))
    d101 = min(200.0, max(10.0, d101 * (w_meoh / W_MEOH_T) ** 1.0 if w_meoh else d101))

RES["iterations"] = iters
RES["final"] = iters[-1]
RES["spec_check"] = {
    "DME_mol_purity_target": Y_DME_T, "DME_mol_purity_got": iters[-1]["y_DME"],
    "recycle_MEOH_wt_target": W_MEOH_T, "recycle_MEOH_wt_got": iters[-1]["w_MEOH_recycle"],
    "DME_product_kg_h": iters[-1]["DME_product_kg_h"],
    "wastewater_kg_h": iters[-1]["WW_kg_h"],
    "T100_D_kmolh": gv(r"\Data\Blocks\T100\Output\MOLE_D"),
    "T101_D_kmolh": gv(r"\Data\Blocks\T101\Output\MOLE_D"),
    "RX_conversion": iters[-1]["RX_conversion"],
    "fresh_MEOH_kmolh": 9900.0 / MW["MEOH"],
    "DME_theoretical_max_kmolh": 9900.0 / MW["MEOH"] / 2,
}
DMEP_M, DMEP_T = smass("DMEP")
RES["DME_product_composition_wt"] = {c: round(DMEP_M[c] / DMEP_T, 6) if DMEP_T else None for c in COMPS}

# ---- export the full stream table within the same session (reopening the bkp loses results, so read now) ----
STREAMS = ["FEED", "MIXOUT", "P1OUT", "E100OUT", "RXOUT", "E101OUT",
           "DMEP", "T100B", "BREC", "WW"]
tbl = {}
for s in STREAMS:
    d = {"T_C": gv(r"\Data\Streams\%s\Output\TEMP_OUT\MIXED" % s),
         "P_atm": gv(r"\Data\Streams\%s\Output\PRES_OUT\MIXED" % s),
         "mass_kg_h": gv(r"\Data\Streams\%s\Output\MASSFLMX\MIXED" % s),
         "mole_kmol_h": gv(r"\Data\Streams\%s\Output\MOLEFLMX\MIXED" % s),
         "VFRAC": gv(r"\Data\Streams\%s\Output\VFRAC_OUT\MIXED" % s)}
    for c in COMPS:
        d["w_" + c] = gv(r"\Data\Streams\%s\Output\MASSFRAC\MIXED\%s" % (s, c))
        d["y_" + c] = gv(r"\Data\Streams\%s\Output\MOLEFRAC\MIXED\%s" % (s, c))
        d["n_" + c] = gv(r"\Data\Streams\%s\Output\MOLEFLOW\MIXED\%s" % (s, c))
    tbl[s] = d
RES["streams"] = tbl
RES["block_energy"] = {
    "T100_moleD": gv(r"\Data\Blocks\T100\Output\MOLE_D"),
    "T100_QC": gv(r"\Data\Blocks\T100\Output\QCOND"),
    "T100_QR": gv(r"\Data\Blocks\T100\Output\QREB"),
    "T101_moleD": gv(r"\Data\Blocks\T101\Output\MOLE_D"),
    "T101_QC": gv(r"\Data\Blocks\T101\Output\QCOND"),
    "T101_QR": gv(r"\Data\Blocks\T101\Output\QREB"),
    "RX_QNET": gv(r"\Data\Blocks\RX\Output\QNET"),
    "P1_BRAKE": gv(r"\Data\Blocks\P1\Output\BRAKE_POWER"),
    "E100_Q": gv(r"\Data\Blocks\E100\Output\QNET"),
    "E101_Q": gv(r"\Data\Blocks\E101\Output\QNET"),
}
fd, pr, ww, br = tbl["FEED"], tbl["DMEP"], tbl["WW"], tbl["BREC"]
meoh_in = fd["n_MEOH"] or 0.0
dme_out = pr["n_DME"] or 0.0
RES["methanol_balance"] = {
    "fresh_MEOH_kmolh": round(meoh_in, 4),
    "DME_product_kmolh": round(dme_out, 4),
    "MEOH_consumed_kmolh": round(2 * dme_out, 4),
    "MEOH_to_wastewater_kmolh": round(ww["n_MEOH"] or 0.0, 4),
    "MEOH_to_product_kmolh": round(pr["n_MEOH"] or 0.0, 4),
    "recycle_MEOH_kmolh": round(br["n_MEOH"] or 0.0, 4),
    "closure_err_kmolh": round(meoh_in - 2 * dme_out - (ww["n_MEOH"] or 0.0)
                               - (pr["n_MEOH"] or 0.0) - (br["n_MEOH"] or 0.0), 4),
    "DME_yield_on_fresh_MEOH": round(2 * dme_out / meoh_in, 4) if meoh_in else None,
}
log("")
log("%-9s %8s %9s %9s | %-28s | %s" % ("STREAM", "T/degC", "kg/h", "kmol/h", "mass frac MEOH/DME/H2O", "VFRAC"))
for s in STREAMS:
    d = tbl[s]
    log("%-9s %8.2f %9.2f %9.3f | %6.4f %6.4f %6.4f | %s" % (
        s, d["T_C"] or -1, d["mass_kg_h"] or 0, d["mole_kmol_h"] or 0,
        d["w_MEOH"] or 0, d["w_DME"] or 0, d["w_H2O"] or 0, d["VFRAC"]))
log("methanol balance: " + json.dumps(RES["methanol_balance"], ensure_ascii=False))
app.Export(1, os.path.join(OUT, "case10l_dme_final.bkp"))
app.Export(4, os.path.join(OUT, "case10l_dme_final.inp"))
app.Quit()
with open(os.path.join(OUT, "case10l_dme.json"), "w", encoding="utf-8") as f:
    json.dump(RES, f, ensure_ascii=False, indent=1, default=str)
print("CASE2 DONE")
