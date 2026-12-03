# -*- coding: utf-8 -*-
r"""Aspen Plus V11 quick template: multiple feeds + Mixer blending + RadFrac distillation, dual purity achieved
Verified against: methanol-water two-feed case (S1 5000 kg/h 1:2 + S2 3000 kg/h 1:3, 40 degC ambient) -> M1 -> B1,
         35 stages / RR 2.0, both purities met on the first case (distillate methanol 99.997%, bottoms water 99.879%, total run 12 s).
Usage: just edit the COMPONENTS / FEEDS / COLUMN / PURITY sections to reuse (any number of feeds, any dual-purity targets).
Core strategy (recipes §9, one of three attainment strategies): dual purity + no azeotrope => the material balance fixes D* + spare stages/reflux ratio, escalating through cases.
Key pitfalls (recipes §4.4/§14/§15): Mixer must set Input\PRES (the default 0.0 causes a silent input-check failure);
         under the MET unit set the stream temperature is read in K; an instant engine exit = input-check failure (not non-convergence).
Dependency: pywin32. Whole run about 12~40 s (a single case takes ~12 s).
"""
import json
import os
import sys
import time

import pythoncom
import win32com.client

# ================= Configurable parameters =================
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
from _paths import outputs_root                # noqa: E402  (stdlib only)
from common_aspen import table_fill   # noqa: E402  (v3.7.0 verified writes)
# runtime artifacts go OUTSIDE the skill; auto-created, never committed
OUT = os.path.join(outputs_root(), "mixer_radfrac_double_purity")
os.makedirs(OUT, exist_ok=True)
COMPONENTS = ("METHANOL", "WATER")      # component IDs (light component first, heavy after)
LIGHT, HEAVY = COMPONENTS               # light component = distillate target, heavy component = bottoms target
MW = {"METHANOL": 32.04186, "WATER": 18.01528, "ETHANOL": 46.06844}   # database molecular weights
P = 1.01325                             # bar (ambient)

# Feed list: each item = (stream name, temperature degC, pressure bar, {component: molar flow kmol/hr})
# Example: 5000 kg/h methanol:water=1:2 by mass -> MEOH=1666.67/32.04=52.02, H2O=3333.33/18.02=185.03
FEEDS = [
    ("S1", 40.0, P, {"METHANOL": 52.018, "WATER": 185.027}),
    ("S2", 40.0, P, {"METHANOL": 23.407, "WATER": 124.893}),
]
PURITY = 0.995                           # target purity for distillate and bottoms (mass fraction)
COLUMN = {"name": "B1", "pres": P, "condenser": "TOTAL",
          "mixer": "M1", "mix_out": "MIX"}

# Case escalation: [(NSTAGE, FEED_STAGE, RR), ...] -- stop as soon as a case attains the target
CASES = [(35, 18, 2.0), (45, 23, 3.0), (55, 28, 5.0)]


def setval(tree, path, value):
    node = tree.FindNode(path)
    if node is None:
        print("  [setval] NO NODE: %s" % path)
        return False
    try:
        node.Value = value
        return True
    except Exception as ex:
        print("  [setval] FAIL %s: %s" % (path, str(ex)[:120]))
        return False


def getval(tree, path):
    node = tree.FindNode(path)
    if node is None:
        return None
    try:
        return node.Value
    except Exception:
        return None


def dump_children(node, out):
    try:
        els = node.Elements
        for i in range(els.Count):
            try:
                out.append(str(els(i).Name))
            except Exception:
                out.append("?")
    except Exception:
        pass
    return out


def calc_D_star():
    """Dual-purity material balance fixes D* (kmol/hr):
    assuming the light component loss in the bottoms is ~0 and the heavy component loss in the distillate is ~0, then
      D_light = F_light_total; D_heavy = D_light*(1-w)/w*(MW_heavy/MW_light)
    Returns (D_kmol, D_kg). For this example 99.5/99.5 -> 2400.67 kg/h -> 75.20 kmol/h.
    """
    F_light = sum(f[3][LIGHT] for f in FEEDS)
    w = PURITY
    D_light = F_light
    D_heavy = D_light * (1.0 - w) / w * MW[HEAVY] / MW[LIGHT]
    D = D_light + D_heavy
    D_kg = D_light * MW[LIGHT] + D_heavy * MW[HEAVY]
    print("D* = %.2f kmol/h (%.1f kg/h)" % (D, D_kg))
    return D


def build(tree, D_set):
    setval(tree, r"\Data\Setup\Global\Input\INSET", "MET")
    setval(tree, r"\Data\Properties\Specifications\Input\GOPSETNAME", "NRTL")
    tbl = tree.FindNode(r"\Data\Components\Specifications\Input\TYPE").Elements
    table_fill(tbl, COMPONENTS)   # v3.7.0: verified writes (was InsertRow + sleep 0.4 x2)
    # Streams: N feeds + mixer outlet + distillate/bottoms
    streams = [f[0] for f in FEEDS] + [COLUMN["mix_out"], "D", "B"]
    for s in streams:
        tree.FindNode(r"\Data\Streams").Elements.Add("%s!MATERIAL" % s)
    # Mixer
    tree.FindNode(r"\Data\Blocks").Elements.Add("%s!Mixer" % COLUMN["mixer"])
    m = COLUMN["mixer"]
    for f in FEEDS:
        tree.FindNode(r"\Data\Blocks\%s\Ports\F(IN)" % m).Elements.Add(f[0])
    tree.FindNode(r"\Data\Blocks\%s\Ports\P(OUT)" % m).Elements.Add(COLUMN["mix_out"])
    # RadFrac
    b = COLUMN["name"]
    tree.FindNode(r"\Data\Blocks").Elements.Add("%s!RadFrac" % b)
    tree.FindNode(r"\Data\Blocks\%s\Ports\F(IN)" % b).Elements.Add(COLUMN["mix_out"])
    tree.FindNode(r"\Data\Blocks\%s\Ports\LD(OUT)" % b).Elements.Add("D")
    tree.FindNode(r"\Data\Blocks\%s\Ports\B(OUT)" % b).Elements.Add("B")
    # Feed definition (the three elements TEMP + PRES + per-component FLOW)
    for (s, t, p, flows) in FEEDS:
        setval(tree, r"\Data\Streams\%s\Input\TEMP\MIXED" % s, t)
        setval(tree, r"\Data\Streams\%s\Input\PRES\MIXED" % s, p)
        for cid, f in flows.items():
            setval(tree, r"\Data\Streams\%s\Input\FLOW\MIXED\%s" % (s, cid), f)
    # WARNING key pitfall: Mixer Input\PRES defaults to 0.0; if not set -> silent input-check failure (engine exits instantly, output tree not generated)
    setval(tree, r"\Data\Blocks\%s\Input\PRES" % m, P)
    # Column robustness (guards against DS/recalculation crashes, recommended even for a pure dual-purity flowsheet)
    setval(tree, r"\Data\Blocks\%s\Input\FLASH_MAXIT" % b, 200)
    for path, v in [
        (r"\Data\Blocks\%s\Input\CONDENSER" % b, COLUMN["condenser"]),
        (r"\Data\Blocks\%s\Input\PRES1" % b, COLUMN["pres"]),
        (r"\Data\Blocks\%s\Input\BASIS_D" % b, D_set),
        (r"\Data\Blocks\%s\Input\FEED_CONVEN\%s" % (b, COLUMN["mix_out"]), "ON-STAGE"),
    ]:
        setval(tree, path, v)


def run_case(app, tree, nstage, feed_stage, rr):
    b = COLUMN["name"]
    setval(tree, r"\Data\Blocks\%s\Input\NSTAGE" % b, nstage)
    setval(tree, r"\Data\Blocks\%s\Input\FEED_STAGE\%s" % (b, COLUMN["mix_out"]), feed_stage)
    setval(tree, r"\Data\Blocks\%s\Input\BASIS_RR" % b, rr)
    app.Run2()
    t0 = time.time()
    while True:
        try:
            if not app.Engine.IsRunning:
                break
        except Exception:
            break
        if time.time() - t0 > 180:
            break
        time.sleep(1)
    time.sleep(2)
    return {
        "nstage": nstage, "feed_stage": feed_stage, "rr": rr,
        "blkstat": getval(tree, r"\Data\Blocks\%s\Output\BLKSTAT" % b),
        "top_light_wt": getval(tree, r"\Data\Streams\D\Output\MASSFRAC\MIXED\%s" % LIGHT),
        "bot_heavy_wt": getval(tree, r"\Data\Streams\B\Output\MASSFRAC\MIXED\%s" % HEAVY),
        "T_top_K": getval(tree, r"\Data\Streams\D\Output\TEMP_OUT\MIXED"),
        "T_bot_K": getval(tree, r"\Data\Streams\B\Output\TEMP_OUT\MIXED"),
        "D_kmolh": getval(tree, r"\Data\Streams\D\Output\MOLEFLMX\MIXED"),
        "B_kmolh": getval(tree, r"\Data\Streams\B\Output\MOLEFLMX\MIXED"),
    }


def main():
    D_set = calc_D_star()
    pythoncom.CoInitialize()
    app = win32com.client.Dispatch("Apwn.Document")
    app.InitNew()
    try:
        app.SuppressDialogs = 1
    except Exception:
        pass
    tree = app.Tree
    build(tree, D_set)

    all_results = []
    ok = None
    for (n, fs, rr) in CASES:
        print(">>> RUN: N=%d feed=%d RR=%.1f" % (n, fs, rr))
        r = run_case(app, tree, n, fs, rr)
        all_results.append(r)
        print(json.dumps(r, ensure_ascii=False))
        top = r["top_light_wt"] or 0.0
        bot = r["bot_heavy_wt"] or 0.0
        if r["blkstat"] in (0, 1) and top >= PURITY and bot >= PURITY:
            ok = r
            print(">>> Both targets met (top %.4f%%, bottom %.4f%%)" % (top * 100, bot * 100))
            break

    try:
        app.SaveAs(OUT + r"\sim.apw")
        app.Export(1, OUT + r"\sim.bkp")
        print("saved apw/bkp")
    except Exception as ex:
        print("save fail:", str(ex)[:120])
    try:
        app.Quit()
    except Exception:
        pass

    with open(OUT + r"\results.json", "w", encoding="utf-8") as f:
        json.dump({"cases": all_results, "final": ok}, f, ensure_ascii=False, indent=1)
    print("FINAL:", json.dumps(ok, ensure_ascii=False) if ok else "NOT MET")


if __name__ == "__main__":
    main()
