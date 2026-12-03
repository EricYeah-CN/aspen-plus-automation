# -*- coding: utf-8 -*-
r"""Aspen Plus V11 quick template: mix -> heat -> distill -> cool -> cooling crystallization -> filter -> mother-liquor recycle (all 7 blocks converged)
Verified against: benzoic-acid wastewater recovery (FEED 5000 kg/h 5wt% benzoic acid, 25 degC ambient + 1 kg/h solid seed),
         M1 Mixer -> H1 Heater(80 degC) -> B1 RadFrac(15 stages/total condenser/D=200 kmol/h/RR=2)
         -> H2 Heater(30 degC) -> CR1 Crystallizer(30 degC salt-equilibrium crystallization) -> F1 CFuge(98% solid/90% liquid)
         -> SP1 FSplit(80% mother liquor recycled to M1, 20% PURGE). All 7 blocks BLKSTAT=0, crystals 245.18 kg/h,
         mother liquor 0.418% = solubility at 30 degC, RREC recycle convergence deviation 0.025%. Total run about 13 s.
Usage: just edit the OUT / COMPONENTS / MW / FEED / RREC / CRYST config sections to reuse (any solute-solvent-solid ternary system).
Core mechanism (recipes §17 four elements, all required): (1) solid component BENZSOL(TYPE=SOLID) (2) feed contains a CISOLID substream (seed)
         (3) Chemistry C-1 salt equilibrium (conventional component <-> solid component) (4) Crystallizer dual STOIC (generation term set via COM + consumption term injected via bkp).
Key pitfalls (recipes §17/§18): TEMP input for streams/Heater/Mixer = K; **Crystallizer block TEMP = degC (the only exception)**;
         after injecting the consumption term you must reopen the bkp and **rewrite the feed** (reopening loses all stream data, block settings are retained);
         Mixer must set Input\PRES (the default 0.0 causes a silent input-check failure).
Dependency: pywin32. Whole run about 13~20 s.
"""
import json
import os
import re
import sys
import time
import traceback

import pythoncom
import win32com.client as w32

# ================= Configurable parameters =================
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
from _paths import outputs_root                # noqa: E402  (stdlib only)
from common_aspen import table_row, table_fill, table_open   # noqa: E402  (v3.7.0 verified writes)
# runtime artifacts go OUTSIDE the skill; auto-created, never committed
OUT = os.path.join(outputs_root(), "crystallizer_recycle")
os.makedirs(OUT, exist_ok=True)
# Components: solvent (heavy) / solute (conventional) / solid (crystallization product); solid TYPE=SOLID, DBNAME1 uses the same property database name
COMPONENTS = ("WATER", "BENZOIC", "BENZSOL")   # any order
SOLID_CID, SOLUTE_CID, SOLVENT_CID = "BENZSOL", "BENZOIC", "WATER"
DBNAME_SOLID = "BENZOIC-ACID"           # solid-phase property database name (usually = solute database name)
MW = {"BENZOIC": 122.123, "BENZSOL": 122.123, "WATER": 18.01528}   # database molecular weight kg/kmol
P = 1.01325                             # bar / atm (ambient)

# Feed stream: T_K=temperature K (25 degC->298.15), MIXED={component: kg/h}, CISOLID={solid component: kg/h} (seed)
FEED = {"T_K": 298.15, "P_bar": P,
        "MIXED": {SOLUTE_CID: 250.0, SOLVENT_CID: 4750.0},   # 5 wt% benzoic acid aqueous solution
        "CISOLID": {SOLID_CID: 1.0}}                         # 1 kg/h seed ("the solid fraction is generated at the time of material input")
# Recycle mother liquor RREC initial value (tear stream): estimated from saturated mother liquor at the crystallization temperature, e.g. benzoic acid solubility at 30 degC = 0.0042 g/g water
RREC = {"T_K": 303.15, "P_bar": P,
        "MIXED": {SOLUTE_CID: 12.4, SOLVENT_CID: 2950.0},
        "CISOLID": {SOLID_CID: 0.0}}

# Crystallizer operating parameters
CRYST = {"TEMP_C": 30.0,                 # WARNING: degC, not K! (the only exception)
         "SOLUB_DATA": [(10, 0.0021), (20, 0.0029), (30, 0.0042),
                        (40, 0.0055), (50, 0.0075), (60, 0.0116)],  # (degC, g/g solvent)
         "SOLID_SPLIT": 0.98,            # CFuge 98% of solids to cake (CRYST)
         "FLUID_SPLIT": 0.90,            # CFuge 90% of liquid to filtrate (MOTH) -- note this is the "filtrate" side
         "RREC_FRAC": 0.8}               # FSplit 80% of mother liquor recycled

# Column specs (when the material balance dominates, fix BASIS_D directly, see recipes §9)
COLUMN = {"NSTAGE": 15, "FEED_STAGE": 8, "BASIS_D": 200.0, "RR": 2.0, "PRES": P}

RAW = OUT + r"\cryst_raw.bkp"           # before injection (saved directly by COM)
NEW = OUT + r"\cryst.bkp"               # after injection (inject consumption term as text, then reopen and run)


def setv(tree, path, v, must=True):
    n = tree.FindNode(path)
    if n is None:
        if must: raise RuntimeError("[NO NODE] %s" % path)
        return None
    try:
        n.Value = v; return v
    except Exception as e:
        if must: raise
        return None


def val(tree, path):
    try:
        n = tree.FindNode(path)
        return n.Value if n is not None else None
    except Exception:
        return None


def dump(tree, base):
    n = tree.FindNode(base)
    if n is None: return None
    names = []
    try:
        els = n.Elements
        for i in range(els.Count): names.append(els(i).Name)
    except Exception: pass
    return names


def connect(tree, block, port, stream):
    path = r"\Data\Blocks\%s\Ports\%s" % (block, port)
    n = tree.FindNode(path)
    if n is None:
        raise RuntimeError("NO PORT %s for %s; actual: %s" % (port, block, dump(tree, r"\Data\Blocks\%s\Ports" % block)))
    n.Elements.Add(stream)


def feed_stream(tree, s, d):
    """Write the stream feed: temperature K / pressure bar / flow kg/h (both the MIXED and CISOLID substreams)"""
    setv(tree, r"\Data\Streams\%s\Input\TEMP\MIXED" % s, d["T_K"])
    setv(tree, r"\Data\Streams\%s\Input\PRES\MIXED" % s, d["P_bar"])
    for cid, kg in d["MIXED"].items():
        setv(tree, r"\Data\Streams\%s\Input\FLOW\MIXED\%s" % (s, cid), round(kg / MW[cid], 6))
    for cid, kg in d["CISOLID"].items():
        setv(tree, r"\Data\Streams\%s\Input\FLOW\CISOLID\%s" % (s, cid), round(kg / MW[cid], 6))


def build_com():
    """Stage 1: COM builds the entire structure (components/salt equilibrium/streams/blocks/connections/feed/parameters), save RAW bkp"""
    pythoncom.CoInitialize()
    app = w32.DispatchEx("Apwn.Document")
    app.InitNew(); app.SuppressDialogs = 1
    tree = app.Tree

    # Global: MET unit set + NRTL + global substream type MIXCISLD (contains the MIXED + CISOLID substreams)
    setv(tree, r"\Data\Setup\Global\Input\INSET", "MET")
    setv(tree, r"\Data\Properties\Specifications\Input\GOPSETNAME", "NRTL")
    setv(tree, r"\Data\Setup\Global\Input\SCLASS", "MIXCISLD")   # the only valid enums are MIXCISLD/MIXCIPSD

    # Component table (2-D table: InsertRow + SetLabel; write SOLID in the TYPE column for the solid component)
    tbl = tree.FindNode(r"\Data\Components\Specifications\Input\TYPE").Elements
    table_fill(tbl, COMPONENTS)   # v3.7.0: verified writes (was InsertRow + sleep 0.3 x2)
    setv(tree, r"\Data\Components\Specifications\Input\DBNAME1\%s" % SOLUTE_CID, DBNAME_SOLID)
    setv(tree, r"\Data\Components\Specifications\Input\DBNAME1\%s" % SOLID_CID, DBNAME_SOLID)
    setv(tree, r"\Data\Components\Specifications\Input\TYPE\%s" % SOLID_CID, "SOLID")

    # Chemistry C-1 salt equilibrium (equilibrium relation between conventional component SOLUTE <-> solid component SOLID)
    CI = r"\Data\Reactions\Chemistry\C-1\Input"
    tree.FindNode(r"\Data\Reactions\Chemistry").Elements.Add("C-1"); time.sleep(1)
    so = tree.FindNode(CI + r"\SALT_OPTION").Elements
    table_row(so, SOLID_CID)   # v3.7.0: verified write
    setv(tree, CI + r"\SALT_OPTION\%s" % SOLID_CID, "YES")
    sc = tree.FindNode(CI + r"\SALT_COEF").Elements
    table_open(sc)
    try: table_row(sc, SOLID_CID)   # v3.7.0: verified write
    except Exception: pass
    sc2 = tree.FindNode(CI + r"\SALT_COEF\%s" % SOLID_CID).Elements
    table_row(sc2, SOLUTE_CID)   # v3.7.0: verified write
    setv(tree, CI + r"\SALT_COEF\%s\%s" % (SOLID_CID, SOLUTE_CID), 1.0)

    # Streams (feed + recycle + intermediate + product)
    streams = ("FEED", "RREC", "MX", "MXH", "DIST", "BBOT", "CSUP",
               "SLURRY", "CRYST", "MOTH", "PURGE")
    for s in streams:
        tree.FindNode(r"\Data\Streams").Elements.Add(s + "!MATERIAL")

    # Blocks
    for blk in ("M1!Mixer", "H1!Heater", "B1!RadFrac", "H2!Heater",
                "CR1!Crystallizer", "F1!CFuge", "SP1!FSplit"):
        tree.FindNode(r"\Data\Blocks").Elements.Add(blk)
    time.sleep(1)

    # Port connections (use the port names as enumerated by dump_children, do not guess)
    connect(tree, "M1", "F(IN)", "FEED"); connect(tree, "M1", "F(IN)", "RREC")
    connect(tree, "M1", "P(OUT)", "MX")
    connect(tree, "H1", "F(IN)", "MX");  connect(tree, "H1", "P(OUT)", "MXH")
    connect(tree, "B1", "F(IN)", "MXH"); connect(tree, "B1", "LD(OUT)", "DIST")
    connect(tree, "B1", "B(OUT)", "BBOT")
    connect(tree, "H2", "F(IN)", "BBOT"); connect(tree, "H2", "P(OUT)", "CSUP")
    connect(tree, "CR1", "F(IN)", "CSUP"); connect(tree, "CR1", "P(OUT)", "SLURRY")
    connect(tree, "F1", "F(IN)", "SLURRY"); connect(tree, "F1", "P(OUT)", "CRYST")
    connect(tree, "F1", "L(OUT)", "MOTH")
    connect(tree, "SP1", "F(IN)", "MOTH")
    connect(tree, "SP1", "P(OUT)", "RREC"); connect(tree, "SP1", "P(OUT)", "PURGE")

    # Feed (temperature K!)
    feed_stream(tree, "FEED", FEED)
    feed_stream(tree, "RREC", RREC)

    # M1 Mixer: WARNING: PRES must be set (default 0.0 -> silent input-check failure with instant exit)
    setv(tree, r"\Data\Blocks\M1\Input\PRES", P)
    # H1: preheat to 80 degC (K!)
    setv(tree, r"\Data\Blocks\H1\Input\TEMP", 353.15)
    setv(tree, r"\Data\Blocks\H1\Input\PRES", P)
    # B1 RadFrac: fix the distillate molar flow + RR
    setv(tree, r"\Data\Blocks\B1\Input\NSTAGE", COLUMN["NSTAGE"])
    setv(tree, r"\Data\Blocks\B1\Input\CONDENSER", "TOTAL")
    setv(tree, r"\Data\Blocks\B1\Input\FEED_STAGE\MXH", COLUMN["FEED_STAGE"])
    setv(tree, r"\Data\Blocks\B1\Input\PRES1", COLUMN["PRES"])
    setv(tree, r"\Data\Blocks\B1\Input\BASIS_D", COLUMN["BASIS_D"])
    setv(tree, r"\Data\Blocks\B1\Input\BASIS_RR", COLUMN["RR"])
    setv(tree, r"\Data\Blocks\B1\Input\FLASH_MAXIT", 200)
    setv(tree, r"\Data\Blocks\B1\Input\FEED_CONVEN\MXH", "ON-STAGE")
    # H2: cool to 30 degC (K!)
    setv(tree, r"\Data\Blocks\H2\Input\TEMP", 303.15)
    setv(tree, r"\Data\Blocks\H2\Input\PRES", P)
    # CR1 Crystallizer: WARNING: TEMP unit is degC (the only exception)! Solubility table + CONC require SOLUB_CONCEN=RATIO x 1000
    setv(tree, r"\Data\Blocks\CR1\Input\TEMP", CRYST["TEMP_C"])
    setv(tree, r"\Data\Blocks\CR1\Input\PRES", P)
    setv(tree, r"\Data\Blocks\CR1\Input\MODE", "CRYSTALLIZE")
    setv(tree, r"\Data\Blocks\CR1\Input\SOL_METHOD", "SOLUBILITY")
    setv(tree, r"\Data\Blocks\CR1\Input\SOL_BASIS", "SOLVENT")
    setv(tree, r"\Data\Blocks\CR1\Input\SOL_TYPE", "RATIO")
    setv(tree, r"\Data\Blocks\CR1\Input\SOLVENT_CID", SOLVENT_CID)
    setv(tree, r"\Data\Blocks\CR1\Input\SOLUB", "CONC")
    setv(tree, r"\Data\Blocks\CR1\Input\CHEM_METHOD", "YES", must=False)
    setv(tree, r"\Data\Blocks\CR1\Input\SALT_IN", "YES", must=False)
    setv(tree, r"\Data\Blocks\CR1\Input\SALT_OUT", "YES", must=False)
    # Generation term of the dual STOIC (settable via COM): SOLID(CISOLID) +1
    setv(tree, r"\Data\Blocks\CR1\Input\STOIC_CID1\1", SOLID_CID)
    setv(tree, r"\Data\Blocks\CR1\Input\STOIC_SSID1\1", "CISOLID")
    setv(tree, r"\Data\Blocks\CR1\Input\COEF1\1", 1.0)
    setv(tree, r"\Data\Blocks\CR1\Input\SUBS_ATTR\SATTSUB", "CISOLID", must=False)
    # Solubility table: SOLUB_TEMP (degC) / SOLUB_RATIO (g/g solvent) / SOLUB_CONCEN (=RATIO x 1000 g/L)
    tt = tree.FindNode(r"\Data\Blocks\CR1\Input\SOLUB_TEMP").Elements
    tr = tree.FindNode(r"\Data\Blocks\CR1\Input\SOLUB_RATIO").Elements
    tc = tree.FindNode(r"\Data\Blocks\CR1\Input\SOLUB_CONCEN").Elements
    for _ in range(len(CRYST["SOLUB_DATA"]) - 1):
        for e in (tt, tr, tc):
            try: table_open(e, cap=0.15)   # v3.7.0: row opened, no blind sleep
            except Exception: pass
    for i, (t, s) in enumerate(CRYST["SOLUB_DATA"]):
        setv(tree, r"\Data\Blocks\CR1\Input\SOLUB_TEMP\#%d" % i, t)
        setv(tree, r"\Data\Blocks\CR1\Input\SOLUB_RATIO\#%d" % i, s)
        setv(tree, r"\Data\Blocks\CR1\Input\SOLUB_CONCEN\#%d" % i, round(s * 1000.0, 4), must=False)
    # F1 CFuge: SOLIDS-SEP (98% solids -> cake CRYST, 90% liquid -> filtrate MOTH)
    setv(tree, r"\Data\Blocks\F1\Input\TYPE", "SOLIDS-SEP")
    setv(tree, r"\Data\Blocks\F1\Input\SOLID_SPLIT", CRYST["SOLID_SPLIT"])
    setv(tree, r"\Data\Blocks\F1\Input\FLUID_SPLIT", CRYST["FLUID_SPLIT"])
    setv(tree, r"\Data\Blocks\F1\Input\PHASEP_OPT", "SPSL")
    # SP1 FSplit: 80% mother liquor recycled / 20% purge
    setv(tree, r"\Data\Blocks\SP1\Input\PRES1", P)
    setv(tree, r"\Data\Blocks\SP1\Input\FRAC\RREC", CRYST["RREC_FRAC"], must=False)

    app.SaveAs(RAW); app.Quit()
    print("Saved RAW:", RAW)


def inject():
    """Stage 2: inject the consumption term of the dual STOIC into the bkp text (no explicit COM node):
    SOLUTE(MIXED) -1 mol (+ generation term SOLID(CISOLID) +1 mol) to form the complete stoichiometry.
    Insert the corresponding line before STOIC1 REACNO1."""
    s = open(RAW, encoding='utf-8', errors='ignore').read()
    m = re.search(r'STOIC1\s*REACNO1', s, re.S)
    assert m, "STOIC1 not found, check whether the Crystallizer generation term was written"
    ins = (r'STOIC REACNO = 1 STOIC-CID = %s STOIC-SSID = MIXED COEF = -1. <0> <0> \ \ '
           % SOLUTE_CID)
    open(NEW, 'w', encoding='utf-8').write(s[:m.start()] + ins + s[m.start():])
    print("Injected consumption term (%s->MIXED COEF=-1) ->" % SOLUTE_CID, NEW)


def run_final():
    """Stage 3: reopen the injected bkp -> rewrite the feed (reopening loses all stream data) -> run -> read results"""
    pythoncom.CoInitialize()
    app = w32.DispatchEx("Apwn.Document")
    app.SuppressDialogs = 1
    app.InitFromArchive2(NEW)
    tree = app.Tree
    time.sleep(2)
    feed_stream(tree, "FEED", FEED)   # WARNING: after reopening you must rewrite the feed, otherwise stream TEMP/PRES/FLOW are all None
    feed_stream(tree, "RREC", RREC)

    conv = dump(tree, r"\Data\Convergence\Convergence")
    tear = dump(tree, r"\Data\Convergence\Tear")
    print("Convergence blocks:", conv, "| Tear:", tear)

    t0 = time.time()
    app.Run2()
    while True:
        try:
            if not app.Engine.IsRunning: break
        except Exception: break
        if time.time() - t0 > 420: print("Timeout"); break
        time.sleep(1)
    time.sleep(2)
    el = time.time() - t0
    print("\n=== run %.1f s ===" % el)

    res = {"run_elapsed_s": round(el, 1)}
    for b in ("M1", "H1", "B1", "H2", "CR1", "F1", "SP1"):
        res["BLKSTAT_%s" % b] = val(tree, r"\Data\Blocks\%s\Output\BLKSTAT" % b)
    print("BLKSTAT:", {b: res["BLKSTAT_%s" % b] for b in ("M1", "H1", "B1", "H2", "CR1", "F1", "SP1")})

    def stream_summary(s):
        d = {}
        subs = dump(tree, r"\Data\Streams\%s\Output\MASSFLMX" % s) or ["MIXED"]
        for sub in subs:
            tot = val(tree, r"\Data\Streams\%s\Output\MASSFLMX\%s" % (s, sub))
            d["kg_h_%s" % sub] = round(tot, 3) if tot is not None else None
            for cid in COMPONENTS:
                w = val(tree, r"\Data\Streams\%s\Output\MASSFRAC\%s\%s" % (s, sub, cid))
                if w is not None:
                    d["w%s_%s" % (cid, sub)] = round(w, 6)
                    if tot is not None:
                        d["kg_h_%s_%s" % (cid, sub)] = round(tot * w, 3)
        d["T_out"] = val(tree, r"\Data\Streams\%s\Output\TEMP_OUT\MIXED" % s)
        return d

    for s in ("FEED", "MX", "MXH", "DIST", "BBOT", "CSUP", "SLURRY",
              "CRYST", "MOTH", "RREC", "PURGE"):
        res[s] = stream_summary(s)
        print("== %s" % s, {k: v for k, v in res[s].items()})

    # Heat duty cal/s -> kW (WARNING: Chemistry salt equilibrium contaminates the QNET of H1/CR1, see recipes §18)
    for b in ("H1", "H2", "CR1", "B1"):
        q = val(tree, r"\Data\Blocks\%s\Output\QNET" % b)
        res["QNET_%s_kW" % b] = round(q * 4.1868 / 1000.0, 2) if q is not None else None
        print("QNET %s = %s kW" % (b, res["QNET_%s_kW" % b]))

    # B1 condenser/reboiler duty (OK, not contaminated by enthalpy, can be trusted directly; unit cal/s)
    for p in ("COND_DUTY", "REB_DUTY", "TOP_TEMP", "BOTTOM_TEMP"):
        v = val(tree, r"\Data\Blocks\B1\Output\%s" % p)
        res["B1_%s" % p] = v
        print("B1 %s = %r" % (p, v))
    for p, unit in (("COND_DUTY", 4.1868 / 1000.0), ("REB_DUTY", 4.1868 / 1000.0)):
        v = res["B1_%s" % p]
        if v is not None:
            res["B1_%s_kW" % p] = round(v * unit, 1)
            print("B1 %s = %.1f kW" % (p, res["B1_%s_kW" % p]))

    # Convergence block status ($OLVER01 is auto-created; BLKSTAT=0 means converged)
    for c in (conv or []):
        res["CONV_STAT_%s" % c] = val(tree, r"\Data\Convergence\Convergence\%s\Output\BLKSTAT" % c)
        print("Convergence block %s BLKSTAT = %r" % (c, res["CONV_STAT_%s" % c]))

    try:
        app.SaveAs(OUT + r"\cryst_final.apw")
        app.SaveAs(OUT + r"\cryst_final.bkp")
        print("Saved final model")
    except Exception as e:
        print("Save failed:", str(e)[:100])

    with open(OUT + r"\cryst_results.json", "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1, default=str)
    app.Quit()
    return res


if __name__ == "__main__":
    try:
        build_com(); inject(); run_final()
    except Exception:
        traceback.print_exc()
