# -*- coding: utf-8 -*-
"""Case 16: hang watchdog / hard-timeout protection demo (§34)

Minimal runnable flowsheet: WATER + ETHANOL -> Flash2 (NRTL), used only to demo
how to call `run_with_watchdog(app, timeout=600)`.

Key points:
- Normal case: the watchdog is cancelled, the script finishes safely and reads the results.
- Hang case (Run2 blocks for more than timeout seconds): the watchdog thread taskkills
  apmain.exe / AspenPlus.exe, then os._exit(1) force-quits the whole script --
  this is the only way to break out of a "COM call hung in the main thread" (sys.exit cannot do it).

Note: this example uses timeout = 600s (10 minutes). On a real machine a simple Flash2 usually takes <30s,
so under normal conditions you will not see the watchdog trigger; the hang protection is there for "just in case".
"""
import json

from common_aspen import (connect, setval, add_comps, add_stream, add_block,
                          port, set_feed, run_with_watchdog, blkstat, stream_res,
                          kill_aspen)

COMPS = ["WATER", "ETHANOL"]

app = connect()
tree = app.Tree

# ---- Global: unit set + property method + components ----
setval(tree, r"\Data\Setup\Global\Input\INSET", "MET")
setval(tree, r"\Data\Properties\Specifications\Input\GOPSETNAME", "NRTL")
add_comps(tree, COMPS)

# ---- Streams ----
for s in ("S1", "S2", "S3"):
    add_stream(tree, s)

# ---- Block ----
add_block(tree, "F1", "Flash2")

# ---- Port connections ----
port(tree, "F1", "F(IN)", "S1")
port(tree, "F1", "V(OUT)", "S2")
port(tree, "F1", "L(OUT)", "S3")

# ---- Feed (TEMP=K, PRES=atm, FLOW=kmol/h) ----
set_feed(tree, "S1", 350.0, 1.01325, {"WATER": 0.5, "ETHANOL": 0.5})

# ---- Block input ----
setval(tree, r"\Data\Blocks\F1\Input\TEMP", 340.0)      # 67 degC
setval(tree, r"\Data\Blocks\F1\Input\PRES", 1.01325)    # 1 atm

# ---- Run (with a 10-minute hard-timeout watchdog) ----
# If Run2 blocks for more than 600s, this function kills the Aspen process and exits via os._exit.
# A custom timeout can also be used: run_with_watchdog(app, timeout=1200), etc.
run_with_watchdog(app, timeout=600)

stats = {b: blkstat(tree, b) for b in ("F1",)}
print("BLKSTAT:", stats)

# ---- Results ----
results = {"BLKSTAT": stats}
for s in ("S1", "S2", "S3"):
    results[s] = stream_res(tree, s, COMPS)
    print(s, json.dumps(results[s], ensure_ascii=False))

app.Quit()
print("CASE16 DONE (watchdog did NOT trigger -> safe finish)")


# =====================================================================
# Want to verify the watchdog triggers yourself? Uncomment the block below and temporarily lower the timeout:
#
#   import time
#   def _hang():
#       print("Deliberately hanging the main thread; the watchdog should kill the process and exit the script after timeout seconds...")
#       time.sleep(10**9)   # never returns -> simulate a real Run2 deadlock
#   # Note: hanging the main thread directly like this instead of going through Run2, the watchdog still triggers after timeout
#   from common_aspen import run_with_watchdog as _rwd
#   # Modification sketch (pseudocode): replace app.Engine.Run2() inside run_with_watchdog with _hang
#   # then timeout=10 -- after 10 seconds you will see apmain.exe taskkilled and the script os._exit.
#   # kill_aspen() can also be called manually in an except/timeout branch:
#   #   try:
#   #       app.Engine.Run2()
#   #   except Exception:
#   #       kill_aspen(); raise
# =====================================================================
