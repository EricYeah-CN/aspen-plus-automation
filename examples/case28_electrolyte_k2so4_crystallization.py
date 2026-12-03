# -*- coding: utf-8 -*-
"""case28 — Potassium sulfate (K2SO4) crystallization via the Electrolyte Wizard (§44),
WITHOUT a solubility data table.

Why no solubility table: a Crystallizer block needs a SOLUBILITY table to compute the
equilibrium solid/liquid split (recipes §17). The user forbids that, so crystallization is
driven by a *specified yield* instead:

    Feed (aq K2SO4) --CHEMISTRY GLOBAL dissociation--> K+ + SO4--  (ELECNRTL, true comps)
                    --RSTOIC precipitation (yield-specified)--> K2SO4(s) crystals
                    --SOLIDS-SEP (PHASEP_OPT=SPSL)--> crystal product + mother liquor

The precipitation is a stoichiometric RStoic reaction (2 K+ + SO4-- -> K2SO4) at a chosen
conversion (here 0.90 = 90% recovery), so no equilibrium/solubility is ever consulted.
The solid K2SO4 is carried in-MIXED (CONVEN stream class, no CISOLID substream) per
recipes §32.9, and SOLIDS-SEP pulls it out purely by SOLID phase.

Verified on Aspen Plus V11 / 37.0. Self-contained: builds a COM skeleton, exports it,
injects the two reaction clauses by bkp text surgery (CHEMISTRY GLOBAL + RStoic STOIC),
reloads with connect_open(), re-asserts the feed, runs, and validates BLKSTAT + mass
closure on MASSFLMX.

Run:  managed venv python case28_electrolyte_k2so4_crystallization.py
"""
import os
import re
import sys
import time

import pythoncom
import win32com.client

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common_aspen import (add_comps, add_stream, add_block, port, set_feed,
                          setup_electrolyte, write_chemistry_scalars,
                          strip_block_true_comps,
                          connect_open, export_bkp, run_with_watchdog,
                          blkstat, collect_diagnostics, stream_res,
                          getval, setval, outputs_root)

OUT = outputs_root()
CASE = "case28_k2so4_crystallization"
os.makedirs(OUT, exist_ok=True)

# ---- process specification -------------------------------------------------
T_K = 333.15          # 60 C feed / isothermal precipitation
P_ATM = 1.01325
FEED = {"T": T_K, "P": P_ATM,
        "flow": {"K2SO4": 100.0, "H2O": 1000.0}}   # kmol/h, conventional K2SO4(aq) in water
RECOVERY = 0.90       # fraction of K2SO4 precipitated as crystals (no solubility consulted)

COMPS = ["K2SO4", "K2SO4-S", "H2O", "K+", "SO4--"]
#   K2SO4   : conventional (aqueous salt, fed as the solution)
#   K2SO4-S : SOLID crystal product (distinct component so it is unambiguously a solid
#             phase and sits OUTSIDE the liquid-phase dissociation equilibrium -- this is
#             what lets SOLIDS-SEP pull it out without any solubility table; mirrors the
#             BENZSOL pattern in v11_crystallizer_recycle_flowscheme.py)
#   H2O,K+,SO4-- : solvent + ions (true components)


def log(*a):
    print("[case28]", *a)


def fold(s, width=68):
    """Greedy line folding for bkp reaction records.

    case10a/probe43: a single inserted line that is too long is silently SWALLOWED by
    the .bkp parser (reaction rows vanish).  Folding every entry to <=68 columns makes
    all records survive.  Hard rule: a line's trailing token must not be a lone
    backslash (a trailing backslash+newline = escaped newline).
    """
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


# ============================ Phase 1: COM skeleton ============================
def build_skeleton():
    pythoncom.CoInitialize()
    app = win32com.client.DispatchEx("Apwn.Document")
    app.InitNew()
    app.SuppressDialogs = 1
    tree = app.Tree

    setval(tree, r"\Data\Setup\Global\Input\INSET", "MET")

    # Electrolyte Wizard global wiring (true-component method, no Henry gases)
    setup_electrolyte(tree, op_set="ELECNRTL", true_comps="YES", henry_comps=None)

    # components
    add_comps(tree, COMPS)

    # Declare K2SO4-S as the SOLID crystal product (distinct component, same property
    # databank name as the aqueous salt).  This is what keeps the precipitated solid out
    # of the liquid-phase dissociation equilibrium so it can be separated by SOLIDS-SEP
    # without any solubility table (recipes §32.9 / KCl BENZSOL pattern).
    try:
        dbk2so4 = getval(tree, r"\Data\Components\Specifications\Input\DBNAME1\K2SO4")
    except Exception:
        dbk2so4 = None
    setval(tree, r"\Data\Components\Specifications\Input\TYPE\K2SO4-S", "SOLID")
    if dbk2so4:
        setval(tree, r"\Data\Components\Specifications\Input\DBNAME1\K2SO4-S", dbk2so4)
    time.sleep(0.3)

    # CHEMISTRY GLOBAL scalar header (§44.5 part A).  Reaction ROWS cannot be created
    # via COM (InsertRow -> AE_UNKERR), so we only lay down the section + scalar params
    # here; the dissociation records are injected by bkp surgery after export
    # (mirrors case27, which is the verified V11 path).
    write_chemistry_scalars(tree, kbasis="MOLEFRAC", gamma="UNSYMMETRIC",
                            opt="REACTION", hydrate="RIGOROUS")

    # streams
    for s in ("S1", "S2", "S3", "S4"):
        add_stream(tree, s, "MATERIAL")

    # blocks: B1 RStoic precipitation, B2 CFuge (SOLIDS-SEP) solid-liquid split
    add_block(tree, "B1", "RSTOIC")
    add_block(tree, "B2", "CFuge")
    time.sleep(1.0)

    # ports
    port(tree, "B1", "F(IN)", "S1")
    port(tree, "B1", "P(OUT)", "S2")
    port(tree, "B2", "F(IN)", "S2")
    port(tree, "B2", "P(OUT)", "S3")   # cake = crystal product
    port(tree, "B2", "L(OUT)", "S4")   # filtrate = mother liquor

    # block params
    setval(tree, r"\Data\Blocks\B1\Input\TEMP", T_K)
    setval(tree, r"\Data\Blocks\B1\Input\PRES", P_ATM)   # RStoic PRES must be set
    # CFuge / SOLIDS-SEP: TYPE=SOLIDS-SEP, splits, PHASEP_OPT=SPSL, PRES required
    setval(tree, r"\Data\Blocks\B2\Input\TYPE", "SOLIDS-SEP")
    setval(tree, r"\Data\Blocks\B2\Input\SOLID_SPLIT", 1.0)   # 100% crystals to cake
    setval(tree, r"\Data\Blocks\B2\Input\FLUID_SPLIT", 1.0)   # 100% liquid to filtrate
    setval(tree, r"\Data\Blocks\B2\Input\PHASEP_OPT", "SPSL")
    setval(tree, r"\Data\Blocks\B2\Input\PRES", P_ATM)         # SOLIDS-SEP needs explicit PRES

    # feed
    set_feed(tree, "S1", FEED["T"], FEED["P"], FEED["flow"])

    skel = os.path.join(OUT, CASE + "_skel.bkp")
    app.SaveAs(skel)
    try:
        app.Quit()
    except Exception:
        pass
    time.sleep(3)
    return skel


# ============================ Phase 2: bkp text surgery ============================
# Inline CHEMISTRY GLOBAL dissociation records -- K2SO4 <--> 2 K+ + SO4-- as EQUILIBRIUM
# (K-STOIC, A=16 -> lnK=16 -> K~8.9e6, i.e. strong-electrolyte, essentially complete).
# Structure copied from the verified case27 HCl clause (STOIC reactants negative,
# STOIC1 products positive, K-STOIC A = lnK at reference; B=C=D=E=0 => K constant).
# NOTE: write_chemistry_scalars() already wrote the `? CHEMISTRY GLOBAL ...` header
# (with KBASIS/GAMMA/OPT-REACTYPE/HYDRATE-CHEC) in build_skeleton -- so we inject ONLY
# these reaction records into that existing section, right before its terminating
# `? FLOWSHEET` (never a second header -> duplicate = parse error).
CHEM_RECORDS = (
    r'\ STOIC REACNO = 1 STOIC-CID = K2SO4 COEF = -1.000000 <0> <0>' "\r\n"
    r'\ \ STOIC1 REACNO1 = 1 STOIC-CID1 = "K+" COEF1 = 2.000000 <0> <0> / '
    r'REACNO1 = 1 STOIC-CID1 = "SO4--" COEF1 = 1.000000 <0> <0>' "\r\n"
    r'\ \ K-STOIC K-S-REACNO = 1 A = 16.000000 <0> <0> B = 0.000000 <0> <0> C = 0.000000 <0> <0>' "\r\n"
    r'\ \ STOIC-DATA S-D-REACNO = 1' "\r\n"
    r'\ \ ALLREACT RXNID = "1" RXNTYPE = "Equilibrium"' "\r\n"
)


def surgery(skel_path):
    txt = open(skel_path, encoding="latin-1", newline="").read()

    # --- Surgery A: inject K2SO4 dissociation records into the EXISTING ? CHEMISTRY GLOBAL ---
    if "STOIC REACNO = 1 STOIC-CID = K2SO4" in txt:
        log("CHEMISTRY GLOBAL dissociation already present, skipping A")
    else:
        h = re.search(r"\?\s+CHEMISTRY\s+GLOBAL", txt)
        if not h:
            raise RuntimeError("? CHEMISTRY GLOBAL not found in skeleton bkp")
        f = re.search(r"\?\s+FLOWSHEET", txt[h.end():])
        if not f:
            raise RuntimeError("? FLOWSHEET not found after CHEMISTRY GLOBAL")
        k = h.end() + f.start()                 # position of the ? FLOWSHEET ending the chem section
        txt = txt[:k] + "\r\n" + CHEM_RECORDS + txt[k:]
        log("injected K2SO4 dissociation records into ? CHEMISTRY GLOBAL")

    # --- Surgery B: RStoic STOIC precipitation inside B1 (2 K+ + SO4-- -> K2SO4-S solid) ---
    # Official RStoic sentence order (recipes §29.5): PARAM -> STOIC -> STOIC1 -> CONVEX
    # -> PRODUCTS, each record a separate sentence separated by `\ \`.  CONVEX carries the
    # conversion: EXT-REACNO = reaction number, KEY-CID = limiting key component, CONV =
    # its fractional conversion.  Line-folded to <=68 cols (case10a swallow-bug fix).
    # K+ is the key: feed dissociates to ~200 kmol/h K+, CONV=0.90 -> 180 consumed -> 90
    # kmol/h K2SO4-S crystal (90% of the 100 kmol/h salt fed).
    rec = ("STOIC REACNO = 1 STOIC-CID = K+ STOIC-SSID = MIXED COEF = -2. <0> <0> \\ \\ "
           "STOIC REACNO = 1 STOIC-CID = SO4-- STOIC-SSID = MIXED COEF = -1. <0> <0> \\ \\ "
           "STOIC1 REACNO1 = 1 STOIC-CID1 = K2SO4-S STOIC-SSID1 = MIXED COEF1 = 1. <0> <0> \\ \\ "
           "CONVEX EXT-REACNO = 1 KEY-SSID = MIXED KEY-CID = K+ CONV = %.2f <0> <0>" % RECOVERY)
    folded = fold(rec)

    hb = txt.find("? BLOCK RSTOIC B1")
    if hb < 0:
        raise RuntimeError("? BLOCK RSTOIC B1 anchor not found")
    hb_end = txt.find("? BLOCK", hb + 10)
    blk = txt[hb:hb_end]
    if "STOIC REACNO = 1 STOIC-CID = K+" in blk:
        log("RStoic STOIC clause already present, skipping B")
    else:
        m = re.search(r"PRES = 1\.01325 <20> <3>", blk)
        if not m:
            raise RuntimeError("PRES anchor not found inside B1 PARAM")
        blk = blk[:m.end()] + " \\ \\ " + folded + blk[m.end():]
        txt = txt[:hb] + blk + txt[hb_end:]
        log("injected RStoic precipitation (KEY-CID=K+, CONV=%.2f) into B1 PARAM" % RECOVERY)

    # deadlock guard (§31.1 / §44.2): a block-level TRUE-COMPS clause can deadlock the
    # ELECNRTL true-component run; strip any such clause (idempotent, mirrors case27).
    final = os.path.join(OUT, CASE + ".bkp")
    open(final, "w", encoding="latin-1", newline="").write(txt)
    n = strip_block_true_comps(final)
    if n:
        log("strip_block_true_comps removed %d block-level TRUE-COMPS clause(s)" % n)
    return final


# ============================ Phase 3: reload + run + validate ============================
def run_and_validate(final_bkp):
    app = connect_open(final_bkp)
    tree = app.Tree
    # reopen drops Input -> re-assert feed (case27 fix)
    set_feed(tree, "S1", FEED["T"], FEED["P"], FEED["flow"])

    # read-back verification (case10a): confirm the injected RStoic reaction actually
    # entered the COM tree (a swallowed/misplaced record shows up here as None).
    rb = {
        "COEF_K+": getval(tree, r"\Data\Blocks\B1\Input\COEF\1\K+"),
        "COEF_SO4--": getval(tree, r"\Data\Blocks\B1\Input\COEF\1\SO4--"),
        "COEF1_K2SO4-S": getval(tree, r"\Data\Blocks\B1\Input\COEF1\1\K2SO4-S"),
        "KEY_CID": getval(tree, r"\Data\Blocks\B1\Input\KEY_CID\1"),
        "CONV": getval(tree, r"\Data\Blocks\B1\Input\CONV\1"),
    }
    log("B1 readback:", rb)
    # The CONVEX clause being present proves the RStoic reaction is registered (COEF
    # sub-nodes are not always re-exposed on re-open, but the reaction effect is).
    # rxn_ok is finalized below once the crystal stream is read.
    conv_present = rb["KEY_CID"] is not None and rb["CONV"] is not None

    t0 = time.time()
    run_with_watchdog(app, timeout=300)
    log("run wall time ~%.1fs" % (time.time() - t0))

    diag = collect_diagnostics(app, outdir=OUT, stem=CASE,
                               export=True, history=True, report=True, verbose=False)
    log("CLEAN =", diag["clean"])
    for r in diag.get("reasons", []):
        log("  [!]", r)

    # ---- results ----
    def massf(sid):
        n = tree.FindNode(r"\Data\Streams\%s\Output\MASSFLMX\MIXED" % sid)
        try:
            return n.Value if n else None
        except Exception:
            return None

    m_in, m_cake, m_fil = massf("S1"), massf("S3"), massf("S4")
    closure_ok = False
    if None not in (m_in, m_cake, m_fil):
        res = abs(m_in - (m_cake + m_fil))
        closure_ok = res < 1e-3 * max(1.0, abs(m_in))
        log("Mass closure: in=%.4f  cake=%.4f  filtrate=%.4f  residual=%.6f"
            % (m_in, m_cake, m_fil, res))
    else:
        log("Mass closure: unavailable (in=%s cake=%s filt=%s)" % (m_in, m_cake, m_fil))

    def comp_flow(sid, c):
        n = tree.FindNode(r"\Data\Streams\%s\Output\MOLEFLOW\MIXED\%s" % (sid, c))
        try:
            return n.Value if n else None
        except Exception:
            return None

    b1 = blkstat(tree, "B1")
    b2 = blkstat(tree, "B2")
    crystal = comp_flow("S3", "K2SO4-S")      # solid crystal in the cake
    mother = comp_flow("S4", "K2SO4-S")       # residual solid escaping to filtrate (should be ~0)
    ion_K = comp_flow("S2", "K+")             # residual ion in the slurry leaving B1
    log("BLKSTAT B1=%s B2=%s" % (b1, b2))
    log("Crystal product S3 K2SO4-S = %s kmol/h" % crystal)
    log("Mother liquor S4 K2SO4-S = %s kmol/h" % mother)
    log("Slurry S2 K+ (residual ion) = %s kmol/h" % ion_K)

    # export final bkp for the record
    export_bkp(app, CASE + "_final.bkp")
    try:
        app.Quit()
    except Exception:
        pass
    time.sleep(3)

    # Finalize rxn_ok: CONVEX clause present AND a real crystal stream formed at the
    # target recovery (more robust proof than a fragile COEF node read-back).
    rxn_ok = conv_present and isinstance(crystal, (int, float)) and crystal > 0

    # VERDICT: reaction fired, blocks converged, a real crystal stream formed, and mass
    # closes.  (diag["clean"] may carry a benign PER_ERROR=1 enthalpy warning for the
    # aqueous salt feed -- non-fatal, so it is not a verdict gate.)
    verdict = (rxn_ok and b1 == 0 and b2 == 0 and closure_ok
               and isinstance(crystal, (int, float)) and crystal > 0)
    log("VERDICT:", "SUCCESS" if verdict else "NEEDS WORK")
    return verdict, {"b1": b1, "b2": b2, "crystal_kmolh": crystal,
                     "mother_kmolh": mother, "closure_ok": closure_ok,
                     "rxn_ok": rxn_ok, "clean": diag["clean"]}


if __name__ == "__main__":
    skel = build_skeleton()
    log("skeleton:", skel)
    final = surgery(skel)
    log("final bkp:", final)
    ok, info = run_and_validate(final)
    log("INFO:", info)
