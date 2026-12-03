# -*- coding: utf-8 -*-
"""Case 2: Mixer -> FSplit -> Mult -> Dupl
PPT data (ethanol:water = 1:1 molar, NRTL):
- S1: 1 atm, 25 C, 1 kmol/h; S2: 5 atm, 25 C, 2 kmol/h; S3: 1 atm, 55 C, 3 kmol/h
- -> Mixer M1 mixes into one stream (solve for outlet temperature and pressure)
- -> FSplit FS1 splits into three streams, product fractions 1:4:5 (0.1/0.4/0.5), pressure default 0 (same as inlet)
- -> the 50% fraction stream S7 enters Mult ML1, scale factor 2
- -> Dupl DP1 duplicates into 3 streams, verify identical to inlet
"""
import json
import os
from common_aspen import (connect, setval, add_comps, add_stream, add_block,
                          port, set_feed, run_and_wait, blkstat, stream_res,
                          dump_node, export_bkp, OUTPUT_DIR)

COMPS = ["ETHANOL", "WATER"]

app = connect()
tree = app.Tree

# ---- Global ----
setval(tree, r"\Data\Setup\Global\Input\INSET", "MET")
setval(tree, r"\Data\Properties\Specifications\Input\GOPSETNAME", "NRTL")
add_comps(tree, COMPS)

# ---- Streams ----
for s in ("S1", "S2", "S3", "S4", "S5", "S6", "S7", "S8", "S9", "S10", "S11"):
    add_stream(tree, s)

# ---- Blocks ----
add_block(tree, "M1", "Mixer")
add_block(tree, "FS1", "FSplit")
add_block(tree, "ML1", "Mult")
add_block(tree, "DP1", "Dupl")

# ---- Ports ----
port(tree, "M1", "F(IN)", "S1")
port(tree, "M1", "F(IN)", "S2")
port(tree, "M1", "F(IN)", "S3")
port(tree, "M1", "P(OUT)", "S4")
port(tree, "FS1", "F(IN)", "S4")
port(tree, "FS1", "P(OUT)", "S5")
port(tree, "FS1", "P(OUT)", "S6")
port(tree, "FS1", "P(OUT)", "S7")
port(tree, "ML1", "F(IN)", "S7")
port(tree, "ML1", "P(OUT)", "S8")
port(tree, "DP1", "F(IN)", "S8")
port(tree, "DP1", "P(OUT)", "S9")
port(tree, "DP1", "P(OUT)", "S10")
port(tree, "DP1", "P(OUT)", "S11")

# ---- Feed (ethanol:water = 1:1 molar) ----
set_feed(tree, "S1", 298.15, 1.01325, {"ETHANOL": 0.5, "WATER": 0.5})
set_feed(tree, "S2", 298.15, 5.06625, {"ETHANOL": 1.0, "WATER": 1.0})   # 5 atm
set_feed(tree, "S3", 328.15, 1.01325, {"ETHANOL": 1.5, "WATER": 1.5})   # 55°C

# ---- Block inputs ----
setval(tree, r"\Data\Blocks\M1\Input\PRES", 1.01325)   # Mixer must be set (= lowest inlet pressure 1 atm, same as the PPT default-option result)
setval(tree, r"\Data\Blocks\ML1\Input\FACTOR", 2.0)    # Mult scale factor 2
# Dupl needs no parameters, but if a COM-created block has never had any input value written,
# the input check flags it "incomplete" (bit mask missing 0x40)
# -> explicitly write one default-value field to "touch" the block and it passes (measured fix)
setval(tree, r"\Data\Blocks\DP1\Input\FLOW_TOL", 0.36)
# FSplit: pressure default 0 (= same as inlet), no need to set; fractions 1:4:5 -> S5=0.1, S6=0.4, S7=remainder 0.5
fs_base = r"\Data\Blocks\FS1\Input\FRAC"
print("FRAC structure:", dump_node(tree, fs_base, 2))
setval(tree, fs_base + "\\S5", 0.1)
setval(tree, fs_base + "\\S6", 0.4)
print("FRAC after set:", dump_node(tree, fs_base, 2))

# ---- Run ----
run_and_wait(app)

blocks = ("M1", "FS1", "ML1", "DP1")
stats = {b: blkstat(tree, b) for b in blocks}
print("BLKSTAT:", stats)

# ---- Results ----
results = {"BLKSTAT": stats}
for s in ("S1", "S2", "S3", "S4", "S5", "S6", "S7", "S8", "S9", "S10", "S11"):
    results[s] = stream_res(tree, s, COMPS)
    print(s, json.dumps(results[s], ensure_ascii=False))

if any(v not in (0, "0") for v in stats.values()):
    try:
        print("NextIncomplete:", app.Engine.NextIncomplete(0))
    except Exception as e:
        print("NextIncomplete err:", e)

bkp = export_bkp(app, "case2_mixer_fsplit_mult_dupl.bkp")
print("SAVED:", bkp)

os.makedirs(OUTPUT_DIR, exist_ok=True)
with open(os.path.join(OUTPUT_DIR, "case2_results.json"), "w", encoding="utf-8") as f:
    json.dump(results, f, ensure_ascii=False, indent=1)

app.Quit()
print("CASE2 DONE")
