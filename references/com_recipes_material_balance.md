# §43 Material Balance — the Closed-form Mass Balance Methodology (v3.9.0, OPTIONAL)

> **Status: methodology + algebra verified (when a pre-flight is done, it is worked through by the
> LLM itself, §43.0.1; the shipped Python helpers are an *optional* independent re-check, not the
> method); the Aspen half is the already-verified reference duty of `examples/v11_fast_radfrac_designspec.py`,
> re-measured live in `examples/case22_material_balance_first.py`.** See §43.10 honest scope.
> **The pre-flight is OPTIONAL and never a prerequisite for building and simulating** — use it when
> it helps (feasibility ceiling, recycle fixed point, catching flowsheet bugs early), skip it when
> the task does not need it.

## 43.0 The method (optional, v3.9.0)

When you choose to do a material balance (optional — never required before building), the stages are:

| # | Stage | Who / what does it | Energy? |
|---|---|---|---|
| 1 | **物料衡算 (material balance) — pre-flight** | **the LLM itself** — reasoned out and written down in the reply (optionally cross-checked with `examples/material_balance.py`) | **No.** No energy balance at all. |
| 2 | Build the flowsheet and simulate | Aspen Plus via COM (§1–§8) | — |
| 3 | **能量衡算 (energy balance)** | **read it out of Aspen** (`QNET` / `COND_DUTY` / `REB_DUTY` / `BRAKE` / utility usage) | Yes — the engine does it |

### 43.0.1 Who does stage 1 (when you do one): the LLM, not a script

**When a material balance is done, it is the LLM's own work product.** Do not reach for a script to "do" stage 1,
and do not treat a helper's output as the balance. Concretely:

- **Reason it out and write it down.** Derive the mass balance from the problem statement with the
  five closed forms of §43.5, and present it in the reply as a table in **kg/h** (plus the totals,
  the closure residual, the splits you will write into Aspen, the feasibility ceiling and the DOF
  count). The user must be able to read the balance and check the arithmetic — a ".py ran and
  printed a table" is not a substitute for a stated balance.
- **Do the arithmetic exactly, and show it.** Keep units explicit, state the molecular weights you
  used, and show the intermediate numbers. This is short algebra: a two-product split is two
  equations, a reactor is one extent, a loop is one recurrence. It is well within reach without
  any computation tool, and doing it in the open is what makes the later comparison meaningful.
- **`examples/material_balance.py` is an optional re-check, never the authority.** Use it when a
  number is worth independently confirming (many components, a long recycle, a check the user asked
  for) or when the flowsheet is a **recycle loop** and you want the fixed point computed quickly.
  Say so when you use it ("cross-checked with the helper") — and if it disagrees with your hand
  arithmetic, **find the discrepancy before building anything**; a disagreement there is always an
  algebra or unit mistake, never a modelling choice. Never present the helper's table as if the
  reasoning had not happened; the reasoning *is* the deliverable.
- **Never hand the whole stage to a script you did not reason about first.** A tool turns a
  "thinking" step into a "typing" step, and the value of stage 1 is entirely in the thinking (the
  feasibility ceiling and the DOF count are *judgements*, not outputs of a function).

Three sentences of justification, which are also the rules for what may be computed where:

1. **The mass balance is property-free.** It closes on stoichiometry, split fractions and
   recoveries alone — it does not need a property method, a phase-equilibrium model, a Cp
   correlation or a databank. That means it is *completely determined* before you have made a
   single modelling decision, and it is therefore the only balance you can compute **before**
   the flowsheet exists. Use it to fix the flowsheet's targets and to sanity-check it afterwards.
2. **The energy balance is not property-free.** Duties need Cp(T), ΔHvap(T), mixing enthalpies,
   phase splits and the enthalpy reference state — i.e. exactly the things a property package
   exists to supply. Hand-computing them is slower than one `Run2()` *and* less accurate, and it
   is the single largest source of "my hand calculation disagrees with Aspen" confusion.
   **So: never hand-compute a duty as the deliverable. Read it from Aspen.**
3. **The two must not be interleaved.** A pre-flight that also guesses duties tempts you to
   *tune the flowsheet to match the guess*. Keep the pre-flight pure mass, and let the engine own
   energy — then compare.

**The one permitted hand-energy use**: an *order-of-magnitude* cross-check of an Aspen duty
(`m·Cp·ΔT`, `m·ΔHvap`) as a **reasonableness flag only**, labelled as such in the report. If the
engine's number is 10× away from the crude estimate, that is a signal to investigate; it is never
a correction to apply, and it is never reported as "the duty".

## 43.1 What the pre-flight delivers (the checklist)

Do not start Aspen until the pre-flight has produced all five of these:

1. **A stream table in mass units** — every stream, every component, **kg/h**, plus totals.
   Mass is the right pre-flight currency because it is conserved regardless of what reacts or
   which phase a component leaves in; mole balances are *not* conserved across reactors and must
   be derived from extent (§43.5.5), not assumed.
2. **Closure** — `Σ in − Σ out` per component and overall, as a *relative* residual:
   `|Σin − Σout| / max(Σin, Σout) ≤ 1e-9`. Print the residual; a pre-flight that "looks right" but
   never printed a number is not a pre-flight.
3. **Split fractions / recoveries per unit** — the numbers you are going to *write into* Aspen
   (`BASIS_D`, `BASIS_B`, `BASIS_RR`, split tables, conversion). Deciding them on paper costs
   seconds; discovering they are infeasible inside Aspen costs a `Run2()` each (≈13 s per cycle
   with connect+Quit, §42).
4. **The feasibility ceiling** — the sharp-split / stoichiometric / azeotrope limit on the
   target. If the requested purity is above it, say so in the pre-flight and stop; no amount of
   simulation will reach it (§43.5.3, and the `D_max` corner of §43.5.4 which is *exactly* the
   trap the v3.8.0 reference case documents).
5. **A degrees-of-freedom (DOF) count** — unknowns minus independent equations, per unit and
   globally, equal to zero before you open Aspen. A flowsheet that is short one spec converges to
   nonsense or does not converge at all; the DOF count is where you find that out for free.

## 43.2 What the pre-flight does NOT contain

Explicitly out of scope for stage 1 — all of these belong to stage 3 (Aspen):

- heater / cooler / condenser / reboiler **duties** (`QNET`, `COND_DUTY`, `REB_DUTY`);
- **outlet temperatures** from an enthalpy balance, adiabatic flame/mix temperatures, the
  temperature a stream reaches after a heat exchanger;
- **compressor / pump work** and brake power;
- **VLE-derived temperatures and compositions** (bubble/dew points, flash splits);
- **the reflux ratio / stage count needed to reach a purity** — that is separation *work*, a
  stage-3 answer (start from DSTWU §26 if you need a seed value, then let the engine refine it).

The common failure mode this list prevents: "I computed Q = 3.2 MW by hand and Aspen says
2.7 MW" — a non-problem that burns an hour. Aspen is the authority; the hand number is a flag.

## 43.3 Handing the pre-flight result to Aspen (units)

The pre-flight speaks **kg/h**; Aspen input nodes speak the document's unit set. **You do this
conversion yourself** (it is `kg/h ÷ MW` — do it explicitly and show the numbers); the helper is
only there if you want the arithmetic re-checked:

```python
# by hand (preferred -- show these numbers in the reply):
#   METHANOL: 5000 / 32.04186 = 156.0459 kmol/h ;  WATER: 5000 / 18.01528 = 277.5422 kmol/h
# optional cross-check with the helper:
from material_balance import to_kmolh                       # kg/h -> kmol/h
to_kmolh({"METHANOL": 5000.0, "WATER": 5000.0})             # MET = K / atm / kmol/h (§1.6)
```

Rules for the hand-off (these are the ones that have actually bitten):

- **Feed the pre-flight numbers in as *inputs*, never as expectations to be tuned towards.**
  `set_feed()` takes per-component **kmol/h** in the MET set (§6); mass→mole conversion is
  mandatory and is where most "Aspen disagrees with my balance" reports originate.
- **Re-read the results in mass.** `stream_res()` returns `MASSFLMX` and `MASSFRAC` — compare
  *those* against the pre-flight table, not the mole numbers, so the comparison is apples to apples.
- **Component ids ≤ 8 chars** (§42.6) — validate the pre-flight's component names *before* the
  first `InsertRow`, because a rejected id leaves an undeletable `#N` row behind (§42.7).
- **Do not convert temperatures here.** The pre-flight has no temperatures. Anything you are
  tempted to write into `Input\TEMP` at stage 2 is a *specified* operating condition from the
  user, not a pre-flight result.

## 43.4 The comparison step (stage 3, after the run)

Once Aspen has run, close the loop — this is what makes the pre-flight worth doing. Compare in
**two tiers**, because they answer different questions and fail for different reasons:

```python
# tier 1 -- does the ENGINE conserve mass? (must hold whatever the purity came out as)
#   by hand:  D_kg + B_kg  vs  F_kg, component by component.  Do this arithmetic yourself.
#   optional cross-check:  closure([aspen["FEED"]], [aspen["D"], aspen["B"]], comps)
# tier 2 -- re-close the SAME algebra at the purity the engine actually ACHIEVED, by hand
#           (§43.5.2, still zero thermodynamics), then compare component by component.
#   optional cross-check:  sp2 = split_from_top_rate(FEED_KGH, d_kmol_achieved, "METHANOL", w_achieved)
#                          compare_to_preflight({"FEED": FEED_KGH, "D": sp2["D"], "B": sp2["B"]}, aspen, comps, tol=1e-3)
```

**Why tier 2 must be re-closed at the achieved purity.** The pre-flight pinned at the *target*
purity is an assumption; the engine computes the purity it actually reaches at the reflux you
gave it. On the reference duty (`BASIS_D = 156 kmol/h`, `RR = 2.0`) the pre-flight at `w = 0.995`
predicts 24.90 kg/h of water in the distillate while Aspen delivers 7.47 kg/h (`w_D = 0.998505`) —
a **70 % relative deviation on the trace component**, yet only **2.7e-3 on the totals** and
**3.0e-9 on the closure**. That is not a mass-balance failure and not a flowsheet bug: it is the
difference between an assumed and a computed purity. Re-close the algebra at `w_achieved` and the
same comparison matches to **9.5e-6**.

Interpretation, and this is the important direction of authority:

- **Tier 1 fails** (`D + B ≠ F` beyond solver tolerance) → the **flowsheet is wrong**: a missing
  stream, a mis-connected port, a doubly-pinned column, a unit silently skipped
  (`BLKSTAT=None`, §15). The pre-flight is right almost by construction — it is algebra with no
  property model in it. Debug the flowsheet, not the algebra.
- **Tier 2 fails after re-closing** → the flowsheet is still wrong (wrong feed stage, wrong
  stream connected, wrong basis), for the same reason.
- **The target is not hit** but both tiers match → nothing is broken; the column simply does not
  reach the requested purity at the reflux/stages you gave it. Go to §35 (same-session tuning) or
  §26 (DSTWU seed), and check the `D_max` corner first (§43.5.4).
- **Energy "disagrees"** with a rough hand estimate → investigate the *property method and the
  enthalpy reference* (§18), not the flowsheet. `QNET`/`HMX` are in **cal/s** and **cal/mol**
  (×4.1868 → W, ×4.1868 → J/mol), and Chemistry salt-balance setups can make `HMX` non-physical
  while leaving the material balance untouched (§18) — so a mass-match/energy-mismatch pair has
  a known cause list, and none of them is "the pre-flight is wrong".

## 43.5 The five closed forms (the algebra actually needed)

Everything below is a **mass** balance unless stated. `F` feed, `D` distillate/top, `B`
bottoms, `z`/`x`/`w` mass or mole fractions consistent within the equation.

### 43.5.1 Overall and per-component (one unit, no reaction)

```
F = D + B
F·z_i = D·x_i + B·w_i          (per component i)
```
Two equations per unit; with `F`, `z` known, one of `{D, x_i}` or `{B, w_i}` must be specified —
that is the DOF count of §43.1.5 in its simplest form.

### 43.5.2 Two-product separator from a recovery

Given recovery of the light key to the top, `r_L = D·x_L / (F·z_L)`:

```
D·x_L = r_L·F·z_L      and      D + B = F
```
Sharp split (`r_L = 1`, all light key overhead, all heavy key to the bottoms) gives the classic
seed values: `D = F·z_L / x_L,target`, `B = F − D`.

### 43.5.3 The feasibility ceiling

A two-product column cannot exceed its own balance. With `xD_target` fixed and full recovery of
the light key, `D = F·z_L / xD_target` — and `xD` is *bounded* by `F·z_L/D`. If the requested
purity needs more light key than the feed contains, **the target is infeasible**; say so in the
pre-flight. The same ceiling applies as the azeotrope limit (a property fact — if you hit it, get
the composition from Aspen/COSMO-SAC in stage 3 and *then* re-run the balance).

### 43.5.4 The recovery corner (`D_max`) — the trap worth naming

`D` cannot exceed the value at which the light key is *exhausted*:

```
D_max = F·z_L / xD_target
```

Above `D_max` the column is forced to send heavy key overhead, `xD` collapses, and — crucially —
**the purity becomes algebraically pinned, so no manipulable variable can fix it.** This is
exactly the v3.8.0 measurement on the methanol–water reference duty: with `F·z_MeOH` = 5000 kg/h
and `xD_target` = 0.995, `D_max ≈ 156.8 kmol/h`, and the sensitivity of `xD` to `D` there was
**1.0e-5** over D 150→156 kmol/h versus **6.3e-3** over RR 1.2→3.2. So:

> **A flat `xD`-vs-`D` response is not a broken solver. It is the recovery corner, and the
> pre-flight predicts it before you run anything.** Compute `D_max` in stage 1 and keep `BASIS_D`
> strictly below it.

### 43.5.5 Reactors — extent, not conversion of "total feed"

```
n_i = n_i0 + ν_i·ξ                 (ξ = extent, kmol/h)
```
Moles are **not** conserved when `Σν_i ≠ 0`; only mass is. Always balance reactors in **mass**,
and convert the extent result to the flow you hand to Aspen. ⚠️ Inside a recycle loop an
`RSTOIC` left in its default `CONVERSION` mode converts a fraction of *total feed*, so the
reaction scales with the loop flow and runs away — switch to `EXTENT` mode
(`OPT_EXT_CONV\1=EXTENT` + fixed `EXTENT\1`, §30.3). The pre-flight is the place to notice this,
because the hand balance will show the loop flow growing without bound.

### 43.5.6 Recycle — fixed point on mass only

```
m_{k+1} = g(m_k)                   (g = the mass-only loop map: mix -> split -> purge -> return)
```
Iterate to `|m_{k+1} − m_k| / m_k ≤ 1e-9`, cap 200. This gives the steady-state recycle flow
*without* any thermodynamics, which is (a) the initial guess Aspen's tear stream needs
(§33 — a recycle torn from zero initial value collapses to 0, §30) and (b) the value to compare
the converged loop against. A monotone-but-slow hand iteration says the loop is stiff; a growing
one says the loop has no purge and is infeasible.

## 43.6 The shipped helpers (`examples/material_balance.py`) — optional re-check only

**The balance itself is your own work (§43.0.1): derive it, write it down, show the arithmetic.**
These helpers exist for one purpose — **independently confirming a number you already reasoned
out** — and for the cases where hand iteration is genuinely tedious (a long recycle loop, a
many-component split). They are pure Python, **no COM, no Aspen import**, and are guarded by
`examples/test_material_balance.py` (44 offline assertions).

Rules for using them honestly:

- **Reason first, then check.** Never call a helper to *obtain* the answer: derive it, then use the
  helper as a second opinion and say that you did ("cross-checked with the helper").
- **A disagreement is always your bug.** If the helper and your arithmetic differ, the error is in
  the algebra or the units — never in "the model". Find it before building anything.
- **Never present a helper's table as the deliverable.** The pre-flight's value is the *reasoning*
  (the feasibility ceiling and the DOF count are judgements, not function outputs).
- **The one place a helper is genuinely the better tool** is `recycle_fixed_point` on a stiff loop
  (hundreds of passes — the reference loop needs 176), where hand iteration is slow and
  error-prone. Even then, state the recurrence you are iterating.

| helper | purpose |
|---|---|
| `mw(cid)` | molecular weight kg/kmol; raises on an unknown id rather than guessing |
| `to_kmolh(mass_kgh)` / `to_kgh(mole_kmolh)` | the stage-1 → stage-3 unit hand-off (MET: kmol/h) |
| `mass_frac` / `mole_frac` / `total` | fraction and total helpers |
| `closure(streams_in, streams_out, comps)` | per-component + overall **relative** residual |
| `sharp_split(feed_kgh, light, x_top, recovery=1.0)` | §43.5.2 — returns D, B as mass dicts |
| `recovery_corner(feed_kgh, light, x_top)` | §43.5.4 — `D_max`, the number that keeps you out of the flat region |
| `recycle_fixed_point(g, x0, tol=1e-9, maxit=200)` | §43.5.6 — mass-only loop steady state + iteration count |
| `extent(n0_kmolh, nu, xi)` | §43.5.5 — reactor outlet from extent |
| `stream_table(streams, comps)` | printable mass table for the report |
| `compare_to_preflight(pre, aspen, comps, tol)` | §43.4 — the after-the-run verdict |

## 43.7 Reference numbers (methanol–water duty) — the worked example

This is what a **written-down, LLM-worked pre-flight** looks like. Reproduce this level of detail:
state the feeds, the molecular weights you used, the corner, the split, the recovery and the
closure. (The same numbers are what `examples/material_balance.py` prints if you re-check them.)

```
feed      10000.000 kg/h   (METHANOL 5000.000, WATER 5000.000)
          MW 32.04186 / 18.01528  ->  5000/32.04186 = 156.046 ; 5000/18.01528 = 277.542 kmol/h

D_max (xD = 0.995 wt) = F*z_L/xD = 5000/0.995 = 5025.13 kg/h = 156.83 kmol/h   <-- recovery corner
                                                              keep BASIS_D strictly below it

pin D = 156.0 kmol/h and xD = 0.995 wt (exactly what the reference column runs):
   two equations:  w_MeOH,D = 0.995   and   m_D/MW_MeOH + (1-w)*D/MW_H2O = 156.0
   -> D = 4979.15 kg/h  =  METHANOL 4954.25 + WATER 24.90
   -> B = 5020.85 kg/h  =  METHANOL   45.75 + WATER 4975.10     (w_MeOH,B = 0.00911)
   recovery of methanol = 4954.25/5000 = 0.990850
   closure: in 10000.000 - out (4979.15+5020.85) = 0.000  ->  rel = 0.0
```

**Live re-measurement (`case22_material_balance_first.py`, V11.0, `N=20` / feed stage 10 /
`BASIS_D=156.0` / `BASIS_RR=2.0`, no Design Spec):**

```
aspen   w_METHANOL,D = 0.998505      (the v3.8.0 RR sweep says 0.99850 at RR = 2.0 -- exact)
        D = 4992.718 kg/h   B = 5007.282 kg/h     D + B = 10000.000 kg/h
        closure rel = 3.0e-9
        pre-flight re-closed at w = 0.998505 -> MATCH, worst component dev 9.5e-6
        pre-flight at the TARGET w = 0.995  -> totals agree to 2.7e-3, trace water 24.90 vs 7.47 kg/h
        target 99.5 wt% : HIT
ENERGY (read, never hand-computed):
        COND_DUTY = -1 095 277.6 cal/s = -4585.7 kW
        REB_DUTY  =  1 263 149.0 cal/s =  5288.6 kW
        crude ΔHvap scale of the feed = 4666.7 kW -> same order, plausibility flag only
```

And on the **Design-Spec** variant of the same duty (v3.8.0 live run, RR driven to ≈1.38 to hit
the target exactly): `w_METHANOL,D = 0.995015836`, recovery **0.990886** versus the pre-flight's
**0.990850** — 3.6e-5 relative, with `D+B = 10000.07 kg/h`. That is the apples-to-apples case:
pin `D` *and* the purity, and the balance alone gives you the recovery the engine reproduces.

So, in both variants: the pre-flight determines the mass side before a single Aspen node is
written, and any disagreement that *does* appear is a flowsheet bug by construction. The duties in that run were never hand-computed and should never be: read
`Blocks\B1\Output\COND_DUTY` / `REB_DUTY` (cal/s, ×4.1868 → W).

## 43.8 Anti-patterns (each one seen in real work)

1. **"Let me estimate the reboiler duty so I can pick the utility."** — that is stage 3. Build,
   run, read `REB_DUTY`, *then* size the utility.
2. **Hand balance in moles through a reactor.** Moles are not conserved when `Σν ≠ 0`. Balance
   mass (§43.5.5).
3. **Pinning both `BASIS_D` and `BASIS_B` on a two-product column.** Over-specified; the balance
   has no freedom left and Aspen reports `MASS IMBALANCE` (errors §1.9). Pin **one** plus RR.
4. **Pinning D at/above `D_max`** and then tuning stages or reflux to recover the purity — the
   corner is algebraic, not hydraulic (§43.5.4).
5. **Skipping the pre-flight on a "simple" flowsheet.** A two-unit flowsheet is where the pre-
   flight is fastest and where the DOF mistake is least visible in the results.
6. **Pre-flight with duties "just for planning"**, then treating the plan as a target. See §43.0.3.
7. **Calling a script instead of doing the balance (v3.9.0).** `python material_balance.py` printing
   a table is *not* a pre-flight: the deliverable is the balance **you** stated and showed the
   arithmetic for (§43.0.1). A tool hides exactly the judgements that matter — the feasibility
   ceiling, the DOF count, the "is this split even physical" call. Reason it out; use the helper
   only to confirm a number, and never let a helper's output take the place of your reasoning.

## 43.9 Where this sits in the workflow

`SKILL.md` **Step 0.6** runs this section before **Step 1** (recipe lookup). Practically:

```
Step 0    pick an example / template            (SKILL.md)
Step 0.5  auto-select the property method       (SKILL.md)   -- needed for stage 2, not for stage 1
Step 0.6  MATERIAL BALANCE PRE-FLIGHT  <-- §43, done BY THE LLM, no energy, no script-as-authority
Step 1    look up the recipe by task type       (SKILL.md)
Step 2    build + Run2                          (§1-§8)
Step 3    read mass (compare vs pre-flight) + READ ENERGY FROM ASPEN (§43.4)
```

Note the ordering subtlety: the property method is decided at 0.5 but the mass balance at 0.6
does not depend on it. That is the point — the pre-flight is the one piece of engineering you can
finish before any modelling choice is locked in.

## 43.10 Honest scope

- **Verified this session** (2026-10-11): the §43.7 numbers; all helpers in
  `examples/material_balance.py` and the **44 assertions** of `examples/test_material_balance.py`
  (round-trips, the corner, both split forms, closure, the extent mass/mole asymmetry on
  `N2+3H2→2NH3`, recycle convergence and non-convergence, and both comparison tiers against the
  recorded live run); the whole `case22_material_balance_first.py` live on V11.0 — Part A offline,
  Part B build+run+mass comparison, Part C duties read from Aspen.
- **Not verified live**: that a pre-flight and Aspen agree on a **recycle** flowsheet (the loop
  fixed point is demonstrated arithmetically, but no loop was built and run in this session); treat
  §43.5.6's "hand it to the tear stream" as a strong recommendation, not a measurement.
- **Not established**: whether `D_max` has the same flat-response signature for multi-feed
  columns (the corner exists arithmetically; the *gradient* claim is measured only for the
  single-feed methanol–water case).
- **Not established**: a hand energy sanity-check band that is safe for all systems — the
  `m·Cp·ΔT` / `m·ΔHvap` estimate is order-of-magnitude only, and near-critical or strongly
  non-ideal mixtures can be far outside it legitimately.
- **Related**: §6 (mass→mole input conversion), §18 (enthalpy/unit traps, the Chemistry `HMX`
  pollution), §26 (DSTWU seed values — stage 3), §30/§33 (recycle initial estimates, which is
  what the pre-flight's fixed point feeds), §35 (same-session tuning), §42.6 (8-char id cap).
