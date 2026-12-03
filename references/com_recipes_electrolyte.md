# §44 Electrolyte Wizard — from-scratch ELECNRTL electrolyte setup (V11 field-tested core)

> **Companion volume to [`com_recipes.md`](com_recipes.md).** This file holds **§44 only**: the
> **Electrolyte Wizard** — a reusable, decision-tree-driven procedure for setting up *any*
> electrolyte system (acid-gas absorption, brine, caustic/amine scrubbing, acid/base
> neutralization, electrolytic processes) from scratch via COM.
>
> It generalizes **§31** (the HCl two-column absorption case, field-tested 2026-09 in
> `examples/case13_hcl_absorption.py`) into a wizard. **Every node path below was
> field-tested in §31 / case13** — the wizard adds the qualification decision tree, the
> true- vs apparent-component choice, and a reusable `common_aspen.setup_electrolyte()`
> helper so you never re-derive the wiring. It also adds a **self-contained** verified
> example `examples/case27_electrolyte_wizard.py` (no external source bkp needed).
>
> Reusable helper: `common_aspen.setup_electrolyte()` (global wiring; sets `GHEN=GLOBAL`
> only when Henry gases are given), `common_aspen.add_henry_comps()`,
> `common_aspen.write_chemistry_scalars()`, `common_aspen.strip_block_true_comps()`
> (the TRUE-COMPS=YES deadlock guard), and `common_aspen.connect_open()` — the **only**
> safe way to reload the post-surgery `.bkp` (a fresh instance + `InitFromFile`; never
> `connect()` then `InitFromFile`, which double-inits and raises `(2041) 无法打开文件`).

---

## 44.0 When to use the electrolyte wizard (system qualification)

> This is the electrolyte branch of the §0.5 auto-select decision tree. Use it whenever the
> user's system contains **any ionic species — inorganic OR organic** (v3.10.0 rule:
> inorganic ions Na⁺/Cl⁻/SO₄²⁻/H⁺/OH⁻/metal ions … as well as organic ions such as
> carboxylates, amine salts, quaternary ammonium, sulfonates, ionic-liquid ions) —
> not just a dissolved salt or an acid/base pair.

**Qualify → ELECNRTL (no doubt) when any of these hold:**
- **Any ionic species is present in the component list (inorganic or organic) → ELECNRTL is the preferred property method** — this is the mandatory first check of the qualification.
- Acid-gas absorption / stripping: CO₂, SO₂, H₂S, HCl, NH₃, MEA / amine scrubbing, hot carbonate, caustic soda, mineral acid.
- Brine / seawater / electrolyte solutions where speciation matters (Na⁺/Cl⁻/H⁺/OH⁻ …).
- Any acid–base neutralization or electrolytic process.

**Do NOT use the electrolyte wizard for:**
- Non-electrolyte VLE/LLE → NRTL / UNIQUAC / UNIFAC (§0.5).
- Polymers → POLYNRTL.
- Ionic liquids → the ENRTL family (still electrolyte-class, but a different property package).

Once qualified, write the method into `\Data\Properties\Specifications\Input\GOPSETNAME`
(and `GBASEOPSET`) and state in one sentence why — *before* adding any component.

---

## 44.1 Wizard step 1 — choose the component method (true vs apparent)

> Aspen's **Electrolyte Wizard (Elec Wizard)** presents this as its final step. The two
> methods give the **identical simulation physics** — they differ *only* in how results are
> reported:

| Setting | Report form | COM node | When to use |
|---|---|---|---|
| `GTRUE_COMPS = YES` | **True-component** — results reported as the ions/solids that actually exist (`Na+`, `Cl-`, `NACL(S)`) | `GTRUE_COMPS = "YES"` | **Wizard-recommended default.** Use whenever you want to *read* ion flows (the §44.7 chemistry-in-effect test reads `H+`/`Cl-` directly — only possible in this method). |
| `GTRUE_COMPS = NO` | **Apparent-component** — results reported as the pre-dissociation form only (`NACL`, `HCL`); ions are not shown | `GTRUE_COMPS = "NO"` | Use when you only need the conventional-component balance and want to suppress ion output. Chemistry still runs; you detect it indirectly (case13 saw `S3.HCL` drop 51.7 → 27.7). |

> ⚠️ **The deadlock is BLOCK-level, not this global switch.** §31.1's engine-hang was caused by
> writing block-level `\Data\Blocks\{b}\Input\CHEMISTRY=GLOBAL` + `CHEM_METHOD=YES`, which appends
> `TRUE-COMPS = YES` **at the block level** and conflicts with the *global* `GTRUE_COMPS`. Setting
> `GTRUE_COMPS = YES` **globally** (the wizard's recommendation) is perfectly safe — the hang only
> appears when a block-level `TRUE-COMPS = YES` contradicts a global `GTRUE_COMPS = NO`. **Rule:
> govern everything from the global nodes; never write block-level `CHEMISTRY`/`CHEM_METHOD`.**
> The wizard helper therefore defaults to `true_comps="YES"`.

## 44.1b The GUI Electrolyte Wizard — 5 steps mapped to COM (reference)

> The GUI Elec Wizard is what the user clicks; via COM we reproduce its effect node-by-node.
> Knowing the wizard's prompts tells you exactly which COM nodes to set. (Source: 化工研学社
> "Aspen Plus电解质向导的使用及表观或者真实组分的选择", 2020-05-17.)

| # | GUI wizard step | What it does | COM equivalent in this skill |
|---|---|---|---|
| 1 | Enter **water + conventional components** (e.g. `NACL`), then launch the wizard | Registers the feed species | `add_comps(tree, ["H2O", "NACL"])` (§3) |
| 2 | **Data source** — default (Aspen databank) | Picks the equilibrium-data source | implicit — the reaction clause carries the databank `A` constant (§44.5) |
| 3 | **Electrolyte components** — water auto-defaults to electrolyte; tick the salts/acids you want as electrolytes. Choose **H⁺ form** (`H+` vs `H3O+`). Toggle reaction types: **salt formation / water dissociation / ice formation** | Decides which species ionize and which equilibria appear | `GTRUE_COMPS` (§44.1); ions listed in `add_comps` (§44.3); reaction-type flags become the `CHEMISTRY GLOBAL` reaction set (§44.5) |
| 4 | Software auto-finds the **equations + generated species** from the databank (incl. the solid `NACL(S)` dissolution equilibrium and the `NACL` ionization); you may **Remove** unwanted reactions. Pick the **property method** — `ELECNRTL` | This is the wizard's whole point: it pulls the **ionization / dissolution equilibrium data** from the database | `GOPSETNAME=ELECNRTL` (§44.2) + the `? CHEMISTRY GLOBAL` clause (§44.5). **Without this equilibrium data the engine does not believe the equilibria exist → the run cannot succeed.** |
| 5 | **Electrolyte simulation method** — true-component vs apparent-component (reporting only; see §44.1) | Chooses the report form | `GTRUE_COMPS = YES/NO` (§44.1) |
| — | **Finish** | Ions & solids auto-imported; `Chemistry` shows the reactions + equilibrium data | `add_comps` already listed the ions; `write_chemistry_scalars` + reaction clause (§44.5) |

> **Why the wizard matters (verbatim lesson from the article):** "电解质向导的重要之处就在于拿到电离或者溶解平衡的数据……如果没有这个数据，那么软件就不认为模拟的体系存在上述平衡，那么模拟是无法成功的。" → Via COM you must supply that equilibrium data yourself (the `? CHEMISTRY GLOBAL` clause), because there is no `Elements.Add` route for reaction rows (§44.5).

---

## 44.2 Wizard step 2 — global wiring (the only correct hook) ⭐

**The number-one lesson (§31.1): electrolyte chemistry must hang off the *global* level,
never a block-level `PROPERTIES`.** The correct hook is the `Specifications\Input` nodes
directly under `\Data\Properties`:

```python
from common_aspen import setup_electrolyte
setup_electrolyte(tree, op_set="ELECNRTL", true_comps="YES",
                  henry_comps=["CO2", "N2", "O2", "CL2"])
```

which is exactly:

```python
P = r"\Data\Properties\Specifications\Input"
for k, v in [("GBASEOPSET", "ELECNRTL"), ("GOPSETNAME", "ELECNRTL"),
             ("GCHEMISTRY", "GLOBAL"),    # global Chemistry — the electrolyte-reaction switch
             ("GTRUE_COMPS", "YES"),     # true-component method (wizard-recommended; ions reported)
             ("GSOLU_WATER", 3),         # soluble-water method
             ("GFREE_WATER", "STEAM-TA")]:# free-water method
    tree.FindNode(P + "\\" + k).Value = v
# GHEN=GLOBAL is set ONLY when there are Henry gases -- an EMPTY Henry list is
# rejected by the translator (see §44.8). setup_electrolyte() does exactly this.
if henry_comps:
    tree.FindNode(P + "\\GHEN").Value = "GLOBAL"
    add_henry_comps(tree, henry_comps)
```

**Side effect (order matters):** writing `GHEN`/`GCHEMISTRY` first makes Aspen **auto-create**
`HENRY-COMPS(GLOBAL)` and `CHEMISTRY(GLOBAL)`. A subsequent `Elements.Add("GLOBAL")`
therefore reports `HENRY-COMPS (GLOBAL) already exists.` → **wrap the Add in `try/except: pass`**
and then write the CID / scalars as usual.

### ⚠️ THE DEADLOCK GUARD (the single most expensive mistake in §31)

**Never write block-level** `\Data\Blocks\{b}\Input\CHEMISTRY = "GLOBAL"` + `CHEM_METHOD = YES`.
Aspen automatically appends to the column section:

```
\ \ PROPERTIES OPSETNAME = ELECNRTL CHEMISTRY = GLOBAL FRWATEROPSET = "STEAM-TA"
   SOLU-WATER = 3 TRUE-COMPS = YES
```

where **`TRUE-COMPS = YES` (true-component method) conflicts with the global `GTRUE_COMPS = NO`**.
Once you additionally stack a **specified stage efficiency**, RadFrac **never finishes** —
`app.Engine.IsRunning` stays `False`, `apmain.exe` stays alive, **all `Output\*` nodes are
`None` (the `CVSTAT` node does not even exist)**, with no error and no dialog.

**Countermeasures (encapsulated in `common_aspen.strip_block_true_comps()`):**
1. On the column, **do not** write `CHEMISTRY` / `CHEM_METHOD` at all.
2. If the skeleton already carries the clause (Aspen auto-added it), delete it by text surgery
   before running:
   ```python
   from common_aspen import strip_block_true_comps
   strip_block_true_comps("case27_skel.bkp")   # removes every " ... TRUE-COMPS = YES" block PROPERTIES clause
   ```
3. Criterion: after removal the chemistry is "in effect" (ions appear in the liquid) and the
   engine returns results. **"Chemistry not in effect" and "engine deadlocked" are two faces of
   the same root cause — check the global wiring / TRUE-COMPS conflict first, not convergence.**

---

## 44.3 Wizard step 3 — components: conventional + ions (true components)

Register **all** species in `\Data\Components\Specifications\Input\TYPE` — including the ions —
via `add_comps()` (InsertRow + SetLabel, with dedup/error list, §3):

```python
from common_aspen import add_comps
add_comps(tree, ["HCL", "H2O", "H+", "CL-", "HCO3-", "CO3--"])
```

In the **apparent method** the ions are "true components" but you still list them in the
component table so streams can carry them after the dissociation reaction runs. Component
categories:

| Category | Examples | Notes |
|---|---|---|
| Conventional | `HCL`, `H2O`, `CO2`, `NH3` | the species you actually feed |
| Henry | `CO2`, `N2`, `O2`, `CL2`, `H2S` | sparingly-soluble gases, see §44.4 |
| Ions (true comps) | `H+`, `CL-`, `NA+`, `OH-`, `HCO3-`, `CO3--` | listed in TYPE; generated by Chemistry |
| Salts (solids) | `NACL` as `CISOLID` | see §17 (crystallizer + salt balance) |

> Ions use Aspen component IDs exactly: `NA+` / `CL-` / `H+` / `OH-` / `HCO3-` / `CO3--`. The
> charge sign is part of the ID; `CO3--` is the doubly-charged carbonate.

---

## 44.4 Wizard step 4 — Henry components (sparingly-soluble gases)

For gases that barely dissolve (CO₂, N₂, O₂, Cl₂, H₂S …), register them as **Henry components**
so ELECNRTL uses Henry's law at the vapor–liquid interface instead of full VLE. (In an
absorption column this is what lets the gas phase carry CO₂/N₂ while the liquid carries the
ions.) Encapsulated in `common_aspen.add_henry_comps()`:

```python
from common_aspen import add_henry_comps
add_henry_comps(tree, ["CO2", "N2", "O2", "CL2"])   # InsertRow to open CID rows, then index-assign
```

which is exactly:

```python
try:
    tree.FindNode(r"\Data\Components\Henry-Comps").Elements.Add("GLOBAL")
except Exception:
    pass   # GHEN=GLOBAL already auto-created HENRY-COMPS(GLOBAL)
time.sleep(0.3)
els = tree.FindNode(r"\Data\Components\Henry-Comps\GLOBAL\Input\CID").Elements
for _ in HENRY:
    els.InsertRow(-1, -1); time.sleep(0.25)
for i, c in enumerate(HENRY):
    els(i).Value = c; time.sleep(0.25)
```

Saved form: `CID = ( CO2 CL2 O2 N2 )`.

---

## 44.5 Wizard step 5 — electrolyte reactions (dissociation / equilibrium)

Electrolyte reactions live under `\Data\Reactions\Chemistry\GLOBAL`. Two parts:

**Part A — scalar parameters (COM-writable).** Encapsulated in `common_aspen.write_chemistry_scalars()`:

```python
from common_aspen import write_chemistry_scalars
write_chemistry_scalars(tree, kbasis="MOLEFRAC", gamma="UNSYMMETRIC",
                        opt="REACTION", hydrate="RIGOROUS")
```

i.e. `\Data\Reactions\Chemistry\GLOBAL\Input\{KBASIS, GAMMA_BASIS, OPT_REACTYPE, HYDRATE_CHEC}`.

**Part B — reaction rows (COM CANNOT create them → bkp text surgery).** `RXNSTRING`'s
`InsertRow` goes straight to `AE_UNKERR` (`VAgetval`). You must transplant the source
`? CHEMISTRY GLOBAL` clause by text surgery (§31.2):

```python
# take everything after "GAMMA-BASIS = UNSYMMETRIC" up to before "? FLOWSHEET"
seg = orig[orig.find("GAMMA-BASIS = UNSYMMETRIC"):orig.find("? FLOWSHEET")]
# insert before "? FLOWSHEET" in the skeleton bkp
k = re.search(r"\?\s+FLOWSHEET", txt).start()
open(dst, "w", encoding="latin-1", newline="").write(
    txt[:k] + "\r\n" + seg.strip() + "\r\n" + txt[k:])
```

> ⚠️ **Anchor on `? FLOWSHEET`** (wrapping-tolerant `re.search(r"\?\s+FLOWSHEET", txt)`),
> **not** on `HYDRATE-CHEC`: the bkp hard-wraps at column 72, and scalar parameters are not
> necessarily written to disk, so the anchor may not be found → `RuntimeError`.

### Self-contained reaction clause (no external source needed)

The wizard example `case27` builds the dissociation clause **inline** so it needs no external
source bkp. For a strong-acid dissociation use a **STOIC 100%-conversion** reaction (fully
deterministic — the extent is fixed by `CONVEX`, no temperature-polynomial constant needed):

```
? CHEMISTRY GLOBAL
\  CHEMISTRY GLOBAL
\  KBASIS = MOLEFRAC
\  GAMMA-BASIS = UNSYMMETRIC
\  OPT-REACTYPE = REACTION
\  HYDRATE-CHEC = RIGOROUS
\  RXNSTRING\1 = "HCL = H+ + CL-"
\  REACTYPE\1 = "STOIC"
\  RXNPHASE\1 = "LIQUID"
\  STOIC\1 = ( 1.000000 / -1.000000 / -1.000000 )
\  CONVEX\1 = 1.000000
\  ALLREACT = 1
```

For a **temperature-dependent equilibrium** (e.g. the carbonate system CO₂ + H₂O ⇌ HCO₃⁻ + H⁺)
use a **K-STOIC** reaction with the databank `A` constant instead (case13 reaction 1 read back
`A\1 = 231.465424`). Transplant the whole `STOIC / STOIC1 / K-STOIC / STOIC-DATA / ALLREACT`
clause from a known-good source bkp, exactly as §31.2 describes.

---

## 44.6 Wizard step 6 — block setup for an electrolyte absorber / flash

**Absorber (RadFrac, no condenser) — strict write-order rule (§31.4):**
```python
for k, v in [("CONDENSER", "NONE"), ("REBOILER", "NONE"), ("ABSORBER", "YES"),
             ("NSTAGE", 2), ("PRES1", 0.98 * BAR2ATM), ("EFF", "MURPHREE"),
             ("OPT_EFF_METH", "STAGE"), ("SPC_EFF", "YES"), ("MAXOL", 100)]:
    setv(tree, blk + "\\" + k, v)
```
- `CONDENSER=NONE` + `REBOILER=NONE` **must** be written **before** `ABSORBER=YES`, else CC
  errors `absorber = yes is not allowed unless the condenser = none or partial-vapor …`.
- The overhead vapor of an absorber connects to **`VD(OUT)`** (not `LD(OUT)` / `V(OUT)`).
- Bottom gas feed: `FEED_STAGE = NSTAGE + 1` + `FEED_CONVEN = "ABOVE-STAGE"` (= below the last stage).
- Use only `PRES1` (§29.8 dual-end pressure iron rule).

**Stage efficiency `STAGE_EFF` — COM cannot write it (two-column record table, §31.5) →
bkp surgery.** Insert after `"COL-SPECS"` and before `"KLL-VECS"`:
```
\ \ STAGE-EFF SEFF-STAGE = 1 STAGE-EFF = 0.2 <0> <0> /  SEFF-STAGE = 2 STAGE-EFF = 0.2 <0> <0> \ \ "KLL-VECS"
```
Locate the section with `re.compile(r"\?\s+BLOCK\s+RADFRAC\s+" + blk + r"\s")` (the header
wraps at 72 cols). Check `if "STAGE-EFF" in seg: continue` for idempotency.

**Mixer / Heater / FSplit — pressure defaults to 0 (§31.6).** A COM-created block's `PRES`
defaults to `0.0` (not "inherit inlet"), which makes it `BLKSTAT=2`. Write `PRES` / `PRES1`
explicitly.

---

## 44.7 Wizard step 7 — validate (the "chemistry-in-effect" test)

Run, then verify **all four**:

1. **Every block `BLKSTAT == 0`** (`\Data\Blocks\{b}\Output\BLKSTAT`).
2. **`CVSTAT == 0`** and **`$OLVER01 BLKSTAT == 0`** (§1.9) — the loop-less case legitimately
   reports `CVSTAT=2` (N/A), so use the §41 `is_clean()` verdict, not a bare `CVSTAT` check.
3. **Chemistry is in effect** — read the liquid-phase ion mole flows; they must be **> 0**.
   This is the proof the dissociation actually ran. (case13: removing the TRUE-COMPS clause
   moved `S3.HCL` from 51.7 → 27.7 — i.e. chemistry off → on.)
4. **Mass closure — close on MASS, not moles.** In the true-component method a dissociation
   *changes the mole count* (1 HCl → H⁺ + Cl⁻ is 1 → 2 moles) but conserves mass. So compare
   `\Data\Streams\{s}\Output\MASSFLMX\MIXED` (inlet = sum of outlet masses); a mole-count
   comparison spuriously shows a 1 kmol/h "residual". case27 verifies this: inlet mass
   1837.9886 kg/h = liquid 1837.9886 + vapor 0.0000 (residual 0.0), while the mole count grew
   101 → 102. Use `collect_diagnostics()`'s `is_clean()` for the message/channel verdict.

> "Chemistry not in effect" + "engine deadlocked" = the same root cause (§44.2). Check the
> global wiring / TRUE-COMPS conflict **before** touching convergence parameters.

---

## 44.8 Pitfalls consolidated (electrolyte-specific)

| Pitfall | Symptom | Fix |
|---|---|---|
| Block-level `TRUE-COMPS = YES` | Engine never finishes, all `Output` `None`, no error | Don't write block `CHEMISTRY`/`CHEM_METHOD`; `strip_block_true_comps()` (§44.2) |
| **`GHEN=GLOBAL` with NO Henry components** (empty supercritical list) | `Run2` returns immediately (`IsRunning` stays `False`), no `Run-Status` node; `.his`: `SEVERE ERROR … NO COMPONENTS GIVEN FOR SUPERCRITICAL COMPONENT LIST GLOBAL` + `INVALID SUPERCRITICAL COMPONENT LIST: GLOBAL IN PROPERTIES PARAGRAPH` | Only enable Henry when there ARE sparingly-soluble gases. `setup_electrolyte()` now sets `GHEN=GLOBAL` **only inside `if henry_comps:`**; a fully-miscible acid (HCl, H₂SO₄) needs `GHEN` left **off**. (case27 root cause, V11 verified 2026-10-19.) |
| **Reopen with `connect()` then `InitFromFile`** | `(2041) 无法打开文件` on reload | `connect()` always `InitNew()`s; a doc that was `InitNew()`-ed cannot also `InitFromFile()`. Reload with `connect_open(path)` — fresh instance + `InitFromFile` only (case25/case26 pattern; case27 reopen bug fixed 2026-10-19). |
| `ENG → METCHEM` direct write | Hang > 5 min | Use `MET` throughout (K/atm/kmol·h); convert at compare time (§31.8) |
| 72-column hard wrap | `str.find` anchors miss | Locate with `re` + `\s+`; anchor on `? FLOWSHEET` (§44.5) |
| `HENRY-COMPS(GLOBAL)` / `CHEMISTRY(GLOBAL)` auto-created | `Elements.Add` → "already exists" | `try/except: pass` (§44.2) |
| `STAGE_EFF` two-column table | `AE_UNKERR` on `InsertRow` | bkp text surgery (§44.6) |
| Reaction rows via COM | `AE_UNKERR` (`VAgetval`) | bkp text surgery / inline clause (§44.5) |
| Mixer/Heater/FSplit `PRES=0` | `BLKSTAT=2` | Write `PRES`/`PRES1` explicitly (§44.6) |
| True-component **mole-count** closure check | Spurious ~1 kmol/h "residual" | Close on `MASSFLMX` (mass), not `MOLEFLOW` — dissociation grows the mole count (§44.7) |

---

## 44.9 Wizard checklist (copy-paste order)

```
1. qualify → ELECNRTL                                  (§44.0)
2. choose method → GTRUE_COMPS=YES (wizard-recommended default; ions reported)  (§44.1)
3. setup_electrolyte(tree, henry_comps=[...] if gases) (§44.2, the global hook;
   GHEN is set only when henry_comps is given)
4. add_comps(tree, conventional + ions)                (§44.3)
5. add_henry_comps(tree, [...])  (if gases)            (§44.4)
6. write_chemistry_scalars(tree) + reaction clause     (§44.5)
7. build blocks: ABSORBER order rule, VD(OUT),         (§44.6)
   explicit PRES, STAGE_EFF surgery if needed
8. SaveAs skeleton → bkp text surgery (CHEMISTRY clause) → reload with
   connect_open(final) → strip_block_true_comps(final) (deadlock guard)  (§44.2/§44.5)
9. Run2 → chemistry-in-effect test + BLKSTAT + MASS closure  (§44.7)
```

---

## 44.10 Verified example — `examples/case27_electrolyte_wizard.py` (V11 / 37.0, 2026-10-19)

Self-contained from-scratch demo (no external source bkp): aqueous HCl feed dissociates
into H⁺ and Cl⁻ in a Flash2, proving the electrolyte chemistry ran. **All numbers below are
real hardware output, not hand-computed.**

**Setup:** `INSET=MET`; `setup_electrolyte(op_set="ELECNRTL", true_comps="YES")` (no Henry —
HCl is fully miscible, so `GHEN` left off); components `H2O, HCL, H+, CL-`; `write_chemistry_scalars`
+ inline `? CHEMISTRY GLOBAL` K-STOIC clause (`HCl ⇌ H⁺ + Cl⁻`, `A=16` ⇒ K≈8.9e6, strong
acid); Flash2 TP-spec (298.15 K, 1.01325 atm). Feed S1 = 100 kmol/h H₂O + 1 kmol/h HCl.

**Build → SaveAs → bkp text surgery → `connect_open(final)` → Run2** (the verified reopen
pattern; a `connect()`+`InitFromFile` double-init was the original 2041 failure).

**Result (VERDICT: SUCCESS):**

| Channel | Value |
|---|---|
| `B1 BLKSTAT` | `0` (converged, ~2 s) |
| `GTRUE_COMPS` / `GOPSETNAME` | `YES` / `ELECNRTL` |
| `CHEMISTRY\GLOBAL\RXNSTRING` count | `1` |
| Liquid S3 `H₂O` | 100.0 kmol/h |
| Liquid S3 `HCl` (residual) | 3.67e-8 kmol/h |
| Liquid S3 `H⁺` | **0.999999963 kmol/h** |
| Liquid S3 `Cl⁻` | **0.999999963 kmol/h** |
| Vapor S2 `H⁺` | 0.0 |
| chemistry-in-effect | **True** |
| Mass closure (inlet = liq + vap) | 1837.9886 = 1837.9886 + 0.0000 kg/h → residual **0.0** |

**Reading:** fed 1.0 kmol/h HCl → ~1.0 kmol/h each of H⁺ and Cl⁻ in the liquid, with
residual molecular HCl at machine-zero. The **mole count grew 101 → 102** (1 HCl → 2 ions)
while **mass was conserved exactly** — which is why §44.7 closes on `MASSFLMX`, not moles.
The Flash2 (with `GCHEMISTRY=GLOBAL`) applies the dissociation automatically; no block-level
`CHEMISTRY`/`CHEM_METHOD` was needed or written.

> This example doubles as the regression test for the two 2026-10-19 fixes: the empty-Henry-list
> translator abort (`GHEN` now conditional) and the reopen `(2041)` double-init (`connect_open`).

---

## 44.11 No-solubility-table crystallization (yield-specified precipitation) ⭐

> **Field-tested 2026-10-19 in `examples/case28_electrolyte_k2so4_crystallization.py`
> (V11 / 37.0, VERDICT: SUCCESS).** This is the **only** electrolyte-wizard route to a
> crystallization result that *does not* depend on a solubility data table. The built-in
> `Crystallizer` block (§17) drives off `SOLUBILITY` mode, which **must** look up a solubility
> table — forbidden here. Instead we **specify the crystal recovery directly** and let a
> separator split the solid phase.

**The trick — three pieces, all field-tested:**

1. **A distinct SOLID component for the crystal.** Declare the crystal as its own ID
   (`K2SO4-S`, `TYPE=SOLID`) with the *same databank name* as the dissolved salt
   (`DBNAME1="POTASSIUM-SULFATE"`, `ANAME1="K2SO4"`). This is mandatory: the global
   dissociation `K2SO4 = 2 K+ + SO4--` is a **liquid-phase** equilibrium, so if the precipitate
   re-used the same ID it would immediately re-dissociate and no solid would ever form. A
   separate solid ID sits *outside* that equilibrium; only then does `SOLIDS-SEP` have a real
   SOLID phase to grab. (Mirrors the KCl template's `BENZSOL` solid.)

2. **RStoic precipitation with a *specified conversion* (the recovery).** One `RStoic` block
   carries the stoichiometric precipitation `2 K+ + SO4-- → K2SO4-S` with a CONVEX clause that
   fixes the fractional conversion of the key ion:
   ```
   \ \ STOIC REACNO = 1 STOIC-CID = K+ STOIC-SSID = MIXED COEF = -2. <0> <0> \
   \ STOIC REACNO = 1 STOIC-CID = SO4-- STOIC-SSID = MIXED COEF = -1. <0> <0> \
   \ STOIC1 REACNO1 = 1 STOIC-CID1 = K2SO4-S STOIC-SSID1 = MIXED COEF1 = 1. <0> <0> \
   \ CONVEX EXT-REACNO = 1 KEY-SSID = MIXED KEY-CID = K+ CONV = 0.90 <0> <0>
   ```
   `EXT-REACNO=1` is the **reaction number**; `CONV=0.90` is the fractional conversion of the
   **key component `K+`** → 90% of the feed K₂SO₄ precipitates. Recoveries of 0–0.999 are set
   by editing `CONV` alone — no equilibrium/solubility constant needed.

3. **SOLIDS-SEP (CFuge) by phase.** A `CFuge` with `TYPE=SOLIDS-SEP`, `PHASEP_OPT=SPSL`,
   `SOLID_SPLIT=1.0`, `FLUID_SPLIT=1.0` separates the SOLID substream (cake) from the liquid
   (filtrate). Because the solid already lives in the `MIXED` substream, the default `CONVEN`
   stream class is sufficient — **no CISOLID substream and no solubility table** (§32.9).

### COM constraints (the two traps that cost the first attempts)

| Trap | Symptom | Fix (field-tested) |
|---|---|---|
| RStoic reaction rows via COM | `COEF`/`CONV` are a black box → `AE_UNKERR` | **bkp text surgery** — inject the STOIC/STOIC1/CONVEX records *inside* the block's `PARAM` sentence, right after `PRES`; **line-fold to ≤68 cols** (an un-folded ~240-char line is silently *swallowed* by the `.bkp` parser). Anchored on `\? BLOCK RSTOIC B1`. |
| CONVEX without KEY-CID | reaction never fires (0 kmol/h crystal, all mass stays as ions) | the CONVEX sentence **must** carry `KEY-SSID = MIXED KEY-CID = <ion> CONV = <f>`; a bare `CONVEX EXT-REACNO = 0.90` is incomplete and inert. |
| Precipitate reuses the dissolved-salt ID | crystal re-dissociates → 0 kmol/h solid | declare a **separate `TYPE=SOLID` ID** (e.g. `K2SO4-S`) shared databank name. |

> ⚠️ **Mass closure on MASS, not moles (§44.7).** With `GTRUE_COMPS=YES` the dissociation
> changes the mole count, so compare `MASSFLMX` of inlet vs (cake + filtrate). case28:
> 35441.30 = 15683.42 (cake) + 19757.88 (filtrate) kg/h → residual **0.0**.

> ℹ️ **Benign enthalpy warning.** The aqueous conventional `K2SO4` lacks a databank
> `DHFORM`/`DHAQFM`, so the run logs `PER_ERROR=1` ("incorrect enthalpy calculations"). This is
> a **databank gap affecting enthalpy accuracy only** — the mass/component balance and
> convergence are unaffected (`BLKSTAT=0`, mass closes). It is *not* a verdict gate; document it
> rather than chasing the missing constant unless heat integration is later needed.

### case28 verified result (real hardware, V11 / 37.0)

**Setup:** `INSET=MET`; `setup_electrolyte(op_set="ELECNRTL", true_comps="YES")` (no Henry — K₂SO₄ is fully miscible, `GHEN` off); components `K2SO4, H2O, K+, SO4--, K2SO4-S` (the last `TYPE=SOLID`, `DBNAME1="POTASSIUM-SULFATE"`); global dissociation `K2SO4 ⇌ 2 K+ + SO4--` (inline `? CHEMISTRY GLOBAL`, K-STOIC `A=16`); `B1 RStoic` precipitates `K2SO4-S` at `CONV=0.90`; `B2 CFuge SOLIDS-SEP`. Feed S1 = 100 kmol/h K₂SO₄(aq) + 1000 kmol/h H₂O @ 60 °C.

**Result (VERDICT: SUCCESS):**

| Channel | Value |
|---|---|
| `B1 BLKSTAT` / `B2 BLKSTAT` | `0` / `0` (both converged, ~7 s) |
| Crystal product S3 `K2SO4-S` | **90.0 kmol/h** (exactly the 90% recovery target) |
| Mother liquor S4 `K2SO4-S` | 0.0 kmol/h (all solid to cake) |
| Slurry S2 `K+` (residual ion) | 20.0 kmol/h (= 10% × feed, consistent with 90% conv) |
| Mass closure (in = cake + filtrate) | 35441.30 = 15683.42 + 19757.88 → residual **0.000000** |
| `PER_ERROR` | `1` (benign enthalpy warning, non-gate) |

**Reading:** 100 kmol/h dissolved K₂SO₄ → 90 kmol/h crystalline `K2SO4-S` + 10 kmol/h left as
ions in the mother liquor. The recovery is set by one number (`CONV`); to scale the recovery
just edit `RECOVERY` and re-run. **No solubility table was read at any point** — the result is
purely a yield specification.

