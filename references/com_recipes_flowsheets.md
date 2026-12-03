# Aspen Plus V11 Native COM Recipes — Whole-Flowsheet Reproduction

> **Companion volume to [`com_recipes.md`](com_recipes.md)** (the core manual — read that first). This file holds §29, §30, §31, §32 only: Whole-flowsheet reproduction case studies: HYSYS->Aspen Plus mapping, recycle refinement, electrolyte absorption (ELECNRTL + Henry + Chemistry), and solids (MIXCIPSD / PSD / CISOLID)..
>
> All paths are node-by-node probe-verified on a real Aspen Plus V11.0 machine; unit conventions live in [`unit_systems.md`](unit_systems.md).


## 29. HYSYS → Aspen Plus Flowsheet-reproduction Mapping (2026-09 Chapter 8 three cases field-tested)

> The three Chapter 8 cases are **HYSYS** cases in the course PPT/tutorial, and the task requires reproducing them in Aspen Plus. All three cases went through (all blocks BLKSTAT=0). This section finalizes the "HYSYS concept → Aspen implementation" mapping table and four new iron rules. Templates: `examples/case11a_tce_extract.py` (case 1 trichloroethane extraction), `examples/case11b_dme_rstoic.py` (case 2 methanol dehydration to DME), `examples/case11c_cumene_rplug.py` (case 3 cumene).

### 29.1 Three general rules

1. **HYSYS's "number of theoretical stages" equals Aspen RadFrac's `NSTAGE` directly** (including condenser and reboiler); the feed stage number is copied as-is, with no ±1 conversion needed.
2. **HYSYS's operating conditions (temperature/pressure/reflux ratio/conversion/purity target) map one by one onto Aspen input nodes**, none missed; HYSYS's "Design-Spec/target values" preferentially become **material-balance-pinned draw rates** in Aspen, and only secondarily Design-Spec.
3. **Whatever HYSYS concept Aspen lacks, decompose it with equivalent standard blocks** (partial condenser see 29.3, extraction column see 29.4), and state the equivalence in the deliverable — do not force-fit, and do not silently change the targets.

### 29.2 Unit-operation mapping table (field-tested)

| HYSYS unit                              | Aspen Plus form                                                                                      | Notes                                                               |
| --------------------------------------- | ---------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------- |
| Mixer                                   | `Mixer`, ports `F(IN)`/`P(OUT)`                                                                      | `Input\PRES` must be set                                            |
| Pump                                    | `Pump` + `OPT_SPEC="PRES"` + `PRES`                                                                  | unit atm                                                            |
| Heater / Cooler                         | `Heater` + `SPEC_OPT` (TP/PV/TV/TD/PD)                                                               | outlet temperature→TP+TEMP; outlet vapor fraction 1→PV+PRES+VFRAC   |
| Valve                                   | `Valve` + `P_OUT`                                                                                    |                                                                     |
| PFR plug-flow reactor                   | `RPlug` + TYPE/CHK_NTUBE/CAT_RHO three iron rules (29.6)                                             | kinetic reaction set goes through bkp line-folding surgery          |
| Conversion Reactor                      | `RStoic` + CONVEX iron rule (29.5)                                                                   | the COM native skeleton will not run; text surgery is mandatory     |
| Distillation column (partial condenser) | RadFrac `PARTIAL-V` is **not enough** → total condenser + `Flash2` (29.3)                            | this version's biggest discovery                                    |
| Distillation column (total condenser)   | `RadFrac(CONDENSER="TOTAL")`                                                                         |                                                                     |
| Extractor liquid-liquid extraction      | V11 on this machine `Extract` is unusable → **N-stage Mixer+Decanter countercurrent cascade** (29.4) |                                                                     |
| Recycle                                 | recycle stream + Python manual tearing iteration (29.5)                                              | Aspen's own tear often does not converge for strongly coupled loops |
| Set assignment                          | use Python variables to write back to input nodes in each round of `apply_all()`                     | Aspen has no equivalent block                                       |

### 29.3 Partial-condenser iron rule (this version's biggest discovery, 8 variant decisions)

**Conclusion: Aspen RadFrac's `CONDENSER="PARTIAL-V"` produces only a "vapor distillate (VD)", and the liquid distillate (LD) is always 0**, so it cannot express the HYSYS partial condenser's "vapor vent + liquid distillate/reflux" dual products. Evidence chain:

- Writing `BASIS_D = D` → the `VD(OUT)` stream flow is exactly D, `LD(OUT)` is always 0; reflux = `RR × D` (Aspen defines RR as "reflux / vapor distillate").
- Trying to rescue it cell by cell was futile: `BASIS_RDV` (legal range 0~1; taking 0/0.3/0.5/0.8/1.0 has **zero effect** on the VD/LD split); `OPT_COND_SPC` accepts only `VFRAC`/`TEMP`; `COND_HEATOPT` accepts only `CONST-DUTY`/`CONST-TEMP`; **`COND_TMED` is the "cooling-medium temperature" not a condensing-temperature spec** (after writing 323.15 K the condenser still ran to 239.7 K); `BASIS_D` has a range check (writing 0 reports "must be between 3.6e-1..."); `PARTIAL-VL` is not a legal value (`invalid symbol value`).
- Cross-validation: the official example `Energy Analysis/2.1 Cumene Plant Base Case Model.bkp`'s `C-1` is also PARTIAL-V, and its products are only `PROD-STREAM = FG PROD-PHASE = V` (vapor), **with no liquid distillate** — consistent with the field test.

**Equivalent form (adopted in this version, "partial condenser = total condenser + isothermal isobaric flash drum")**:

```
T100 (RadFrac, CONDENSER="TOTAL", NSTAGE=15, FEED_STAGE=7, PRES1=170kPa, BASIS_RR=0.4, BASIS_D=D)
  LD(OUT) = T100OVH  ->  FL50 (Flash2, TEMP=50C, PRES=170kPa)
                            V(OUT) = OFFGAS   # vapor vent (mainly propane/propylene + a little entrained benzene)
                            L(OUT) = BREC     # liquid benzene -> recycled to the reactor
  B(OUT)  = T100B    ->  V101 -> T101
```

`Flash2`'s `TEMP`/`PRES` are exactly the PPT's "partial-condenser temperature 50℃ / column top pressure 170 kPa", and `V(OUT)`/`L(OUT)` are exactly the two products of the HYSYS partial condenser. Note that the RadFrac-side condenser temperature is the top bubble point (about 1.4℃ when C3 is present); it is only a numerical relay of the equivalent construction, and **the deliverable report should use FL50's 50℃ as the partial-condenser temperature**.

### 29.4 Case 1: trichloroethane extraction of water/acetone (Extract → Mixer+Decanter cascade)

- PPT: acetone 40wt%/water 60wt% 2000 kg/h, 25℃, 100 kPa enters the extraction column from the **top**; 1,1,2-trichloroethane 3900 kg/h (initial value), 25℃, 110 kPa enters from the **bottom**; extraction column 5 theoretical stages, top 100/bottom 110 kPa; pump outlet 110 kPa; distillation column 20 stages/feed 10/top 100 kPa/RR 0.7/top acetone 99.9 wt%; properties NRTL.
- **V11 on this machine's `Extract` block is unusable** → replace with a **5-stage Mixer + Decanter countercurrent cascade**: each stage `Mixer(F(IN)×2 → P(OUT))` → `Decanter(F(IN) → L1(OUT)/L2(OUT))`, the two liquid phases automatically assigning L1/L2 by NRTL liquid-liquid stratification, interstage countercurrent connection (template `case11a_tce_extract.py`).
- Solvent recycle = distillation-column bottoms returned via the pump to the extraction-column bottom; iterated with **Python manual tearing** (plus 21.6 kg/h solvent makeup to cover the loss), after 12 rounds `max_rel_change = 0.49%`.
- **Convergence results (full flowsheet)**: solvent in 4377.3 kg/h; extract 5090.5 kg/h; raffinate 1286.8 kg/h; acetone product 731.6 kg/h, acetone **93.77 wt%**; acetone recovery 85.8%; recycle 4358.9 kg/h (TCE 89.0 / acetone 10.2 / water 0.85 wt%); all blocks BLKSTAT=0.
- **Difference from the PPT targets (important engineering conclusion)**: the PPT requires top acetone ≥99.9 wt%, **unreachable at 20 stages / RR 0.7 / 100 kPa**. Sensitivity field test (top acetone wt%): RR 1.5→98.10, 3.0→98.63, 6.0→98.93, 12.0→99.13; at RR=6, NSTAGE 30→99.24, 40→99.39, 60→99.53, 80→99.60. Purity **asymptotically converges to ≈99.6 wt%** with reflux ratio and stage count (the remainder is water), the top section is controlled by the **acetone-water azeotrope boundary**, and single-column distillation cannot reach 99.9 wt% — reaching the target requires extractive distillation/pressure-swing distillation or a different dehydration strategy. **This is a typical difference between "HYSYS course targets vs Aspen rigorous thermodynamics" and must be called out in the report.**

### 29.5 Case 2: methanol vapor-phase dehydration to dimethyl ether (RStoic text surgery + Python manual tearing)

- PPT: methanol 99 wt%/water 1 wt%, 10000 kg/h, 25℃, 700 kPa; pump outlet 1400 kPa; E100 outlet 250℃; conversion reactor 360℃, methanol conversion 80%; E101 outlet vapor fraction 0; T100 24 stages/feed 13/condenser 1030 kPa/RR 0.7/top DME mole purity 0.995; T101 28 stages/feed 15/condenser 730 kPa/RR 2/top methanol mass purity 0.99 (recycled to the reactor); properties **UNIQ-RK**.
- **RStoic iron rule**: the `CONVEX 1` exported by the COM native skeleton (missing stoichiometry, missing KEY-CID) makes **the whole engine not run** (all blocks BLKSTAT=None). You must perform text surgery to complete the reactor section in the official order **`PARAM → STOIC → STOIC1 → CONVEX → PRODUCTS → FORCONTROL`** (`CONVEX` works both before and after `PRODUCTS`; both versions field-tested with blkstat=0). Reference base plate `第10章/Rstoic反应器.bkp`.
- **Fatal Design-Spec trap**: if the Design-Spec's sample stream is set to a **feed stream** (in this example `RECYCLE`) → the engine **does not run at all** (all blocks BLKSTAT=None). Fix: **do not build a Design-Spec**, and leave all outer convergence to Python.
- **Python manual tearing**: `RECYCLE` is set as an independent feed, and `BREC` (T101 top) is the product-side recycle stream; triple iteration with an outer tear + inner "top DME purity drives T100 draw rate D100" and "top methanol purity drives T101 draw rate D101" converges in 17 rounds.
- **Convergence results**: DME mole purity **0.99495** (D100 = 128.188 kmol/h); recycle methanol mass purity **0.99015** (D101 = 10.030 kmol/h); reactor methanol conversion **0.8000**; DME product 5896.4 kg/h; wastewater 4103.7 kg/h; all blocks BLKSTAT=0.

### 29.6 Case 3: propylene-benzene vapor-phase alkylation to cumene (RPlug kinetics + partial-condenser equivalence + four-spec convergence)

- PPT: Peng-Robinson; main reaction `C6H6 + C3H6 → C9H12`, `r1 = 2.8e7·exp(-104174/RT)·[C6H6][C3H6]`; side reaction `C9H12 + C3H6 → C12H18`, `r2 = 2.32e9·exp(-136742/RT)·[C9H12][C3H6]` (activation energy kJ/kmol, concentration kmol/m³, gas phase); propylene 110 kmol/h fixed (C3H6:C3H8 = 0.95:0.05), 25℃/2500 kPa; benzene initial value 210 kmol/h, **after the recycle stabilizes the reactor benzene feed = 210 kmol/h**; E100 outlet vapor fraction 1; E101 outlet 360℃; PFR 360℃ isothermal, tube length 8.0 m, tube diameter 8 cm, tube count 345, wall thickness 4 mm, catalyst particle diameter 2 mm, sphericity 1, pellet density 2000 kg/m³, bed voidage 0.5; V-100 → 175 kPa; E102 → 90℃; **T100 15 stages/feed 7/top 170 kPa/bottom 175 kPa/partial condenser 50℃/RR 0.4/bottom benzene mole content < 5e-4**; P100 → 2500 kPa; V-101 → 110 kPa; T101 25 stages/feed 10/top 100 kPa/bottom 120 kPa/total condenser/top cumene ≥0.999/bottom diisopropylbenzene ≥0.995.
- **Topology** (checked stream by stream against the PPT flowsheet): `MX ← propylene + fresh benzene + recycle benzene`; `P100 ← BREC(=T100 top liquid distillate)`; `E100(outlet vapor fraction 1) → E101(360℃) → RP(RPlug) → V100(175kPa) → E102(90℃) → T100`; **T100 top (benzene) recycles to MX, bottom → V101(110kPa) → T101**; T101 top is the cumene product, bottom the diisopropylbenzene product. Note: the recycle is taken from the **top** (not the bottom), and the T-100 top also has a vapor vent branch.
- **RPlug three iron rules (re-tested and confirmed)**: ① `TYPE` is **mandatory** (`T-SPEC`/`ADIABATIC`/`CONST-TEMP`); missing → `TYPE=None` → the engine does not run at all; ② `CHK_NTUBE = "YES"` enables the tube count (with the default NO, NTUBE is completely ignored: 345→3450 leaves the residence time unchanged; after setting YES the volume is computed from NTUBE×single tube); ③ writing `CAT_RHO` via COM reports "value out of range" → supplement it at the text level `CAT-RHO = 2000. <3> <1>`. Also: **all block parameters must be written before the COM bkp export**, otherwise the RPlug section in the bkp is empty and the text surgery cannot find the `CAT-PRESENT`/`PRODUCTS` anchors (this round's first run reported `AttributeError: 'NoneType'` for exactly this reason).
- **Reaction set**: use the POWERLAW lexicon of the native course `3.11 RCSTR.bkp` — `REAC-DATA R-D-REACNO/PHASE/R-D-CBASIS/PRE-EXP/ACT-ENERGY` + `STOIC` (reactants, COEF negative) + `STOIC1` (products, COEF1 positive) + `FORCONTROL FCVAR1`; **`fold()` line-folding is mandatory** (an over-long line erases the later part; field-tested truncating `2.32e9` to `2.32`); the hook sentence `REACTIONS RXN-ID = ( "R-1" )` is inserted **after `PRODUCTS SID = RPOUT`**. Read-back verification: `PRE_EXP = [2.8e7, 2.32e9]`, `ACT_ENERGY = [104174, 136742]`, `CBASIS = MOLARITY`, `RBASIS = REAC-VOL`.
- **Control strategy (avoiding sharp-separation oscillation)**: D100 is **pinned by the material balance** — `d100 = benzene feed + C3 feed + 3 kmol/h` (field-tested: the pure feedback method `d100 *= (bz_bot/target)^k` oscillates with a 2-cycle between 107 ↔ 215 kmol/h, because benzene at the bottom is an "all-or-nothing" sharp separation); `bz_fresh += 0.6×(210 − reactor benzene)`; `d101 = 0.6·d101 + 0.4·(T101 feed cumene amount)`; `rr101 *= (0.9995/top cumene)^0.35` clamped to [0.5, 60].
- **Convergence results (it=33, all blocks BLKSTAT=0)**:

| Item                             | Result                                                                 | PPT requirement        |
| -------------------------------- | ---------------------------------------------------------------------- | ---------------------- |
| Reactor benzene feed             | 210.05 kmol/h                                                          | 210 kmol/h ✅           |
| Fresh benzene (makeup)           | 80.95 kmol/h                                                           | —                      |
| Recycle benzene BREC             | 140.80 kmol/h (91.6 mol% benzene, 50℃)                                 | —                      |
| Partial-condenser vent OFFGAS    | 44.67 kmol/h / 2227.6 kg/h (C3H6 66.8 / C3H8 12.3 / benzene 20.8 mol%) | —                      |
| T100 bottom benzene              | 2.24e-5 mole fraction                                                  | < 5e-4 ✅               |
| Cumene product                   | 8275.1 kg/h, top cumene 0.99948                                        | ≥ 0.999 ✅              |
| Diisopropylbenzene product       | 460.5 kg/h, bottom DIPB 1.00000                                        | ≥ 0.995 ✅              |
| Propylene single-pass conversion | 0.6425                                                                 | determined by kinetics |
| RPlug residence time             | 0.01303 h (≈46.9 s)                                                    | —                      |

### 29.7 Reproduction quality-verification checklist (common to the three cases)

1. Only when **all blocks `BLKSTAT=0`** may convergence be declared (`ok6 = all(v == 0 ...)`); a 1/2 appearing midway means that round's results are untrustworthy, and **you must not accept the stream values just because they "look reasonable"**.
2. **The final stream table must be read in the same session** — a bkp reopen loses feeds and results (known pitfall in §17).
3. **Outer tear criterion**: `max|recycle product-side composition − this round's injected composition| < 0.5 kmol/h`.
4. **Material-balance cross-check**: total feed = products + vent + loss, reconciled component by component (case 3: fresh benzene 80.95 + recycle benzene 129.0 ≈ reaction consumption + vent entrainment 9.3).
5. **List every difference from the PPT targets and give the reason** (case 1's 99.9 wt% is bounded by the azeotrope; case 3's column pressure profile uses a single PRES1 value, see 29.8).
6. **Rewrite all inputs in each round's `apply_all()`**, not just the changed variables — Aspen remembers the previous round's state, and a missed write yields a false convergence.

### 29.8 RadFrac pressure-profile iron rule (dual-end pressure)

The PPT gives top/bottom dual pressures (T100 170/175 kPa, T101 100/120 kPa). Field test:

- Writing only `PRES1` (single pressure profile) → **BLKSTAT=0**, clean results.
- Writing `PRES1 + PRES2` (regardless of whether `OPT_PRES` is set, and whether `DP-COL` or `DP-STAGE` is set) → **BLKSTAT=2**, and **the stream results are exactly the same as with PRES1 alone** (PRES2 does not really take effect).

**Conclusion: uniformly use only `PRES1`**; `OPT_PRES`'s legal values are only `DP-COL` / `DP-STAGE`, with no improvement for dual-end pressure (a nonzero `DP-STAGE` even gives BLKSTAT=2 directly, see §5).

---

## 30. Recycle Flowsheet Refinement (from nckugese/Aspen_Co-pilot study + PO/SM V10 practice, 2026-09)

> This section gathers into an actionable checklist the pitfalls of "full flowsheets with tear streams/recycles" that are easiest to hit and, once hit, hardest to locate.  
> Companion offline port table: `references/block_ports.json` (52 block types → port-name arrays; look it up before connecting streams, do not guess ports again).

### 30.1 Tear methods: TEAR_METHOD and COMB_METHOD are two different things

- Tear-method (controls how tear streams are iterated) path: `\Data\Convergence\Conv-Options\Input\TEAR_METHOD`  
  Options: `WEGSTEIN`(default) / `DIRECT` / `BROYDEN` / `NEWTON`.
  - `WEGSTEIN`: simple, fast for a single loop, but oscillates for complex systems.
  - **`BROYDEN`: the first choice when Wegstein fails** — a quasi-Newton update; complex multi-loop systems often converge in fewer iterations.
  - `NEWTON`: full Jacobian, the most expensive, a last resort.
- Companion limits: `WEG_MAXIT`(default 30) / `BR_MAXIT`(default 30) / `DIR_MAXIT` / `TOL`(default 1e-4). When switching to Broyden, raise `BR_MAXIT` to 100. → **For the complete option surface (all 90 `Conv-Options` fields, the per-method `q` bands, `Wait`/`NACCELERATE`, tear/loop weights, nesting order, and the EO homotopy switch) see §40** — this bullet is only the entry point.
- ⚠️ **Do not confuse it with `COMB_METHOD`**: `COMB_METHOD` is the "combined convergence" method (default `BROYDEN`), controlling another layer; to change tear-stream iteration always use `TEAR_METHOD`.
- V11 automatically creates one convergence block (usually `$OLVER01`), whose `Output\BLKSTAT`: 0=converged, 1=warning (still yields results), 2=failed; **the official criterion for recycle convergence is `\Data\Convergence\Convergence\{solver}\Output\ROWSTAT3`** (more accurate than the block-level BLKSTAT); for the historical trend see `Output\ERR_TOL2` (one iteration per element, should trend to zero).

### 30.2 RadFrac exactly two specs + "pin the bottom, float the top" for light components in a recycle

- RadFrac has **exactly 2 operating specs**; common combinations: `BASIS_RR`+`BASIS_D`, `BASIS_RR`+`BASIS_B`, `BASIS_RR`+`BASIS_BR`.  
  **Before setting a new spec you must clear the old one** (e.g. changing from `BASIS_BR` to `QN`, clear `BASIS_BR` first then write `QN`), otherwise it reports a spec conflict.
- **Self-amplifying trap when the recycle contains a light component (e.g. PO leaking out the bottom and returning via recycle)**: if the top `BASIS_D` is pinned to a constant (e.g. `D=1000`), once the total feed exceeds that value the surplus light component is forced into the bottom→next block→recycle→accumulating more and more, eventually diverging to a "dirty" steady state (PO rises to tens/hundreds of mol in the recycle, product purity drops to the 90% range).  
  **Fix (field-tested effective in V10)**: **pin the bottom and float the top** of that column — write only `BASIS_RR` + `BASIS_B` (`D=F−B` automatically absorbs all returning light component, discharging it as product rather than recycling it). This removes the "dirty" attractor and converges to a clean steady state with `BLKSTAT=0`.
  - Top draw `VD(OUT)`: `CONDENSER=PARTIAL-V`; top draw `LD(OUT)`: `CONDENSER=TOTAL`.
- Two tools when convergence is hard: `ALGORITHM=NEWTON` with `DAMPING=SEVERE`; or give the tear streams a good initial value.

### 30.3 RStoic: a reactor inside a recycle must switch to EXTENT mode (critical!)

- The default `OPT_EXT_CONV\1 = CONVERSION` means "fractional conversion of the key component's **total feed**"; **in a recycle the total feed = fresh + recycle, so the converted amount amplifies with the recycle flow**, often consuming more reactant than is available — a hidden root cause of recycle divergence/low product.
- When the reactor is inside a recycle, or you want to lock a fixed yield, switch to **`EXTENT` mode**:
  ```
  \Data\Blocks\{R}\Input\OPT_EXT_CONV\1 = EXTENT
  \Data\Blocks\{R}\Input\EXTENT\1        = 145      # kmol/hr, fixed molar reaction amount
  ```
- RStoic does not attach an external reaction set; it uses its own table: for `CONV` first `InsertRow`→`SetLabel` the reaction number; `COEF\1\{comp}\MIXED`(negative, reactant)/`COEF1\1\{comp}\MIXED`(positive, product).  
  **With more than 2 reactants `InsertRow` only covers the first 2 rows**; for the 3rd and beyond use `SetLabel(index=N, label='O2', dimension=0)` to extend the table then write values.
- Only reaction sets (RCSTR/RPlug) use `add_reaction_set` + `POWERLAW/LHHW`, with paths `REACTYPE/PHASE/COEF/COEF1/EXPONENT/PRE_EXP/ACT_ENERGY`; `PRE_EXP`+`ACT_ENERGY` are mandatory or the block fails.

### 30.4 Stream composition: use FLOW\MIXED{comp} + the BASIS attribute (not the FLOWBASE/BASIS leaf nodes)

- Component flow: `\Data\Streams\{s}\Input\FLOW\MIXED\{comp}`; its meaning is determined by the `BASIS` attribute of `FLOW\MIXED`:  
  `MOLE-FLOW`(default) / `MASS-FLOW` / `MOLE-FRAC` / `MASS-FRAC`.
- To switch to mole/mass fraction: **change the `BASIS` attribute of `FLOW\MIXED`** (`AttributeValue(13)` or `set_node_attribute(path,'BASIS','MOLE-FRAC')`),  
  **never write the `FLOWBASE` or `BASIS` leaf nodes directly** (throws `AE_UNDERSPEC`). When using fractions you still need to write `TOTFLOW\MIXED` separately for the total flow.
- Output reading: `Output\MOLEFLOW\MIXED\{comp}` (molar flow) or `Output\MOLEFRAC\MIXED\{comp}` (mole fraction).

### 30.5 Water-decanter WD port + reconnection pitfalls

- A column containing immiscible water/organic needs `NO_PHASE=3` or `BLKOPFREWAT=YES`; `WD(OUT)` is not in the standard port definitions, and `connect_stream` will fuzzy-match `WD` to `VD`! Connect directly with:  
  `add_element(session, r'\Data\Blocks\{col}\Ports\WD(OUT)', 'STREAM_NAME')`, and disconnect with `remove_element`.
- To move a stream to another port (e.g. change the bottom to a side draw): first `remove_stream` then `place_stream` then `connect_stream`; connecting directly to an already-occupied port reports "Outlet port has more than one stream connected".

### 30.6 Run-time diagnostics (more reliable than "does the value look right")

- Simulation-wide errors: `\Data\Results Summary\Run-Status\Output\PER_ERROR` (each item is the error text).
- Block level: `Output\BLKSTAT`(0/1/2), `Output\BLKMSG`(short message), `Output\PER_ERROR`(details). `BLKSTAT=1` is often "has warnings but produced results" (e.g. a column near a boundary) and must be judged together with the values; only `=2` is a failure.
- Always do `check_inputs` before running: after `node = app.Tree.FindNode(r"\Data")`, walk the tree with `node.NextIncomplete(64)` to find all `HAP_INPUT_INCOMPLETE` nodes (attribute 64), complete each one, then `Run2()`, to avoid the engine silently returning instantly.
- Topology self-check (also usable after reopening the bkp, without depending on Output): `\Data\Blocks\{b}\Connections` reads each stream's `(IN)/(OUT)` assignment, reconstructing `source block --[stream]--> target block`.
- Steady-state consistency after reopening: after saving the bkp, `SaveAs`→new `Apwn.Document`→`InitFromFile(bkp)`→`Run2()` re-run should give values identical digit for digit; inconsistency means it fell into a false steady state/initial-value sensitivity.

### 30.7 Standard port-connection form (consult block_ports.json)

```
def connect(app, block, port, stream):
    app.Tree.FindNode(r"\Data\Blocks\%s\Ports\%s" % (block, port)).Elements.Add(stream)
# port looks like F(IN) / LD(OUT) / B(OUT) / VD(OUT) / SP(OUT)
```

Create block: `\Data\Blocks`.Elements.Add("B1!RadFrac"); create stream: `\Data\Streams`.Elements.Add("S1!MATERIAL").  
**Block/stream names ≤ 8 characters, no leading underscore** (Aspen silently truncates; an over-long name becomes a ghost name making all readings 0).

## 31. Electrolyte Absorption Column Full Flowsheet from-scratch Reproduction: ELECNRTL + Henry + Chemistry + Stage Efficiency (2026-09 HCl two-column absorption V11 field-tested)

> Template `examples/case13_hcl_absorption.py` (products under `<outputs_root()>/case13_hcl_absorption/` — `$CASE13_OUT` overrides the default; never inside the skill, see `examples/_paths.py`).  
> Object reproduced: HCl tail-gas two-column absorption (B1 primary absorber 2 stages / B5 secondary absorber 4 stages + 2 coolers + 2 splitters + 1 mixer + two liquid recycles, 14 streams 7 blocks).  
> 10 components: `HCL CO2 H2O N2 O2 CL2 H+ CL- HCO3- CO3--`; Henry components `CO2 CL2 O2 N2`; Chemistry GLOBAL 3 equilibrium reactions.  
> **Final verdict**: all blocks `BLKSTAT=0`, `CVSTAT=0`, `$OLVER01 BLKSTAT=0`; the 7 key streams' HCl/H2O deviations **0.01%~0.62%**; HCl removal 93.17% (source bkp 93.21%); top temperature deviation <0.2 °C.

### 31.1 ⭐ Number-one discovery: the electrolyte "chemistry" must hang on the **global** level, not on a block-level PROPERTIES

The source bkp's `? PROPERTIES MAIN` section looks like this (**this is the only correct place to wire electrolyte chemistry into the flowsheet**):

```
? PROPERTIES MAIN ? \ GPROPERTIES GBASEOPSET = ELECNRTL GOPSETNAME = ELECNRTL
 GHEN = GLOBAL GCHEMISTRY = GLOBAL GTRUE-COMPS = NO PARCON = -2
```

Corresponding COM nodes (**note there is no `Global` sublayer, they are directly under `Specifications\Input`**):

```python
P = r"\Data\Properties\Specifications\Input"
for k, v in [("GBASEOPSET", "ELECNRTL"), ("GOPSETNAME", "ELECNRTL"),
             ("GHEN", "GLOBAL"),            # global Henry component set
             ("GCHEMISTRY", "GLOBAL"),      # global Chemistry (the switch for electrolyte reactions)
             ("GTRUE_COMPS", "NO"),         # apparent-component method (COM name has an underscore)
             ("GSOLU_WATER", 3), ("GFREE_WATER", "STEAM-TA")]:
    tree.FindNode(P + "\\" + k).Value = v
```

**Fatal pitfall (the one thing this case got stuck on the longest)**: if you write only on the block  
`\Data\Blocks\{b}\Input\CHEMISTRY = "GLOBAL"` + `CHEM_METHOD = YES`, Aspen automatically adds to the column section of the bkp

```
\ \ PROPERTIES OPSETNAME = ELECNRTL CHEMISTRY = GLOBAL FRWATEROPSET = "STEAM-TA"
    SOLU-WATER = 3 TRUE-COMPS = YES
```

where **`TRUE-COMPS = YES` (true-component method) conflicts with the global `GTRUE-COMPS = NO`**, and once you additionally stack **a specified stage efficiency**, RadFrac **never finishes** — `app.Engine.IsRunning` is always False, `apmain.exe` stays alive, and **all `Output\*` nodes are None (the `CVSTAT` node does not even exist)**, with no error and no dialog. The source bkp's column section **does not have this clause at all**.

**Countermeasures**: ① on the column **do not** write `CHEMISTRY`/`CHEM_METHOD`; ② if the skeleton has already been added by Aspen, delete it by text surgery:

```python
re.subn(r"\ \\ PROPERTIES OPSETNAME[\s\S]*?TRUE-COMPS = YES", "", txt)
```

③ Criterion: after deletion `S3.HCL` goes from 51.7 (chemistry not in effect) back to 27.7 (chemistry in effect, consistent with the source bkp).  
**"Chemistry not in effect" and "engine deadlocked" are two faces of the same root cause; do not treat it only as a convergence problem.**

> Order side effect: after writing `GHEN/GCHEMISTRY` first, Aspen **automatically creates** `HENRY-COMPS(GLOBAL)` and `CHEMISTRY(GLOBAL)`, and a subsequent `Elements.Add("GLOBAL")` reports `HENRY-COMPS (GLOBAL) already exists.`  
> — wrap the Add in `try/except: pass`, then write the CID / scalars as usual.

### 31.2 Chemistry: scalar COM is writable, reaction rows require text surgery

- **COM-writable**: `\Data\Reactions\Chemistry\GLOBAL\Input\{KBASIS, GAMMA_BASIS, OPT_REACTYPE, HYDRATE_CHEC}`  
  (in this example `MOLEFRAC / UNSYMMETRIC / REACTION / RIGOROUS`), and reading back `A\1 = 231.465424` verifies the K-STOIC was saved.
- **COM cannot create reaction rows**: `RXNSTRING`'s `InsertRow` goes straight to `AE_UNKERR` (`VAgetval`).  
  **You must use bkp text surgery**, transplanting the source bkp's `STOIC / STOIC1 / K-STOIC / STOIC-DATA / ALLREACT` clauses wholesale.
- **Surgery anchors**: on the source side take everything after `GAMMA-BASIS = UNSYMMETRIC` up to before `? FLOWSHEET`; on the target side **insert directly before the skeleton bkp's  
  `? FLOWSHEET`** (the `? CHEMISTRY GLOBAL` section happens to be right before it).  
  ⚠️ **Do not anchor on `HYDRATE-CHEC`**: the bkp hard-wraps at column 72, and scalar parameters are not necessarily saved → not finding the anchor gives a RuntimeError directly.  
  Use `re.search(r"\?\s+FLOWSHEET", txt)` to tolerate wrapping.
- Verification: after reopening after surgery, `\Data\Reactions\Chemistry\GLOBAL\Input\RXNSTRING`.Elements.Count == number of reactions  
  (3 in this example); reading `RXNSTRING\1..n`'s `.Value` as None is normal, just check that `A\1` has a value.

### 31.3 Henry components: COM-writable (InsertRow to open rows + index assignment)

```python
tree.FindNode(r"\Data\Components\Henry-Comps").Elements.Add("GLOBAL")   # skip with try/except if it already exists
els = tree.FindNode(r"\Data\Components\Henry-Comps\GLOBAL\Input\CID").Elements
for _ in HENRY: els.InsertRow(-1, -1); time.sleep(0.25)
for i, c in enumerate(HENRY): els(i).Value = c; time.sleep(0.25)
```

Saved form: `CID = ( CO2 CL2 O2 N2 )`.

### 31.4 RadFrac absorber mode: writing-order iron rule + top goes through VD(OUT)

```python
# ⚠️ order iron rule: you must first set CONDENSER=NONE and REBOILER=NONE before writing ABSORBER=YES
#    otherwise CC directly errors "absorber = yes is not allowed unless the condenser = none or partial-vapor condensation..."
for k, v in [("CONDENSER", "NONE"), ("REBOILER", "NONE"), ("ABSORBER", "YES"),
             ("NSTAGE", 2), ("PRES1", 0.98 * BAR2ATM), ("EFF", "MURPHREE"),
             ("OPT_EFF_METH", "STAGE"), ("SPC_EFF", "YES"), ("MAXOL", 100)]:
    setv(tree, b1 + "\\" + k, v)
```

- **The top vapor of an absorber (no condenser) connects to `VD(OUT)`**; connecting `LD(OUT)`/`V(OUT)` will not connect or yields an empty stream.
- The bottom gas feed is written at `FEED_STAGE = NSTAGE + 1` + `FEED_CONVEN = "ABOVE-STAGE"` (= below the last stage),  
  consistent with the source bkp's `PRODUCTS PROD-STREAM = S3 PROD-STAGE = 1 PROD-PHASE = V`.
- Use only `PRES1` (§29.8 dual-end pressure iron rule).

### 31.5 Stage efficiency STAGE_EFF: COM cannot write it → text surgery (syntax field-tested)

`\Data\Blocks\{b}\Input\STAGE_EFF` is a **two-column record table** (`SEFF-STAGE` / `STAGE-EFF`), not a scalar vector,  
so after `InsertRow(-1,-1)` then `els(i).Value = 0.2` it necessarily reports  
`AE_UNKERR` (`(-2147352567, 'unexpected error occurred.', (1, 'VAgetval (see errcode)', ...))`).

**Text surgery**: in the column section, after `"COL-SPECS"` and before `"KLL-VECS"`, insert:

```
\ \ STAGE-EFF SEFF-STAGE = 1 STAGE-EFF = 0.2 <0> <0> /  SEFF-STAGE = 2 STAGE-EFF = 0.2 <0> <0> \ \ "KLL-VECS"
```

```python
clause = ("STAGE-EFF " + " /  ".join(
    f"SEFF-STAGE = {i} STAGE-EFF = {eff} <0> <0>" for i in range(1, nstage + 1)) + " \\ \\ ")
```

- Section-header location **must use a wrapping-tolerant regex**: `re.compile(r"\?\s+BLOCK\s+RADFRAC\s+" + blk + r"\s")`  
  — a direct `find("? BLOCK RADFRAC B1")` fails (field-tested it is split into `? \r\nBLOCK RADFRAC B1`).
- Section end = the next `\r\n? `. Before inserting, check `if "STAGE-EFF" in seg: continue` to ensure idempotency.
- Read-back verification: `\Data\Blocks\{b}\Input\STAGE_EFF`.Elements.Count == NSTAGE, values = eff.

### 31.6 Block pressure defaults to 0 → whole batch of blocks BLKSTAT=2

The pressure of a COM-created **Mixer / Heater / FSplit** defaults to `0.0` (rather than "inherit inlet pressure"),  
which field-tests as making **B2/B3/B6/B7/B8 all `BLKSTAT=2`**. Explicitly writing `PRES` / `PRES1` = the operating pressure fixes it (0.98 bar in this example).

### 31.7 bkp text-surgery general rules (re-verified in this case)

1. The file is **text**: `\r\n` newlines, `\` as the clause separator, `? SECTION` as top-level sections, read/write with `open(..., newline="")`, `latin-1` encoding.
2. **72-column hard wrapping**: any keyword may be split by `\r\n` → always locate with `re` + `\s+`, and **ban** `str.find("keyword keyword")`.
3. In-section insertion must **slice first then reassemble** (`txt[:a] + newseg + txt[b:]`); with multiple surgeries each section must be re-located.
4. Surgery steps are idempotent (`if already exists: continue`), and keep the "redo only the surgery + re-run" `fast` mode for second-level iteration.
5. Unit codes are written along with the value (`<22><3>=K`, `<20><5>=bar`, `<20><3>=atm`, `<-89><3>=kmol/hr`, see the §28.7 global unit-code table), so copying source-bkp fragments will not scramble units.

### 31.8 Unit set: writing ENG → METCHEM directly deadlocks; convert before comparing results

> Switch-cost table (`ENG→MET` instant, `MET→METCHEM` ≈28 s, `ENG→METCHEM` hangs) and cross-set conversion: **[`unit_systems.md`](unit_systems.md)** §6.

- Writing `INSET` from the default `ENG` **directly to `METCHEM` deadlocks** (field-tested >5 min no response); `ENG→MET` is instantaneous, `MET→METCHEM` about 28 s.  
  This example uniformly uses **MET** (K / atm / kmol·hr), converting input values in the parameter area (`0.98 bar → 0.98/1.01325 atm`, `150 °C → 423.15 K`).
- **Units must be aligned when comparing**: the source bkp is METCHEM, so `TOP_TEMP` reads as **°C**; the reproduction is MET, so it reads as **K**.  
  Comparing values directly gives a false fault of "331.6 vs 57.87", whereas after conversion the actual difference is only 0.17 °C.

### 31.9 Recycle-flowsheet reproduction verification checklist (finalized for this case)

1. **First run the source bkp to get a baseline** (`InitFromFile` + `Run2` + read values); do not trust only the historical results stored in the bkp (this example re-ran to 27.5949707 vs the stored 27.5926828, a difference at the 1e-5 level).
2. **When it will not run, suspect the input first, not convergence**: this example's "engine cannot finish + all Output None" culprit is the block-level `TRUE-COMPS=YES`, not the convergence parameters.
3. Judge cleanliness by **every block `BLKSTAT` all 0 + `\Data\Results Summary\Run-Status\Output\CVSTAT == 0` + `$OLVER01 BLKSTAT == 0`** (§1.9).
4. For recycle flowsheets give **tear-stream initial values** (copy the Input of S4/S8 directly from the source bkp), and give the other tear streams `TOTAL = 0`.
5. Compare results item by item as **stream × component** deviations (%); this example's pass line is <2%, and the field test lands at 0.01%~0.62%.
6. Read Output uniformly **in the same session** right after the Run finishes (reopening result.bkp and reading Output gives all None, already noted in §1.9).

---

## 32. Solids Modeling: conceptual "drying + screening" flowsheet (MIXCIPSD + CISOLID/MOIST + PSD + Centrifuge/Dryer/Screen/Crusher, 2026-09 field-tested working)

> Applicable to: processes containing solid particles — drying, screening, crushing, centrifugal dewatering, solid-liquid separation and recycle. This case reproduces the tutorial's `SolidsModeling_ExFinal.bkp` conceptual flowsheet:  
> **wet-sugar slurry → centrifuge (CFUGE) dewatering → dryer (DRYER, hot air AIR) → double-deck screen (SCREEN) → coarse crushing (MILL) → mix with undersize (MIX)**.  
> Template: `examples/case14_solids_drying_screening.py`; blueprint (full ExFinal data-section dump, native fixed-width, directly `InitFromFile`-able): `examples/solids_native.bkp`.

### 32.1 Flowsheet topology and material-balance baseline (for reproduction verification)

```
SLURRY --CFUGE--> SUPERNAT + LIQUID          # centrifuge: solids go with SUPERNAT, liquid to LIQUID
SUPERNAT + AIR --DRYER--> DRYSOL + OFFGAS   # drying: hot air carries off moisture, dry solid DRYSOL
DRYSOL --SCREEN(double-deck)--> OVER + UNDER + PRODUCT   # upper deck 2mm→OVER(coarse), lower deck 1mm→PRODUCT, undersize UNDER
OVER --MILL(crushing)--> CRUSHED                 # coarse particles crushed to NORMAL D50=0.5mm
CRUSHED + UNDER --MIX--> FINES              # crushed material mixed with undersize for reuse
```

**Verified mass-flow baseline** (MET/°C/bar/kg·h, all blocks BLKSTAT=0): SLURRY=3000, AIR=1000, SUPERNAT=2000, LIQUID=1000, DRYSOL=1818.18, OFFGAS=1181.82, OVER=287.10, UNDER=289.56, PRODUCT=1241.52, CRUSHED=287.10, FINES=576.66. Reproduction vs source `ExFinal.bkp` per-stream mass flow **MAX DIFF = 2e-6** (treated as fully identical).

### 32.2 Key objects: stream class / components / substreams / PSD mesh

| Object          | Setting location (bkp text)                                                                                              | Key point                                                                                                         |
| --------------- | ------------------------------------------------------------------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------- |
| Stream class    | `? SETUP GLOBAL ? \ STREAM-CLASS SCLASS = MIXCIPSD`                                                                      | A solids flowsheet must use `MIXCIPSD` (or `MIXCISLD`); `MIXED`/`MIX`/`CISOLID` are all illegal enumerations      |
| Solid component | `? COMPONENTS CISOLID ? \ CISOLID-COMP CID = (SUCROSE)`                                                                  | sucrose as a solid; `? COMPONENTS MAIN` also registers a conventional SUCROSE record                              |
| Moist component | `? COMPONENTS MOIST-COMPS ? \ MOIST-COMPS COMP = (H2O)`                                                                  | mark H2O as an evaporable moist component                                                                         |
| CIPSD substream | stream `SUBSTREAM SSID = CIPSD` + `SUBS-ATTR SATTSUB = CIPSD PSDID = PSD SUBSATT = (w1 w2 ... w50 )`                     | 50 PSD weights; **no space after the left parenthesis** (`SUBSATT = (value` otherwise parsing crashes)            |
| PSD global mesh | `? STREAM-CLASS SUBS-ATTR PSD PSD ? ; SET2 ; \ INTERVALS INTERVALS = 50 \ \ SIZE-LIMITS PARTICLESIZE = 0.0 <17> <2> ...` | 50 intervals, particle size stored in **in** (unit set ENG, code `<17> <2>`); 0–3 mm corresponds to 0–0.118110 in |

Property method `IDEAL` (`GPROPERTIES GOPSETNAME = IDEAL`); the database includes `APV110 SOLIDS`/`APV110 AQUEOUS` etc.

### 32.3 List of COM-unreachable nodes (must go through bkp text surgery, cannot be addressed via COM)

| Node                            | Path fragment                                                                                                                | Notes                                              |
| ------------------------------- | ---------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------- |
| PSD mesh                        | `? STREAM-CLASS SUBS-ATTR PSD PSD ... SIZE-LIMITS`                                                                           | 50 rows of particle-size limits, a pure text block |
| CISOLID declaration             | `CISOLID-COMP CID = (SUCROSE)`                                                                                               | special component-dimension type                   |
| MOIST declaration               | `MOIST-COMPS COMP = (H2O)`                                                                                                   | moist-component marker                             |
| CIPSD weights                   | `SUBS-ATTR ... SUBSATT = (...)`                                                                                              | 50-weight vector, copied verbatim                  |
| SCREEN double-deck              | `DECK-DATA DECKNO = 1 CUT-SIZE = .0020 <17> <3> MODEL = IDEAL COARSE-STRM = OVER / DECKNO = 2 CUT-SIZE = .0010 <17> <3> ...` | two deck cut sizes                                 |
| MILL particle-size distribution | `OVALL-DISTFN OV-DISTFUNID = 1 OV-DISTFUN = NORMAL OV-D50 = .00050 <17> <3> OV-STDDEV = .000250 <17> <3>`                    | crushed-product PSD                                |
| DRYER outlet moisture content   | `EXITMOIST COMP-ID = H2O SUBS-ID = CIPSD EX-MASSFRAC = .010 <0> <0>`                                                         | drying end-point moisture                          |
| CFUGE solid-liquid separation   | `SOLIDS-SEP SOLID-SPLIT = 1.0 <0> <0> FLUID-SPLIT = 1.0 <0> <0>`                                                             | solid/liquid split ratios                          |

Simple fields adjustable via COM (or an equivalent `.replace`): stream `TEMP/PRES/TOTFLOW`, SCREEN `CUT-SIZE`, MILL `OV-D50/OV-STDDEV`, DRYER `EX-MASSFRAC`, CFUGE split ratios, etc.

### 32.4 Reproduction method: template replacement (a hand-built bkp always crashes, wrapper-sensitive)

**Fatal pitfall (the biggest pitfall this time)**: Aspen's .bkp parser is **sensitive to physical line layout (fixed-width wrapping + `\` continuations)**. A hand-built bkp, even if **token-for-token identical** to a loadable file (just with over-long lines, no fixed-width wrapping), makes the COM server crash on `InitFromFile`:

```
pywintypes.com_error: (-2147023170, 'Remote procedure call failed.', None, None)
```

Already ruled out one by one: zombie processes / BOM / CRLF / date-time / float trailing zeros / `SUBSATT` parenthesis space / unit codes.  
**Root cause = records wrapping across physical lines**: native bkp is ≤81 columns per line with `\` continuations; a hand-built single record crammed into one line cannot be handled by the parser.

**Reliable method = template replacement** (already wrapped in the template):

```python
raw = open("solids_native.bkp", "rb").read().decode("latin-1")   # byte-level read
for key, old, pkeys, builder in REPL_SPECS:
    new = old if all(params[k]==DEFAULT[k] for k in pkeys) else builder(params)
    raw = raw.replace(old, new, 1)                                # single-physical-line anchor
open(out, "wb").write(raw.encode("latin-1"))                      # preserve column padding + CRLF byte by byte
```

- The anchor must fall within a **single physical line** (bkp records often wrap across CRLF; a long anchor spanning lines cannot be hit; e.g. DRYER's `EX-MASSFRAC` is at line end and `= .010 <0> <0>` on the next line, and CFUGE's `FLUID-SPLIT` value is also on a continuation line).
- Write back with `latin-1` + binary, preserving all trailing spaces and CRLF, the physical layout 100% unchanged → it is guaranteed parseable.

### 32.5 Unit and unit-code pitfalls

> **Correction (v3.2.0)**: the PSD particle size is stored in **feet**, not inches. `<17> <2>` = `ft` per `rcunits.dat` (LENGTH array: 1=m, 2=ft, 3=m, 4=cm, 5=in); the blueprint grid `0.00019685039` = 0.00019685039 ft = 0.06 mm, which matches `PSD_SIZE_MM = [0.0, 0.06, 0.12, …]`. See [`unit_systems.md`](unit_systems.md) §3 (`SET2` decoded) and §5.

- Values are written in **MET base units**: `TEMP=°C`, `PRES=bar`, `MASS-FLOW=kg/h`, declared by `IN-UNITS INSET = SET1`; PSD particle size is stored in **ft** using the **ENG** unit set (code `<17> <2>`).
- The unit code must match the UNITSET in use; otherwise COM's default K/atm will misread temperature/pressure (see the §18 temperature-unit pitfall).

### 32.6 Result-reading paths (V11 field-tested)

- Stream mass flow: `\Data\Streams\<S>\Output\RES_MASSFLOW` — **it is a direct child of `Output`, not under `STR_MAIN`** (a common misread causing all-zero reads). At the same level there are also `RES_MOLEFLOW / RES_TEMP / RES_PRES / PER_ERROR / PROPSTAT`.
- Block convergence: `\Data\Blocks\<B>\Output\BLKSTAT` (0=converged).
- Global run status: `\Data\Results Summary\Run-Status\Output` (**there is no** `\Data\Results` node; `CVSTAT==0` means clean convergence).

### 32.7 Parameterized-anchor quick-reference table (REPL_SPECS mapping)

| Control parameter                        | bkp anchor fragment (single physical line)                           |
| ---------------------------------------- | -------------------------------------------------------------------- |
| AIR temperature/pressure                 | `TEMP = 100.0 <22> <4> PRES = 1.0 <20> <5>`                          |
| AIR total flow                           | `FLOWBASE = MASS TOTFLOW = 1000.0 <-80> <3>`                         |
| AIR O2/N2 mole fractions                 | `CID = O2 FLOW = .210 <-4> <0>` / `.790 <-4> <0>`                    |
| SLURRY(MIXED) temperature/pressure       | `TEMP = 25.0 <22> <4> PRES = 1.0 <20> <5> FLOWBASE = MASS TOTFLOW =` |
| SLURRY(MIXED) flow                       | `1000.0 <-80> <3> BASIS = MASS-FRAC`                                 |
| SLURRY(MIXED) water mass fraction        | `1.0 <-3> <0>`                                                       |
| SLURRY(CIPSD) total flow                 | `FLOWBASE = MASS TOTFLOW = 2000.0 <-80> <3>`                         |
| SLURRY(CIPSD) H2O/SUCROSE mass fractions | `CID = H2O FLOW = .10 <-3> <0>` / `SUCROSE FLOW = .90 <-3> <0>`      |
| MILL D50/STDDEV                          | `OV-D50 = .00050 <17> <3>` / `OV-STDDEV = .000250 <17> <3>`          |
| SCREEN upper/lower deck cut size         | `CUT-SIZE = .0020 <17> <3>` / `CUT-SIZE = .0010 <17> <3>`            |
| DRYER outlet moisture content            | `.010 <0> <0>`                                                       |
| CFUGE solid/liquid split ratios          | `SOLID-SPLIT = 1.0 <0> <0>` / `1.0 <0> <0> \ ? EO-CONV-OPTI`         |

> After changing a cut size/outlet moisture and re-running, the split changes are visible (field-tested: cut 1.8/0.9 mm + dry basis 0.5% → OVER=494.4, UNDER=208.4, PRODUCT=1106.2, and the file remains stably parseable).

> **REPL_SPECS builder pitfall (case26 实测踩坑)**: `af()` 对整数会补 `.0`（`af(1500.0)="1500.0"`），所以 builder 模板**不能再自带一个点**——`'TOTFLOW = %s. <-80>' % af(1500.0)` 会产出 `TOTFLOW = 1500.0.` 双点，Aspen 静默加载但**全块 BLKSTAT=None、流股全 0**（不报错，最隐蔽的失败形态）。正确写法：模板里只放 `%s`，点由 `af()` 负责；锚点里的 `1000.`（带点）仅用于默认路径 `new==old` 逐字节还原。

### 32.8 Solids-separation models vs solids models: the model list and how to tell them apart (2026-10, from the two study articles + case25/case26 field-tested)

Aspen's model palette has two different shelves — **Solids Separators** and **Solids** — and picking the wrong shelf is the most common modeling error in solids flowsheets:

| Shelf                    | What it does                                                                                                                     | PSD of the solid product                    |
| ------------------------ | -------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------- |
| **Solids Separators**    | pulls the solid OUT of a fluid phase (gas-solid or liquid-solid) — a phase-split duty                                             | **conserved** (same distribution in / out)  |
| **Solids**               | changes the solid ITSELF — size, moisture, crystal form                                                                           | **changed** (each outlet has its own PSD)   |

**Solids-separation models (the shelf does not touch the solid's own properties)**

| Phase pair      | Model                                                                                 |
| --------------- | ------------------------------------------------------------------------------------- |
| gas-solid       | `Cyclone` (cyclone), `VScrub` (venturi scrubber), `ESP` (electrostatic precipitator), `FabFl` (bag filter) |
| liquid-solid    | `HyCyc` (hydrocyclone), `CCD` (counter-current decanter / washing), `Filter` / `CfFilter` (filter), `Swash` ( pulp washing), `Classifier` (classifier) |

**Solids models (the solid itself is transformed)**

`Crystallizer` (crystallization), `Crusher` / `Mill` (crushing), `Screen` (screening), `Dryer` (drying), `Granulator` (granulation), `Fluidbed` (fluidized bed), …

**Operational rule of thumb**: if the question is "get the solid out of the gas/liquid" → separator shelf (efficiency/recovery specs); if the question is "dry / crush / classify / crystallize / granulate this solid" → solids shelf (PSD / moisture / size specs). `Screen` sits on the solids shelf because it re-cuts the PSD by size class (each product's distribution is a subset of the feed's) — see the size-routing measurements below.

**Case index inside this skill**

- `examples/case25_solids_separation.py` — separation train on **MIXNCPSD**: `HyCyc` (liquid-solid) → `CCD` (washing) → `DRIER` (Mixer) → `Cyclone` (gas-solid), reproducing `Getting Started/Solids/solid4.bkp` stream-for-stream (VERDICT: SUCCESS).
- `examples/case14_solids_drying_screening.py` — solids-model train: `CFUGE` → `DRYER` → `SCREEN` → `MILL` (§32.1–32.7).
- `examples/case26_solids_substreams.py` — two-deck `Screen` chain on **MIXCIPSD** with three user substreams (§32.9).

**Two measured behaviours that decide separator modelling (both real-machine, V11.0)**

1. **Gas-solid Cyclone needs a vapor-only MIXED inlet substream** (case25 measured). Loading more polymer drags wash water through the CCD underflow; the N2 can no longer vaporize it at the mixer outlet and CYCLONE drops to **BLKSTAT=2** with `BLKMSG: LIQUID EXISTS IN THE MIXED SUBSTREAM OF INLEL STREAM`. The block still produces its split and mass closure still holds — BLKSTAT=2 = "spec failed", not "no output".
2. **IDEAL Screen splits a PSD interval STRADDLING the cut proportionally to its width** (case26 measured). Intervals entirely above the cut → coarse product; entirely below → fine; an interval containing the cut is split by the width fraction above it. Measured: cut 5.0 mm on the 4.8–5.1 mm interval (weight 0.25) → 1/3 of that interval (0.0833) reports coarse → CACO3 product 1000 → 583.3333 kg/h, and each outlet's PSD is renormalized to sum 1.

### 32.9 Substream types (Mixed / CI-solid / NC-solid) — how to choose and how to drive them (2026-10, from study article 2 + case25/case26 field-tested)

**Default choice (v3.10.0 rule — decide this BEFORE anything else):** unless a block demands otherwise or a PSD is needed, the global stream class is **CONVEN** and every stream uses only the **MIXED substream** — this is Aspen's own default ("The default stream class for most simulations is CONVEN. The CONVEN stream class has a single substream: the MIXED substream. By definition, all components in the MIXED substream participate in phase equilibrium" — official Getting Started - Solids Modeling). Do NOT introduce CI/NC/PSD substreams speculatively. Step up from Mixed **only** when:

1. **A block requires it** — e.g. a **Dryer in SHORT-CUT mode requires a CI or NC substream to exist** (moisture is held in the CI/NC substream, `MOIST-COMPS`/`EXITMOIST`); gas-solid models (Cyclone/HyCyc on solids), crusher/screen on solids similarly need the solid in a CI/NC substream.
2. **A particle-size distribution is needed** — PSD attributes REQUIRE a `*PSD` class (`MIXNCPSD` / `MIXCIPSD` / `MCINCPSD`).
3. **Solid species genuinely present** that must be excluded from phase equilibrium (inert solids, coal/ash/biomass) — then CISOLID (has MW) vs NC (no MW) per the family table below.

Everything else (VLE/LLE, electrolytes, reactions in the liquid, etc.) stays Mixed — electrolyte ions/salts in solution are **not** a reason to leave CONVEN (dissolved salt participates in chemistry inside MIXED; only precipitated solid crystals justify CI solid).

**Three substream families**

| Family            | Meaning                                                        | Typical contents                                                              |
| ----------------- | -------------------------------------------------------------- | ----------------------------------------------------------------------------- |
| `MIXED`           | conventional (molecular) substream                             | solvents, gases, water, any component with a molecular structure               |
| CI solid          | **conventional-inorganic/organic solid** — has a molecular structure and MW | sucrose, SIO2 / AL2O3 / CACO3 (`TYPE = SOLID`, from `APV110 SOLIDS`), salts    |
| NC solid          | **non-conventional** solid — no molecular structure, inert      | coal, char, ash, polymer (`NC` / `NCPSD`, carries only enthalpy + mass)        |

CI solids take part in chemistry (salt-out, reactions, solubility); NC solids are inert carriers. That is the deciding question when a solid could be declared either way.

**The seven stream classes (Setup → Stream Class) and the choice**

| SCLASS      | Contents                                  | When to use                                             |
| ----------- | ----------------------------------------- | ------------------------------------------------------- |
| `CONVEN`    | conventional only                         | no solids at all                                        |
| `MIXNC`     | conventional + NC solid                   | coal/ash/polymer with no PSD needed                     |
| `MIXCISLD`  | conventional + CI solid                   | CI solid, no particle-size distribution                 |
| `MIXNCPSD`  | conventional + NC solid + PSD             | NC solid WITH PSD — **case25**                          |
| `MIXCIPSD`  | conventional + CI solid + PSD             | CI solid WITH PSD — **case26**, **case14**              |
| `MIXCINC`   | CI solid + NC solid                       | mixed conventional/non-conventional solids              |
| `MCINCPSD`  | MIXCINC + PSD                             | both solid families with PSD                            |

PSD attributes REQUIRE a `*PSD` class (`MIXNCPSD` / `MIXCIPSD` / `MCINCPSD`); a `Dryer` in SHORT-CUT mode additionally requires a CI or NC substream to exist (article note).

**How a MIXCIPSD document declares its substreams (bkp text, case26 measured)**

```
? "STREAM-CLASS" SUBSTREAMS ? \
  DEF-SUBS-CLA SUBSTREAMS = MIXED \
  DEF-SUBS-CLA SUBSTREAMS = CISOLID \
  DEF-SUBS-CLA SUBSTREAMS = NC \
  DEF-SUBS-CLA SUBSTREAMS = NCPSD \
  DEF-SUBS-CLA SUBSTREAMS = CIPSD \
  DEF-SUBS-CLA SUBSTREAMS = "SUBST-A" TYPE = CISOLID ATTRIBUTES = PSD \   # user-named CI-PSD substream
  DEF-SUBS-CLA SUBSTREAMS = "SUBST-B" TYPE = CISOLID ATTRIBUTES = PSD \
  DEF-SUBS-CLA SUBSTREAMS = "SUBST-C" TYPE = CISOLID ATTRIBUTES = PSD \
? "STREAM-CLASS" "STREAM-CLASS" ? \
  DEFINITION SCLASS = CONVEN SUBSTREAMS = ( MIXED ) \
  DEFINITION SCLASS = MIXNC \
  DEFINITION SCLASS = MIXCISLD \
  DEFINITION SCLASS = MIXNCPSD \
  DEFINITION SCLASS = MIXCIPSD SUBSTREAMS = ( MIXED CIPSD "SUBST-A" "SUBST-B" "SUBST-C" ) \
  ...
```

Built-ins `MIXED` / `CIPSD` may stay EMPTY (`SUBSTREAM SSID = MIXED TOTAL = 0.`) — in case26 only the three user substreams carry flow. Per-substream conditions: `SUBSTREAM SSID = "SUBST-A" TEMP/PRES/BASIS = "MASS-FRAC" FLOWBASE = MASS TOTFLOW = 1000. TOTAL = 1.`, components per substream via `MOLE-FLOW SSID1 = "SUBST-A" CID = SIO2 FLOW = 1.`, and the PSD via `SUBS-ATTR SATTSUB = "SUBST-A" PSDID = PSD LIMUNITS = mm INTERVAL = (...) LOWER = (...) UPPER = (...) SUBSATT = (...)`.

**Component groups** (used by `How To/Hierarchy.bkp`; syntax for the library, not exercised by the cases):

```
COMPONENTS "COMP-GROUP" C2GROUP ? \ COMP-GROUP SUBSTREAM = MIXED L1 = ( C2H4 C2H6 )
COMPONENTS "COMP-GROUP" C3GROUP ? \ COMP-GROUP SUBSTREAM = MIXED L1 = ( C3H6 )
```

One record assigns a LIST of components to a substream — the tool for "these 5 isomers all belong to the heavy-oil substream" style specs.

**COM reachability boundary (case25 + case26 measured, identical conclusion)**

| Layer                                        | COM access                                                                 |
| -------------------------------------------- | -------------------------------------------------------------------------- |
| stream-class table, substream declarations   | **read-only** (`\Data\Setup\Stream-Class\Substreams\Input`, `...\Stream-Class\Input`) — bkp surgery only |
| per-substream stream conditions              | **writable + live**: `Streams\<S>\Input\TEMP\<SSID>`, `PRES\<SSID>`, `TOTFLOW\<SSID>`, `TOTAL\<SSID>`, `BASIS\<SSID>` |
| component flows                              | input: bkp `MOLE-FLOW SSID1/CID/FLOW`; output: `Output\MASSFLOW\<SSID>\<CID>` |
| PSD weights                                  | `Input\SUBSATT\<SSID>\#i` (0-based) writable + live; Aspen renormalizes to sum 1 |
| PSD mesh (LOWER/UPPER/INTERVAL)              | bkp blueprint only (`LIMUNITS\<SSID>` / `PSDID\<SSID>` are readable)        |
| Screen cut size                              | `Blocks\SCREEN1\Input\CUT_SIZE\<deckno>` (deck-keyed) writable + live       |

The flat nodes (`Input\TEMP`, `Input\TOTAL`) are collection parents — they read None and a write raises `AE_UNDERSPEC`; always go through the `<SSID>` child.

**Two traps measured on the two cases (they contradict each other — always measure first)**

1. **SUBSATT semantics vary by file**: in `solid4.bkp` (case25) the COM `Input\SUBSATT` values are **cumulative** (0,0,0,0,0,0.2,0.5,0.8,1.0); in `Multiple Substreams Demo.bkp` (case26) both the input `SUBSATT\<SSID>\#i` AND the result `Output\SUBS-ATTR\<SSID>\<i>\PSD` (1-based rows, real data in each row's `PSD` child; the collection-level value is just a row index) are **interval weights**. Writing interval weights into a cumulative node is a silent corruption — read a few entries and compare against the bkp `SUBSATT = (...)` list before writing.
2. **Screen routes by PARTICLE SIZE, not by component or substream identity** (case26 measured): moving SIO2's PSD from 0–1.8 mm up to 1.8–3.9 mm sent 933.33 kg/h of SIO2 out through the AL2O3-named stream. Stream names are labels; the model only sees the size distribution.

**PER_ERROR benign warning on the CI-solid cases**: both case25 (NRTL DCPLS for ACETONE above bound) and case26 (RKTZRA/ELEMENT 1 lower bound violated for SIO2) report `PER_ERROR=1` with every block `BLKSTAT=0` — input-translation warnings from the property system, not failures. The authoritative verdict is `BLKSTAT` (+ closure), exactly as §32.6.

#### 32.9.1 Default stream class when there is NO CI/NC substream (2026-10 field-verified)

The §32.9 stream-class table's `CONVEN` row says "no solids at all", but that means **no CI/NC *substream***, not "no `TYPE=SOLID` component". A solid that is a conventional molecular species (salts, sugars — `TYPE=SOLID` from `APV110 SOLIDS`) can be carried **inside the regular MIXED substream** without any CISOLID/NC/PSD structure:

- **Use `MIXCISLD`/`MIXCIPSD` only when a CI/NC *substream* is actually present** — seed crystals written into `FLOW\CISOLID`, or a particle-size distribution.
- **When the solid is generated/held entirely in-MIXED** (e.g. a Crystallizer whose dual-STOIC generation term uses `STOIC-SSID = MIXED`, and no `FLOW\CISOLID` sentence exists anywhere), the cleaner and correct choice is to **leave `SCLASS` empty (default `CONVEN`)**. A `SOLIDS-SEP` block then separates the crystal from the liquid purely on the component's `SOLID` phase — no CI substream is needed.
- ⚠️ **`SCLASS = "MIXED"` is an illegal enumeration** — Aspen throws "invalid symbolic value". The regular-substream default is the *empty* node (it displays as `CONVEN`), never the literal string `"MIXED"`. Do not set `SCLASS` to `"MIXED"` to "select the regular substream".

#### 32.9.2 Per-component output read path under CONVEN (no CI/NC substream, 2026-10 field-verified)

When `SCLASS = CONVEN` (only MIXED), the per-component output flows live at a **different node** than in a CI/NC-substream document:

- **Mass flow per component**: `Output\MASSFLOW3\<CID>` (e.g. `Output\MASSFLOW3\WATER`). This is the node that carries the per-component breakdown under a single MIXED substream.
- `Output\MASSFLMX\MIXED\<CID>` does **NOT** exist under CONVEN — `MASSFLMX\MIXED` is a **scalar total** (no per-component children) under a single-substream document, and reading the `<CID>` child returns `None`. (For a CI/NC-substream document the per-substream node is `Output\MASSFLOW\<SSID>\<CID>` per §32.9's reachability table — a distinct path.)
- **Molar flow equivalent**: `Output\MOLEFLOW3\<CID>` (analogous to the mass node; the single-substream `MOLEFLOW\MIXED\<CID>` also resolves — use whichever your document exposes).

Read the solid (crystal) mass as the `TYPE=SOLID` component's `MASSFLOW3`, and the liquid mass as the sum of the dissolved molecular components' `MASSFLOW3`. (Cross-check with the block's `SOL_FLOW` / `CRYST-FLOW` where available.)

---
