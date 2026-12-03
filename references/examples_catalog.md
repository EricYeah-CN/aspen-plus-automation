# Aspen Plus Official Examples Library Index (Examples Library Catalog)

> This index is generated automatically by a script that scans the official Examples library (213 parsable models, 365 files in total).
> Example library location: `D:\workBuddy-skills\Examples\` (21 category directories).
> Each entry contains: property method, components, block statistics — used to quickly judge "which example is closest to my task".

## Usage (Example-First Strategy)

1. Locate the category in the table below by task domain (e.g. carbon capture → `Carbon Capture`, batch processes → `Batch Modeling`).
2. Open the corresponding category section, compare the property method and main blocks of each example, and pick the closest template.
3. Open and modify directly with this skill: `ap.open(r"<example library path>\\<category>\\<file>.bkp")`, then follow the native recipes in `com_recipes.md` (read it first) to change parameters and rerun; for reactor types use the official baseline subtraction surgery (recipes §20).
4. **Do not overwrite the example files directly**: first `ap.save()` to your own working directory, then modify.

## Property Method Quick Reference (from example library statistics)

Frequency of the global property methods actually used in the example library:

| Property method | Example count | Typical scenario |
|---|---|---|
| ELECNRTL | 27 | Electrolyte systems: amine-based carbon capture, acid gas, aqueous electrolytes |
| SRK | 25 | Hydrocarbons/gases: natural gas, syngas, reservoir fluids |
| IDEAL | 24 | Ideal systems: simple light-hydrocarbon separation, teaching examples |
| NRTL | 16 | Polar non-ideal liquids: alcohol/water, aromatics separation |
| POLYNRTL | 15 | Polymer systems |
| BK10 | 6 | Crude oil/petroleum fractions (Braun-K10) |
| UNIFAC | 4 | Polar mixtures lacking experimental data (group contribution) |
| FACT | 2 | Metallurgical/inorganic thermochemistry |
| SYSOP0 | 2 | Empirical vapor-liquid equilibrium model (water-hydrocarbon) |
| POLYSL | 2 | Polymers (Sanchez-Lacombe) |
| POLYFH | 2 | Polymers (Flory-Huggins) |
| CPA | 1 | Cubic equation of state for associating fluids |
| WILSON | 1 |  |
| BWRS | 1 |  |
| SOLIDS | 1 |  |

## Unit Operation Frequency (statistics over 213 example models)

Most frequently occurring block types (useful as a reference for "which unit operations are most common and most worth prioritizing"):

| Block type | Occurrence count |
|---|---|
| Flash2 | 418 |
| Mixer | 316 |
| Heater | 155 |
| FSplit | 103 |
| RadFrac | 94 |
| Compr | 74 |
| HeatX | 57 |
| Pump | 41 |
| Dryer | 28 |
| Hierarchy | 27 |
| RStoic | 22 |
| Dupl | 20 |
| Crusher | 19 |
| Screen | 18 |
| RPlug | 15 |
| RGibbs | 13 |
| Classifier | 13 |
| Cyclone | 12 |
| Sep | 12 |
| HXFlux | 12 |
| BatchOp | 11 |
| PetroFrac | 10 |
| RCSTR | 9 |
| RBatch | 8 |
| FabFl | 7 |

## Category Catalog

| Category | Model count | Description |
|---|---|---|
| [Batch Modeling](#batch-modeling) | 17 | Batch processes: batch distillation, batch reaction, and crystallization |
| [Biofuel](#biofuel) | 3 | Biofuels: biodiesel, corn/stover ethanol |
| [Bulk Chemical](#bulk-chemical) | 12 | Bulk chemicals: cumene, ethylene glycol, methanol, triple-effect evaporation |
| [Carbon Capture](#carbon-capture) | 31 | Carbon capture: ELECNRTL amine-based (MEA/MDEA/DEA/AMP/K2CO3, etc.) rate-based models |
| [Chemapp](#chemapp) | 3 | ChemApp thermochemical equilibrium interface |
| [EDR](#edr) | 5 | Aspen EDR detailed heat exchanger design |
| [Energy](#energy) | 3 | Energy analysis |
| [Energy Analysis](#energy-analysis) | 3 | Energy analysis (pinch, utilities) |
| [Fertilizers](#fertilizers) | 7 | Fertilizers: ammonia synthesis, urea, nitric acid |
| [Getting Started](#getting-started) | 25 | Introductory teaching examples (eight entry-level flowsheets) |
| [How To](#how-to) | 5 | Task-specific how-to guides (convergence, design specs, etc.) |
| [Metals and Minerals](#metals-and-minerals) | 3 | Metals and minerals smelting |
| [Midstream](#midstream) | 3 | Midstream oil and gas: pipelines, natural gas processing |
| [PVT Experiments](#pvt-experiments) | 30 | PVT experiments: reservoir fluid property regression |
| [Pharmaceuticals](#pharmaceuticals) | 2 | Pharmaceutical processes |
| [Plant Data](#plant-data) | 1 | Plant data fitting |
| [Polymers](#polymers) | 21 | Polymers: polymerization reactions, POLYNRTL/POLYSL property methods |
| [Power](#power) | 5 | Power generation: IGCC, coal-fired cycles |
| [Safety](#safety) | 3 | Safety: relief, overpressure scenarios |
| [Solids Modeling](#solids-modeling) | 22 | Solids handling: crushing, screening, classification, drying |
| [Upstream](#upstream) | 9 | Upstream oil and gas: downhole, separation processes |

---

## Batch Modeling

Batch processes: batch distillation, batch reaction, and crystallization.

- **`Batch Modeling/Batch Distillation/3phase.bkp`**
  0 blocks
  Main blocks: —
  Components: WATER, BUTANE, PENTANE
  Description: User-defined units set
- **`Batch Modeling/Batch Distillation/Azeotrope.bkp`**
  Property method: NRTL | 0 blocks
  Main blocks: —
  Components: WATER, BUTANOL, DECANE
  Description: User-defined units set
- **`Batch Modeling/Batch Distillation/Batch evaporator loop.bkp`**
  Property method: NRTL | 4 blocks
  Main blocks: BatchOp×1, Flash2×1, Pump×1, HeatX×1
  Components: PHENOL, HEXANOL, WATER, API
  Description: English Units for Specialty Chem Applications
- **`Batch Modeling/Batch Distillation/BenzeneMCBDCB.bkp`**
  0 blocks
  Main blocks: —
  Components: BENZENE, MCB, DCB
  Description: User-defined units set
- **`Batch Modeling/Batch Distillation/BenzeneToluene.bkp`**
  0 blocks
  Main blocks: —
  Components: BENZENE, TOLUENE, N2
  Description: User-defined units set
- **`Batch Modeling/Batch Distillation/HeptHexOct.bkp`**
  Property method: NRTL | 0 blocks
  Main blocks: —
  Components: HEXANE, HEPTANE, OCTANE, NITROGEN
  Description: User-defined units set
- **`Batch Modeling/Batch Distillation/Inverted batch distillation using RADFRAC.bkp`**
  Property method: NRTL | 4 blocks
  Main blocks: BatchOp×2, RadFrac×1, Heater×1
  Components: LIMONENE, ACN, LIMON-OX, H2O
  Description: English Units for Specialty Chem Applications
- **`Batch Modeling/Batch Distillation/Multistep.bkp`**
  0 blocks
  Main blocks: —
  Components: PROPANE, BUTANE, PENTANE, HEXANE
  Description: User-defined units set
- **`Batch Modeling/Batch Distillation/Polyester adhesive batch process using RADFRAC.bkp`**
  Property method: POLYNRTL | 6 blocks
  Main blocks: BatchOp×3, RadFrac×1, FSplit×1, Transfer×1
  Components: DEG, AA, "AA(S
  Description: English Units for Specialty Chem Applications
- **`Batch Modeling/Batch Distillation/ReactiveDistillation.bkp`**
  0 blocks
  Main blocks: —
  Components: AA, EA, ETHANOL, H2O
  Description: User-defined units set
- **`Batch Modeling/Batch Distillation/RefluxVary.bkp`**
  0 blocks
  Main blocks: —
  Components: BENZENE, TOLUENE, P-XYLENE
  Description: User-defined units set
- **`Batch Modeling/Batch Distillation/SolventSwap.bkp`**
  Property method: NRTL | 0 blocks
  Main blocks: —
  Components: ETAC, IPA, N2, SOLUTE
  Description: User-defined units set
- **`Batch Modeling/Batch Distillation/WaterMethanol.bkp`**
  Property method: NRTL | 0 blocks
  Main blocks: —
  Components: METHANOL, WATER
  Description: Metric Units with C, BAR, GCAL/HR, and CUM
- **`Batch Modeling/Batch Reaction and Crystallization/Batch Polymerization Kinetic Fitting.bkp`**
  Property method: POLYNRTL | 1 blocks
  Main blocks: BatchOp×1
  Components: MPO, VAC, MEOH, POLY, VAC-SEG
  Description: User-defined units set
- **`Batch Modeling/Batch Reaction and Crystallization/Batch Reaction & Crystallization-Aspirin.apwz`**
  0 blocks | apwz archive
  Main blocks: —
  Components: AC-ANHY, SAL-ACID, ACETIC, ASPIRIN, ASPRIN-S
  Description: English Units for Pharmaceutical Applications
- **`Batch Modeling/Batch Reaction and Crystallization/Benzene Chlorination.bkp`**
  Property method: NRTL | 4 blocks
  Main blocks: BatchOp×2, Heater×1, Flash2×1
  Components: BENZ, 1CHLORB, 2CHLORB, CL2, HCL, N2
  Description: English Units for Specialty Chem Applications
- **`Batch Modeling/Batch Reaction and Crystallization/Mixed Batch-Continuous Process-Sodium Salicylate.bkp`**
  Property method: NRTL | 16 blocks
  Main blocks: Mixer×3, BatchProcess×2, BatchOp×2, Cyclone×2, Flash2×2
  Components: SA, 4HBA, PHENOL, NAOH, "NAOH(S
  Description: English Units for Specialty Chem Applications

## Biofuel

Biofuels: biodiesel, corn/stover ethanol.

- **`Biofuel/Biodiesel/Biodiesel Production from Vegetable Oil.bkp`**
  16 blocks
  Main blocks: Mixer×3, Pump×3, Heater×3, RadFrac×3, RStoic×1
  Components: PPS, MMP, PPLI, POO, PLIO, OOS, OOLI, MPLI, PP, PLI, MLI
  Description: User-defined units set based on SI
- **`Biofuel/Bioethanol from Corn Stover/corn_stover_to_ethanol.apwz`**
  Property method: NRTL | 0 blocks | apwz archive
  Main blocks: —
  Components: GLUCOSE, CELLULOS, XYLOSE, XYLAN, LIGNIN, CELLULAS, BIOMASS, ZYMO, UNKNOWN, SOLSLDS, GYPSUM, ACETATE
  Description: User-defined units set based on SI
- **`Biofuel/Bioethanol from Corn/bioethanol_from_corn.apwz`**
  Property method: NRTL | 0 blocks | apwz archive
  Main blocks: —
  Components: WATER, ETOH, CO2, GLUCOSE, STARCH, C5POLY, C6POLY, PROTINS, OIL, NFDS, XYLOSE, PROTSOL
  Description: User-defined units set based on SI

## Bulk Chemical

Bulk chemicals: cumene, ethylene glycol, methanol, triple-effect evaporation.

- **`Bulk Chemical/advchex.bkp`**
  10 blocks
  Main blocks: Heater×4, FSplit×2, Mixer×1, RStoic×1, Flash2×1
  Components: H2, N2, C1, BZ, CH, H2O
  Description: User-defined units set based on MET
- **`Bulk Chemical/cumene.bkp`**
  Property method: SRK | 3 blocks
  Main blocks: RStoic×1, Heater×1, Flash2×1
  Components: PROPYLEN, CUMENE
  Description: Metric Units with C, BAR, MMKCAL/HR, and CUM
- **`Bulk Chemical/Distillation Synthesis/ICPEbegin.bkp`**
  8 blocks
  Main blocks: Heater×4, RadFrac×2, Mixer×1, ConSep×1
  Components: ACETONE, METHANOL, CHFL, WATER, TOLUENE, ACETACID, MACETATE, BENZENE, ETHANOL, EACETATE
  Description: All streams
- **`Bulk Chemical/Distillation/3phase.bkp`**
  3 blocks
  Main blocks: Heater×1, RadFrac×1, Decanter×1
  Components: H2O, METHANOL, CAACID, MCACET
  Description: User-defined units set based on SI
- **`Bulk Chemical/Ethylene Glycol/Ethylene Glycol Plant Example.bkp`**
  Property method: CPA | 15 blocks
  Main blocks: Heater×4, RadFrac×4, Flash2×3, Mixer×2, RPlug×1
  Components: DEG, H2O, MEG, TEG, 4EG, EO
  Description: User-defined units set
- **`Bulk Chemical/mchpfd.bkp`**
  Property method: UNIFAC | 1 blocks
  Main blocks: RadFrac×1
  Components: TOLUENE, PHENOL, MCH
  Description: Metric Units with C, BAR, MMKCAL/HR, and CUM
- **`Bulk Chemical/Methanol/methanol synthesis - ici syntex quench reactor process.bkp`**
  Property method: SRK | 40 blocks
  Main blocks: Heater×9, Mixer×7, RPlug×4, Flash2×4, Compr×4
  Components: O2, H2, N2, CO, CO2, NH3, H2O, CH4, C2H6, C3H8, I-C4, N-C4
  Description: Metric Units with C, BAR, GCAL/HR, and CUM
- **`Bulk Chemical/Methanol/methanol synthesis lab reactor.bkp`**
  Property method: SRK | 3 blocks
  Main blocks: RGibbs×1, RPlug×1, Dupl×1
  Components: O2, H2, N2, CO, CO2, NH3, H2O, CH4, C2H6, C3H8, I-C4, N-C4
  Description: Metric Units with C, BAR, GCAL/HR, and CUM
- **`Bulk Chemical/Methanol/methanol synthesis-data regression.bkp`**
  Property method: SRK | 40 blocks
  Main blocks: Heater×9, Mixer×7, RPlug×4, Flash2×4, Compr×4
  Components: O2, H2, N2, CO, CO2, NH3, H2O, CH4, C2H6, C3H8, I-C4, N-C4
  Description: Metric Units with C, BAR, GCAL/HR, and CUM
- **`Bulk Chemical/Methanol/methanol synthesis-lurgi two stage process.bkp`**
  Property method: SRK | 33 blocks
  Main blocks: Heater×9, Mixer×4, Flash2×4, Compr×4, Pump×4
  Components: O2, H2, N2, CO, CO2, NH3, H2O, CH4, C2H6, C3H8, I-C4, N-C4
  Description: Metric Units with C, BAR, GCAL/HR, and CUM
- **`Bulk Chemical/pfdtut.bkp`**
  6 blocks
  Main blocks: FSplit×2, Heater×1, RStoic×1, Flash2×1, RadFrac×1
  Components: H2, N2, C1, BZ, CH
  Description: User-defined units set based on ENG
- **`Bulk Chemical/Triple-Effect Evaporator.bkp`**
  Property method: ELECNRTL | 7 blocks
  Main blocks: Flash2×3, Heater×3, Design-Spec×1
  Components: "NACL(S
  Description: Metric Units with C, BAR, GCAL/HR, and CUM

## Carbon Capture

Carbon capture: ELECNRTL amine-based (MEA/MDEA/DEA/AMP/K2CO3, etc.) rate-based models.

- **`Carbon Capture/Amines ELECNRTL/ELECNRTL_Rate_Based_AMP_Model.bkp`**
  Property method: ELECNRTL | 2 blocks
  Main blocks: RadFrac×2
  Components: AMPCOO-
  Description: User-defined units set based on SI
- **`Carbon Capture/Amines ELECNRTL/ELECNRTL_Rate_Based_DEA+MDEA_Model.bkp`**
  Property method: ELECNRTL | 1 blocks
  Main blocks: RadFrac×1
  Components: DEA, H2O, CO2, H2S, "H3O+", OH-, HCO3-, CO3-2, "DEAH+", DEACOO-, HS-, S-2
  Description: Reference
- **`Carbon Capture/Amines ELECNRTL/ELECNRTL_Rate_Based_DEA_Model.bkp`**
  Property method: ELECNRTL | 2 blocks
  Main blocks: RadFrac×2
  Components: H2O, DEA, CO2, "H3O+", OH-, HCO3-, CO3-2, "DEAH+", DEACOO-, H2S, HS-, S-2
  Description: User-defined units set
- **`Carbon Capture/Amines ELECNRTL/ELECNRTL_Rate_Based_DGA_Model.bkp`**
  Property method: ELECNRTL | 1 blocks
  Main blocks: RadFrac×1
  Components: DGA, H2O, CO2, "H3O+", OH-, HCO3-, CO3-2, "DGAH+", DGACOO-, H2S, HS-, S-2
  Description: Product streams
- **`Carbon Capture/Amines ELECNRTL/ELECNRTL_Rate_Based_DIPA_Model.bkp`**
  Property method: ELECNRTL | 1 blocks
  Main blocks: RadFrac×1
  Components: DIPA, H2O, CO2, "DIPAH+", DIPACOO-, "H3O+", OH-, HCO3-, CO3-2, H2S, HS-, S-2
  Description: All streams
- **`Carbon Capture/Amines ELECNRTL/ELECNRTL_Rate_Based_K2CO3_Model.bkp`**
  Property method: ELECNRTL | 2 blocks
  Main blocks: RadFrac×2
  Components: N2, H2O, CO2, KOH, "H3O+", OH-, HCO3-, CO3-2, "K+", H2S, HS-, S-2
  Description: User-defined units set based on SI
- **`Carbon Capture/Amines ELECNRTL/ELECNRTL_Rate_Based_MDEA_Model.bkp`**
  Property method: ELECNRTL | 1 blocks
  Main blocks: RadFrac×1
  Components: MDEA, H2O, CO2, H2S, "H3O+", OH-, HCO3-, CO3-2, HS-, S-2, "MDEAH+", CH4
  Description: All streams
- **`Carbon Capture/Amines ELECNRTL/ELECNRTL_Rate_Based_MEA+MDEA_Model.bkp`**
  Property method: ELECNRTL | 1 blocks
  Main blocks: RadFrac×1
  Components: MEA, H2O, CO2, "H3O+", OH-, HCO3-, CO3-2, "MEAH+", MEACOO-, MDEA, "MDEAH+", N2
  Description: All streams
- **`Carbon Capture/Amines ELECNRTL/ELECNRTL_Rate_Based_MEA_Model.bkp`**
  Property method: ELECNRTL | 4 blocks
  Main blocks: RadFrac×2, Heater×1, Pump×1
  Components: MEA, H2O, CO2, "H3O+", OH-, HCO3-, CO3-2, "MEAH+", MEACOO-, N2, O2, CO
  Description: User-defined units set based on SI
- **`Carbon Capture/Amines ELECNRTL/ELECNRTL_Rate_Based_NaOH_Model.bkp`**
  Property method: ELECNRTL | 1 blocks
  Main blocks: RadFrac×1
  Components: H2O, CO2, NA2CO3, "H3O+", OH-, HCO3-, CO3-2, "NA+", NAOH, N2, O2, NAHCO3
  Description: All streams
- **`Carbon Capture/Amines ELECNRTL/ELECNRTL_Rate_Based_NH3_Model.bkp`**
  Property method: ELECNRTL | 2 blocks
  Main blocks: Flash2×2
  Components: H2O, NH3, CO2, "H3O+", OH-, "NH4+", NH2COO-, HCO3-, CO3-2, N2, NH4HCO3S, O2
  Description: All streams
- **`Carbon Capture/Amines ELECNRTL/ELECNRTL_Rate_Based_PZ+MDEA_Model.bkp`**
  Property method: ELECNRTL | 1 blocks
  Main blocks: Flash2×1
  Components: HPZCOO, PZCOO-, PZCOO-2
  Description: User-defined units set based on SI
- **`Carbon Capture/Amines ELECNRTL/ELECNRTL_Rate_Based_PZ+MEA_Model.bkp`**
  Property method: ELECNRTL | 1 blocks
  Main blocks: Flash2×1
  Components: PZ, H2O, CO2, "H3O+", OH-, HCO3-, CO3-2, "PZH+", "PZH+2", HPZCOO, PZCOO-, PZCOO-2
  Description: User-defined units set based on SI
- **`Carbon Capture/Amines ELECNRTL/ELECNRTL_Rate_Based_PZ_Model.bkp`**
  Property method: ELECNRTL | 1 blocks
  Main blocks: Flash2×1
  Components: HPZCOO, PZCOO-, PZCOO-2
  Description: All streams
- **`Carbon Capture/Amines ELECNRTL/ELECNRTL_Rate_Based_TEA_Model.bkp`**
  Property method: ELECNRTL | 1 blocks
  Main blocks: RadFrac×1
  Components: H2O, CO2, TEA, "H3O+", OH-, HCO3-, CO3-2, "TEAH+", H2, N2, O2, CO
  Description: User-defined units set based on SI
- **`Carbon Capture/Amines ENRTL-RK/ENRTL-RK_Rate_Based_DEA_Model.bkp`**
  2 blocks
  Main blocks: RadFrac×2
  Components: DEA, H2O, CO2, H2S, "H3O+", OH-, HCO3-, CO3-2, HS-, S-2, "DEAH+", DEACOO-
  Description: User-defined units set
- **`Carbon Capture/Amines ENRTL-RK/ENRTL-RK_Rate_Based_DGA_Model.bkp`**
  8 blocks
  Main blocks: RadFrac×2, Heater×2, Mixer×2, Pump×1, HeatX×1
  Components: DGA, H2O, CO2, H2S, CH4, "H3O+", OH-, HCO3-, CO3-2, HS-, S-2, "DGAH+"
  Description: User-defined units set
- **`Carbon Capture/Amines ENRTL-RK/ENRTL-RK_Rate_Based_DIPA_Model.bkp`**
  7 blocks
  Main blocks: RadFrac×2, Heater×2, Mixer×2, HeatX×1
  Components: DIPA, H2O, CO2, OH-, HCO3-, CO3-2, H2S, HS-, S-2, CH4, C2H6, N2
  Description: 
- **`Carbon Capture/Amines ENRTL-RK/ENRTL-RK_Rate_Based_MDEA_Model.bkp`**
  6 blocks
  Main blocks: RadFrac×2, Mixer×2, Heater×1, HeatX×1
  Components: MDEA, H2O, CO2, H2S, "H3O+", OH-, HCO3-, CO3-2, HS-, S-2, "MDEAH+", N2
  Description: User-defined units set
- **`Carbon Capture/Amines ENRTL-RK/ENRTL-RK_Rate_Based_MEA_Model.bkp`**
  10 blocks
  Main blocks: Heater×3, RadFrac×2, Mixer×2, HeatX×1, Pump×1
  Components: MEA, H2O, CO2, H2S, "H3O+", OH-, HCO3-, CO3-2, HS-, S-2, "MEAH+", MEACOO-
  Description: User-defined units set
- **`Carbon Capture/Amines ENRTL-RK/ENRTL-RK_Rate_Based_NH3_Model.bkp`**
  2 blocks
  Main blocks: Flash2×2
  Components: H2O, NH3, CO2, "H3O+", OH-, "NH4+", NH2COO-, HCO3-, CO3-2, N2, NH4HCO3S, O2
  Description: All streams
- **`Carbon Capture/Amines ENRTL-RK/ENRTL-RK_Rate_Based_PZ+MDEA_Model.bkp`**
  8 blocks
  Main blocks: RadFrac×2, Mixer×2, Heater×2, Pump×1, HeatX×1
  Components: HPZCOO, PZCOO-, PZCOO-2
  Description: User-defined units set
- **`Carbon Capture/Amines ENRTL-RK/ENRTL-RK_Rate_Based_PZ_Model.bkp`**
  1 blocks
  Main blocks: Flash2×1
  Components: HPZCOO, PZCOO-, PZCOO-2
  Description: User-defined units set
- **`Carbon Capture/Amines ENRTL-RK/ENRTL-RK_Rate_Based_Sulfolane-DIPA_Model.bkp`**
  1 blocks
  Main blocks: Flash2×1
  Components: SULFOLAN, DIPA, H2O, CO2, "DIPAH+", DIPACOO-, "H3O+", OH-, HCO3-, CO3-2, H2S, HS-
  Description: Product streams
- **`Carbon Capture/Amines ENRTL-RK/ENRTL-RK_Rate_Based_Sulfolane-MDEA_Model.bkp`**
  1 blocks
  Main blocks: Flash2×1
  Components: SULFOLAN, MDEA, H2O, CO2, H2S, "H3O+", OH-, HCO3-, CO3-2, HS-, S-2, "MDEAH+"
  Description: All streams
- **`Carbon Capture/Amines ENRTL-RK/ENRTL-RK_Rate_Based_TEA_Model.bkp`**
  5 blocks
  Main blocks: RadFrac×2, Pump×1, Mixer×1, Heater×1
  Components: H2O, CO2, H2S, TEA, H2, O2, CO, "H3O+", HS-, HCO3-, S--, CO3--
  Description: User-defined units set
- **`Carbon Capture/Physical Solvents/Aspen_Plus_DEPG_Model.bkp`**
  2 blocks
  Main blocks: RadFrac×2
  Components: DEPG, CO, CO2, H2, H2O, N2, AR, CH4, NH3, H2S, HCN, COS
  Description: Metric Units with C, BAR, GCAL/HR, and CUM
- **`Carbon Capture/Physical Solvents/Aspen_Plus_NMP_Model.bkp`**
  1 blocks
  Main blocks: RadFrac×1
  Components: NMP, CO2, H2S, CO, H2O, CS2, NH3, N2, COS, O2, SO2, SO3
  Description: Metric Units with C, BAR, GCAL/HR, and CUM
- **`Carbon Capture/Physical Solvents/Aspen_Plus_PC_Model.bkp`**
  1 blocks
  Main blocks: RadFrac×1
  Components: PC, CO2, H2S, CO, H2O, CS2, NH3, N2, COS, O2, SO2, SO3
  Description: Metric Units with C, BAR, GCAL/HR, and CUM
- **`Carbon Capture/Physical Solvents/Aspen_Polymers_DEPG_Model.bkp`**
  2 blocks
  Main blocks: RadFrac×2
  Components: CO, CO2, H2, H2O, N2, AR, CH4, NH3, H2S, C2H6, COS, CH2CH2O
  Description: Metric Units with C, BAR, GCAL/HR, and CUM
- **`Carbon Capture/Physical Solvents/Rate_Based_MEOH_Model.bkp`**
  1 blocks
  Main blocks: RadFrac×1
  Components: MEOH, CO2, H2S, CO, N2, COS, H2, CH4, HCN, H2O
  Description: Metric Units with C, BAR, GCAL/HR, and CUM

## Chemapp

ChemApp thermochemical equilibrium interface.

- **`Chemapp/Chemsage.bkp`**
  0 blocks
  Main blocks: —
  Description: All streams
- **`Chemapp/No-Fortran.bkp`**
  Property method: FACT | 8 blocks
  Main blocks: Dupl×2, User2×1, Mixer×1, Heater×1, FSplit×1
  Components: PBS, PBL-SOLN, PBG, ZNS, ZNL-SOLN, ZNG
  Description: All streams
- **`Chemapp/pbzn-LS.bkp`**
  Property method: FACT | 8 blocks
  Main blocks: Dupl×2, User2×1, Mixer×1, Heater×1, FSplit×1
  Description: Product streams

## EDR

Aspen EDR detailed heat exchanger design.

- **`EDR/EDR-ACOL.apwz`**
  0 blocks | apwz archive
  Main blocks: —
  Components: O2, N2, METHANE, ETHANE, PROPANE, I-BUTANE, N-BUTANE, I-C5, N-C5, N-HEXANE, WATER, PC200
  Description: English Units for Petroleum Applications
- **`EDR/EDR-CDT.apwz`**
  Property method: BK10 | 0 blocks | apwz archive
  Main blocks: —
  Components: N2, O2, WATER, AIR, H2S, ETHANE, PROPANE, I-C4, N-BUTANE, N-C5, PC89F, PC137F
  Description: User-defined units set based on SI
- **`EDR/EDR-FIT.apwz`**
  0 blocks | apwz archive
  Main blocks: —
  Components: IC4, NC4, IC5, NC5
  Description: User-defined units set based on SI
- **`EDR/EDR-PLATE.apwz`**
  Property method: IDEAL | 0 blocks | apwz archive
  Main blocks: —
  Components: O2, CO2, CO, SO2, NO2, H2, NH3, AIR, WATER, METHANE, ETHANE, PROPANE
  Description: All streams
- **`EDR/EDR-ShellTube.apwz`**
  0 blocks | apwz archive
  Main blocks: —
  Components: O2, N2, METHANE, ETHANE, PROPANE, I-BUTANE, N-BUTANE, I-C5, N-C5, N-HEXANE, WATER, PC200
  Description: English Units for Petroleum Applications

## Energy

Energy analysis.

- **`Energy/Carbon-Hydrogen Reaction.bkp`**
  1 blocks
  Main blocks: RGibbs×1
  Components: C, H2, CH4, C2H6, C2H4, C2H2, C3H8, C-C3, "C3=", N-C4, I-C4, 1-BUTENE
  Description: Metric Units with C, BAR, GCAL/HR, and CUM
- **`Energy/cdu.bkp`**
  Property method: BK10 | 2 blocks
  Main blocks: PetroFrac×1, Heater×1
  Components: H2O, C1, C2, C3, IC4, NC4, IC5, NC5, H2S, PC48C, PC59C, PC72C
  Description: User-defined units set based on MET
- **`Energy/Oil Shale/Aspen_Plus_Model_for_Oil_Shale_Retorting.apwz`**
  0 blocks | apwz archive
  Main blocks: —
  Components: N2, O2, H2, H2O, SO2, H2S, NH3, NO2, CO, CO2, CH4, C2H6
  Description: User-defined units set based on SI

## Energy Analysis

Energy analysis (pinch, utilities).

- **`Energy Analysis/1. Ethylene Plant Base Case Model.bkp`**
  Property method: SRK | 22 blocks
  Main blocks: Heater×6, HeatX×4, RadFrac×3, Flash2×3, FSplit×2
  Components: ETHANE, ETHYLENE, HYDROGEN, METHANE, ACETYLEN, PROPYLEN, PROPANE, BUTADIEN, BUTENE, BUTANE, BENZENE, WATER
  Description: User-defined units set
- **`Energy Analysis/2.1 Cumene Plant Base Case Model.bkp`**
  Property method: SRK | 15 blocks
  Main blocks: Heater×3, RadFrac×3, Pump×3, Mixer×2, HeatX×2
  Components: PROPYLEN, CUMENE
  Description: Metric Units with C, KG/SQCM, MMKCAL/HR, and CUM
- **`Energy Analysis/2.2 Cumene Plant New Heat Exchanger Model.bkp`**
  Property method: SRK | 18 blocks
  Main blocks: Heater×4, HeatX×4, RadFrac×3, Pump×3, Mixer×2
  Components: PROPYLEN, CUMENE
  Description: Metric Units with C, KG/SQCM, MMKCAL/HR, and CUM

## Fertilizers

Fertilizers: ammonia synthesis, urea, nitric acid.

- **`Fertilizers/Ammonia/ammonia.apwz`**
  0 blocks | apwz archive
  Main blocks: —
  Components: CO2, CO, H2, N2, CH4, AR, NH3, H2O, O2, C2H6, C3H8, N-BUTANE
  Description: User-defined units set based on SI
- **`Fertilizers/Nitric Acid/Nitric Acid.apwz`**
  Property method: ELECNRTL | 0 blocks | apwz archive
  Main blocks: —
  Components: N2, O2, NO, NO2, H2O, CH4, C2H6, N2O4, C3H8, H2, CO, CO2
  Description: User-defined units set based on SI
- **`Fertilizers/Potash/CrystallizationAndDrying.bkp`**
  Property method: ELECNRTL | 27 blocks
  Main blocks: Mixer×6, FSplit×2, Screen×2, Crusher×2, Classifier×2
  Components: KCL, CO2, H2O, N2, O2, KCL-S, "K+", CL-
  Description: User-defined units set
- **`Fertilizers/Sulfuric Acid/Aspen_Plus_H2SO4_Model.bkp`**
  1 blocks
  Main blocks: Flash2×1
  Components: H2O, H2SO4, "H3O+", HSO4-, SO4-2, SO3, "H5O2+", H2S2O7
  Description: All streams
- **`Fertilizers/Sulfuric Acid/sulfuricacid.apwz`**
  Property method: ELECNRTL | 0 blocks | apwz archive
  Main blocks: —
  Components: H2O, H2SO4, SO2, SO3, S, N2, O2, "H3O+", HSO4-, SO4--, C10H22, CO2
  Description: Metric Units with C, BAR, MMKCAL/HR, and CUM
- **`Fertilizers/Urea/urea.apwz`**
  0 blocks | apwz archive
  Main blocks: —
  Components: UREA, CARB, CO2, NH3, H2O, N2, O2
  Description: All streams
- **`Fertilizers/Urea/UreaSynthesisAndGranulation.apwz`**
  0 blocks | apwz archive
  Main blocks: —
  Components: UREA, CARB, CO2, NH3, H2O, N2, O2, UREA-S
  Description: User-defined units set

## Getting Started

Introductory teaching examples (eight entry-level flowsheets).

- **`Getting Started/Custom/hfum.apwz`**
  Property method: IDEAL | 0 blocks | apwz archive
  Main blocks: —
  Components: WATER, PROTEIN
  Description: Metric Units with C, BAR, MMKCAL/HR, and CUM
- **`Getting Started/Custom/hfum_cf.apwz`**
  Property method: IDEAL | 0 blocks | apwz archive
  Main blocks: —
  Components: WATER, PROTEIN
  Description: Metric Units with C, BAR, MMKCAL/HR, and CUM
- **`Getting Started/Custom/Membrane1.apwz`**
  Property method: IDEAL | 0 blocks | apwz archive
  Main blocks: —
  Components: WATER, PROTEIN
  Description: Metric Units with C, BAR, MMKCAL/HR, and CUM
- **`Getting Started/Custom/membrane2.apwz`**
  Property method: IDEAL | 0 blocks | apwz archive
  Main blocks: —
  Components: WATER, PROTEIN
  Description: Metric Units with C, KG/SQCM, MMKCAL/HR, and CUM
- **`Getting Started/Custom/membrane2_cm.apwz`**
  Property method: IDEAL | 0 blocks | apwz archive
  Main blocks: —
  Components: WATER, PROTEIN
  Description: Metric Units with C, KG/SQCM, MMKCAL/HR, and CUM
- **`Getting Started/Electrolytes/elec1.bkp`**
  2 blocks
  Main blocks: Flash2×1, Mixer×1
  Components: WATER, HCL, NAOH, "H3O+", "NA+", "NACL(S
  Description: Metric Units with C, KG/SQCM, MMKCAL/HR, and CUM
- **`Getting Started/Electrolytes/elec2.bkp`**
  1 blocks
  Main blocks: RadFrac×1
  Components: H2O, NH3, H2S, CO2, "NH4+", "H3O+", HCO3-, HS-, OH-, CO3--, S--
  Description: Metric Units with C, BAR, MMKCAL/HR, and CUM
- **`Getting Started/EO/EOGSG1.bkp`**
  Property method: SRK | 1 blocks
  Main blocks: RadFrac×1
  Components: C2H4, C2H6
  Description: Metric Units with C, BAR, MMKCAL/HR, and CUM
- **`Getting Started/EO/EOGSG2.bkp`**
  Property method: SRK | 3 blocks
  Main blocks: RadFrac×1, Heater×1, HXFlux×1
  Components: C2H4, C2H6, C3H6
  Description: Metric Units with C, BAR, MMKCAL/HR, and CUM
- **`Getting Started/EO/EOGSG3.bkp`**
  Property method: SRK | 3 blocks
  Main blocks: RadFrac×1, Heater×1, HXFlux×1
  Components: C2H4, C2H6, C3H6
  Description: Metric Units with C, BAR, MMKCAL/HR, and CUM
- **`Getting Started/EO/EOGSG4.bkp`**
  Property method: SRK | 3 blocks
  Main blocks: RadFrac×1, Heater×1, HXFlux×1
  Components: C2H4, C2H6, C3H6
  Description: Metric Units with C, BAR, MMKCAL/HR, and CUM
- **`Getting Started/Petroleum/blend.bkp`**
  Property method: IDEAL | 0 blocks
  Main blocks: —
  Components: H2O, C1, C2, C3, IC4, NC4, IC5, NC5, PC120F, PC138F, PC163F, PC188F
  Description: English Units for Petroleum Applications
- **`Getting Started/Petroleum/crude.bkp`**
  Property method: BK10 | 2 blocks
  Main blocks: PetroFrac×2
  Components: H2O, C1, C2, C3, IC4, NC4, IC5, NC5, PC120F, PC138F, PC163F, PC188F
  Description: English Units for Petroleum Applications
- **`Getting Started/Petroleum/pprop.bkp`**
  Property method: BK10 | 3 blocks
  Main blocks: PetroFrac×3
  Components: H2O, C1, C2, C3, IC4, NC4, IC5, NC5, PC120F, PC138F, PC163F, PC188F
  Description: English Units for Petroleum Applications
- **`Getting Started/Petroleum/preflash.bkp`**
  Property method: BK10 | 1 blocks
  Main blocks: PetroFrac×1
  Components: H2O, C1, C2, C3, IC4, NC4, IC5, NC5, PC120F, PC138F, PC163F, PC188F
  Description: English Units for Petroleum Applications
- **`Getting Started/Petroleum/vacuum.bkp`**
  Property method: BK10 | 3 blocks
  Main blocks: PetroFrac×3
  Components: H2O, C1, C2, C3, IC4, NC4, IC5, NC5, PC120F, PC138F, PC163F, PC188F
  Description: English Units for Petroleum Applications
- **`Getting Started/Process/flash.bkp`**
  Property method: NRTL | 1 blocks
  Main blocks: Flash2×1
  Components: METHANOL, WATER
  Description: Metric Units with C, BAR, MMKCAL/HR, and CUM
- **`Getting Started/Process/mch.bkp`**
  Property method: UNIFAC | 1 blocks
  Main blocks: RadFrac×1
  Components: TOLUENE, PHENOL, MCH
  Description: Metric Units with C, BAR, MMKCAL/HR, and CUM
- **`Getting Started/Process/mchsens.bkp`**
  Property method: UNIFAC | 1 blocks
  Main blocks: RadFrac×1
  Components: TOLUENE, PHENOL, MCH
  Description: Metric Units with C, BAR, MMKCAL/HR, and CUM
- **`Getting Started/Process/mchspec.bkp`**
  Property method: UNIFAC | 1 blocks
  Main blocks: RadFrac×1
  Components: TOLUENE, PHENOL, MCH
  Description: Metric Units with C, BAR, MMKCAL/HR, and CUM
- **`Getting Started/Process/thiazole.bkp`**
  0 blocks
  Main blocks: —
  Description: Metric Units with C, KG/SQCM, MMKCAL/HR, and CUM
- **`Getting Started/Solids/solid1.bkp`**
  Property method: IDEAL | 2 blocks
  Main blocks: RStoic×1, Flash2×1
  Components: H2O, N2, O2
  Description: Metric Units with C, BAR, MMKCAL/HR, and CUM
- **`Getting Started/Solids/solid2.bkp`**
  Property method: IDEAL | 5 blocks
  Main blocks: RStoic×1, Flash2×1, RYield×1, RGibbs×1, SSplit×1
  Components: H2O, N2, O2, NO2, NO, S, SO2, SO3, H2, CL2, HCL, C
  Description: Metric Units with C, BAR, MMKCAL/HR, and CUM
- **`Getting Started/Solids/solid3.bkp`**
  Property method: IDEAL | 8 blocks
  Main blocks: RStoic×1, Flash2×1, RYield×1, RGibbs×1, Heater×1
  Components: H2O, N2, O2, NO2, NO, S, SO2, SO3, H2, CL2, HCL, C
  Description: Metric Units with C, BAR, MMKCAL/HR, and CUM
- **`Getting Started/Solids/solid4.bkp`**
  Property method: NRTL | 4 blocks
  Main blocks: HyCyc×1, CCD×1, Cyclone×1, Mixer×1
  Components: H2O, ACETONE, N2
  Description: Metric Units with C, BAR, MMKCAL/HR, and CUM

## How To

Task-specific how-to guides (convergence, design specs, etc.).

- **`How To/Data Fit/datafit1.bkp`**
  Property method: SYSOP0 | 1 blocks
  Main blocks: RBatch×1
  Components: ALLYL, PROD, ACET
  Description: Metric Units with C, BAR, MMKCAL/HR, and CUM
- **`How To/Data Fit/datafit2.bkp`**
  Property method: NRTL | 1 blocks
  Main blocks: RadFrac×1
  Components: WATER, ETHANOL
  Description: Metric Units with C, BAR, MMKCAL/HR, and CUM
- **`How To/Data Regression/drs1.bkp`**
  Property method: WILSON | 0 blocks
  Main blocks: —
  Components: ETHANOL, ETOAC
  Description: User-defined units set based on MET
- **`How To/Data Regression/drsex14.apwz`**
  Property method: SYSOP0 | 0 blocks | apwz archive
  Main blocks: —
  Components: C1
  Description: All streams
- **`How To/Hierarchy.bkp`**
  5 blocks
  Main blocks: Heater×1, HXFlux×1, Hierarchy×1, Analyzer×1, RadFrac×1
  Components: C2H4, C2H6, C3H6
  Description: 

## Metals and Minerals

Metals and minerals smelting.

- **`Metals and Minerals/Bayer Process/bayer.apwz`**
  Property method: ELECNRTL | 0 blocks | apwz archive
  Main blocks: —
  Components: H2O, NAOH, ALHYD, ALO2-, "NA+", OH-, NA2CO3, NACL, NA2SO4, INERT, SIO2, CO3-2
  Description: User-defined units set based on MET
- **`Metals and Minerals/Caustic Evaporators.bkp`**
  2 blocks
  Main blocks: Flash2×2
  Components: NAOH, NACL, NACLO3, NA2SO4, NA2CRO4, H2O, "NA+", H9O5-, CL-, CLO3-, SO4-2, H8CRO8--
  Description: User-defined units set
- **`Metals and Minerals/Iron Process Acid Regeneration.bkp`**
  Property method: ELECNRTL | 3 blocks
  Main blocks: RGibbs×2, Flash2×1
  Components: H2O
  Description: Metric Units with C, BAR, GCAL/HR, and CUM

## Midstream

Midstream oil and gas: pipelines, natural gas processing.

- **`Midstream/Dehydration/teg.bkp`**
  1 blocks
  Main blocks: RadFrac×1
  Components: TEG, H2O, CO2, N2, C1, C2, C3, C4, C5, C6, H2S, EG
  Description: User-defined units set based on SI
- **`Midstream/NGL/ngl.bkp`**
  6 blocks
  Main blocks: MHeatX×1, Compr×1, Pump×1, Heater×1, Flash2×1
  Components: O2, N2, METHANE, ETHANE, PROPANE, I-BUTANE, N-BUTANE, I-C5, N-C5, N-HEXANE, WATER, PC200
  Description: English Units for Petroleum Applications
- **`Midstream/sour.apwz`**
  Property method: ELECNRTL | 0 blocks | apwz archive
  Main blocks: —
  Components: H2O, NH3, CO2, H2S, "NH4+", NH2COO-, HCO3-, HS-, OH-, CO3--, S--, "H3O+"
  Description: User-defined units set based on ENG

## PVT Experiments

PVT experiments: reservoir fluid property regression.

- **`PVT Experiments/PR/Constant_Mass_Expansion_PR_Model_Tuning_Step I.bkp`**
  53 blocks
  Main blocks: Flash2×27, Mixer×25, Dupl×1
  Components: N2, CO2, CH4, C2H6, C3H8, I-C4H10, N-C4H10, I-C5H12, N-C5H12, N-C6H14, C7, C8
  Description: All streams
- **`PVT Experiments/PR/Constant_Mass_Expansion_PR_Model_Tuning_Step II.bkp`**
  53 blocks
  Main blocks: Flash2×27, Mixer×25, Dupl×1
  Components: N2, CO2, CH4, C2H6, C3H8, I-C4H10, N-C4H10, I-C5H12, N-C5H12, N-C6H14, C7, C8
  Description: All streams
- **`PVT Experiments/PR/Constant_Volume_Depletion_PR_Model_Tuning_Step I.bkp`**
  23 blocks
  Main blocks: Flash2×8, Mixer×8, FSplit×7
  Components: N2, CO2, CH4, C2H6, C3H8, I-C4H10, N-C4H10, I-C5H12, N-C5H12, N-C6H14, C7, C8
  Description: All streams
- **`PVT Experiments/PR/Constant_Volume_Depletion_PR_Model_Tuning_Step II.bkp`**
  23 blocks
  Main blocks: Flash2×8, Mixer×8, FSplit×7
  Components: N2, CO2, CH4, C2H6, C3H8, I-C4H10, N-C4H10, I-C5H12, N-C5H12, N-C6H14, C7, C8
  Description: All streams
- **`PVT Experiments/PR/Differential_Liberation_PR_Model_Tuning_Step I.bkp`**
  19 blocks
  Main blocks: Flash2×18, Dupl×1
  Components: N2, CO2, CH4, C2H6, C3H8, I-C4H10, N-C4H10, I-C5H12, N-C5H12, N-C6H14, C7C13, C14C26
  Description: All streams
- **`PVT Experiments/PR/Differential_Liberation_PR_Model_Tuning_Step II.bkp`**
  19 blocks
  Main blocks: Flash2×18, Dupl×1
  Components: N2, CO2, CH4, C2H6, C3H8, I-C4H10, N-C4H10, I-C5H12, N-C5H12, N-C6H14, C7C13, C14C26
  Description: All streams
- **`PVT Experiments/PR/Separator_Test_PR_Model_Tuning_Step I.bkp`**
  6 blocks
  Main blocks: Flash2×6
  Components: N2, CO2, CH4, C2H6, C3H8, I-C4H10, N-C4H10, I-C5H12, N-C5H12, N-C6H14, C7C10, C11C17
  Description: All streams
- **`PVT Experiments/PR/Separator_Test_PR_Model_Tuning_Step II.bkp`**
  6 blocks
  Main blocks: Flash2×6
  Components: N2, CO2, CH4, C2H6, C3H8, I-C4H10, N-C4H10, I-C5H12, N-C5H12, N-C6H14, C7C10, C11C17
  Description: All streams
- **`PVT Experiments/PR/Swelling_Test_PR_Model_Tuning_Step I.bkp`**
  5 blocks
  Main blocks: Flash2×5
  Components: N2, CO2, CH4, C2H6, C3H8, I-C4H10, N-C4H10, I-C5H12, N-C5H12, N-C6H14, C7, C8
  Description: All streams
- **`PVT Experiments/PR/Swelling_Test_PR_Model_Tuning_Step II.bkp`**
  5 blocks
  Main blocks: Flash2×5
  Components: N2, CO2, CH4, C2H6, C3H8, I-C4H10, N-C4H10, I-C5H12, N-C5H12, N-C6H14, C7, C8
  Description: All streams
- **`PVT Experiments/PR/Viscosity_Experiment_PR_Model_Tuning_Step I.bkp`**
  3 blocks
  Main blocks: Flash2×2, Dupl×1
  Components: N2, CO2, CH4, C2H6, C3H8, I-C4H10, N-C4H10, I-C5H12, N-C5H12, N-C6H14, C7C10, C11C15
  Description: User-defined units set based on SI
- **`PVT Experiments/PR/Viscosity_Experiment_PR_Model_Tuning_Step II.bkp`**
  3 blocks
  Main blocks: Flash2×2, Dupl×1
  Components: N2, CO2, CH4, C2H6, C3H8, I-C4H10, N-C4H10, I-C5H12, N-C5H12, N-C6H14, C7C10, C11C15
  Description: User-defined units set based on SI
- **`PVT Experiments/SAFT/Constant_Mass_Expansion_PC-SAFT_Model_Tuning.bkp`**
  53 blocks
  Main blocks: Flash2×27, Mixer×25, Dupl×1
  Components: N2, CO2, CH4, C2H6, C3H8, I-C4H10, N-C4H10, I-C5H12, N-C5H12, N-C6H14, C7, C8
  Description: All streams
- **`PVT Experiments/SAFT/Constant_Volume_Depletion_PC-SAFT_Model_Tuning.bkp`**
  23 blocks
  Main blocks: Flash2×8, Mixer×8, FSplit×7
  Components: N2, CO2, CH4, C2H6, C3H8, I-C4H10, N-C4H10, I-C5H12, N-C5H12, N-C6H14, C7, C8
  Description: Product streams
- **`PVT Experiments/SAFT/Differential_Liberation_PC-SAFT_Model_Tuning.bkp`**
  19 blocks
  Main blocks: Flash2×18, Dupl×1
  Components: N2, CO2, CH4, C2H6, C3H8, I-C4H10, N-C4H10, I-C5H12, N-C5H12, N-C6H14, C7C13, C14C26
  Description: Product streams
- **`PVT Experiments/SAFT/Separator_Test_PC-SAFT_Model_Tuning.bkp`**
  6 blocks
  Main blocks: Flash2×6
  Components: N2, CO2, CH4, C2H6, C3H8, I-C4H10, N-C4H10, I-C5H12, N-C5H12, N-C6H14, C7C10, C11C17
  Description: All streams
- **`PVT Experiments/SAFT/Swelling_Test_PC-SAFT_Model_Tuning.bkp`**
  5 blocks
  Main blocks: Flash2×5
  Components: N2, CO2, CH4, C2H6, C3H8, I-C4H10, N-C4H10, I-C5H12, N-C5H12, N-C6H14, C7, C8
  Description: All streams
- **`PVT Experiments/SAFT/Viscosity_Experiment_PC-SAFT_Model_Tuning.bkp`**
  3 blocks
  Main blocks: Flash2×2, Dupl×1
  Components: N2, CO2, CH4, C2H6, C3H8, I-C4H10, N-C4H10, I-C5H12, N-C5H12, N-C6H14, C7C10, C11C15
  Description: All streams
- **`PVT Experiments/SRK/Constant_Mass_Expansion_SRK_Model_Tuning_Step I.bkp`**
  Property method: SRK | 53 blocks
  Main blocks: Flash2×27, Mixer×25, Dupl×1
  Components: N2, CO2, CH4, C2H6, C3H8, I-C4H10, N-C4H10, I-C5H12, N-C5H12, N-C6H14, C7, C8
  Description: All streams
- **`PVT Experiments/SRK/Constant_Mass_Expansion_SRK_Model_Tuning_Step II.bkp`**
  Property method: SRK | 53 blocks
  Main blocks: Flash2×27, Mixer×25, Dupl×1
  Components: N2, CO2, CH4, C2H6, C3H8, I-C4H10, N-C4H10, I-C5H12, N-C5H12, N-C6H14, C7, C8
  Description: All streams
- **`PVT Experiments/SRK/Constant_Volume_Depletion_SRK_Model_Tuning_Step I.bkp`**
  Property method: SRK | 23 blocks
  Main blocks: Flash2×8, Mixer×8, FSplit×7
  Components: N2, CO2, CH4, C2H6, C3H8, I-C4H10, N-C4H10, I-C5H12, N-C5H12, N-C6H14, C7, C8
  Description: Product streams
- **`PVT Experiments/SRK/Constant_Volume_Depletion_SRK_Model_Tuning_Step II.bkp`**
  Property method: SRK | 23 blocks
  Main blocks: Flash2×8, Mixer×8, FSplit×7
  Components: N2, CO2, CH4, C2H6, C3H8, I-C4H10, N-C4H10, I-C5H12, N-C5H12, N-C6H14, C7, C8
  Description: All streams
- **`PVT Experiments/SRK/Differential_Liberation_SRK_Model_Tuning_Step I.bkp`**
  Property method: SRK | 19 blocks
  Main blocks: Flash2×18, Dupl×1
  Components: N2, CO2, CH4, C2H6, C3H8, I-C4H10, N-C4H10, I-C5H12, N-C5H12, N-C6H14, C7C13, C14C26
  Description: All streams
- **`PVT Experiments/SRK/Differential_Liberation_SRK_Model_Tuning_Step II.bkp`**
  Property method: SRK | 19 blocks
  Main blocks: Flash2×18, Dupl×1
  Components: N2, CO2, CH4, C2H6, C3H8, I-C4H10, N-C4H10, I-C5H12, N-C5H12, N-C6H14, C7C13, C14C26
  Description: All streams
- **`PVT Experiments/SRK/Separator_Test_SRK_Model_Tuning_Step I.bkp`**
  Property method: SRK | 6 blocks
  Main blocks: Flash2×6
  Components: N2, CO2, CH4, C2H6, C3H8, I-C4H10, N-C4H10, I-C5H12, N-C5H12, N-C6H14, C7C10, C11C17
  Description: All streams
- **`PVT Experiments/SRK/Separator_Test_SRK_Model_Tuning_Step II.bkp`**
  Property method: SRK | 6 blocks
  Main blocks: Flash2×6
  Components: N2, CO2, CH4, C2H6, C3H8, I-C4H10, N-C4H10, I-C5H12, N-C5H12, N-C6H14, C7C10, C11C17
  Description: All streams
- **`PVT Experiments/SRK/Swelling_Test_SRK_Model_Tuning_Step I.bkp`**
  Property method: SRK | 5 blocks
  Main blocks: Flash2×5
  Components: N2, CO2, CH4, C2H6, C3H8, I-C4H10, N-C4H10, I-C5H12, N-C5H12, N-C6H14, C7, C8
  Description: All streams
- **`PVT Experiments/SRK/Swelling_Test_SRK_Model_Tuning_Step II.bkp`**
  Property method: SRK | 5 blocks
  Main blocks: Flash2×5
  Components: N2, CO2, CH4, C2H6, C3H8, I-C4H10, N-C4H10, I-C5H12, N-C5H12, N-C6H14, C7, C8
  Description: All streams
- **`PVT Experiments/SRK/Viscosity_Experiment_SRK_Model_Tuning_Step I.bkp`**
  Property method: SRK | 3 blocks
  Main blocks: Flash2×2, Dupl×1
  Components: N2, CO2, CH4, C2H6, C3H8, I-C4H10, N-C4H10, I-C5H12, N-C5H12, N-C6H14, C7C10, C11C15
  Description: User-defined units set based on SI
- **`PVT Experiments/SRK/Viscosity_Experiment_SRK_Model_Tuning_Step II.bkp`**
  Property method: SRK | 3 blocks
  Main blocks: Flash2×2, Dupl×1
  Components: N2, CO2, CH4, C2H6, C3H8, I-C4H10, N-C4H10, I-C5H12, N-C5H12, N-C6H14, C7C10, C11C15
  Description: User-defined units set based on SI

## Pharmaceuticals

Pharmaceutical processes.

- **`Pharmaceuticals/Penicillin/pen.bkp`**
  Property method: NRTL | 2 blocks
  Main blocks: Extract×1, RStoic×1
  Components: WATER, BUTYLACE, PEN-G, PEN-DEG, ACETIC, PHENACE
  Description: English Units for Pharmaceutical Applications
- **`Pharmaceuticals/solvent.bkp`**
  Property method: NRTL | 3 blocks
  Main blocks: RadFrac×2, Mixer×1
  Components: WATER, ACETONE, METHANOL
  Description: User-defined units set based on ENG

## Plant Data

Plant data fitting.

- **`Plant Data/C2 Splitter/C2SEO.bkp`**
  Property method: SRK | 19 blocks
  Main blocks: Heater×9, FSplit×3, Mixer×2, HXFlux×2, RadFrac×1
  Components: ETHANE, ETHYLENE, HYDROGEN, METHANE, ACETYLEN, PROPYLEN, PROPANE, BUTADIEN, BUTENE, BUTANE, BENZENE, WATER
  Description: User-defined units set

## Polymers

Polymers: polymerization reactions, POLYNRTL/POLYSL property methods.

- **`Polymers/IonicSB.bkp`**
  Property method: POLYNRTL | 1 blocks
  Main blocks: RBatch×1
  Components: BULI-6, BULI-1, STYRENE, STY-SEG, BUTDIENE, BUT-SEG, HEXANE, SBR
  Description: User-defined units set based on MET
- **`Polymers/pmma.bkp`**
  Property method: POLYNRTL | 2 blocks
  Main blocks: Flash2×1, RBatch×1
  Components: MMA, EA, AIBN, PMMA, MMA-R
  Description: All streams
- **`Polymers/polyacrylate.bkp`**
  11 blocks
  Main blocks: Mixer×3, RBatch×2, CFuge×1, Dryer×1, Flash2×1
  Components: H2O, MMA, EA, EAC, AIBN, ACCN, LPROX26, DSP, CTA, RESIN, MMA-R, EA-R
  Description: User-defined units set
- **`Polymers/Polyamide/nylon6.apwz`**
  Property method: POLYNRTL | 0 blocks | apwz archive
  Main blocks: —
  Components: H2O, CL, ACA, CD, NYLON6, AMINE-E, ACID-E, ACA-R, BA, TIO2, N2, BA-E
  Description: User-defined units set based on SI
- **`Polymers/polydrs.bkp`**
  Property method: POLYSL | 0 blocks
  Main blocks: —
  Components: ETHYLENE, PE, C2H4-R
  Description: User-defined units set based on ENG
- **`Polymers/polyend.apwz`**
  Property method: POLYFH | 0 blocks | apwz archive
  Main blocks: —
  Components: HDPE, C2H4-R
  Description: All streams
- **`Polymers/Polyethylene/hdpe.apwz`**
  0 blocks | apwz archive
  Main blocks: —
  Components: TICL4, TEA, C2H4, H2, HEXANE, HDPE, C2H4-R
  Description: User-defined units set based on SI
- **`Polymers/Polyethylene/ldpe.apwz`**
  Property method: POLYSL | 0 blocks | apwz archive
  Main blocks: —
  Components: INI1, E2, LDPE, E2-SEG, INI2, WATER
  Description: User-defined units set based on SI
- **`Polymers/polyfit.bkp`**
  Property method: POLYNRTL | 1 blocks
  Main blocks: RBatch×1
  Components: MPO, VAC, MEOH, POLY, VAC-SEG
  Description: User-defined units set based on SI
- **`Polymers/polyfracOlig.bkp`**
  Property method: POLYFH | 1 blocks
  Main blocks: Flash3×1
  Components: SOLVENT1, SOLVENT2, STY-SEG, OL2, OL3, OL4, OL5, OL6, OL7, OL8, OL9, OL10
  Description: User-defined units set based on ENG
- **`Polymers/polypro.bkp`**
  Property method: POLYNRTL | 0 blocks
  Main blocks: —
  Components: PPO-A, PPO-40, PPO-REP
  Description: All streams
- **`Polymers/Polypropylene/pp.bkp`**
  6 blocks
  Main blocks: Flash2×2, RCSTR×1, Mixer×1, MHeatX×1, Compr×1
  Components: TICL4, TEA, C3H6, C3H8, PP, H2, N2, H2O, C3H6-R
  Description: User-defined units set based on SI
- **`Polymers/Polypropylene/Spheripol High Impact Polypropylene Copolymer Process.apwz`**
  0 blocks | apwz archive
  Main blocks: —
  Components: CAT, TEAL, PROPENE, PROPANE, ETHENE, ETHANE, PP, H2, C3-SEG, C2-SEG, N2, STEAM
  Description: User-defined units set
- **`Polymers/Polystyrene/Penultimate effect example - sensitivity to feed monomer ratio.apwz`**
  Property method: POLYNRTL | 0 blocks | apwz archive
  Main blocks: —
  Components: AIBN, STY, EA, STY-SEG, EA-SEG, POLYMER
  Description: User-defined units set
- **`Polymers/Polystyrene/ps.bkp`**
  Property method: POLYNRTL | 6 blocks
  Main blocks: RCSTR×2, Flash2×2, RPlug×1, Heater×1
  Components: PS, STY-SEG
  Description: User-defined units set based on SI
- **`Polymers/Polystyrene/psea - penultimate effect.apwz`**
  Property method: POLYNRTL | 0 blocks | apwz archive
  Main blocks: —
  Components: AIBN, STY, EA, STY-SEG, EA-SEG, POLYMER
  Description: User-defined units set
- **`Polymers/Polystyrene/psea.bkp`**
  Property method: POLYNRTL | 2 blocks
  Main blocks: RBatch×1, Mixer×1
  Components: AIBN, STY, EA, STY-SEG, EA-SEG, POLYMER
  Description: User-defined units set
- **`Polymers/Polystyrene/sbd.bkp`**
  Property method: POLYNRTL | 1 blocks
  Main blocks: RBatch×1
  Components: H2O, STY, BD, POLYMER, STY-SEG, BD-SEG, APS, SLS, TDM
  Description: User-defined units set based on SI
- **`Polymers/Polystyrene/sty_dist.bkp`**
  Property method: POLYNRTL | 8 blocks
  Main blocks: RadFrac×3, RCSTR×3, Pump×2
  Components: STY, PS, STY-SEG, EB, BEN, TOL, INHIBIT, CINI
  Description: User-defined units set based on SI
- **`Polymers/polytut.bkp`**
  Property method: POLYNRTL | 3 blocks
  Main blocks: RCSTR×2, Mixer×1
  Components: AIBN, EB, STY, ACN, XYLENE, STYSEG, ACNSEG, SAN
  Description: User-defined units set based on SI
- **`Polymers/SuspensionEPS.apwz`**
  Property method: POLYNRTL | 0 blocks | apwz archive
  Main blocks: —
  Components: BPO, CINI, STY, PS, STY-SEG, WATER, NPENTANE
  Description: User-defined units set based on SI

## Power

Power generation: IGCC, coal-fired cycles.

- **`Power/Coal Gasification/Aspen_Plus_Model_for_Entrained_Flow_Coal_Gasifier.apwz`**
  0 blocks | apwz archive
  Main blocks: —
  Components: O2, CO, H2, CO2, H2O, H2S, N2, CH4, C6H6, C, S
  Description: Metric Units with C, KG/SQCM, GCAL/HR, and CUM
- **`Power/Coal Gasification/Aspen_Plus_Model_for_Moving_Bed_Coal_Gasifier.apwz`**
  0 blocks | apwz archive
  Main blocks: —
  Components: O2, CO, H2, CO2, H2O, CH4, N2, H2S, C6H6, C, S
  Description: All streams
- **`Power/Coal Gasification/igcc.bkp`**
  Property method: BWRS | 153 blocks
  Main blocks: HeatX×28, Compr×20, Heater×17, Mixer×17, FSplit×13
  Components: N2, O2, AR, H2O, CO, CO2, C, S, COS, H3N, H2S, O2S
  Description: User-defined units set based on SI
- **`Power/Coal Gasification/pipelinegas.bkp`**
  Property method: SOLIDS | 49 blocks
  Main blocks: Heater×7, Hierarchy×5, Mixer×5, Sep×5, Compr×4
  Components: H2O, N2, O2, NO2, NO, S, SO2, SO3, H2, CL2, HCL, C
  Description: Metric Units with C, BAR, MMKCAL/HR, and CUM
- **`Power/Cogeneration/cogeneration.bkp`**
  31 blocks
  Main blocks: HeatX×7, Mixer×6, Compr×6, Hierarchy×3, Flash2×3
  Components: WATER, N2, O2, CO, CO2, ARGON, METHANE, ETHANE, PROPANE
  Description: Metric Units with C, BAR, GCAL/HR, and CUM

## Safety

Safety: relief, overpressure scenarios.

- **`Safety/Pressure Relief/Pressure Relief Benchmark.apwz`**
  0 blocks | apwz archive
  Main blocks: —
  Components: AIR, WATER, NITROGEN, OXYGEN, ETHYLENE, PROPANE, N-BUTANE
  Description: User-defined units set
- **`Safety/Pressure Relief/PRRELIEF.bkp`**
  Property method: IDEAL | 1 blocks
  Main blocks: Heater×1
  Components: CO2, C3, C5
  Description: All streams
- **`Safety/Pressure Relief/Safety Analysis Without PRD.bkp`**
  10 blocks
  Main blocks: Flash2×3, Valve×2, HeatX×2, Hierarchy×1, Pump×1
  Components: AIR, WATER, NITROGEN, OXYGEN, ETHYLENE, PROPANE, N-BUTANE
  Description: User-defined units set

## Solids Modeling

Solids handling: crushing, screening, classification, drying.

- **`Solids Modeling/Batch Dryer/Batch drying.bkp`**
  Property method: NRTL | 2 blocks
  Main blocks: Dryer×1, Transfer×1
  Components: SUCROSE, "SUC(S
  Description: Metric Units with C, BAR, GCAL/HR, and CUM
- **`Solids Modeling/Belt Dryer/1 Belt Dryer Base Case.bkp`**
  Property method: IDEAL | 27 blocks
  Main blocks: FSplit×7, Mixer×7, Heater×5, Dryer×4, Compr×4
  Description: All streams
- **`Solids Modeling/Belt Dryer/2 Belt Dryer With Cooling Stage.bkp`**
  Property method: IDEAL | 28 blocks
  Main blocks: FSplit×7, Mixer×7, Heater×5, Dryer×5, Compr×4
  Description: All streams
- **`Solids Modeling/Conceptual Modeling/Conceptual Model Example.bkp`**
  9 blocks
  Main blocks: Heater×2, Crystallizer×1, CFuge×1, Dryer×1, Flash2×1
  Components: ACETONE, PHENOL, H2O, BPA, "BPA(SOL
  Description: Metric Units with C, BAR, GCAL/HR, and CUM
- **`Solids Modeling/Contact Dryer/Contact Dryer TPA Example.bkp`**
  Property method: IDEAL | 5 blocks
  Main blocks: Crystallizer×1, Dryer×1, CFuge×1, Heater×1, Compr×1
  Components: TPA, WATER, N2, TPA-S, OXYGEN
  Description: User-defined units set
- **`Solids Modeling/Crushing/Crushing.bkp`**
  Property method: IDEAL | 9 blocks
  Main blocks: Screen×3, Crusher×3, Mixer×3
  Components: GIBBSITE
  Description: Metric Units with C, BAR, GCAL/HR, and CUM
- **`Solids Modeling/FB Agglomerator/FB Agglomerator Demo.bkp`**
  Property method: IDEAL | 5 blocks
  Main blocks: Crusher×1, Mixer×1, Compr×1, Heater×1, Granulator×1
  Components: LYSINE-S
  Description: Metric Units with C, BAR, GCAL/HR, and CUM
- **`Solids Modeling/Flash Dryer/Single Stage Flash Dryer Demo.bkp`**
  Property method: IDEAL | 10 blocks
  Main blocks: Compr×2, Mixer×2, Heater×1, Cyclone×1, Hierarchy×1
  Components: AIR, WATER, NAHCO3
  Description: Metric Units with C, BAR, GCAL/HR, and CUM
- **`Solids Modeling/Fluidized Bed Dryer/Multi Stage Fluidized Bed Dryer.bkp`**
  Property method: IDEAL | 33 blocks
  Main blocks: Heater×9, Mixer×9, Classifier×4, Dryer×4, FSplit×3
  Components: WATER, AIR, AL2O3
  Description: Metric Engineering Units
- **`Solids Modeling/Fluidized Bed Reactor/Fluidized bed reactor demo.bkp`**
  Property method: ELECNRTL | 5 blocks
  Main blocks: Mixer×2, Fluidbed×1, Cyclone×1, Heater×1
  Components: SI, CH3CL, C2H6SICL, C3H9SICL, CH3SICL3, CL2, SICL4, HSICL3, H2, HCL, COPPER, C2H4
  Description: User-defined units set
- **`Solids Modeling/Fluidized Bed/CFB_Example.bkp`**
  Property method: IDEAL | 10 blocks
  Main blocks: Mixer×2, Compr×2, Fluidbed×1, Cyclone×1, Heater×1
  Components: AIR, AL2O3
  Description: Metric Units with C, BAR, GCAL/HR, and CUM
- **`Solids Modeling/Granulation/Granulation Example.bkp`**
  24 blocks
  Main blocks: Mixer×5, Heater×4, Compr×3, Hierarchy×3, Classifier×2
  Components: UREA, CARB, CO2, NH3, H2O, N2, O2, UREA-S
  Description: User-defined units set
- **`Solids Modeling/Mill Drying/Mill Drying Demo.bkp`**
  Property method: ELECNRTL | 13 blocks
  Main blocks: Mixer×3, RStoic×2, Hierarchy×1, Classifier×1, Crusher×1
  Components: H2O, CA-HEMI, CA-DIHY, C4H10, CO2, N2, O2, CASO4
  Description: Metric Units with C, BAR, GCAL/HR, and CUM
- **`Solids Modeling/Multiple Particle Types/Multiple Substreams Demo.bkp`**
  Property method: IDEAL | 2 blocks
  Main blocks: Screen×2
  Components: SIO2, AL2O3, CACO3
  Description: User-defined units set
- **`Solids Modeling/Parameter Adjustment/1 ScreenDataFit_PropSet.bkp`**
  Property method: IDEAL | 1 blocks
  Main blocks: Screen×1
  Components: CACO3
  Description: User-defined units set
- **`Solids Modeling/Parameter Adjustment/2 ParameterFitScreenPSD.bkp`**
  Property method: ELECNRTL | 1 blocks
  Main blocks: Screen×1
  Components: KCL, CO2, H2O, N2, O2, KCL-S, "K+", CL-
  Description: User-defined units set
- **`Solids Modeling/Pneumatic Conveying/PressureConveyingPipe.bkp`**
  Property method: IDEAL | 8 blocks
  Main blocks: Pipe×4, Mixer×1, Compr×1, FabFl×1, Transfer×1
  Components: ALUMI-01, AIR
  Description: Metric Units with C, BAR, GCAL/HR, and CUM
- **`Solids Modeling/Pneumatic Conveying/VacuumConveyingPipeline.bkp`**
  Property method: IDEAL | 4 blocks
  Main blocks: Mixer×1, Compr×1, Pipeline×1, FabFl×1
  Components: ALUMI-01, AIR
  Description: Metric Units with C, BAR, GCAL/HR, and CUM
- **`Solids Modeling/Potassium Chloride and Economics/1. Potassium Chloride Crystallization_BaseCase Demo.bkp`**
  Property method: ELECNRTL | 27 blocks
  Main blocks: Mixer×6, FSplit×2, Screen×2, Crusher×2, Classifier×2
  Components: KCL, CO2, H2O, N2, O2, KCL-S, "K+", CL-
  Description: User-defined units set
- **`Solids Modeling/Potassium Chloride and Economics/2. Potassium Chloride Crystallization_DesignAlternative.bkp`**
  Property method: ELECNRTL | 32 blocks
  Main blocks: Mixer×8, FSplit×3, Crusher×3, Screen×2, Classifier×2
  Components: KCL, CO2, H2O, N2, O2, KCL-S, "K+", CL-
  Description: User-defined units set
- **`Solids Modeling/PSD Definition/1 Empty mesh.bkp`**
  1 blocks
  Main blocks: Crusher×1
  Description: User-defined units set
- **`Solids Modeling/Spray Drying/Spray Dryer Example.bkp`**
  Property method: IDEAL | 8 blocks
  Main blocks: Mixer×2, Dryer×1, Pump×1, Compr×1, Heater×1
  Components: WATER, AIR, AMMON-01
  Description: User-defined units set

## Upstream

Upstream oil and gas: downhole, separation processes.

- **`Upstream/Aspen_Plus_Scaling_Model.bkp`**
  1 blocks
  Main blocks: Flash2×1
  Components: "BA+2", "CA+2", "SR+2", "MG+2", "NA+", "H3O+", "FE+2", SO4-2, CL-, OH-, HCO3-, CO3-2
  Description: Metric Units with C, BAR, GCAL/HR, and CUM
- **`Upstream/Aspen_Plus_Scaling_Model_BaCO3_CO2_H2O.bkp`**
  1 blocks
  Main blocks: Flash2×1
  Components: "BA+2", CO3-2, "BACO3(S
  Description: Metric Units with C, BAR, GCAL/HR, and CUM
- **`Upstream/Aspen_Plus_Scaling_Model_CO2_CaCO3_H2O.bkp`**
  1 blocks
  Main blocks: Flash2×1
  Components: "CA+2", CO3-2, HCO3-, H2O, "CACO3(S
  Description: Metric Units with C, BAR, GCAL/HR, and CUM
- **`Upstream/Aspen_Plus_Scaling_Model_CO2_MgO_H2O.bkp`**
  1 blocks
  Main blocks: Flash2×1
  Components: "MG++", CO3--, HCO3-, "H3O+", OH-, CO2, H2O, MGO, MGCO3-3W, MGCO3-5W, "MG(OH
  Description: Metric Units with C, KG/SQCM, GCAL/HR, and CUM
- **`Upstream/Aspen_Plus_Scaling_Model_CO2_SrCO3_H2O.bkp`**
  1 blocks
  Main blocks: Flash2×1
  Components: "SR+2", CO3-2, HCO3-, H2O, "H3O+", CO2, OH-, "SRCO3(S
  Description: Metric Units with C, BAR, GCAL/HR, and CUM
- **`Upstream/Aspen_Plus_Scaling_Model_Na2SO4_BaSO4_H2O.bkp`**
  1 blocks
  Main blocks: Flash2×1
  Components: "BA+2", SO4-2, H2O, "BASO4(S
  Description: User-defined units set based on SI
- **`Upstream/Aspen_Plus_Scaling_Model_Na2SO4_CaSO4_H2O.bkp`**
  1 blocks
  Main blocks: Flash2×1
  Components: "NA+", "CA+2", SO4-2, H2O, "SODIU(S
  Description: Metric Units with C, BAR, GCAL/HR, and CUM
- **`Upstream/Aspen_Plus_Scaling_Model_Na2SO4_SrSO4_H2O.bkp`**
  1 blocks
  Main blocks: Flash2×1
  Components: "NA+", "SR+2", SO4-2, H2O, "SRSO4(S
  Description: All streams
- **`Upstream/Aspen_Plus_Scaling_Model_NaCl_Na2SO4_H2O.bkp`**
  1 blocks
  Main blocks: Flash2×1
  Components: NACL, NA2SO4, H2O, "NA+", "NACL(S
  Description: Metric Units with C, BAR, GCAL/HR, and CUM

