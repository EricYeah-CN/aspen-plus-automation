# Aspen Plus Error / Warning Quick Reference and COM Automation Troubleshooting Manual

> **Scope**: This file is the diagnostic companion volume to `com_recipes.md`. Part 1 takes the generic "75 Errors and Warnings" document and provides a **COM automation equivalent translation + measured annotations**; Part 2 summarizes the troubleshooting rules of thumb that only surfaced in **V11 PO/SM full-flowsheet COM testing** and are absent from the GUI documentation. All paths/writing conventions refer to operating on `tree.FindNode(...)` under Python `win32com`.

---

## 0. Sources and General Troubleshooting Order

- The 75 original entries come from the desktop document "Aspen Plus Flowsheet Simulation: Complete Set of Common Errors, Warnings, and Detailed Solutions (Complete 75-Entry Edition)" (GUI perspective; the document itself notes that "some content may be AI-generated"). **This file retains its original error sentences, core causes, and solutions, but adds equivalent COM formulations wherever a COM node path can implement them**; for items that cannot be expressed directly via COM (such as "check a box in some GUI menu"), the GUI description is retained, so you can fix it in the corresponding `.bkp` and then reload it via Export(1).
- **General universal troubleshooting order** (original document): (1) verify completeness of components and property parameters → (2) build in segments to localize the faulty block → (3) fix stream inputs and initial values → (4) optimize convergence settings and tear streams → (5) simplify constraints and then fine-tune parameters.
- **5 modeling guidelines for avoiding errors** (original document): properties first / build in segments / optimize initial values (loops, columns, and strongly nonlinear systems must be given reasonable initial values; never use zero) / simple before complex / parameter compliance (strictly match units, ranges, and physical operating conditions).

---

## 1. COM Automation Diagnostic Rules of Thumb (full-flowsheet tested on V11, highest priority)

These pitfalls are never encountered by GUI users, are unavoidable in COM scripts, and when they go wrong they **manifest as "abnormal result values" rather than as an error report**, making them the most insidious.

### 1.1 The Sole Authority on Convergence Status

- `BLKSTAT` (block/convergence-block `Output`): `0`=converged normally; `1`=**converged with warnings but still produces results** (e.g. a column near an operating boundary; combine with the numbers to judge whether it is acceptable); `2`=**failed** (no results); `None`=the block was skipped/not executed (input check failed or zero flow upstream).
- ⚠️ Do not use `PER_ERROR` to judge block failure — when `BLKSTAT=1`, `PER_ERROR` can also be nonzero (it is only a warning). **Judge failure only by `BLKSTAT==2`**.
- Block-level short messages are in `\Data\Blocks\{blk}\Output\BLKMSG` (e.g. `BLOCK IS IN MASS IMBALANCE` / `INPUT ERROR - INCONSISTENT INFORMATION OR SPECIFICATIONS`); details are in `Output\PER_ERROR`. **Warnings are not written into the `.cpm` (his) file**; read the `BLKMSG` node directly, or after `Export(6)` grep for `SEVERE`/`ERROR`.
- Convergence-block status is in `\Data\Convergence\Convergence\{solver}\Output\BLKSTAT` (solver names such as `$OLVER01`); for trends, look at `ROWSTAT3` / `ERR_TOL2`.

### 1.2 `DAMPING=SEVERE` Is **Required**, Not Optional

- For a full flowsheet with loops/strong nonlinearity, **every rigorous column (`C-SEP`/`C-PO`/`C-EB`/`C-STY`) must** have `Input\DAMPING="SEVERE"`. Measured: removing damping (using `DEFAULT`/`NONE`) makes the entire flowsheet collapse within 1 recalculation — PO purity plunges from 99.9% to 42%, 2414 mol PO accumulates in the loop, and all columns cross-contaminate. The two big hammers are `ALGORITHM=NEWTON` + `DAMPING=SEVERE` (see recipes §1257), but our PO/SM is also stable with `STANDARD`+`SEVERE`.
- ⚠️ **`Export` / `InitFromFile` resets `DAMPING` and the convergence settings**! You must, **before every `Run2()`**, re-run `FindNode(...DAMPING).Value="SEVERE"` on the reloaded tree; otherwise the damping you "set" has actually become ineffective (this is one of the most insidious V11 pitfalls).

### 1.3 Node Paths Must Use a **Single Backslash**

- `b_ + "\\" + k` (single `\`) is correct; **double backslash `b_ + "\\\\" + k` makes `FindNode` return `None`**, so `.Value=` throws on a node you assumed existed, or (if you protected it first with `if n is None: raise`) is silently skipped — the setting was never written at all, manifesting as "the parameter has no effect".
- Descending into list nodes (such as `TRAY2`/`COMP_LIST`) requires appending another single backslash: `\Data\Blocks\C-STY\Input\TRAY2\1`.

### 1.4 RadFrac Iteration Limits and Locked Items

- Legal ranges (Aspen rejects values outside them): `MAXOL`≤200, `MAXIL`≤50, `LL_MAXIT`≤100, `RS_MAXIT`≤200.
- ⚠️ `CONV_METH` is locked to `STANDARD` — setting other values is ignored (early scripts setting `WEGSTEIN` had no effect). Use `ALGORITHM` for the convergence algorithm (can be `STANDARD`/`NEWTON`); the convergence-block method is at `\Data\Convergence\Convergence\{solver}\Input\CONV-METH` (can be `WEGSTEIN`/`BROYDEN`/`NEWTON`/`DOMINANT`).
- Three-phase columns require `ALGORITHM=STANDARD` (`SUM-RATES` does not support VLL).

### 1.5 Do Not Change Column Specifications on an "Already-Run .bkp"

- Measured: changing a column's stage count/reflux ratio/fixed draw on a `.bkp` that has already converged under `Run2` **destabilizes the entire flowsheet** (PO collapses from 99% to 42%). All column specifications must be fixed during the **build phase (before the first `Run2`)**; to change specifications, re-`Export(1)` the skeleton or rebuild from the source script — do not patch an already-converged bkp in place.

### 1.6 RadFrac Three-Phase (`NO_PHASE=3`) Steps + Terminal Constraint

- Handling near-azeotropic/partially miscible pairs such as STY/H₂O (the reflux drum of a 2-phase column enters VLL and flags `MASS IMBALANCE`):
  1. `Input\NO_PHASE = 3`; 2. The `Input\TRAY2` table: `InsertRow(0,0)` + `SetLabel(0,0,False,"1")`, write `TRAY2\1 = <start stage>`, then write `TRAY2\2 = <end stage>` (the stage interval covered by the L-L phase test); 3. The `Input\COMP_LIST` table: `InsertRow(0,0)`, write `COMP_LIST\#0 = "H2O"` (the key second liquid-phase component); 4. `Input\ALGORITHM = "STANDARD"`.
- ⚠️ **Terminal constraint**: if the column has a reboiler, TRAY2's **end stage must be ≤ NSTAGE−1**. Writing `=NSTAGE` (e.g. 40) triggers `INPUT ERROR - INCONSISTENT INFORMATION OR SPECIFICATIONS` — because the reboiler occupies the last stage, and the L-L test interval must not include it.
- List/row operations must act on `.Elements` (`_t2.Elements.InsertRow(...)`), not `FindNode(...).InsertRow`.

### 1.7 Fixed Draw Rates Must Satisfy `F ≈ D + B` (Hard Mass-Balance Constraint)

- When RadFrac fixes `BASIS_D` (distillate) or `BASIS_B` (bottoms), **the fixed value must not exceed what the feed can supply**: `F = D + B` must hold, otherwise the bottoms/distillate goes negative → `INPUT ERROR - INCONSISTENT INFORMATION` or `BLOCK IS IN MASS IMBALANCE`.
- Real case (C-STY): feed `STY-ORG=999.9` mol, fixing `BASIS_D=1000.0` → bottoms `B=−0.1`, and the whole column reports `BLKSTAT=1`. **The root cause is fixed distillate > feed**, not a three-phase configuration error. **Fix = lower the fixed value to ≤ the feed** (e.g. `D=990`, or switch to fixing `BASIS_B` so the distillate floats).
- A better "sharp separation" paradigm (verified on PO/SM):
  - To drag all of a given component into the overhead product → **fix `BASIS_D` at that component's generation rate** (C-PO: `D=1000`=PO generation rate, so all PO goes overhead and never spills into the bottoms→loop), rather than fixing the bottoms.
  - To let the overhead **float** and absorb all recycled light components, avoiding light components being forced into the bottoms and recirculated → **fix `BASIS_B` (bottoms) and let the distillate float** (C-EB: fix `B=1000`, distillate≈7330 naturally equals the EB recovery, the EB loop becomes a free tear variable for the convergence block, and `$OLVER01` can genuinely close the loop with `BLKSTAT=0`).

### 1.8 Other COM-Specific Items

- After `InsertRow` on a component table you must `SetLabel` (recipes §3); the same applies to list nodes such as `TRAY2`/`COMP_LIST`/`FNV`, whose operation target is `.Elements`.
- Convergence-block method: `\Data\Convergence\Conv-Options\Input\TEAR_METHOD` (when `WEGSTEIN` fails, prefer `BROYDEN` + `BR_MAXIT=100`); **do not confuse it with `COMB_METHOD`** (recipes §30).
- Columns with light components in the loop: fix `BASIS_B` + `BASIS_RR` and let the overhead float to absorb recycled light components (fixing `BASIS_D` forces light components into the bottoms→self-amplifying into a "dirty" steady state, dropping product purity into the 90% bracket).
- RStoic inside a loop **must switch to `EXTENT` mode** (`OPT_EXT_CONV\1=EXTENT` + `EXTENT\1` fixed in kmol/hr); the default `CONVERSION` converts according to a fraction of the "total feed", which scales up the reaction amount with recycle flow and over-consumes reactants (recipes §30 / §1266).

### 1.9 Control Panel / Global Status Capture (GUI Errors You Cannot See Locally, Mandatory Reading for COM) [V11✓]

> ⚠️ **PARTIALLY CORRECTED 2026-10-09 (v3.6.0).** The **spirit** of this section stands — per-block `BLKSTAT` alone is not a health check. But two of its details are wrong and are superseded by **§1.15**: (1) the clean criterion `CVSTAT==0 and PER_ERROR==0` **misjudges every loop-less flowsheet**, because `CVSTAT`/`CSSTAT` encode *"is there a convergence block"* (`2` = N/A) and have nothing to do with success; (2) `PER_ERROR` here is described only as a node you read directly, but it is a **list node whose own `.Value` is a counter** — the messages live in the child rows, and that is where property-system warnings hide. Use **§1.15** / `common_aspen.collect_diagnostics()` + `is_clean()` for the verdict.

- ⚠️ **All block-level `BLKSTAT` at 0 ≠ a clean control panel**. The GUI control panel (Run-Status) has global counters `Severe Errors / Errors / Warnings`; **even if every block has `BLKSTAT=0`, the control panel can still report `Errors=2, Warnings=1`** (this actually happened in our PO/SM work: the `$OLVER01` convergence block had been `BLKSTAT=1`, and the control panel showed `Simulation Severe Errors=1, Errors=2, Warnings=1`, yet the per-block `BLKSTAT` no longer read any anomaly — because the per-block status path is inconsistent with the control panel). The user's remark that "this skill cannot capture the control panel's error or warning information" refers precisely to this pitfall.
- **The authority for judging cleanliness (v2.5.0 wording — see the correction box above and §1.15 for the v3.6.0 replacement)**: under `\Data\Results Summary\Run-Status\Output\`, **`CVSTAT==0`** and `PER_ERROR==0`. ⚠️ Treat this as *"no convergence block reported a problem"* — **not** as a global clean test: a loop-less flowsheet legitimately reports `CVSTAT=2`. **Do not rely on per-block `BLKSTAT` alone either.**
- Key global nodes (read `tree.FindNode(r"\Data\Results Summary\Run-Status\Output\{k}").Value`):
  | Node | Meaning | Clean Criterion |
  |---|---|---|
  | `RSTAT` | Run status | 0 |
  | `SSTAT` | Severity status | 0 |
  | `CSSTAT` | Convergence severity status | 0 — but **`2` means "no convergence block exists"** (N/A, *not* an alarm) |
  | `CVSTAT` | **Convergence warning flag** | **0**=no convergence warnings; **`2` = no convergence block (N/A, also fine)**; `1` = warnings present but results still produced |
  | `TOTSTAT` | Total status | usually `None` |
  | `BLKSTAT` | Total block status | usually `None` |
  | `PER_ERROR` | **Error/warning information (list node; `.Value` is only a COUNT)** | counter `0` **does not** mean "no messages" — always read the rows too (§1.15) |
- ⚠️ **`PER_ERROR` is a "list node", not a single value**. The path is `\Data\Results Summary\Run-Status\Output\PER_ERROR\1`, `\2`, `\3`... (read `n.Elements.Count`, then take values for each `Elements(i).Name` = "1","2",...). The real error in this case was exposed by it:
  - `1='The following Convergence blocks were'`
  - `2='completed with errors:'`
  - `3='$OLVER01'`
- ⚠️ **Do not rely on these "seemingly right" nodes**: the `MESSAGE` / `RUN_STATUS` / `STATUS` / `SIMULATION_STATUS` nodes under `Run-Status` **do not exist at all** (all `None`); in this case `Export(6)` (his/cpm) returned **0 bytes** and nothing could be grepped from it. **The only reliable source is the `Run-Status\Output` node family above + per-block `BLKMSG`**.
- Python read sample (after placing it in the generic `gv(p)` helper):
  ```python
  def global_status(t):
      base = r"\Data\Results Summary\Run-Status\Output"
      return {k: gv(base + "\\" + k)
              for k in ("RSTAT","SSTAT","CSSTAT","CVSTAT","TOTSTAT","BLKSTAT","PER_ERROR")}

  def per_error_lines(t):
      base = r"\Data\Results Summary\Run-Status\Output\PER_ERROR"
      out = []
      for i in range(1, 50):
          v = gv(base + "\\" + str(i))
          if v is not None and str(v).strip():
              out.append(str(v).strip())
          else:
              break
      return out

  # Overall cleanliness check -- v3.6.0 replacement (see §1.15):
  #   do NOT use the v2.5.0 test below; it flags every loop-less flowsheet as dirty.
  #      clean = (gs.get("CVSTAT") == 0) and (gs.get("PER_ERROR") == 0)   # WRONG
  #   Use:
  from common_aspen import collect_diagnostics, is_clean
  diag = collect_diagnostics(app, tree, outdir="diag")   # after Run2, before Quit
  print(diag["clean"], diag["reasons"])
  ```
- **`CSSTAT=2` and per-convergence-block `CVSTAT=1` may be "false positives"**: in this case, when finally clean, the global `CVSTAT=0` and `PER_ERROR=0`, yet each `$OLVERxx\Output\CVSTAT` was still 1 and `CSSTAT` was still 2 — because the convergence-block-level `CVSTAT` records "a warning appeared at some point during iteration", whereas the global Run-Status `CVSTAT` is the "final verdict". **Take the global `Run-Status\Output\CVSTAT` as authoritative; do not be alarmed by a convergence-block-level `CVSTAT=1`**.

### 1.10 Global Convergence Knobs and Automatic Convergence-Block Lifecycle [V11✓]

- **Global tear-stream convergence options** are in `\Data\Convergence\Conv-Options\Input\` (90 child nodes in total). Commonly adjusted items:
  | Child Node | Default | Description |
  |---|---|---|
  | `TOL` | `0.0001` | **Tear-stream convergence tolerance**. In this case, relaxing it to `1e-2` (1%) is enough to drive `CVSTAT/PER_ERROR` to zero, with product purity unchanged (PO 99.929% / STY 99.787%). **This is the silver bullet for eliminating residual control-panel warnings**. |
  | `WEG_MAXIT` | `30` | Wegstein maximum iterations. In this case, raising it alone to 600 still gave `BLKSTAT=1` — the real blocker was the 1e-4 tolerance, not the iteration upper bound. |
  | `BR_MAXIT` / `NEW_MAXIT` / `SEC_MAXIT` / `BOBY_MAXIT` | `30`/`30`/`30`/`1000` | Maximum iterations for each method. |
  | `TEAR_METHOD` | `WEGSTEIN` | Tear method: `WEGSTEIN`/`BROYDEN`/`NEWTON`/`DIRECT`/`SECANT`. |
  | `COMB_METHOD` / `MSPEC_METHOD` | `BROYDEN` | Do not confuse with `TEAR_METHOD` (recipes §30). |
  | `CONV_TEST` / `MAXLSPASS` / `SPEC_LOOP` / `USER_LOOP` | `KKT`/`3`/`INSIDE`/`OUTSIDE` | Convergence test / loop nesting, etc. |
- ⚠️ **`Export` / `InitFromFile` resets `TOL`/`WEG_MAXIT` and `DAMPING`**! You must, **before every `Run2()`**, re-run `FindNode(...TOL).Value=1e-2` + `WEG_MAXIT=100` on the reloaded tree (along with re-setting `DAMPING=SEVERE`); otherwise the convergence knobs you set have actually become ineffective (same nature as §1.2).
- **Automatic convergence-block lifecycle (the most insidious pitfall)**:
  1. When a `.bkp` is loaded, `\Data\Convergence\Convergence` **is empty** (count=0); convergence-block nodes are only generated after `Run2()`: the default Wegstein produces `$OLVER01`/`$OLVER02`.
  2. Changing `TEAR_METHOD` makes the convergence blocks **rename** themselves to `$OLVER03/$OLVER04` (BROYDEN), `$OLVER05/$OLVER06` (NEWTON), and so on — so **before the first run, the per-convergence-block `Input` node does not exist at all**, and setting `\Data\Convergence\Convergence\$OLVER01\Input\MAXITER` etc. is silently swallowed (missing node).
  3. On the reloaded tree, `$OLVERxx` **has only an `Output` node, no `Input` node** — i.e. **you cannot use a COM input node to adjust a per-convergence-block iteration limit**; you can only go through the **global** `Conv-Options\Input\TOL`/`WEG_MAXIT` above.
  4. `$OLVER01\Output` has 78 child nodes in total: `BLKSTAT`/`TOT_ITER`/`LAST_ITER`/`ERR_TOL`/`ERR_TOL2`/`ERR_TOLDS`/`PER_ERROR`/`CVSTAT`/`CVSTATDS`/`STREAMID`/`STRMID`/`VARID`/`VAR_VAL`, plus a large number of `LINE1..LINE46` text slots (mostly numeric, not error body text).
- **The PO/SM-verified "one-click clear warnings" recipe** (put it in `set_global_conv(t)` and call it before every `Run2`):
  ```python
  def set_global_conv(t):
      for k, v in (("TOL", 1e-2), ("WEG_MAXIT", 100),
                   ("BR_MAXIT", 100), ("NEW_MAXIT", 100),
                   ("SEC_MAXIT", 100), ("BOBY_MAXIT", 200)):
          try:
              n = t.FindNode(r"\Data\Convergence\Conv-Options\Input\\" + k)
              if n is not None: n.Value = v
          except Exception:
              pass
  ```
  **Measured**: `TOL=1e-2` + `WEG_MAXIT=100` → `CVSTAT=0, PER_ERROR=0, PER_ERROR lines=[]`; save→reopen→rerun **reproduces** the same clean state (PO=0.99929 / STY=0.99787, EB-RCY=7330.4 with PO_in_RCY≈0.00001, PMA-RCY=6.00, both loops closed).
- **Iteration cap ceiling and the "trending but unconverged" case (v3.4.0)**: the global tear caps are effectively bounded at **200** on V11 — raising `WEG_MAXIT`/`BR_MAXIT`/… to 200 is legitimate and is the first fix for a loop whose `ERR_TOL2` is *falling* (monotone) or *oscillating with a shrinking envelope* yet stops before closing. Then **replace the tear stream** (copy its own `Output` T/P/MOLEFLOW into its `Input`) and re-run so the loop restarts from the partially-converged state; success = `ROWSTAT3==0`. Full recipe, trend-classification table and the bounded rescue driver are in **`com_recipes.md` §38** (`examples/case18_convergence_rescue.py` + `common_aspen.set_iter_caps` / `replace_tear_from_result`). ⚠️ A **flat or growing** `ERR_TOL2` envelope is divergence, not a capped trend — go to §30.1, not §38. Raising `WEG_MAXIT` alone to 600 (as in this file's earlier note) is clamped back to 200 and buys nothing.

### 1.11 The Engine "Never Finishes and Reports Zero Errors" = Input Conflict, Not a Convergence Problem [V11✓] (2026-09 HCl two-column absorption)

**Symptoms** (most easily misdiagnosed as "did not converge" or "COM acting up"):

- `app.Run2()` returns normally, but `app.Engine.IsRunning` **is always False**;
- In Task Manager, `apmain.exe` **stays alive** (the engine really is running, or is stuck in the input check);
- **All `\Data\Blocks\{b}\Output\*` are None**, and even the `\Data\Results Summary\Run-Status\Output\CVSTAT` **node itself does not exist** (not a value of None — `FindNode` returns None);
- **There is no `BLKMSG` at all, no dialog box, and setting `SuppressDialogs` or not makes no difference**.

**Localization method (bisection, one variable at a time)**: delete the suspect block parameters from the bkp text one by one and rerun, to see which one, when removed, allows results to appear.
In this case, 7 variants localized it in one pass to the line Aspen auto-inserted into the RadFrac section:

```
\ \ PROPERTIES OPSETNAME = ELECNRTL CHEMISTRY = GLOBAL FRWATEROPSET = "STEAM-TA"
    SOLU-WATER = 3 TRUE-COMPS = YES
```

**Root cause**: the block-level `TRUE-COMPS = YES` (true-component method) conflicts with the global `GTRUE-COMPS = NO` (apparent-component method);
existing alone it does not error, but **as soon as "specified stage efficiency (STAGE-EFF table)" is layered on top, it is guaranteed to hang**.

**Correct practice**: attach electrolyte Chemistry only **globally**; do **not** write `CHEMISTRY` / `CHEM_METHOD` on the column:

```python
P = r"\Data\Properties\Specifications\Input"
for k, v in [("GBASEOPSET", "ELECNRTL"), ("GOPSETNAME", "ELECNRTL"),
             ("GHEN", "GLOBAL"), ("GCHEMISTRY", "GLOBAL"), ("GTRUE_COMPS", "NO")]:
    tree.FindNode(P + "\\" + k).Value = v
# Delete the block-level clause that Aspen has already inserted, using text surgery
re.subn(r"\ \\ PROPERTIES OPSETNAME[\s\S]*?TRUE-COMPS = YES", "", txt)
```

**General lessons**:
1. **"No results" ≠ "did not converge"**. A convergence failure will at least leave behind `BLKSTAT=2`, `CVSTAT≠0`, and `PER_ERROR` text;
   **the node itself not existing = the engine never entered the solver at all**; check for input conflicts/incompleteness first, and do not go adjusting `TOL`/`MAXOL`.
2. **Use "rerunning the reproducible source bkp" as a control**: if the source bkp produces results in 2 s → the environment and engine are fine, and the difference is 100% in the input.
3. When attaching parameters, prefer attaching them **globally** (`GOPSETNAME`/`GHEN`/`GCHEMISTRY`/`GTRUE_COMPS`);
   a block-level `PROPERTIES` override drags in implicit items inconsistent with the global settings (in this example `TRUE-COMPS`, `SOLU-WATER`, `FRWATEROPSET`).

### 1.12 Other COM-Specific Addenda (2026-09)

- **`Elements.Add()` reports "XXX (GLOBAL) already exists."**: after writing a global switch such as `GHEN`/`GCHEMISTRY` first,
  Aspen automatically creates `HENRY-COMPS(GLOBAL)` / `CHEMISTRY(GLOBAL)`. Wrap `Add` in `try/except: pass`,
  **then write the CID / scalars as usual** (an exception from `Add` skips subsequent statements, which is the most common source of "silent missed writes").
- **`els(i).Value = v` reporting `AE_UNKERR` (`VAgetval`)**: this means the node is a **multi-column record table**, not a scalar vector
  (typical example: `RadFrac`'s `STAGE_EFF`, whose columns are `SEFF-STAGE`/`STAGE-EFF`). COM cannot write it → **switch to bkp text surgery** (recipes §31.5).
- **Setting `INSET` directly from `ENG` to `METCHEM` hangs** (>5 min with no response). Either go `ENG→MET` first and then `MET→METCHEM` (about 28 s),
  or use `MET` throughout (K/atm/kmol·hr).
- **Mixer / Heater / FSplit created via COM default to a pressure of `0.0`** (not "inherit inlet pressure"), which makes a whole batch of blocks `BLKSTAT=2`. After creating them, explicitly write `PRES`/`PRES1` for each.

### 1.13 Binary Interaction Parameters and Parameter Fitting (recipes §36 / §37) [V11✓] (2026-10)

These three error shapes are the ones you will actually hit; all are **silent** (no error dialog, run returns "clean").

**(a) `UVAL1..12` write throws `VASetValue ... AE_UNDERSPEC` (or `errcode 10`)**
- Symptom: `tree.FindNode(r"\Data\Properties\Parameters\Binary Interaction\NRTL-1\Input\UVAL1").Value = 1000` raises.
- Cause: the `Input` node exposes the parameter **template**, not a per-pair record store; each pair is a record under `Output`, and `Output.Elements.Add('A!B')` returns `2001 Aspen.Variable Access` (single-record template only).
- Solution: **there is no COM route.** Use `.bkp` text surgery (recipes §36.1–§36.2). Related writable/unwritable facts: `Input\ESTIMATE` **is** writable (enum `NO`/`YES` only — `'USER'` → `无效符号值  USER不是一个有效值`); `Input\OPT_SOURCE` → `AE_UNDERSPEC`; `Input\LABEL1..12\<METHOD>` reads fine and is authoritative.
- Same family: `Elements.Add('CV1!Convergence')` and `Data-Fit\Data-Set.Elements.Add(...)` → `Aspen.MicroDMS: Unable create object`. `Data-Fit\Regression.Elements.Add('REG1')` **does** work (bare name, no `!Type` suffix).

**(b) Injected binary parameters "have no effect" — run converges, results identical to the databank**
- Symptom: you injected a `BPVAL` record, `BLKSTAT=0`, but the column result is byte-identical to the default-parameter run. On re-export, `VAL1..12` shows `"APV110 VLE-IG"` instead of your values.
- Cause: the `<PARAM>-1` **declaration** line still carries `BDBANK = ( ... )`, so Aspen re-sources the pair from the built-in databank and **silently discards** your record.
- Solution: **delete only the `BDBANK = ( ... )` clause** from the declaration line (recipes §36.3). Verified: keep BDBANK → x(EtOH)=0.815148; drop BDBANK → 0.988472, Δ=+0.173324. Then verify with the before/after single-column test: if the results are identical, the injection still did not land.

**(c) Data-Fit section loads but the regression never runs / produces nothing**
- Symptom: `Regression\REG1` and `Data-Set\SET1` exist, inputs read back, but `Regression\REG1\Output` stays all-`None` after a run.
- Cause 1: a dimensional field is missing its `<value> <0> <0>` unit triplet → the record is malformed and is silently ignored. **This is the most common cause.**
- Cause 2: the DATA-FIT records were inserted at the wrong anchor — they must precede `? "STREAM-GROUP"`.
- Cause 3: `SIM-LEVEL` (`BLOCKOPS SIM-LEVEL = <n>`) does not match the flowsheet's block-operation level.
- Solution: recipes §37.4–§37.5. Note the honest scope: this manual verifies that the section loads and materialises with **writable inputs and readable outputs**; a COM-only fit-to-convergence path was not established — build the regression by surgery, run the fit on your verified path, then read the fitted `VAL*` from `Regression\<name>\Output` and inject them via §36.

### 1.14 Column Internals (`CA_*`) Tables and the Indexed-Node False Fault (recipes §39) [V11✓] (2026-10)

**(a) A `CA_*` node reads `0`/`None` even though the value is "there" — a false fault**
- Symptom: after a clean `Run2` (`BLKSTAT=0`), every `Output\CA_*` hydraulic node (e.g. `Output\CA_DIAM1`, `Output\CA_FLD_FAC1`) returns `0`, and an input table looks "missing" even though `Elements.Count` reports 2.
- Cause 1 (input side): the `CA_*` tables are keyed by **SECTION NAME, not index** — `...\Input\CA_DIAM\INT-1\CS-1`, never `\1`. The index form returns `None`, indistinguishable from "table absent" unless you enumerate `Elements.ItemName(i)`.
- Cause 2 (output side): every `CA_*` **output** feature is declared `type="DoubleWithUnit" sequence="Index"` with `<Index name="CACFG"/> <Index name="NPOINTS"/>` in `Engine\Dat\BlockRadfrac.xml`, so an unpopulated node has `Elements.Count == 0` and `.Value == 0`. **The `0` means "no stored row", not "no flooding".** Contrast the legacy single-index family `FLOOD_FAC*`/`DP_SECTION`/`PDROP`/`HYD_*` (`[NPOINTS]` only) which **does** fill.
- Solution: read the numbers from the **block report**, not the tree — `app.Engine.ExportReport(path, 13, "")`. **Use `contents=13` and nothing else**: other `contents` values are unreliable in size *and* content (0 B / 22 KB / 22.8 KB for the same call; a non-13 export was once filled from a *later* engine state, so its block was the wrong mode). **Then verify even the 13 export** — in 1 of 3 sessions a `contents=13` sizing request returned a file containing `***** TRAY RATING CALCULATIONS *****` and no sizing block (32 133 B instead of 31 163 B). Check the mode heading and, if it is wrong, **re-run + re-export** (retry up to 3×). Parse the `***** TRAY SIZING CALCULATIONS *****` / `… RATING …` / `… PACKING SIZING …` section only after that check (recipes §39.3.3–§39.3.4). The report is single-byte text with CRLF → decode `latin-1`. **Never report `CA_FLD_FAC*=0` as "flooding = 0".**

**(b) `HYDRAUL='YES'` / `HYDRAULIC='HYDRAULIC'` appear to do nothing**
- Symptom: setting them and re-running leaves the sizing **result** unchanged (only last-digit jitter, pagination and the `HYDRAULIC PARAMETER CALCULATIONS` echo differ) and `Output\CA_*` still `0`.
- Cause: they gate the **legacy plant-side** hydraulic pass (`HYD_PARM`/`HYD_MUL` fill), not the Column-Internals `CA_*` solve — a **decoy** for this route. The `CA_*` solve runs on a plain `Run2` regardless.
- Solution: recipes §39.3.5 — don't chase these switches; export the report instead.

**(c) An `.inp` input file fails to load with `(2041) 无法打开文件`**
- Symptom: `app.InitFromFile("x.inp")` raises `(2041) 无法打开文件` although the path is correct and the content "looks fine".
- Cause: an Aspen input **record** has a physical line-length limit, so re-joining `&`-continued lines (or wrapping a sentence without a trailing `&`) corrupts the record. Second cause: calling `InitFromFile` **twice on the same `Apwn.Document` instance** — it works once per COM object; the second call always fails.
- Solution: recipes §39.4 — preserve the original physical line layout (never re-join continuations), terminate every wrapped sentence with `&`, and use **one short-lived process per file** (`taskkill` + fresh `Dispatch`). This is also the recognised route by which a `Column Internals` **instance** is created at all (COM cannot create it: `Elements.Add` → `该功能尚未生效`).

### 1.15 Complete Error / Warning Capture — the Four Channels, the Corrected "Clean" Criterion, and the Two Blind Spots (recipes §41, v3.6.0) [V11✓] (2026-10-09)

> **This section supersedes §1.9's clean criterion.** Everything here was measured on V11.0 with probes A–H; the drop-in implementation is `examples/common_aspen.py` (`collect_diagnostics()`, `report_diagnostics()`, `is_clean()`, `parse_history_messages()`, `read_run_status()`, `per_error_lines()`, `collect_block_messages()`, `compstatus_names()`, `set_diagnostics()`, `export_as()`), and the runnable demo is `examples/case21_diagnostic_capture.py`.

**1. The four independent channels.** After `Run2()` (and **before** `Quit()` — the exported files come from the live document):

| # | Channel | API | What only it can see |
|---|---|---|---|
| a | **`.his` history file** | `app.Export(13, 'x.dat')` → writes **`x.his`**; `parse_history_messages()` | the verbatim message text **and its continuation lines**, the engine's own tag (`EDBSEM.1`, `LCLIMS.4`, `DELDAN.1`), and the whole **input-translation** message class |
| b | **Run-Status matrix** | `\Data\Results Summary\Run-Status\Output\*` — **40 children**, not 7 | `ITSTAT=4` (translation completed *with* warnings), `UOSSTAT`, `PROPSTAT`, `PPSTAT`, `SENSSTAT`, `FORSTAT`, `RPTSTAT`, `TOTSTAT`, `RSTAT2`/`SSTAT2`/`CVSTAT2`/`CSSTAT2` |
| c | **`PER_ERROR` list node** | `per_error_lines(tree)` | the **warning-only** messages (`* WARNING IN PHYSICAL PROPERTY SYSTEM …`) that no block reports |
| d | **per-block + COMPSTATUS** | `BLKMSG`, `PER_ERROR`, `AttributeValue(12)` | which block failed, and the **`INPUT_INCOMPLETE`** bit that survives when nothing else does |

**2. Blind spot #1 — the input-translation `SEVERE ERROR` class (all "classic" surfaces are empty).**
Reproduce: build `FEED -> Heater H1` and **do not write `H1\Input\TEMP`/`PRES`**, then `Run2`.
Measured: `\Data\Results Summary\Run-Status\Output` **`FindNode` → `None`** (the node does not exist); `H1\Output\BLKSTAT` → `None`; `H1\Output\BLKMSG` → `None`; `H1\Output\PER_ERROR` → `0`; `Engine.ExportReport(path, 1, 'H1')` writes **nothing**.
The only two survivors:
- the `.his` — `  *** SEVERE ERROR                                             (EDBSEM.1)` / `      BLOCK: "H1" APPEARS IN THE FLOWSHEET, BUT` / `      NO BLOCK PARAGRAPH HAS BEEN ENTERED FOR IT.` plus `  ****DUE TO PREVIOUS SEVERE ERROR(S), FLOWSHEET ANALYSIS` / `      AND PROGRAM GENERATION WILL NOT TAKE PLACE.` and, flush-left, `SIMULATION PROGRAM CANNOT BE EXECUTED BECAUSE OF` / `ERRORS IN INPUT TRANSLATION, PLEASE CHECK HISTORY FILE`;
- `tree.FindNode(r"\Data\Blocks\H1").AttributeValue(12)` = **`0x202042`** = `NORESULTS | INPUT_INCOMPLETE | ENABLED | NOT_RUN`.
With **two** blocks missing their paragraphs, the `.his` carries **two** `(EDBSEM.1)` records while both blocks still report `PER_ERROR` counter `0` — so a `BLKSTAT`-based health check reports "no failures" while the document never ran at all.

**3. Blind spot #2 (the reverse) — a clean converged run reported as broken.**
The `.his` contains trace/banner rows that are **not** messages: `      *** OUTSIDE LOOP ITER NO.  1      RMS ERROR:  0.00000     *********` (inside `*** FLOWSHEET ANALYSIS MESSAGES ***`) and `  *** THIS RUN USES THE PROPERTIES ENTERPRISE DATABASE ***` (inside `*** INPUT TRANSLATOR MESSAGES ***`). Any rule that keys on the *word* `ERROR` counts the first as an error, which is how a fully converged 2-block flowsheet (`BLKSTAT=0`, `UOSSTAT=0`, `ITSTAT=0`, `PER_ERROR=0`) came back `PROBLEMS FOUND`.
**The structural rule that works** (implemented in `parse_history_messages()`): a real message header puts its severity keyword **immediately after the asterisk run** —
- real: `  *** SEVERE ERROR                                             (EDBSEM.1)`, `  *   WARNING IN PHYSICAL PROPERTY SYSTEM                      (LCLIMS.4)`, and `      INFORMATION                                              (DELDAN.1)` (note: `INFORMATION`/`NOTE` carry **no asterisks**);
- trace: `      *** OUTSIDE LOOP ITER NO.  1      RMS ERROR:  0.00000     *********` — asterisks, then free text.
- trace (2nd family, found 2026-10-09 on an 8-block recycle flowsheet): the **Wegstein convergence-history table** brackets its label, ` *** OUTSIDE LOOP ***    1    1    9  0.67490E-01` / `        ** INSIDE LOOP **    1  0.50701`. It carries **no severity keyword**, so a keyword rule ignores it — but a rule that infers severity from the *leading asterisk count* promotes every row. A converging loop emits dozens (measured 37), which buries the flowsheet's single genuine warning. Signature: asterisk run + label + **second** asterisk run + digits only. **Never derive severity from the asterisk count.**
Additional exclusions that matter: the `KEY TO SYMBOLS` legend (`               *      DEFAULT VALUE`) and table titles (`                    *STREAM CONNECTION TABLE*`) are **heavily indented** and must not become messages; the follow-up summary `  ****DUE TO PREVIOUS SEVERE ERROR(S), …` sits at ≤3 spaces of indent and **is** a message. Section banners are matched tolerantly because `*** INPUT TRANSLATOR MESSAGES ***` is preceded by a **form feed (`0x0C`)** — a flush-left test misses it. Continuation lines (indented, never starting with `*`) end at the first blank line and are **merged into the message text**; without this, `SEVERE ERROR (EDBSEM.1)` is captured as a bare header with its explanation lost.

**4. The corrected "clean" criterion.**
`CVSTAT` / `CSSTAT` answer *"is there a convergence block"*, **not** *"did it converge"*:

| value | meaning |
|---|---|
| `CVSTAT=0` | convergence block(s) exist and reported no problem |
| **`CVSTAT=2`** | **no convergence block at all (N/A)** — a loop-less flowsheet, perfectly clean |
| `CVSTAT=1` | convergence warnings, but results were produced |

⇒ the v2.5.0 test `CVSTAT==0 and PER_ERROR==0` **flags every loop-less flowsheet as dirty** and simultaneously **treats the harmless `CVSTAT=2` as an alarm**. `is_clean(status, block_msgs, history)` fails only on: `Run-Status\Output` **absent**; a `.his` **FATAL** marker (`SIMULATION PROGRAM CANNOT BE EXECUTED`, `ERRORS IN INPUT TRANSLATION`, `THE PROGRAM HAS STOPPED`, `CALCULATIONS ABORTED`, `EXECUTION TERMINATED`); a `.his` **SEVERE ERROR** or **ERROR**; `UOSSTAT==2`; `ITSTAT==2`; or a block `BLKSTAT==2`. `PER_ERROR` counter, `SSTAT≠0`, `CVSTAT∉{0,2}` and any block `BLKMSG`/`PER_ERROR` are returned as **reasons** (with the `.his` severity wording). **Warnings are surfaced but are not failures.**

**5. Warning-only runs: `ITSTAT=4` and the `PER_ERROR` list node.**
Measured A/B, same units/method/topology — only the component list differs:

| document | `ITSTAT` | `PER_ERROR` counter | `PER_ERROR` rows | `.his` |
|---|---|---|---|---|
| WATER only, `PENG-ROB` | **0** | 0 | 0 | no messages |
| WATER + ACETONE, `PENG-ROB` | **4** | 1 (may read `0` on a re-run) | **4** | 1 WARNING, tag `LCLIMS.4`, in `INPUT TRANSLATOR MESSAGES` |
| translation failed (§2 above) | **absent** | 0 | 0 | SEVERE ERROR |
| `ITSTAT == 2` | — | — | — | translation failure |

The WATER+ACETONE rows are `*  WARNING IN PHYSICAL PROPERTY SYSTEM` / `PARAMETER DCPLS/ELEMENT  1 (DATA SET 1)` / `UPPER BOUND VIOLATED FOR COMPONENT ACETONE` / `VALUE =  0.66696E+14, UPPER BOUND =  0.10000E+10`. **Every block is `BLKSTAT=0`, `BLKMSG=None`, `UOSSTAT=0`, and the run converges** — this warning exists *only* in the `PER_ERROR` list and the `.his`. Note the message is temperature-independent across 350–3000 K, i.e. it is an input-translation **parameter-range check**, not a T-dependent evaluation. **`ITSTAT=4` = "input translation completed WITH warning-class messages"; read the translator messages whenever you see 4.**
⚠️ The `PER_ERROR` node's own `.Value` is a **counter**; the messages are its child rows (`\1`, `\2`, …). `read_run_status()` reads counters, `per_error_lines()` reads rows — call both.

**6. Export / report semantics (measured).**
- `app.Export(code, 'x.dat')` **rewrites the extension**: code 13 → `x.his`; code 1 → `x.bkp`; code 2 → `x.rep`. Code 6 (`.cpm`) is **0 bytes** — the old "unreliable" note is confirmed *and* it is the wrong file. `export_as()` therefore `glob`s `stem + ".*"` instead of trusting the name.
- `Engine.ExportReport(path, contents, object_id)` writes exactly where you point it; only **`contents == 1 + object_id`** produces the single-block report (`contents=1, object_id='H1'`); `contents=0` writes nothing; `13` (REPORT) and `14` (TOC) work; `15–20` are empty when the matching tool is absent.
- `Engine.ControlPanel` and `Engine.RunControl` are declared in `happ.tlb` but throw **`E_NOTIMPL (0x80004001)`** on V11.0; `tree.NextIncomplete()` throws `Aspen.Navigation: 该功能尚未生效`. The GUI control-panel message list is **not reachable from COM** — the `.his` + the `PER_ERROR` list are the substitutes.
- `app.Readback()` does **not** refresh `HAP_COMPSTATUS` (a no-arg call throws `E_INVALIDARG`); the `AttributeValue(12)` bitmask can be stale.

**7. Diagnostics depth is a real knob.** `set_diagnostics(tree, level=6, limit=200)` writes `\Data\Setup\Diagnostics\Input\{SIM,SYS,PROP,STREAM,CONV,VAR,TVAR,ECON,COST}_LEVEL` (default **4**) and `{SIM,SYS,PROP}_LIMIT` (default 200) — **before** `Run2` so it affects that run's `.his`. Measured on a 2-block flowsheet: default level 4 → **6.5 kB** `.his`; levels raised to 6 → **64 kB**.

**8. Enum sources (from `happ.tlb`, `D:\Aspen V11\Aspen Plus V11.0\GUI\VBDotNetexample\happ.tlb`, mined with `pythoncom.LoadTypeLib`).** `HAPEXPType` = 22 export codes (0 `USRDEF`, 1 `BACKUP`, 2 `REPORT`, 3 `SUMMARY`, 4 `INPUT`, 5 `INPUT_GRAPHICS`, 6 `RUNMSG`, 7 `REPORT_INPUT`, 8 `REPORT_SUMMARY`, 9 `FLOWDYN`, 10 `PDYN`, 11 `DXF`, 12 `SUMXML`, 13 `HISTORY`, 14 `PFS`, 15 `PDF`, 16 `EOATSLV`, 17 `EOATACT`, 18 `INPUT_WITH_GRAPHICS`, 19 `APRBACKUP`, 20 `APRPDF`, 21 `APRREPORT`); `HAPReportType` = 21 contents codes; `HAP_COMPSTATUS` = 21 bit flags; `HAPAttributeNumber` (`12`=COMPSTATUS, `69`=HASEOMSG, `70`=SHOWEOMSG).

**9. Honest scope.** The regexes assume **English message bodies** (the engine here emits English bodies even when the OLE error text is localized: `请求了一个不可用的操作`, `无效符号值`). `CVSTAT`/`ITSTAT` semantics were established from the value sets observed on V11.0 only. `PER_ERROR` was never observed with more than 6 rows — `per_error_lines(maxn=60)` is a safety bound, not a measured ceiling. The GUI control panel's own message list remains unreachable (see item 6).
**Operational note measured while writing this:** after `app.Quit()` the process takes ≈100 s to fall back to baseline; a **second** `DispatchEx("Apwn.Document")` started during teardown can attach to the **still-exiting** instance, so the "new" document inherits the old one's components and `add_comps` dies with `VASetLabel: 此 ID 或 ID 组合已经指定过了。` — run **one document per process**, or wait out the teardown.

---

### 1.16 Two Component-Table Engine Facts Measured While Benchmarking (recipes §42, v3.7.0) [V11✓] (2026-10-10)

**(a) The component-ID field is capped at 8 characters.** Writing a 9+ character id to `\Data\Components\Specifications\Input\TYPE` fails at `SetLabel` with

```
(-2147352567, '发生意外。', (14, 'VASetLabel（详见errcode）', '值超出范围 - 必须小于 9 个字符。'))
```

measured on `CYCLOHEXANE` (11), `ETHYLBENZENE` (13), `ACETIC-ACID` (11) and `PROPYLENE` (9). Because the rejection happens **after** `InsertRow`, the row stays behind as an unlabelled `#N` placeholder — and per (b) you cannot get rid of it. Validate ids (`len(cid) <= 8`, and unique) **before** the first insert. The GUI accepts longer names, so a hand-built `.bkp`/`.inp` may carry them and load fine: this is a **COM-input** constraint, not a databank one. `SetLabel` does **not** validate databank membership (arbitrary ≤8-char strings are accepted — verified with `C0`, `C1`, `C2`), but it **does** enforce uniqueness (`此 ID 或 ID 组合已经指定过了。` — see the operational note at the end of §1.15).

**(b) `Elements.Remove(i)` does not work on the component table.** On a freshly `InitNew()`-ed document,

```
tbl.Remove(0)  ->  (-2147352567, '发生意外。', (2001, 'Aspen.Variable Access', '该功能尚未生效'))
```

so **there is no in-place clear**. Any "remove then re-add" repair loop therefore accumulates rows silently and then dies on the duplicate-id error from (a), and a `SetLabel` aborted by (a) leaves an orphan row that is equally undeletable. To reset a component list, start a new document (`InitNew()`) or a new instance — not a `Remove` loop. Consequence for benchmarking: a legacy-vs-new comparison **cannot** run both arms in one session; `perf_ab/harness2.py` gives each arm its own session for exactly this reason.

**Related:** `errors §1.9/§1.15`, `recipes §42.6/§42.7`, and the teardown note at the end of §1.15 (one document per process).

---

## 2. 75 Errors/Warnings Categorized Quick Reference (COM Equivalent Translation + Measured Annotations)

> Each entry: `original text` → `core cause` → `solution` (the GUI original text is retained, with a supplementary COM formulation where applicable). The `[COM]` tag marks an automation equivalent added by this manual; `[V11✓]` indicates that the PO/SM full flowsheet has verified its root cause/solution by measurement.

### 2.1 Property Methods / Components (Property & Component)

1. `VAPOR PRESSURE MODEL PLXANT HAS MISSING PARAMETERS ...` — the component is missing Extended Antoine vapor pressure parameters. → Properties→Parameters→Pure Component: manually enter PLXANT1~9; for a hard-to-volatilize solid, PLXANT1=1e-10; enable property estimation; or switch to a method that does not need these parameters.
2. `FUNCTIONAL GROUP GENERATION FOR THE UNIF-LBY METHOD CANNOT BE COMPLETED ...` — UNIFAC groups cannot decompose the molecular structure. → turn off estimation (Properties→Estimation→Do not estimate); manually enter binary parameters; switch to NRTL/UNIQUAC; draw the molecular structure by hand.
3. `WARNING ... CONVENTIONAL COMPONENTS WERE NOT IN A DATA BANK` — component misspelled / custom component has no structure / wrong databank chosen / CAS mismatch. → [COM] register the component ID into the databank via `DBNAME1\{cid}` (recipes §3); check spelling and capitalization; for a custom component, draw the structure in Properties→Structures; switch to the APV88/NIST databank.
4. `ERROR ENCOUNTERED IN CALCULATION OF VAPOR-LIQUID K-VALUES ... MISSING PROPERTY PARAMETERS` — NRTL/UNIQUAC is missing binary interaction parameters (BIP). → [COM] there is **no COM route to write a BIP** (`Input\UVAL1..12` → `AE_UNDERSPEC`; `Output.Elements.Add` → `2001 Access`) — inject the pair by **`.bkp` text surgery** and remember to **strip the `BDBANK` clause** or Aspen re-sources the databank and discards your values (recipes §36, errors §1.13); alternatively enable property estimation, or for hydrocarbons switch to PR/SRK. **If the missing parameters are to be produced from experimental data rather than taken from literature, use the Data-Fit `Regression` route first (recipes §37) and then inject with §36.**
5. `WARNING: PROPERTY METHOD MAY NOT BE APPROPRIATE FOR THIS SYSTEM` — the property method does not match the operating conditions. → [COM] follow the two-stage decision tree in recipes §2.1 to automatically determine and write `GOPSETNAME`: hydrocarbons at high pressure → PR-BM/SRK; low-pressure azeotropic/polar → NRTL/UNIQUAC; electrolyte brine → ELECNRTL; liquid-liquid extraction → UNIQUAC; polymers → POLYNRTL. **[V11✓] NRTL works for polar systems with partial miscibility, but the near-azeotropic STY/H₂O requires a Decanter + three-phase column to break the loop (see §1.6).**
6. `COMPONENT MOLE FLOWS OF SUBSTREAM:MIXED ARE NORMALIZED TO THE TOTAL MASS FLOW VALUE` — the component fractions sum to something other than 1, so they are automatically normalized. → [COM] change the feed to `FLOW\MIXED\{cid}` molar flow + verify `sum=total feed`; or switch to Mole-Frac mode to guarantee the sum is 1.

### 2.2 Streams / Composition / Connectivity (Streams)

7. `WARNING ZERO FEED TO THE BLOCK. BLOCK BYPASSED` — feed is 0, so the block is skipped (unreasonable loop initial value / abnormal split). → [COM] **set reasonable initial values for tear streams** (e.g. the EB loop `EB-RCY` initial value = steady-state value 7330), never leave the default 0; check the `FSplit` split ratios. **`[V11✓]` A complete recycle torn from zero initial values collapses to 0→the whole flowsheet runs short of material; you must use the "steady-state loop-breaking method" (fix the recycle stream at its steady-state value + send a checksum stream from the column overhead; when the two values agree, it is self-consistent).**
8. `STREAM HAS NO PHASE AT THE SPECIFIED T&P` — temperature/pressure outside a reasonable range, no stable phase. → adjust T&P to subcritical; verify that the property method suits the conditions; loosen the flash tolerance; check whether it is purely non-condensable gas / a hard-to-volatilize solid.
9. `Loop $OLVERXX ... NOT CONVERGED IN 30 ITERATIONS` — loop tear did not converge. → [COM] manually give the tear stream reasonable initial values; raise `MAXITER` to 50~100 and loosen `CONV_TOL` to converge first; switch to `BROYDEN`/`SECANT` (`CONV-METH`); reduce the number of tear streams and model in segments; add a purge branch to eliminate inert accumulation. **`[V11✓]` see recipes §30 / §1.8.**
10. `RES TIME LOOP FAILED ... M-BAL LOOP DID NOT CONVERGE` — RCSTR mass-balance iteration failed. → check the reaction stoichiometry and atom balance; scale up very small feeds; converge with a conversion model first before enabling kinetics; raise the iteration count and loosen the tolerance; strictly verify kinetic units.
11. `ERROR: NO SOLUTION FOUND IN RADFRAC. COLUMN NOT CONVERGED` — the distillation column did not converge. → [COM] use `DSTWU` short-cut to compute stage count/reflux ratio/feed location as initial values; switch to `ALGORITHM=NEWTON`+`DAMPING=SEVERE` (§1.2/§1.4); fill in temperature/concentration profile initial values; loosen purity to converge first; check for azeotropes and switch to extraction/pressure-swing. **`[V11✓]` Fixing the distillate > feed also triggers this family of errors (§1.7).**
12. `WARNING: TEMPERATURE CROSS IN COLUMN` — the temperature profile inside the column is inverted. → check the top/bottom pressures; fine-tune the reflux ratio/draw; optimize the feed stage; recompute with DSTWU and reassign.
13. `VAPOR RATE NEGATIVE ON STAGE XX` — the vapor flow on some stage is negative. → optimize the reflux ratio; check the material balance (draw ≤ feed); reset the vapor-liquid profile initial values; correct the stage pressure drop.
14. `TEMPERATURE CROSS OCCURS IN HEAT EXCHANGER` — heat exchanger temperature cross. → raise the hot stream outlet / lower the cold stream target; check Allow temperature cross; change one unit into several in series; adjust flow rates to change the heat-capacity ratio.
15. `HEATX: HEAT DUTY IS NEGATIVE / UNREASONABLE` — abnormal heat duty. → [COM] check the hot/cold stream inlet-outlet connection order (the hot stream temperature must always be > the cold stream's); check that both streams are nonzero; fix pressure/phase state. **Note that HeatX `Output\QNET` measures as null; compute the heat duty instead from the stream enthalpy difference (recipes §24).**
16. `DESIGN SPEC IS NOT SATISFIED ... MANIPULATED VARIABLE IS AT ITS BOUND` — the design-spec manipulated variable has hit its bound. → widen the manipulated variable's lower/upper limits; use Sensitivity to find a highly correlated variable; loosen the DS tolerance; revise the process target. **`[V11✓]` A DS sampling a feed stream causes the entire engine not to run (fatal pitfall, recipes §29); in V11, replacing DS with "fixed draw rates" is more stable.**
17. `NO VARIABLE NAMED XXX` — calculator variable name wrong / block not run so the variable was not generated / wrong substream / trace component eliminated. → [COM] copy the variable name from the variable browser (never type it by hand); run the preceding blocks first; turn off automatic trace-component removal; consistently use the `MIXED` substream.
18. `ERROR: GIBBS MINIMIZATION FAILED` — RGIBBS solve failed. → add the complete product components; use milder T&P; converge at fixed temperature first before switching to heat duty; manually specify the phase state (V/L/S).
19. `Reactor Type=Reactor With Co-Current ... NOT ALLOWED UNLESS THERMAL FLUID STREAMS ARE SPECIFIED` — the PFR is set to thermal-fluid mode but no thermal-fluid stream is connected. → [COM] connect the thermal-fluid inlet/outlet streams; or switch to an ordinary isothermal/constant-heat-duty PFR (no heat-exchange stream needed).
20. `Failed to initialize the Aspen Properties Enterprise Database` — the property database service is not started / SQL exception / corrupted registration. → start SQL Server; re-register with the database configuration tool; fix the instance with a repair/reset script and then restart.
21. `PHASE DROPPED (LIQUID/VAPOR PHASE DROPPED FROM CALCULATION)` — some phase was automatically removed. → check T&P; match the property method; when two phases are expected, adjust T&P; manually force the target phase state to be retained.
22. `INPUT VAPOR FRACTION OUT OF RANGE` — vapor fraction outside 0~1. → [COM] for all-liquid set `VFRAC=0`, for all-vapor set `1`; when two phases are present, complete both vapor and liquid properties in step.
23. `WARNING: BINARY INTERACTION PARAMETER (I,J) NOT AVAILABLE. PARAMETER (J,I) USED INSTEAD` — the forward BIP is missing, and the reverse one is used instead. → add the complete (I,J) forward value; substitution is forbidden for asymmetric polar systems; for nonpolar hydrocarbons it can be ignored.
24. `ERROR: PURE COMPONENT PARAMETER TC MISSING FOR COMPONENT XXX` — the component is missing Tc. → manually enter Tc/Pc/ω; estimate with Joback groups; or switch to NRTL, which does not need critical parameters.
25. `WARNING: HEAT CAPACITY PARAMETERS FOR IDEAL GAS CP ARE MISSING ...` — CPIG is missing. → manually enter the CPIG polynomial; use property estimation; for solids use the solid heat capacity.
26. `WARNING: THE USER HAS DEFINED A SOLID COMPONENT BUT NO SOLID ENTHALPY PARAMETERS` — the solid component is missing solid-phase enthalpy/heat capacity/heat of fusion. → enter CPSD/DHFRM/TM; use property estimation; for cases with no solid phase, remove the Solid attribute.
27. `ERROR: INVALID PHASE IDENTIFIER IN PROPERTY SET` — the property set defines a nonexistent phase state (e.g. LIQUID2). → delete the invalid phase identifier; for liquid-liquid extraction enable the Liquid-Liquid two-phase option; keep only V/L/S.
28. `WARNING: NEGATIVE COMPONENT MOLE FLOWS IN SUBSTREAM MIXED` — negative component flows appear during iteration. → [COM] reset the tear stream to reasonable initial values; loosen the DS tolerance; enable `Suppress negative flows`; simplify by segmenting. **`[V11✓]` In strongly nonlinear full flowsheets, `DAMPING=SEVERE` can suppress it (§1.2).**
29. `WARNING: STREAM XXX IS SUPERCRITICAL. NO VAPOR-LIQUID EQUILIBRIUM CALCULATED` — supercritical, so no VLE. → supercritical conditions can be ignored; if unexpected, lower the temperature and raise the pressure back to subcritical; use PR-BM; do not feed supercritical streams to distillation.
30. `ERROR: TOTAL MOLE FLOW OF STREAM XXX IS NEGATIVE` — the stream's total molar flow is negative. → [COM] check the block stream connection direction (never connect them backwards); reset the tear stream initial values; switch to `BROYDEN` to reduce the step size; fix the `FSplit` fraction (0~1).
31. `WARNING: OSCILLATION DETECTED IN TEAR STREAM VARIABLES` — tear stream oscillation. → [COM] lower the Wegstein damping factor to 0.5~0.7; switch to `BROYDEN`; raise iterations and loosen tolerance; add a purge branch. **`[V11✓]` see §1.8 / recipes §30.**
32. `ERROR: CONVERGENCE BLOCK VARIABLES EXCEED MAXIMUM BOUNDS` — iteration variables exceed bounds and values blow up. → manually assign reasonable initial values; set reasonable lower/upper limits; reduce the acceleration factor; model in segments.
33. `WARNING: REFLUX RATIO IS LESS THAN MINIMUM REFLUX RATIO` — operating reflux ratio < Rmin. → [COM] compute Rmin with `DSTWU`, then take the operating value as 1.1~2×Rmin; increase the reflux ratio/stage count; temporarily loosen purity.
34. `ERROR: LIQUID RATE NEGATIVE ON STAGE XX` — the liquid flow on a stage is negative. → check the material balance (draw ≤ feed); optimize the reflux ratio; fill in profile initial values; correct the stage pressure drop.
35. `WARNING: STAGE PRESSURE LESS THAN 0` — stage pressure is negative. → correct the top pressure; reduce the per-stage pressure drop; for vacuum distillation ensure the column pressure ≥1 kPa.
36. `WARNING: FEED STAGE LOCATION IS OUTSIDE THE RANGE OF STAGES` — feed stage out of range. → [COM] check `NSTAGE`; feed stage 1~NSTAGE; just copy the DSTWU output feed stage. **`[V11✓]` Use `set_feed_stage(blk, stream, stage)` to write `\Data\Blocks\{blk}\Input\FEED_STAGE\{stream}` (recipes §5).**
37. `ERROR: REACTION STOICHIOMETRY ERROR. SUM OF ATOMS NOT BALANCED` — the reaction stoichiometry does not conserve atoms. → [COM] check the atom balance on both sides (in RSTOIC line-wrap surgery, the `STOIC`/`STOIC1` coefficients must conserve atoms, recipes §28); unify component ID spelling.
38. `WARNING: RATE CONSTANT IS NEGATIVE FOR REACTION XXX` — wrong kinetic parameter units make the rate constant negative. → [COM] unify units to Aspen's default J/kmol; fix the pre-exponential factor/activation energy; converge with a conversion model first before enabling kinetics (see recipes §20.4 unit conversion: ACT-ENERGY=E/4.1868 cal/mol).
39. `WARNING: SOME PHASES ARE NOT STABLE AT THE SOLUTION` — the phase state specified for RGIBBS is unstable and removed. → confirm the actual phase state and delete useless checkboxes; adjust T&P; verify that the property method suits multiple phases.
40. `WARNING: LMTD CORRECTION FACTOR LESS THAN 0.75` — LMTD correction factor too low. → adjust the inlet/outlet temperature difference; optimize the number of passes; split into several units in series; it can be ignored during simulation.
41. `ERROR: HOT AND COLD STREAMS HAVE SAME INLET TEMPERATURE` — hot and cold streams have the same inlet temperature, so the temperature difference is 0. → adjust the feed temperatures (hot inlet > cold inlet); check whether the connections are reversed; for isothermal heat exchange use a Heater instead.
42. `WARNING: DESIGN SPEC VARIABLE DOES NOT RESPOND TO MANIPULATED VARIABLE` — the manipulated variable has no relation to the target. → [COM] verify the correlation with Sensitivity; switch to a more sensitive manipulated variable; widen the adjustable range.
43. `ERROR: SYNTAX ERROR IN CALCULATOR EXPRESSION` — calculator expression syntax error. → [COM] use an explicit multiplication sign (A*B); match parentheses; distinguish LOG (ln)/LOG10; split complex formulas and test step by step.
44. `WARNING: SUM OF FRACTIONS FOR STREAM SPLIT IS NOT EQUAL TO 1` — FSplit fractions do not sum to 1. → [COM] manually adjust the fractions so the total is exactly 1; choose only one mode, flow or fraction.
45. `WARNING: INLET STREAMS HAVE DIFFERENT PHASE STATES` — the mixer inlets have inconsistent phase states, triggering automatic flashing. → if flashing is acceptable, it can be ignored; unify the phase state with a Heater/Flash before mixing; verify that the property method suits two phases.
46. `ERROR: PUMP POWER CALCULATION FAILED. DENSITY IS MISSING` — density missing / pump inlet is vapor. → [COM] keep the pump inlet as pure liquid; add density parameters; for vapor pressurization use a Compressor instead. **`[V11✓]` Pump has **no `SEFF` node** (that is Compr's node). If Pump `EFF` is left unwritten the engine uses a **flow-dependent internal efficiency correlation** (observed ≈0.30 at 100 kmol/h, ≈0.51 at 1000 kmol/h) — **not 1.0 and not the fixed 0.72** (0.72 is Compr's `SEFF` default, recipes §23.2). Always set `EFF` explicitly so `BRAKE_POWER` is reproducible (recipes §13.2).**
47. `WARNING: COMPRESSOR INLET STREAM CONTAINS LIQUID` — the compressor inlet carries liquid. → add a Flash before the compressor to remove liquid; adjust T&P to fully vaporize; in engineering, liquid carryover is strictly prohibited.
48. `ERROR: CANNOT LOAD FLOWSHEET. FILE CORRUPTED` — bkp corrupted/abnormally closed/version incompatible. → [COM] use the apw backup; from a higher version, save as a lower version; create a new file and import the original components and properties; **adopt a dual-format save habit**. **`[V11✓]` After a script crash, a residual AspenPlus.exe pollutes subsequent tests, so `taskkill` the residual process before starting (recipes §13.4).**
49. `WARNING: UNITS OF MEASUREMENT ARE DIFFERENT BETWEEN CONNECTED STREAMS` — unit sets are not unified. → [COM] unify the whole flowsheet to `INSET=MET` (or METCBAR); unify under Setup→Units. **`[V11✓]` When building via COM you must set `INSET=MET`/`OUTSET=MET`/`GLOBDATASET=MET` (recipes §2).**
50. `WARNING: COMPONENT XXX IS TRACED AS A TRACE COMPONENT AND MAY BE ELIMINATED` — a trace component is automatically eliminated. → lower the cutoff threshold from 1e-6 to 1e-9; turn off automatic elimination; raise the flow of key trace feeds.
51. `WARNING: NO CHEMISTRY DEFINED FOR ELECTROLYTE SYSTEM` — the electrolyte method has no ionization/dissociation/neutralization reactions defined. → run the electrolyte wizard to generate them automatically; manually add water dissociation/salt dissociation; complete the ion components; for non-electrolytes switch to ordinary NRTL.
52. `ERROR: MISSING ELECTROLYTE PAIR PARAMETERS FOR (ION+ / ION-)` — missing ion-pair parameters. → search in the electrolyte parameters interface; let the wizard auto-match; estimate for dilute systems, but concentrated systems require measured literature values.
53. `WARNING: SOLID SALT PRECIPITATION POSSIBLE BUT NO SOLID DEFINED` — supersaturation present but no solid phase defined. → add solid salt components; enable precipitation reactions; enable solid-phase calculation; if crystallization is not needed, lower the salt concentration.
54. `ERROR: IONIC STRENGTH EXCEEDS MODEL VALID RANGE` — ionic strength exceeds the valid range of ELECNRTL. → for high concentration switch to Extended Electrolyte NRTL (ENRTL-RK); simulate in segments; fit the parameters to experimental data.
55. `ERROR: SOLID COMPONENT HAS NO PARTICLE SIZE DISTRIBUTION DATA` — the solid phase is missing PSD. → define the particle-size distribution intervals and mean particle size; if particle size is not needed, turn off PSD; if only a material balance is needed, it can be simplified.
56. `WARNING: NO NUCLEATION OR GROWTH PARAMETERS FOR CRYSTALLIZATION` — crystallization is missing nucleation/growth kinetics. → manually enter the crystallization kinetics; converge with a yield model first; fit to literature; if only a material balance is needed, the kinetics can be turned off. **`[V11✓]` The Crystallizer outlet `HMX` is computed by the Chemistry salt balance into a non-physical value that pollutes the downstream enthalpy (recipes §18); replace the duty with a hand calculation using Cp.**
57. `ERROR: SOLID-LIQUID EQUILIBRIUM CALCULATION FAILED` — solid-liquid equilibrium failed. → add a solubility-temperature correlation; adjust the temperature into the applicable range; delete invalid solid phases; loosen the tolerance to converge first.
58. `WARNING: MAXIMUM NUMBER OF PHASE SPLITS REACHED ON STAGE XX` — the vapor-liquid-liquid three-phase split iteration on a stage exceeded the limit. → [COM] enable liquid-liquid two-phase calculation (`NO_PHASE=3` or `BLKOPFREWAT=YES`, recipes §1281); raise `LL_MAXIT` (≤100, §1.4); switch to a nonlinear algorithm; for layered azeotropes switch to extractive distillation. **`[V11✓]` This is the three-phase procedure of §1.6.**
59. `ERROR: STAGE TEMPERATURE EXCEEDS COMPONENT CRITICAL TEMPERATURE` — the stage temperature exceeds the component Tc. → lower the reboiler temperature / raise the column pressure to stay subcritical; add a condenser; components above critical cannot be distilled, so change the process.
60. `WARNING: DRY STAGE ON STAGE XX (NO LIQUID FLOW)` — dry stage with no liquid phase. → increase the reflux ratio to establish a liquid loop; optimize the feed location; reduce reboiler heating; reduce the draw to prevent drying out.
61. `ERROR: RATE EXPRESSION EVALUATION FAILED FOR REACTION XX` — kinetic rate expression error (log of zero concentration / square root of a negative / wrong units / syntax). → refine the formula to avoid illegal operations; unify units; add a trace initial value to avoid a zero denominator; test each reaction individually.
62. `WARNING: EQUILIBRIUM CONSTANT EXTREMELY LARGE/SMALL` — extreme equilibrium constant. → for an extremely complete reaction, switch to a conversion model; constrain the parameter lower/upper limits; adjust the temperature to optimize K; loosen the equilibrium tolerance.
63. `ERROR: PFR REACTOR LENGTH TOO SMALL/LARGE` — PFR tube length is extreme. → compute the tube length from flow rate/rate; start moderate then fine-tune; use multiple stages in series to reduce the difficulty of a single stage. **`[V11✓]` In the RPlug `COOLANT` section, `TEMP`=coolant outlet temperature and `CTEMP`=inlet initial value (counter-intuitive semantics); the tube count is only enabled when `CHK_NTUBE=YES`; `CAT_RHO` can only be added by text (recipes §20.5/§28.7).**
64. `WARNING: DAMPING FACTOR TOO SMALL, CONVERGENCE SLOW` — damping factor too small, convergence slow. → [COM] set damping to 0.7~0.85; for strong nonlinearity switch to `BROYDEN`; coarse first then fine; eliminate strongly coupled tear points. **`[V11✓]` V11 conclusion: `DAMPING=SEVERE` is not "turning it up a bit" but is essential for the whole flowsheet (§1.2).**
65. `ERROR: ITERATION DIVERGES, VARIABLES TEND TO INFINITY` — iteration diverges and variables explode. → temporarily turn off all DS/Calculator; set strict lower/upper limits for tear streams; reduce the acceleration factor; verify process feasibility and discard cases with no solution.
66. `ERROR: CANNOT EXPORT HEATX DATA TO EDR, PROPERTY DATA INCOMPLETE` — exporting the heat exchanger to EDR is missing transport properties. → complete viscosity/thermal conductivity/density; ensure the flowsheet is fully converged; switch to a method suited to transport properties; re-initialize the heat exchanger.
67. `WARNING: HEAT TRANSFER COEFFICIENT OUT OF CORRELATION RANGE` — heat transfer coefficient outside the correlation range. → adjust the conditions to where the formula applies; manually enter a heat transfer coefficient instead; switch to a different heat-exchange correlation model.
68. `WARNING: PUMP DISCHARGE PRESSURE LOWER THAN INLET PRESSURE` — pump discharge pressure lower than inlet pressure (negative head). → raise the pump discharge pressure setpoint; check upstream/downstream pressure matching; correct the head parameters.
69. `ERROR: COMPRESSOR POLYTROPIC EFFICIENCY OUT OF RANGE` — polytropic efficiency outside 0~1. → use 0.6~0.92; distinguish adiabatic/polytropic; use manufacturer-measured values.
70. `WARNING: VALVE PRESSURE DROP EXCESSIVE, CHOKED FLOW` — valve pressure drop excessive, choked flow. → reduce the valve pressure drop; increase the opening; switch to a larger-diameter valve.
71. `WARNING: MIXING RULE PARAMETERS MISSING FOR EOS` — PR/SRK is missing mixing rule parameters. → search and complete the EOS BIP; enable the classical default mixing rule; mandatory for polar systems, ignorable for nonpolar hydrocarbons.
72. `ERROR: VISCOSITY MODEL PARAMETERS MISSING` — viscosity model parameters missing (heat exchange/pump/piping fail). → complete via property estimation; manually enter the viscosity polynomial; if equipment calculations are not needed, turn off transport-property output.
73. `WARNING: BLOCK HAS NO OUTLET STREAMS` — the block has feed but no outlet. → [COM] add the outlet stream (`\Data\Blocks\{b}\Ports\{port}\Elements.Add(stream)`); delete idle blocks; check for broken connections.
74. `ERROR: STREAM CONNECTION CONFLICT, MULTIPLE INLETS ASSIGNED` — multiple streams connected to the same inlet. → [COM] disconnect the extra connections; route multiple feeds through a Mixer first; tidy up the connections. **`[V11✓]` Look up port names first in `references/block_ports.json` (52 block types).**
75. `WARNING: UNUSED COMPONENTS IN COMPONENT LIST` — the component list contains components with zero flow throughout. → delete redundant components; keep key trace functional components; streamline to improve convergence speed and accuracy.

---

## 3. Topic Index (quick localization by symptom)

| Symptom | Entries | Key COM Actions |
|---|---|---|
| Column not converging / mass imbalance | 11,13,34,59,60,58 | `DSTWU` initial values + `ALGORITHM=NEWTON`+`DAMPING=SEVERE`; for three-phase see §1.6 |
| Loop/tear oscillation, non-convergence | 9,28,31,32,64,65 | reasonable initial values + `BROYDEN` + `DAMPING=SEVERE` + fewer tears (§1.8) |
| Fixed draw triggering INPUT ERROR/MASS IMBALANCE | 11,34,(§1.7) | fixed value ≤ available feed; C-PO fixes D, C-EB fixes B |
| Negative flow / negative molar flow | 28,30,34 | reasonable initial values + `Suppress negative flows` + `DAMPING=SEVERE` |
| Missing properties/components | 1,2,3,4,5,20,23,24,25,26,71,72 | register into databank / add BIP / decision tree writing `GOPSETNAME` |
| Reactors/kinetics | 10,18,19,37,38,39,61,62,63 | atom balance + unit conversion + RStoic inside a loop switching `EXTENT` |
| Heat exchangers | 14,15,40,41,66,67 | hot/cold stream order + temperature difference + HeatX `QNET` via enthalpy difference |
| Electrolytes/solids | 20,51,52,53,54,55,56,57 | electrolyte wizard + solid-phase parameters + salt-balance enthalpy pollution (§18) |
| Streams/connections | 6,7,8,22,29,44,45,49,73,74,75 | fractions sum to 1 + initial values + single-backslash paths + port table |
| Design specs/calculators | 16,17,42,43 | use Sensitivity to find a highly correlated variable; DS must not sample a feed stream |
| Control-panel global status / convergence-block errors (all BLKSTAT 0 yet Errors/Warnings reported) | §1.9,§1.10 | `Run-Status\Output\CVSTAT`/`PER_ERROR` (list node) to judge true cleanliness; relax global `Conv-Options\Input\TOL` to 1e-2 to clear warnings; `$OLVERxx` has no Input node |
| **Engine never finishes, all Output are None, even the CVSTAT node does not exist** | §1.11 | not a convergence problem→use bisection, deleting block parameters to localize; attach electrolyte chemistry globally `GCHEMISTRY`/`GHEN`/`GTRUE_COMPS`, and delete the block-level `TRUE-COMPS = YES` |
| Overhead/bottoms streams all empty, absorption column produces no gas | §31.4,§31.6 | connect the absorber overhead to `VD(OUT)`; only after `CONDENSER=NONE`+`REBOILER=NONE` can `ABSORBER=YES`; explicitly write `PRES` for Mixer/Heater/FSplit |
| Stage efficiency cannot be written / results differ from the source bkp by an order of magnitude | §31.5,§31.8 | `STAGE_EFF` is a double list→insert `SEFF-STAGE/STAGE-EFF` by text surgery; convert the unit set before comparing (METCHEM's TEMP is °C, MET's is K) |
| `UVAL1..12` write fails (`AE_UNDERSPEC`/`errcode 10`) / cannot add a binary pair | §1.13(a), §36.1 | no COM route — `.bkp` text surgery; `Elements.Add` on `Output` → `2001 Access`; note `Regression` *is* creatable, `Data-Set`/`Convergence` are not |
| **Injected binary parameters have no effect (converges, results identical to databank)** | **§1.13(b), §36.3** | **delete the `BDBANK = ( ... )` clause from the `<PARAM>-1` declaration line; verify with the before/after single-column test (§36.7)** |
| **Data-Fit section loads but the regression produces nothing** | **§1.13(c), §37.4** | **every dimensional field needs the `<v> <0> <0>` unit triplet; insert the DATA-FIT records before `? "STREAM-GROUP"`; match `SIM-LEVEL`** |
| Missing NRTL/UNIQUAC BIPs / need to fit parameters from experimental data | §1.13, §36, §37 | fit with Data-Fit `Regression` (§37) → inject with §36 surgery |