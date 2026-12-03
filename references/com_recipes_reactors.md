# Aspen Plus V11 Native COM Recipes — Reactors (RCSTR / RPlug / RStoic)

> **Companion volume to [`com_recipes.md`](com_recipes.md)** (the core manual — read that first). This file holds §20, §28 only: Reactor automation: RCSTR/RPlug/RStoic status and the reliable bkp surgery route, plus the line-folding surgery that makes the four base reactors load and run..
>
> All paths are node-by-node probe-verified on a real Aspen Plus V11.0 machine; unit conventions live in [`unit_systems.md`](unit_systems.md).


## 20. Reactor Automation (RCSTR / RPlug / RStoic) Status and Reliable Route (2026-08 huw52 library evaluation conclusion)

> Source: evaluated the open-source library huw52/AspenPlus-Python-Interface (CodeLibrary.py, 4359 lines) and field-tested its reactor recipes node by node under V11. Core conclusion: **pure COM can "create blocks/connect ports/write scalar inputs", but cannot attach a reaction set to RCSTR/RPlug → the engine silently skips that block at run time**. The reliable automation route for reactors remains "official-base-plate subtractive surgery", not building from scratch via COM.

### 20.1 huw52 library evaluation: what is reusable and what is not

| Library capability                                                | Evaluation                                    | Notes                                                                                                                                                                                       |
| ----------------------------------------------------------------- | --------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `Elements.Add("name!model")` create block / create stream         | ✅ V11 field-verified usable                   | Consistent with §4, `"TESTC!RCSTR"` creating a block is OK                                                                                                                                  |
| `Ports` node `Elements.Add(stream name)` connect port             | ✅ V11 field-verified usable                   | Consistent with §4.3; the order must be create the stream first, then connect the port                                                                                                      |
| `EnsureDispatch("Apwn.Document")` early binding                   | ⚠️ Partially usable                           | Early binding only suits **top-level methods** (Run2/Export/SaveAs); deep-path fields still need late binding `tree.FindNode(...)`, as the gen_py static type library has no dynamic fields |
| `InitFromArchive2(absolute path)` reopen                          | ✅ usable                                      | Equivalent to InitFromFile; note the bkp reopen loses stream feeds (§17)                                                                                                                    |
| `Export(1..6, filename)` series                                   | ✅ usable                                      | 1=bkp 2=rep 3=sum 4=inp 5=inp+graphics 6=run messages; `.inp` is the gold standard for observing the text the engine actually receives                                                      |
| `BlockCheckIfInputsAreComplete` / `SheetCheckIfInputsAreComplete` | ❌ **not usable in V11**                       | Depends on the `.COMPSTATUS` property, which the V11 type library (IHapp/IHNode) **does not have**; instead use the §21.3 NextIncomplete/AttributeValue                                     |
| RCSTR/RPlug reactor GET/SET functions                             | ⚠️ scalar inputs usable, reactions not usable | The function names are written as `BLK_CISTR_*` (CISTR), and it **explicitly comments "KINETICS IS STILL MISSING!!!"** — the library itself cannot define reactions/kinetics either         |

### 20.2 Hard limits of pure-COM RCSTR (field-tested root-cause chain)

V11 field test: for a COM-built RCSTR block, scalar inputs (`SPEC_TYPE`/`VOL`/`TEMP`/`PRES`/`NPHASE`/`PHASE`/`SCALING`/`ALGORITHM`/`SOLVER`/`TERM_LEVEL`/`SPEC_OPT`/`REACSYS`) all write-read correctly, and the `.inp` export matches the GUI block's PARAM line word for word — **but the engine still silently skips the block at run time** (`Output\BLKSTAT`=None, outlet stream node MISSING), while a GUI-born RCSTR block in the same document has BLKSTAT=0 as usual.

The decisive control (.inp gold standard) pinned the root cause: a runnable GUI RCSTR has one extra line `REACTIONS RXN-IDS=R1` (attaching reaction set R1), which a COM block can never write:

1. **`Input\RXN_ID` is a "positional ID table with an unlabeled dimension"**: `SetLabel(0,0,False,"R1")` reports `this dimension has no label`; `Item(1)` returns `None`; although `InsertRow(0,0)` makes Count go 0→1, the empty row is discarded on export (there is still no `RXN-IDS` line in the .inp).
2. Thus COM RCSTR falls into a deadlock: `REACSYS=YES` but no reaction set → incomplete input, **the whole flowsheet input check fails** (the BLKSTAT of the GUI block in the same document also becomes None); `REACSYS=NO` with no reaction → the engine silently skips that block (the other blocks run as usual).
3. The huw52 library is equally stuck here ("KINETICS IS STILL MISSING") — **this is not a V11-specific defect, but a general gap of the COM interface for reactor reaction-set definition**.

> Note: "stoichiometry-only reactors" such as RStoic/RGibbs/RYield theoretically have a chance of running via pure COM (RStoic's reaction set also goes through `Input\RXN_ID` and is equally limited; RGibbs uses component Gibbs-free-energy minimization and needs no explicit reaction, and may be the only reactor feasible via pure COM — not field-tested). RPlug and RCSTR are both of the "must attach a reaction set" type, with the same limitation.

### 20.3 Reliable route: official-base-plate subtractive surgery

Pure COM cannot attach a reaction set to a reactor, so **reactor automation does not build from scratch via COM; instead it goes "open an official/existing bkp containing the reactor → text subtractive surgery → reopen and re-run"**:

1. `open()` an official example (find RCSTR/RPlug examples in `examples_catalog.md`) or an existing bkp containing a reactor;
2. Export the bkp (text) → text-edit to delete unneeded block/stream/reaction-set sections, change the target parameters → save as;
3. `InitFromArchive2` reopen → **rewrite the feed** (bkp reopen loses stream feeds, a known pitfall in §17) → `Run2`.

Verified on m06 example 8.5 (**ethyl acetate esterification RCSTR, POWERLAW forward/reverse second-order kinetics**): polytut.bkp subtractive surgery + system replacement produced `m06_ex85_rcstr.bkp` with BLKSTAT=0 running through, product ethyl acetate 85.5 kmol/h exactly matching the textbook target. The section structure a reactor bkp must retain for reference:

- Block definition: `BLOCK RCSTR <name> ... PARAM SPEC-TYPE=... VOL=... TEMP=... PRES=... NPHASE=... PHASE=... SCALING=COMPONENTS ALGORITHM=MIXED ... CONVERGENCE SOLVER=NEWTON ... REACTIONS RXN-IDS=(R1)`;
- Reaction-set definition: `REACTIONS <type> R1 ...` (FREE-RAD radical polymerization / POWERLAW / EQUIL / LHHW etc.) + their kinetics/stoichiometry sections;
- Keep the components and property methods referenced by the reaction set.

### 20.4 Reaction-type selection and the POWERLAW reaction-set injection paradigm (2026-09 example 8.5 field-tested)

**Iron rule of reaction-type selection**: the **common** kinetics for RCSTR/RPlug is **POWERLAW (power law) or LHHW**, not EQUIL. EQUIL (`REACTYPE=EQUIL` + `KBASIS` + A/B/C/D coefficients) is only for **pure equilibrium reactions** (the reaction rate is constrained only by the equilibrium constant, no kinetics). A "reversible reaction given forward/reverse rate constants k1, k2" in textbooks/engineering always uses POWERLAW. Choosing the wrong type (writing k1/k2 with EQUIL) is the number-one reason a reactor will not run.

**Complete POWERLAW reaction-set bkp injection format** (one REAC-DATA each for forward/reverse, STOIC writes the reactants + EXPONENT, STOIC1 writes the products):

```
? REACTIONS POWERLAW "R1" ? ; "SET1_MOLE" ; \
 REAC-DATA R-D-REACNO = 1 PHASE = L R-D-CBASIS = MOLARITY PRE-EXP = 1.000000E+03 <0> <0> \
   ACT-ENERGY = 0.0 <39> <3> T-REF = 60.0 <22> <4> \ \
 REAC-DATA R-D-REACNO = 2 PHASE = L R-D-CBASIS = MOLARITY PRE-EXP = 2.630877E+02 <0> <0> \
   ACT-ENERGY = 0.0 <39> <3> T-REF = 60.0 <22> <4> \ \
 STOIC REACNO = 1 STOIC-CID = ETOH STOIC-SUBS = MIXED COEF = -1.0 <0> <0> EXPONENT = 1.0 <0> <0> \
   / REACNO = 1 STOIC-CID = HAC STOIC-SUBS = MIXED COEF = -1.0 <0> <0> EXPONENT = 1.0 <0> <0> \
   / REACNO = 2 STOIC-CID = ETAC ... / REACNO = 2 STOIC-CID = WATER ... \ \
 STOIC1 REACNO1 = 1 STOIC-CID1 = ETAC STOIC-SUBS1 = MIXED COEF1 = 1.0 <0> <0> ... \ \
 DESCRIPTION DESCRIPTION = "Ex8.5" \
```

Key points:

- **Forward/reverse rate constants**: R-D-REACNO=1 is the forward reaction, =2 the reverse reaction (the REACNO numbering in the Reactions object); the ratio of the two rate constants `k1/k2 = equilibrium constant K = exp(lnK)`. In example 8.5, `lnK=1.335` → `K=3.801`.
- **CBASIS=MOLARITY**: based on molar concentration (unit m³/(kmol·s)), corresponding to the molar-concentration equilibrium constant given in the textbook; if a partial-pressure basis is used it is `CBASIS=MOLEFRAC` and the like (different unit systems).
- **STOIC semantics**: the `STOIC` section writes reactants (COEF negative), the `STOIC1` section writes products (COEF positive); each entry also carries `EXPONENT` (that component's order in the rate expression; for a second-order reaction each is 1.0).
- **Where EXPONENT goes**: `EXPONENT` appears only in the `STOIC` (reactant) section; `STOIC1` (product) does not write EXPONENT.

**Two fatal traps**:

1. **`DESCRIPTION "..."` must not span lines (unclosed quote → silently drops the block)**: if `wrap78` splits a `DESCRIPTION "..."` string containing a space across lines, the quote is unclosed, and the Aspen loader will **silently discard the entire FLOWSHEET/block** (`\Data\Blocks` child node `Elements.Count=0`), while the `.inp` export still looks normal (the REACTIONS section parses correctly, only the FLOWSHEET section is empty). **DESCRIPTION must use a short string closed on a single line** (e.g. `DESCRIPTION DESCRIPTION = "Ex8.5"`), or simply omit DESCRIPTION. When diagnosing, use `Elements.Count` + whether the FLOWSHEET section in the `Export(4)` .inp is empty to locate it.
2. **PRE-EXP too large → numerically stiff → non-physical solution**: when PRE-EXP is at the 1E6 order, RCSTR produces a non-physical solution (in example 8.5 HAC outlet 56343 kmol/h, conversion −249, BLKSTAT=1). **A PRE-EXP at the 1E3 order converges quickly toward equilibrium with physical results**. Supporting technique: `ACT-ENERGY=0` keeps the k1/k2 ratio from drifting with temperature (constant-temperature equilibrium constant), and `T-REF` takes the reactor operating temperature.

**Conversion from textbook Arrhenius parameters to Aspen POWERLAW (2026-09 image case field-tested)**: textbooks often give `k = A·exp(-E/RT)` (A: m³/(kmol·s), E: kJ/kmol). In Aspen POWERLAW, `k = PRE-EXP·exp[-ACT-ENERGY/R·(1/T - 1/T-REF)]` (with T-REF) or `k = PRE-EXP·exp[-ACT-ENERGY/(R·T)]` (T-REF=0). **Recommended practice**: T-REF takes the reactor operating temperature, PRE-EXP takes the k value at that temperature; ACT-ENERGY = E(kJ/kmol) / 4.1868 → cal/mol. This image case: A₁=1.9E8, A₂=5.0E7, E=59774 kJ/kmol, T_ref=100°C → PRE-EXP₁=0.815, PRE-EXP₂=0.215 m³/(kmol·s), ACT-ENERGY=14277 cal/mol; at 100°C the HAC conversion is 43.9%, product ETAC 13.18 kmol/h.

**Complete reusable template**: `aspen_modules/m06_ex85.py` (9-step subtractive surgery + POWERLAW injection + reopen and re-run, ETAC 85.5 kmol/h). RPlug is analogous: change the block model to `BLOCK RPLUG`, the reaction-set section is completely identical, and the kinetics are attached the same way (#32 example 8.6 already field-verified, see §20.5).

New scripts for this image case: `aspen_modules/m06_rcstr_esterification.py` (real Arrhenius parameters, IDEAL properties, 100°C basis) and `m06_rcstr_esterification_scan.py` (60~120°C sweep).

### 20.5 RPlug plug-flow reactor COUNTER-COOL configuration and semantic traps (2026-09 example 8.6 field-tested)

Example 8.6 propylene chlorination to allyl chloride (Cl₂+C₃H₆ two parallel irreversible gas-phase chlorinations), reusing `m06_ex85.py` subtractive surgery, only replacing the RCSTR block with RPlug and changing the reaction set to dual parallel POWERLAW. **Run result**: BLKSTAT=0, cooling-water inlet 81.37°C (computed value), outlet 90.0°C (specified value), product temperature 104.73°C, C3H5Cl=0.000552 kmol/h, C3H6Cl2=0.02253 kmol/h, Cl2 conversion 29.97%, material balance exact (Cl2 consumed = C3H6 consumed = sum of the two products).

**Complete RPlug COUNTER-COOL block bkp format** (geometry + pressure drop + coolant section, none may be missing):

```
? BLOCK RPLUG B1 ? ; "SET1_MOLE" ; ; ICON1 ; \
 PARAM TYPE = "COUNTER-COOL" LENGTH = 7.62 <17> <3> DIAM = 0.0508 <17> <3> \
   PRES = 2.0265 <20> <3> PDROP = 0.0 <75> <5> NPHASE = 1 PHASE = V \
   U = 28.3912 <16> <5> \ \
 COOLANT CTEMP = 80. <22> <4> TEMP = 90. <22> <4> \ \
 PRODUCTS SID = PROD \ \ "BLOCK-OPTION" BLKOPFREWAT = NO \ \
 REACTIONS RXN-ID = ( "R1" ) \
```

Key points (all field-tested lessons):

- **`PRES` / `PDROP` are mandatory**: missing these two (especially the coolant section) makes the engine silently skip the block; after Run2, BLKSTAT=None, output all null, returns in a few seconds. Incomplete reactor input is the number-one reason RPlug "looks built but does not run".
- **The `COOLANT` section semantics are the opposite of intuition (the biggest trap)**:
  - `TEMP` = **coolant outlet temperature (the spec target, 90°C in this problem)**;
  - `CTEMP` = **coolant inlet temperature (initial value, 80°C in this problem)**, and RPlug will **back-solve and override** that inlet temperature.
  - Original official documentation: "For reactors with countercurrent external coolant, RPlug calculates the coolant inlet temperature. The result overrides your specified inlet coolant temperature."
  - The methanol Lurgi official example's DESIGN-SPEC corroborates: `DEFINE` reads `BLOCK-VAR R201-B COOLANT-TIN SENTENCE=COOLANT` (reads the computed inlet temperature), while `VARY` manipulates the `COOLANT` section's `TEMP` (i.e. the outlet temperature) to in turn control the inlet target.
  - Field test: writing `CTEMP=90 TEMP=80` gives an outlet temperature of 80 (wrong); after swapping to `CTEMP=80 TEMP=90` it correctly gives inlet 81.37 (computed value), outlet 90.0 (specified value).
- **The coolant stream is an independent substream (M1)**: RPlug's IN list carries the process stream (M0-1) and the coolant stream (M1-2) in order, and the OUT list is in reverse order (coolant M1-2 before process M0-1); the coolant stream itself is an ordinary MATERIAL stream (temperature/mass flow/pressure filled independently).
- **Kinetic parameter units (critical correction)**: example 8.6's pre-exponential factors `1.5e6`/`90.46` **are themselves on the SI molar-concentration basis m³/(kmol·s); do not multiply again by the ft³/(lbmol·h) conversion factors 0.062428/3600**. Only the activation energy is in the British Btu/lbmol and needs `×0.5556` to cal/mol (27200→15111, 6860→3811). If the pre-exponential factor is wrongly converted (1.5e6→26.015), the conversion at 200°C is only ~1e-4 %, physically meaningless.
- **U conversion**: `U = 24.412 kcal/(h·m²·K) × 4186.8/3600 = 28.39 W/(m²·K)`.
- The POWERLAW reaction set for the dual parallel reactions is completely identical to §20.4: two `REAC-DATA` (`R-D-CBASIS=MOLARITY`), reaction 1 (main reaction Cl2+C3H6→C3H5Cl+HCl) and reaction 2 (side reaction Cl2+C3H6→C3H6Cl2) each with its own STOIC/STOIC1; both reactions' `STOIC` contain the two reactants Cl2, C3H6 (COEF=-1, EXPONENT=1.0).

**Diagnostic technique**: RPlug results such as outlet temperature/conversion must be read from the tree in the same session after Run2 (`Output\BLKSTAT`, outlet stream `TEMP_OUT`, coolant stream `TEMP_OUT`); after saving the .bkp and reopening, the stream output nodes are all None (a known pitfall in §17), so you cannot read results by reopening result.bkp.

## 28. Reactor bkp Line-folding Surgery (2026-09 Chapter 10 final version — solved)

> All four Chapter 10 reactors (RS1 RStoic / RY1 RYield / RE1 REquil / RG1 RGibbs, PENG-ROB) went through: **S1 exactly hits the PPT target (CH4 5.4/H2O 50.8/CO2 14.6/H2 58.4 kmol/h, delta=0)**, S2 hits to the ten-thousandth, RE1 methanol reforming is near-complete conversion, RG1 WGS equilibrium is physically reasonable. Template `examples/case10a_reactors.py` (the skeleton `case10_skel.bkp` is generated on demand by `_gen_case10_skel.py`; the repo does not commit the .bkp). The four GUI-native reference sentences are archived in `<outputs_root()>/probe44_native_blocks.json` (a runtime artifact — never inside the skill; see `examples/_paths.py`).

### 28.1 Root-cause conclusion on swallowing: a single over-long line → line-folding surgery (probe35→43 series evidence)

- The old conclusion "multiple-record insertion is swallowed by the parser" is the **surface**; the true cause = **the inserted sentence's single line exceeding 400+ characters**, and the Aspen bkp parser discards records following the over-long line (regardless of `/` or `\ \` separators; at most the first 3 surviving is a coincidence boundary of the line-length effect).
- **Solution: line-folding surgery** — greedily fold the inserted text at ≤68 columns (native bkp is all ≤78 columns); after loading, **all entries survive** (RSTOIC 4 STOIC+CONV, RYIELD 5 yields, REQUIL 4 STOIC+EXTENT-SPEC, all three field-verified).
- The `fold()` implementation is in `examples/case10a_reactors.py`: greedy token folding; the iron rules are in 28.2.
- Previously falsified hypotheses: separator format (probe35 matrix), missing EO tail section (probe41 X1-X3), pure COM writing of RSTOIC/RYIELD (28.6).

### 28.2 bkp lexical rules (line-folding iron rules, probe42/43 evidence)

- **Trailing backslash `\` at end of line + newline = escaped newline** (continuation), not a sentence separator — if folding ends a line on `\` the two clauses are glued into one token and parsing breaks (blocks=0 or sentence truncation). Iron rule: **no line-end token may be `\`**.
- A newline may safely appear between ordinary tokens; a line may begin with `/`, `\ \`, or a letter (native files commonly begin lines with `/`).
- Clause separator = ` \ \` (backslash space backslash space); **block-sentence closure = a single `\`** followed by ` ? BLOCK <next block>` (top-level sentences begin with `?`).
- 79-column folding uses ` &` (on the .inp side); on the bkp side just insert a newline.

### 28.3 Authoritative coding templates for the four reactors (GUI-native sentences, extracted by probe38/44)

Overall block-sentence skeleton: `? BLOCK <model type> <block name> ? ; "<unit-set label>" ; ; ICONn ; \ PARAM ... \ \ <clauses>...` (note type first, name second).

- **RSTOIC** (`Rstoic反应器.bkp`, METCHEM_MOLE):`\ PARAM TEMP = 750. <22> <4> PRES = 1. <20> <3> \ \ STOIC REACNO = 1 STOIC-CID = CH4 STOIC-SSID = MIXED COEF = -1. <0> <0> \ \ STOIC ... \ \ STOIC1 REACNO1 = 1 STOIC-CID1 = CO2 STOIC-SSID1 = MIXED COEF1 = 1. <0> <0> \ \ STOIC1 ... \ \ CONVEX EXT-REACNO = 1 KEY-SSID = MIXED KEY-CID = CH4 CONV = 0.73 <0> <0> \ \ PRODUCTS SID = S2 \ \ FORCONTROL FCVAR1 = H2`. Reactants use STOIC/COEF, products use STOIC1/COEF1, each entry a separate sentence separated by `\ \`; CONVEX carries the conversion in one sentence; FORCONTROL=limiting component (optional).
- **RYIELD** (`RYield反应器.bkp`, METCHEM_MOLE):`\ PARAM TEMP = 750. <22> <4> PRES = 1. <20> <3> SPEC-OPT = TP \ \ MOLE-YIELD CID = CH4 SSID = MIXED MOLE-YIELD = 5.4 <0> <0> / CID = H2O ... / CID = H2 ... \ \ PRODUCTS SID = S2`. **Multiple records are concatenated with `/` within the same sentence** (the first carries the MOLE-YIELD prefix); under METCHEM_MOLE (flow basis) the yield values are written directly as outlet molar flows (5.4/50.8/14.6/58.4 are exactly the target values); under MET write mass ratios and explicitly `BASIS = MASS` (0.04916/0.51931/0.36465/0.0668/0, yields summing to 1, equivalent).
- **REQUIL** (`REquil反应器.bkp`, METCBAR_MOLE):`\ PARAM NREAC = 1 TEMP = 232. <22> <4> PRES = 0.1013 <20> <20> SPEC-OPT = TP \ \ STOIC REACNO = 1 STOIC-CID = CH3OH COEF = -1. <0> <0> \ \ STOIC ... \ \ STOIC1 ... \ \ STOIC1 ... \ \ EXTENT-SPEC EXT-SPREACNO = 1`. **No SSID field**; each entry a separate sentence; EXTENT-SPEC closes it; equilibrium reactions may also use a temperature coefficient (`*` suffix).
- **RGIBBS** (`RGibbs反应器.bkp`, METCBAR_MOLE): only `\ PARAM TEMP = 850. <22> <4> PRES = 1. <20> <5>` — Gibbs minimization needs no STOIC.
- **RCSTR**: `\ PARAM VOL = 1. <27> <1> TEMP = 100. <22> <4> PRES = 1. <20> <3> NPHASE = 1 PHASE = L` + the in-block `REACTIONS RXN-ID = ( "R-1" )` attaching the reaction set; POWERLAW section `REAC-DATA R-D-REACNO = 1 PRE-EXP = 1.9E8 <0> <0> ACT-ENERGY = 59774. <39> <10>`; **STOIC uses STOIC-SUBS (not SSID)**, multiple components of the same REACNO concatenated with `/` (continuation records omit the prefix keeping only `REACNO = 1`), EXPONENT in the same record.
- **RPLUG**: `\ PARAM TYPE = "T-SPEC" LENGTH = 2. <17> <3> DIAM = 3.8 <17> <4> PRES = 1. <20> <3> OPT-TSPEC = "CONST-TEMP" CAT-PRESENT = YES BED-VOIDAGE = 0.5 <0> <0> CAT-RHO = 2000. <3> <1> REAC-TEMP = 100. <22> <4>`; LHHW five-part form: REAC-DATA (`PHASE = V R-D-RBASIS = "CAT-WT"`) → STOIC/STOIC1 (STOIC-SUBS concatenated) → DFORCE-EQ-1/2 (DF1-A/DF2-A driving-force terms) → ADSORP-EXP (ADS-EXPONENT triples) → ADSORP-EQTER (ADS-TERM 1/2/3 each A/B) → ADSORP-POW (ADS-PW-EXP + NEXP/NTERM) + `PARAM NTERM-ADS = 3`.

### 28.4 Unit-set pitfalls: METCHEM/METCBAR vs MET

> Per-set unit tables and the full `<type> <index>` code list: **[`unit_systems.md`](unit_systems.md)** §3 and §5.

- Native GUI reactor examples use the **METCHEM_MOLE** (RSTOIC/RYIELD) or **METCBAR_MOLE** (REQUIL/RGIBBS, pressure unit MPa: 0.1013=1 atm) label, and the temperature code `<22> <4>` means °C (232.=505.15K); whereas COM-built skeletons use **MET** (`<22> <3>` K, `<20> <3>` atm).
- **Values inserted by surgery must be converted to the target document's unit set and paired with the correct unit code**: inserting a sentence into a MET skeleton writes K + `<22> <3>`; copying a native sentence requires copying the unit group along with it (or converting).
- Activation energy `<39> <10>` = cal/mol; volume `<27> <1>` = m³ (cum); length/diameter `<17>` = m.  
  These codes are read from `rcunits.dat`; the global code table lives in `unit_systems.md` §5.

### 28.5 case10a v8 practical recipe (surgery→verify→fallback→run)

1. **Surgery**: starting from a clean skeleton (COM-built block sentences/ports/feeds/temperature-pressure all present), replace each of the three anchors once (`re.sub(pat, lambda m: fold(rep), txt, count=1)`, the lambda prevents backslash escaping): RS1 anchor `PRES = 1\. <20> <3>\s+\\\s*\\\s+CONVEX EXT-REACNO = 1`; RY1 anchor `SPEC-OPT = TP\s+\\\s*\\\s+PRODUCTS SID = S2`; RE1 anchor `SPEC-OPT = TP\s*\\\s*\?\s*BLOCK\s+RGIBBS\s+RG1` (at the block-sentence closure). Write to disk as GBK.
2. **Load-back verification**: InitFromFile → `n_blocks` must = block count → Reinit → read back the key COM tree values (RS1 `CONV\1`/`KEY_CID\1`, RE1 `COEF\1\<component>`/`COEF1\1\<component>`).
3. **COM fallback**: when the REQUIL surgery fails, use the dual-container ladder (28.6 old text, field-verified effective); RSTOIC/RYIELD have no fallback (black box) and can only be done by surgery.
4. **Run**: Engine.Run2() + IsRunning polling → `stream_res` reads `\Data\Streams\<S>\Output\MOLEFLOW\MIXED\<component>` to judge vs target → Export(1) bkp + Export(4) inp archive.
5. Block status code: `Output\BLKSTAT` (2=calculation complete; 0 with stream results also counts as passing); the DUTY node may read back null (does not affect stream results).

### 28.6 COM black-box boundary and judgment method (retained)

- **RSTOIC/RYIELD still not writable via pure COM**: RSTOIC's `COEF\1` is a leaf node (InsertRow silently has no effect); RYIELD's `MOLE_YIELD` new slot is a ghost element (Elements(i)=None) and SetLabel is lost after export — the same black box as the native GUI file. These two blocks must go through line-folding surgery.
- **REQUIL dual-container ladder is feasible via pure COM** (fallback route): the `COEF` container InsertRow+SetLabel("1") creates the row, then under `COEF\1` per component InsertRow+SetLabel+setval; COEF only accepts negative signs, products are written to `COEF1\1\<component>`.
- **.inp Export(4) judgment method**: the COM read-back is not trustworthy; the Export(4) text is what the engine really consumes. The judgment regex must span lines: `re.search(r"MASS-YIELD.*?(?=\n\s*\n|\Z)", txt, re.S)` then strip `&\n`; entry pairs use `\s+` (multiple spaces after stripping folds); both the FLOWSHEET section and the block-parameter section contain "BLOCK RY1", so the judgment anchor is `BLOCK RY1 RYIELD` (with the model name).
- Debugging discipline: when a probe script passes a tag to a common validation script, **the on-disk filename and the loaded filename must come from the same source** (probe42/43 once produced a false blocks=0 result from a mismatch between writing `probe43_%s.bkp` and loading `probe41_%s.bkp`).

### 28.7 Kinetic reactor from-scratch reproduction closed loop (2026-09 RCSTR/RPLUG both hit, upgraded version of the §20 base-plate method)

> Without depending on an official base-plate bkp, pure COM skeleton + bkp line-folding surgery to rebuild from scratch and compare against GUI natives: **RCSTR (ethyl acetate esterification POWERLAW) v8 four components delta=0.0, QNET=24761.0844 cal/s exactly matching the native**; **RPLUG (chloroform oxidation LHHW) v1 hit five components delta=0.0 in one pass**. Templates `examples/case10b_kinetic_rcstr.py` / `case10c_kinetic_rplug.py` (skeletons generated on demand by `_gen_case10_skel.py`; the repo does not commit the .bkp).

**Overall route**: COM skeleton (`INSET=MET` → `add_comps` → `GOPSETNAME` → streams/blocks/ports/feeds/block scalar parameters) → `Export(1)` skeleton bkp → text surgery (transplant the native reaction set + write the missing block parameters + attach the reaction set) → audit gate → single COM session (InitFromFile→Reinit→Run2) → `stream_res` compare against native baseline → Export(4)/(1) archive.

**Global unit-code table (valid across document unit groups, field-tested final version)**: `<22><3>`=K, `<22><4>`=°C, `<20><3>`=atm, `<17><3>`=m, `<17><4>`=cm, `<27><3>`=**LIT(liter)**, `<27><4>`=CUM, `<-89><3>`=kmol/hr, `<0><0>`=dimensionless, `<39><10>`=cal/mol, CAT-RHO `<3><1>`=kg/cum. bkp unit codes are globally valid; **MET/MET_MOLE default pressure=atm (not Pa), default volume=liter (not m³)**; output node values display per the document unit group (native 100°C and ours 373.15 K are the same physical state). **Full `rcunits.dat`-derived code list (incl. the negative flow/fraction codes `<-80>`, `<-89>`, `<-98>`, `<-99>`, `<-1>`…`<-5>`) in [`unit_systems.md`](unit_systems.md)** §5.

**Trap 1: same-named parameter-set replacement is not appended**: the COM skeleton carries its own same-named PROPERTIES parameter-set sentence (e.g. NRTL-1), and appending a same-named sentence causes a conflict. `extract_seg` (a loose sentence-header regex `\? PROPERTIES\s+PARAMETERS\s+BINARY\s+"T-DEPENDENT"\s+"NRTL-1"`, common to both documents — skeleton sentence headers are often folded) extracts the whole skeleton section → `replace(old, fold(native section)+" ", 1)`, **without adding a terminator** (the existing `\ ? ` after the replacement point exactly closes it).

**Trap 2: component-record ambiguity**: `add_comps("C4H8O2")` is parsed by the databank as **2-BUTENE-1,4-DIOL (a diol)**, whereas the native is ETHYL-ACETATE (`C4H8O2-3`) — molecular-formula ID ambiguity! Fix: replace the component sentence `ANAME/OUTNAME/DBNAME1/ANAME1` wholesale by surgery (**do not touch the CID**, to keep reaction-set CID references compatible). Before loading, always compare each component's DBNAME1 against the native bkp; RPLUG's CHCL3/H2O/HCL/O2/CO2 are all unambiguous and can be skipped.

**Trap 3: fold quote atomization**: greedy folding splits `"APV110 VLE-HOC"` into `"APV110\nVLE-HOC"` (unclosed trailing quote) → the reference cannot be parsed → parameter records get asterisks/disappear. The bkp string-continuation convention = **quotes paired on each line**. fold must tokenize: `re.findall(r'"[^"]*"|\S+', s)` then greedily fold. **Audit gate**: after transplanting, re-extract the section — weak audit = databank reference counts equal (e.g. 61 HOC+13 LLE); strong audit = **token-level comparison** (`core()` strips the trailing separator `\` then compares token by token, `tok=lambda s: re.findall(r'"[^"]*"|\S+', s)`), failing fast on inequality.

**Trap 4: volume/stoichiometric units**: under MET/MET_MOLE `setval(VOL, 1)` = **1 liter**! The native 1 m³=1000 liters → residence time differs by 1000× → conversion stuck in the kinetic climb region (44% vs the equilibrium limit 50.5%). Fix: bkp text `re.sub(r"VOL\s*=\s*1\. <27> <3>", ...)` → `VOL = 1000. <27> <3>` (the skeleton fold may wrap the value, so the regex must allow `\s*`).

**Five RPLUG-specific points**: ① the native LHHW sentence is the **last top-level sentence** (followed by the GRAPHICS_BACKUP graphics section) — extraction must be bounded by `GRAPHICS_BACKUP`; truncating at `\ ? ` would swallow the graphics section into the transplanted text; ② the hook inserts `\ \ REACTIONS RXN-ID = ( "R-1" )` **after `PRODUCTS SID = S2`** (RCSTR inserts it before between PHASE=L and PRODUCTS); ③ the COM tree does not expose the 5 nodes `OPT-TSPEC/REAC-TEMP/BED-VOIDAGE/CAT-PRESENT/CAT-RHO` (they do not appear even with TYPE="T-SPEC" set) → supplement them at the text level, anchor `DIAM = 0.038 <17> <3> PRES\s*=\s*1\. <20> <3>` (unique thanks to DIAM, so the feed sentence's PRES is not disturbed); ④ the UNIFAC system's native .inp has **zero PROP-DATA** — no need to transplant property parameters, only the reaction-set sentence + attachment; ⑤ streams with no user input (S2, heat stream M0-1) are not written to the COM-exported bkp, and are auto-generated per the FLOWSHEET sentence at load time, with no need to supplement.

**Three-level troubleshooting chain (when results deviate)**: ① Export(4) .inp section-by-section comparison (component rows/DATABANKS rows/REACTIONS section/block parameter rows); ② REACTIONS section sentence-by-sentence comparison to rule out the reaction set; ③ **probe dual-document full-output comparison** — after the native and the reproduction each Reinit+run, diff every stream/block Output node item by item (probe50: COND_VOL 1000 vs 1.0 delivered the hard blow on the volume root cause). Falsely-suspected root causes ruled out: NRTL-1 values (NPHASE=1 no flash + concentration-basis kinetics does not use activity coefficients, only affecting QNET via H^E), pressure units, PURE35/37 footers. **Sensitivity common sense: conversion is extremely sensitive to residence time (volume/geometry/units) and insensitive to activity coefficients — check geometry and units first when deviating, then properties.**

### 28.8 ⚠️ Safe SaveAs / Export after text surgery — never persist a document that loaded injected content (2026-10 field-verified, crystallizer dual-STOIC case)

When a block's stoichiometry/reaction carries a species that has **no COM node** (e.g. a Crystallizer's dual-STOIC *consumption* term, or any reaction set transplanted by line-folding surgery — §28.3 / §20.4), that species can only be written by editing the **saved .bkp text**. The persistence step around this is a silent data-corruption trap:

- ❌ **DO NOT `SaveAs` / `Export(1)` a document that has the text-injected content loaded in memory.** Because the injected species has no COM node, the serializer **silently fails to persist it** and **cascades to drop unrelated stream `Input` nodes** — most visibly the FEED stream's `Input\FLOW`/`TEMP`/`PRES` all become `None` on the next reopen. The file then opens with an empty FEED and "runs" to a zero-mass / `INPUT_INCOMPLETE` result, and the injected species text is also gone.
- ✅ **Safe pattern**: build everything via COM in a **fresh document whose in-memory tree contains NO injected species** → `SaveAs` the clean document (FEED/stream Input persist correctly across reopen) → **then** inject the missing species text **into the saved .bkp file text** (file-only surgery, post-SaveAs). The deliverable .bkp is produced by *writing the injected text onto the clean saved file*, never by re-opening that injected file and saving again.
- **Verified contrast**: a fresh-doc `SaveAs` keeps FEED intact across reopen; a doc-that-loaded-injected-text → `SaveAs` → reopen loses FEED. The only safe deliverable path is **fresh-doc SaveAs, then text-inject the file**.
- ⚠️ The older "reopen → rewrite feed → Run2" workaround (§20.4 step 3 / §28.5 step 1) only papers over the *reopen-loses-feeds* pitfall and **does not** protect against the *SaveAs-of-injected-doc* corruption; never combine it with a SaveAs of the injected document.
- If you must verify an injected file before shipping, open it and read FEED's `Input\FLOW`/`TEMP` back: if they are `None`, the file was produced by the poisoned path and must be regenerated from the safe pattern.
