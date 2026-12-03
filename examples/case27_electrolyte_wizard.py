# -*- coding: utf-8 -*-
"""
case27_electrolyte_wizard.py -- Electrolyte Wizard, self-contained from-scratch demo
(ELECNRTL + true-component method + inline CHEMISTRY GLOBAL clause).

This is the worked example for SKILL.md §44 (Electrolyte Wizard). It builds a minimal
electrolyte system entirely from COM + one inline bkp text-surgery -- NO external source
bkp required -- and proves the electrolyte chemistry actually ran ("chemistry-in-effect"):
an aqueous HCl feed dissociates into H+ and CL-.

The reaction clause format is adapted (with permission of the structure) from the verified
Aspen example `Carbon Capture/Amines ELECNRTL/ELECNRTL_Rate_Based_MEA_Model.bkp`
(`? CHEMISTRY MEA` block: STOIC / STOIC1 / K-STOIC / STOIC-DATA / ALLREACT). The node
paths for the global wiring are the field-tested §31.1 lesson.

Flowsheet:
    S1 (aqueous HCl, liquid, 25 C, 1 atm) --> B1 Flash2 (TP spec) --> S2 vapor + S3 liquid

Wizard steps exercised (see §44):
    1. qualify -> ELECNRTL                         (setup_electrolyte)
    2. true-component method (GTRUE_COMPS=YES)    (ions reported; wizard-recommended)
    3. components: conventional + ions            (add_comps: H2O HCL H+ CL-)
    4. (no Henry gases in this minimal case)
    5. reactions: COM scalars + inline CHEMISTRY GLOBAL clause (bkp surgery)
    6. block: Flash2 TP spec (no stage efficiency -> no deadlock risk)
    7. validate: BLKSTAT + chemistry-in-effect (H+/CL- > 0) + mass closure

Usage:
    python case27_electrolyte_wizard.py
    python case27_electrolyte_wizard.py fast      # reuse skeleton, redo surgery + rerun

Artifacts (never inside the skill; under <outputs_root()>/case27_electrolyte_wizard/):
    case27_skel.bkp          COM-built skeleton (global wiring + components, no reaction rows)
    case27_electrolyte.bkp   final file after CHEMISTRY GLOBAL surgery + run
    case27_run_log.txt       full log

Verified on Aspen Plus V11 / 37.0 (see the printed verdict for the live numbers).
"""
import os
import re
import sys
import time
import threading

import win32com.client as win32

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
from _paths import outputs_root                              # noqa: E402
from common_aspen import (connect, connect_open, setup_electrolyte, add_comps,   # noqa: E402
                          write_chemistry_scalars, strip_block_true_comps,
                          set_feed, blkstat, collect_diagnostics, setval,
                          export_history, parse_history_messages)

OUT_DIR = os.path.join(outputs_root(), "case27_electrolyte_wizard")
if not os.path.isdir(OUT_DIR):
    os.makedirs(OUT_DIR)
SKEL_BKP = os.path.join(OUT_DIR, "case27_skel.bkp")
FINAL_BKP = os.path.join(OUT_DIR, "case27_electrolyte.bkp")
LOG = os.path.join(OUT_DIR, "case27_run_log.txt")

buf = []


def L(s=""):
    buf.append(str(s))
    print(s)
    with open(LOG, "w", encoding="utf-8") as f:
        f.write("\n".join(buf))


# ============================ Parameters ============================
COMPS = ["H2O", "HCL", "H+", "CL-"]     # conventional + ions (true components)
# Aqueous HCl: 100 kmol/h water + 1 kmol/h HCl, 25 C, 1 atm (MET: K / atm / kmol-h)
FEED = dict(T=298.15, P=1.01325, basis="MOLE-FLOW", flow={"H2O": 100.0, "HCL": 1.0})

# Inline CHEMISTRY GLOBAL reaction records -- HCl <--> H+ + CL- as EQUILIBRIUM (K-STOIC).
# Structure copied from the verified MEA ELECNRTL example (STOIC reactants negative,
# STOIC1 products positive, K-STOIC A = ln(K) at reference; B=C=D=E=0 => K constant).
# A = 16 -> ln K = 16 -> K ~ 8.9e6, i.e. strong-acid, essentially complete dissociation.
# NOTE: COM already writes the `? CHEMISTRY GLOBAL ? ; "MET_MOLE" ; \ PARAM ...` header
# (with KBASIS/GAMMA/OPT-REACTYPE/HYDRATE-CHEC) when GCHEMISTRY=GLOBAL is set -- so we
# inject ONLY these reaction records into that existing section, right before its
# terminating `? FLOWSHEET` (never a second `? CHEMISTRY GLOBAL` header -> duplicate = parse error).
CHEM_RECORDS = (
    r'\ STOIC REACNO = 1 STOIC-CID = HCL COEF = -1.000000 <0> <0>' "\r\n"
    r'\ \ STOIC1 REACNO1 = 1 STOIC-CID1 = "H+" COEF1 = 1.000000 <0> <0> / '
    r'REACNO1 = 1 STOIC-CID1 = "CL-" COEF1 = 1.000000 <0> <0>' "\r\n"
    r'\ \ K-STOIC K-S-REACNO = 1 A = 16.000000 <0> <0> B = 0.000000 <0> <0> C = 0.000000 <0> <0>' "\r\n"
    r'\ \ STOIC-DATA S-D-REACNO = 1' "\r\n"
    r'\ \ ALLREACT RXNID = "1" RXNTYPE = "Equilibrium"' "\r\n"
)


# ============================ COM skeleton ============================
def build_skeleton(app, tree):
    L("=== A1 Unit system + electrolyte global wiring (§44.2) ===")
    setval(tree, r"\Data\Setup\Global\Input\INSET", "MET")
    # The wizard: ELECNRTL + true-component method (ions reported) + global chemistry hook.
    setup_electrolyte(tree, op_set="ELECNRTL", true_comps="YES", henry_comps=None)

    L("=== A2 Components (conventional + ions) ===")
    add_comps(tree, COMPS)

    L("=== A3 Chemistry scalar parameters (COM-writable) ===")
    write_chemistry_scalars(tree, kbasis="MOLEFRAC", gamma="UNSYMMETRIC",
                            opt="REACTION", hydrate="RIGOROUS")

    L("=== A4 Streams / block / ports ===")
    tree.FindNode(r"\Data\Streams").Elements.Add("S1!MATERIAL")
    tree.FindNode(r"\Data\Streams").Elements.Add("S2!MATERIAL")
    tree.FindNode(r"\Data\Streams").Elements.Add("S3!MATERIAL")
    tree.FindNode(r"\Data\Blocks").Elements.Add("B1!Flash2")
    tree.FindNode(r"\Data\Blocks\B1\Ports\F(IN)").Elements.Add("S1")
    tree.FindNode(r"\Data\Blocks\B1\Ports\V(OUT)").Elements.Add("S2")
    tree.FindNode(r"\Data\Blocks\B1\Ports\L(OUT)").Elements.Add("S3")

    L("=== A5 Flash2 TP-spec (T and P given; default Flash2 spec) ===")
    setval(tree, r"\Data\Blocks\B1\Input\TEMP", FEED["T"])
    setval(tree, r"\Data\Blocks\B1\Input\PRES", FEED["P"])

    L("=== A6 Feed ===")
    set_feed(tree, "S1", FEED["T"], FEED["P"], FEED["flow"])


# ============================ CHEMISTRY GLOBAL surgery ============================
def chemistry_surgery(dst_bkp):
    """Inject the inline reaction records into the existing ? CHEMISTRY GLOBAL section,
    right before its terminating ? FLOWSHEET (§44.5)."""
    txt = open(dst_bkp, encoding="latin-1", newline="").read()
    if "STOIC REACNO" in txt:
        L("   CHEMISTRY clause already present, skipping")
        return False
    h = re.search(r"\?\s+CHEMISTRY\s+GLOBAL", txt)
    if not h:
        raise RuntimeError("? CHEMISTRY GLOBAL not found in skeleton bkp")
    f = re.search(r"\?\s+FLOWSHEET", txt[h.end():])
    if not f:
        raise RuntimeError("? FLOWSHEET not found after CHEMISTRY GLOBAL")
    k = h.end() + f.start()                 # position of the ? FLOWSHEET that ends the chemistry section
    new = txt[:k] + "\r\n" + CHEM_RECORDS + txt[k:]
    open(dst_bkp, "w", encoding="latin-1", newline="").write(new)
    L(f"   injected {CHEM_RECORDS.count(chr(10))+1} CHEMISTRY reaction records into "
      f"? CHEMISTRY GLOBAL (before ? FLOWSHEET)")
    return True


# ============================ Main ============================
def main(fast=False):
    if fast and os.path.exists(SKEL_BKP):
        L("=== [fast] reusing existing skeleton bkp ===")
    else:
        app = connect()
        time.sleep(1)
        tree = app.Tree
        L("COM connected")
        build_skeleton(app, tree)
        app.SaveAs(SKEL_BKP)
        L("   saved skeleton: " + SKEL_BKP)
        app.Quit()
        time.sleep(5)

    L("=== B: bkp text surgery (CHEMISTRY GLOBAL) + deadlock guard ===")
    import shutil
    shutil.copyfile(SKEL_BKP, FINAL_BKP)
    chemistry_surgery(FINAL_BKP)
    n = strip_block_true_comps(FINAL_BKP)      # guard: should remove 0 (no block CHEMISTRY)
    L(f"   strip_block_true_comps removed {n} block-level TRUE-COMPS clause(s)")

    app = connect_open(FINAL_BKP)
    time.sleep(2)
    tree = app.Tree
    L("=== C: reopen post-surgery bkp ===")

    L("=== C0 re-assert feed (idempotent; reopen can drop stream Input) ===")
    set_feed(tree, "S1", FEED["T"], FEED["P"], FEED["flow"])

    L("=== C1 Verify Chemistry reaction landed ===")
    try:
        rxn = tree.FindNode(r"\Data\Reactions\Chemistry\GLOBAL\Input\RXNSTRING")
        cnt = rxn.Elements.Count if rxn else -1
    except Exception:
        cnt = -1
    L(f"   RXNSTRING reaction count = {cnt}")
    L(f"   GTRUE_COMPS = {tree.FindNode(r'\Data\Properties\Specifications\Input\GTRUE_COMPS').Value}")
    L(f"   GOPSETNAME  = {tree.FindNode(r'\Data\Properties\Specifications\Input\GOPSETNAME').Value}")

    L("=== C2 Run ===")
    app.Engine.Run2()
    t0 = time.time()
    cv = r"\Data\Results Summary\Run-Status\Output\CVSTAT"
    done = False
    while time.time() - t0 < 240:
        time.sleep(2)
        try:
            if tree.FindNode(cv).Value is not None:
                done = True
                break
        except Exception:
            pass
        el = int(time.time() - t0)
        if el and el % 30 < 2:
            try:
                running = app.Engine.IsRunning
            except Exception:
                running = "?"
            L(f"   ...waiting {el}s (IsRunning={running})")
    L(f"   run elapsed {time.time() - t0:.1f} s (Run-Status present={done})")

    L("=== C3 Block status ===")
    st = blkstat(tree, "B1")
    L(f"   B1 BLKSTAT = {st}")

    L("=== C4 Chemistry-in-effect test (read ion flows from liquid S3) ===")
    def mf(sid, cid):
        n = tree.FindNode(rf"\Data\Streams\{sid}\Output\MOLEFLOW\MIXED\{cid}")
        try:
            return n.Value if n else None
        except Exception:
            return None
    h2o = mf("S3", "H2O")
    hcl_res = mf("S3", "HCL")
    hplus = mf("S3", "H+")
    clminus = mf("S3", "CL-")
    s2_hplus = mf("S2", "H+")
    L(f"   S3 (liquid)  H2O={h2o}  HCl(residual)={hcl_res}  H+={hplus}  CL-={clminus}")
    L(f"   S2 (vapor)   H+={s2_hplus}")
    chem_in_effect = (hplus is not None and hplus > 1e-6 and
                      clminus is not None and clminus > 1e-6)
    L(f"   chemistry-in-effect (H+&CL- > 0 in liquid) = {chem_in_effect}")

    L("=== C5 Mass closure (kg/h, mass basis -- mole count is NOT conserved ===")
    L("    across dissociation: 1 HCl -> H+ + Cl- doubles the mole count; ===")
    L("    mass is what is conserved, so close on MASSFLMX, not MOLEFLOW) ===")
    def massf(sid):
        n = tree.FindNode(rf"\Data\Streams\{sid}\Output\MASSFLMX\MIXED")
        try:
            return n.Value if n else None
        except Exception:
            return None
    m_in, m_liq, m_vap = massf("S1"), massf("S3"), massf("S2")
    if None not in (m_in, m_liq, m_vap):
        closure_res = abs(m_in - (m_liq + m_vap))
        closure_ok = closure_res < 1e-3 * max(1.0, abs(m_in))
        L(f"   inlet mass={m_in:.4f}  liquid={m_liq:.4f}  vapor={m_vap:.4f}  "
          f"residual={closure_res:.6f}")
    else:
        closure_ok = False
        L(f"   mass readback incomplete: in={m_in} liq={m_liq} vap={m_vap}")

    diag = None
    fatal = []
    if done:
        diag = collect_diagnostics(app, tree=tree, outdir=OUT_DIR, stem="case27")
        fatal = (diag.get("his") or {}).get("fatal", [])
    else:
        L("   run did not reach Run-Status within cap -> capture .his for diagnosis")
        # try to abort a hung engine, then export the partial history (thread-guarded
        # so a busy engine cannot hang the script)
        try:
            app.Engine.Stop()
        except Exception:
            pass
        _cap = {}

        def _do_export():
            try:
                _cap["r"] = export_history(app, stem="case27", outdir=OUT_DIR)
            except Exception as e:
                _cap["r"] = {"error": str(e)[:140]}
        th = threading.Thread(target=_do_export)
        th.start()
        th.join(25)
        if th.is_alive():
            L("   .his export timed out (engine still busy)")
        else:
            r = _cap.get("r") or {}
            L("   .his: " + str(r.get("path") or r.get("error")))
            if r.get("path"):
                hh = parse_history_messages(r["path"])
                for lab in ("fatal", "severe", "errors", "warnings"):
                    items = hh.get(lab) or []
                    if items:
                        L(f"   .his {lab} ({len(items)}):")
                        for x in items[:8]:
                            L("      " + x)

    ok = (st == 0) and chem_in_effect and closure_ok and not fatal
    L("")
    L(f"VERDICT: {'SUCCESS' if ok else 'CHECK ABOVE'}")
    L(f"   BLKSTAT={st}  chemistry_in_effect={chem_in_effect}  closure_ok={closure_ok}  "
      f"fatal_msgs={len(fatal)}")
    if hplus is not None:
        L(f"   dissociation: fed 1.0 kmol/h HCl -> H+={hplus:.6f}, CL-={clminus:.6f} "
          f"(residual HCl={hcl_res})")
    app.SaveAs(FINAL_BKP)
    L("   result bkp: " + FINAL_BKP)
    try:
        app.Quit()
    except Exception:
        pass


if __name__ == "__main__":
    main(fast="fast" in sys.argv)
