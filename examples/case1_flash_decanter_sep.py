# -*- coding: utf-8 -*-
"""Case 1: Flash2 -> liquid-liquid decanter -> component separator (Sep)
PPT data:
- S1: methanol:water = 1:1 molar, 1 atm, 25 C, 1 kmol/h -> Flash2 F1: P=1 atm, T=75 C
- Flash2 liquid S3 + toluene S4 (1 atm, 25 C, 1 kmol/h) -> Mixer MX1 -> S9
- -> Decanter DEC1: 1 atm, 30 C, no key component specified, separation efficiency toluene=0.95 -> S5 (first liquid) S6 (second liquid)
- S5 -> Sep SEP1: S7 takes 99% of feed methanol, 5% water, 0% toluene (S8 is the remainder), flash default
- Property method UNIQUAC
"""
import json
import os
import time
from common_aspen import (connect, setval, getval, add_comps, add_stream, add_block,
                          port, set_feed, run_and_wait, blkstat, stream_res,
                          dump_node, export_bkp, OUTPUT_DIR)

COMPS = ["METHANOL", "WATER", "TOLUENE"]

app = connect()
tree = app.Tree

# ---- Global: unit set + property method + components ----
setval(tree, r"\Data\Setup\Global\Input\INSET", "MET")
setval(tree, r"\Data\Properties\Specifications\Input\GOPSETNAME", "UNIQUAC")
add_comps(tree, COMPS)

# ---- Streams ----
for s in ("S1", "S2", "S3", "S4", "S9", "S5", "S6", "S7", "S8"):
    add_stream(tree, s)

# ---- Blocks ----
add_block(tree, "F1", "Flash2")
add_block(tree, "MX1", "Mixer")
add_block(tree, "DEC1", "Decanter")
add_block(tree, "SEP1", "Sep")

# ---- Port connections ----
port(tree, "F1", "F(IN)", "S1")
port(tree, "F1", "V(OUT)", "S2")
port(tree, "F1", "L(OUT)", "S3")
port(tree, "MX1", "F(IN)", "S3")
port(tree, "MX1", "F(IN)", "S4")
port(tree, "MX1", "P(OUT)", "S9")
port(tree, "DEC1", "F(IN)", "S9")
port(tree, "DEC1", "L1(OUT)", "S5")
port(tree, "DEC1", "L2(OUT)", "S6")
port(tree, "SEP1", "F(IN)", "S5")
port(tree, "SEP1", "P(OUT)", "S7")
port(tree, "SEP1", "P(OUT)", "S8")

# ---- Feed (TEMP=K, PRES=atm, FLOW=kmol/h) ----
set_feed(tree, "S1", 298.15, 1.01325, {"METHANOL": 0.5, "WATER": 0.5})
set_feed(tree, "S4", 298.15, 1.01325, {"TOLUENE": 1.0})

# ---- Block inputs ----
setval(tree, r"\Data\Blocks\F1\Input\TEMP", 348.15)     # 75°C
setval(tree, r"\Data\Blocks\F1\Input\PRES", 1.01325)    # 1 atm
setval(tree, r"\Data\Blocks\MX1\Input\PRES", 1.01325)   # Mixer must be set (default 0 fails input check)
setval(tree, r"\Data\Blocks\DEC1\Input\TEMP", 303.15)   # 30°C
setval(tree, r"\Data\Blocks\DEC1\Input\PRES", 1.01325)
setval(tree, r"\Data\Blocks\DEC1\Input\EFFIC\TOLUENE", 0.95)  # Separation efficiency: toluene 0.95

# ---- Sep split fractions (measured structure: FRACS\<outlet stream>\<substream>\<component> = fraction of that component going to outlet 1) ----
fracs = {"METHANOL": 0.99, "WATER": 0.05, "TOLUENE": 0.0}
fr_base = r"\Data\Blocks\SEP1\Input\FRACS"
print("FRACS structure:", dump_node(tree, fr_base, 3))
for cid, frac in fracs.items():
    setval(tree, "%s\\S7\\MIXED\\%s" % (fr_base, cid), frac)
    time.sleep(0.2)
print("FRACS after set:", dump_node(tree, fr_base, 4))

# ---- Run ----
run_and_wait(app)

stats = {b: blkstat(tree, b) for b in ("F1", "MX1", "DEC1", "SEP1")}
print("BLKSTAT:", stats)

# ---- Results ----
results = {"BLKSTAT": stats}
for s in ("S1", "S2", "S3", "S4", "S9", "S5", "S6", "S7", "S8"):
    results[s] = stream_res(tree, s, COMPS)
    print(s, json.dumps(results[s], ensure_ascii=False))

# Completeness diagnostics (if any block failed)
if any(v not in (0, "0") for v in stats.values()):
    try:
        print("NextIncomplete:", app.Engine.NextIncomplete(0))
    except Exception as e:
        print("NextIncomplete err:", e)

bkp = export_bkp(app, "case1_flash_decanter_sep.bkp")
print("SAVED:", bkp)

os.makedirs(OUTPUT_DIR, exist_ok=True)
with open(os.path.join(OUTPUT_DIR, "case1_results.json"), "w", encoding="utf-8") as f:
    json.dump(results, f, ensure_ascii=False, indent=1)

app.Quit()
print("CASE1 DONE")
