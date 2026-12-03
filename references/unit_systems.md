# Unit Systems and Input Units — consolidated reference (v3.2.0)

> **What this file is.** The single authority for "which unit does a value get written in" in Aspen Plus V11 / V14 —
> for COM tree nodes (`.Value`), for `.bkp`/`.inp` text surgery unit codes (`<type> <index>`), and for
> comparing/porting results between unit sets. It consolidates what used to be scattered over recipes
> §2, §18, §19.2, §21.2, §28.4, §28.7, §31.7/§31.8, §32.5 plus the new per-unit-set tables below.
>
> **Evidence provenance** (all on this machine, V11.0):
> - `D:\Aspen V11\Aspen Plus V11.0\Engine\Xeq\rcunits.dat` (and `Engine\Toolkit\rcunits.dat`) — the complete
>   **physical-type → unit-array** table shipped by AspenTech; every `<type> <index>` in this file is read from it.
> - `D:\Aspen V11\OOMF V11.0\include\uomtab.h` — the numbered **physical-type list** (`PT_*` constants, 0–146).
> - `D:\Aspen V11\OOMF V11.0\include\rtuom.h` — Aspen's own statement of the index scheme and of the
>   "Kelvin sits at positions 1 and 3 of the temperature array (SI and MKS)" duplication.
> - `C:\ProgramData\AspenTech\Aspen Plus V11.0\HtmlHelp\Subsystems\setup\...` — Unit Sets form help.
> - 180 native `.bkp` files in the official example library `D:\workBuddy-skills\Examples\` — mined for
>   `IN-UNITS INSET=…`, `UNITSET BASESET = … ( … )` tuples, coded values and `UNITROW/UNITLABEL` records.
> - Field-verified COM behaviour from recipes §2/§18/§28.7/§31.8/§32.5.
>
> **Version note (V14).** The `<physical type> <index>` code scheme and every table in this file are **version-stable across V11 → V14** — AspenTech keeps the same physical-type numbering and the same unit arrays in `rcunits.dat`, so this authority applies to both. On a V14 machine the same file lives under the V14 install path (e.g. `D:\Aspen V14\Aspen Plus V14.0\Engine\Xeq\rcunits.dat`); the Python constants / factors do not change. (V14's ProgID suffix is community-unverified — connect with the versionless `Apwn.Document`; see recipes §1.1.)

---

## 1. The model: `<physical type> <index>`

Every dimensional value in Aspen carries a two-number unit code — `<type> <index>` (also written as a pair of
indices in the OOMF API):

- **type** = the physical quantity, in the ASPEN/RT-OPT numbering **0–146**. `0` = untyped (plain number),
  `44` = dimensionless, `22` = temperature, `20` = pressure … Full list = `uomtab.h`, names = `rcunits.dat`.
- **index** = the **position (1-based) of the unit inside that type's unit array** in `rcunits.dat`.

A **unit set** is nothing more than *one index per physical type*: a "column" through the table. The three
built-in base sets are:

| Base set | Default index | Why |
|---|---|---|
| `SI` | **1** | position 1 of each array is the SI unit (K, N/sqm, kg/sec, kmol/sec, cum, meter, J/kmol …) |
| `ENG` | **2** | position 2 is the English unit (F, psia, lb/hr, lbmol/hr, cuft, ft, Btu/lbmol …) |
| `MET` | **3** | position 3 is the metric/engineering unit (K, atm, kg/hr, kmol/hr, l, meter, cal/mol …) |

Aspen states this duplication itself (`rtuom.h`): *"Kelvin, abbreviated {K}, appears in positions 1 and 3 of
temperature's array because Kelvin is both the SI and MKS unit for temperature."* Temperature is the
canonical case: `1=K, 2=F, 3=K, 4=C, 5=R`.

**Named unit sets** (`METCBAR`, `METCHEM`, `METSOLID`, `SET1`, `REPORT`, `ENGPETRO`, …) are *user-defined
sets*: a base plus a handful of overridden indices. In `.bkp` text they appear as

```
? SETUP GLOBAL ? \ "IN-UNITS" INSET = METCBAR \
? SETUP "UNITS-SET" METCBAR ? \ DESCRIPTION DESCRIPTION = "User-defined units set" \
\ MMLOCAL \ \ UNITSET BASESET = MET ( 3 3 3 … 5 3 4 3 … 1 3 3 … 7 3 3 3 3 3 3 3 3 ) \ ?
```

The parenthesised tuple has **146 entries** = the index chosen for physical types 1…146. Unmodified entries
repeat the base set's default (3 for `MET`, 1 for `SI`, 2 for `ENG`); every other value is an override.

> ⚠️ **Named sets are per-file definitions, not global standards.** `METCBAR` in one file can be °C/bar/m³
> while another `METCBAR` uses MPa (real case: the Chapter-10 REQUIL example writes `PRES = 0.1013 <20> <20>`,
> i.e. MPa, for 1 atm). Either read the file's own `UNITSET BASESET = … ( … )` tuple or read back a value and
> check it against a physical anchor. Never assume.

**Per-section unit sets.** A document can hold several sets at once; each section/object is *tagged* with the
set its stored numbers belong to (`; "SET1" ;`, `; "SET2" ;`, `; "METCBAR_MOLE" ;` — the `_MOLE`/`_MASS`
suffix is the flow basis). Real case (`case14` blueprint): the flowsheet runs in `SET1` while the particle-size
grid lives in a second set `SET2` (`BASESET = ENG`), so the PSD numbers are stored in **feet** even though the
flowsheet is metric. `\Data\Setup\Global\Input\INSET` only controls the *global input* set.

---

## 2. Physical types used by this skill (index → unit)

Read straight out of `rcunits.dat`. Only the leading indices are shown; the file has the rest
(`PRESSURE` 37 units, `MASS-FLOW` 50, `VOLUME-FLOW` 40 …).

| type | quantity | index → unit |
|---|---|---|
| 0 | UNTYPED | – (plain number, e.g. fractions written `<0> <0>`) |
| 2 | COMPOSITION | 1=mol-fr, 2=mol-fr, 3=mol-fr, **4=mass-fr** |
| 3 | DENSITY | **1=kg/cum**, 2=lb/cuft, 3=gm/cc, 4=lb/gal, 5=gm/cum, 6=gm/ml, 7=lb/bbl |
| 5 | ENERGY | 1=J, 2=Btu, 3=cal, 4=kcal, 5=kWhr, 6=ft-lbf, 7=GJ, 8=kJ, 9=N-m, 10=MJ, 11=Mcal, 12=Gcal, 13=MBtu, 14=MMBtu |
| 6 | ENTHALPY | 1=J/kmol, 2=Btu/lbmol, **3=cal/mol**, 4=J/kg, 5=Btu/lb, 6=cal/gm, 7=MBtu/lbmol |
| 7 | ENTROPY | 1=J/kmol-K, 2=Btu/lbmol-R, **3=cal/mol-K**, 4=J/kg-K, 5=Btu/lb-R, 6=cal/gm-K |
| 9 | FLOW | 1=kg/sec, 2=lb/hr, **3=kg/hr**, 4=lb/sec, 5=Mlb/hr, 6=tons/day, 7=Mcfh, 8=tonne/hr |
| 10 | MASS-FLOW | 1=kg/sec, 2=lb/hr, **3=kg/hr**, 4=lb/sec, 5=Mlb/hr, 6=tons/day, 7=gm/sec, 8=tonne/hr |
| 11 | MOLE-FLOW | 1=kmol/sec, 2=lbmol/hr, **3=kmol/hr**, 4=MMscfh, 5=MMscmh, 6=mol/sec, 7=lbmol/sec, 8=scmh |
| 12 | VOLUME-FLOW | 1=cum/sec, 2=cuft/hr, **3=l/min**, 4=gal/min, 5=gal/hr, 6=bbl/day, 7=cum/hr, 8=cuft/min |
| 13 | ENTHALPY-FLOW | 1=Watt, 2=Btu/hr, **3=cal/sec**, 4=J/sec, 5=GJ/hr, 6=kcal/hr, 7=MMkcal/hr, 8=MMBtu/hr, 14=kW, 18=Gcal/hr |
| 15 | MOLE-HEAT-CAP | 1=J/kmol-K, 2=Btu/lbmol-R, **3=cal/mol-K**, 4=kcal/mol-K, 5=tcal/mol-K, 6=Pcu/lbmol-K, 7=kJ/kmol-K |
| 16 | HEAT-TRANS-COEFF | 1=Watt/sqm-K, 2=Btu/hr-sqft-R, 3=cal/sec-sqcm-K, 4=kcal/sec-sqm-K, **5=kcal/hr-sqm-K**, 6=Pcu/hr-sqft-K, 7=kW/sqm-K |
| 17 | LENGTH | **1=meter, 2=ft, 3=meter, 4=cm, 5=in, 6=mu(µm), 7=mm**, 8=mile, 9=km, 10=angstrom, 11=Mft, 12=micron |
| 18 | MASS | 1=kg, 2=lb, **3=kg**, 4=gm, 5=ton, 6=Mlb, 7=tonne, 8=L-ton, 9=MMlb |
| 19 | POWER | 1=Watt, 2=hp, **3=kW**, 4=Btu/hr, 5=cal/sec, 6=ft-lbf/sec, 7=MW, 8=GW, 9=MJ/hr, 10=kcal/hr |
| 20 | PRESSURE | 1=N/sqm, 2=psia, **3=atm**, 4=lbf/sqft, **5=bar**, 6=torr, 7=in-water, 8=kg/sqcm, 9=mmHg, 10=kPa, 11=mm-water, 12=mbar, 13=psig, 14=atmg, 15=barg, **19=Pa, 20=MPa**, 21=Pag, 22=kPag, 23=MPag, 24=mbarg, 35=psi, 37=bara |
| 21 | SURFACE-TENSION | 1=N/m, **2=dyne/cm**, 3=dyne/cm, 4=lbf/ft, 5=mN/m |
| 22 | TEMPERATURE | **1=K, 2=F, 3=K, 4=C**, 5=R |
| 23 | THERMAL-COND | 1=Watt/m-K, 2=Btu-ft/hr-sqft-R, **3=kcal-m/hr-sqm-K**, 4=Btu-in/hr-sqft-R, 10=kW/m-K |
| 24 | TIME | **1=sec, 2=hr, 3=hr**, 4=day, 5=min, 6=year, 7=month, 8=week, 9=nsec, 10=oper-year |
| 25 | VELOCITY | **1=m/sec, 2=ft/sec, 3=m/sec**, 4=mile/hr, 5=km/hr, 6=ft/min |
| 26 | VISCOSITY | 1=N-sec/sqm, **2=cP, 3=cP**, 4=lb/ft-hr, 5=mN-sec/sqm, 6=p, 7=gm/sec-cm, 8=dyn-sec/sqcm, 9=Pa-sec |
| 27 | VOLUME | **1=cum (m³), 2=cuft, 3=l (L)**, 4=cuin, 5=gal, 6=bbl, 7=cc, 8=kcum, 9=Mcum, 12=ml, 13=kl |
| 28 | FREQUENCY | 1=Hz, **2=rpm, 3=rpm**, 4=rad/sec, 5=rps, 6=krpm |
| 31 | DELTA-T | **1=K, 2=F, 3=K, 4=C**, 5=R, 6=DELTA-K, 7=DELTA-F, 8=DELTA-C, 9=DELTA-R |
| 33 | HEAD | 1=J/kg, 2=ft-lbf/lb, 3=m-kgf/kg, 4=sqm/sqsec, 5=inch, 6=ft, **7=meter**, 8=kJ/kg, 13=ft-head, 14=meter-head |
| 37 | MOLE-DENSITY | **1=kmol/cum**, 2=lbmol/cuft, **3=mol/cc**, 4=lbmol/gal, 5=mol/l |
| 38 | MASS-DENSITY | **1=kg/cum**, 2=lb/cuft, 3=gm/cc, 4=lb/gal, 5=gm/cum, 6=gm/ml |
| 39 | MOLE-ENTHALPY | 1=J/kmol, 2=Btu/lbmol, **3=cal/mol**, **4=kcal/mol**, 5=tcal/mol, 6=MMkcal/mol, 10=kJ/kmol, 12=MJ/kmol, 13=kcal/kmol, 18=kJ/mol |
| 40 | MASS-ENTHALPY | 1=J/kg, 2=Btu/lb, **3=cal/gm**, **4=kcal/kg**, 5=MMkcal/kg, 9=kJ/kg, 10=MJ/kg, 12=MBtu/lb |
| 41 | MOLE-ENTROPY | 1=J/kmol-K, 2=Btu/lbmol-R, **3=cal/mol-K**, 4=kcal/mol-K, 5=kJ/kmol-K |
| 43 | MOLE-VOLUME | **1=cum/kmol**, 2=cuft/lbmol, **3=cc/mol**, 4=ml/mol, 5=bbl/mscf |
| 44 | DIMENSIONLESS | 1…5 = Unitless |
| 45 | DIPOLE-MOMENT | 1=(J*cum)**.5, 2=(Btu*cuft)**.5, **3=debye**, 4=(kJ*cum)**.5, 5=C*m |
| 49 | MASS-HEAT-CAP | 1=J/kg-K, 2=Btu/lb-R, **3=cal/gm-K**, 4=kcal/gm-K, 6=kJ/kg-K, 7=Btu/lb-F |
| 50 | UA | 1=J/sec-K, 2=Btu/hr-R, **3=cal/sec-K**, 4=kJ/sec-K, 5=kcal/sec-K, 6=kcal/hr-K, 8=kW/K |
| 51 | MOLES | **1=kmol, 2=lbmol, 3=kmol**, 4=scm, 5=MMscf, 6=Mscf, 7=MMscm, 8=mol, 9=scf |
| 52 | WORK | **1=J, 2=hp-hr, 3=kW-hr**, 4=ft-lbf, 5=kJ, 6=N-m, 7=MJ, 8=MBtu |
| 53 | HEAT | 1=J, 2=Btu, **3=cal**, 4=kcal, 5=MMkcal, 6=MMBtu, 9=kJ, 10=GJ, 12=MJ, 13=Mcal, **14=Gcal**, 15=MBtu, 16=kW-hr |
| 64 | MOLE-CONC | 1=kmol/cum, 2=lbmol/cuft, **3=mol/cc**, **4=mol/l**, 5=mmol/cc, 6=mmol/l |
| 70 | MASS-FLUX | 1=kg/sqm-s, 2=lb/sqft-hr, **3=kg/sqm-hr**, 4=lb/sqft-s, 5=gm/sqcm-s |
| 74 | PDROP-PER-HT | 1=N/cum, 2=in-water/ft, 3=mm-water/m, **4=mbar/m**, 5=mmHg/ft |
| 75 | PRESSURE-DROP | 1=N/sqm, 2=psi, **3=atm**, 4=lbf/sqft, **5=bar**, 6=torr, 7=in-water, 8=kg/sqcm, 9=mmHg, 10=kPa, 11=mm-water, 12=mbar, 17=Pa, 18=MPa, 19=psia |
| 80 | HEAT-FLUX | 1=Watt/m, 2=Btu/hr-ft, **3=cal/sec-m**, 4=J/sec-m, 10=kW/m |
| 84 | VFLOW-LENGTH | 1=sqm/sec, 2=gpm/ft, 3=sqcm/sec, 4=sqm/hr, 5=sqft/min, 6=gpm/in |
| 89 | MOLE-FLOW-LENGTH | 1=kmol/sec-m, 2=lbmol/hr-ft, **3=kmol/hr-m**, 4=mol/sec-m |
| 100 | VFLOW-RPM | 1=cum/sec/rpm, 2=cuft/hr/rpm, **3=l/min/rpm**, 4=gal/min/rpm |
| 101 | F-FACTOR | 1=(kg-cum)**.5/sec, 2=(lb-cuft)**.5/hr, 3=(gm-l)**.5/min, 4=(lb-gal)**.5/min |
| 116 | MASS-PER-LENGTH | 1=kg/m, 2=lb/ft, 3=kg/m, 4=kg/cm … |
| 136 | WEIR-LOAD | 1=cum/sec-meter, 2=gpm/ft, **3=cum/hr-meter**, 4=cuft/min-ft, 5=l/hr-meter, 6=cc/sec-cm |
| 138 | SHORT-LENGTH | **1=meter, 2=ft, 3=meter, 4=cm, 5=in, 6=mu(µm), 7=mm** (identical to type 17) |
| 139 | MOLE-WEIGHT | 1=g/mol, 2=lb/lbmol, **3=kg/kmol**, 4=g/kmol, 5=kg/mol |

---

## 3. Named unit sets seen in the shipped example library

20 distinct sets appear across the 180 native `.bkp` files. Their decoded overrides (relative to the base)
for the types that matter:

| set | base | decoded meaning of the overrides |
|---|---|---|
| `SI` | SI | pure SI: K · N/sqm · kg/sec · kmol/sec · cum · meter · J/kmol · Watt/m-K · kmol/cum · N/m |
| `MET` | MET | K · atm · kg/hr · kmol/hr · l · meter · cal/mol · kcal-m/hr-sqm-K · mol/cc · dyne/cm |
| `METCBAR` | MET | **bar** (20=5) · **°C** (22=4) · **ΔT °C** (31=4) · **PD bar** (75=5, 82=5) · **m³** (27=1) · **cum/hr** (12=7) · **Gcal** (53=14) · **kcal/mol** (39=4) · **kcal/kg** (40=4) · **kg/cum** (38=1) · **kmol/cum** (37=1) · **kcal/hr-sqm-K** (16=5) · head=m (33=7) |
| `METCHEM` | MET | in practice the same tuple as `METCBAR` in the shipped electrolyte cases (°C/bar/m³/metric heats) — the difference is the chemistry/electrolyte set-up, not the units |
| `METSOLID` / `SET1` / `REPORT` (MET-based) | MET | same family as `METCBAR` (metric-engineering with °C, bar, m³) |
| `REPORT` (SI-based) | SI | °C (22=4) · bar (20=5) · PD bar (75=5) · cum/hr (12=7) · **mm** for short lengths (17=6 → µm … note: this one uses `17=6`) · kW (19=3) · kg/hr (10=3) · kmol/hr (11=3) · kJ (5=10, 53=12) |
| `ENG` | ENG | pure English: **°F** · **psia** · lb/hr · lbmol/hr · cuft · **ft** · Btu/lbmol · Btu-ft/hr-sqft-R · lb/cuft |
| `ENGPETRO` | ENG | English with bbl/gal-volume-flow variants (`27=6` bbl, `53=6` MMBtu) |
| `METSPEC` | ENG | ENG base with metric-density overrides (`37=4` lbmol/gal, `38=4` lb/gal, `138=5` in) |
| `SET2` (case14 PSD grid) | ENG | all-2 ENG set used for the particle-size grid → **sizes in ft** |
| `ENGPETRO`, `ENGPHARM`, `METBARC`, `METER…` | ENG/MET | sector variants (pharma/petroleum/demin-water) |

Rule of thumb for this skill: **`MET` = K/atm/L/m/cal·mol/cal·sec** and
**`METCBAR` = °C/bar/m³/kcal·mol/Gcal** — both are °C-vs-K apart and differ in volume (L vs m³) and
heat-transfer units. `METCHEM` behaves like `METCBAR` for the units and adds the electrolyte chemistry.

---

## 4. What a COM node's `.Value` is in (the practical table)

`node.Value = x` is always interpreted in **the physical type's unit for the document's active unit set**
(recipes §21.2). Fill the type in from §2 and you can predict any node:

| node (examples) | type | SI | MET | METCBAR | METCHEM | ENG |
|---|---|---|---|---|---|---|
| `Input\TEMP`, `TEMP\MIXED`, `Input\B_TEMP`, `RES_TEMP` | 22 | K | **K** | **°C** | **°C** | °F |
| `Input\PRES`, `PRES1`, `B_PRES`, `RES_PRES`, `PDROP` | 20 | N/sqm | **atm** | **bar** | bar | psia |
| stream `Input\TOTFLOW` mass basis, `RES_MASSFLOW` | 10 / 9 | kg/sec | **kg/hr** | kg/hr | kg/hr | lb/hr |
| stream component flow, `MOLEFLOW\MIXED\…` | 11 | kmol/sec | **kmol/hr** | kmol/hr | kmol/hr | lbmol/hr |
| `RES_VOLFLOW` | 12 | cum/sec | **l/min** | cum/hr | cum/hr | cuft/hr |
| block `Input\VOL` (RCSTR/RPlug volume) | 27 | cum | **l (liter!)** | **cum** | cum | cuft |
| `Output\QNET`, `QCALC`, `COND_DUTY`, `REB_DUTY`, `HMX_FLOW` | 13 | Watt | **cal/sec** | **Gcal/hr** | Gcal/hr | Btu/hr |
| `Output\HMX` | 6 | J/kmol | **cal/mol** | kcal/mol | kcal/mol | Btu/lbmol |
| `Output\HMX_MASS` | 40 | J/kg | **cal/gm** | kcal/kg | kcal/kg | Btu/lb |
| `Output\B_TEMP`, tray/stage temperature | 22 | K | K | °C | °C | °F |
| diameter/height/tray spacing, `CAT-RHO`, densities | 17 / 3 / 38 | meter, kg/cum | m, gm/cc | m, kg/cum | m, kg/cum | ft, lb/cuft |
| column head, `HEAD_CAL` | 33 | J/kg | m-kgf/kg | **meter** | meter | ft-lbf/lb |
| `TRAY*` spacing / `SHORT-LENGTH` fields | 17 / 138 | meter | m | mm (where overridden) | mm | ft |

Field-verified anchors (recipes §2/§18/§28.7/§31.8/§32.5):

- Under `MET`: writing `TEMP = 353.15` gives 80 °C; writing `TEMP = 80` gives 80 K = −193 °C (this is *the*
  classic false-run trap — flash/condensation flowsheets silently produce all-liquid).
  `PRES` is atm (1.01325 = 1 atm).
- **Crystallizer is the one node-level exception**: its `Input\TEMP` is °C even under `MET`
  (write 30.0 = 30 °C; writing 303.15 is read as 303 °C). Treat crystallizer temperature as `°C`.
- `QNET`/`QCALC`/`HMX_FLOW` = **cal/s** under MET (×4.1868 → W; ×3600/4.1868 → kcal/h). This is *not* the
  POWER type (19, MET = kW) but **ENTHALPY-FLOW (13, index 3 = cal/sec)** — that is why the number looks
  like cal/s.
- `RES_VOLFLOW` = **L/min**, not m³/h (VOLUME-FLOW index 3). Two-step conversion recipe in recipes §23.4.
- `VOL = 1.` under MET/MET_MOLE is **1 litre**, not 1 m³ (1000× residence-time error) — recipes §28.7 trap 4.
- `HMX` = cal/mol, `HMX_MASS` = cal/g under MET.
- **`<17> <2>` is FEET, not inches** (LENGTH index 2 = ft). Correction to the v2.8.0 note: the `case14`
  particle-size grid is stored in a second unit set `SET2` (`BASESET = ENG`) as `<17> <2>` = ft — the grid
  step `0.00019685039 ft` is exactly **0.06 mm**, matching the mm grid in `examples/solids_constants.py`.
  If you need inches use index 5, µm index 6, mm index 7 (all types 17 and 138 share this array).

---

## 5. Unit sets in `.bkp` text: the negative flow/fraction codes

Stream and block records for **flows and fractions** are written with a *negative* first number (a separate
legacy enumeration — do not confuse it with the 0–146 physical types; neither `uomtab.h` nor `rcunits.dat`
contains it). The second number is still the index in that quantity's array. Observed and field-verified:

| code | meaning | typical record |
|---|---|---|
| `<-1> <0>` | dimensionless ratio (reflux ratio, RDV fraction) | `"COL-SPECS" BASIS-RDV = 1 <-1> <0> BASIS-RR = 1.2 <-1> <0>` |
| `<-2> <0>` | composition fraction (assay / light-ends basis) | `LEBASISFRAC CID = C2 FRAC = 0.050 <-2> <0>` |
| `<-3> <0>` | **mass fraction** | `CID = SUCROSE FLOW = .90 <-3> <0>` (with `BASIS = MASS-FRAC`) |
| `<-4> <0>` | **mole fraction** | `CID = O2 FLOW = .210 <-4> <0>` (with `BASIS = MOLE-FRAC`) |
| `<-5> <0>` | fraction (0–1) in pharma/user sets | `FRAC = 0.35 <-5> <0>` |
| `<-80> <index>` | **total mass flow** (index = MASS-FLOW column of the section's set) | `FLOWBASE = MASS TOTFLOW = 1000.0 <-80> <3>` → 1000 kg/h under MET |
| `<-89> <index>` | **total mole flow** (index = MOLE-FLOW column) | `FLOWBASE = MOLE TOTFLOW = 1. <-89> <3>`; RadFrac `BASIS-D = 200 <-89> <2>` |
| `<-98> <index>` | standard-volume flow (`BASIS = "STDVOL-FLOW"`) | `TOTAL = 70000. <-98> <0>` |
| `<-99> <index>` | **volume flow** | `FLOWBASE = VOLUME TOTFLOW = 118. <-99> <7>` |
| `<-218>`, `<-409>` | stage/tray holdup volume (`MMLR`, `LHLDP`; index 1 = cum under MET) | `LHLDP = 2.831684E-003 <-218> <1>` |
| `<-470>`, `<-519>` | equipment/stream-specific flow codes (electrolyte cases) | `TOTAL = 3.3813 <-519> <0>` |

Practical rule for surgery: **copy the code together with the value from a working native file** and convert
the number into that file's own set if you are transposing between documents (recipes §28.4/§31.7).
Never invent the first number; harvest it.

---

## 6. Switching and comparing unit sets

**Writing `INSET`** — `tree.FindNode(r"\Data\Setup\Global\Input\INSET").Value = "MET"`:

| change | observed cost on this machine |
|---|---|
| `ENG → MET` | instant |
| `MET → METCHEM` | ≈ 28 s |
| `ENG → METCHEM` (default doc → chemistry set) | **hangs (>5 min, no response)** — build the document in an intermediate set first, or start from a `.bkp` that is already in the target set |

Recommended practice: pick the set **once at document creation** and then work in it. Recipes §31.8 records
the working pattern — build in `MET` (K / atm / kmol·hr) and convert inputs yourself
(`0.98 bar → 0.98/1.01325 atm`, `150 °C → 423.15 K`).

**Comparing results across sets** — the number you read is in the *document's* set, not in a fixed one:

| quantity | MET read | METCHEM read | conversion |
|---|---|---|---|
| stream/column temperature | 331.6 (K) | 57.87 (°C) | identical physics; `T[K] = T[°C] + 273.15` (diff was 0.17 °C in the HCl case) |
| pressure | 0.98 (atm) | 0.98 (bar) | ×1.01325 |
| volume flow | l/min | cum/hr | ×0.06 |

So: **convert before comparing** — otherwise you "discover" a fault that does not exist (recipes §31.8).

---

## 7. Probe recipe — verify the unit of any node in 30 s

Do not guess; measure. Three deterministic methods (recipes §19.2):

```python
# Method 1 - physical anchor (works for T, P, phase-sensitive nodes)
tree.FindNode(r"\Data\Streams\S1\Input\TEMP").Value = 80.0     # candidate: K?
app.Engine.Run2(); ...
# read the block output: if the outlet is ~80 K (-193 C) the input was K; if ~80 C it was C.
# Water/1 atm is a handy anchor: 373.15 (K) or 100 (C) both mean "boiling".

# Method 2 - read the label Aspen itself stores for the section (works for parameter records)
#   ; "METCBAR_MOLE" ;  ...  UNITROW = 22 UNITLABEL = C     -> section set = METCBAR, temperature = degC
#   ; "SI_MOLE" ;       ...  UNITROW = 20 UNITLABEL = "N/sqm" -> SI, pressure = Pa
# (grep the exported .bkp/.inp for UNITROW / TUNITLABEL in the section you care about)

# Method 3 - decode the code with the shipped table (offline, exact)
#   rcunits.dat  ->  <type> <nunits> <NAME> ...  then nunits lines of "<unit> <SI-factor>"
#   index = 1-based line position inside the block
def unit_label(rcunits_path, phystype, index):
    """Return the unit name for <phystype> <index>, e.g. unit_label(f, 17, 2) == 'ft'."""
    cur, seen = None, 0
    for line in open(rcunits_path, encoding="latin-1"):
        if line.startswith("/*"):
            continue
        head = line.split()
        if len(head) == 5 and head[0].isdigit() and head[1].isdigit():
            cur, seen = int(head[0]), 0
            continue
        if cur == phystype:
            seen += 1
            if seen == index:
                return line.split()[0]
    return None
```

`rcunits_path` on this machine: `D:\Aspen V11\Aspen Plus V11.0\Engine\Xeq\rcunits.dat`
(duplicate: `Engine\Toolkit\rcunits.dat`; on V14 it is `D:\Aspen V14\Aspen Plus V14.0\Engine\Xeq\rcunits.dat`).

Convert a value between indices of the same type with the SI factors in the same file
(`value_SI = value × factor`), e.g. `0.00019685039 ft × 0.3048 = 6e-5 m = 0.06 mm`.

---

## 8. Checklist before writing any dimensional value

1. Which **unit set** is the document in? (`INSET` for the global input set; for `.bkp` text work, read the
   file's `UNITSET BASESET = … ( … )` tuple **per section**, not once for the whole file.)
2. Which **physical type** is this node/record? (§4 table, or the `*_TYPE`/`UNITROW` hints.)
3. Which **index** does the set use for that type? (§2/§3; base = 1/2/3 for SI/ENG/MET.)
4. Write the value in that unit — or convert explicitly and say so in a comment.
5. When transposing a sentence between `.bkp` files, carry the unit code with the number (§5) and, if the two
   files use different unit sets, convert the number too (recipes §28.4).
6. When reading results, convert to the set you are comparing against **before** declaring a discrepancy.
