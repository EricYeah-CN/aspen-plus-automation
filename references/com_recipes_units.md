# Aspen Plus V11 Native COM Recipes — Unit Operations & Process Tools

> **Companion volume to [`com_recipes.md`](com_recipes.md)** (the core manual — read that first). This file holds §21, §22, §23, §24, §25, §26 only: Unit-operation & process-tool catalogue: separators / stream manipulation, pumps-compressors-valves, heat transfer, Sensitivity / Calculator, DSTWU shortcut. (The legacy tray/pack hydraulics tools were removed — use §39 `Column Internals` instead.)
>
> All paths are node-by-node probe-verified on a real Aspen Plus V11.0 machine; unit conventions live in [`unit_systems.md`](unit_systems.md).


## 21. V11 COM General Diagnostics Toolbox and API Differences (2026-08 reactor hard-fight distillation)

### 21.1 Chained-call iron rule (the most important one)

**Always chain the call `tree.FindNode(...).Elements.Add(...)`; do not cache intermediate collection objects in variables.** Under late binding, after `blocks = tree.FindNode(r"\Data\Blocks").Elements`, `blocks.Elements(i)` / `blocks.Item(i).Name` reports `<unknown>.Elements` or returns `None` — caching an intermediate variable invalidates the collection. Enumeration-type operations (Item/ItemName/for-in) are generally unreliable under late binding; only chained Add/FindNode is stable.

### 21.2 COM node Value writes the "document unit set", not SI

> Which set a given document is in, and what each set means: **[`unit_systems.md`](unit_systems.md)** §1/§3/§4.

`node.Value = x` writes the **current document unit set** (determined by `\Data\Setup\Global\Input\INSET` or the IN-UNITS section). The m06 file is `IN-UNITS ... PRESSURE=atm TEMPERATURE=C`, benzoic is METCBAR(bar,K). **When writing PRES above the limit and getting an error, the upper bound is the converted value of the document unit set** (e.g. under the bar system, writing PRES=101325 reports "must be ≤4934.61", i.e. 4934.61 bar is the limit). Before writing any dimensional node, first confirm the document unit set; do not default to SI/Pa/K.

### 21.3 Input-completeness diagnosis: NextIncomplete + AttributeValue

V11 has no `.COMPSTATUS` (huw52 depends on it to judge completeness, unusable in V11); substitutes:

- **`app.Engine.NextIncomplete(code=0)`**: returns a `(relative path string, node object)` tuple; walking along the chain locates missing inputs. Note the second element is the node object and only the first is the path string.
- **Stream completeness flag**: `tree.FindNode(r"\Data\Streams\<name>").AttributeValue(50)`, 0=incomplete / 1=complete; under the MIXCISLD system a newly added MATERIAL stream must explicitly fill `TOTFLOW/CISOLID=0` to set it to 1.
- **Block completeness/type bits**: `AttributeValue(12)` is a bit mask (GUI RadFrac=0x2090 vs COM RCSTR=0x2042), containing block type/completeness flag bits, usable as a reference for block-level difference diagnosis.
- **The single authoritative run status**: `Output\BLKSTAT` — 0=converged/normal; None=skipped/not executed (the output tree is not generated); 1=has warnings but still produces results. **Do not use PER_ERROR to judge block failure** (PER_ERROR is Design-Spec's convergence-error percentage, unrelated to whether the block executed).

### 21.4 gen_py cache corruption repair

If after early binding it reports `AttributeError: module ... has no attribute 'CLSIDToClassMap'`, the pywin32 gen_py cache is corrupted: delete the Windows `%TEMP%\gen_py` directory and rebuild.

### 21.5 Quick notes on other V11 vs old-version differences

- **No COMPSTATUS**: see §21.3.
- **Field naming**: COM node names use underscores (`SPEC_TYPE`), while in .inp/.bkp text they are hyphens (`SPEC-TYPE`) — trust the live tree node names; do not copy the bkp sentence names.
- **.bkp reopen loses stream feeds** (§17): block/reaction-set settings are kept, stream Input is all lost; after reopening you must rewrite the feed before Run2.
- **PER_ERROR=1 is a normal baseline**: a normally converged flowsheet may also report PER_ERROR=1; it is not a failure signal.

## 22. Simple Separators and Stream-manipulation Blocks: Flash3 / Decanter / Sep / FSplit / Mult / Dupl (2026-09 Chapter 4 teaching case field-tested)

> Scenario: building flash/liquid-liquid splitting/component separation + mixing/splitting/multiplying/duplicating from scratch. All three complete flowsheets (Flash2+Mixer+Decanter+Sep, Mixer+FSplit+Mult+Dupl, Flash3) were built and converged in one pass (BLKSTAT=0). Reusable templates: the three scripts case1~3 under `examples/` + `common_aspen.py` (with the common helpers set_feed/stream_res/dump_node).

### 22.1 Block types, ports and key input paths (all field-enumerated)

| Block                  | Add model name | Ports (field-enumerated)                         | Key input paths                                                                                                                                                                                                                                                                                             |
| ---------------------- | -------------- | ------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Three-phase flash      | `Flash3`       | F(IN), HS(IN), V(OUT), L1(OUT), L2(OUT), HS(OUT) | `TEMP`(K), `PRES`(atm), `SPEC_OPT` defaults to "TP"; `L2_COMP_MODE`="AUTO" (auto-detects the second liquid-phase component by default); `L2_COMP` explicitly specifies the key component (unset = the denser one is L2)                                                                                     |
| Two-phase flash        | `Flash2`       | F(IN), V(OUT), L(OUT) (§16)                      | same as above                                                                                                                                                                                                                                                                                               |
| Liquid-liquid decanter | `Decanter`     | F(IN), HS(IN), L1(OUT), L2(OUT), HS(OUT)         | `TEMP`(K), `PRES`, `EFFIC\<component ID>`=separation efficiency (the table is created automatically by component, write directly); `SPEC_OPT` defaults to "TEMP"                                                                                                                                            |
| Component separator    | `Sep`          | F(IN), P(OUT)×N, HS(OUT)                         | `FRACS\<outlet stream name>\MIXED\<component ID>` = the fraction of that component going to that outlet (after connecting the outlet the table generates rows automatically, **no InsertRow needed**; fill only one outlet, the rest = remainder); inlet/outlet flash can use defaults (TEMP=None, PRES1=0) |
| Splitter               | `FSplit`       | F(IN), HS(IN), WS(IN), P(OUT)×N                  | `FRAC\<outlet stream name>`=fraction (N−1 of them, the last outlet applies the remainder automatically, consistent with §17.2); `PRES1`=0 default = same pressure as the inlet (**a legal value, do not change**; this differs from Mixer where PRES=0 blows up)                                            |
| Mixer                  | `Mixer`        | F(IN)×N, P(OUT) (§4.4)                           | `PRES` must be set (0.0 blows up); taking the lowest inlet pressure is equivalent to the GUI default option                                                                                                                                                                                                 |
| Multiplier             | `Mult`         | F(IN), P(OUT)                                    | `FACTOR`=scaling factor                                                                                                                                                                                                                                                                                     |
| Duplicator             | `Dupl`         | F(IN), P(OUT)×N                                  | no parameters — but **you must write any one input field to "access" the block (see 22.2)**                                                                                                                                                                                                                 |

### 22.2 Dupl (duplicator) input-check failure: the 0x40 access bit (the biggest pitfall this time)

**Symptom**: a pure-COM flowsheet containing Dupl has `Run2()` return instantly (elapsed≈1.8 s), no `.his`, all blocks BLKSTAT=None, stream Output subtrees not generated — consistent with the §15 "input-check failure" symptom, but the bkp/.inp export check is **completely normal** (FLOWSHEET, each block's PARAM section all present).

**Locate** (single-block isolation method §19.1): Mixer/FSplit/Mult single blocks all BLKSTAT=0, only the Dupl single block reproduces the failure → pins it on Dupl.

**Root cause**: in the block node's `AttributeValue(12)` bit mask, **0x40 = the "has an input record (the form has been accessed)" bit**. Opening the Dupl form in the GUI sets it; a COM-created Dupl with no input → missing bit → the input check deems it "incomplete". Field-tested masks: M1/FS1/ML1=2105474, DP1=2105410, differing by 0x40.

**Fix**: explicitly write **any one input field** for Dupl (writing the default value is enough and does not change behavior):

```python
setval(tree, r"\Data\Blocks\DP1\Input\FLOW_TOL", 0.36)   # write the default back = access the form
# or DUTY_TOL=23.88458966, same effect; after writing the mask goes 2105410→2105474 and Run2 passes
```

**Generalization**: for any "zero-input-parameter" block type (Dupl and future similar ones), after COM creation uniformly write back one default-value field before running.

### 22.3 Flash3 connecting a heat stream → TEMP spec fails (adiabatic trap)

**Symptom**: Flash3 uses a TP spec (TEMP=345.15 K, PRES=1 bar) but after running the outlet is 44.96 °C ≠ the spec 72 °C, QNET=0, VFRAC=0 — the engine ran **adiabatically (duty=0)**.

**Root cause**: after HS(IN) is connected to a HEAT stream, the engine treats the heat stream as a spec source (the heat-stream value is 0 → adiabatic), and `Input\TEMP/PRES` is ignored. During probing `SPEC_OPT` still shows "TP", which **cannot reflect this switch**.

**Fix**: for TP-spec scenarios **do not connect HS(IN)** (same approach as §16 Flash2); read the heat duty back from `Output\QNET` (cal/s). Only if you need a duty spec should you connect a HEAT stream and write the heat-stream value.

### 22.4 Mass-fraction feed → molar flow conversion (Flash3 case)

When the PPT gives "total mass flow + mass fractions", convert to component molar flows using the database molecular weights (§6.3 formula), e.g.: 1000 kg/h, methanol 20%/water 30%/toluene 50% → 6.2416/16.6525/5.4265 kmol/h (MW=32.04286/18.01528/92.14097). After writing, verify with the feed stream `Output\MASSFLMX\MIXED`≈1000.

### 22.5 .bkp text structure notes (useful when parsing a raw bkp)

- **FLOWSHEET sentence**: in `BLOCK BLKID=X BLKTYPE=... IN=( S1 M0-1 S2 M0-1 ) OUT=( ... )` material streams and heat streams **appear in pairs**; `M0-1`/`M1-2` are heat-stream slot placeholders (one per port), not real streams — do not connect extra heat streams based on them.
- **Stream composition**: user-input stream specs are stored in a `SUBSTREAM SSID = MIXED TEMP = ...` sentence + an `SS-FLOWEMBED SSXML` embedded-XML section; component fractions follow immediately in a `MOLE-FLOW SSID1 = MIXED CID = <ID> FLOW = <value>` sentence (even when BASIS=MASS-FRAC it is still this sentence form).
- **Result vectors**: a bkp that has been run saves the `BLOCK <type> <name> BLKSTAT/RES_Q/VLE/LLE/SEP_INR @L_x (...)` result vectors, from which converged values can be extracted offline for comparison (e.g. 348.15=75°C flash temperature in FLS2_INR).
- **METCBAR unit set**: the bkp's `INSET = METCBAR` means a bar/°C display system; then TEMP=72 in a block PARAM means 72 °C, PRES=1 means 1 bar — different values from the MET system (K/atm); look at INSET first when parsing.

## 23. Fluid-transport Units: Pump turbine mode / Compr / MCompr multistage compressor / Valve (2026-09 Chapter 5 teaching case field-tested)

> Scenario: n-hexane line (pump→turbine→valve) + natural-gas line (single-stage isentropic compression→two-stage polytropic multistage compressor with intercooling→valve), PENG-ROB, all 6 blocks BLKSTAT=0. Complete template `examples/case5_fluid_transport_v4.py`.

### 23.1 Pump turbine mode (hydraulic turbine power recovery)

- The PUMP block supports turbine mode: `Input\PUMP_TYPE = "TURBINE"` (field-tested enumeration accepts only PUMP / TURBINE), the remaining inputs are the same as an ordinary pump (`OPT_SPEC='PRES'` + `PRES` + `EFF`).
- The output nodes are the same as Pump but **the power is negative** (recovery): `BRAKE_POWER` (shaft work, negative), `FLUID_POWER` (hydraulic power, negative), `TOC` (outlet temperature K).
- Check formula: |BRAKE| = |FLUID| × EFF.

### 23.2 Compr SEFF engine default 0.72 (the easiest pitfall to mismatch a hand calculation)

- **When `SEFF` is not written the engine defaults the isentropic efficiency to 0.72 (not 1.0)**: `EFF_ISEN`=0.72, `BRAKE_POWER` = `POWER_ISEN` / 0.72. A teaching problem on "isentropic compression" verified with η=1 will not match the power/outlet temperature.
- After explicitly setting `SEFF=1.0`, TOC = TOS (outlet temperature = isentropic temperature). Check formula: `BRAKE_POWER = POWER_ISEN / EFF_ISEN`.

### 23.3 MCompr multistage compressor complete recipe (order-sensitive + list inputs + cooler propagation)

**Writing order (wrong order → AE_UNDERSPEC)**: `OPT_SPEC="PRES"` → `NSTAGE=2` → `TYPE="ASME-POLYTROPIC"` → only afterwards can you write list inputs such as PEFF/MEFF/coolers.

- **TYPE enumeration**: only `ASME-POLYTROPIC` / `GPSA-POLYTROPIC` are valid (bare POLYTROPIC / ASME / GPSA all report "not a valid value").
- **List-node writing** (PEFF/MEFF/PDROPS/OPT_CLSPEC/DUTY are all lists; scalar writing is rejected): for an empty list first `Elements.InsertRow(cnt,0)` + `SetLabel(cnt,0,False,"1")` then write `els(cnt).Value`; for existing rows directly `els(idx).Value`. **Single-row semantic lists** (PEFF/MEFF/PDROPS/PRATIO/OPT_CLSPEC) appending row "2" reports AE_UNKERR.
- **Single-row global propagation**: PEFF row "1"=0.8 → both stages' EFF_POLY are 0.8; `DUTY` row "1"=−800 kW (write cal/s: −800e3/4.1868) → **the intercooler and the aftercooler each remove 800 kW** (total QNET −1600 kW). When the PPT only requires intercooling, note: the GUI can "not specify" the aftercooler individually, whereas COM can only write the whole column — the CS2 outlet temperature already includes the aftercooler's extra cooling. Cooler spec: `OPT_CLSPEC` row "1"="DUTY" (the enumeration also has TEMP etc.) + a negative `DUTY` row value (removing heat).
- **Stage pressure-ratio allocation**: `TYPE_STG="P-RATIO"` (the only usable enumeration) + `PRES`=last-stage outlet pressure → each stage's pressure ratio is purely geometric (2 stages, 2.0 MPa final pressure → each stage √5). **PDROPS interstage pressure drop cannot be applied**: 25 kPa interpreted in three units 25.0/25000/0.2467(atm) is all silently ignored by the engine, and writing PRATIO directly does not take effect either (the GUI equipressure-ratio option behaves the same) — when non-geometric/pressure drop is needed, switch to several single-stage Compr units in series.
- Ports: S1F(IN) / IF(IN) / FLS(OUT) (product) / LK(OUT) (liquid draw) / WD(OUT) / WS(OUT) / HS(OUT).
- Output nodes: `WNET` (total shaft work kW), `IND_POWER`/`BRAKE_POWER` (per stage, shaft work = indicated work/MEFF), `B_PRES` (stage outlet pressure atm), `B_TEMP` (stage outlet temperature K), `B_TEMP2` (stage inlet temperature K, i.e. after intercooling), `PRES_RATIO`, `EFF_POLY`; cooler duty from `DUTY_OUT`/`QNET` (cal/s).

### 23.4 Liquid volumetric-flow feed: 1000 m³/h → molar flow two-step conversion

- The COM tree `BASIS` enumeration has only MOLE-FLOW / MASS-FLOW / STDVOL-FLOW, **no LIQVOL-FLOW**. Two-step conversion:
  1. Trial-run with a known small flow (e.g. 100 kmol/h), read the stream `Output\RES_VOLFLOW` — **the unit is L/min, not m³/h!** (218.40 L/min = 13.10 m³/h; mistaking it for m³/h gives a non-physical density 39 kg/m³);
  2. `ρ_mass = Output\MASSFLMX / (RES_VOLFLOW×60/1000)` (kg/m³, add a sanity check like `assert 400<ρ<900`) → target flow = desired volume(m³/h) × ρ_mass / MW × 1000 (kmol/h).
- Field test: n-hexane 25°C 100 kmol/h → 13.10 m³/h → ρ=657.6 kg/m³ (literature 654.8, deviation 0.4%) → 1000 m³/h = 7631.23 kmol/h.

### 23.5 Component-ID resolution table (supplement to §3)

- Auto-resolved (DBNAME is auto-filled after writing the ID): `HEXANE`→N-HEXANE, `CH4`→METHANE, `C2H6`→ETHANE, `C3H8`→PROPANE.
- **`C6H14` is not resolved** — you must use the ID "HEXANE" or explicitly `DBNAME="N-HEXANE"`.

## 24. Heat-transfer Units: Heater + Utility + HeatX (2026-09 Chapter 6 teaching case field-tested)

> Scenario: Heater takes 45°C water (10000 kg/h) to 90°C and attaches a 125°C steam utility; HeatX's hot stream (90°C product) heats 25°C cold water 5000 kg/h. Properties IAPWS95, complete template `examples/case6_heat_exchangers.py`.

### 24.1 Heater + utility U-STEAM

- Ports `F(IN)` / `P(OUT)`; specs `Input\TEMP` (K) + `Input\PRES` (atm, write the feed's pressure when there is no pressure drop).
- **Utility creation**: `\Data\Utilities` container `Elements.Add("U-STEAM", "STEAM")`; inputs `TIN`/`TOUT` (saturated steam condenses at the same temperature, K), `CALOPT="DUTY"`.
- **Block↔utility association**: there is no fixed-name field in the block Input — enumerate all child node names of `\Data\Blocks\H1\Input`; for any key containing "UTIL" (e.g. UTIL_conn type) write "U-STEAM".
- Utility results are under `\Data\Utilities\U-STEAM\Output`: `BLKSTAT`, `UTL_USAGE{H1}` (usage), `UTL_TCOST` (cost); `UTIL_TYPE="GENERAL"`, `UTL_IN_TEMP` read back.
- Heater `Output\QNET` is readable (cal/s); **HeatX's `Output\QNET` is field-measured as null** — compute the heat duty from the stream enthalpy difference instead (or read the energy stream); do not rely on X1 QNET.

### 24.2 HeatX shortcut mode

- Ports: `H(IN)`/`H(OUT)` (hot side), `C(IN)`/`C(OUT)` (cold side).
- Inputs: `MODE="SHORTCUT"` (shortcut; there is also Detailed etc.), `TYPE="COUNTERCURRENT"` (countercurrent).
- **Spec enumeration**: `SPEC="DUTY"` + `VALUE` (cal/s, 1 kW=238.8459); for outlet-temperature specs use the candidate-trial writing of enumeration names (try `COLD-TEMP`/`COLD_TEMP`/`COLOUT-TEMP` one by one, accept only when the read-back is equal) — if you cannot remember the enumeration names, always try_set.
- Variant field test: cold-stream outlet 80°C spec (`SPEC=COLD-TEMP`+`VALUE=353.15`) converged, `B_COLDOUT.T_C=80.0`.
- **IAPWS95 property enumeration** likewise uses candidate-trial writing: `IAPWS95`/`IAPWS-95`/`IAPWS` (V11 accepts "IAPWS95").

## 25. Process Tools: Sensitivity / Calculator / Design-Spec Addendum (2026-09 Chapter 7 teaching case field-tested)

> ⚠️ **Sensitivity / Design-Spec are opt-in tools since v3.1.0**: use the relevant parts of this section only when the user **explicitly asks** for sensitivity analysis or Design-Spec; for the default target-hitting path see §35. (Calculator is not subject to this limit; use as needed.)

> Scenario: Flash2 (PD spec) → S-1 Sensitivity (DUTY 50–150 kW sweep) → DS-1 (VAPOR EtOH mass fraction 0.52) → C-1 Calculator (acetic acid=1.1×ethanol). NRTL-HOC, all blkstat=0, template `examples/case7_process_tools.py`.

### 25.1 Flash2's PD spec (underscore node name)

- Flash drum "specify pressure + specify heat duty" spec: `Input\SPEC_OPT` (**underscore**, not SPEC-OPT)=`"PD"` + `Input\PRES` (atm) + `Input\DUTY` (cal/s).

### 25.2 Sensitivity S-1 complete recipe (VARY uses hash-indexed rows)

- Container: `\Data\Model Analysis Tools\Sensitivity` → `Elements.Add("S-1","Sensitivity")`; form base `...\S-1\Input`.
- **Define variables (FVN_ series, named rows)**: `FVN_VARTYPE` table `InsertRow(0,0)`+`SetLabel(0,0,False,vid)` creates a row, then write `FVN_VARTYPE\vid` (`MASS-FLOW`/`MASS-FRAC`/`BLOCK-VAR`/`STREAM-VAR`...).
  - Stream variables: `FVN_STREAM\vid` + `FVN_SUBS\vid` ("MIXED") + `FVN_COMPONEN\vid` (component, note the field name is truncated to COMPONEN).
  - Block variables: `FVN_BLOCK\vid` + `FVN_VARIABLE\vid` (e.g. `COND-DUTY`/`REB-DUTY`/`DUTY`) + `FVN_SENTENCE\vid` (use `"RESULTS"` for block results, `"PARAM"`/`"COL-SPECS"` for input parameters) + `FVN_UOM\vid` (write `"cal/sec"` for energy types).
- **Expressions/headers**: `EXPR` table (row labels "1","2",..., value = variable ID or an expression such as `VF+VF1`); `LINE1\i`=column-header ID, `LINE2\i`=unit abbreviation (`KG/HR`, `MASSFR`, `CAL/SEC`).
- **VARY (manipulated variable, hash-indexed rows)**: `VARY_VARTYPE\#0` ("BLOCK-VAR"), `VARYBLOCK\#0`, `VARYVARIABLE\#0` (e.g. "DUTY"/"MOLE-RR"), `VARYSENTENCE\#0`, `LOWER\#0`/`UPPER\#0`/`INCR\#0`, `OPT_LIST\#0`="RANGE", `OPT_RANGE\#0`="INCR", `VARYUOM\#0` (for display).
- **Unit iron rule: LOWER/UPPER/INCR are always passed to the engine in the block's native unit** (energy=cal/s: write 50 kW as 50×238.8459); `VARYUOM` is only a display field — writing 50/150 copied from the GUI display will be taken by the engine as 50 cal/s.

- **⚠️ THE LINKED-ROW-GROUP TRAP (root-caused 2026-10-10, water–ethanol RadFrac, real-machine isolated)** — this is the #1 cause of a "S-1 never runs" hang and it is **not** a validation-cache problem, so the §-below refresh ladder will never fix it:
  - The **DEFINE step and the VARY step share ONE row group**. `FVN_VARTYPE.SetLabel(0,0,False,vid)` **already opens row `#0` of the whole vary group** — measured: `VARY_VARTYPE`/`LOWER`/`UPPER`/`INCR` all go 0 → 1 at exactly that call, with no `InsertRow` anywhere on the VARY side.
  - All 14 VARY-side tables (`VARY_VARTYPE`, `VARYBLOCK`, `VARYVARIABLE`, `VARYSENTENCE`, `LOWER`, `UPPER`, `INCR`, `OPT_LIST`, `OPT_RANGE`, `VARYUOM`, `VALUES`, `LIST`, `FACTOR`, `NPOINT`) are **one synchronised group too**: one `InsertRow(0,0)` on **any one** of them opens the row in **all** of them. Fixing a mis-count by looping `InsertRow` over the whole tuple multiplies the row count — 14 calls ⇒ 14 rows.
  - **Symptom of >1 vary row**: `tree.FindNode(r"...\Sensitivity\S-1").NextIncomplete()` returns `('\\Model Analysis Tools\\Sensitivity\\S-1', 1)` **for ever**; `Run2` returns in ~0.35 s instead of ~3.5 s (engine silently skips the tool); `Output\SENSVAR` count stays 0, `BLKSTAT` is `None`; the block is **dropped entirely from the `.inp` export** (no `SENSITIVITY` keyword), which is the fastest way to confirm the diagnosis.
  - **RULE**: open the vary row **exactly once, and only if DEFINE did not already open it**. Check `Elements.Count` on `VARY_VARTYPE` first; call one `InsertRow(0,0)` only when it is 0. After writing, assert the count is exactly 1 (trim extras with `Elements.Remove(Count-1)` if a stale block left more).
  - `NextIncomplete()` **lives on the tree node itself** — `tree.FindNode(S1path).NextIncomplete()` returns `(path, flag)`; a healthy form returns `('', 0)` (note: empty-string path, flag 0). Calling it on the `...\Input` sub-node raises `(1,'Aspen.Navigation','该功能尚未生效')`; `app.Engine` has no such member.

- **⚠️ `FEED-STAGE` needs `VARYID1` = the feed stream name** — `VARYVARIABLE="FEED-STAGE"` + `VARYSENTENCE="FEEDS"` is **ambiguous on its own**: the RadFrac FEEDS section may hold several feeds, so the engine also needs to know *which* feed. That discriminator is **`VARYID1\#0` = the feed stream id** (e.g. `"FEED"`). Without it `NextIncomplete()` stays `('...\S-1', 1)` no matter how often the bounds are rewritten. `VARYID1` is accepted (and may be left empty) for the other block variables (`NSTAGE`/`MOLE-RR`). The CC-node list also exposes `VARYID1`/`VARYID2`/`VARYID3`/`VARYPARAMNO`/`VARYSTREAM`/`VARYSUBS`/`VARYCOMPONEN` for the other BLOCK-VAR flavours.
  - Accepted `(VARYVARIABLE, VARYSENTENCE)` triples for RadFrac, re-confirmed: `NSTAGE`→`PARAM`, `FEED-STAGE`→`FEEDS` (+`VARYID1`), `MOLE-RR`→`COL-SPECS`. `BASIS-D` is **not** a valid spelling in V11 — use `MOLE-D`.

- **Enumeration/validation cache pitfall (winning sequence)**: if after writing all VARY fields `NextIncomplete()` still reports incomplete → **rewrite LOWER/UPPER/INCR once more (or change the VARYUOM form) then inc_check**; the validation refresh triggers within 2–3 rounds; case8's MOLE-RR VARY passed via exactly this sequence. **Use this ladder only after the linked-row-group check above passes** — the two problems look identical but the fix is opposite.
- **Result reading**: `...\S-1\Output\SENSVAR` (result table, rows=sweep points, columns=EXPR), `Output\VARID`, `Output\BLKMSG`.
- **Removal must use `Elements.Remove("S-1")`** — writing `Input\DISABLE="YES"` to disable makes `NextIncomplete` always report S-1 incomplete, **deadlocking the whole flowsheet Run**.

### 25.3 Calculator C-1

- Container: `\Data\Flowsheeting Options\Calculator` → `Elements.Add("C-1","Calculator")`.
- Variable rows same as S-1 (FVN_ named rows): `FVN_VARTYPE\vid="STREAM-VAR"` + `FVN_STREAM`/`FVN_SUBS`/`FVN_VARIABLE`/`FVN_PHYS_QTY`/`FVN_UOM`.
- **READ_VAR / WRITE_VAR (single-row table)**: after `InsertRow(0,0)`, `Elements(0).Value = varid` (not a named row!).
- **FORTRAN_EXEC (single-row table)**: `Elements(0).Value = "F        ACETF=1.1*ETHF"` (the format requires multiple spaces for alignment after the leading "F").
- For execution-strategy fields related to "SEQUENCING", if NextIncomplete errors, rewrite to trigger a refresh as in 25.2.

### 25.4 Design-Spec's two VARYSENTENCE values

- Manipulating **input parameters** of Flash2/Heater etc.: `VARYSENTENCE="PARAM"` (case7 DS-1 uses B2 DUTY).
- Manipulating RadFrac **column spec parameters**: `VARYSENTENCE="COL-SPECS"` (see §26.4).
- `VARYUOM`/`VARYPHYS_QTY` are auto-resolved by Aspen at validation time (read back cal/sec, ENTHALPY-FLO etc.), **do not overwrite manually**.

## 26. Column Design: DSTWU Shortcut → RadFrac Rigorous (2026-09 Chapter 8 teaching case field-tested)

> Scenario: benzene/toluene 15000 kg/h (40/60 wt%), PENG-ROB; DSTWU sizes the column (recoveries 0.9849/0.0033) → RadFrac constant basis (22 stages/feed at stage 14/RR=2.902/D=75.9745) → S-1 sweeps RR → DS-1/DS-2 dual-end purity. All converged; PPT comparison D:F 0.4354 vs 0.435399, NSTAGE 22.50≈22, feed stage 13.53≈14. Template `examples/case8_dtwu_radfrac.py`.

### 26.1 DSTWU (Winsmith-Underwood shortcut method)

- Ports: `F(IN)` / `D(OUT)` (distillate) / `B(OUT)` (bottoms).
- Inputs: `PTOP`/`PBOT` (atm), `LIGHTKEY`/`HEAVYKEY` (light/heavy key component IDs), `RECOVL` (light-component top recovery 0.9849), `RECOVH` (heavy-component top recovery 0.0033), `COND="NO"` (no condenser? enumeration NO/YES per the problem).
- **Two critical fixes (must do or it will be wrong)**:
  1. `RR = -1.2` — **the negative sign = multiplier semantics** (actual reflux ratio = 1.2×Rmin); writing a positive value is taken as an absolute reflux ratio.
  2. `OPT_NTRR = "RR"` — **free-variable selector**: by default when NSTAGE is given the RR input is ignored; only selecting "RR" (the enumeration also has NSTAGE etc.) lets the engine back-calculate the theoretical stages from RR.
- Output: `MIN_REFLUX`, `ACT_REFLUX`, `ACT_STAGES` (22.4961), `MIN_STAGES`, `FEED_LOCATN` (13.53), `RECT_STAGES`, `DIST_VS_FEED` (D/F 0.435399), `COND_DUTY`/`REB_DUTY`, `DISTIL_TEMP`/`BOTTOM_TEMP`.
- Swapping blocks: after exporting the DSTWU results, `tree.FindNode(r"\Data\Blocks").Elements.Remove("B1")`, then Add RadFrac to reuse the streams.

### 26.2 RadFrac baseline input (PPT constant version)

- Ports: `F(IN)` / `LD(OUT)` (top liquid distillate) / `B(OUT)`.
- Inputs: `NSTAGE=22` (**including total condenser + reboiler**), `FEED_STAGE\FEED=14` (**with the feed stream name as the row label**), `CONDENSER="TOTAL"`, `PRES1=1.01325`, `BASIS_RR=2.902`, `BASIS_D=75.9745`, `D_BASIS="MOLE"`, `RR_BASIS="MOLE"`.
- The Output keys use **underscores**: `Output\COND_DUTY`/`REB_DUTY` (cal/s; case −2115 kW / +2192 kW).

### 26.3 S-1 on RadFrac (sensitivity before Design-Spec)

- VARY uses `VARYVARIABLE="MOLE-RR"` + `VARYSENTENCE="COL-SPECS"`; the bounds are dimensionless so write 2.0–4.0/INCR 0.2 directly (no unit-conversion issue — only energy types need cal/sec).
- Variable-definition rows may mix stream variables (MASS-FRAC) and block variables (`FVN_SENTENCE="RESULTS"` + `FVN_UOM="cal/sec"`).
- **Order: run S-1, export, then Remove, then build DS** — RR manipulated by both S-1 and DS will fight.

### 26.4 Design-Spec dual targets (top 0.995 / bottom 0.99)

- DS-1: target DIST benzene mass fraction 0.995, VARY=`MOLE-RR`+`COL-SPECS` (1.0–10.0).
- DS-2: target BTMS toluene mass fraction 0.99, VARY=`MOLE-D`+`COL-SPECS` (40.0–120.0 kmol/h).
- Each of the two DS has one `FVN_VARTYPE` row (WD/WT), `EXPR1`=variable ID, `EXPR2`=target value, `TOL=0.0005`; after running read the final manipulated value from `...\DS-x\Output\FINAL_VAL`.

