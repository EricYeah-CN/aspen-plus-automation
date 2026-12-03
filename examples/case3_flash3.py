# -*- coding: utf-8 -*-
"""Case 3: three-phase flash Flash3
PPT data:
- Feed S1: methanol 20 wt% + water 30 wt% + toluene 50 wt%, 1000 kg/h, 40 C, 1 bar
- Flash3 B1: T=72 C, no pressure drop (outlet pressure = inlet pressure = 1 bar), no key components
- Property method UNIQUAC
Mass flows are converted to molar flows using databank molecular weights (MET component molar-flow input convention).
"""
import json
import os
from common_aspen import (connect, setval, getval, add_comps, add_stream, add_block,
                          port, set_feed, run_and_wait, blkstat, stream_res,
                          dump_node, export_bkp, OUTPUT_DIR)

COMPS = ["METHANOL", "WATER", "TOLUENE"]
MW = {"METHANOL": 32.04286, "WATER": 18.01528, "TOLUENE": 92.14097}  # kg/kmol

# mass fraction -> molar flow (kmol/h)
MASS_FRACS = {"METHANOL": 0.20, "WATER": 0.30, "TOLUENE": 0.50}
TOTAL_KGH = 1000.0
comp_flows = {c: round(MASS_FRACS[c] * TOTAL_KGH / MW[c], 4) for c in COMPS}
print("mass(kg/h):", {c: round(MASS_FRACS[c] * TOTAL_KGH, 1) for c in COMPS})
print("mole flows(kmol/h):", comp_flows)

app = connect()
tree = app.Tree

# ---- global ----
setval(tree, r"\Data\Setup\Global\Input\INSET", "MET")
setval(tree, r"\Data\Properties\Specifications\Input\GOPSETNAME", "UNIQUAC")
add_comps(tree, COMPS)

# ---- streams (S1 feed + S2 vapor + S3 first liquid + S4 second liquid) ----
for s in ("S1", "S2", "S3", "S4"):
    add_stream(tree, s)

# ---- block ----
add_block(tree, "B1", "Flash3")

# ---- ports (probed empirically: F(IN)/HS(IN)/V(OUT)/L1(OUT)/L2(OUT)/HS(OUT)) ----
# WARNING: Do not connect the HS(IN) heat stream: once a heat stream is connected the engine switches to heat flow as the spec (0 duty = adiabatic),
#    and the TEMP/PRES specs are ignored (measured: outlet 44.96 C != spec 72 C, Q=0). No heat stream = TP spec + QNET read-back.
port(tree, "B1", "F(IN)", "S1")
port(tree, "B1", "V(OUT)", "S2")
port(tree, "B1", "L1(OUT)", "S3")
port(tree, "B1", "L2(OUT)", "S4")

# ---- feed: 40 C = 313.15 K, 1 bar = 0.986923 atm ----
set_feed(tree, "S1", 313.15, 0.986923, comp_flows)

# ---- Flash3 input: 72 C, outlet pressure = 1 bar (no pressure drop), second liquid phase components auto-determined ----
setval(tree, r"\Data\Blocks\B1\Input\TEMP", 345.15)      # 72 C -> K
setval(tree, r"\Data\Blocks\B1\Input\PRES", 0.986923)    # 1 bar -> atm (same pressure as feed = zero pressure drop)
print("L2_COMP_MODE:", getval(tree, r"\Data\Blocks\B1\Input\L2_COMP_MODE"))  # should be AUTO

# ---- run ----
run_and_wait(app)

stats = {b: blkstat(tree, b) for b in ("B1",)}
print("BLKSTAT:", stats)

# ---- results ----
results = {"BLKSTAT": stats, "mole_flows_in": comp_flows}
for s in ("S1", "S2", "S3", "S4"):
    results[s] = stream_res(tree, s, COMPS)
    print(s, json.dumps(results[s], ensure_ascii=False))

# block attached heat duty QNET (cal/s -> kW)
q = getval(tree, r"\Data\Blocks\B1\Output\QNET")
if q is not None:
    results["B1_duty_kW"] = round(q * 4.1868 / 1000.0, 2)
    print("B1 duty kW:", results["B1_duty_kW"])

if any(v not in (0, "0") for v in stats.values()):
    print("B1 Input dump:", dump_node(tree, r"\Data\Blocks\B1\Input", 1))

bkp = export_bkp(app, "case3_flash3.bkp")
print("SAVED:", bkp)

os.makedirs(OUTPUT_DIR, exist_ok=True)
with open(os.path.join(OUTPUT_DIR, "case3_results.json"), "w", encoding="utf-8") as f:
    json.dump(results, f, ensure_ascii=False, indent=1)

app.Quit()
print("CASE3 DONE")
