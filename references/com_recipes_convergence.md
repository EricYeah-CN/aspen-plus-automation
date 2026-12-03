# Aspen Plus V11 Native COM Recipes — Multi-Loop Convergence Strategy

> **Companion volume to [`com_recipes.md`](com_recipes.md)** (the core manual — read that first). This file holds §40 only: Large-flowsheet multi-loop convergence strategy: the full \Data\Convergence map, the writable Conv-Options fields, method layering, homotopy, and the adaptive diagnostic loop..
>
> All paths are node-by-node probe-verified on a real Aspen Plus V11.0 machine; unit conventions live in [`unit_systems.md`](unit_systems.md).


## 40. Large-Flowsheet Multi-Loop Convergence Strategy (convergence-path planning · method layering · adaptive diagnosis) (2026-10 v3.5.0 — the global option surface field-verified on V11.0; the strategy content is from the supplied "大流程多循环收敛求解策略" study)

> **Positioning.** §38 is the *tactical* rescue for one loop that trends but runs out of iterations; §33 covered the tear table; §30.1 introduced `TEAR_METHOD`; §29/§31 covered the "Python manual tear iteration" workaround. **§40 is the strategic layer above all of them**: how to **plan the convergence path before the first `Run2`** (which streams to tear, how the design-spec loops nest, which method each loop runs), how to **drive it adaptively while it runs** (classify the error trend → adjust damping / switch method / tighten the inner tolerance), how to **accelerate** a genuinely hard flowsheet (homotopy, equation-oriented finishing, global defaults), and how to **localize the failure** with the four-layer diagnostic loop.
>
> **Companion template:** `examples/case20_convergence_strategy.py` — dumps and write-tests the whole option surface on a live recycle flowsheet (verified run this session, EXIT=0).
>
> ⚠️ **This section also corrects three statements in §33/§38/`errors §1.10`.** Read §40.0 first if you have already internalised those sections.

### 40.0 Corrections to §33 / §38 that this session measured (do not skip)

| Earlier statement | What V11.0 actually did | Consequence |
|---|---|---|
| "Open `\Data\Convergence\Convergence\$OLVER01\Input\TEARS`, `InsertRow`+`SetLabel` to take over tearing" (§33.2) | **`$OLVER01\Input` does not exist on this build — `tree.FindNode(...\Input)` returns a node with `Elements.Count == 0`.** A minimal recycle converged to `ROWSTAT3=0` with an auto tear set and zero rows anywhere under `\Input`. | The §33.2 manual-tear route could not be reproduced here. The tear specification now lives in the **separate global object** `\Data\Convergence\Tear\Input` (§40.2). Verify on your build before relying on the old path. |
| "`$OLVERxx` has **no** `Input` node, so per-converger iteration limits cannot be set via COM — only the global `Conv-Options`" (`errors §1.10`, §38.2) | True for the **auto tear solvers** `$OLVER01`/`$OLVER02` (`Input == []`). **False for block-level convergence blocks**: on the Lurgi-methanol example the blocks `HX-202`, `HX-301`, `INNER` each expose a **26-field `Input`** — `MAXIT`, `TOL`, `WAIT`, `QMIN`, `QMAX`, `NACCELERATE`, `CONV_LEVEL`, `TERM_LEVEL`, `VAR_LEVEL`, `TVAR_LEVEL`, `COMPS`, `STATE`, `STEP`, `LOWER`, `UPPER`, `SCALE`, `RESTART` … | Per-loop convergence control **is** possible via COM — for the spec / user convergence blocks. Discover them by enumerating `\Data\Convergence\Convergence` (see §40.1), never by assuming `$OLVER01`. |
| "Success is `ROWSTAT3 == 0`" (§33.5, §38.4) | **`ROWSTAT3` is polymorphic.** In one run on the Lurgi flowsheet: `$OLVER01\Output\ROWSTAT3 == 0` (**int**) while `$OLVER02\Output\ROWSTAT3 == 'OK'` (**string**) — both converged (`CVSTAT=1`), `TOT_ITER` 123 and 342. | Compare **loosely**: `row in (0, "OK", "ok")` — a strict `== 0` test will silently mis-read a converged loop as unconverged. Same for the §38.4 driver's early-exit test. |

### 40.1 The five sub-objects of `\Data\Convergence` (the map nobody had)

`\Data\Convergence` has **seven** children on V11.0 — five of them are the convergence-strategy surface:

| Node | What it is | Verified shape |
|---|---|---|
| `Conv-Options\Input` | **The global option set** — method per loop type, every iteration cap, every `q` bound, weights, tolerances | **90 fields** (§40.1.1) |
| `Tear\Input` | **The global tear specification** (which components participate, trace threshold) | `{COMPS, STATE, TOL, TRACE}` — **read-only** (`AE_UNDERSPEC`, §40.2) |
| `Conv-Order\Input\CVBLOCK` | **Nesting order** — a row table whose rows carry convergence-block names in the desired nesting order | `CVBLOCK` is a row table; 2 unnamed rows on the Lurgi file |
| `Sequence` | **Custom calculation sequence** | exists, empty (`[]`) unless you define one |
| `EO-Conv-Options\Input` | **Equation-oriented mode options** — 212 fields incl. a real `HOMOTOPY` switch and `SOLVER` | §40.5 |
| `Convergence` | The convergence **blocks** themselves (`$OLVERxx` + `HX-202`/`HX-301`/`INNER`-style named blocks) | §40.1.2 |
| `Batch-Options` | batch-mode options (out of scope here) | — |

#### 40.1.1 `\Data\Convergence\Conv-Options\Input` — the 90 fields that matter (live defaults, MET, NRTL)

Read the whole node with `dump_node`; these are the ones the strategy layer drives. **All of the marked ones were write-tested this session (write → read-back OK).**

| Group | Fields (default) |
|---|---|
| Method per loop type | `TEAR_METHOD='WEGSTEIN'` · `SPEC_METHOD='SECANT'` · `COMB_METHOD='BROYDEN'` · `MSPEC_METHOD='BROYDEN'` · `OPT_METHOD='SQP'` (writes: only `SQP` accepted, tested) |
| Nesting | `SPEC_LOOP='INSIDE'` · `USER_LOOP='OUTSIDE'` — **enum is only `INSIDE`/`OUTSIDE`** (§40.3) |
| Iteration caps | `WEG_MAXIT=30` · `BR_MAXIT=30` · `NEW_MAXIT=30` · `SEC_MAXIT=30` · `DIR_MAXIT=30` · `SQP_MAXIT=30` · `BOBY_MAXIT=1000` · `BR_TMAXIT=9999` · `N_TMAXIT=9999` · `NEW_MAXPASS=99999` · `SQP_MAXPASS=99999` · `MAXLSPASS=3` · `NLIMIT=3` |
| Wegstein tuning | `WEG_WAIT=1` · `WEG_QMIN=-5.0` · `WEG_QMAX=0.0` · `NACCELERATE=1` · `CONST_ITER=2` |
| Broyden staged | `BR_WAIT=2` · `BR_QMIN=-5.0` · `BR_QMAX=0.0` · `BR_XTOL=1e-4` · `BR_TTOL=?` · `BR_TRATIO=?` |
| Newton | `NEW_WAIT=2` · `NEW_XTOL=1e-4` · `RED_FACTOR=0.2` · `N_QMIN=-5.0` · `N_QMAX=0.0` · `NEW_MAXPASS=99999` |
| Secant | `SEC_XTOL=1e-8` · `BRACKET='NO'` |
| Tear/loop weights | `TEAR_WEIGHT=1` · `LOOP_WEIGHT=1` |
| Tolerance & trace | `TOL=1e-4` · `VAR_MIN=1e-4` · `TRACEOPT='GRADUAL'`\* · `TRACE=?` · `CHECKSEQ='YES'` |
| Diagnostic history | `VARITERHIST='NO'` |
| Numerics | `CONV_TEST='KKT'` · `DERIVATIVE='FORWARD'` · `EQPENTYP='LINEAR'` · `INEQPENTYP='LINEAR'` · `MAX_STEP_SIZ=1.0` · `STEP_*` (flow/enth/heat/pres/siz = 0.01) · `INIT_REGION=0.1` · `FINAL_REGION=1e-6` · `INITPREF=1.0` · `PREFGROWI='10.0'` · `PREFGROWF=10.0` |
| Flags | `AFFECT='YES'` · `ACCELERATE=0` · `FLASH='YES'` · `STOP='YES'` · `UPDATE='NO'` · `EST_STEP='NO'` · `PENSCL='YES'` · `XFINAL='XLAST'` · `STATE='PH'` · `OPT_N_JAC='RED-FACTOR'` |

\* **`TRACEOPT` default is document-dependent**: `'GRADUAL'` on the Lurgi flowsheet, `'CUTOFF'` on a freshly built minimal recycle. Both are accepted on write; `'SKIP'`/`'ALL'`/`'IGNORE'` are rejected (`无效符号值`). Read the current value before you decide anything from it.

```python
# write-test the whole strategy layer in one go (all verified this session)
B = r"\Data\Convergence\Conv-Options\Input"
for k, v in (("TEAR_METHOD", "BROYDEN"), ("SPEC_METHOD", "SECANT"),
             ("WEG_MAXIT", 200), ("BR_MAXIT", 200), ("NEW_MAXIT", 200),
             ("WEG_WAIT", 4), ("NACCELERATE", 3), ("CONST_ITER", 3),
             ("WEG_QMIN", -2.0), ("WEG_QMAX", -0.5),      # narrow the q band -> calmer Wegstein
             ("BR_QMIN", -1.0), ("BR_QMAX", 0.0),
             ("TEAR_WEIGHT", 2), ("LOOP_WEIGHT", 5),      # bias tear-set selection
             ("SPEC_LOOP", "OUTSIDE"), ("USER_LOOP", "INSIDE"),
             ("BRACKET", "YES"), ("CHECKSEQ", "YES"), ("VARITERHIST", "YES")):
    n = tree.FindNode(B + "\\" + k)
    if n is not None:
        try: n.Value = v
        except Exception as e: print("  %-14s rejected: %s" % (k, str(e)[:50]))
```
Re-pin this block **before every `Run2`** on a reloaded tree — `Export`/`InitFromFile` resets it, exactly like `DAMPING=SEVERE` and `set_iter_caps` (§38.2).

#### 40.1.2 The convergence blocks under `Conv-Options`' sibling `Convergence`

`tree.FindNode(r"\Data\Convergence\Convergence")` on the Lurgi-methanol flowsheet returned **five** blocks:

```
['$OLVER01', '$OLVER02', 'HX-202', 'HX-301', 'INNER']
    $OLVER01  Input=[]                                  ROWSTAT3=0     TOT_ITER=123  CVSTAT=1
    $OLVER02  Input=[]                                  ROWSTAT3='OK'  TOT_ITER=342  CVSTAT=0
    HX-202    Input=[26 fields incl. MAXIT/TOL/WAIT/...] ROWSTAT3=0     TOT_ITER=3    CVSTAT=1
    HX-301    Input=[same 26 fields]                     ROWSTAT3=0     TOT_ITER=2    CVSTAT=1
    INNER     Input=[same 26 fields]                     ROWSTAT3=0     TOT_ITER=42   CVSTAT=1
```

Three practical consequences:

1. **Never hard-code `$OLVER01`.** Enumerate the parent, then classify: blocks whose name starts with `$OLVER` are the **auto tear solvers** (no `Input`); the rest are **block-level convergence blocks** (design-spec / user convergence) and *do* have `Input`.
2. **The block-level `Input` is where you set a per-loop `MAXIT`/`TOL`** — the report's "tighten the *inner* loop's tolerance" is implementable:
   ```python
   base = r"\Data\Convergence\Convergence\%s\Input" % "INNER"
   tree.FindNode(base + r"\MAXIT").Value = 100
   tree.FindNode(base + r"\TOL" + "\\" + <row>).Value = 1e-6      # TOL is a NAME-KEYED row table!
   ```
   ⚠️ **`TOL` / `STATE` / `TRACE` inside that `Input` are row tables keyed by an internal spec id** — the Lurgi `INNER` block read `STATE\S27='PH'`, `TOL\S27=5e-05`, `TRACE\S27=None`. Same name-keyed-table trap as §39.2: enumerate `Elements.ItemName(i)` and key by that name; a plain `...\TOL` write goes nowhere.
3. **A convergence block cannot be created from COM.** Re-verified with all three plausible spellings — `Elements.Add("CV1")`, `Add("CV1!CONVERGENCE")`, `Add("CV1!SOLVER")` → `Aspen.MicroDMS: Unable create object`. This confirms §33.4/§17.2 from a second angle: to add a convergence block you must do it in the GUI or by `.bkp` surgery.

**Solver `Output` (78 fields)** — the readable verdict surface: `ROWSTAT`(str, `'OK'`) · `ROWSTAT2` · `ROWSTAT3` · `BLKSTAT` · `CVSTAT` · `CVSTATDS` · `ERR_TOL` · `ERR_TOL2`(list) · `ERR6`/`ERRTOL6` · `TOT_ITER` · `LAST_ITER` · `PER_ERROR` · `PROPSTAT` · `NUMBER` · `STRMID`/`STREAMID`/`SUBSTRM` · `VARID`/`VARNUM`/`VAR_VAL`/`VAR_UNIT`/`VAR_REFID` · `LINE1..LINE46` · `ELEMENT2`/`ELEMID` · `OLD_VAR` · `DESCRIPTION`.

> ⚠️ **`ERR_TOL2` semantics are document-dependent — enumerate, don't index blindly.** On the minimal recycle it was a **list node with `Elements.Count == 3` (== `TOT_ITER`)** holding `[None, 8000.0, 3555.55556]`; the scalar `ERR_TOL` beside it read the integer `1`. Those are *not* the "per-element fractions trending to zero" §38.1 describes (that behaviour was measured on PO/SM). Treat the `ERR_TOL*` family as **a to-be-enumerated list whose meaning you must confirm on your own document**, and use **`ROWSTAT3` (loose compare) + `TOT_ITER` vs the cap** as the decision inputs.

### 40.2 Convergence-path planning

#### (a) Tear selection
- **Prefer a stream that stays nearly constant.** In a reaction–separation loop, tear the **separator's recycle back to the reactor**, not the reactor outlet (the outlet swings with conversion, so it is a terrible fixed-point variable). The chosen tear stream's own `Input` is its initial guess (§33.3 Path A).
- **Avoid a redundant tear set.** Too many tears and Aspen "may ignore some tears or find an inefficient sequence"; leave one stream free and let the analyser choose the rest. `CHECKSEQ` (default `'YES'` in `Conv-Options`) is the built-in sequence check.
- **Reduce the tear variable count with a component group.** `Conv-Options\Input\{COMPS, NCONDITIONS}` and the global `Tear\Input\COMPS` are the slots for "only these components participate in the tear test" — so a component that is always zero or always constant drops out of the convergence test.
- **Weights bias the analyser's tear-set choice: `TEAR_WEIGHT` (minimize the number of tear *variables*) and `LOOP_WEIGHT` (minimize the number of tear *loops*)** — both default `1`, both **verified writable**. For a big flowsheet with many nested loops, raising `LOOP_WEIGHT` (tested `5`) biases toward fewer loops, which is usually the easier problem.
- **Initial estimate is the highest-leverage input — and `F_tear` is the variable that matters most.** The study's case is blunt: with the wrong total tear flow, Aspen fails even when the tear stream's final composition/T/P are supplied correctly; with a good `F_tear` estimate the same case closes. Practically: **write a material-balance estimate of the recycle's total molar flow into the tear stream's `Input\FLOW\MIXED\{comp}`** (§9 iron rule + §33.3 Path A) before the first `Run2`. A zero (Aspen's default) is the worst possible start.

#### (b) The global tear object is **not** COM-writable
```python
# \Data\Convergence\Tear\Input  ->  {COMPS, STATE, TOL, TRACE}
n = tree.FindNode(r"\Data\Convergence\Tear\Input\TOL")
n.Value = 1e-4      # -> AE_UNDERSPEC   (same for STATE, TRACE)
```
The Component-Group / trace-threshold tear specification must be set **in the GUI or by `.bkp` surgery** — this is the same unwritable family as `FLOWBASE`/`BASIS` (§30.4) and the binary-parameter nodes (§36.1). Everything in **`Conv-Options\Input`** *is* writable, so drive the strategy layer from there and treat `Tear\Input` as read-only.

### 40.3 Nesting order: Design-Spec nesting, User nesting, and `Conv-Order`

- **`Conv-Options\Input\SPEC_LOOP`** = whether the design-spec loops nest **`INSIDE`** (default) or **`OUTSIDE`** the tear-stream loop.
  - `INSIDE` when the design spec barely affects the tear stream but the tear stream strongly affects the spec (the usual case).
  - `OUTSIDE` when the spec's manipulated variable strongly drives an outer tear stream.
- **`Conv-Options\Input\USER_LOOP`** (default `OUTSIDE`) = the same for *user-defined* convergence blocks, and it takes precedence over `SPEC_LOOP` for those blocks.
- ⚠️ **The study's "Simultaneous" nesting mode is NOT reachable through `SPEC_LOOP`/`USER_LOOP` on V11.0.** Only `INSIDE` and `OUTSIDE` are accepted; `SIMULTANEOUS`, `SIMUL`, `BOTH`, `SAME`, `TOGETHER`, `COMBINED`, `NESTED`, `PARALLEL` were **all** rejected with `无效符号值`. If you need the two loops solved together, do it by method (`TEAR_METHOD='BROYDEN'` + generous caps) rather than by an enum value that does not exist.
- **`\Data\Convergence\Conv-Order\Input\CVBLOCK` is the explicit nesting-order table.** Its rows carry convergence-block names in the order you want them nested (the Lurgi file shows 2 unnamed rows = default order, so the table is populated only when you override). Read the row labels first; write rows only after enumerating the real block names from §40.1.2 — this is the COM home of the GUI's "Conv Order" form.
- **`\Data\Convergence\Sequence`** is the custom **calculation-sequence** object; it is empty unless you define one, and it corresponds to the GUI's "Sequence Specifications" page.
- **Tolerance nesting rule:** when design specs are nested deeply, the inner loop's tolerance must be **tighter than the outer's** — the study quotes outer tear tol `1e-3` ⇒ inner spec tol `~1e-5`. In COM terms that is a per-block write on the **block-level** convergence block's `Input` (§40.1.2), not on `$OLVERxx`.
- ⚠️ **Do not trust the requested order blindly.** Aspen's own documentation warns that when an outer loop's tear is recalculated inside an inner loop, the generated sequence may not follow the requested nesting preference. Verify what actually ran: `VARITERHIST='YES'` (verified writable) turns on the variable/iteration history, and the ordering shows up in the solver `Output`'s `LINE1..LINE46` / `VAR_*` fields — **not** through a `>`-prefix parse of a control-panel string, which is a GUI/`.his` convenience the COM tree does not expose as a node.

### 40.4 Method layering and parameter tuning

| Method | Use for | Character | COM field |
|---|---|---|---|
| **Wegstein** | tear streams (default) | fastest, ignores inter-variable coupling | `TEAR_METHOD='WEGSTEIN'` |
| **Direct** | a fix when Wegstein oscillates | slow but cannot overshoot | `TEAR_METHOD='DIRECT'` |
| **Broyden** | several tears + specs together | handles coupling; can be unstable on stiff kinetics | `TEAR_METHOD='BROYDEN'`, `COMB_METHOD`, `MSPEC_METHOD` |
| **Newton** | when Broyden fails | most stable, most expensive per iteration | `TEAR_METHOD='NEWTON'` |
| **Secant** | a single design spec | the design-spec default | `SPEC_METHOD='SECANT'` |
| **SQP** | constrained optimization | inequality constraints | `OPT_METHOD='SQP'`, `SQP_OPT_METH`, `SQP_TOL`, `SQP_WAIT`, `SQP_MAXIT`, `SQP_QMIN/QMAX` |

**The method ladder, in the order to apply it** (all steps are `Conv-Options` writes — cheap, reversible, no modelling change):

1. **Headroom first.** `WEG_MAXIT`/`BR_MAXIT`/`NEW_MAXIT` → `200` (§38.2). Free; do it before anything else.
2. **Calm the accelerator before abandoning it.** When Wegstein hunts: `WEG_WAIT` `1`→`3..5` (a few plain direct substitutions before acceleration starts), `CONST_ITER` `2`→`3` (direct steps sprinkled between accelerated ones), then **narrow the q band** — `WEG_QMIN` `-5.0`→`-2.0` (or even `-1.0`) and `WEG_QMAX` `0.0`. Verified writable. A narrower band caps how far each extrapolation may jump, which is exactly what a hunting loop needs.
3. **Only then switch method** to `BROYDEN` (raise `BR_MAXIT` together), and remember the switch **renames the solver** — measured twice this session: `WEGSTEIN`→`BROYDEN` turned `$OLVER01` into **`$OLVER02`** (Lurgi flowsheet) and `$OLVER02` into **`$OLVER03`** (the `case20` template's own run). `§1.10` predicted `$OLVER01`→`$OLVER03`; the number is *any* free index — re-discover with `find_solver()`, never remember a name.
4. **Broyden damping.** When Broyden still oscillates, damp: the study's ladder is `1.0` → `0.5` (slight hunting) → `0.3` (clear hunting) → `0.1` (diverging) → `0.05` (strongly diverging), with `0.1..0.001` for very stiff kinetics. **Lowering damping multiplies the iterations needed (×5–10 for 0.1)** — always raise `MAXIT` in the same breath. ⚠️ **Do not confuse this with `DAMPING=SEVERE`** (`errors §1.2`): `DAMPING` is a *RadFrac block* setting and is mandatory for the whole flowsheet; the damping factor here is the *convergence-block* damping (`DAMP-*` family). They are different knobs on different objects.
5. **Newton last**, with `RED_FACTOR` (`0.2` default) controlling how many iterations reuse one Jacobian before it is rebuilt, and `NEW_XTOL=1e-4` as the manipulated-variable stop test. `MAX_STEP_SIZ` (`1.0`) and the `STEP_*` fractions (`0.01`) bound the finite-difference perturbation used to build the Jacobian.
6. **Design specs**: leave them on `SECANT`; when the spec error is **flat** over a range of the manipulated variable (an insensitive spec, §40.6 layer 3) set **`BRACKET='YES'`** (verified writable) so the secant search brackets the root instead of extrapolating off a plateau.
7. **Global defaults before per-loop edits.** For a flowsheet with dozens of loops, set the shared defaults once in `Conv-Options` (they are the defaults for every *system-generated* convergence block) and only then hand-tune the two or three genuinely difficult blocks via their own `Input` (§40.1.2).

### 40.5 Acceleration

**(a) Homotopy / continuation — the strongest recovery lever, and V11 exposes a real switch.**
`\Data\Convergence\EO-Conv-Options\Input\HOMOTOPY` was `'NO'` by default and **accepted `'YES'`** this session (with `INIHOMSTEP=0.1`, `MAXHOMSTEP=1.0`, `MINHOMSTEP=0.01`, read back `MINHOMSTEP ← 0.005` OK). Two bounds traps found while write-testing: **`MAXHOMSTEP ← 2.0` → `值超出范围`** (its ceiling is the default `1.0`) and **`DIAGLEVEL ← 5` → `值超出范围`** (the EO `DIAGLEVEL` is *not* the control-panel diagnostic level; do not try to raise it to 5). Sibling EO fields verified writable: `SOLVER ← 'DMO'`, `MAXIT ← 60`, `WAIT ← 2`, `QMIN ← -5.0`, `QMAX ← 0.0`.
For the **sequential-modular** solver there is no `HOMOTOPY` node — implement continuation *in the model* instead, which is what the study recommends and what this skill can already do with its verified primitives:
- **Property-method continuation** — solve on a simple method first, then switch: `GOPSETNAME` `IDEAL` → `NRTL`/`UNIQUAC` (§2), `Reinit()` + `Run2` between (§35).
- **Reaction-rate continuation** — start with the reaction effectively off (scale `EXTENT`/`CONV`/`PRE_EXP` down, §30.3/§28.7), converge, then restore it in steps.
- **T/P ramp** — write a mild `TEMP`/`PRES`, converge, then walk to the target (`STEP_FLOW`/`STEP_PRES` in `Conv-Options` are the solver's own step fractions; the ramp itself is yours).

**(b) Equation-oriented mode as a *finisher*, not a starter.** `EO-Conv-Options` is the option surface for it. Use the SM solver to get a converged flowsheet first, then switch on EO for fast re-solves across a parameter sweep. Note the study's caution (and Aspen's own requirement) that EO normally *requires* a converged SM starting point.

**(c) Parallel / batch.** For large case sweeps, parallelism means **several Aspen processes**, not several threads in one COM session — a single COM session is strictly serial (`Run2` blocks, §34.1). Practical rules for a sweep driver: run each case in its own `DispatchEx` + `Quit` (§13.4 hygiene), wrap every `Run2` in `run_with_watchdog` (§34), and **choose the poll interval deliberately** — polling `IsRunning` at millisecond resolution hammers the COM channel and *slows* the solve; poll at ~0.5–1 s, start with a `120–300 s` timeout, then set the production timeout from the measured P95 of a pilot batch. On timeout, log → discard the instance → rebuild → next case.

### 40.6 The adaptive diagnostic loop (four layers)

**Layer 1 — read the verdict, not the vibe.** Per solver block: `ROWSTAT3` (**loose compare**, §40.0), `TOT_ITER` vs the cap you set, `CVSTAT`, `PER_ERROR`; and globally `\Data\Results Summary\Run-Status\Output\CVSTAT == 0` + `PER_ERROR == 0` (`errors §1.9`).

**Layer 2 — classify the trend, then act.** This is §38.1's table with the "stalled" mode added:

| `ERR_TOL*` behaviour | Diagnosis | Action (in order) |
|---|---|---|
| falling monotonically, run stopped at `TOT_ITER ≈ *_MAXIT` | **monotone trending** — just capped | caps → 200 (§38.2) → replace tear (§38.3) |
| oscillating with a **shrinking** envelope | **Wegstein hunting** | `WEG_WAIT↑`, `CONST_ITER↑`, narrow `WEG_QMIN/QMAX` → `BROYDEN` |
| **flat**, or oscillating with a **constant/growing** envelope, or a stream flow ≤ 0 | **divergent / bad attractor** | do **not** raise caps. §30: spec policy, `RStoic EXTENT`, `DAMPING=SEVERE`, a better tear set |
| falls to a threshold at ~8 iterations and **stalls** | **the *inner* loop's tolerance is too loose** — its residual error is being amplified by the outer loop | tighten the inner **block-level** convergence block's `TOL` (`Input\TOL\<row>`, §40.1.2); the outer loop then resumes |

**Layer 3 — inspect the histories.** With `VARITERHIST='YES'`, the solver `Output` exposes the per-iteration fields (`LINE1..LINE46`, `VAR_VAL*`, `VARID`/`VARNUM`, `ERR_TOL2`). The GUI's "Tear History"/"Spec History" plots are built from exactly these; from COM, enumerate the list nodes and read them in order. A **spec error that is flat over a range of the manipulated variable** is the classic "insensitive specification" — fix it by choosing a different manipulated variable, or by `BRACKET='YES'` (§40.4 step 6).

**Layer 4 — raise the diagnostic detail only when Layer 2 is ambiguous.** The study's "diagnostic level 5 prints every unconverged variable" is a *control-panel* setting; on COM the equivalent is simply to enumerate and print the whole solver `Output` (78 fields) plus the block-level `Input`, and to scan the newest `.his`/`.inm` for translation errors — which remain **invisible to `BLKSTAT`** (§39.8).

**The seven-step localization flow** (adapted to COM):

1. Wegstein oscillates → `TEAR_METHOD='DIRECT'` (slow, but cannot overshoot) or narrow the q band (§40.4 step 2).
2. Still oscillating → **check that every component has an outlet.** A component with no outlet accumulates in the loop forever → guaranteed non-convergence.
3. Still oscillating → check whether a **design-spec loop inside** the tear loop is unconverged (§40.1.2 block-level `TOL`).
4. Oscillation stops → switch back to `WEGSTEIN`/`BROYDEN` for speed.
5. Inspect the spec results: unreachable inside the manipulated-variable bounds → accept the solution or widen the bounds; insensitive → different manipulated variable or delete the spec; insensitive *over a range* → better initial guess, finer bounds, or `BRACKET='YES'`; insensitive *because of bad nesting* → §40.3.
6. Reorder with `Conv-Order\Input\CVBLOCK` / `Sequence` (§40.3).
7. Every block converged but the overall balance is off → **look at the Fortran/Calculator blocks** (ordering: `Read`/`Write Variables` for regular Fortran blocks, `Execute` for initialization blocks). This is a real category: the study lists it explicitly, and it is the one failure mode where the convergence machinery is innocent.

### 40.7 The strategy-layer recipe (copy this)

```python
def plan_convergence(tree, *, method="WEGSTEIN", caps=200, wait=4,
                     qmin=-2.0, qmax=-0.5, loop_weight=5,
                     spec_loop="INSIDE", user_loop="OUTSIDE"):
    """One call = the whole pre-run convergence plan in Conv-Options."""
    B = r"\Data\Convergence\Conv-Options\Input"
    plan = {"TEAR_METHOD": method, "SPEC_METHOD": "SECANT",
            "WEG_MAXIT": caps, "BR_MAXIT": caps, "NEW_MAXIT": caps,
            "SEC_MAXIT": caps, "DIR_MAXIT": caps, "SQP_MAXIT": caps, "BOBY_MAXIT": caps,
            "WEG_WAIT": wait, "NACCELERATE": 3, "CONST_ITER": 3,
            "WEG_QMIN": qmin, "WEG_QMAX": qmax,
            "TEAR_WEIGHT": 1, "LOOP_WEIGHT": loop_weight,
            "SPEC_LOOP": spec_loop, "USER_LOOP": user_loop,
            "CHECKSEQ": "YES", "VARITERHIST": "YES"}
    for k, v in plan.items():
        n = tree.FindNode(B + "\\" + k)
        if n is None:
            continue
        try:
            n.Value = v
        except Exception as e:
            print("  plan: %-14s rejected (%s)" % (k, str(e)[:45]))
    return plan

# plan_convergence only writes the GLOBAL Conv-Options caps (now all 7 tear-method caps).
# For the remaining cap surfaces — block-level convergence-block MAXIT, RadFrac
# MAXOL/MAXIL/LL_MAXIT/RS_MAXIT, EO-mode MAXIT, and per-block FLASH_MAXIT — call
# `set_all_iter_caps(tree, caps)` from common_aspen: it pins every algorithm's
# iteration cap in ONE call. detect_trending(tree) tells you when to call it.


def solver_verdict(tree):
    """Enumerate EVERY convergence block and classify it. Never assume $OLVER01."""
    out = {}
    parent = tree.FindNode(r"\Data\Convergence\Convergence")
    if parent is None:
        return out
    for i in range(parent.Elements.Count):
        nm = parent.Elements.ItemName(i)
        O = r"\Data\Convergence\Convergence\%s\Output" % nm
        I = r"\Data\Convergence\Convergence\%s\Input" % nm

        def g(p, d=None):
            n = tree.FindNode(p)
            if n is None:
                return d
            try:
                return n.Value
            except Exception:
                return d

        row = g(O + r"\ROWSTAT3")
        out[nm] = {
            "kind": "tear-solver" if nm.upper().startswith("$OLVER") else "block-level",
            "has_input": tree.FindNode(I) is not None
                          and getattr(tree.FindNode(I).Elements, "Count", 0) > 0,
            "ROWSTAT3": row,
            "converged": row in (0, "OK", "ok"),      # POLYMORPHIC -- loose compare
            "TOT_ITER": g(O + r"\TOT_ITER"),
            "CVSTAT": g(O + r"\CVSTAT"),
            "PER_ERROR": g(O + r"\PER_ERROR"),
        }
    return out
```

### 40.8 COM realization map (what a concept becomes in the tree)

| Strategy concept | COM home | Status |
|---|---|---|
| Tear method per loop type | `Conv-Options\Input\{TEAR,SPEC,COMB,MSPEC,OPT}_METHOD` | ✅ write-verified |
| Iteration caps — global tear-method caps | `Conv-Options\Input\{WEG,BR,NEW,SEC,DIR,SQP,BOBY}_MAXIT` | ✅ written 200 (one call: `set_all_iter_caps`) |
| Iteration caps — block-level convergence block | `<block>\Input\MAXIT` (named block, not `$OLVERxx`) | ✅ `set_all_iter_caps` writes 200 |
| Iteration caps — RadFrac block | `MAXOL`/`RS_MAXIT`→200, `MAXIL`→50, `LL_MAXIT`→100 (legal ceilings) | ✅ `set_all_iter_caps` clamps + writes |
| Iteration caps — EO mode | `EO-Conv-Options\Input\MAXIT` | ✅ `set_all_iter_caps` writes 200 if present |
| Iteration caps — flash | `Blocks\<blk>\Input\FLASH_MAXIT` | ✅ `set_all_iter_caps` writes 200 |
| Trend gate | `detect_trending(tree)` → `trending=True` ⇒ call `set_all_iter_caps(200)` | ✅ reads CVSTAT/ROWSTAT3/TOT_ITER per solver |
| Wegstein `Wait` / direct-substitution steps / acceleration steps | `WEG_WAIT`, `CONST_ITER`, `NACCELERATE` | ✅ written (`4`, `3`, `3`) |
| Wegstein/Broyden/Newton q-bounds | `{WEG,BR,N,SQP}_QMIN` / `_QMAX` | ✅ written (`-2.0/-0.5`, `-1.0/0.0`) |
| Tear-variable / tear-loop weights | `TEAR_WEIGHT`, `LOOP_WEIGHT` | ✅ written (`2`, `5`) |
| Design-Spec nesting | `SPEC_LOOP` — **only `INSIDE`/`OUTSIDE`** | ✅ write-verified; `SIMULTANEOUS` **rejected** |
| User nesting (takes precedence) | `USER_LOOP` — only `INSIDE`/`OUTSIDE` | ✅ write-verified |
| Explicit nesting order | `Conv-Order\Input\CVBLOCK` (row table of block names) | ✅ observed (2 unnamed rows) |
| Custom calculation sequence | `\Data\Convergence\Sequence` | ✅ observed (empty) |
| Secant bracket for insensitive specs | `BRACKET` | ✅ written `'YES'` |
| Sequence check | `CHECKSEQ` | ✅ written `'YES'` |
| Global tolerance | `TOL`, `VAR_MIN` | ✅ written |
| Iteration-history recording | `VARITERHIST` | ✅ written `'YES'` |
| Component Group for tear variables | `Tear\Input\COMPS` (+ `Conv-Options\Input\COMPS`, `NCONDITIONS`) | ⚠️ exists; **write → `AE_UNDERSPEC`** |
| Trace threshold | `Tear\Input\TRACE`, `Conv-Options\Input\TRACEOPT` | ⚠️ `Tear` write rejected; `TRACEOPT` writable (doc-dependent default) |
| Per-loop `MAXIT`/`TOL` | **block-level** convergence block `Input` (e.g. `INNER\Input\MAXIT`, `\Input\TOL\<row>`) | ✅ `Input` with 26 fields observed; `TOL` is a name-keyed row table |
| Homotopy (EO) | `EO-Conv-Options\Input\HOMOTOPY` (`NO`→`YES` OK), `INIHOMSTEP`/`MINHOMSTEP`; `MAXHOMSTEP ≤ 1.0` | ✅ write-verified (incl. the two range traps) |
| EO solver selection | `EO-Conv-Options\Input\SOLVER` (`'DMO'`), `MAXIT`, `WAIT`, `QMIN/QMAX` | ✅ write-verified |
| Create a convergence block | `Convergence.Elements.Add(...)` | ❌ **fails** — `Aspen.MicroDMS: Unable create object` (3 spellings tried) |
| Per-converger limit on an *auto tear solver* | `$OLVERxx\Input` | ❌ **no `Input` node** (unchanged from §1.10) |
| Convergence verdict | `Output\{ROWSTAT3, TOT_ITER, CVSTAT, PER_ERROR}` | ✅ observed — **`ROWSTAT3` polymorphic** |

### 40.9 Honest scope

- **Field-verified on V11.0 this session:** the seven children of `\Data\Convergence`; the **90 fields** of `Conv-Options\Input`; the write/read-back of every ✅ row in §40.8; the **enum rejection** of `SIMULTANEOUS` for `SPEC_LOOP`/`USER_LOOP`; the **five** convergence blocks on the Lurgi flowsheet and the **26-field `Input`** of the three block-level ones (incl. the name-keyed `TOL\S27`); the **78-field solver `Output`** and `ROWSTAT3`'s polymorphism (`0` on `$OLVER01`, `'OK'` on `$OLVER02`); `EO-Conv-Options\Input` (212 fields) with `HOMOTOPY` writable and the `MAXHOMSTEP`/`DIAGLEVEL` range ceilings; `Tear\Input` being **non-writable**; the solver **rename** `$OLVER01`→`$OLVER02` on a `TEAR_METHOD` change; and the **COM-create failure** for convergence blocks. Template `examples/case20_convergence_strategy.py`.
- **Report-derived, NOT re-measured here (treat as engineering guidance):** the parameter-recommendation ladders (e.g. "`WEG_WAIT` 3–5", "Broyden damping 0.5→0.3→0.1→0.05"), the "tighten the inner tolerance to `1e-5` when the outer is `1e-3`" rule, the claim that a stall at ~8 iterations means an inner-tolerance problem, and the *magnitudes* quoted for homotopy (an 88 %-vs-21 % convergence-rate comparison against Aspen's built-in solver, from a 2024 Chinese-language study) and for `F_tear` sensitivity (`F_tear ≥ 167 mol/s` on one MIT test case). The **knobs exist and are writable** — the numbers attached to them are someone else's measurements, so **verify on your case before publishing a speed-up**.
- **Not measurable through this tree at all:** the control-panel "`>`-prefix nesting depth" readout the study proposes to parse, and the "diagnostic level 5" verbose table. Both are GUI/`.his` features. Use §40.3 (`VARITERHIST` + `Conv-Order`) and §40.6 Layer 4 (enumerate the solver `Output` + scan the `.his`) instead.
- **Relationship to the earlier sections:** §40 supersedes nothing — it **layers above** §30.1 (which introduced `TEAR_METHOD`), §33 (tear tables), §38 (the cap/replace rescue) and `errors §1.10` (which is right about `$OLVERxx` and wrong only in generalising it to *all* convergence blocks). When §40 and an earlier section disagree, the §40 measurement wins and §40.0 says why.

---
