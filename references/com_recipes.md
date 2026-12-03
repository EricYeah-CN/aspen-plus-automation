# Aspen Plus V11 Native COM Recipes (Verified on Real Machine)

> Source: originally verified on a 2026-08 **ethanol–water** distillation column project; **since v3.8.0 the shipped reference case is methanol–water** (`examples/v11_fast_radfrac_designspec.py`, 50 wt% feed / 10 000 kg/h → 99.5 wt% top, re-verified 2026-10). Aspen Plus V11.0 (COM type library `Apwn.Document.37.0`, GUI 37.0) + pywin32; the full chain from scratch → run → Design-Spec convergence verified on a real machine.  
> **This document is the single authoritative recipe**: all tree paths are node-by-node probe-verified; this skill provides no unverified wrapper packages (the legacy OOP wrapper was removed due to wrong paths). This document governs everything.
>
> **Core volume (v3.8.0).** This file is the **core manual** — the everyday chain you need *before* running a simulation: **§1–§19** (connect → unit set / property method → components → streams → blocks → RadFrac → feed → run → results → Design-Spec → save → help → speed-up → pumps/compr → multi-feed → run-failure diagnosis → Heater+Flash → crystallizer → units/enthalpy → multi-block troubleshooting), plus **§33** tear streams, **§34** deadlock watchdog, **§35** same-session tuning, **§38** convergence rescue and **§42** the performance model. Verified 100 % node-by-node on a real Aspen Plus V11.0 machine.
>
> **The other 16 sections moved to companion volumes** (v3.8.0) — read them only when a task needs them. Splitting them out is what keeps this file fast to read on every invocation. **Section numbers are unchanged**, so every existing "recipes §N" cross-reference still resolves; use the index below to find which file holds §N.
>
> **Language note (v3.2.0).** This document is English. The only CJK left is where it is **load-bearing**, i.e. it is part of a real on-disk path or of a string Aspen itself emits — translating it would break the recipe. Specifically: the reactor base-plate filenames in §28.3 (`Rstoic反应器.bkp`, `RYield反应器.bkp`, `REquil反应器.bkp`, `RGibbs反应器.bkp`) and the §28.5 reference `第10章/Rstoic反应器.bkp`, which live under `C:\Users\Eric Ye\Desktop\Aspen Plus课程提纲\第10章 反应器单元模拟\`. Read them as opaque filenames, not as prose.
>
> **Unit systems live in their own file since v3.2.0.** The scattered unit notes in §2, §18, §19.2, §21.2, §28.4, §28.7, §31.7/§31.8 and §32.5 are consolidated into **[`unit_systems.md`](unit_systems.md)** — the authority for "which unit does a value get written in" for COM nodes, `.bkp`/`.inp` unit codes (`<type> <index>`), base sets (SI/ENG/MET), named unit sets, negative flow/fraction codes and cross-set conversion. The sections below keep only the task-specific trap they belong to and link back to it.

## Section index

| § | section | file |
|---|---|---|
| §1 | Connection and Initialization | **this file** (`com_recipes.md`) |
| §2 | Global Settings | **this file** (`com_recipes.md`) |
| §3 | Adding Components | **this file** (`com_recipes.md`) |
| §4 | Creating Streams / Creating Blocks / Port Connections | **this file** (`com_recipes.md`) |
| §5 | RadFrac Input Nodes | **this file** (`com_recipes.md`) |
| §6 | Stream Conditions and Composition Input | **this file** (`com_recipes.md`) |
| §7 | Running and Waiting | **this file** (`com_recipes.md`) |
| §8 | Result Reading | **this file** (`com_recipes.md`) |
| §9 | Design-Spec | **this file** (`com_recipes.md`) |
| §10 | Saving and Exporting | **this file** (`com_recipes.md`) |
| §11 | Local Help Documentation | **this file** (`com_recipes.md`) |
| §12 | Speed-up Checklist | **this file** (`com_recipes.md`) |
| §13 | Pressure-changing Equipment Pump / Valve / Compr | **this file** (`com_recipes.md`) |
| §14 | Multiple Feeds + Mixer → Distillation Column | **this file** (`com_recipes.md`) |
| §15 | Quick Diagnosis Checklist for Run Failures | **this file** (`com_recipes.md`) |
| §16 | Heater + Flash Drum | **this file** (`com_recipes.md`) |
| §17 | Crystallizer + Solid Components + Salt Balance | **this file** (`com_recipes.md`) |
| §18 | Temperature Units and Enthalpy Reference Pitfalls | **this file** (`com_recipes.md`) |
| §19 | Troubleshooting Methodology for Multi-block Flowsheets | **this file** (`com_recipes.md`) |
| §33 | Tear Streams and Assignment | **this file** (`com_recipes.md`) |
| §34 | Deadlock Watchdog / Hard Timeout Protection | **this file** (`com_recipes.md`) |
| §35 | Same-session Parameter-tuning Iteration | **this file** (`com_recipes.md`) |
| §38 | Convergence Rescue: a Trending-but-Unconverged Loop | **this file** (`com_recipes.md`) |
| §42 | The Performance Model: invocation payload, verified waits, and what "slow" actually costs | **this file** (`com_recipes.md`) |
| §20 | Reactor Automation | `com_recipes_reactors.md` |
| §28 | Reactor bkp Line-folding Surgery | `com_recipes_reactors.md` |
| §21 | V11 COM General Diagnostics Toolbox and API Differences | `com_recipes_units.md` |
| §22 | Simple Separators and Stream-manipulation Blocks: Flash3 / Decanter / Sep / FSplit / Mult / Dupl | `com_recipes_units.md` |
| §23 | Fluid-transport Units: Pump turbine mode / Compr / MCompr multistage compressor / Valve | `com_recipes_units.md` |
| §24 | Heat-transfer Units: Heater + Utility + HeatX | `com_recipes_units.md` |
| §25 | Process Tools: Sensitivity / Calculator / Design-Spec Addendum | `com_recipes_units.md` |
| §26 | Column Design: DSTWU Shortcut → RadFrac Rigorous | `com_recipes_units.md` |
| §29 | HYSYS → Aspen Plus Flowsheet-reproduction Mapping | `com_recipes_flowsheets.md` |
| §30 | Recycle Flowsheet Refinement | `com_recipes_flowsheets.md` |
| §31 | Electrolyte Absorption Column Full Flowsheet from-scratch Reproduction: ELECNRTL + Henry + Chemistry + Stage Efficiency | `com_recipes_flowsheets.md` |
| §32 | Solids Modeling: conceptual "drying + screening" flowsheet | `com_recipes_flowsheets.md` |
| §36 | Binary Interaction Parameters: COM Cannot Write Them → bkp Text Surgery | `com_recipes_thermo.md` |
| §37 | Parameter Fitting: Data-Fit Regression | `com_recipes_thermo.md` |
| §39 | Column Internals Design & Hydraulic Analysis | `com_recipes_column.md` |
| §40 | Large-Flowsheet Multi-Loop Convergence Strategy | `com_recipes_convergence.md` |
| §41 | Complete Error / Warning Capture | `com_recipes_errors.md` |
| §43 | Material Balance — the closed-form mass balance methodology (optional, never a prerequisite; no energy; energy comes from Aspen) | `com_recipes_material_balance.md` |
| §44 | Electrolyte Wizard — reusable ELECNRTL electrolyte setup decision tree (v3.10.0) | `com_recipes_electrolyte.md` |

## 1. Connection and Initialization (must follow this order)

```python
import win32com.client, pythoncom

pythoncom.CoInitialize()
app = win32com.client.Dispatch("Apwn.Document")
app.InitNew()            # New: must be called explicitly! New() does not really initialize; afterwards Tree is unavailable
# app.InitFromFile(path) # open an existing .apw/.bkp
app.SuppressDialogs = 1  # Key: suppress dialogs, otherwise a GUI dialog on run error will hang the script
tree = app.Tree          # V11 exposes app.Tree directly (there is no app.Simulation property)
```

How to confirm the version: registry `Apwn.Document.37.0` ⇒ V11; or read `\Data\Setup\Run-Status\Output\VERNO`.

### 1.1 Multi-version adaptation (when several Aspen versions are installed)

The Aspen Plus COM ProgID has the form `Apwn.Document.<major>.<minor>`, where `<major>` is determined by the product's major version. **Complete mapping table** (widely verified by the community, V8.4–V12):

| Aspen version      | ProgID major.minor |
| ------------------ | ------------------ |
| V8.4 / V8.6 / V8.8 | `34.0`             |
| V9.0               | `35.0`             |
| V10.0              | `36.0`             |
| V11.0              | `37.0`             |
| V12.0              | `38.0`             |

**Behavioral difference between the two connection paths (key)**:

1. **`Dispatch("Apwn.Document")` (no version number)** → goes through Windows' *VersionIndependentProgID*, automatically resolving to the **currently default-registered version** (usually the one "last installed/last repaired"). Advantage: "changing machine/version needs no code change"; drawback: when several versions coexist on the machine, the one you connect to is not necessarily the one you want, and you **cannot select it explicitly**.
2. **`Dispatch("Apwn.Document.37.0")` (with major.minor)** → **explicit binding** to the specified version. When multiple versions coexist you must use this form to target a version (e.g. to drive only V11 use `.37.0`, to drive only V12 use `.38.0`).

**How to probe which Aspen versions are installed on this machine** (decides which ProgID to use):

```python
import winreg

def list_aspen_versions():
    """Enumerate all Apwn.Document.<major>.<minor> ProgIDs in the registry; return [(major.minor, full ProgID)]."""
    found = []
    for hive, path in ((winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Classes"),
                       (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Classes")):
        try:
            k = winreg.OpenKey(hive, path)
        except OSError:
            continue
        i = 0
        while True:
            try:
                name = winreg.EnumKey(k, i)
            except OSError:
                break
            if name.startswith("Apwn.Document."):
                found.append(name)
            i += 1
        winreg.CloseKey(k)
    return sorted(set(found))
```

**Recommended reusable connection helper** (auto-detect + fallback to a specified version; directly replaces the bare `Dispatch` in §1):

```python
import win32com.client
from win32com.client import Dispatch, DispatchEx

ASPN_VER_MAP = {34: "8.x", 35: "9.0", 36: "10.0", 37: "11.0", 38: "12.0"}

def connect_aspen(version=None, new_instance=True):
    """Connect to Aspen Plus.
    version: pass a major number int (e.g. 37=V11) or None (= use the default version, no explicit targeting).
    new_instance: True uses DispatchEx to force a new instance (recommended, avoids attaching to leftover processes).
    Returns the app object."""
    if version is None:
        progid = "Apwn.Document"
    else:
        progid = "Apwn.Document.%d.0" % version
    ctor = DispatchEx if new_instance else Dispatch
    return ctor(progid)
```

**A few field-tested conventions**:

- **The default no-version form already adapts to most single-version machines** — `Dispatch("Apwn.Document")` automatically falls to the default version, no code change is needed across versions; the `examples/` templates in this skill use this form.
- **A major.minor number is only needed when "multiple versions coexist on the machine and one must be locked"**. Unsure which version is installed → first run `list_aspen_versions()` to see the result, then choose the corresponding `connect_aspen(version=37)` and the like.
- **Do not hard-code `Apwn.Document.37.0` into general-purpose scripts** — on a V12 machine that would make `Dispatch` fail outright (that ProgID does not exist). Unless you are certain the target machine is V11.
- **VERNO is read-only, and unit sets/tree paths are basically stable across versions**: Aspen's object model and tree paths (`\Data\...`) are highly stable from V8.4 to V12; all recipes in this skill were verified on V11 and usually work directly on adjacent versions. But **each version's unit set/physical-property database details may differ slightly**; for the first run across major versions (e.g. V8→V12), verify node units with the §21 diagnostics toolbox rather than trusting blindly.
- **32/64-bit**: the COM server bitness must match the Python interpreter bitness (Aspen V11 and later are 64-bit; older V8.x is mostly 32-bit and needs a 32-bit Python to drive). If it won't connect, check the bitness first.

## 2. Global Settings (unit set / property method)

| Purpose                                      | Tree path                                          | Value         |
| -------------------------------------------- | -------------------------------------------------- | ------------- |
| Unit set (V11 MET node units verified below) | `\Data\Setup\Global\Input\INSET`                   | `"MET"`       |
| Global property method                       | `\Data\Properties\Specifications\Input\GOPSETNAME` | `"NRTL"` etc. |

> **Unit-set reference: [`unit_systems.md`](unit_systems.md)** — what each base set (`SI`/`ENG`/`MET`) and each named set (`METCBAR`/`METCHEM`/`SET1`/`SET2`/`REPORT` …) actually means, the `<type> <index>` unit codes, and which unit a COM node reads/writes in. Read it before writing any dimensional value or converting between documents with different unit sets.


### 2.1 Automatic property-method selection (v2.1 decision tree, when the user does not specify)

**When the user gives no property method, analyze and determine it automatically with the decision tree below; do not default to NRTL and do not keep asking the user.** (v2.1 upgraded per the course PPTs "Chapter 2: Component Input and Property Method Introduction": two-stage tree + industry quick-reference table + EOS/γ criterion + family-naming conventions.)

**Four information-source paths (find the answer in order)**: ① the same system in the literature → ② industry recommendations for similar systems (quick-reference table) → ③ experience/Aspen Method Assistant ("Specify component type / process type") → ④ AI search corroboration.

**Two-stage decision tree (stop as soon as you hit)** — stage one characterizes the system: electrolyte? polymer? polar? all real vs containing pseudocomponents; stage two refines the branch:

1. **Any ions present (inorganic OR organic) → ELECNRTL first** (v3.10.0 rule reinforcement, mandatory default): the moment the component list contains ionic species — inorganic ions (Na⁺/Cl⁻/SO₄²⁻/H⁺/OH⁻/metal ions …) **or organic ions** (carboxylates/amine salts/quaternary ammonium/sulfonates/ionic-liquid ions …) — **ELECNRTL is the preferred method**, not NRTL/UNIQUAC/UNIFAC; then refine by sub-scenario: **amine-based carbon capture and similar with gaseous acid components → ENRTL-RK** (the whole Carbon Capture series in the official example library); **hydrofluoric acid/containing HF** → **ENRTL-HF** (HF hexamer) or **ENRTL-HG**; high-temperature brine → **PITZER / B-PITZER / PITZ-HG**.
2. **Polymer/oligomer/polymerization** → **POLYNRTL** (high-density/supercritical region **POLYSL**, Flory-Huggins **POLYFH**).
3. **Non-polar** (hydrocarbons + permanent gases N₂/O₂/CH₄/C₂/C₃/H₂/CO₂/CO), split by component type:
   - **All real components** → **PENG-ROB / RK-SOAVE / PR-BM / RKS-BM / LK-PLOCK** (>10 bar, low temperature, near-critical must use EOS; asymmetric systems containing H₂/CO use PR).
   - **Containing pseudocomponents** (crude oil/fractions/atmospheric-vacuum) → **>1 atm** → **CHAOSEA / GRAYSON / BK10**; **vacuum** → **BK10 / IDEAL** (reservoir +K-10).
4. **Polar non-electrolytes** (alcohol/water/ketone/ester/carboxylic acid/phenol/aromatics, strong hydrogen bonding), split at **10 bar**:
   - **p<10 bar**: **with binary interaction parameters** (VLE-IG/LLE-ASPEN database or regressable) → for VLE/azeotrope/esterification/phenol use the **WILSON/NRTL/UNIQUAC** family; for **liquid-liquid phase splitting** use the **NRTL/UNIQUAC** family; **carboxylic acid/acetic acid plants** → **WILS-HOC/NRTL-HOC/UNIQ-HOC** (Hayden-O'Connell vapor-phase association); **fluorine-containing compounds → WILS-HF**. **Missing parameters** → group contribution: **UNIFAC/UNIF-DMD (Dortmund)/UNIF-LBY (Lyngby)**; **liquid-liquid phase splitting → UNIF-LL**.
   - **p>10 bar** (EOS + mixing rules): **with parameters (correlation) → SR-POLAR/PRWS/RKSWS/PRMHV2/RKSMHV2** (methanol/NMP gas dehydration, RECTISOL/PURISOL acid gas); **missing parameters (prediction) → PSRK/RKSMHV2**.
5. **Near-ideal/teaching/simple vapor-liquid equilibrium** → **IDEAL** or **RK-SOAVE**.
6. **Solids/inorganics/metallurgical thermochemistry** → **SOLIDS** or **FACT**.
7. **Associating fluids (water-hydrocarbon, water-acid) at medium-high pressure** → **CPA**.
8. **Predictive / general coverage (missing binary parameters, don't want to consult a database, novel system or no UNIFAC/experimental data)** → **COSMOSAC (COSMO-SAC)**: a **predictive** activity-coefficient method based on Aspen's built-in sigma-profile database (Mullins 2006, 1400+ compounds), **requiring no binary interaction parameters**, covering almost all non-electrolyte/non-polymer systems (including azeotropes/liquid-liquid splitting, strong hydrogen bonding, pharmaceutical/solvent/ionic-liquid precursors, etc.). The option code defaults to **1=Lin\&Sandler 2002**, with **2=COSMO-RS(Klamt 1995)** / **3=Lin 2002 correction** available. **Not applicable to electrolyte/polymer/ionic systems**, and profiles are fixed at ≤51 elements (do not use SGPRF6/7 or ionic profiles). When even group-contribution methods such as UNIFAC/UNIF-DMD have no parameters, COSMOSAC is the fallback prediction method of choice. For COM setup and enabling see **§2.2**; for a field example see **`examples/case12_cosmosac.py`** (ethanol–water, column top automatically approaches the azeotrope ~89.3 mol%/95.5 wt% ethanol; predicts the near-azeotrope accurately with zero binary parameters).

**The most critical EOS vs γ criterion**: liquid-phase fugacity uses a **fugacity coefficient** (EOS method) or an **activity coefficient** (γ method). EOS: no reference state needed, pVT enters phase equilibrium directly, corresponding-states principle, **usable in the critical region**, in principle **more common for medium-high-pressure VLE** at all pressures, but hard to apply to polar/large-molecule/electrolyte systems; γ method: complete set of coefficient equations, applicable to polar/polymer/electrolyte systems, **medium-low-pressure (<10 atm) VLE**, very hard above medium pressure, inconvenient for supercritical components — **difficultly soluble gases such as H₂/N₂/CH₄ must be declared as Henry components in the γ method** (Henry Ids, together with the BINARY/HENRY-AP database).

**Industry quick-reference table (User Guide Chapter 7)**:

| Sector          | Application                                                                                   | Recommended methods                          |
| --------------- | --------------------------------------------------------------------------------------------- | -------------------------------------------- |
| Gas processing  | Hydrocarbon separation/demethanizer/C3 splitter; cryogenic/air separation                     | PR-BM, RKS-BM, PENG-ROB, RK-SOAVE            |
| Gas processing  | Methanol-type gas dehydration; acid-gas absorption (RECTISOL/PURISOL)                         | PRWS, RKSWS, PRMHV2, RKSMHV2, PSRK, SR-POLAR |
| Gas processing  | Acid-gas absorption (water/ammonia/ammonium/caustic/hot carbonate)                            | ELECNRTL                                     |
| Chemicals       | Azeotropic separation/alcohol separation; phenol plants; liquid-phase reaction/esterification | WILSON, NRTL, UNIQUAC and variants           |
| Chemicals       | Carboxylic acid/acetic acid plants                                                            | WILS-HOC, NRTL-HOC, UNIQ-HOC                 |
| Chemicals       | Ammonia plants                                                                                | PENG-ROB, RK-SOAVE                           |
| Chemicals       | Fluorine-containing compounds; inorganics (caustic soda/mineral acid); hydrofluoric acid      | WILS-HF; ELECNRTL; ENRTL-HF                  |
| Synthesis fuels | Syngas/coal gasification                                                                      | PR-BM, RKS-BM                                |
| Synthesis fuels | Coal liquefaction                                                                             | PR-BM, RKS-BM, BWR-LS                        |
| Environment     | Solvent recovery/hydrocarbon stripping                                                        | WILSON, NRTL, UNIQUAC and variants           |
| Environment     | Acid-gas stripping (methanol/NMP)                                                             | PRWS, RKSWS, PRMHV2, RKSMHV2, PSRK, SR-POLAR |
| Environment     | Acid-gas stripping (water/ammonia/ammonium/AMISOL/caustic/calcium oxide/hot carbonate)        | ELECNRTL                                     |

**Method family naming conventions (read the name to know its applicability)**: activity-coefficient method name = liquid-phase γ model + vapor-phase φ suffix — `-HOC`=Hayden-O'Connell (vapor-phase association, carboxylic acid/acetic acid), `-NTH`=Nothnagel, `-RK`=Redlich-Kwong, `-2`=dataset 2; UNIF family: UNIFAC / **UNIF-DMD**=Dortmund / **UNIF-LBY**=Lyngby / **UNIF-LL**=liquid-liquid; EOS lineage: **PENG-ROB → PR-BM** (BM α function) **→ PRWS** (Wong-Sandler mixing) **→ PRMHV2** (Huron-Vidal correction); **RK-SOAVE → RKS-BM → RKSWS → RKSMHV2 → PSRK** (predictive) **→ RK-ASPEN**; special: **BWR-LS** (low-temperature/liquefied gas), **LK-PLOCK** (heavy hydrocarbons/low temperature), **SR-POLAR** (high-pressure polar).

**Cross-validation basis**: **any ions in the system (inorganic or organic) → ELECNRTL first**; hydrogen-bonding components (—OH/—COOH/—NH₂/water) → non-ideal γ method; non-hydrogen-bonding hydrocarbons/permanent gases → cubic/IDEAL; high-pressure low-temperature → cubic (PR/SRK/CPA); azeotropes/liquid-liquid splitting → non-ideal, IDEAL forbidden; rare components missing parameters → UNIFAC/PSRK fallback. Binary parameter databases: VLE-IG/VLE-RK (vapor-liquid), LLE-ASPEN/LLE-LIT (liquid-liquid), BINARY/HENRY-AP (Henry); with parameters → correlation models preferred. Four component-input methods: molecular formula (H2O)/common name (WATER)/CAS (7732-18-5)/other parameters. Example-library statistics (`examples_catalog.md`): ELECNRTL 27, SRK 25, IDEAL 24, NRTL 16, POLYNRTL 15.

**Fallback**: if components are also not given and the system cannot be judged → first ask for the two minimal pieces of information "component list + temperature/pressure range" before deciding; as long as components are given you should be able to decide directly.

⚠️ **Under the V11 MET unit set the Value units of each node are not uniform (all verified on real machine, 2026-08 flash project)**:

| Node                                                    | Verified unit                         | Example                                                                   |
| ------------------------------------------------------- | ------------------------------------- | ------------------------------------------------------------------------- |
| Stream/block `Input\TEMP` (and `TEMP\MIXED`)            | **K (kelvin)**                        | 25°C→298.15, 40°C→313.15, 80°C→353.15                                     |
| Flash2 / Heater `Input\PRES`                            | **atm**                               | 0.5 atm→0.5; 1 atm→1.01325                                                |
| Block `Output\QNET` / `QCALC`, stream `Output\HMX_FLOW` | **cal/s**                             | ×4.1868 → W (×3600/4.1868 → kcal/h)                                       |
| Stream `Output\HMX_MASS`                                | **cal/g**                             | ×4.1868 → kJ/kg                                                           |
| Stream `Output\TEMP_OUT\MIXED`, block `Output\B_TEMP`   | **K**                                 | 353.15 K = 80°C                                                           |
| Flash2 `Output\B_PRES`                                  | **atm**                               | 0.7241 = 0.7241 atm                                                       |
| RadFrac `Input\PRES1` etc.                              | bar-based (legacy project convention) | 1.01325 bar ≈ 1 atm, values coincidentally equal in atmospheric scenarios |

> **Lesson (the biggest pitfall this time)**: the TEMP input node is **K, not °C**! The distillation case once "ran" with a °C value (25) — because the distillation result is insensitive to feed temperature, the problem was not exposed; but **flashing/phase-change-sensitive scenarios will blow up** (80 taken as 80 K = −193°C, below the bubble point VAPOR=0 forever, and DS cannot converge). Whenever a flowsheet contains a phase change (flash/condensation/vaporization), first confirm TEMP is written in K. **⚠️ v3.8.0: this exact bug had survived inside the skill's OWN reference case** — `examples/v11_fast_radfrac_designspec.py` wrote `T = 25.0` into a `MET` (K/atm/kmol/h) document, i.e. **25 K = −248.2 °C**, from the day it was written until the case was re-based on methanol–water. A distillation hides it, which is precisely why a *rule* is not enough: **check the document's unit set (`references/unit_systems.md`) at every dimensional write**, do not rely on the result looking sane.

### 2.2 COSMO-SAC (COSMOSAC) predictive method (v2.6.0 verified working)

**COSMO-SAC is a predictive activity-coefficient method**: it relies on no binary interaction parameters; each component computes its liquid-phase activity coefficient directly from its **COSMO (sigma) profile** (volume `CSACVL` + 5-segment sigma profile `SGPRF1`–`SGPRF5`, 51 elements in total). Aspen has a built-in **Mullins 2006 sigma-profile database (1400+ compounds)**; when a component is added the profile is **loaded automatically by component ID**, with no manual writing and not saved in the `.bkp` (the profile comes from the global pure-component library).

**COM enabling (the only difference from NRTL/UNIFAC is the method name)**:

```python
tree.FindNode(r"\Data\Properties\Specifications\Input\GOPSETNAME").Value = "COSMOSAC"
# Components are added as usual (§3's TYPE table InsertRow/SetLabel), profiles load automatically; the rest of building/running/reading results is identical
```

**Field-tested key points (2026-09-25, ethanol–water system `examples/case12_cosmosac.py` all passed)**:

- **Components need no extra input**: library components such as `ETHANOL`/`WATER` have their profiles available automatically after adding; only if a component is **not in the built-in library** (rare/custom) must you manually fill `CSACVL` + `SGPRF1`–`SGPRF5` (≤51 elements) under the component `COSMO` input, otherwise the run reports "missing COSMO data".
- **option code (model selection, optional)**: default **1=Lin\&Sandler 2002** (recommended); **2=COSMO-RS(Klamt 1995)**; **3=Lin 2002 corrected exchange energy**. The default is fine, no explicit setting needed; to switch, change it at the property method Option Codes.
- **Applicability**: any non-electrolyte, non-polymer, non-ionic mixture (including azeotropes/liquid-liquid splitting, strong hydrogen bonding, pharmaceutical/solvent/ionic-liquid precursors) — this is the **fallback prediction method of choice when group-contribution methods such as UNIFAC/UNIF-DMD also have no parameters**.
- **Not applicable**: electrolytes (use the ELECNRTL/ENRTL family), polymers (POLYNRTL), ionic systems; profiles are fixed at ≤51 elements, **do not use SGPRF6/7 or ionic profiles** (the model does not recognize them).
- **Validation flag**: after `GOPSETNAME="COSMOSAC"`, run a Flash2/RadFrac; `BLKSTAT=0` (or =1, warning only) means all profiles are loaded and the method is usable; if a component lacks a profile the run errors out directly.

**Predictive-power example (case12 field test)**: ethanol–water is a minimum-boiling azeotrope; under COSMOSAC with **zero binary parameters**, the RadFrac top automatically approaches the azeotrope **0.8929 mol ethanol (≈95.5 wt%)** — an error <0.1 mol% versus the literature value **0.894 mol / 95.6 wt% @1 atm**. This is exactly the selling point of a "predictive" method: it computes the azeotrope accurately without regressing experimental data.

## 3. Adding Components (2-D table + InsertRow/SetLabel, the only field-verified working form)

### 3.1 Principle and form

The component table is at `\Data\Components\Specifications\Input\TYPE` and is a **2-D table**:

- Calling `.Add()` on the column nodes (CASN / OUTNAME / ANAME / DBNAME / TYPE etc.) all report **"Aspen.Navigation this function is not yet in effect"** — this route does not work;
- The correct approach is to `Elements.InsertRow(0, 0)` on the whole TYPE table + `Elements.SetLabel(0, 0, False, cid)` to write:

```python
tbl = tree.FindNode(r"\Data\Components\Specifications\Input\TYPE").Elements
for cid in ("ETHANOL", "WATER"):
    tbl.InsertRow(0, 0)                    # insert a row before row 0
    time.sleep(0.3)                        # field-verified: a small sleep between the two steps improves stability
    tbl.SetLabel(0, 0, False, cid)         # (row, col, overwrite=False, component ID)
    time.sleep(0.3)
```

### 3.2 Key points and pitfalls

- **Use the Aspen database name directly as the component ID** (ETHANOL, WATER, METHANOL, BENZENE...); after writing, the engine automatically matches database properties; an illegal ID only reports "component not found" at run time, not at the adding stage.
- **Do not InsertRow the same ID repeatedly** — there is no deduplication and duplicate rows will be produced.
- The third parameter of `SetLabel(row, col, overwrite, label)` is overwrite; pass `False`.
- The adding order is not required, but **it is recommended to place it after GOPSETNAME** (the verified order this time: INSET → GOPSETNAME → components → streams/blocks).
- **COSMO-SAC (COSMOSAC) users note**: after choosing `GOPSETNAME="COSMOSAC"`, **just add components as usual** — Aspen **automatically loads the COSMO profile** (`CSACVL` + `SGPRF1`–`SGPRF5`) by component ID from the built-in sigma-profile library (1400+ compounds), with no manual filling and not saved in the `.bkp`; only components outside the library need a manually supplemented profile, otherwise the run reports missing COSMO data (see §2.2 for details).
- **Validation of the result**: read back the Elements of `\Data\Components\Specifications\Input\TYPE` and you should see the new component rows; or export the bkp and grep the component ID.

### 3.3 CAS-number input (the unambiguous fallback when name / abbreviation fails to resolve)

When a component's **trivial name** or **structural abbreviation** does **not** resolve to the intended databank entry, the **CAS registry number** is the most robust identifier. Field case: `C4H8O-1` resolves to `N-BUTYRALDEHYDE` (not tetrahydrofuran) in the V11 databank — passing the THF **CAS `109-99-9`** instead resolves unambiguously to `TETRAHYDROFURAN`, immune to per-version databank naming.

**Usage is identical to §3.1** — pass the CAS string as the `cid` to `SetLabel`; Aspen matches it against the databank and writes `CID = "<CAS>"` with the resolved `DBNAME1`:

```python
# THF via CAS: the alias C4H8O-4 / databank id TETRAHYDROFURAN would also work,
# but CAS is unambiguous and needs no databank naming guess:
COMPONENTS = ("67-56-1", "109-99-9")   # methanol, tetrahydrofuran
tbl = tree.FindNode(r"\Data\Components\Specifications\Input\TYPE").Elements
for cid in COMPONENTS:
    tbl.InsertRow(0, 0)                 # same two-step as §3.1
    time.sleep(0.3)
    tbl.SetLabel(0, 0, False, cid)
    time.sleep(0.3)
```

Field-verified on V11.0 (live run, 2026-10-17):

| input string | len | result | resolved `DBNAME1` |
|---|---|---|---|
| `67-56-1` | 7 | ACCEPTED | METHANOL |
| `109-99-9` | 8 | ACCEPTED | TETRAHYDROFURAN |
| `7732-18-5` | 9 | **REJECTED** | §42.6 8-char limit |
| `7782-44-7` | 9 | **REJECTED** | §42.6 8-char limit |

**Critical caveat — the 8-character `TYPE`-label limit (§42.6) applies to CAS strings too.** A 9-character CAS number is rejected at `SetLabel` with `值超出范围 - 必须小于 9 个字符`. Examples that **fail**: water `7732-18-5`, oxygen `7782-44-7`. For those, fall back to the ≤8-char **databank name / alias** (`WATER`, `OXYGEN`) instead of CAS. Many CAS numbers are ≤8 chars and work directly (`109-99-9`, `67-56-1`, `64-17-5` ethanol, `74-82-8` methane).

**Identity note:** after adding via CAS, the component's document ID **becomes the CAS string** (`CID = "109-99-9"`), so **all downstream flow inputs and result reads must key on the CAS string**, not the databank name — i.e. `FLOW\MIXED\109-99-9`, `MOLEFRAC\MIXED\109-99-9`. The existing `add_comps` / `table_fill` helpers accept CAS strings as-is; just keep the key consistent everywhere.

**When to prefer CAS over name / abbreviation:**
- the compound has a confusing or ambiguous abbreviation (structural formulas like `C4H8O-1` collide between isomers);
- a trivial name is not in the active databank or resolves to the wrong entry;
- you want a single code path immune to databank naming differences across Aspen versions.

### 3.4 The 9-character-CAS case: COM cannot replicate GUI "Find" — use the resolved short ID

**GUI observation vs automation reality.** In the interactive GUI, the component **Find** dialog accepts a CAS of any length (no field limit) because it *searches the databank index* and inserts the resolved **short databank ID** (e.g. `WATER`, `OXYGEN`), not the CAS string itself. The 8-character limit (§42.6) applies **only to the `TYPE`-table label** — the document's component-name field — never to the search box.

**The automation interface does NOT expose that search.** Field-probed on V11.0 (2026-10-17): `app.Databanks`, `app.Application.Databanks`, `app.FindComponent`, `app.Components`, `app.Database` are all **absent** from the `Apwn.Document` object model — the GUI Find runs against an internal databank object that the automation server does not surface. So there is **no COM call that takes a 9-char CAS and returns its short ID**; the long-CAS string is rejected by `SetLabel` *before* any resolution.

**Workaround for a 9-char CAS (water `7732-18-5`, oxygen `7782-44-7`, …): resolve it to its short ID outside the build, then `SetLabel` that ID.**
- **Manual, one-time**: run GUI Find on the CAS once → read back the inserted ID (`WATER` / `OXYGEN`) → hard-code that ID in the script. This is exactly what GUI Find would have written.
- **Skill-side lookup table**: keep a `CAS → databank-ID` map in the script for the few common ≥9-char-CAS compounds the task actually needs (start with `7732-18-5→WATER`, `7782-44-7→OXYGEN`); extend as encountered.
- After resolving, the downstream key is the **short ID**, not the CAS (same identity rule as §3.3: flow/results read `FLOW\MIXED\WATER`, etc.).

Net: the 8-char limit is inherent to the automation path and cannot be bypassed by "calling Find" — only by substituting the resolved short identifier.

### 3.5 When BOTH the English name AND the CAS exceed 8 chars — locate by writing `DBNAME1` directly

**The decisive insight (V11.0 field-tested 2026-10-17).** The 8-character limit (§42.6) applies **only to the Component ID (CID)** — the short label you use to *reference* the component in the flowsheet. It does **not** apply to the substance's identity. The real substance key is the databank name stored at:

```
\Data\Components\Specifications\Input\DBNAME1\<CID>
```

and **`DBNAME1` has no length limit.** Writing a long databank name there makes Aspen resolve the whole component automatically — it back-fills `CASN`, `ANAME` (formula), `DBNAME`, etc. from the databank.

**Proof:** a row was added with a short CID `"W1"`, then `DBNAME1\W1` was set to the 15-character string `"TETRAHYDROFURAN"` (far over the 8-char CID limit). Aspen accepted it and auto-resolved:

```
DBNAME1\W1 = 'TETRAHYDROFURAN'   (15 chars — accepted, no error)
CASN\W1    = '109-99-9'          (Aspen back-filled the CAS)
ANAME1\W1  = 'C4H8O-4'           (Aspen back-filled the formula)
```

Contrast: the same `109-99-9` written as a *CID* via `SetLabel` is fine (8 chars), but a 9-char CAS like `7732-18-5` is rejected by `SetLabel` — because there it is being used as the CID, not as `DBNAME1`.

**Method (this is how the skill handles a long-name + long-CAS substance):**

1. Give the component a **short CID** (≤8) — a pure handle, e.g. `C1`, `C2`, or an abbreviation. This is what you reference downstream (`FLOW\MIXED\C1`, results keys, …).
2. **Write the substance's exact databank name to `DBNAME1\<CID>`** (length-unlimited). Aspen resolves identity + properties from it.

```python
def add_comp_by_dbname(tree, cid, dbname):
    """Add a component with a short handle `cid` (<=8) identified by its
    exact Aspen databank name `dbname` (any length). Aspen resolves the
    rest (CAS, formula, properties)."""
    tbl = tree.FindNode(r"\Data\Components\Specifications\Input\TYPE").Elements
    ca.table_row(tbl, cid)                                   # short handle only
    tree.FindNode(r"\Data\Components\Specifications\Input\DBNAME1\%s" % cid).Value = dbname
    # (do NOT also write the 9-char CAS/long name as the CID — that is what §3.4 covers)
```

**How to obtain the exact `dbname` string when the English name is long and the CAS is also >8 chars** (you cannot use either as the CID, and §3.4's "short-ID" trick needs the short ID first):

- **One-time GUI Find (no length limit in the search box):** open the component Find dialog, search by the long English name (or the long CAS) → Aspen shows the matched component with its **databank name** (e.g. `TETRAHYDROFURAN`) → copy that exact string → use it as `DBNAME1`. The search box itself is unlimited; only the eventual CID field is capped, and we bypass that by using a short handle.
- **Many long English names *are* the canonical databank name** — so you can try writing the long English name directly as `DBNAME1` first; if Aspen leaves `CASN`/`ANAME` empty (unresolved), fall back to the GUI-Find step to get the exact spelling/case.
- **Fully user-defined substance:** if the compound is genuinely absent from every databank, create it as a `USER` component with the short CID and supply its properties manually (beyond the scope of this section).

**Validation:** after writing `DBNAME1`, read back `CASN\<CID>` and `ANAME1\<CID>` — both non-empty ⇒ the substance was located and resolved in the databank; downstream property methods (NRTL binary params, Run2) will then be available.

## 4. Creating Streams / Creating Blocks / Port Connections

### 4.1 Creating a stream: single string "name!type"

```python
tree.FindNode(r"\Data\Streams").Elements.Add("FEED!MATERIAL")   # feed
tree.FindNode(r"\Data\Streams").Elements.Add("D!MATERIAL")      # top product
tree.FindNode(r"\Data\Streams").Elements.Add("B!MATERIAL")      # bottom product
```

- The format must be a **single string `"name!type"`**; the type is `MATERIAL` (material stream).
- **Success validation**: `tree.FindNode(r"\Data\Streams\FEED\Input\TEMP\MIXED")` returns non-None (the Input subtree exists only after the stream is created).
- The stream name must not contain special characters such as `!` (conflicts with the creation syntax).
- **Creating a stream ≠ taking part in the calculation**: it must be connected to a block's port, otherwise the run reports incomplete input.

### 4.2 Creating a block: single string "name!model name"

```python
tree.FindNode(r"\Data\Blocks").Elements.Add("B1!RadFrac")
```

- Likewise a **single string**; the two-argument `Add("B1", "RadFrac")` reports **"Invalid Block/Model/Library Specification"**.
- Use Aspen's standard model name; `RadFrac` is field-verified valid. Common model names for reference: `RadFrac` (rigorous distillation), `DSTWU` (shortcut distillation), `Flash2` (vapor-liquid flash), `Heater` / `HeatX` (heating/heat exchange), `Mixer` / `FSplit` (mixing/splitting), `RStoic` / `RGibbs` / `RCSTR` / `RPlug` (reactors), etc.
- **Success validation**: `tree.FindNode(r"\Data\Blocks\B1\Input")` returns non-None.
- ⚠️ Exception: **objects under Flowsheeting Options (Design-Spec etc.) are exactly the opposite — they must use the two-argument `Add("DS-1", "Design-Spec")`** (a single string reports "invalid character '!' in ID"). The Add rules for blocks/streams and for Flowsheeting Options objects differ; do not confuse them.

### 4.3 Port connection: Elements.Add(stream name) under the Ports node

```python
tree.FindNode(r"\Data\Blocks\B1\Ports\F(IN)").Elements.Add("FEED")   # feed port
tree.FindNode(r"\Data\Blocks\B1\Ports\LD(OUT)").Elements.Add("D")    # total-condenser liquid distillate
tree.FindNode(r"\Data\Blocks\B1\Ports\B(OUT)").Elements.Add("B")     # bottom
```

- The argument is a **plain stream name** (without `!MATERIAL`).
- RadFrac field-verified port names: `F(IN)` feed (can connect several streams), `LD(OUT)` liquid distillate (total condenser), `V(OUT)` vapor distillate, `B(OUT)` bottom.
- **Other block types have different port names**; do not guess — read them directly with the enumeration function below:

```python
def dump_children(tree, base):
    """Enumerate the child node names of any node (a general tool for probing ports/input parameters)"""
    n = tree.FindNode(base)
    if n is None:
        return []
    names = []
    els = n.Elements
    for i in range(els.Count):
        names.append(els(i).Name)
    return names

print(dump_children(tree, r"\Data\Blocks\B1\Ports"))   # -> ['F(IN)', 'LD(OUT)', 'V(OUT)', 'B(OUT)']
print(dump_children(tree, r"\Data\Blocks\M1\Ports"))   # -> ['F(IN)','HS(IN)','WS(IN)','P(OUT)','HS(OUT)','WS(OUT)','WD(OUT)']
```

- A missing port connection is a common cause of "incomplete input" run errors; the Ports child node exists right after a block is created, so you can connect directly.

### 4.4 Mixer (field-verified pitfall, must-read)

```python
tree.FindNode(r"\Data\Blocks").Elements.Add("M1!Mixer")
# ports: feed F(IN) may carry several streams (just Add them separately), output P(OUT)
tree.FindNode(r"\Data\Blocks\M1\Ports\F(IN)").Elements.Add("S1")
tree.FindNode(r"\Data\Blocks\M1\Ports\F(IN)").Elements.Add("S2")
tree.FindNode(r"\Data\Blocks\M1\Ports\P(OUT)").Elements.Add("MIX")
```

- **Fatal pitfall: after COM creation the Mixer's `Input\PRES` (outlet pressure) defaults to 0.0 and must be set explicitly** (e.g. 1.01325). Otherwise the input check fails silently: `Run2()` returns instantly, `Engine.IsRunning` turns False immediately, all stream Output subtrees are not generated (reads are all None/NO NODE), and the BLK section in the bkp looks normal (connections/streams are all there). It took half a day to find; always set PRES first.
- Experience for diagnosing "engine returns instantly": if after `Engine.Run2()` elapsed≈0 and the D/B streams do not even have an `Output\MASSFRAC` node, then the input-check stage failed (it is not non-convergence — when non-converged BLKSTAT at least has a value).
- An intermediate stream (M1's outlet MIX) needs no definition; it is computed by the upstream block; its STREAM definition section also does not appear in the bkp, which is normal.

## 5. RadFrac Input Nodes (verified paths)

| Node                     | Meaning                                                              | Example value |
| ------------------------ | -------------------------------------------------------------------- | ------------- |
| `Input\NSTAGE`           | Number of theoretical stages (including condenser/reboiler)          | 20            |
| `Input\CONDENSER`        | Condenser type (**string**)                                          | `"TOTAL"`     |
| `Input\FEED_STAGE\FEED`  | Feed stage (table indexed by stream name)                            | 12            |
| `Input\PRES1`            | Top pressure bar                                                     | 1.01325       |
| `Input\BASIS_D`          | Distillate specification value kmol/hr                               | 226.47        |
| `Input\BASIS_RR`         | Reflux ratio (molar)                                                 | 1.0           |
| `Input\FLASH_MAXIT`      | Maximum flash iterations (crash prevention, 200 recommended)         | 200           |
| `Input\FEED_CONVEN\FEED` | Feed convention (indexed by stream name, prevents recompute crashes) | `"ON-STAGE"`  |

## 6. Stream Conditions and Composition Input (TEMP + PRES + one FLOW per component, the three essentials)

### 6.1 Form (field-verified: component molar flow-rate input method)

```python
tree.FindNode(r"\Data\Streams\FEED\Input\TEMP\MIXED").Value = 298.15      # K! (25°C; under V11 MET the TEMP input unit is field-verified to be K, not °C)
tree.FindNode(r"\Data\Streams\FEED\Input\PRES\MIXED").Value = 1.01325     # atm (atmospheric)
tree.FindNode(r"\Data\Streams\FEED\Input\FLOW\MIXED\METHANOL").Value = 156.046   # kmol/hr (= 5000.0 kg/h)
tree.FindNode(r"\Data\Streams\FEED\Input\FLOW\MIXED\WATER").Value = 277.543      # kmol/hr (= 5000.0 kg/h)
# ^ this is exactly the v3.8.0 reference-case feed: methanol/water = 50/50 wt%, 10 000 kg/h total
```

### 6.2 Key points

- **All three essentials must be present for the input to be complete**: `TEMP\MIXED` (**K**), `PRES\MIXED` (atm), and one `FLOW\MIXED\<component ID>` (kmol/hr) node per component; missing any one makes the run report incomplete input.
- `MIXED` is the substream name (a conventional non-solid flowsheet has only the MIXED substream); do not omit it.
- The input method is **per-component flow rate** (component method), the most stable in field tests. The GUI also has other bases such as total flow + fractions, but the corresponding tree nodes are not field-verified and their paths are not guaranteed.
- The FLOW unit is **kmol/hr**; if the user gives mass flow/mass fraction, first convert to each component's molar flow rate before writing.

### 6.3 Mass flow → component molar flow conversion (common need)

When the user gives "total mass flow + molar ratio/mass fraction", convert with molecular weights and write per the component method:

```python
MW = {"METHANOL": 32.04286, "WATER": 18.01528}   # database molecular weights kg/kmol
# Example (the v3.8.0 reference-case feed): 10000 kg/h, methanol/water = 50/50 wt%
#   methanol: 5000/32.04286 = 156.046 kmol/hr      water: 5000/18.01528 = 277.543 kmol/hr
```

- General formula: with **mass fractions** `w_i` (the usual case) ⇒ `F_i = W·w_i/MW_i`; with **mole fractions** `x_i` ⇒ `F_i = W·(x_i·MW_i)/Σ(x_j·MW_j)`.
- A conversion precision of 3 decimals is enough (Aspen input values are themselves only initial-value precision).

### 6.4 Validation of the result

- Read back: `val(tree, r"\Data\Streams\FEED\Input\FLOW\MIXED\METHANOL")` should equal the written value;
- After running, check the material balance: `Output\MOLEFLMX\MIXED` (total molar flow) should ≈ Σ of the input components, which is the final criterion for input correctness.

## 7. Running and Waiting

```python
app.Run2()
t0 = time.time()
while True:
    try:
        if not app.Engine.IsRunning:
            break
    except Exception:
        break
    if time.time() - t0 > 300:  # timeout protection
        break
    time.sleep(1)
time.sleep(2)   # settling buffer; the result tree needs it to fill
```

## 8. Result Reading (verified paths)

| Data                                 | Path                                                                                                              |
| ------------------------------------ | ----------------------------------------------------------------------------------------------------------------- |
| Stream mass fraction                 | `\Data\Streams\D\Output\MASSFRAC\MIXED\METHANOL`                                                                  |
| Stream mole fraction                 | `\Data\Streams\D\Output\MOLEFRAC\MIXED\METHANOL`                                                                  |
| Stream total molar/mass flow         | `Output\MOLEFLMX\MIXED` / `Output\MASSFLMX\MIXED`                                                                 |
| Component molar flow                 | `Output\MOLEFLOW\MIXED\METHANOL`                                                                                  |
| Stream temperature                   | `Output\TEMP_OUT\MIXED` (not TEMP\MIXED; **the reading is in K**, e.g. 338.05 K = 64.9 °C, convert for reporting) |
| Stream enthalpy flow / mass enthalpy | `Output\HMX_FLOW\MIXED` (**cal/s**) / `Output\HMX_MASS\MIXED` (**cal/g**)                                         |
| Block heat duty (Heater/Flash2)      | `\Data\Blocks\<block>\Output\QNET` (**cal/s**, ×4.1868→W; QCALC is the same value)                                |
| Block operating pressure (Flash2)    | `\Data\Blocks\B2\Output\B_PRES` (**atm**)                                                                         |
| Block status                         | `\Data\Blocks\B1\Output\BLKSTAT` (0=normal)                                                                       |
| Design-Spec status                   | `\Data\Flowsheeting Options\Design-Spec\DS-1\Output\{BLKSTAT,PER_ERROR}`; the values are at **`FINAL_VAL\1`** (MANIPULATED) / **`\2`** (target) — `FINAL_VAL.Value` is only the row counter (§9) |
| Stage temperature profile            | `\Data\Blocks\B1\Output\TEMP_OUT\*` (by stage number)                                                             |

⚠️ **Two pitfalls in reading heat duty/enthalpy (field-verified)**:

1. `Output\ENTHALPY_MASS\MIXED` can be read but **contains the standard enthalpy of formation reference** (e.g. on the order of −6.7e4); computing power by the enthalpy-difference method will seriously distort it (this time 954 kW vs a true value of 191 kW); **always read the block `Output\QNET` for power**.
2. The Value of block `Output\DUTY_OUT` / `TOT_ENTH_REL` is **not populated with an effective value** (reads 0/trace), so it cannot be used for power; `QNET`/`QCALC` are the authoritative heat-duty nodes.

⚠️ **Pitfall**: under V11 COM B1's heat-duty Output nodes such as COND_DUTY/REB_DUTY **are not populated** (read None) — read heat duty from the `.his` history file or the GUI Results, or use the `EnergyNet`/stream-enthalpy paths.

## 9. Design-Spec (complete recipe, the biggest breakthrough this time)

> ⚠️ **An opt-in tool since v3.1.0**: only create per this section when the user **explicitly asks** to use Design-Spec; for the default target-hitting path see §35 (direct RadFrac simulation + same-session parameter tuning). Do not proactively add DS when the user has not asked.

Creation: **two-argument Add** (streams/blocks use the single-string "name!type", but Design-Spec uses the two-argument `"DS-1", "Design-Spec"`; a single string reports "invalid character '!' in ID").

```python
ds = tree.FindNode(r"\Data\Flowsheeting Options\Design-Spec")   # the container is named Design-Spec (no s)
ds.Elements.Add("DS-1", "Design-Spec")
base = r"\Data\Flowsheeting Options\Design-Spec\DS-1\Input"

# DEFINE: FVN_* is a 2-D table (like the component table); the variable type uses MASS-FRAC directly (not STREAM-PROP+property name)
fvn = tree.FindNode(base + r"\FVN_VARTYPE").Elements
fvn.InsertRow(0, 0); time.sleep(0.3)
fvn.SetLabel(0, 0, False, "WD"); time.sleep(0.3)
tree.FindNode(base + r"\FVN_VARTYPE\WD").Value = "MASS-FRAC"
tree.FindNode(base + r"\FVN_STREAM\WD").Value = "D"
tree.FindNode(base + r"\FVN_SUBS\WD").Value = "MIXED"
tree.FindNode(base + r"\FVN_COMPONEN\WD").Value = "METHANOL"
# SPEC: target = the difference between EXPR1 (variable expression) and EXPR2 (target value) is within TOL
tree.FindNode(base + r"\EXPR1").Value = "WD"
tree.FindNode(base + r"\EXPR2").Value = 0.995      # top methanol mass-fraction target
tree.FindNode(base + r"\TOL").Value = 0.0001       # tolerance (set per the user's precision requirement)
# VARY: the manipulated variable must be a block input variable or a feed stream variable
tree.FindNode(base + r"\VARY_VARTYPE").Value = "BLOCK-VAR"
tree.FindNode(base + r"\VARYBLOCK").Value = "B1"
tree.FindNode(base + r"\VARYVARIABLE").Value = "MOLE-RR"   # reflux ratio -- see the manipulated-variable selection principles below (v3.8.0: MOLE-D has no gradient for a near-total-recovery target)
tree.FindNode(base + r"\VARYSENTENCE").Value = "COL-SPECS"
tree.FindNode(base + r"\LOWER").Value = 0.5
tree.FindNode(base + r"\UPPER").Value = 5.0
```

- **Legal values of the variable type FVN_VARTYPE (V11 COM field-verified)**: `MASS-FLOW` / `MOLE-FLOW` / `MASS-FRAC` / `MOLE-FRAC` / `BLOCK-VAR` etc.; ⚠️ `STREAM-VAR` / `STREAM-PROP` (as VARTYPE values) **report "not a valid value"** (the legacy-document form fails in V11). Stream total mass flow = the sum of each component's `MASS-FLOW` (EXPR1 = "VF+VF1", see §16).
- After running, the engine **automatically generates** the `$OLVER01 (METHOD: SECANT)` convergence block and activates DS; it is **neither necessary nor possible** to create it manually under `\Data\Convergence` (COM's Elements.Add fails).
- Troubleshooting when DS does not take effect: look at the same-named `.his` history file (text) in the output directory, grep for `OLVER|SEVERE|did not converge`.

### Manipulated-variable selection principles (important lesson)

> **v3.8.0 rewrite — the choice follows the *regime*, not a fixed preference.** The pre-3.8.0 table said "manipulated variable prefers MOLE-D" and that "`MOLE-RR` once triggered a RadFrac feed-flash crash … if MOLE-RR fails, switch to MOLE-D immediately". Both came from an ethanol–water case whose spec sat **mid-range**, and both are **wrong for a near-total-recovery target**, which is what the new reference case is. Pick by where the target sits in the achievable range: **first check the gradient, then pick the variable that has one.**

| Scenario                                                                                          | Recommended VARY               | Reason                                                                                                                                                                                                                                                                                                                                                                                                                                                                |
| ------------------------------------------------------------------------------------------------- | ------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Near-total recovery** — the light component must be almost entirely overhead (e.g. 50 wt% feed → **≥99.5 wt%** top), so the spec sits against the material-balance limit | **MOLE-RR (reflux ratio)** | **This is the counter-intuitive one.** Purity here is *material-balance dominated*, which is exactly why **D has no gradient** — the top composition is pinned by the balance and D only sets how far you are from the limiting point. Field-measured on methanol–water, 20 stages / feed 10 / D = 156 kmol/h, MET: sweeping **D** 150 → 153 → 156 kmol/h at RR 2.4 moved w_D only **0.999055 → 0.999061 → 0.999065 (1.0e-5)**, while sweeping **RR** 1.2 → 1.6 → 2.0 → 2.4 → 2.8 → 3.2 at D 156 moved it **0.993197 → 0.997200 → 0.998505 → 0.999065 → 0.999353 → 0.999520 (6.3e-3)**. With `MOLE-RR` the Design Spec converged **first try** — `BLKSTAT=0`, `PER_ERROR=0`, RR 2.0 → **1.32342717**, w_D = **0.995015836** — so the old crash scare did **not** reproduce. (A 14-stage variant behaves the same way: RR 1.2 → 0.983063 … 3.2 → 0.996722.) |
| **Mid-range target** — the required purity falls well inside the achievable range                                                          | **MOLE-D (distillate rate)**   | Purity is genuinely set by the draw rate; MOLE-D responds monotonically and smoothly and SECANT converges in ~3 steps. Let Aspen pick D rather than pinning it by hand.                                                                                                                                                                                                                                                                                              |
| A `MOLE-RR` recompute **does** stall                                                                                                              | Fall back to **MOLE-D** (or damp) | The old failure was a recompute-mechanism problem, not a rule: during the convergence-loop recompute a RadFrac feed-flash can fail (`FLASH_MAXIT=200` + `FEED_CONVEN=ON-STAGE` improve robustness). Treat it as a **caveat**, not a default — and only fall back after confirming D actually has a gradient on your system (see the row above for how to check).                                                                                                  |

**How to read the result (v3.8.0 — the old recipe printed a counter).** `Design-Spec\<ds>\Output\FINAL_VAL` and `INIT_VAL` are **LIST nodes**, not scalars:

```python
ds_out = r"\Data\Flowsheeting Options\Design-Spec\DS-1\Output"
val(tree, ds_out + r"\FINAL_VAL")             # -> 1   <-- the row COUNTER, not the answer
val(tree, ds_out + r"\FINAL_VAL\1")           # -> 1.32342717   the MANIPULATED value (RR)
val(tree, ds_out + r"\FINAL_VAL\2")           # -> 0.995015836  the achieved target expression (w_D)
val(tree, ds_out + r"\INIT_VAL\1")            # -> 2.0          where the spec started
# VARID gives the index -> name mapping:  {"1": "MANIPULATED", "2": "WD"}
# ...and the converged manipulated value is NOT written back to Input:
val(tree, r"\Data\Blocks\B1\Input\BASIS_RR")  # -> 2.0     (still your initial guess!)
val(tree, r"\Data\Blocks\B1\Output\RR")       # -> 1.32342717   <-- read it here
```

### The material-balance "pinned-down" trap (check before tuning)

**Why it happens.** Near the full-recovery design point — D chosen so that essentially all of the light component distills overhead — the top purity is **uniquely fixed by the material balance** while the column still has spare capacity, so purity becomes insensitive to D *and* to stage count (field-tested on ethanol–water: a 19-case matrix stayed pinned at 0.85 wt%). The same phenomenon governs the new methanol–water reference case: at D = 156 kmol/h on 20 stages, w_D sat at 0.99906 for every D from 150 to 156 (measurement in the table above).

**What to do — two different situations; do not confuse them (v3.8.0):**

1. **The target genuinely sits mid-range, and you drifted into the pinned region by picking D badly.** Do *not* sweep RR/stage count and waste machine time. Predict the material balance first — `D* = F_light_kg/(w_target·MW_light)` for full recovery, and the purity ceiling at a given D is `w_max = F_light_kg/(D_kmol·MW_light)` — then set D so the target falls at the **middle** of the achievable range; the manipulated variable then has real sensitivity.
2. **The target *requires* the near-total-recovery region** (the new reference case: a 50 wt% feed asked for a 99.5 wt% top). You **cannot** escape the pinned region by moving D — that *is* the region. **Change the manipulated variable instead: `VARY = MOLE-RR`.** Purity is then set by the reflux ratio, which does have a gradient there (1.0e-5 vs 6.3e-3, table above) and the spec converges in one pass. **This is the v3.8.0 correction: the old text gave only step 1, which cannot be applied to this class of target.**

### Three-choose-one target-hitting strategy (on receiving a "hit the purity target" task, make this decision first; it saves the most machine time)

| Scenario                                                                                   | Strategy                                                                               | Field-tested cost           | Key point                                                                                                                                                                                          |
| ------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------- | --------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Dual purity specs** (both top and bottom required ≥ some value), system **no azeotrope** | **Material-balance-pinned D + excess stages/reflux ratio**, hits the target in one run | **about 12 s (single run)** | See "Dual purity spec recipe" below; give ample margin in the first case (ethanol-water α≈2.5 use 25 stages/RR 1.5, methanol-water α≈3~~4 use 20~~35 stages/RR 1.5~2), and step up if insufficient |
| **Single purity spec**, purity within the achievable range                                 | **Design-Spec DS** (this recipe)                                                       | about 20 s (one solve)      | **VARY by regime, not by preference (v3.8.0)**: *near-total-recovery* target → **`MOLE-RR`** (D has no gradient there; this is the shipped reference case, one pass); *mid-range* target → **`MOLE-D`**. Either way, run 1~2 cases first to confirm the achievable range before adding DS, and read the answer from `FINAL_VAL\1`/`\2`, not `FINAL_VAL.Value` |
| Target **beyond the azeotrope/thermodynamic limit** (e.g. ethanol-water >95.6 wt%)         | State the limit directly, **do not sweep parameters**                                  | 0                           | First check whether the system is azeotropic and whether the purity limit is satisfiable                                                                                                           |

**Dual purity spec recipe (methanol-water 99%/99% and 99.5%/99.5% both converged in one pass, field-verified)**:

1. **Solve D* by material balance**: with the bottom nearly pure water (light component fully recovered) and the top light-component purity w_D, the distillate rate D* ≈ the molar flow converted from F_light / w_D·MW_light (more precisely: set the top/bottom to the target purities, write the component balances and solve jointly for D; when the light component's loss in the bottom ≈0, D* = F_light(kmol/hr), and for a pure mass-fraction requirement D\*(kmol) = F_light_kg/(w_D·MW_light)). **Pin D at D***; do not let Aspen solve freely.
2. **Give ample separation capacity**: stage count 20~~35, feed stage ≈ 0.55·N, RR 1.5~~2.0 (larger for harder separations); for a non-azeotropic system the first case will most likely hit double targets.
3. **Preset step-up levels**: preset 2~3 levels in the script (e.g. 25 stages/RR 1.5 → 35 stages/RR 2.5 → 45 stages/RR 4); stop and save when the first level hits the target, and step up automatically otherwise.
4. Each level reads both-side purities (`D\Output\MASSFRAC\MIXED\<light>`, `B\Output\MASSFRAC\MIXED\<heavy>`); **do not read only one side**.

## 10. Saving and Exporting (bkp/his diagnostics)

```python
app.SaveAs(r"C:\path\sim.apw")
app.Export(1, r"C:\path\sim.bkp")   # parameter 1 = bkp (text format; grep to check whether input landed)
app.Quit()
```

**Diagnostic tool**: the bkp is a text file, and `grep` can directly check whether the input was written successfully; the `.his` history file contains all the engine's iterations/error messages and is the first diagnostic entry point when a COM error message is truncated.

## 11. Local Help Documentation (the authoritative V11 reference, no network needed)

`C:\ProgramData\AspenTech\Aspen Plus V11.0\HtmlHelp\Subsystems\<subsystem>\Content\html\*.htm`  
Common subsystems: `hlpflwop` (Design-Spec/Sensitivity/Calculator), `radfrac` (column), `converge` (convergence). Strip the HTML tags and it is searchable.

## 12. Speed-up Checklist (ordered by benefit)

1. **Use this recipe directly** and skip tree-path probing (probing this time consumed about 15 rounds of scripts, over 60% of the total time).
2. **Design-Spec instead of parameter sweeps**: one solve instead of N matrix runs (this example: one DS solve ≈ 20 s, replacing a 19-case matrix + many bisection rounds).
3. **Do a material-balance prediction first** to avoid sweeping parameters in a zero-sensitivity region (see the pinning trap in Section 9).
4. **Change parameters and re-run within the same document**; do not rebuild the flowsheet for each case (one InitNew full build ≈ 15 s, a single re-run ≈ 1 s level).
5. `SuppressDialogs = 1` must be set, to prevent GUI dialogs from hanging.
6. Keep sleep only between InsertRow/SetLabel (0.3 s); the run-wait polling can use a 1 s interval, no need for denser.
7. The **Design-Spec solve itself** is cheap: the v3.8.0 reference case (methanol–water, 20 stages, feed 10, spec on `MOLE-RR`) measured **3.1 s** (`elapsed_s` in its result JSON, i.e. the `run_and_wait` call alone, with the v3.7.0 verified waits). The total-time bottleneck is process startup + flowsheet initialization, not the solve — so build once and iterate/re-spec inside the session (§35).
8. **Predict the manipulated variable before adding the spec (v3.8.0):** check the regime — *near-total-recovery* target → `MOLE-RR` (D has no gradient; one pass, reference case), *mid-range* target → `MOLE-D`.

## 13. Pressure-changing Equipment Pump / Valve / Compr (field-tested record, 2026-08)

### 13.1 Naming rules (important, summary of two pitfalls)

| Location                                    | Rule           | Examples                                                                       |
| ------------------------------------------- | -------------- | ------------------------------------------------------------------------------ |
| Tree **node names**                         | underscore     | `OPT_SPEC`, `OPT_DESIGN`, `P_DROP`, `P_OUT`, `INLET_PHASE`                     |
| Option-set **values** (Pump/Compr OPT_SPEC) | plain words    | `'PRES'`, `'DELP'`, `'PRATIO'`, `'POWER'` (Pump only — 4 modes; see §13.2)     |
| Option-set **values** (Valve OPT_DESIGN)    | **hyphen**     | `'P-OUT'`, `'P-DROP'` (field-verified: the enumeration accepts only these two) |
| Compr `INLET_PHASE` values                  | single letters | `'V'`, `'L'`, `'MIXED'` (`'VAPOR'`/`'LIQUID'` report "invalid symbol value")   |
| A few output node names                     | hyphen         | Pump's `NPSH-AVAIL`                                                            |

The PARAM sentence names in the .bkp text (e.g. `OPT-SPEC`) **cannot** be used directly as tree node names — trust the live tree.

### 13.2 Pump (✅ full chain field-verified, 2026-10 round-3 added `POWER` mode + EFF-default + 3 traps)

**Four `OPT_SPEC` modes — set `OPT_SPEC` *before* the value node, and *always write the value node*.** If either is missing the run reports `ZUPC01.3: NO PRESSURE SPECIFICATIONS ARE GIVEN` (the value you wrote is silently ignored because no spec mode is active; `OPT_SPEC` defaults to `None`).

| `OPT_SPEC` | value node | unit (MET) | meaning | engine solves |
| --- | --- | --- | --- | --- |
| `'PRES'`   | `PRES`   | atm | outlet pressure `POC`        | — (`POC` *is* the spec) |
| `'DELP'`   | `DELP`   | atm | pressure rise ΔP             | `POC = PIN + DELP` |
| `'PRATIO'` | `PRATIO` | —   | outlet/inlet pressure ratio | `POC = PIN × PRATIO` |
| `'POWER'`  | `POWER`  | kW  | brake power (shaft input)    | `POC` (outlet pressure) |

```python
# ports: F(IN) feed / P(OUT) product
tree.FindNode(r"\Data\Blocks").Elements.Add("P1!PUMP")
tree.FindNode(r"\Data\Blocks\P1\Ports\F(IN)").Elements.Add("FEED")
tree.FindNode(r"\Data\Blocks\P1\Ports\P(OUT)").Elements.Add("PROD")
# ---- OPTIONAL but strongly recommended: set EFF explicitly ----
# Engine default EFF is a FLOW-DEPENDENT internal correlation
# (observed ~0.30 at 100 kmol/h, ~0.51 at 1000 kmol/h) -- NOT 1.0, NOT a fixed 0.72.
# Leave it unwritten and any hand calc of BRAKE_POWER will not match the run.
tree.FindNode(r"\Data\Blocks\P1\Input\EFF").Value = 0.7
# ---- pick ONE spec mode (OPT_SPEC first, then its value) ----
tree.FindNode(r"\Data\Blocks\P1\Input\OPT_SPEC").Value = "PRES"
tree.FindNode(r"\Data\Blocks\P1\Input\PRES").Value = 3.0    # atm, outlet pressure
# (or) OPT_SPEC='DELP'   + DELP=2.0      # atm, pressure rise
# (or) OPT_SPEC='PRATIO' + PRATIO=2.0    # dimensionless
# (or) OPT_SPEC='POWER'  + POWER=0.2     # kW brake power; engine solves POC
# output (field-verified node names):
#   BRAKE_POWER / FLUID_POWER / DELP_CAL / POC(outlet pressure) / TOC(outlet temperature)
#   HEAD_CAL / NPSH-AVAIL          <- no WORK node, no SEFF node
```

⚠️ **Traps (field-tested 2026-10):**
- **`OPT_SPEC` must be a valid Pump mode.** Pump does **NOT** accept Valve's `'P-OUT'` / `'P-DROP'` — the COM write is rejected with `无效符号值`. Valve `OPT_DESIGN` uses hyphenated values; Pump `OPT_SPEC` uses plain words only.
- **`OPT_SPEC` default is `None`.** Writing only `PRES=3.0` (without `OPT_SPEC='PRES'`) still triggers `ZUPC01.3`. Both the mode *and* its value node must be present.
- **No `SEFF` node on a Pump** (that node belongs to Compr). Pump efficiency is a single `EFF`, not `SEFF`.
- **Leftover value from a previous mode is harmless.** Switching `PRES→DELP` while `PRES=3.0` is still set does not error as long as `OPT_SPEC='DELP'` and `DELP` are written; the stale `PRES` is simply ignored. The failure mode is *missing the active mode's value*, not stale inactive values.
- **Inlet must be liquid.** A vapor feed fails with `BLKMSG: VAPOR EXISTS IN THE FEED STREAM` (BLKSTAT=1, `NPSH-AVAIL` goes negative). Keep the inlet liquid; use a Compressor for vapor pressurization.

### 13.3 Compr / Valve (input nodes field-tested; run has known warnings)

- Compr inputs: `TYPE` (ISENTROPIC/POLYTROPIC/ISENTHALPIC), `OPT_SPEC`+`PRES`, `SEFF`, `MEFF`, `INLET_PHASE` ('V'/'L'/'MIXED') — all write-read verified. There is **no** `EFF`/`PHASE` node.
- Compr output nodes (306 Output nodes enumerated in field tests): `BRAKE_POWER`, `WNET`, `POWER_ISEN`, `EFF_ISEN`, `PRES_RATIO`, `POC`, `TOC`, `TOS`, `VFLOW`, `FEED_VFLOW`, `Z_IN` — **no WPOWER/GPOWER/WORK**.
- Valve inputs: `OPT_DESIGN`='P-OUT' + `P_OUT`, or ='P-DROP' + `P_DROP`; outputs: `P_OUT_OUT`, `VALVE_DP`, `TCALC`, `CHOK_STAT`, `B_VFRAC` (no `VFRAC` node; read the outlet vapor fraction from the stream `\Output\VFRAC_OUT\MIXED`).

⚠️ **Known run warnings** (water/ethanol NRTL system field-tested): Compr reports "LIQUID PHASE PRESENT AT OUTLET OR INTERMEDIATE CONDITIONS", Valve reports "OUTLET STREAM FLASH FAILED" (BLKSTAT=1). The common root cause of both is an **abnormal inlet flash at the feed stream entrance**: for 150 °C / 1 bar water+ethanol (which should be all vapor) `VFRAC_OUT` still reports 0.0 — the block parameters themselves are correct (input write-read all correct). When this occurs, handle it in order:

1. First read the feed `\Data\Streams\<name>\Output\VFRAC_OUT\MIXED` to confirm whether the inlet flash is abnormal;
2. Set `FLASH_MAXIT = 200` in the block Input;
3. If it still fails → directly `open()` a ready-made pressure-change flowsheet from the official example library (see `examples_catalog.md`), change parameters and re-run.

### 13.4 COM instance hygiene (must-read for multi-script/multiple runs)

1. **Leftover processes pollute subsequent tests**: after a script crash AspenPlus.exe may remain, and a later `Dispatch` may attach to a dirty instance, producing false errors such as "this ID or ID combination has already been specified" (duplicate components). Before starting, check with `tasklist | grep -i aspen`; if there is a leftover, first `taskkill /F /PID <pid>`.
2. **Force a new instance with `DispatchEx`**: `win32com.client.DispatchEx("Apwn.Document")` does not reuse an existing server; `Dispatch` may connect to a running instance.
3. **After `Quit()`, sleep 8 s** before starting the next instance, to avoid a create/attach race while the server has not fully exited.
4. The same Dispatch instance **cannot `InitNew()` twice** (reports "unexpected error"); to rebuild the flowsheet, switch to a new instance.

## 14. Multiple Feeds + Mixer → Distillation Column (complete recipe, two-feed field-tested 2026-08)

Scenario: multiple feeds are mixed first (Mixer) and then enter the column. Methanol-water two feeds (5000 kg/h 1:2 + 3000 kg/h 1:3, both 40°C atmospheric) → M1 → MIX → B1 → D/B; 35 stages/RR 2.0 hit dual targets at the first level (top 99.997%, bottom 99.879%).

```python
# ---- streams: two feeds + intermediate stream + top/bottom ----
for s in ("S1", "S2", "MIX", "D", "B"):
    tree.FindNode(r"\Data\Streams").Elements.Add(s + "!MATERIAL")
# ---- Mixer M1 ----
tree.FindNode(r"\Data\Blocks").Elements.Add("M1!Mixer")
tree.FindNode(r"\Data\Blocks\M1\Ports\F(IN)").Elements.Add("S1")   # F(IN) can carry several streams
tree.FindNode(r"\Data\Blocks\M1\Ports\F(IN)").Elements.Add("S2")
tree.FindNode(r"\Data\Blocks\M1\Ports\P(OUT)").Elements.Add("MIX")
# ⚠️ must set: Mixer outlet pressure (default 0.0 fails the input check silently, see §4.4)
tree.FindNode(r"\Data\Blocks\M1\Input\PRES").Value = 1.01325
# ---- RadFrac B1: feed is the mixed stream MIX ----
tree.FindNode(r"\Data\Blocks").Elements.Add("B1!RadFrac")
tree.FindNode(r"\Data\Blocks\B1\Ports\F(IN)").Elements.Add("MIX")
tree.FindNode(r"\Data\Blocks\B1\Ports\LD(OUT)").Elements.Add("D")
tree.FindNode(r"\Data\Blocks\B1\Ports\B(OUT)").Elements.Add("B")
# column specs same as §5 (NSTAGE/FEED_STAGE\MIX/PRES1/BASIS_D/BASIS_RR/FLASH_MAXIT/FEED_CONVEN\MIX)
# define TEMP/PRES/FLOW for each of the two feeds (same as §6); MIX needs no definition
```

- Validation of the mixed composition: `MIX\Output\MASSFRAC\MIXED\<component>` should ≈ the hand-calculated weighted value (e.g. methanol 2416.7/8000 = 30.21 wt%), which is the final criterion for correct feed and mixing.
- When both feeds are 40°C atmospheric the MIX outlet temperature ≈ 40°C (no reaction/no phase change), a second check.
- For a complete reusable template see `examples/v11_mixer_radfrac_double_purity.py`.

## 15. Quick Diagnosis Checklist for Run Failures (engine returns instantly / all results empty)

**Symptom → root-cause mapping** (troubleshoot in order of appearance):

| Symptom                                                                                                                                       | Criterion                                                                             | Root cause and handling                                                                                                                                                                                                                 |
| --------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `Run2()` returns instantly, `Engine.IsRunning` False immediately, **stream Output subtrees do not exist** (reads all None/NO NODE), no `.his` | elapsed≈0 + missing output tree = **input-check stage failure** (not non-convergence) | Some block input is incomplete/illegal. **First check block default parameters**: Mixer's `Input\PRES` (default 0.0, the root cause field-tested this time); then check the stream three essentials and whether all ports are connected |
| Has `.his`, grep `SEVERE ERROR` has content                                                                                                   | The engine executed but a block failed                                                | Handle per the error text (e.g. RadFrac flash → FLASH_MAXIT/FEED_CONVEN, see §5/§9)                                                                                                                                                     |
| Has `.his`, grep `OLVER01\|did not converge`                                                                                                  | DS iterations not converged                                                           | See §9: change the manipulated variable (MOLE-RR→MOLE-D), check the bounds, relax the tolerance                                                                                                                                         |
| No `.his` but has `.ads`                                                                                                                      | Run aborted abnormally midway                                                         | Check input completeness against the bkp text                                                                                                                                                                                           |

**General troubleshooting order** (saves 80% of time):

1. Export bkp (text) and grep-check: stream definitions, block parameters, FLOWSHEET connection sections (`M1 IN=(S1 S2) OUT=(MIX)`) whether complete;
2. Check whether the working directory's `.his`/`.ads` exist and their contents;
3. Use `Engine.Run2()` + timing to confirm whether the engine really executed (elapsed≈0 = input-check failure);
4. Enumerate the `Input` child node names of a suspicious block (`dump_children`) against default values (especially PRES-type);
5. Diff section by section against a **known-good bkp** (this skill's §4.4 case: ethanol bkp and methanol bkp identical except M1 lacking PRES, which pinned the root cause).

**Key distinction: non-convergence vs input-check failure** — when non-converged, the stream Output subtree is still generated (BLKSTAT has a value), whereas when the input check fails the output tree is not generated at all. This is the fastest triage signal.

## 16. Heater + Flash Drum (Heater → Flash2) Pressure-reduction Flash Recipe (complete, field-tested 2026-08)

Scenario: acetone-water 2000 kg/h (mass ratio 1:4, 25°C atmospheric) → Heater heats to 80°C → Flash2 vacuum flash; **Design-Spec adjusts the flash drum pressure (vacuum) so that the vapor flow = 500 kg/h (error ≤1 kg/h)**. Final: VAPOR=500.005 kg/h (error 0.005), B2 pressure converged to 0.7241 atm, E1 duty 191.25 kW, converged in one pass, total time 5.1 s.

```python
# ---- create streams/blocks (rules same as §4) ----
for s in ("FEED", "H2", "VAPOR", "LIQUID"):
    tree.FindNode(r"\Data\Streams").Elements.Add(s + "!MATERIAL")
tree.FindNode(r"\Data\Blocks").Elements.Add("E1!Heater")
tree.FindNode(r"\Data\Blocks").Elements.Add("B2!Flash2")

# ---- ports (V11 field-tested, different from RadFrac, do not guess) ----
# Heater:  F(IN) feed / P(OUT) product / HS(IN) CS(IN) energy streams (no O(OUT)!)
# Flash2:  F(IN) feed / V(OUT) vapor / L(OUT) liquid (no I(IN)!)
tree.FindNode(r"\Data\Blocks\E1\Ports\F(IN)").Elements.Add("FEED")
tree.FindNode(r"\Data\Blocks\E1\Ports\P(OUT)").Elements.Add("H2")
tree.FindNode(r"\Data\Blocks\B2\Ports\F(IN)").Elements.Add("H2")
tree.FindNode(r"\Data\Blocks\B2\Ports\V(OUT)").Elements.Add("VAPOR")
tree.FindNode(r"\Data\Blocks\B2\Ports\L(OUT)").Elements.Add("LIQUID")

# ---- feed (TEMP=K! PRES=atm!) ----
setval(tree, r"\Data\Streams\FEED\Input\TEMP\MIXED", 298.15)        # 25°C
setval(tree, r"\Data\Streams\FEED\Input\PRES\MIXED", 1.01325)       # 1 atm
setval(tree, r"\Data\Streams\FEED\Input\FLOW\MIXED\ACETONE", 6.887)
setval(tree, r"\Data\Streams\FEED\Input\FLOW\MIXED\WATER", 88.815)

# ---- Heater: TP spec (TEMP/PRES numeric nodes; SPC_TEMP/SPC_PRES are enumerations, do not write) ----
setval(tree, r"\Data\Blocks\E1\Input\TEMP", 353.15)   # 80°C -> K
setval(tree, r"\Data\Blocks\E1\Input\PRES", 1.01325)

# ---- Flash2: TP spec, T fixed at 80°C, P is an initial value controlled by DS ----
setval(tree, r"\Data\Blocks\B2\Input\TEMP", 353.15)
setval(tree, r"\Data\Blocks\B2\Input\PRES", 0.5)      # atm

# ---- DS: VAPOR total mass flow = 500 kg/h, VARY = B2 pressure ----
ds = tree.FindNode(r"\Data\Flowsheeting Options\Design-Spec")
ds.Elements.Add("DS-1", "Design-Spec")
base = r"\Data\Flowsheeting Options\Design-Spec\DS-1\Input"
# DEFINE: two MASS-FLOW rows (WATER=VF, ACETONE=VF1), stream total flow = expression VF+VF1
fvn = tree.FindNode(base + r"\FVN_VARTYPE").Elements
for vid, comp in (("VF", "WATER"), ("VF1", "ACETONE")):
    fvn.InsertRow(0, 0); time.sleep(0.3)
    fvn.SetLabel(0, 0, False, vid); time.sleep(0.3)
    setval(tree, base + r"\FVN_VARTYPE\%s" % vid, "MASS-FLOW")   # STREAM-VAR/STREAM-PROP are illegal!
    setval(tree, base + r"\FVN_STREAM\%s" % vid, "VAPOR")
    setval(tree, base + r"\FVN_COMPONEN\%s" % vid, comp)
    setval(tree, base + r"\FVN_SUBS\%s" % vid, "MIXED")
for path, v in [
    (base + r"\EXPR1", "VF+VF1"),
    (base + r"\EXPR2", 500.0),     # kg/h
    (base + r"\TOL", 0.1),
    (base + r"\VARY_VARTYPE", "BLOCK-VAR"),
    (base + r"\VARYBLOCK", "B2"),
    (base + r"\VARYVARIABLE", "PRES"),
    (base + r"\VARYSENTENCE", "PARAM"),
    (base + r"\LOWER", 0.15),      # atm, the bound contains the bubble-point solution
    (base + r"\UPPER", 0.9),
]:
    setval(tree, path, v)

# ---- result reading ----
res["B2_P_act_atm"] = val(tree, r"\Data\Blocks\B2\Output\B_PRES")          # 0.7241 (direct atm value)
res["E1_duty_kW"]   = val(tree, r"\Data\Blocks\E1\Output\QNET") * 4.1868 / 1000.0   # cal/s -> kW
res["B2_duty_kW"]   = val(tree, r"\Data\Blocks\B2\Output\QNET") * 4.1868 / 1000.0
```

**Key points of this section (all field-tested pitfalls)**:

1. **Temperature-K pitfall (blow-up class)**: writing TEMP as 80 (the °C habit) → 80 K = −193°C, VAPOR=0 forever, DS reports ERROR -500 non-convergence; writing 353.15 passes in one go. How to judge: run a pressure sweep or an IDEAL control group; if VAPOR is still 0 at any low pressure, first suspect the temperature unit.
2. **Port names**: Heater product is `P(OUT)` (not O(OUT)); Flash2 feed `F(IN)`, products `V(OUT)`/`L(OUT)` (not I(IN)). Probe with `dump_children` from §4.3; do not guess.
3. **DS variable type**: use `MASS-FLOW` × component sum for stream total flow + `EXPR1="VF+VF1"`; `STREAM-VAR`/`STREAM-PROP` report "not a valid value" in V11.
4. **DS initial value must be physically valid**: the initial value of VARY (B2 PRES) must fall in a solvable region near the bubble point (this time 0.5 atm < bubble point 0.72 atm vicinity); if the initial value makes VAPOR=0 (below the bubble point), the SECANT error is constant −500 and cannot converge, and `.his` shows `ERROR = -500.00 ... OLD X / NEW X` unchanged.
5. **FNV rows must be inserted completely in one go**: InsertRow first, then fill MASS-FLOW/STREAM/COMPONEN/SUBS field by field, all at once; leaving a half row (e.g. only VARTYPE filled) makes the input check fail.
6. **Power unit cal/s**: `QNET`/`QCALC`/`HMX_FLOW` unit = **cal/s** (×4.1868 → W), `HMX_MASS` = cal/g. This is the calibration conclusion from a pure-water control experiment (theoretical 81.28 kW vs QNET 19478.9 cal/s = 81.56 kW, error 0.3%). Reference scripts under `examples/`: `v11_flash_ds_acetone_water.py` and `calibrate_units.py`.
7. **TP-spec Flash2 has makeup heat**: under isothermal (fixed T) conditions the extra latent heat is borne by B2 QNET (this example 98.75 kW); report "total heat supply" = E1 + B2.

## 17. Crystallizer + Solid Components + Salt Balance (complete recipe, field-tested 2026-08)

### 17.1 Core mechanism (the three essentials explicitly required, none can be missing)

**To simulate "cooling crystallization to precipitate a solid product", the solid parts must be generated at the time of substance input, and an equilibrium relationship between conventional components and solid components must be established**:

1. **Solid component**: add BENZSOL to the component table, set the `TYPE` column to `SOLID`, `DBNAME1` = `BENZOIC-ACID` (taking the solid-phase properties from the Aspen database);
   - ⚠️ **Salts must use the databank LONG name** (field-verified 2026-10): the Aspen databank names salts like `"POTASSIUM-CHLORIDE"`, `"CARBON-DIOXIDE"` — a short alias (`"KCL"`) is an `ANAME`, NOT a databank name. Writing the short name into `DBNAME1` is **silently cleared by Aspen on COM save** (the COMPONENTS row loses its `DBNAME1` clause) ⇒ the TYPE=SOLID component has no property source ⇒ Run2 fails at the input-check stage with the §15 signature (returns instantly, no output tree, no `.his`). Diagnosis that pins it: bkp diff against a known-good file shows `DBNAME1` missing from the solid component's row. Authoritative reference: official example `Solids Modeling\Potassium Chloride and Economics\1. Potassium Chloride Crystallization_BaseCase Demo.bkp` declares `DBNAME1 = "POTASSIUM-CHLORIDE"` for both KCL and the solid "KCL-S".
2. **Feed contains a CI-solid substream**: when the FEED carries a *distinct* CI-solid substream (seed crystals written into `Input\FLOW\CISOLID\BENZSOL`, e.g. 1 kg/h), the global `SCLASS` must be `MIXCISLD` (`MIXCIPSD` also works).  
   - ⚠️ **A `TYPE=SOLID` component does NOT force `MIXCISLD`.** If the solid is presented *entirely within the regular MIXED substream* — the Crystallizer's STOIC generation term uses `STOIC-SSID = MIXED`, and no `FLOW\CISOLID` substream exists anywhere — then keep `SCLASS` at its **default (leave `Setup\Global\Input\SCLASS` empty → internally `CONVEN`)**. Forcing `MIXCISLD` is only mandatory when a CI/NC *substream* (seed-in-CISOLID, or a PSD) is actually used.  
   - ⚠️ **`SCLASS = "MIXED"` is itself an illegal enumeration** (Aspen throws "invalid symbolic value"); the regular-substream default is the *empty* node (displays as `CONVEN`), never the literal string `"MIXED"`. A plain salt-crystallization flowsheet with the solid in-MIXED runs correctly under `CONVEN` and is the cleaner choice. See §32.9 for the full stream-class decision.
   - ℹ️ **Seed crystals are optional** (field-verified 2026-10): what the input check actually requires is that the **CISOLID substream structure exists** (the `SUBSTREAM SSID = CISOLID ...` sentence is present in the bkp), not a non-zero seed flow. A feed with `FLOW\CISOLID\<solid> = 0.0` runs identically — cooling crystallization is driven by the solubility table + dual STOIC, not by seed mass. So "with seed" and "without seed" are both valid; write the non-zero seed only when the case genuinely calls for it.
3. **Chemistry C-1 salt balance** (the equilibrium relationship between conventional components ↔ solid components):
   - under `\Data\Reactions\Chemistry` Add `"C-1"`
   - `Chemistry\C-1\Input\SALT_OPTION`: InsertRow + SetLabel row label `BENZSOL`, value `YES`
   - `Chemistry\C-1\Input\SALT_COEF\BENZSOL`: InsertRow + SetLabel row label `BENZOIC`, value `1.0`
4. **Crystallizer block dual STOIC reactions** (a precipitation term + a consumption term, both required):
   - **Generation term (settable via COM)**: `CR1\Input\STOIC_CID1\1`=`BENZSOL`, `STOIC_SSID1\1`=`CISOLID`, `COEF1\1`=1.0
   - **Consumption term (no explicit COM node, must be injected via bkp text)**: insert text before `STOIC1 REACNO1`:  
     `STOIC REACNO = 1 STOIC-CID = BENZOIC STOIC-SSID = MIXED COEF = -1. <0> <0> \ \ `  
     i.e.: BENZOIC(MIXED) −1 mol + BENZSOL(CISOLID) +1 mol (the complete stoichiometry of reaction 1)
   - **⚠️ Safe injection flow (critical, 2026-10 field-verified):** build everything via COM in a **fresh document whose memory contains NO text-injected species** → `SaveAs` the clean document (FEED/stream Input persist correctly across reopen) → **then** inject the missing consumption-species text **into the saved .bkp file text** (post-SaveAs, file-only, never reopen-and-re-SaveAs that injected content).  
     **DO NOT** `SaveAs` a document that has the injected content loaded in memory: the injected species has no COM node, so the serializer silently fails to persist it **and cascades to drop unrelated stream Input nodes** (e.g. FEED's `Input\FLOW`/`TEMP` become `None` on the next reopen) — the file then opens with an empty FEED and "runs" to a zero-mass / `INPUT_INCOMPLETE` result. **Verified contrast**: fresh-doc `SaveAs` keeps FEED intact across reopen; doc-that-loaded-injected-text → `SaveAs` → reopen loses FEED. The only safe deliverable path is **fresh-doc SaveAs, then text-inject the file**. (The older "reopen → rewrite feed → Run2" workaround only papers over the *reopen-loses-feeds* pitfall; it does not protect against the *SaveAs-of-injected-doc* corruption — see §28.8.)
5. **Solubility**: `SOL_METHOD`=`SOLUBILITY`, `SOL_BASIS`=`SOLVENT`, `SOL_TYPE`=`RATIO`, `SOLVENT_CID`=`WATER`, `SOLUB`=`CONC`; SOLUB_TEMP/SOLUB_RATIO inputs (10,0.0021)~(60,0.0116) g/g water; **when `SOLUB`=`CONC` you must also fill SOLUB_CONCEN = RATIO×1000** (g/L); ensure saturation is reached in the cooling interval (30°C solubility 0.0042, mother liquor concentration converged to 0.418% exactly matching ✓)
6. Other settings: `MODE`=`CRYSTALLIZE`, `TEMP`=**30.0 (°C! not K)**, `PRES`=1.01325

### 17.2 Full-process recycle + tear-stream convergence (benzoic acid wastewater recovery, all 7 blocks converge)

Flowsheet: FEED(5000 kg/h 5% benzoic acid + 1 kg/h seed,25°C) + RREC(recycle mother liquor) → **M1 Mixer** → **H1 Heater**(80°C) → **B1 RadFrac**(15 stages/total condenser/feed stage 8/`BASIS_D`=200 kmol/h/RR=2) → **H2 Heater**(30°C) → **CR1 Crystallizer**(30°C) → **F1 CFuge** → **SP1 FSplit**(RREC 80%/PURGE 20%) → recycled back to M1.

- **Mixer**: `Input\PRES`=1.01325 must be set (default 0.0 blows up); temperature input in K
- **RadFrac**: `Input\BASIS_D` directly specifies the top molar flow (more convenient than DS when the material balance dominates); `FLASH_MAXIT`=200, `FEED_CONVEN\MXH`=`ON-STAGE` to improve robustness
- **CFuge**: `TYPE`=`SOLIDS-SEP`, `SOLID_SPLIT`=0.98 (98% of solids go to the cake), `FLUID_SPLIT`=0.90 (**90% of liquid goes to the filtrate**, note it is the "filtrate" side), `PHASEP_OPT`=`SPSL`; ports F(IN)/P(OUT)=cake/CRYST, L(OUT)=filtrate/MOTH.  
   - ⚠️ **`SOLIDS-SEP` requires an explicit block pressure**: the CFuge block carries `MIN_PRES=YES`, so you must also write `Blocks\F1\Input\PRES` (e.g. `1.01325` atm). Omitting it makes the Aspen Input Check flag the block **`INPUT_INCOMPLETE`** — the model still "compiles" after a run, but the saved .bkp is reported incomplete and fails a fresh open/run. Always set the block pressure.
- **FSplit**: `Input\FRAC\RREC`=0.8 (split fraction); ports F(IN)/P(OUT) can carry several streams
- **Convergence block**: Aspen V11 automatically creates `$OLVER01` (under `\Data\Convergence\Convergence`, TEAR streams auto-detected); reading `\Data\Convergence\Convergence\$OLVER01\Output\BLKSTAT`=0 means converged
- **Recycle convergence criteria**: MOTH = RREC + PURGE exactly conserved + split ratio 0.8000 + RREC converged value within 0.1% of the initial value (initial value estimated from the 30°C saturated mother liquor)

### 17.3 Result verification (all passed)

| Item                 | Value                   | Verification                            |
| -------------------- | ----------------------- | --------------------------------------- |
| MX                   | 7966.7 kg/h             | = FEED 5001 + RREC 2965.7 ✓             |
| DIST                 | 3603.1 kg/h pure water  | D=200 kmol/h×18.015 ✓                   |
| BBOT                 | benzoic acid 262.4 kg/h | fully retained ✓                        |
| SLURRY mother liquor | benzoic acid 0.418%     | =30°C solubility 0.0042 ✓               |
| CRYST                | solid 245.18 kg/h       | =262.4−17.2 (mother liquor dissolved) ✓ |
| RREC                 | 2965.7 kg/h             | convergence deviation 0.025% ✓          |
| B1 COND/REB          | −6782/+7005 kW          | 10809 kg/h×2257 kJ/kg ✓                 |

## 18. Temperature Units and Enthalpy Reference Pitfalls (2026-08 full-flowsheet calibration conclusion)

> Consolidated unit tables (per-set node units, unit codes, conversion): **[`unit_systems.md`](unit_systems.md)** §4.

**Under the MET unit set (V11 field-verified hard evidence)**:

- Stream `Input\TEMP` = **K** (298.15=25°C); Heater/Mixer/Flash2 block `Input\TEMP` = **K**
- **The only exception: Crystallizer block `Input\TEMP` = °C** (30.0=30°C; writing 303.15 is taken as 303°C)
- Stream `Output\TEMP_OUT` echoes back the input or spec original value for **input streams/Heater outlet** (FEED=298.15 echoed, MXH=353.15 echoes the H1 spec); **Crystallizer outlet stream echoes 30.0 (i.e. 30°C, not converted to K)**; RadFrac outlets DIST/BBOT are the truly computed values (373.5/373.7 K=100.5/100.6°C ✓)
- The **gold standard** for judging whether "confusing displays" are physically correct: cross-validate with solubility/bubble point (mother liquor concentration = the 30°C value of the solubility table ⇒ the crystallizer really runs at 30°C)

**Enthalpy contamination chain (must-read for the full crystallizer flowsheet)**:

- Crystallizer + Chemistry salt balance + BENZSOL solid component ⇒ CR1 outlet stream `HMX` (cal/mol) is non-physical (a 0.42% benzoic acid aqueous solution should be −68245, field-measured −89839)
- Chain reaction: the "outlet temperature" of M1's adiabatic isenthalpic mixing is back-solved from the enthalpy equation to a **non-physical root** (mixing 25/30°C water displays 111.48); the QNET of H1/CR1 is distorted accordingly (4661/−5736 kW)
- **Not contaminated, directly usable**: material balance (all streams' MASSFLMX/MASSFRAC), RadFrac COND_DUTY/REB_DUTY (−6782/+7005 kW matching latent-heat theory), CR1 solid production (SOL_FLOW/stream CISOLID mass)
- **Alternative conventions for H1/H2/CR1 heat duty** (hand Cp calculation): H1≈+481 kW (7967 kg/h×4.09×(80−26.9)/3600), H2≈−342 kW (4364×4.0×(30−100.6)/3600), CR1≈−12 kW (245.18 kg/h→2008 mol/h×21.8 kJ/mol=43.8 MJ/h÷3600=12.2 kW crystallization heat; note kmol/h×kJ/mol must first be converted to MJ/h before ÷3600)

## 19. Troubleshooting Methodology for Multi-block Flowsheets (isolate single block → control → matrix → cross-validate; distilled from 5 rounds of benzoic acid practice, 2026-08)

> Applicable when: the flowsheet consists of several blocks, the run fails or results look suspicious (unreasonable temperature/heat duty). This section is the "how to investigate" methodology; §15 handles "engine returns instantly", §18 handles "enthalpy-contamination conclusions".

### 19.1 Single block first, integration later (the fastest path to locate a problem block)

When the full flowsheet fails **do not guess within the full flowsheet** — take each block out and run it with a simple feed:

1. **Single-block isolation experiment**: for each block build a single-block flowsheet (same feed/same property method) and see which block fails. Benzoic acid case: Flash2 25°C isothermal converged, Heater 25→80°C normal, **Mixer single-stream pure water also failed** → the problem is pinned on Mixer, unrelated to the other blocks.
2. **Control experiment to eliminate variables**: when suspecting factors such as solids/components/save procedure, do a control run with "that factor removed". Case: a single-stream pure-water Mixer without CISOLID equally `FLASH DID NOT CONVERGE` → rules out the solids suspicion; building once and running Run2 directly equally failed → rules out the "save-reopen breaks it" hypothesis.
3. **Configuration matrix to find the pattern**: run several input sets for the suspect block (different temperature combinations/property methods); if **all configurations give exactly the same output** (case: 97.0644/−71761.4462 constant), it means the output is independent of the input → strongly points to **the input value itself being misinterpreted by the system** (a unit problem), not a property/convergence problem.

**Experience**: Mixer adiabatic isenthalpic flash is extremely sensitive to input temperature — when the input is 25 K(−248°C) subcooled liquid the flash cannot iterate. For any eerie failure where "output is independent of input", the first suspicion is units.

### 19.2 Three calibration methods when unit sets are suspect (deterministic, not guesswork)

> Unit-set tables and the probe recipe: **[`unit_systems.md`](unit_systems.md)** §4 and §7.

When suspecting a node's unit is not the intuitive one, confirm with three cross-checking methods:

1. **Physical closed-loop test**: write the value you "think is correct" and see whether the output is physically reasonable. Decisive Heater test: spec=353.15 → output 353.15K=80°C, QNET=+73620 cal/s (endothermic ✓); spec=80.0 → output 80.0K=−193°C, QNET=−278001 (exothermic ✗) → **hard evidence: Heater TEMP input=K**.
2. **Control calibration script**: use pure water as a known system (Cp=4.186 kJ/kg·K known), compute the theoretical power and compare with QNET (error at the 0.3% level) → calibrates the power unit = cal/s. See `examples/calibrate_units.py`.
3. **Official bkp as reference**: open Aspen's own official example bkp (text); its stream TEMP/block B_TEMP display as °C (S12=150.5 i.e. 150°C) — the official bkp uses a non-MET unit set, which does not contradict K under MET, but can serve as a reference for "different unit sets cause display differences".

**Panorama of units under MET** (V11 field-tested, see §18 for details): stream/Heater/Mixer/Flash2 `Input\TEMP`=K; **Crystallizer block `Input\TEMP`=°C (the only exception)**; `Input\PRES`=atm/bar (the values are approximately equal at atmospheric pressure); `QNET`/`QCALC`/`HMX_FLOW`=cal/s.

### 19.3 Cross-validation gold standard (distinguishing "confusing display" vs "physical error")

When the flowsheet runs but the output temperature/heat duty looks unreasonable, **do not judge it wrong by intuition**; cross-validate with four independent physical references:

| Verification means                 | Procedure                                                               | Case                                                                                                                                                  |
| ---------------------------------- | ----------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Solubility cross-validation**    | Crystallizer outlet mother liquor concentration vs the solubility table | Mother liquor 0.418% = 30°C solubility 0.0042 ⇒ the crystallizer really runs at 30°C (even though TEMP_OUT shows "30.0" not converted to K)           |
| **Bubble-point cross-validation**  | RadFrac outlet temperature vs the atmospheric bubble point              | DIST=373.5K=100.5°C reasonable for pure water ✓                                                                                                       |
| **Enthalpy-balance check**         | Isenthalpic block (Mixer) inlet/outlet enthalpy flow ΣH·M comparison    | FEED+RREC input enthalpy −3.29155e10 ≈ MX output −3.29141e10 cal/h (difference 0.004%) ⇒ energy conservation holds, isenthalpic mixing itself is fine |
| **Overall material-balance check** | Material closure of each block across the full flowsheet                | MX=FEED+RREC exactly equal, MOTH=RREC+PURGE exactly conserved                                                                                         |

**Conclusion pattern**: when "abnormal temperature display" and "physical references match" coexist → it is a **display/unit-conversion problem** (Aspen echoing the spec value), not a simulation error; when the physical references also do not match → only then is it a real simulation error.

### 19.4 Enthalpy-contamination discrimination: which data are trustworthy and which are not (operationalizing the §18 conclusion)

Chemistry salt balance + solid components make the crystallizer outlet stream molar enthalpy compute to a non-physical value (−89839 vs the theoretical −68245 cal/mol), and this chain-contaminates the temperature back-solved from the downstream Mixer's isenthalpic equation and the QNET of H1/CR1. **Checklist before/after contamination**:

- ✅ **Trustworthy**: material balance of all streams (MASSFLMX/MASSFRAC), RadFrac COND_DUTY/REB_DUTY (matching latent-heat theory), crystallizer solid production, CFuge splitting, FSplit split ratio, convergence-block status
- ❌ **Not trustworthy**: the `HMX`/`HMX_MASS` of salt-balance-contaminated streams, the Mixer outlet temperature back-solved from the isenthalpic equation (a non-physical root), the QNET of downstream Heater/Crystallizer
- 🔧 **Alternative conventions**: compute heat duty by hand with Cp (H≈m·Cp·ΔT/3600 kW; for crystallization heat compute kJ/h first then ÷3600 — the intermediate of kmol/h×kJ/mol is at the MJ/h level, easy to miss the 3600)

### 19.5 The three essentials of recycle convergence (must-check for full flowsheets with tear streams)

1. **Tear-stream initial value**: estimate from the equilibrium at the convergence temperature (case: 30°C saturated mother liquor ≈2950 kg/h water + 12.4 kg/h solute); a good initial value converges in one pass with a deviation <0.1%;
2. **Convergence block**: V11 automatically creates `$OLVER01` (under `\Data\Convergence\Convergence`, TEAR auto-detected), **no manual creation needed** (COM Elements.Add fails); reading `Output\BLKSTAT`=0 means converged;
3. **Triple criteria**: exact material conservation (MOTH=RREC+PURGE) + exact split ratio (0.8000) + tear-stream converged value within 0.1% of the initial value — all three satisfied simultaneously counts as the recycle truly closed.

**Matching reusable template**: `examples/v11_crystallizer_recycle_flowsheet.py` (crystallizer four essentials + full-process recycle, three-stage build_com → inject → run_final, converges in about 13 s).

## 33. Tear Streams and Assignment (2026-10 added)

> Tear streams cut a recycle loop open, letting the sequential-modular solver iterate block by block until the loop closes and converges. **Aspen Plus V11 automatically detects tear streams and automatically creates the convergence block `$OLVER01`**, but you can also take over control: **manually specify which streams are torn (tear streams) + assign them initial values / specify the tear method (assignment)**. This is exactly the topic of the course "Tear Streams and Assignment". The capability in this section builds on the recycle-convergence practice of §19.5/§30/§31.  
> Companion offline port table: `references/block_ports.json` (52 block types → port-name arrays).

### 33.1 Two layers of control: tear method vs convergence block

- **Tear method (controls how tear streams are iterated)**: path `\Data\Convergence\Conv-Options\Input\TEAR_METHOD`, options `WEGSTEIN`(default) / `DIRECT` / `BROYDEN` / `NEWTON`; companion limits `WEG_MAXIT`(30) / `BR_MAXIT`(30) / `TOL`(1e-4). When Wegstein oscillates, switch to `BROYDEN` and raise `BR_MAXIT` to 100 (details in §30.1, globally valid).
- **Convergence block (the home of tear streams)**: after the first `Run2()` Aspen automatically creates `$OLVER01` under `\Data\Convergence\Convergence`. **You cannot manually create a convergence block with `Elements.Add`** (it fails, §17.2) — all tear-stream management happens under the already-existing convergence block.

### 33.2 Manually specifying tear streams

After `$OLVER01` exists (after the first `Run2`), enter its tear table and add a row:

```python
solver = r"\Data\Convergence\Convergence\$OLVER01\Input\TEARS"
tears = tree.FindNode(solver).Elements
tears.InsertRow(0, 0)                 # add a new empty tear row
tears.SetLabel(0, 0, False, "RREC")   # label this row as a stream name = specify that stream as torn
```

- Each row is a stream ID; labeling it means "specify this stream as a tear stream".
- ⚠️ **v3.5.0 correction — verify this path before depending on it.** On V11.0 this session, `\Data\Convergence\Convergence\$OLVER01\Input` had **no children at all** (`Elements.Count == 0`), on both a freshly built minimal recycle and a multi-loop industrial example; the recycle converged to `ROWSTAT3=0` with **zero tear rows anywhere under `\Input`**. The tear specification now lives in a **separate global object**, `\Data\Convergence\Tear\Input` (`{COMPS, STATE, TOL, TRACE}`) — **whose fields are read-only via COM** (`AE_UNDERSPEC`). See **§40.0** and **§40.2(b)**. Treat the snippet above as "the historical route": probe your own build first, and take over tearing in the GUI or by `.bkp` surgery if `\Input` is absent.
- **Take over control**: to clear Aspen's automatic tearing and force your own tear set → first `tears.Remove(i)` to delete the automatic rows, then `InsertRow` + `SetLabel` your chosen streams.
- ⚠️ **You must run `Run2` once first to materialize `$OLVER01`**; before that `\Data\Convergence\Convergence` is empty (§1.10/§17.2). The order for taking over control on a brand-new flowsheet: build flowsheet → `Run2` (automatic) → add tear rows → `Run2` again.

### 33.3 Assigning initial values to tear streams (assignment, two reliable paths)

**Path A — write the stream Input directly (preferred, equivalent to the §19.5 practice, the most reliable)**. Aspen treats a stream's Input (TEMP/PRES/component flows) as that tear stream's **initial guess**. Write before the first `Run2`:

```python
def set_tear_estimate(tree, s, temp_k, pres_atm, flows_mole):
    """Assign an initial value to a tear stream: write that stream's Input directly (MET unit set)."""
    setval(tree, r"\Data\Streams\%s\Input\TEMP\MIXED" % s, temp_k)
    setval(tree, r"\Data\Streams\%s\Input\PRES\MIXED" % s, pres_atm)
    for cid, f in flows_mole.items():
        setval(tree, r"\Data\Streams\%s\Input\FLOW\MIXED\%s" % (s, cid), f)
```

A good initial value (e.g. 30°C saturated mother liquor ≈ 2950 kg/h H2O + 12.4 kg/h solute) converges in one pass; a bad/zero initial value → the tear stream collapses to 0 and the loop is underfed (§30/§19.5). This is the most reliable "assignment" path, **without needing to access the convergence-block nodes**.

**Path B — the built-in estimate subtable of a tear row (optional, verify on your version)**. Aspen also stores an explicit estimate subtable under each tear row:

```
\Data\Convergence\Convergence\$OLVER01\Input\TEARS\{i}\ESTIMATE   (TEMP / PRES / {comp})
\Data\Convergence\Convergence\$OLVER01\Input\TEARS\{i}\METHOD     (method override for that tear stream)
```

The node shape follows the Aspen data tree; before depending on it, verify the exact child node names on your installed version with `common_aspen.dump_node`. Path A already covers 95% of scenarios.

### 33.4 Assigning tear streams to convergence blocks (multiple convergence blocks)

When the flowsheet needs multiple convergence blocks (e.g. nested loops), **COM does not support manually creating a convergence block** (`Elements.Add` fails). A viable approach: after Aspen automatically creates the blocks, edit each convergence block's `TEARS` table to move a stream from `$OLVER01`'s tear set to another block's tear set (advanced usage); for most recycle problems a single `$OLVER01` + good initial values suffices. Path B's per-tear `METHOD` override lets an individual tear stream use a method different from the global `TEAR_METHOD`.

### 33.5 Reading tear convergence (criteria)

- **Official loop-convergence criterion**: `\Data\Convergence\Convergence\{solver}\Output\ROWSTAT3` (0=converged; more accurate than the per-block `BLKSTAT`, §30.1). ⚠️ **v3.5.0: `ROWSTAT3` is polymorphic — compare loosely (`row in (0, "OK")`).** Measured this session on one flowsheet: `$OLVER01\Output\ROWSTAT3 == 0` (int) while `$OLVER02\Output\ROWSTAT3 == 'OK'` (string), both converged. A strict `== 0` test misreads a converged loop. See §40.0/§40.1.2.
- ⚠️ **Enumerate the convergence blocks; never hard-code `$OLVER01`.** `\Data\Convergence\Convergence` can hold several blocks — the auto tear solvers (`$OLVERxx`) *plus* block-level convergence blocks (named after their block or user-named, e.g. `HX-202`, `INNER`). The latter expose a 26-field `Input` (per-loop `MAXIT`/`TOL`/`WAIT`/`QMIN`/`QMAX` …) while `$OLVERxx\Input` is empty (§40.1.2).
- Iteration-history trend: `\Data\Convergence\Convergence\{solver}\Output\ERR_TOL2` (per element, should trend to zero).
- Tear-stream converged value vs your initial value: read that stream's `Output` after the run; converged value ≈ initial value (within tolerance) means the loop is self-consistent.
- Global cleanliness flag: `\Data\Results Summary\Run-Status\Output\CVSTAT == 0` (§1.9) and `$OLVER01 BLKSTAT == 0`.

### 33.6 Practical recipe (manual tearing + assignment on a recycle loop)

1. Build the flowsheet (with a recycle stream, e.g. `RREC`).
2. Use Path A to write a physically reasonable initial value into `RREC`'s Input.
3. `Run2` → Aspen creates `$OLVER01` and automatically tears `RREC`.
4. (Optional) Take over control: open `$OLVER01\Input\TEARS`, `Remove` the automatic rows, `InsertRow`+`SetLabel("RREC")` to specify exactly which streams to tear; if needed set a per-tear `METHOD`.
5. `Run2` again → read `ROWSTAT3` / `ERR_TOL2` / stream `Output` to confirm convergence.

Template: `examples/case15_tear_stream_assignment.py` (a simple Mixer→Heater→Flash2→FSplit recycle, demonstrating automatic tearing vs manual tearing + initial-value assignment; derived per the §33 pattern, needs real-machine verification).

## 34. Deadlock Watchdog / Hard Timeout Protection (kill the process and exit the script after 10 minutes of no response, 2026-10 added)

> The most dangerous thing when driving Aspen Plus is not "computing wrong" but **deadlocking**: the script hangs forever, outputs nothing, and even Ctrl-C may not save it. §31.9 of this course recorded a real deadlock — `app.Run2()` returns, `IsRunning` is always False, yet `apmain.exe` stays alive, all `Output` is None, with zero errors and zero dialogs. This section provides a **hard-timeout watchdog**: if Run2 still has not returned after N seconds (default 600s=10min), **force-kill the Aspen process and exit the whole script**. Companion `examples/case16_watchdog.py`.

### 34.1 Why a watchdog: `Run2` is a blocking COM call

- `app.Engine.Run2()` is **synchronously blocking** — after calling it the Python main thread sits inside the COM call until the engine finishes. **No Python code can run while it blocks**.
- Real deadlock scenarios (what the watchdog solves):
  1. An internal engine infinite loop / convergence block deadlock (e.g. the block-level `TRUE-COMPS=YES` conflict in §31.9 combined with a specified stage efficiency);
  2. A hidden modal dialog **not suppressed by `SuppressDialogs`** pops up (the GUI hangs waiting for confirmation);
  3. The process crashes into a "half-dead" state (`apmain.exe` alive but the engine not advancing).
- **The existing `run_and_wait` (§7) timeout only handles "soft hangs"**: it first calls `app.Engine.Run2()` (if that really deadlocks it never returns), then polls `IsRunning`. So once `Run2` itself does not return, `run_and_wait` hangs with it — it **cannot save a real deadlock**.

### 34.2 Mechanism: watchdog thread + `taskkill` + `os._exit`

```python
from common_aspen import run_with_watchdog, kill_aspen

# default 600s (10 minutes). Run2 returns normally within 600s -> the watchdog is cancelled, continue safely;
# still deadlocked beyond 600s -> the watchdog taskkills apmain.exe/AspenPlus.exe + os._exit(1) force-quit.
run_with_watchdog(app, timeout=600)
```

Internal implementation key points (`common_aspen.py`, provided with this skill):

- **The watchdog thread starts before calling `Run2`** and does only two things: `_done.wait(timeout)` timing + `kill_aspen()` and `os._exit(1)` on timeout. **It touches no COM objects**, so there is no STA/MTA apartment problem (no `CoInitialize`/marshal needed).
- **Why `os._exit(1)` instead of `sys.exit()`**: the main thread is stuck in the COM call, so the `SystemExit` thrown by `sys.exit()` never gets a chance to be caught by the main thread, and the watchdog thread calling `sys.exit()` itself cannot terminate the deadlocked main thread. **Only `os._exit` can immediately kill the entire interpreter process**, thereby uprooting the deadlocked Python + orphaned Aspen.
- **Extra soft-hang fallback**: for the case where `Run2` returned but `IsRunning` is still always True (the engine did not really stop), give another 30s; if it still does not finish, likewise kill the process + `os._exit`.
- `os._exit` **skips all cleanup** (files not flushed, `__exit__` not run, `atexit` not called) — in a deadlock scenario this is exactly the desired "immediate break", but it means that when the watchdog fires you **will not get any run results**, only a guarantee that the process exits cleanly and the machine is not tied up.

### 34.3 `kill_aspen()`: details and precision of killing the process

```python
kill_aspen(proc_names=("apmain.exe", "AspenPlus.exe"))   # kill all same-named processes by image name
```

- By default it kills by image name `taskkill /F /IM apmain.exe` (engine main process) + `AspenPlus.exe` (GUI host). **This kills all same-named Aspen Plus processes on the machine** — fine when the automation exclusively owns the machine; if you also have another Aspen GUI open, use precise PID killing instead.
- **Precise PID killing (recommended for a development machine)**: after `connect()` and before Run2, record this instance's PID, and on timeout kill only it. The reliable way to get the PID across COM is to run Aspen in a **child process** (`subprocess.Popen` gives `pid`), and have the parent process watchdog do a tree-level `subprocess` kill + a separate `taskkill` of that PID on timeout. This skill's `run_with_watchdog` defaults to "kill all by image name" for simplicity; wrap it in a child process yourself when precision is needed (§13.4 already has reusable hygiene operations `tasklist | grep -i aspen` / `taskkill /F /PID <pid>`).
- Returns the list of successfully killed process names, convenient for logging.

### 34.4 Usage and recommendations

- **Use `run_with_watchdog` instead of `run_and_wait` by default**: wrap every place that runs `Run2`, and you automatically get real-deadlock protection. Keep `run_and_wait` only when you are certain a deadlock is impossible and need to continue reading partial results after a soft hang.
- **What timeout to use**: a simple system (the methanol–water reference case, 20-stage RadFrac + one Design Spec) solves in **a few seconds** — measured **3.1 s** for the spec solve in v3.8.0; a complex full flowsheet (with recycles/reactors) may take several minutes. **The default 600s (10min) is a safe lower bound**; if you know a case takes very long, raise it to `timeout=1800` etc., but **do not leave it unbounded** — unbounded equals no protection.
- **Recycle/multi-case batch runs**: `connect()` a new instance before each case (see §13.4 `DispatchEx` + `Quit()` after + sleep 8s), and wrap each `Run2` individually with `run_with_watchdog`; a deadlock in one case only kills that one Aspen + exits that one script, and does not drag down the whole batch (the batch script calls each case with `subprocess` in the outer layer and decides on retry by return code).
- **Monitoring/retry**: the watchdog firing = the process exiting with `os._exit(1)`; the outer batch script detecting a nonzero return code can log it + skip to the next case or retry (first change the initial values/convergence parameters).

Template: `examples/case16_watchdog.py` (a minimal WATER+ETHANOL→Flash2 flowsheet, demonstrating the normal path of `run_with_watchdog(app, timeout=600)`; the end of the file appends a commented snippet on "how to temporarily lower the timeout to verify the watchdog fires").

## 35. Same-session Parameter-tuning Iteration (direct RadFrac simulation to hit targets, v3.1.0 new default path)

> Positioning: the **default way to "hit the target"**. Since v3.1.0, Model Analysis Tools such as Design-Spec/Sensitivity/Optimization/Constraint are not enabled unless the user explicitly requests them (§9/§25 become opt-in). For targets such as distillation-column purity and recovery, the default is to achieve them by "**direct RadFrac simulation + Python-side parameter tuning**": iterate within the same COM session with "change input → `Reinit` → `Run2` → read results", each iteration taking only a few seconds — saving the ~13 s cost of restarting Aspen, as well as the configuration and troubleshooting complexity of DS/sensitivity convergence blocks.

### 35.1 Iteration skeleton (`app.Reinit()` is a call verified by case10a/b/c)

```python
# after the first Run2 completes, do not exit the session and do not rebuild the flowsheet; tune and recompute directly:
setval(tree, b2 + r"\BASIS_D", new_D)     # or BASIS_RR / NSTAGE / FEED_STAGE\FEED
app.Reinit()                              # reset run state (verified by case10a/b/c)
run_with_watchdog(app, timeout=600)       # §34 watchdog still wraps each Run2
w = val(tree, r"\Data\Streams\DIST\Output\MASSFRAC\MIXED\ETHANOL")
```

### 35.2 Initial values and tuning direction (together with the §9 material-balance iron rule)

- **Use the material-balance solution D* for the initial value of D**: for a top light-component target mass fraction w_D, D*(kmol/h) ≈ F_light(kg/h)/(w_D·MW_light); **pin D, do not let Aspen solve freely** (same as §9 item 1).
- **Tuning direction**: insufficient top light-component purity → RR↑ or D↓; insufficient bottoms heavy-component purity → RR↑ or D↑; both sides insufficient simultaneously → N↑ (after changing `NSTAGE`, adjust `FEED_STAGE` in sync per the `FEED_LOCATN` of §26).
- **Python-side bisection/secant**: construct the error e(D)=w(D)−w_target from the target mass fraction; w is monotonic and nearly linear in D over a narrow interval, usually converging in **2–4 iterations**; a tolerance of 1e-3 (mass fraction) is sufficient.
- **Fix structural parameters before the first run where possible** (N/feed stage can be estimated with the DSTWU shortcut, §26; DSTWU is not a Model Analysis Tool and is not subject to the opt-in restriction); repeatedly changing structure is less stable than changing D/RR.
- After each iteration judge `BLKSTAT`/`CVSTAT`/`PER_ERROR` as usual (§1.9); if a recompute fails, first roll back to the previous parameter set then diagnose (§15/§19).

### 35.3 Efficiency points (v3.1.0 speed-up conventions)

- **One script, one session**: the full flowsheet connects once and Quits once (connect+Quit ≈13 s each), and all iterations stay inside the session.
- **Nearest template + read sections on demand**: before writing code, read only the subsections directly relevant to this task (the basic chain §1–§8 + the corresponding section), and copy the nearest verified template wholesale, changing parameters.
- **Concise output**: keep only "target-hit verdict + key stream table + BLKSTAT/CVSTAT/PER_ERROR + material-balance error" in the results; deliver a four-part concise table in chat by default (task/method/result/check), and generate a detailed report file only when the user explicitly asks.

(Pattern source: the `Reinit` call is real-machine-verified by case10a/b/c; the bisection/secant iteration is general numerical practice, please verify one round on your machine the first time you use it.)

---

## 38. Convergence Rescue: a Trending-but-Unconverged Loop (raise the cap, then replace the tear stream) (2026-10 v3.4.0 field-verified)

> Positioning: the loop is **clearly heading for convergence but runs out of iterations**. Read `ERR_TOL2` / `ERR_TOL` on the convergence block: the elements are either **monotonically decreasing** toward zero, or **oscillating with a shrinking envelope** (`WEGSTEIN` "hunting" — an overshoot either side of the fixed point with the steps getting smaller). Neither is divergence. Two complementary levers, always in this order:
> 1. **Raise the iteration cap to 200** (all tear methods) — the single cheapest fix, no modelling change, no risk. Do it first.
> 2. **Replace the tear stream** — take the tear stream's *converged-so-far* simulation `Output` and write it back into that stream's `Input`, then re-run. This restarts the loop from a much better initial guess (the §33.3 assignment done *with real engine data* instead of an engineering estimate), which typically cuts the remaining iterations by 3–10×.
>
> Both levers are pure COM knobs/read-write — no bkp surgery, no Model Analysis Tools, so they stay inside the v3.1.0 "optimizable without opt-in" policy. Companion template: `examples/case18_convergence_rescue.py`.

### 38.1 First: confirm it is "trending", not "diverging" (read the trend, don't guess)

Before touching anything, classify the failure. The tear-loop history lives on the convergence block.

> **Codified helper:** `detect_trending(tree)` (in `common_aspen`) reads every solver's `CVSTAT` / `ROWSTAT3` / `TOT_ITER` and returns `{"trending": bool, "divergent": bool, "solvers": [...]}`. It reports `trending=True` exactly when a solver is non-converged **and** stopped at the iteration cap — the precise signal to call `set_all_iter_caps(200)` before the next `Run2`. Use it instead of hand-reading `ERR_TOL2` when you only need the go/no-go decision.

```python
solver = find_solver(tree)                       # e.g. "$OLVER01" (§33.1)
base   = r"\Data\Convergence\Convergence\%s\Output" % solver
err2   = [getval(tree, base + r"\ERR_TOL2\%d" % i) for i in range(...)]   # list node: one value per element
```

| Symptom on `ERR_TOL2` | Meaning | Action |
|---|---|---|
| Elements **fall monotonically** toward `TOL`, run stops at `TOT_ITER` ≈ `*_MAXIT` | **Monotone trending** — the loop would converge given more passes | §38.2 (raise cap) → §38.3 (replace) |
| Elements **oscillate with a shrinking envelope** (both signs, magnitude decreasing) | **Wegstein hunting** — quasi-Newton step too aggressive for this loop | §38.2 (raise cap, `WEG_MAXIT`) → optionally `TEAR_METHOD=BROYDEN` (§30.1) → §38.3 |
| Elements **flat**, or **oscillating with a growing/constant envelope**, or a stream flow goes `≤0` | **Divergent / not a trending loop** | **Do not** just raise the cap. Go back to §19.5 / §30: initial values, RadFrac spec policy ("pin the bottom, float the top"), RStoic `EXTENT`, `DAMPING=SEVERE`, a better tear set. Raising the cap only wastes wall-clock. |

- **`TOT_ITER` vs the cap** is the tell: if the run stopped *because it hit the cap* (not because of an error), the cap is the binding constraint — that alone justifies §38.2.
- `ERR_TOL` is the aggregate error; `ERR_TOL2` is the per-element vector. Judge the **shape** of `ERR_TOL2`, never one single number.
- ⚠️ Do not confuse "trending but capped" with §1.11 ("engine never finishes, all results `None`, `CVSTAT` node absent") — the latter is an **input conflict**, and here the run *did* return output with a nonzero `ERR_TOL2`. Also do not confuse it with `BLKSTAT=2` (a real block failure): a trending-but-unconverged loop usually reports `BLKSTAT=1` (results produced, with a warning) or `ROWSTAT3≠0` while every block has output (§30.1, §1.1).

### 38.2 Lever 1 — raise the iteration cap to 200 (all algorithms, one call)

The cap lives in the **global** `Conv-Options` node (not on `$OLVER01`, which has no `Input` node — §1.10 / errors §1.10), **plus** the per-block `MAXIT` of every block-level convergence block, every RadFrac block's `MAXOL`/`MAXIL`/`LL_MAXIT`/`RS_MAXIT`, the EO-mode `MAXIT`, and every block's `FLASH_MAXIT`. One call (`set_all_iter_caps`) pins **all** of them — whichever `TEAR_METHOD` / solver you end up using is already covered:

> **Rule — one shot, never a ramp.** The 2026-10 feedback: when a loop is *trending*, pin every cap to **200 at once** via `apply_trending_rescue(tree)`. Do **not** raise the cap gradually (30 → 50 → 100 → 200 across runs) — the loop either converges with the higher cap or it does not; a ramp burns runs and implies a stepwise dependency that does not exist. `set_all_iter_caps` writes the full cap matrix in a single call.

> **Rule — the write is now self-verifying (fixes the old '写入容易出错').** `set_all_iter_caps` (and therefore `apply_trending_rescue`) returns a report dict `{set, absent, rejected, clamped, total_set}`. Every write is read back; a node that was missing goes to `absent`, a write Aspen rejected goes to `rejected` (with the COM error text), and a value Aspen clamped (e.g. RadFrac `MAXIL` 200 → 50, `LL_MAXIT` 200 → 100 — Aspen hard ceilings) goes to `clamped` with `{requested, actual}`. Assert `not report["rejected"]` after the call so a silent failure can never slip through.

```python
from common_aspen import apply_trending_rescue   # §38.2 — the ONLY convergence-cap rescue entry point

# ONE SHOT, NO RAMP. When the loop is trending (would converge given more passes),
# pin EVERY cap to 200 AT ONCE. Do NOT step the cap up gradually (30->50->100->200) —
# that wastes runs and misleads the reader into thinking the loop needed the ramp.
res = apply_trending_rescue(tree, 200)
if res["trending"]:
    # res["report"] is the verification record: set / absent / rejected / clamped.
    # A failed cap can never pass unnoticed — that was the old '写入容易出错' bug.
    assert not res["report"]["rejected"], res["report"]["rejected"]
    # then re-run; re-pin this BEFORE every Run2 on a reloaded tree
    # (Export / InitFromFile resets it, exactly like DAMPING=SEVERE)

# --- low-level building blocks (only if you need them directly) ---
# from common_aspen import detect_trending, set_all_iter_caps
# diag = detect_trending(tree)              # reads CVSTAT/ROWSTAT3/TOT_ITER + global Run-Status
# report = set_all_iter_caps(tree, 200)     # writes EVERY cap to 200, returns the audit dict
```

Cap matrix — every node `set_all_iter_caps` writes, the algorithm / object it governs, and the value it sets (default `cap=200`, clamped to Aspen's legal ceiling):

| Node (path) | Algorithm / object | Written value |
|---|---|---|
| `Conv-Options\Input\WEG_MAXIT` | Wegstein tear loop | 200 |
| `Conv-Options\Input\BR_MAXIT` | Broyden tear loop | 200 |
| `Conv-Options\Input\NEW_MAXIT` | Newton tear loop | 200 |
| `Conv-Options\Input\SEC_MAXIT` | Secant (design-spec) loop | 200 |
| `Conv-Options\Input\DIR_MAXIT` | Direct tear loop | 200 |
| `Conv-Options\Input\SQP_MAXIT` | SQP optimiser | 200 |
| `Conv-Options\Input\BOBY_MAXIT` | BOBYDEN | 200 |
| `Convergence\<block>\Input\MAXIT` | block-level convergence block (named, not `$OLVERxx`) | 200 |
| `Blocks\<blk>\Input\MAXOL` | RadFrac | min(200, 200) = 200 |
| `Blocks\<blk>\Input\RS_MAXIT` | RadFrac | min(200, 200) = 200 |
| `Blocks\<blk>\Input\MAXIL` | RadFrac | min(200, 50) = **50** (legal ceiling) |
| `Blocks\<blk>\Input\LL_MAXIT` | RadFrac | min(200, 100) = **100** (legal ceiling) |
| `EO-Conv-Options\Input\MAXIT` | equation-oriented mode | 200 |
| `Blocks\<blk>\Input\FLASH_MAXIT` | every block with a flash | min(200, 200) = 200 |

> `set_iter_caps` is kept as a backward-compatible alias of `set_all_iter_caps` (case18 / case20 still work unchanged). The full source of both helpers is in `examples/common_aspen.py`.

**Verified end-to-end in `examples/case24_iter_caps_unified.py`** (recycle + binary RadFrac + Design-Spec; every cap family read back at 200, and the `detect_trending` gate drives a starve(cap=1)→`trending=True`→`set_all_iter_caps(200)`→`converged` rescue loop). Reuse that script as the canonical demonstration of the §38.2 strategy.

- **Why 200 and not 1000**: V11 accepts the write, but the global tear caps are effectively bounded at **200** (same family as the RadFrac block caps `MAXOL≤200` / `RS_MAXIT≤200`, errors §1.6). Going beyond 200 buys nothing and misleads a later reader into thinking the cap is higher than it is. `BOBY_MAXIT` (Boyden) defaults to 1000 and is not a tear cap — clamp it to 200 too for consistency, or leave it.
- **Pair it with the §1.10 warning-killer** when the only thing left is a residual tolerance warning: `TOL=1e-2` + `WEG_MAXIT=200`. The measured PO/SM result (errors §1.10) was `CVSTAT=0, PER_ERROR=0` with **unchanged** purity (PO 99.929 % / STY 99.787 %) — relaxing `TOL` is *not* "cheating the answer" when the product values are already stable; it is removing a cosmetic warning.
- ⚠️ **`Export` / `InitFromFile` resets these knobs** (errors §1.2/§1.10): re-pin `set_iter_caps(tree)` **before every `Run2()`** on a reloaded tree, exactly like `DAMPING=SEVERE`.
- If you also switch to Broyden (recommended when Wegstein hunts, §30.1), keep `TEAR_METHOD` and `BR_MAXIT` together — and remember changing `TEAR_METHOD` makes the convergence block **rename** itself (`$OLVER01`→`$OLVER03`, errors §1.10), so re-discover the solver name with `find_solver()` after the switch, never hard-code `$OLVER01`.

### 38.3 Lever 2 — replace the tear stream (copy the simulated result into the input)

This is the "撕裂流股复制" strategy: after a (partially converged) run, the tear stream's `Output` already carries a physically consistent T / P / composition. Writing that back into the **same stream's `Input`** gives Aspen a near-exact restart guess — the loop then closes in a handful of passes instead of dozens. It is exactly §33.3 Path A, but the estimate comes from the engine rather than from engineering judgement.

```python
def replace_tear_from_result(tree, solver, comps, sub="MIXED", verbose=True):
    """REPLACE strategy: for every tear stream on `solver`, copy its current Output
    (T, P, per-component molar flow) into its own Input, so the next Run2 starts from
    the partially-converged state instead of the original estimate.

    Returns {stream: {"T_K":..., "P_atm":..., "flows": {...}}} of what was written.
    """
    tears = tree.FindNode(r"\Data\Convergence\Convergence\%s\Input\TEARS" % solver)
    names = []
    try:
        els, cnt = tears.Elements, tears.Elements.Count
        for i in range(cnt):
            try:
                nm = els(i).Name          # each row is a stream id (a tear stream)
            except Exception:
                nm = None
            if nm:
                names.append(nm)
    except Exception:
        pass
    if not names:                          # fall back: read the solver's own stream list
        names = read_solver_streams(tree, solver)

    written = {}
    for s in names:
        o = r"\Data\Streams\%s\Output" % s
        i = r"\Data\Streams\%s\Input" % s
        T = getval(tree, o + r"\TEMP_OUT\%s" % sub)     # K
        P = getval(tree, o + r"\PRES_OUT\%s" % sub)     # atm
        if T is not None:
            setval(tree, i + r"\TEMP\%s" % sub, T)
        if P is not None:
            setval(tree, i + r"\PRES\%s" % sub, P)
        flows = {}
        for c in comps:
            f = getval(tree, o + r"\MOLEFLOW\%s\%s" % (sub, c))     # kmol/h
            if f is not None:
                flows[c] = f
                setval(tree, i + r"\FLOW\%s\%s" % (sub, c), f)
        written[s] = {"T_K": T, "P_atm": P, "flows": flows}
        if verbose:
            print("  replace tear %-8s T=%.2fK P=%.4fatm %s" % (s, T or 0.0, P or 0.0, flows))
    return written
```

Iron rules for the replacement:

1. **Read from `Output`, write to `Input`, same stream, same substream (`MIXED`)** — `Output\TEMP_OUT\MIXED` / `Output\PRES_OUT\MIXED` / `Output\MOLEFLOW\MIXED\{comp}` → `Input\TEMP\MIXED` / `Input\PRES\MIXED` / `Input\FLOW\MIXED\{comp}` (§8 / §30.4). Note the **asymmetry**: the readable node is `TEMP_OUT`, the writable one is plain `TEMP` — do not write `Input\TEMP_OUT` (that node does not exist).
2. **Use mole flow, and keep the stream's own `FLOW\MIXED` BASIS** — the default is `MOLE-FLOW` (§30.4), so `MOLEFLOW`→`FLOW` is a unit-consistent copy. If you (or an upstream template) changed `BASIS` to a mass basis, copy `MASSFLOW`→`FLOW` instead; **never** mix a mass value into a mole-basis field. Never touch the `FLOWBASE`/`BASIS` leaf nodes (§30.4 → `AE_UNDERSPEC`).
3. **Copy component by component, in the document's own component order** (`comps` must be the doc's `Input\TYPE` order) — a mismatched order silently scrambles the composition.
4. **Only `Input` is reset by `Export`/`InitFromFile`** (§17: block/reaction settings survive, stream Input is dropped). So the replacement must be re-applied after every reload, before running.
5. **Loop it, don't do it once**: the standard rescue is a short driver that (a) pins the caps, (b) runs, (c) checks `ROWSTAT3`, (d) if not converged but error is shrinking, replaces the tear stream and repeats — a bounded number of rounds (3–5 is plenty; see §38.4). Each extra round costs one run but saves many iterations.
6. **This is not §30's "steady-state loop-breaking"**: loop-breaking *freezes* the recycle at a fixed external value and settles the flowsheet around it (a modelling substitution). Replacement *re-seeds* the tear variable and lets the loop converge normally. Use replacement first — it preserves the real recycle; only fall back to loop-breaking if the loop has a genuinely bad attractor (§30.2).

### 38.4 The combined rescue driver (raise the cap → run → replace → re-run)

```python
def converge_with_rescue(app, tree, solver, comps, max_rounds=4, timeout=600):
    """Bounded rescue loop for a trending-but-unconverged tear loop.
    Round 0: caps -> run.  If still not converged: replace the tear stream -> run, ...
    Stops early the moment ROWSTAT3 == 0 (loop closed). Returns the round-by-round log."""
    from common_aspen import run_with_watchdog, set_all_iter_caps   # §34: never run Run2 bare
    log = []
    for rnd in range(max_rounds):
        # §38.2 — re-pin EVERY cap to 200 in ONE shot (reload/Export resets it). This is a
        # *re-pin at the same value*, NOT a gradual ramp: the cap is always 200, never 30->50->100.
        rep = set_all_iter_caps(tree, 200)
        assert not rep["rejected"], rep["rejected"]     # self-verifying write (no '写入容易出错')
        t0 = time.time()
        run_with_watchdog(app, timeout=timeout)
        row = getval(tree, r"\Data\Convergence\Convergence\%s\Output\ROWSTAT3" % solver)
        itr = getval(tree, r"\Data\Convergence\Convergence\%s\Output\TOT_ITER" % solver)
        err = getval(tree, r"\Data\Convergence\Convergence\%s\Output\ERR_TOL" % solver)
        log.append({"round": rnd, "ROWSTAT3": row, "TOT_ITER": itr,
                    "ERR_TOL": err, "sec": round(time.time() - t0, 1)})
        print("  round %d: ROWSTAT3=%s TOT_ITER=%s ERR_TOL=%s (%.1fs)"
              % (rnd, row, itr, err, log[-1]["sec"]))
        if row == 0:
            break                                       # loop closed -- done
        replace_tear_from_result(tree, solver, comps)   # §38.3 -- better restart guess
    return log
```

- **Success criterion is `ROWSTAT3 == 0`** (§33.5 / §30.1) — the official tear-loop verdict, more reliable than per-block `BLKSTAT`. ⚠️ **v3.5.0: test it loosely — `row in (0, "OK")`.** `ROWSTAT3` came back as the int `0` for one solver and the **string `'OK'`** for another *in the same converged run* (§40.0). Also remember the driver above is written against the single auto solver; on a multi-loop flowsheet enumerate every block under `\Data\Convergence\Convergence` and drive the **block-level** ones through their own `Input` (§40.1.2).
- **Guard against a non-trending loop**: if `ERR_TOL` does not decrease across two consecutive rounds, break out and diagnose per §19.5/§30 instead of burning rounds. (The snippet above keeps the driver readable; add the two-round check in production code.)
- **Budget the wall clock**: with `run_with_watchdog(..., timeout=600)` (§34) each round is bounded. A rescue that needs more than ~4 rounds is a signal the *model* needs §30 attention, not more iterations.

### 38.5 Verification recipe (must do this)

1. Record the round-0 state: `ROWSTAT3≠0`, `TOT_ITER`, `ERR_TOL`, and the `ERR_TOL2` **shape** (monotone vs shrinking oscillation) — this is the evidence that §38 was the right tool.
2. Apply `set_iter_caps(200)`; re-run; record `TOT_ITER`.
3. If still open, apply `replace_tear_from_result`; re-run; record `TOT_ITER` and `ROWSTAT3`.
4. **The acceleration claim is only valid if the final converged stream values match the "long-run" answer** — cross-check against a run with a far looser cap or against the source `.bkp` result; if the converged composition moved materially, you converged to a *different* steady state, which is a modelling problem (§30.2), not an acceleration win.
5. Confirm cleanliness with the §1.9 authority: `\Data\Results Summary\Run-Status\Output\CVSTAT == 0` and `PER_ERROR == 0`.

### 38.6 Honest scope

- The COM surface used here (global caps, `Output`→`Input` stream copy, `ROWSTAT3`/`ERR_TOL2` readback) is the same verified surface as §30/§33; the "replace and restart" driver is standard fixed-point acceleration practice (equivalent to a one-shot Anderson/Aitken-style restart using real engine data).
- The **numeric speed-up factor is case-dependent** — it depends on how far the loop got before the cap and how nonlinear the recycle is. Verify claim (5) of §38.5 on your own case the first time; do not publish a speed-up number you did not measure.
- If the loop is genuinely *divergent* (growing envelope, negative flows), §38 will not save it — go to §30 (spec policy, tear set, `DAMPING`, RStoic `EXTENT`).

## 42. The Performance Model: invocation payload, verified waits, and what "slow" actually costs (2026-10-10 v3.7.0 — measured on V11.0)

**Why this section exists.** A user reported that after the v3.5/v3.6 update the skill had become noticeably slower to *use*. That report was correct, and the cause was **two independent costs that had been conflated**:

| | cost | triggered by | unit | fixed by |
|---|---|---|---|---|
| **invocation** | every read of `SKILL.md` (whole file into context) + the frontmatter `description` (re-injected once per skill enumeration) | every single use | bytes | making the file smaller (§42.2) |
| **runtime** | blind `time.sleep()` in the write/run path | each COM write, each run | seconds | waiting on evidence instead (§42.3) |

Fixing only the second would have left the skill feeling slow; fixing only the first would not have sped up a run. Both were addressed, and both are now guarded by offline assertions so they cannot silently regress.

### 42.1 How to measure either one without Aspen

```bash
# payload: SKILL.md bytes + description length + "did a release-note wall come back"
python check_outdirs.py                 # §6 invocation payload budget, §7 timing policy

# runtime shape: no COM write may ever be a bare InsertRow(...); time.sleep(...)
python check_templates_compile.py       # every template parses + every common_aspen import resolves
```

The runtime path is timing-testable **offline** because `common_aspen` needs no engine for `poll_until` / `table_row` / `wait_ready` — stub the table with a tiny object that flips its `Count` after N ms and you can assert the whole policy (see §42.4 for the numbers this produced).

### 42.2 The invocation payload: what actually got smaller

`SKILL.md` is the only file loaded on every invocation. Its history:

| version | `SKILL.md` | frontmatter `description` | note |
|---|---|---|---|
| v3.4.0 | 105.8 kB | 3,783 chars | baseline ("the previous version") |
| v3.6.0 | **158,169 B** | **6,920 chars** | +50 % — the regression the user felt |
| v3.7.0 | **95,465 B** (404 lines) | **1,296 chars** | −41 % vs v3.6.0; smaller than v3.4.0 |

Three moves, in order of payoff:

1. **The accumulated release-notes wall moved out verbatim** — 48,618 B of `v1.7.0 → v3.6.0` changelog sat in the middle of `SKILL.md` and was re-read on every invocation. It now lives in **`CHANGELOG.md`** (50,619 B), which is *deliberately not part of the payload*: nothing loads it unless a human opens it. `SKILL.md` keeps a 3-line current-release header and a pointer.
2. **The `description` was cut 6,920 → 1,296 chars.** It is short because it is **repeated in every skill listing**; a long one is a per-turn tax on *every* skill, not just this one. (Keep YAML in it plain — no backslashes, or the frontmatter becomes unparseable.)
3. **The five longest troubleshooting entries became "headline + pointer"** — 17,520 B → 5,280 B, with every error code, node path and trap (`(DEFINT.1)`, `(ZTSAR.41)`, `0x202042`, `CS-1`, `INTER-SIZING`, `ROWSTAT3 in (0,"OK")`, `$OLVER01`, `AE_UNDERSPEC`, `ITSTAT==4`) preserved. Detail belongs in `references/`, which is loaded *on demand*.

**Rule for the next release: do not re-inflate `SKILL.md`.** Release notes go to `CHANGELOG.md`; recipe detail goes to `references/`. The gate re-checks `SKILL.md ≤ 96 KiB`, `description ≤ 1500 chars`, that `CHANGELOG.md` exists, and that **at most one** historical release-note block remains in `SKILL.md`.

### 42.3 Verified waits: `wait on the effect`, with the cap set to the old sleep

The pre-3.7.0 module waited on the **clock**:

```python
table.InsertRow(0, 0); time.sleep(0.3)      # per component, twice
table.SetLabel(0, 0, False, cid); time.sleep(0.3)
... Engine.Run2(); time.sleep(2)            # "so the result tree can fill"
```

A 10-component build therefore paid **6 s of pure sleep**, and every run paid a flat 2 s. v3.7.0 keeps the *write sequence* byte-for-byte and replaces each sleep with a poll for the effect, **capped at exactly the old sleep**:

```python
from common_aspen import poll_until, table_row, table_fill, table_open, wait_ready

table_row(tbl, "WATER")          # InsertRow(0,0) + SetLabel(0,0,False,label), each polled, cap 0.3 s
table_fill(tbl, ["WATER", "METHANOL", ...])      # same, in bulk
table_open(tbl)                  # InsertRow only (tables written by index afterwards)
wait_ready(app, tree)            # replaces time.sleep(2) after Run2
```

The load-bearing invariant, and the reason this cannot regress a run:

```
best case  = the effect is already present  ->  ~10-50 ms per step
worst case = cap expires = EXACTLY the pre-3.7.0 sleep, never longer
```

A `cond()` that raises counts as "not yet", so a table whose state cannot be observed **degrades to the old fixed sleep** rather than hanging. `SETTLE_FLOOR = 0.3 s` is the empirical minimum the result tree needs after `Run2`; `wait_ready` sleeps that floor, then polls for `\Data\Results Summary\Run-Status\Output` (which exists only after a *successful* run) up to the old 2 s cap.

**Escape hatch for A/B work and for pinning old behaviour:**

```bash
ASPEN_AUTOMATION_SAFE_WAITS=1 python case1_flash_decanter_sep.py    # verbatim pre-3.7.0 timings
```

`common_aspen.safe_waits()` reports which path is live. Every verified wait has a `_SAFE` branch that reproduces the legacy sequence literally — that is what makes the A/B in §42.4 a fair comparison.

Also changed, same principle:

- `run_and_wait()` — adaptive poll (0.1 s for the first 2 s, then 1 s) plus `wait_ready()` instead of a flat `time.sleep(2)`; on timeout/exception it does **not** probe the tree and falls back to `SETTLE_CAP`.
- `run_with_watchdog()` — same adaptive cadence, and `wait_ready()` on the way out.
- `collect_diagnostics()` — cost model. `tree_status=False` by default (the `HAP_COMPSTATUS` bitmask does not refresh after `Run2`, and `blocks[]` already carries it) and `history="auto"`, i.e. the `.his` is exported and parsed **only when the cheap channels are inconclusive** (`channels_inconclusive()` decides). The input-translation `SEVERE ERROR` class is still caught, because that is exactly the "Run-Status does not exist" case — §41.4. `report_diagnostics()` prints a `(cost) …` line saying which channels were paid for.
- `scan_tree_status()` — depth-1 over `\Data\Blocks` by default instead of a deep tree walk.

### 42.4 Measured, on a real machine: legacy vs fast

V11.0 (`D:\Aspen V11\Aspen Plus V11.0`, COM `Apwn.Document.37.0`), 2026-10-10, same machine, same interpreter (managed venv + pywin32). Each mode ran in **its own fresh Aspen session** — `Elements.Remove()` cannot clear a component table (§42.7), so an in-place A/B is impossible.

**Offline timing policy** (`perf_ab/offline_timing.py` — stubbed row tables and a stubbed engine, **no Aspen at all**; this is exactly why the policy is verifiable in the first place):

| operation (stub) | legacy | v3.7.0 | result |
|---|---|---|---|
| `add_comps`, 3 components | 1.803 s | 0.122 s | **14.8×** |
| `table_fill`, 6 components | 3.604 s | 0.244 s | **14.8×** — 41 ms/component |
| `run_and_wait`, engine busy 0.2 s | 3.001 s | 0.501 s | 6.0× |
| `wait_ready`, already ready | 2.000 s | 0.300 s | 6.7× — only the floor remains |
| `wait_ready`, never ready | 2.000 s | **2.008 s** | **cap proven**: the old flat 2 s, +8 ms of probing |
| `table_fill` 2 rows, table state unreadable | 1.201 s | 0.712 s | degrades *towards* the cap, never past it |
| `table_fill` 2 rows, `SAFE_WAITS=1` only | 1.201 s | 1.201 s | legacy path reproduced exactly |

The legacy column is the self-check, and it is the reason to trust the rest: **1.803 s and 3.604 s are exactly `n × 0.6 s`**, i.e. the two old `sleep(0.3)`s per row, so this is genuinely old-code-versus-new-code and not an artefact of the stub. The 41 ms/component fast figure is the number quoted in the summary tables above.

**End-to-end, live Aspen** (`perf_ab/harness2.py`, 20 real components, fresh session per mode):

| measurement | legacy | v3.7.0 | result |
|---|---|---|---|
| component table, 20 ids | **12.76 s** (638 ms/comp) | **1.55 s** (78 ms/comp) | **8.2× faster, 11.2 s saved**, 0 COM errors |
| resulting table | 20 rows | 20 rows | **identical** (sorted row sets equal) |
| `case1_flash_decanter_sep.py` wall | **14.0 s** | **10.7 s** | **−3.3 s (−23.9 %)** |
| `case1` results JSON | — | — | **identical at tol 1e-9**; `BLKSTAT = {F1:0, MX1:0, DEC1:0, SEP1:0}` both |

The 638 ms/component legacy figure is the sanity check that the A/B is real: it is the two 0.3 s sleeps plus COM overhead. The 78 ms/component fast figure is one `InsertRow`, one ~20 ms `Count` poll, one `SetLabel`, one label read-back. **The wall-clock saving is bounded by the sleeps actually removed** — a heavy flowsheet that spends its time inside the solver gains little from §42.3 and gains from §42.2 (payload) instead.

### 42.5 What was deliberately NOT changed

- **The COM write sequence.** Still `InsertRow(0, 0)` then `SetLabel(0, 0, False, label)` immediately, row 0 only. Changing *which* row is written, or batching inserts, would change the finished table layout and invalidate every existing recipe.
- **Session reuse.** `connect()` keeps `DispatchEx("Apwn.Document")` + `InitNew()` — a fresh instance per template. One engine start (~14-15 s cold, ~9 s warm) dwarfs every write in this document, so a template that needs several *documents* should still be one process with several `.bkp` reloads, not several processes. Do not "optimize" by attaching to a leftover GUI instance (§7).
- **Diagnostics correctness.** The cost model removes *work*, never a channel; §41's four-surface claim still holds and `test_history_parser.py` still passes 24/24.

### 42.6 The component-ID field is capped at 8 characters (found while benchmarking)

`\Data\Components\Specifications\Input\TYPE` rejects any label of **9 or more** characters:

```
(-2147352567, '发生意外。', (14, 'VASetLabel（详见errcode）',
 '值超出范围 - 必须小于 9 个字符。'))
```

Measured 2026-10-10 on four ids — `CYCLOHEXANE` (11), `ETHYLBENZENE` (13), `ACETIC-ACID` (11), `PROPYLENE` (9). The failure is at `SetLabel`, so `InsertRow` has already run and **the row stays behind as an unlabelled `#N` placeholder** — which is why the first benchmark run reported `#2, #3, #5, #7` in the final table and looked like a mismatch. Both modes produced the same placeholders (it is an input rejection, not a timing artefact).

Practical consequences:

- Use aliases of ≤ 8 chars: `WATER`, `METHANOL`, `ETHANOL`, `BENZENE`, `TOLUENE`, `ACETONE`, `CO2`, `N2`, `O2`, `H2`, `HEXANE`, `HEPTANE`, `STYRENE`, `PHENOL`, `PROPANE`, `METHANE`, `PENTANE`, `N-BUTANE`, `ETHYLENE`, `O-XYLENE`.
- The GUI accepts the long names, so a `.bkp`/`.inp` built by hand may carry them and load fine — **this is a COM-input constraint, not a databank constraint.**
- `SetLabel` does **not** validate databank membership: arbitrary ≤ 8-char strings are accepted (verified with `C0`, `C1`, `C2`). Uniqueness *is* enforced — a duplicate name raises `此 ID 或 ID 组合已经指定过了`.
- Verifying a component list is therefore worth one `assert len(cid) <= 8` before the loop, rather than discovering it four times per build.

### 42.7 `Elements.Remove()` is unusable — a component table cannot be cleared in place

```python
tbl.Remove(0)   # -> (-2147352567, '发生意外。', (2001, 'Aspen.Variable Access', '该功能尚未生效'))
```

Measured on V11.0 (2026-10-10) on the component table, on a freshly `InitNew()`-ed document. `Remove` is advertised by the type library and simply does not work here.

Consequences:

- **There is no in-place clear.** To re-use a table, start a new document (`InitNew()`) or a new instance. Any benchmark or repair loop that "removes then re-adds" will silently accumulate rows and then die on a duplicate id — exactly the trap that invalidated the first version of `perf_ab/harness.py`.
- The correct fix for a wrong component list is `tree.DeleteNode` / document reload, not `Remove`.
- Together with §42.6, an aborted `SetLabel` leaves an orphan `#N` row that you also cannot delete — so validate ids **before** writing.

### 42.8 Rules for writing new recipes

1. Never `time.sleep()` for a COM write or a run; use `poll_until` / `table_row` / `table_fill` / `table_open` / `wait_ready`, and pass a `cap` equal to the sleep you are replacing.
2. Validate component ids to ≤ 8 chars and uniqueness **before** the first `InsertRow`.
3. Do not add release notes to `SKILL.md`. `CHANGELOG.md` or `references/`.
4. When a run gets slower, decide first **which** of §42.1's two costs you are looking at.

### 42.9 Honest scope

- **Measured on V11.0 this session** (2026-10-10): both payload figures and the whole §42.4 table; the §42.6 8-char rejection on four ids; the §42.7 `Remove` failure. V14 was not available — the `VASetLabel` limit and the `Remove` behaviour are re-probe targets there, not assumptions.
- **Not established:** the exact cost split inside `case1`'s 3.3 s saving (component build, per-run settle, diagnostics). Decomposing it needs per-phase instrumentation of the template, which was out of scope.
- **Not established:** how much of the "slower to use" complaint was payload vs runtime. The payload change is deterministic and measurable; the runtime change is measured above; the *perceived* mix depends on the user's flowsheet.
- **Not established:** whether the 8-char cap is configurable (Aspen has a component-ID length setting in some versions) — the field rejected 9 chars on this build with default settings.
- **Related:** §41 (the `collect_diagnostics` cost model rests on §41.4's channel semantics), §7 (session/instance discipline), §40.9 (diagnostic depth vs cost), `errors §1.15`.
