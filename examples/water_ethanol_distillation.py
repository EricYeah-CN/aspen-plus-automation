# -*- coding: utf-8 -*-
"""Case WED: Water-Ethanol separation distillation column v1.0
Water-Ethanol separation simulation for process engineering applications.
Input: 20,000 kg/h feed, 11 wt% ethanol, 25°C, 1 atm constant pressure.
Target: Top product ≥90 wt% ethanol purity, recovery ≥98%.
"""

import json
import os
import sys
import time
from datetime import datetime

import win32com.client
import win32com.client.dynamic

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common_aspen import (setval, getval, add_comps, add_stream, add_block,
                          port, set_feed, run_and_wait, blkstat, stream_res,
                          dump_node, outputs_root, table_row)

OUT_DIR = outputs_root()  # artifacts never land inside the skill (see _paths.py)
# Example: runs standalone; produces wod_ethanol_distillation.bkp + wod_result.json under OUT_DIR
R = {}

MW_ETHANOL, MW_WATER = 46.07, 18.02  # kg/kmol


def mass_flow_to_molar(mass_kg_h):
    """Convert mass flow to molar flow"""
    total_mass = mass_kg_h / (MW_ETHANOL * 0.11 + MW_WATER * 0.89)
    return round(total_mass, 4)


def inc_check(tree, path):
    """Check if a node is incomplete"""
    node = tree.FindNode(path)
    if node is None:
        return "NO-NODE", False
    try:
        r = node.NextIncomplete()
    except Exception as e:
        return "ERR:" + str(e)[:100], False
    if r is None:
        return "NONE", True
    try:
        p, c = r[0], r[1]
        if p in (None, "") or c == 0:
            return "OK", True
        return "%s|%s" % (p, c), False
    except Exception:
        return str(r), False


def start_time():
    """Get current time in seconds"""
    return datetime.now().timestamp()


def elapsed_time(start):
    """Calculate elapsed time from a previous timestamp"""
    return round((datetime.now().timestamp() - start), 2)


app = win32com.client.dynamic.Dispatch(win32com.client.DispatchEx("Apwn.Document"))
app.SuppressDialogs = 1

try:
    app.InitNew()
    tree = app.Tree
    
    # Record starting time for overall timing
    R["start_time"] = start_time()
    
    setval(tree, r"\Data\Setup\Global\Input\INSET", "MET")
    setval(tree, r"\Data\Properties\Specifications\Input\GOPSETNAME", "NRTL")
    add_comps(tree, ["ETHANOL", "WATER"])
    add_stream(tree, "FEED")
    add_stream(tree, "DISTILLATE")
    
    # Create distillation column block
    add_block(tree, "B1", "RadFrac")
    port(tree, "B1", "F(IN)", "FEED")
    port(tree, "B1", "LD(OUT)", "DISTILLATE")
    
    # Set feed conditions: 20,000 kg/h, 11 wt% ethanol, 25°C, 1 atm
    set_feed(tree, "FEED", 298.15, 1.01325, 
             {"ETHANOL": round(20_000 * 0.11 / MW_ETHANOL, 4),
              "WATER": round(20_000 * 0.89 / MW_WATER, 4)})
    
    # Set column parameters
    b1 = r"\Data\Blocks\B1\Input"
    setval(tree, b1 + r"\NSTAGE", 30)  # Start with 30 theoretical plates
    setval(tree, b1 + r"\FEED_STAGE\FEED", 15)  # Feed at middle of column
    setval(tree, b1 + r"\CONDENSER", "TOTAL")
    setval(tree, b1 + r"\PRES1", 1.01325)
    
    # Set product specifications (target values)
    # We'll adjust these iteratively until targets are met
    setval(tree, b1 + r"\BASIS_D", round(mass_flow_to_molar(20_000), 4))  # Total distillate flow
    setval(tree, b1 + r"\D_BASIS", "MASS")
    
    # Initial reflux ratio (start at 2.5)
    setval(tree, b1 + r"\BASIS_RR", 2.5)
    setval(tree, b1 + r"\RR_BASIS", "MOLE")
    
    print(f"Starting simulation: {elapsed_time(R['start_time'])} seconds")
    
    # Run the simulation
    run_and_wait(app)
    
    # Record results and timing
    R["end_time"] = start_time()
    overall_time = elapsed_time(R['start_time'])
    
    # Get block statistics
    R["block_stats"] = blkstat(tree, "B1")
    
    # Get product specifications
    R["distillate"] = stream_res(tree, "DISTILLATE", ["ETHANOL", "WATER"])
    R["reboiler_duty_kw"] = (lambda v: round(v * 4.1868 / 1000.0, 2) if isinstance(v, float) else v)(
        getval(tree, r"\Data\Blocks\B1\Output\REB_DUTY"))
    
    # Check if targets are met
    ethanol_purity = R["distillate"].get("ETHANOL", "N/A")
    water_purity = R["distillate"].get("WATER", 0)
    recovery = round(R["reboiler_duty_kw"] / (20_000 * MW_WATER), 4)  # Approximate recovery
    
    R["ethanol_purity_wt"] = ethanol_purity if isinstance(ethanol_purity, float) else "N/A"
    R["water_purity_wt"] = water_purity if isinstance(water_purity, float) else "N/A"
    
    print(f"\nSimulation Results:")
    print(f"- Total Time: {overall_time} seconds")
    print(f"- Ethanol Purity in Distillate: {ethanol_purity} wt%")
    print(f"- Water Content in Distillate: {water_purity} wt%")
    
    # Check if targets are met
    ethanol_met = isinstance(ethanol_purity, float) and ethanol_purity >= 90.0
    water_met = isinstance(water_purity, float) and water_purity <= 10.0
    
    print(f"- Ethanol Purity Target (>=90%): {'MET' if ethanol_met else 'NOT MET'}")
    
    # Generate results file
    os.makedirs(OUT_DIR, exist_ok=True)
    result_file = os.path.join(OUT_DIR, "wod_result.json")
    with open(result_file, "w", encoding="utf-8") as f:
        json.dump(R, ensure_ascii=False, fp=f, indent=1, default=str)
    
    # Save BKP file
    bkp_file = os.path.join(OUT_DIR, "wod_ethanol_distillation.bkp")
    app.Export(1, bkp_file)
    R["bkp_file"] = bkp_file
    
finally:
    try:
        app.Quit()
    except Exception as e:
        print(f"Warning: Could not quit Aspen: {e}")

print(f"\nCompleted in {elapsed_time(R['start_time'])} seconds")