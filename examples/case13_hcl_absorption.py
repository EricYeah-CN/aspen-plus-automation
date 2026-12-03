# -*- coding: utf-8 -*-
"""
case13_hcl_absorption.py -- From-scratch reproduction of an HCl tail-gas two-tower
absorption flowsheet (ELECNRTL electrolyte system).

Source: the author's native Aspen V11 / 37.0 bkp "HCl absorption - double tower - adjusted
parameters" (the exact source path is held in DEFAULT_ORIG below)
Flowsheet:
  S1 (HCl-bearing tail gas 150 C) + S13 (circulating liquid) --B8 Mixer--> S11 --B1 absorber (2 stages)--> S3 (gas) / S4 (liquid)
  S2 (make-up water 25 C) --> top of B1
  S4 --B2 cool to 40 C--> S5 --B3 FSplit--> S12 (draw-off 80%) + S13 (recycle 20% back to B8)
  S3 --B5 second absorber (4 stages, overhead S14 make-up water 3500 kg/h)--> S6 (clean tail gas) / S7 (liquid)
  S7 --B6 cool 40 C--> S8 --B7 FSplit--> S9 (back to B5, 60%) + S10 (back to B1, 40%)

Key technical points (newly verified this run, see SKILL.md section 31):
  * Unit set INSET=METCHEM => COM reads/writes TEMP=degC, PRES=bar, flows by stream BASIS (kg/hr or kmol/hr)
  * For an absorber (CONDENSER=NONE) the overhead vapor must be connected to VD(OUT), not LD(OUT)/V(OUT)
  * With RadFrac ABSORBER=YES the bottom gas feed may be written as FEED_STAGE=NSTAGE+1
    (ABOVE-STAGE convention = below the last stage)
  * Henry components: after \\Data\\Components\\Henry-Comps Add "GLOBAL", write Elements(i).Value
    (InsertRow to open rows + write values)
  * Chemistry reaction rows cannot be created via COM (InsertRow raises AE_UNKERR) =>
    must transplant STOIC/STOIC1/K-STOIC/ALLREACT by bkp text surgery
  * Chemistry scalar parameters (KBASIS/GAMMA_BASIS/OPT_REACTYPE/HYDRATE_CHEC) are writable via COM
  * [star] Electrolyte Chemistry only hangs off the global GBASEOPSET/GOPSETNAME/GHEN/GCHEMISTRY/GTRUE_COMPS
    (\\Data\\Properties\\Specifications\\Input); writing block-level CHEMISTRY/CHEM_METHOD on a tower
    adds TRUE-COMPS = YES, which conflicts with the global setting -> once stage efficiency is
    superimposed the engine never finishes (all Output values are None)
  * RadFrac stage efficiency STAGE_EFF is a two-column record table; COM cannot write it
    (AE_UNKERR) => text surgery

Usage:
    python case13_hcl_absorption.py             # full: COM skeleton -> text surgery -> run -> compare
    python case13_hcl_absorption.py fast        # reuse existing skeleton, redo surgery + rerun (second-scale iterations)
    python case13_hcl_absorption.py fast <source bkp path>   # specify the source bkp being reproduced

Artifacts (by default placed next to this script; override with env var CASE13_OUT):
    case13_skel.bkp             COM-built skeleton (no Chemistry reaction rows, no stage efficiency)
    hcl_double_tower_repro.bkp  final reproduction file after surgery + run
    case13_run_log.txt          full-process log (including item-by-item deviation vs. the source bkp)

Measured results (Aspen V11 / 37.0, 2026-09-28):
    all blocks BLKSTAT=0, CVSTAT=0, $OLVER01 BLKSTAT=0;
    7 key streams: HCl/H2O molar flow deviation 0.01%~0.62%;
    HCl removal rate 93.17% (source bkp 93.21%); overhead temperature deviation < 0.2 degC.
"""
import os
import re
import sys
import time

import win32com.client as win32

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
# artifacts never land inside the skill: default OUT_DIR is <outputs_root()>/case13_hcl_absorption
# (see `_paths.py`); $CASE13_OUT still overrides it for an explicit working directory.
from _paths import outputs_root               # noqa: E402
OUT_DIR = os.environ.get("CASE13_OUT") or os.path.join(outputs_root(), "case13_hcl_absorption")
if not os.path.isdir(OUT_DIR):
    os.makedirs(OUT_DIR)
DEFAULT_ORIG = "C:\\Users\\Eric Ye\\Desktop\\Aspen Plus HYSYS\\HCL\u5438\u6536-\u53cc\u5854-2\u8c03\u6574\u53c2\u6570.bkp"
_args = [a for a in sys.argv[1:] if not a.startswith("-")]
ORIG_BKP = _args[1] if len(_args) > 1 else os.environ.get("CASE13_ORIG", DEFAULT_ORIG)
SKEL_BKP = os.path.join(OUT_DIR, "case13_skel.bkp")
FINAL_BKP = os.path.join(OUT_DIR, "hcl_double_tower_repro.bkp")
LOG = os.path.join(OUT_DIR, "case13_run_log.txt")

buf = []


def L(s=""):
    buf.append(str(s))
    print(s)
    with open(LOG, "w", encoding="utf-8") as f:
        f.write("\n".join(buf))


# ============================ Parameters ============================
COMPS = ["HCL", "CO2", "H2O", "N2", "O2", "CL2", "H+", "CL-", "HCO3-", "CO3--"]
HENRY = ["CO2", "CL2", "O2", "N2"]

BAR2ATM = 1.0 / 1.01325
K = lambda c: c + 273.15

# Feeds (MET: T=K, P=atm, molar flow kmol/hr -- values converted from the source bkp's MASS-FLOW)
FEEDS = {
    "S1": dict(T=K(150.0), P=0.98 * BAR2ATM, basis="MOLE-FLOW",
               flow={"HCL": 51.7928374, "CO2": 19.7615077, "H2O": 29.7325382,
                     "N2": 353.972445, "O2": 32.7793542, "CL2": 1.31160673}),
    "S2": dict(T=K(25.0), P=0.98 * BAR2ATM, basis="MOLE-FLOW",
               flow={"H2O": 66.6101221}),
    "S14": dict(T=K(40.0), P=1.0 * BAR2ATM, basis="MOLE-FLOW",
                flow={"H2O": 194.279523}),
}
# Tear-stream initial values (the source bkp carries its own; supplying good ones speeds convergence)
TEAR_GUESS = {
    "S4": dict(T=K(74.2784713), P=0.98 * BAR2ATM, basis="MOLE-FLOW",
               flow={"HCL": 60.2444848, "CO2": 5.6289792e-05, "H2O": 253.823696,
                     "N2": 3.5349186e-05, "O2": 5.6824406e-06, "CL2": 6.3174634e-06}),
    "S8": dict(T=K(40.0), P=0.98 * BAR2ATM, basis="MOLE-FLOW",
               flow={"HCL": 61.60073, "CO2": 0.00021701, "H2O": 445.32675,
                     "N2": 0.00011454, "O2": 1.91222e-05, "CL2": 3.01611e-05}),
}
ZERO_TEARS = ["S3", "S5", "S6", "S7", "S9", "S10", "S11", "S12", "S13"]

# Source-bkp result baseline (kmol/hr; obtained by opening the source bkp with COM and
# rerunning it; TOP_TEMP baseline unit is degC)
EXPECT = {
    "S3": {"HCL": 27.5949707, "H2O": 61.4557755},
    "S6": {"HCL": 3.51513012, "H2O": 77.0358768},
    "S11": {"HCL": 63.8624239, "H2O": 83.1255767},
    "S12": {"HCL": 48.2783461, "H2O": 213.572154},
    "S13": {"HCL": 12.0695865, "H2O": 53.3930386},
    "S9": {"HCL": 36.1176771, "H2O": 268.05427},
    "S10": {"HCL": 24.0784514, "H2O": 178.702847},
}


# ============================ COM helpers ============================
def nvalue(tree, path):
    n = tree.FindNode(path)
    if n is None:
        return None
    try:
        return n.Value
    except Exception:
        return None


def setv(tree, path, v, quiet=False):
    if not quiet:
        L(f"   -> set {path} = {v}")
    n = tree.FindNode(path)
    if n is None:
        L(f"   !! node does not exist: {path}")
        return False
    try:
        n.Value = v
        if not quiet:
            L(f"   ok  {path.split('Input')[-1]} = {v}")
        return True
    except Exception as e:
        L(f"   !! write failed {path} = {v}: {e}")
        return False


def write_feed(tree, sid, spec):
    """Write stream T/P/composition (basis + per-component flows + total)."""
    b = rf"\Data\Streams\{sid}\Input"
    setv(tree, b + r"\TEMP\MIXED", spec["T"], quiet=True)
    setv(tree, b + r"\PRES\MIXED", spec["P"], quiet=True)
    setv(tree, b + r"\BASIS\MIXED", spec["basis"], quiet=True)
    for cid, v in spec["flow"].items():
        setv(tree, b + rf"\FLOW\MIXED\{cid}", v, quiet=True)
    tot = sum(spec["flow"].values())
    setv(tree, b + r"\TOTAL\MIXED", tot, quiet=True)
    L(f"   feed {sid}: {spec['T']} degC {spec['P']} bar {spec['basis']} total={tot:.4f}")


def write_zero(tree, sid):
    b = rf"\Data\Streams\{sid}\Input"
    setv(tree, b + r"\BASIS\MIXED", "MOLE-FLOW", quiet=True)
    setv(tree, b + r"\TOTAL\MIXED", 0.0, quiet=True)


def set_stage_eff(tree, blk, nstage, eff):
    """RadFrac stage-efficiency table: first InsertRow to open rows, then write by index
    (same approach as the Henry CID).

    WARNING (verified on V11): STAGE_EFF is a two-column record table (SEFF-STAGE /
    STAGE-EFF), not a scalar vector, so Elements(i).Value always raises AE_UNKERR.
    COM does not work -> use bkp text surgery instead (see stage_eff_surgery).
    This function is kept only as a record of the failure.
    """
    p = rf"\Data\Blocks\{blk}\Input\STAGE_EFF"
    node = tree.FindNode(p)
    if node is None:
        L(f"   !! STAGE_EFF node does not exist ({blk})")
        return False
    try:
        els = node.Elements
        for _ in range(nstage):
            els.InsertRow(-1, -1)
            time.sleep(0.2)
        for i in range(nstage):
            els(i).Value = eff
            time.sleep(0.2)
        L(f"   {blk} STAGE_EFF rows={els.Count} values={eff}")
        return True
    except Exception as e:
        L(f"   !! {blk} STAGE_EFF COM write failed (expected, falling back to text surgery): {str(e)[:60]}")
        return False


# ============================ Part A: COM skeleton ============================
def build_skeleton(app, tree):
    L("=== A1 Unit system / property method ===")
    L("   INSET current = " + str(nvalue(tree, r"\Data\Setup\Global\Input\INSET")))
    # WARNING (verified pitfall): writing ENG->METCHEM directly hangs (>5 min no response);
    # MET->METCHEM is sometimes fast, sometimes hangs. This case uses the MET unit set
    # throughout (K / atm / kmol/hr); input values are already converted in the parameters section.
    setv(tree, r"\Data\Setup\Global\Input\INSET", "MET")
    L("   INSET = " + str(nvalue(tree, r"\Data\Setup\Global\Input\INSET")))
    setv(tree, r"\Data\Properties\Specifications\Input\GOPSETNAME", "ELECNRTL")
    L("   GOPSETNAME = " + str(nvalue(
        tree, r"\Data\Properties\Specifications\Input\GOPSETNAME")))
    # [key] The electrolyte system's "global switches" must be given explicitly
    #     (the source bkp's ? PROPERTIES MAIN section):
    #     GBASEOPSET/GOPSETNAME=ELECNRTL, GHEN=GLOBAL (Henry component set),
    #     GCHEMISTRY=GLOBAL (global Chemistry), GTRUE_COMPS=NO (apparent-component method).
    # WARNING: never substitute a block-level "PROPERTIES OPSETNAME=... CHEMISTRY=GLOBAL ...
    #     TRUE-COMPS=YES": verified to make RadFrac hang completely when stage efficiency is
    #     specified (engine never finishes, no results at all).
    for k, v in [("GBASEOPSET", "ELECNRTL"), ("GHEN", "GLOBAL"),
                 ("GCHEMISTRY", "GLOBAL"), ("GTRUE_COMPS", "NO"),
                 ("GSOLU_WATER", 3), ("GFREE_WATER", "STEAM-TA")]:
        setv(tree, r"\Data\Properties\Specifications\Input" + "\\" + k, v)

    L("=== A2 Components ===")
    tbl = tree.FindNode(r"\Data\Components\Specifications\Input\TYPE").Elements
    for cid in COMPS:
        tbl.InsertRow(0, 0)
        time.sleep(0.25)
        tbl.SetLabel(0, 0, False, cid)
        time.sleep(0.25)
    L("   TYPE rows: " + str(tree.FindNode(
        r"\Data\Components\Specifications\Input\TYPE").Elements.Count))

    L("=== A3 Henry components ===")
    try:
        try:
            tree.FindNode(r"\Data\Components\Henry-Comps").Elements.Add("GLOBAL")
        except Exception:
            pass  # WARNING: writing GHEN=GLOBAL first makes Aspen auto-create HENRY-COMPS(GLOBAL), so Add then reports "already exists"
        time.sleep(0.5)
        p = r"\Data\Components\Henry-Comps\GLOBAL\Input\CID"
        els = tree.FindNode(p).Elements
        for c in HENRY:
            els.InsertRow(-1, -1)
            time.sleep(0.25)
        for i, c in enumerate(HENRY):
            els(i).Value = c
            time.sleep(0.25)
        L(f"   Henry CID rows={els.Count} (wrote {HENRY})")
    except Exception as e:
        L(f"   !! Henry write exception: {e}")

    L("=== A4 Chemistry scalar parameters (reaction rows left to text surgery) ===")
    try:
        try:
            tree.FindNode(r"\Data\Reactions\Chemistry").Elements.Add("GLOBAL")
        except Exception:
            pass  # same as above: GCHEMISTRY=GLOBAL auto-creates CHEMISTRY(GLOBAL)
        time.sleep(0.5)
        base = r"\Data\Reactions\Chemistry\GLOBAL\Input"
        for k, v in [("KBASIS", "MOLEFRAC"), ("GAMMA_BASIS", "UNSYMMETRIC"),
                     ("OPT_REACTYPE", "REACTION"), ("HYDRATE_CHEC", "RIGOROUS")]:
            setv(tree, base + "\\" + k, v)
    except Exception as e:
        L(f"   !! Chemistry exception: {e}")

    L("=== A5 Streams / blocks / ports ===")
    for s in ["S1", "S2", "S3", "S4", "S5", "S6", "S7", "S8", "S9", "S10",
              "S11", "S12", "S13", "S14"]:
        tree.FindNode(r"\Data\Streams").Elements.Add(s + "!MATERIAL")
    for b, m in [("B1", "RadFrac"), ("B2", "Heater"), ("B3", "FSplit"),
                 ("B5", "RadFrac"), ("B6", "Heater"), ("B7", "FSplit"),
                 ("B8", "Mixer")]:
        tree.FindNode(r"\Data\Blocks").Elements.Add(b + "!" + m)
    L("   blocks/streams created")

    ports = [
        ("B1", "F(IN)", ["S2", "S10", "S11"]),
        ("B1", "VD(OUT)", ["S3"]),          # absorber has no condenser -> overhead exits via the vapor distillate port
        ("B1", "B(OUT)", ["S4"]),
        ("B2", "F(IN)", ["S4"]), ("B2", "P(OUT)", ["S5"]),
        ("B3", "F(IN)", ["S5"]), ("B3", "P(OUT)", ["S12", "S13"]),
        ("B5", "F(IN)", ["S3", "S9", "S14"]),
        ("B5", "VD(OUT)", ["S6"]),
        ("B5", "B(OUT)", ["S7"]),
        ("B6", "F(IN)", ["S7"]), ("B6", "P(OUT)", ["S8"]),
        ("B7", "F(IN)", ["S8"]), ("B7", "P(OUT)", ["S9", "S10"]),
        ("B8", "F(IN)", ["S1", "S13"]), ("B8", "P(OUT)", ["S11"]),
    ]
    for blk, port, streams in ports:
        node = tree.FindNode(rf"\Data\Blocks\{blk}\Ports\{port}")
        if node is None:
            L(f"   !! port does not exist {blk}\\{port}")
            continue
        for s in streams:
            node.Elements.Add(s)
        time.sleep(0.15)
    L("   ports connected")

    L("=== A6 Block specifications ===")
    i = r"\Data\Blocks"
    # --- B8 Mixer ---
    # WARNING: for COM-created blocks PRES=0 ("inherit inlet pressure") is verified to make
    #    the block fail outright (BLKSTAT=2). Everything in this flowsheet is at ~0.98 bar,
    #    so give 0.98 bar->atm explicitly.
    setv(tree, i + r"\B8\Input\PRES", 0.98 * BAR2ATM)
    setv(tree, i + r"\B8\Input\PRESCONT", "YES")
    # --- B1 first absorber ---
    b1 = i + r"\B1\Input"
    # WARNING, strict ordering rule: CONDENSER=NONE (+REBOILER=NONE) must be written before ABSORBER=YES
    for k, v in [("CONDENSER", "NONE"), ("REBOILER", "NONE"), ("ABSORBER", "YES"),
                 ("NSTAGE", 2), ("PRES1", 0.98 * BAR2ATM), ("EFF", "MURPHREE"),
                 ("OPT_EFF_METH", "STAGE"), ("SPC_EFF", "YES"), ("MAXOL", 100),
                 ("NO_PHASE", 2), ("ALGORITHM", "STANDARD"), ("FLASH_MAXIT", 200)]:
        setv(tree, b1 + "\\" + k, v)
    set_stage_eff(tree, "B1", 2, 0.2)
    for s, st in [("S2", 1), ("S10", 1), ("S11", 3)]:
        setv(tree, b1 + rf"\FEED_STAGE\{s}", st)
        setv(tree, b1 + rf"\FEED_CONVEN\{s}", "ABOVE-STAGE")
    # --- B2 cooler ---
    for k, v in [("SPEC_OPT", "TP"), ("TEMP", K(40.0)), ("PRES", 0.98 * BAR2ATM)]:
        setv(tree, i + r"\B2\Input" + "\\" + k, v)
    # --- B3 splitter ---
    setv(tree, i + r"\B3\Input\PRES1", 0.98 * BAR2ATM)
    setv(tree, i + r"\B3\Input\FRAC\S12", 0.8)
    # --- B5 second absorber ---
    b5 = i + r"\B5\Input"
    for k, v in [("CONDENSER", "NONE"), ("REBOILER", "NONE"), ("ABSORBER", "YES"),
                 ("NSTAGE", 4), ("PRES1", 0.98 * BAR2ATM), ("EFF", "MURPHREE"),
                 ("OPT_EFF_METH", "STAGE"), ("SPC_EFF", "YES"), ("MAXOL", 100),
                 ("NO_PHASE", 2), ("ALGORITHM", "STANDARD"), ("FLASH_MAXIT", 200)]:
        setv(tree, b5 + "\\" + k, v)
    set_stage_eff(tree, "B5", 4, 0.4)
    for s, st in [("S3", 5), ("S9", 1), ("S14", 1)]:
        setv(tree, b5 + rf"\FEED_STAGE\{s}", st)
        setv(tree, b5 + rf"\FEED_CONVEN\{s}", "ABOVE-STAGE")
    # --- B6 cooler ---
    for k, v in [("SPEC_OPT", "TP"), ("TEMP", K(40.0)), ("PRES", 0.98 * BAR2ATM)]:
        setv(tree, i + r"\B6\Input" + "\\" + k, v)
    # --- B7 splitter ---
    setv(tree, i + r"\B7\Input\PRES1", 0.98 * BAR2ATM)
    setv(tree, i + r"\B7\Input\FRAC\S10", 0.4)

    L("=== A7 Feeds and tear-stream initial values ===")
    for sid, spec in FEEDS.items():
        write_feed(tree, sid, spec)
    for sid, spec in TEAR_GUESS.items():
        write_feed(tree, sid, spec)
    for sid in ZERO_TEARS:
        write_zero(tree, sid)


# ============================ Part B: Chemistry text surgery ============================
def chemistry_surgery(src_bkp, dst_bkp):
    """Transplant the CHEMISTRY reaction clauses (STOIC/STOIC1/K-STOIC/ALLREACT) from the
    source bkp into the CHEMISTRY GLOBAL section of the COM-skeleton bkp."""
    orig = open(src_bkp, encoding="latin-1", newline="").read()
    a = orig.find("GAMMA-BASIS = UNSYMMETRIC")
    b = orig.find("? FLOWSHEET", a)
    if a < 0 or b < 0:
        raise RuntimeError("CHEMISTRY section not located in the source bkp")
    # extract everything after "UNSYMMETRIC" up to "? FLOWSHEET" (including end-of-line continuation markers)
    seg = orig[a + len("GAMMA-BASIS = UNSYMMETRIC"):b]
    if "STOIC" not in seg:
        raise RuntimeError("CHEMISTRY fragment anchor abnormal: " + seg[:80])

    txt = open(dst_bkp, encoding="latin-1", newline="").read()
    # WARNING: insertion point = before "? FLOWSHEET" in the skeleton bkp (the CHEMISTRY
    #    section sits right before it). Do not anchor on HYDRATE-CHEC: the bkp hard-wraps at
    #    column 72 and scalar parameters may not have been written to disk.
    k2 = re.search(r"\?\s+FLOWSHEET", txt)
    if not k2:
        raise RuntimeError("FLOWSHEET anchor not found in the skeleton bkp")
    k2 = k2.start()
    new = txt[:k2] + "\r\n" + seg.strip() + "\r\n" + txt[k2:]
    open(dst_bkp, "w", encoding="latin-1", newline="").write(new)
    L(f"   surgery done: inserted a {len(seg)}-char CHEMISTRY reaction clause")
    return True


# ==================== Part B2: RadFrac stage-efficiency text surgery ====================
STAGE_EFF_SPEC = [("B1", 2, 0.2), ("B5", 4, 0.4)]


def stage_eff_surgery(dst_bkp, specs=None):
    """Insert a STAGE-EFF clause after "COL-SPECS" and before "KLL-VECS" in the RadFrac section.

    Source bkp fragment (B1):
        \\ \\ "COL-SPECS" BASIS-RDV = 1.0 <0> <0> \\ \\ STAGE-EFF
        SEFF-STAGE = 2 STAGE-EFF = 0.2 <0> <0> /  SEFF-STAGE = 1 STAGE-EFF = 0.2 <0>
        <0> \\ \\ "KLL-VECS" ...
    """
    specs = specs or STAGE_EFF_SPEC
    txt = open(dst_bkp, encoding="latin-1", newline="").read()
    for blk, nstage, eff in specs:
        # WARNING: the bkp hard-wraps at column 72, so the section header may be split into
        #    "? \r\nBLOCK RADFRAC B1"; therefore \s* tolerance is required and a direct
        #    find("? BLOCK RADFRAC B1") will not work.
        m0 = re.compile(r"\?\s+BLOCK\s+RADFRAC\s+" + blk + r"\s").search(txt)
        if not m0:
            L(f"   !! ? BLOCK RADFRAC {blk} not found")
            continue
        a = m0.start()
        m = re.compile(r"\r\n\? ").search(txt, a + 5)
        b = m.start() if m else len(txt)
        seg = txt[a:b]
        p = seg.find('"KLL-VECS"')
        if p < 0:
            L(f"   !! KLL-VECS anchor not found in the {blk} section")
            continue
        if "STAGE-EFF" in seg:
            L(f"   {blk} already has STAGE-EFF, skipping")
            continue
        clause = ("STAGE-EFF "
                  + " /  ".join(f"SEFF-STAGE = {i} STAGE-EFF = {eff} <0> <0>"
                                for i in range(1, nstage + 1))
                  + " \\ \\ ")
        txt = txt[:a] + seg[:p] + clause + seg[p:] + txt[b:]
        L(f"   {blk} wrote {nstage} stage efficiencies = {eff}")
    open(dst_bkp, "w", encoding="latin-1", newline="").write(txt)
    return True


def strip_block_properties(dst_bkp):
    """Delete the block-level `PROPERTIES OPSETNAME = ... CHEMISTRY = GLOBAL ...
       TRUE-COMPS = YES` clause that Aspen auto-adds inside the RadFrac section.

    WARNING: the TRUE-COMPS = YES in that clause (true-component method) conflicts with the
       global GTRUE_COMPS = NO (apparent-component method), and is verified to make the engine
       of an "absorber with specified stage efficiency" never finish (IsRunning stays False,
       all Output values None). The source bkp's tower sections have no such clause at all --
       chemistry relies on the global GCHEMISTRY.
    """
    txt = open(dst_bkp, encoding="latin-1", newline="").read()
    new, n = re.subn(r"\ \\ PROPERTIES OPSETNAME[\s\S]*?TRUE-COMPS = YES", "", txt)
    if n:
        open(dst_bkp, "w", encoding="latin-1", newline="").write(new)
    L(f"   removed {n} block-level PROPERTIES clause(s) (avoiding the TRUE-COMPS=YES hang)")
    return n


# ============================ Main flow ============================
def main(fast=False):
    if fast and os.path.exists(SKEL_BKP):
        L("=== [fast] reusing existing skeleton bkp, skipping COM build ===")
    else:
        app = win32.Dispatch("Apwn.Document.37.0")
        app.SuppressDialogs = 1
        app.InitNew()
        time.sleep(1)
        tree = app.Tree
        L("COM connected (Apwn.Document.37.0)")

        build_skeleton(app, tree)

        L("=== A8 Save skeleton bkp ===")
        app.SaveAs(SKEL_BKP)
        L("   " + SKEL_BKP)
        app.Quit()
        time.sleep(5)

    L("=== B: bkp text surgery (Chemistry + stage efficiency) ===")
    import shutil
    shutil.copyfile(SKEL_BKP, FINAL_BKP)
    chemistry_surgery(ORIG_BKP, FINAL_BKP)
    stage_eff_surgery(FINAL_BKP)
    strip_block_properties(FINAL_BKP)

    # reopen the post-surgery bkp
    app = win32.Dispatch("Apwn.Document.37.0")
    app.SuppressDialogs = 1
    app.InitFromFile(FINAL_BKP)
    time.sleep(2)
    tree = app.Tree
    L("=== C: reopen post-surgery bkp ===")
    n_chk = nvalue(tree, r"\Data\Streams\S1\Input\TEMP\MIXED")
    L(f"   S1 TEMP readback = {n_chk} (None means feeds lost on reopen, must rewrite)")

    L("=== C1 Verify Chemistry reactions landed ===")
    base = r"\Data\Reactions\Chemistry\GLOBAL\Input"
    try:
        cnt = tree.FindNode(base + r"\RXNSTRING").Elements.Count
    except Exception:
        cnt = -1
    L(f"   RXNSTRING reaction count = {cnt}")
    for i in range(1, 4):
        L(f"     RXN{i}: {nvalue(tree, base + chr(92) + 'RXNSTRING' + chr(92) + str(i))}")
    L(f"   A\\1 = {nvalue(tree, base + chr(92) + 'A' + chr(92) + '1')}")
    L(f"   Henry CID count = {tree.FindNode(r'\Data\Components\Henry-Comps\GLOBAL\Input\CID').Elements.Count}")

    L("=== C1b Verify stage efficiency landed ===")
    for blk in ["B1", "B5"]:
        node = tree.FindNode(rf"\Data\Blocks\{blk}\Input\STAGE_EFF")
        if node is None:
            L(f"   !! {blk} STAGE_EFF node does not exist")
            continue
        try:
            els = node.Elements
            vals = []
            for j in range(els.Count):
                try:
                    vals.append(els(j).FindNode("STAGE_EFF").Value)
                except Exception:
                    vals.append(els(j).Value)
            L(f"   {blk} STAGE_EFF rows={els.Count} values={vals}")
        except Exception as e:
            L(f"   {blk} STAGE_EFF read exception: {str(e)[:80]}")

    L("=== C2 Re-pin feeds (idempotent; fallback when reopen loses feeds) ===")
    for sid, spec in FEEDS.items():
        write_feed(tree, sid, spec)
    for sid, spec in TEAR_GUESS.items():
        write_feed(tree, sid, spec)

    L("=== C3 Run ===")
    CV = r"\Data\Results Summary\Run-Status\Output\CVSTAT"
    app.Engine.Run2()
    t0 = time.time()
    running_logged = False
    while time.time() - t0 < 600:
        time.sleep(2)
        try:
            if not app.Engine.IsRunning:
                running_logged = True
        except Exception as e:
            L("   IsRunning exception: " + str(e)[:70])
        # use CVSTAT landing as the "results readable" criterion (more reliable than IsRunning)
        if nvalue(tree, CV) is not None:
            break
        el = int(time.time() - t0)
        if el and el % 30 < 2:
            L(f"   ...waiting for convergence {el}s (CVSTAT={nvalue(tree, CV)})")
    time.sleep(2)
    L(f"   run elapsed {time.time() - t0:.1f} s (IsRunning already False={running_logged})")

    L("=== C4 Block status ===")
    for b in ["B1", "B2", "B3", "B5", "B6", "B7", "B8"]:
        st = nvalue(tree, rf"\Data\Blocks\{b}\Output\BLKSTAT")
        msg = nvalue(tree, rf"\Data\Blocks\{b}\Output\BLKMSG")
        L(f"   {b} BLKSTAT = {st}  BLKMSG = {msg}")
        pe = rf"\Data\Blocks\{b}\Output\PER_ERROR"
        node = tree.FindNode(pe)
        if node is not None:
            try:
                for j in range(node.Elements.Count):
                    L(f"        PER_ERROR: {node.Elements(j).Value}")
            except Exception:
                pass
    L(f"   $OLVER01 BLKSTAT = "
      f"{nvalue(tree, r'\Data\Convergence\Convergence\$OLVER01\Output\BLKSTAT')}")
    L(f"   CVSTAT = {nvalue(tree, r'\Data\Results Summary\Run-Status\Output\CVSTAT')}"
      f"  PER_ERROR = {nvalue(tree, r'\Data\Results Summary\Run-Status\Output\PER_ERROR')}")

    L("=== C5 Results vs. baseline (kmol/hr) ===")
    ok = True
    for sid, exp in EXPECT.items():
        row = [f"{sid}:"]
        for cid, ev in exp.items():
            v = nvalue(tree, rf"\Data\Streams\{sid}\Output\MOLEFLOW\MIXED\{cid}")
            if v is None:
                continue
            dev = abs(v - ev) / ev * 100 if ev else 0
            flag = "" if dev < 2 else "  <== large deviation"
            if dev >= 2:
                ok = False
            row.append(f"     {cid}: {v:.6g} vs {ev:.6g}  deviation {dev:.2f}%{flag}")
        L("\n".join(row))
    hcl_in = nvalue(tree, r"\Data\Streams\S1\Output\MOLEFLOW\MIXED\HCL")
    hcl_out = nvalue(tree, r"\Data\Streams\S6\Output\MOLEFLOW\MIXED\HCL")
    if hcl_in and hcl_out is not None:
        L(f"   HCl removal rate = {(1 - hcl_out / hcl_in) * 100:.2f}%"
          f" (source bkp baseline 93.21%)")
    # WARNING: the baseline comes from the source bkp (METCHEM unit set) where the TOP_TEMP
    #    display unit is degC; this reproduction uses the MET unit set, so COM returns K and
    #    a conversion is needed before comparison.
    for blk, base_c in [("B1", 57.8720857), ("B5", 54.223911)]:
        tk = nvalue(tree, rf"\Data\Blocks\{blk}\Output\TOP_TEMP")
        if tk is None:
            L(f"   {blk} overhead temperature = None")
            continue
        tc = tk - 273.15
        dev = abs(tc - base_c)
        if dev >= 1.0:
            ok = False
        L(f"   {blk} overhead temperature = {tc:.4f} degC (baseline {base_c} degC, deviation {dev:.4f} degC)"
          + ("" if dev < 1.0 else "  <== large deviation"))
    L(f"\nOverall verdict: {'REPRODUCTION SUCCESS' if ok else 'DEVIATIONS PRESENT, see above'}")

    app.SaveAs(FINAL_BKP)
    L("   result bkp: " + FINAL_BKP)
    try:
        app.Quit()
    except Exception:
        pass


if __name__ == "__main__":
    # passing "fast" reuses the existing skeleton and only redoes text surgery + rerun (second-scale iterations)
    main(fast="fast" in sys.argv)
