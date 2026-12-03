# Aspen Plus V11 Native COM Recipes — Column Internals & Hydraulics

> **Companion volume to [`com_recipes.md`](com_recipes.md)** (the core manual — read that first). This file holds §39 only: Column Internals design & hydraulic analysis (the V11+ Subobjects\Column Internals object, CA_* tables, report reads, and the course design rules)..
>
> All paths are node-by-node probe-verified on a real Aspen Plus V11.0 machine; unit conventions live in [`unit_systems.md`](unit_systems.md).


## 39. Column Internals Design & Hydraulic Analysis (the V11+ **Column Internals** tool — tray / packing sizing & rating) (2026-10 v3.5.0, §39.3/§39.4 corrected 2026-10-08 by full re-verification)

> **Scope.** Aspen Plus's **Column Analysis** subsystem — the "Column Internals" object on a RadFrac that carries the tray/packing **geometry** (diameter, tray spacing, weir, holes, downcomer, packing type/size/HETP) and produces the **hydraulic** results behind the loading-performance diagram (flood %, downcomer backup %, section pressure drop, weep/flood limits). This is the object the GUI diagram calls `Blocks | RADFRAC | Column Internals` and the object the appendix of the Aspen Plus course calls *Column Analysis* (added in Aspen Plus 9.0).
>
> Field-verified on V11.0 against two supplied teaching flowsheets:
> * `example 板式塔水力学设计与校核.bkp` — sieve-tray column (B1), 2 sections `CS-1` (stages 2→12) / `CS-2` (13→23), D=1.4 m, tray spacing 0.5 m, weir 40 mm, sieve holes Ø14 mm;
> * `example 精馏塔水力学设计.bkp` — **also a sieve-tray column** (B2), 2 sections `CS-1` (2→13) / `CS-2` (14→23), D=1.4 m, sieve holes Ø12.7 mm, `CA_NHOLES` 972.
>
> *Both supplied files are tray cases* — there is **no packed example on disk**. For the packed path see §39.3 and §39.4, which show that writing `CA_INTERNAL = 'PACKING'` + MELLAPAK metadata turns the block report into a `PACKING SIZING CALCULATIONS` block with a full packing spec sheet.
>
> Both files are **V10-format** bkp (`MM "36.0"`, i.e. VERSION 36.0 = Aspen Plus 10) and load into V11 unchanged.
>
> **Why this section matters.** The pre-V11 standalone sizing/rating tools cover `Subobjects\Tray Sizing / Tray Rating / Pack Sizing` — the **legacy, standalone** sizing tools. Those are independent helper objects (the GUI's *old* "Tray Sizing" tool) and they are usable **only on a block with no `Column Internals`** (see §39.8 for why). The **Column Internals** object is a different, richer thing and it is the *supported* route on Aspen Plus **V11 and above**: it is the actual internals configuration attached to the column via `COL-CONFIG`/`CA-CONFIG`, it owns the per-section geometry table, and it is what the flowsheet uses to compute the pressure profile and flooding. **Route 塔内件设计 here.** Reach for the standalone pre-V11 sizing/rating tools only on a bare RadFrac that has not been given internals yet.
>
> **What was corrected on 2026-10-08 — read this if you read the earlier §39.** The previous version concluded that the `CA_*` hydraulic results are unreachable from COM and that hydraulics could only be obtained by driving the GUI. **That conclusion was wrong.** Verified on the real machine this round:
> 1. the hydraulic / sizing solve **does** run under a plain COM `Run2` — no GUI, no special flag, no `HYDRAUL='YES'` needed;
> 2. the results are written into the **block report**, which COM can produce with `app.Engine.ExportReport(path, 13, "")` — full recipe and worked numbers in §39.3;
> 3. what reads `0` is only the `Output\CA_*` **node family**, for a purely structural reason (an index-keyed feature with zero rows) that §39.3 now documents — a `0` there means *"no rows stored"*, never *"flooding is 0"*;
> 4. the piece the old version never answered — **how the internals instance itself comes into existence** — is now a tested recipe (§39.4), including the "the container is always there but empty" trap.
>
> **Template:** `examples/case19_column_hydraulics.py` runs this whole section end-to-end on both supplied files (section-name keying proof, geometry read/write, `CA_SIZING` enum, `Run2` re-solve, RadFrac profile from the internals `Output`, **report export + hydraulic/sizing parsing**, the packing switch, and the §39.8 coexistence probe). It splits into short-lived per-phase COM sessions — read §39.5's session note before writing your own multi-step probe on these files.
>
> **⚠️ The three iron rules of this subsystem, up front.**
> **(a)** The `CA_*` tables are keyed by **section name** (`CS-1`), never by index — `\1` returns `None` and looks like a missing table (§39.2).
> **(b)** The `CA_*` *`Input`* nodes are the design surface you write; the `CA_*` *`Output`* nodes stay empty even after a converged run — **take results from the report** (§39.3).
> **(c)** On a block that already carries `Column Internals`, the standalone pre-V11 sizing/rating tools **cannot** be used: the add succeeds, every field round-trips, and then the input translator drops the whole block (§39.8).

### 39.1 Tree location and object anatomy

```
\Data\Blocks\<blk>\Subobjects\                       <- ALWAYS has these 13 children, even on a bare RadFrac
    "Design Specs"  "Vary"  "Pumparounds"  "Condenser Hcurves"  "Reboiler Hcurves"
    "NQ Curves"  "Decanters"  "Ports"
    "Column Internals"          <- the real internals object (name has a space); children = instances
        <CA-CONFIG instance>    <- "INT-1" (matches the block's `COL-CONFIG CA-CONFIG = "INT-1"`)
            Input               <- 1248 leaves: the whole column parameter sheet + the CA_* section table
            Output              <- 944 leaves: the RadFrac result set (profiles + balances) + 148 CA_* nodes
            CC Nodes            <- 1286 leaves; custom-calculation nodes (rarely needed)
            Comments
            Subobjects
                Sections        <- ONE NODE PER COLUMN SECTION: 'CS-1', 'CS-2' (see the mirror below)
                    <CS-n>      <- each section mirrors the WHOLE instance
                        Input       <- 1248 leaves (the same sheet, scoped to this section)
                        Output      <- 944 leaves
                        CC Nodes    <- 1286 leaves
                        Comments
                        Subobjects
    "Tray Sizing"                <- legacy standalone sizing tool (count 0 until you Add) -> see the standalone pre-V11 sizing/rating tools
    "Tray Rating"                <- legacy standalone rating tool  (count 0 until you Add) -> see the standalone pre-V11 sizing/rating tools
    "Pack Sizing"                <- legacy standalone packing sizing (count 0 until you Add) -> see the standalone pre-V11 sizing/rating tools
    "Pack Rating"                <- legacy standalone packing rating (count 0 until you Add)
```

**`Subobjects\Sections\<CS-n>` — the per-section mirror (missed by the earlier version of this section).** `Sections` is the node that *defines the column sections*, and each `CS-n` carries its own complete `Input` / `Output` / `CC Nodes` (1248 / 944 / 1286 leaves). Two consequences:

* **`Sections` is the cheapest section list on the tree** — cheaper and more direct than the `CA_DIAM`-keyed enumeration of §39.2:
  ```python
  secs = tree.FindNode(r"\Data\Blocks\B1\Subobjects\Column Internals\INT-1\Subobjects\Sections")
  secs.Elements.Count                                  # 2
  [secs.Elements.ItemName(i) for i in range(secs.Elements.Count)]   # ['CS-1','CS-2']
  ```
* Both spellings reach the *same* underlying cells: `...\INT-1\Input\CA_DIAM\INT-1\CS-1` and `...\INT-1\Subobjects\Sections\CS-1\Input\CA_DIAM\INT-1\CS-1` agree. Use whichever reads better in your script; the flat form (§39.2) is the one used throughout §39.

Key anatomy facts, all verified:

* **The `Column Internals` *container* is always present; on a bare RadFrac it is simply empty (`Elements.Count == 0`).** Verified on `Getting Started/Process/mch.bkp`: `Subobjects` lists all 13 children including `Column Internals`, `Tray Sizing`, `Tray Rating`, `Pack Sizing`, `Pack Rating`, and `Column Internals` has count 0. So **`FindNode(...)` succeeding is not evidence that internals exist** — always check `Elements.Count`. How the instance gets created is §39.4.
* The instance name is **not** always `INT-1`; read it from the block's `COL-CONFIG CA-CONFIG = "<name>"`, or simply enumerate the children of `Column Internals`.
* `Input` also carries **RadFrac-level mirrors**: `BASIS_RR`, `D:F`, `BASIS_B`, `NSTAGE`-derived helpers, `HYDRAUL`, `HYDRAULIC`, `ALGORITHM`, `CONV_METH` … Do not confuse these with the section table; they are the same values the block's own `Input` exposes.
* `Output` carries the **full RadFrac result set** too — `B_TEMP\1..N`, `B_LTEMP\1..N`, `B_VTEMP\1..N`, `B_PRES\1..N` (per-stage profile), `B_K\1..N` (K-values), `BOTTOM_TEMP`, `TOP_TEMP`, `BU_RATIO`, `BOT_LFLOW`, `BOT_VFLOW`, and the `BAL_*` material/energy balances. So one read of `Column Internals\<inst>\Output` gives you the profile *and* the balances in one place. **That path works and is the right way to get the converged profile; it is only the 148 `CA_*` children of that same `Output` that stay empty (§39.3).**

**Two switch nodes you must know** (verified writable, both enum-locked):

| Node | Values seen | Meaning |
| --- | --- | --- |
| `Input\HYDRAUL` | `'YES'` / `'NO'` | the RadFrac `PARAM HYDRAUL` flag (mirror). Both switch to YES/NO freely. |
| `Input\HYDRAULIC` | `'HYDRAULIC'` / `'NOHYDRAULIC'` | the `.bkp` `REPORT HYDRAULIC = NOHYDRAULIC` record. Both values accepted. |

Both supplied examples ship with `HYDRAUL = 'NO'` / `HYDRAULIC = 'NOHYDRAULIC'`.

> **⚠️ These two are a decoy — they are NOT the trigger for the Column-Internals results, and the old version of this section wrongly implied they might be.** Measured this round on the plate file: the `***** TRAY SIZING CALCULATIONS *****` block appears with `HYDRAUL='NO'`/`HYDRAULIC='NOHYDRAULIC'` (untouched, as shipped) and with `HYDRAUL='YES'`/`HYDRAULIC='HYDRAULIC'` with the **same sizing result** — same `COLUMN DIAMETER 1.40000`, same stage-with-maximum-diameter (12 / 23), same `FLOODING FACTOR 0.80000`, same `DC AREA/COLUMN AREA`. The two exports are **not** literally byte-identical, though: a 31 KB pair differs by ~244 lines of last-digit solver jitter, a page-banner shift, and the `HYDRAULIC PARAMETER CALCULATIONS  NO → YES` echo — nothing a sizing/rating conclusion depends on moves. What these flags actually do is gate the **legacy plant-side hydraulic pass** whose output *does* land in the tree (`HYD_PARM\1`, `HYD_MUL\1`, … see §39.3) and add the `***** HYDRAULIC PARAMETERS *****` stage-profile table to the report. Leave them at the file's own setting unless you specifically want that legacy table.

### 39.2 The section table: **the row key is the SECTION NAME, not an index**

This is the single most important structural fact and it is *not* the pattern used elsewhere in this skill.

The internals geometry is stored as a family of 2-D tables of the form

```
\Data\Blocks\<blk>\Subobjects\Column Internals\<inst>\Input\CA_<FIELD>\<inst>\<section>
```

i.e. **field → instance → section**, with `<section>` being the *name* of the column section (`CS-1`, `CS-2`, …) — **not** `1`, `2`. Concretely:

```python
# WRONG - returns None, then AttributeError on .Value
tree.FindNode(r"\Data\Blocks\B1\Subobjects\Column Internals\INT-1\Input\CA_DIAM\1")

# RIGHT - the child of the instance node is keyed by section NAME
tree.FindNode(r"\Data\Blocks\B1\Subobjects\Column Internals\INT-1\Input\CA_DIAM\INT-1\CS-1").Value  # -> 1.4
```

`Elements.Count` on the container `...\Input\CA_DIAM` returns the number of instances (1), and on `...\Input\CA_DIAM\INT-1` returns the number of sections (2). Enumerate the sections like this:

```python
def ca_sections(tree, blk, inst):
    """List the column-section names of a Column Internals instance (the row keys of every CA_* table)."""
    base = (r"\Data\Blocks\%s\Subobjects\Column Internals\%s\Input\CA_DIAM\%s" % (blk, inst, inst))
    n = tree.FindNode(base)
    if n is None:
        return []
    return [n.Elements.ItemName(i) for i in range(n.Elements.Count)]   # -> ['CS-1','CS-2']
```

> **Trap (cost me two probe rounds).** Indexing `...\Input\CA_DIAM\<inst>\1` returns **None** and the failure looks like an empty/missing table, even though `Elements.Count` reports 2. Always key by section name. Also obey the §21.1 chained-call rule — `tree.FindNode(...).Elements.Item(i)` must stay on one line; caching the collection into a variable makes `.Name` raise `<unknown>.Name`.

**The one `CA_*` node that IS populated after a run: `CA_SECNAME`.** Everything else in the `Output` `CA_*` family is empty (see §39.3 for the reason), but `CA_SECNAME` is the engine's own list of active sections and it fills in on load/solve. Its **index header is `['CACFG', 'NPOINT']`** — note the *singular* `NPOINT`, unlike the `NPOINTS` used by every other `CA_*` output feature:

```python
OUT = r"\Data\Blocks\B1\Subobjects\Column Internals\INT-1\Output"
o = tree.FindNode(OUT + r"\CA_SECNAME")
o.Elements.Count                                  # 1   -> one CACFG row
o.Elements.ItemName(0)                            # 'INT-1'
n = tree.FindNode(OUT + r"\CA_SECNAME\INT-1")     # header 'NPOINT'
n.Elements.Count                                  # 1   -> the 'NPOINT' dimension row
tree.FindNode(OUT + r"\CA_SECNAME\INT-1\1").Value # 'CS-1'   <- the first active section NAME
```

which gives a second, result-side way to confirm the section names you found with `ca_sections()` above. The same `['CACFG','NPOINT']` header is shared by `CA_MODE`, `CA_TYPE1..5`, `CA_BKUP_LOC` — the "one value per section, not per stage" group.

**Why the rest stay empty: the index structure of the `CA_*` output features.** Read straight out of the installation's node dictionary, `Aspen Plus V11.0\Engine\Dat\BlockRadfrac.xml` — every one of the 144 `CA_*` output features is declared as

```xml
<Feature name="CA_FLD_FAC1" type="DoubleWithUnit" sequence="Index">
    <Index name="CACFG"/> <Index name="NPOINTS"/>
</Feature>
```

i.e. **`[CACFG][NPOINTS]`** (and for a few, `[CACFG][NPOINTS][Stage]`: `CA_DPSEC*`, `CA_DIAM*`-family stage profiles). A `sequence="Index"` feature only materialises rows when the engine actually stores points into it; with zero stored points, `Elements.Count` is `0`, `.Value` reads `0`, and `FindNode(...\INT-1\1)` returns `None`. So the empty `CA_*` output containers and the resulting `0`s are a *structural* consequence, not a failed node path and not a zero result. Contrast the legacy single-index family in the very same `Output` node — `FLOOD_FAC1..`, `DP_SECTION`, `PDROP`, `DCBACKUP`, `MAXFLOOD`, `HYD_*` — which are declared `sequence="Index"` with **`<Index name="NPOINTS"/>` only** and *do* hold values. (Also note the naming trap: plain `DIAM4` / `FLOOD_FAC6` are `[NPOINTS]`, while `RATE_PRDIAM` / `RATE_TRDIAM` are `[CACFG][NPOINTS]` — the standalone pre-V11 tool writes into the latter.)

**Verified section-table fields (per section, both examples).** All of these are readable and writable via `...\CA_<FIELD>\<inst>\<section>`:

| Group | Fields | Example values (plate B1 / packed B2) |
| --- | --- | --- |
| Section extent | `CA_ACTIVE`, `CA_STAGE1`, `CA_STAGE2` | `YES`, CS-1 2→12 / CS-2 13→23 (plate B1); CS-1 2→13 / CS-2 14→23 (second file B2) |
| Tray geometry | `CA_DIAM`, `CA_TRAYTYPE`, `CA_NPASS`, `CA_TRAY_SPC` | `1.4` / `1.4`, `SIEVE` / `SIEVE`, `1` / `1`, `0.5` / `0.5` |
| Weir / holes | `CA_WEIR_HT`, `CA_HOLE_DIAM`, `CA_HOLE_AREA`, `CA_NHOLES`, `CA_DC_CLEAR` | plate CS-1/CS-2: `40.0`/`41.667`, `14.0`/`12.7`, `0.1`/`0.1`, **`715`/`972`**, `30.0`/`28.967` |
| Flood method | `CA_FLOOD_MET`, `CA_MTRFC_COR`, `CA_INTFA_COR`, `CA_HLDP_CORR` | `GLITSCH6` (both sections), `CHAN-FAIR-84`, `ZUIDERWEG-82`, `BENNETT-83` |
| Design limits | `CA_CS_PCT_AP`, `MAX_PCT_DCB`, `MAX_PCT_JET`, `MAX_PCT_ENT`, `MAX_ACC_DP`, `MIN_WEIR_LD`, `MAX_WEIR_LD` | `80.0`, `60`/`65`/`100`, `90`/`80`, `10`, `0.025 bar`, `4.47`, `79.22` |
| Sizing mode | `CA_SIZING`, `CA_RATE_BASE`, `CA_PCKNG_SIZ` | see §39.3 — both examples ship `INTER-SIZING` on both sections |
| Packing | `CA_INTERNAL`, `CA_PACKTYPE`, `CA_PACK_SIZE`, `CA_PACK_MAT`, `CA_VENDOR`, `CA_PKTYPE`, `CA_HETP`, `CA_PACK_HT`, `CA_SPAREA`, `CA_VOIDFR`, `CA_DPMETH`, `CA_THETA`, `CA_NCURVES` | `CA_INTERNAL` = `'TRAY'` on all four sections of both files; every `CA_PACK*` field reads **`None`**, and neither `.bkp` contains a single `CA-PACK*` / `PACK-SIZE` keyword (measured). These are tray flowsheets — **do not read the tray fields as "the packing"**. `CA_NCURVES` reads `5` even on a tray section; `CA_SPAREA` / `CA_VOIDFR` are `None` until you write a packing type and size, then Aspen auto-fills them (§39.3.4 ③). |
| Downcomer | `CA_DC_ARRNG`, `CA_DC_BAL`, `CA_DC_FR_DEN`, `CA_DCA_RATIO`, `CA_DLOWER1/2`, `CA_DUPPER1/2`, `CA_WEIRLN_SD`, `CA_DC_WTOP_S`, `CA_DC_WBOT_S`, `CA_MIN_DCAR`, `CA_DC_RES_TM`, `CA_DC_RTIME` | `CONVENTIONAL`, `YES`, `0.2`, `0.07/0.175/0.35/0.525`, `CA_WEIRLN_SD`=side weir length (writable, m), `CA_DC_WTOP_S`/`CA_DC_WBOT_S`=side downcomer width top/bottom (mm) — **see §39.6.2: the GUI edits these by coupled recompute; raw COM `SetValue` on `*_WTOP_S/*_WBOT_S` raises `值超出范围`, and `CA_WEIRLN_SD` is overridden back to the ~10 % auto-width**, so an *enlarged* downcomer cannot be forced from the plain `CA_*` fields |

> **Readback ≠ `.bkp` text.** The table above was measured by live COM read on V11 (the `CA_NHOLES` 715/972 vs the `.bkp`'s round 800 is the clearest example — the engine recomputes hole count from `CA_HOLE_AREA` × active area on load). Always take the live value; treat the `.bkp` line as the *last saved* input, not the current one.

These names track the `.bkp` record exactly — the plate file's `INTERNALS` line writes them as
`CA-DIAM`, `CA-TRAYTYPE$`, `CA-NPASS$`, `CA-TRAY-SPC`, `CA-WEIR-HT$`, `CA-DC-CLEAR$`, `CA-HOLE-DIAM$`,
`CA-HOLE-AREA$`, `CA-NHOLES$`, `CA-FLOOD-MET$`, `PCT-FLOOD-FA$`, `MAX-PCT-DCB`, `MAX-PCT-JET`, `MAX-PCT-ENT$`,
`MIN-WEIR-LD$`, `MAX-WEIR-LD$`, `CA-DLOWER1…CA-DUPPER2`, `CA-WEIRLN-SD$`, `CA-DC-BAL`, `CA-PIC-SIDE$`
(the COM node names are the same tokens with `-`→`_` and the `$` suffix dropped).

**Unit note.** The `.bkp` unit codes tell you the units the geometry is stored in:
`CA-TRAY-SPC = 0.5 <17> <3>` → `<17><3>` = **m**; `CA-WEIR-HT = 40. <138> <7>` → `<138><7>` = **mm**;
`CA-HOLE-DIAM = 14. <138> <7>` = **mm**; `MAX-ACC-DP = .025 <75> <5>` = **bar**;
`MIN-WEIR-LD = 4.470981863 <136> <3>` = **m³/(h·m)**. So `CA_WEIR_HT`/`CA_HOLE_DIAM`/`CA_DC_CLEAR` read as **mm**,
`CA_DIAM`/`CA_TRAY_SPC`/`CA_PACK_HT` as **m**, `CA_HETP` as **m**, `MAX_ACC_DP` as **bar**.
Confirm against `[`unit_systems.md`](unit_systems.md)` before writing any number.

### 39.3 Where the results live: `Run2` **does** run the solve — read it from the block report

#### 39.3.1 The sizing mode (`CA_SIZING`)

Each section has an active/inactive flag **and** a sizing mode:

```
\Data\Blocks\<blk>\Subobjects\Column Internals\<inst>\Input\CA_ACTIVE\<inst>\<section>   -> 'YES' / 'NO'
\Data\Blocks\<blk>\Subobjects\Column Internals\<inst>\Input\CA_SIZING\<inst>\<section>   -> mode enum
```

`CA_SIZING` enum, **measured by writing candidates and reading the error** (V11):

| Value | Result |
| --- | --- |
| `'INTER-SIZING'` | **accepted** — this is what both supplied flowsheets ship with. "Interactive Sizing" = the GUI's *Interactive Sizing* tab, where **you** supply the diameter and the engine only reports whether the operating point sits inside the hand-set envelope. Produces a `***** TRAY SIZING CALCULATIONS *****` report block. |
| `'RATING'` | **accepted** — rating / 校核 mode (check the geometry you specify). Produces a `***** TRAY RATING CALCULATIONS *****` report block instead. |
| `'SIZING'` | **REJECTED** — `无效符号值 / 'SIZING不是一个有效值'` |
| `'DESIGN'` | **REJECTED** — `无效符号值` |
| `'RATE'`, `'NO'` | **REJECTED** — `无效符号值` |

So the only two legal values are **`INTER-SIZING`** and **`RATING`**. This matches the appendix text, which describes exactly two GUI flows: *Interactive Sizing* (design by specifying the Percent jet-flood / flooding-limit percentages) and *Rating* (校核 — specify geometry, let the engine update the pressure drop). **The mode changes the report, not just a flag** — so switching `CA_SIZING` and re-running is how you go from "what diameter do I need" to "does 1.4 m work".

The third mode is not a `CA_SIZING` value at all but a change of *internal type*: `Input\CA_INTERNAL\<inst>\<section>` = `'TRAY'` (default) or `'PACKING'`; setting it to `'PACKING'` switches the whole report block to `***** PACKING SIZING CALCULATIONS *****` (§39.3.4).

#### 39.3.2 ✅ Corrected finding: the solve runs on a plain COM `Run2`

The earlier version of this section said the `CA_*` hydraulic results are unreachable from COM and that hydraulics could only be obtained by driving the GUI. **That was wrong.** Re-verified on the real machine this round, on `example 板式塔水力学设计与校核.bkp`:

* A **plain `app.Engine.Run2()`** — no GUI, no dialog, **no `HYDRAUL='YES'`** — produces a converged run (`BLKSTAT = 0`) whose **block report contains the complete Column-Internals sizing result**, per section: diameter, tray specs, stage-by-stage flooding factor, pressure drop, downcomer backup, weir loading.
* The presence and content of that block is **identical** with `HYDRAUL='NO'`/`HYDRAULIC='NOHYDRAULIC'` (as shipped) and with `HYDRAUL='YES'`/`HYDRAULIC='HYDRAULIC'` — so those two flags are **not** the trigger (§39.1's decoy note).
* What is *empty* is only the `Output\CA_*` node family, for the structural reason in §39.2: `sequence="Index"` features with zero stored rows. **A `0` there means "no rows stored", never "flooding is 0".**

So the corrected rule is:

> **Write the design into `Input\CA_*` → `Engine.Run2()` → read the result out of the block report with `Engine.ExportReport(path, 13, "")`.** Do not read `Output\CA_*` for results, and do not conclude the run did not do the hydraulics.

#### 39.3.3 The export call — which `contents` values work

```python
# THE recipe. contents=13 is HAPReportType::REPORT -> the full report (31 163 B on the plate file).
# This is the ONE variant that behaved correctly in every session measured -- use it.
app.Engine.ExportReport(r"C:\...\plate_report.txt", 13, "")
```

Measured behaviour of every reachable variant on V11.0. **`contents=13` is the only reliable call**; everything else is unreliable in *existence*, *size* and — importantly — *content*:

| Call | Result |
| --- | --- |
| `Engine.ExportReport(path, 13, "")` | ✅ **31 163 B** — the full report: run-control / flowsheet / property / block / stream / problem-status sections **plus** `***** HYDRAULIC PARAMETERS *****` and the sizing-or-rating block. Returned the **correct-mode** full report in every session measured (sizing request → `TRAY SIZING`; rating request → `TRAY RATING`; packing request → `PACKING SIZING`). **Use this.** |
| `Engine.ExportReport(path, 1, "B1")` | ⚠️ the compact block report — but **not trustworthy**. Measured **22 022 B** and **22 777 B** in different runs, and once it came back holding the **wrong block**: an export requested while the section was in `INTER-SIZING` produced a file containing `TRAY RATING CALCULATIONS` and **no** `COLUMN DIAMETER` line at all. `object_id` is not honoured as a filter (`"B1"` ≡ `"B1\CS-1"`). |
| `Engine.ExportReport(path, 1, "")` | ❌ writes a **0-byte file** — `HAPReportType::BLOCK` needs a non-empty `object_id`. |
| `Engine.ExportReport(path, 2/3/4, "")` | ⚠️ **FLAKY.** The *same* call gave **22 022 B** in one probe session and a **0-byte file** in another; `contents=3` also gave 22 022 B when called *after* a successful `contents=13`, and 0 B in a session where it was called in that same order. Size is not a function of the enum value. |
| `Engine.ExportReport(path, 5..12, "")` | ❌ 0-byte file (measured 5 / 6 / 7 / 8 / 12). |
| `Engine.ExportReport(path, 0, "")` | ❌ writes **nothing** (`HAPReportType::INTERACTIVE`) — no file appears at all. |
| `app.Export(1..4, path)` | ❌ writes **nothing** for all four `HAPEXPType` values. **Do not use `App.Export` for this** — it is a red herring that costs a probe round. |

> **Iron rule: call `contents=13`, then VERIFY the file before you trust it — and retry if it is wrong.** `contents=13` is the only variant that ever returned a correct, fully-populated report, but it is **not infallible**: in one of three full sessions a `contents=13` export requested with the section in `INTER-SIZING` came back containing `***** TRAY RATING CALCULATIONS *****` and **no** sizing block (32 133 B instead of the usual 31 163 B). The engine's report behaves as if it is regenerated/queued rather than written synchronously from the state you asked in. So:
> * always check that the file is **non-empty AND** that its **mode heading is the one you expect** (`TRAY SIZING` / `TRAY RATING` / `PACKING SIZING`);
> * if it is wrong, **re-run + re-export** — the retry clears it (this is what `run_export_parse(..., expect=...)` in `case19` does, up to 3 attempts, printing `export retry n/3: got mode=…`);
> * never parse a mismatched file and never build a workflow on `contents=2..12`.

Notes for the parser:

* The file is **single-byte text with CRLF**, so read it as `open(path, "rb").read().decode("latin-1")` — decoding as UTF-8 or GBK will fail on the pictorial tray diagram in the Rating block.
* Page banners are spliced **into the middle of tables**, so never parse a table as one contiguous block. Anchor on the headings and tolerate the banners:
  ```
  ***** TRAY SIZING CALCULATIONS *****     |  ***** TRAY RATING CALCULATIONS *****
  ***** PACKING SIZING CALCULATIONS *****  |  ***** HYDRAULIC PARAMETERS *****
  *** SECTION   1 ***        <- note the THREE spaces before the digit
  ***** SIZING RESULTS @ STAGE WITH MAXIMUM DIAMETER *****   ***** RATING RESULTS *****
  **** SIZING PROFILES ****  **** ADDITIONAL SIZING PROFILES ****
  **** RATING PROFILES ****  **** ADDITIONAL RATING PROFILES ****
  ```
* A workable regex set (all field→value pairs are right-aligned on one line, so `\s+` between them is safe):
  ```python
  import re
  t = open(path, "rb").read().decode("latin-1")
  grab = lambda p: re.findall(p, t)
  grab(r"COLUMN DIAMETER\s+METER\s+([\d.]+)")            # sizing: one per section
  grab(r"FLOODING FACTOR\s+([\d.]+)")                    # tray: base fld (sizing) / result (rating)
  grab(r"STAGE WITH MAXIMUM DIAMETER\s+(\d+)")           # sizing only
  grab(r"DC AREA/COLUMN AREA\s+([\d.]+)")
  grab(r"HETP\s+METER\s+([\d.]+)")                       # packing only
  grab(r"MAXIMUM FRACTIONAL CAPACITY\s+([\d.]+)")        # packing only
  len(re.findall(r"\*\*\*\s*SECTION\s+\d+\s*\*\*\*", t))  # how many sections were analysed
  ```
* To find which mode ran: `"TRAY SIZING CALCULATIONS" in t` / `"TRAY RATING CALCULATIONS" in t` / `"PACKING SIZING CALCULATIONS" in t` — exactly one is true.
* The engine also drops a report of this class into the **run directory** as `<runid>.ia1` — *usually* the compact 22 022 B form, but measured as small as **0 B** and as large as **28 250 B** depending on the run, so treat it as a bonus cross-check rather than a contract. `Engine.ExportReport(path, 13, "")` to a path you choose is far more robust.
* `Engine.ExportReport` gives you the *printed* report, not structs. If you want the values as data, parse it; there is no COM object exposing the sizing result numerically (see the exhausted list below).

#### 39.3.4 Worked numbers — tray sizing, tray rating, packing sizing

All three measured this round on the two supplied files. These are the reference values to sanity-check your own run against.

> **Reproducibility note:** the *geometric* values (diameters, stage-with-max-diameter, weir/downcomer widths, tray spacing, hole sizes) are exact and stable. The *derived hydraulics* (downcomer velocity, flooding factor, section ΔP, weir loading) are re-computed from the converged RadFrac profile, which is solved to a tolerance — so their **last one or two digits move run to run** (e.g. `DC velocity 0.026722` here, `0.026721` on the next identical session; `FLOODING FACTOR 0.76364` vs `0.76365`). Treat a match to ~4–5 significant figures as a pass; do not chase 1e-6. **And check the mode heading first** — a mismatched export (see §39.3.3) will silently give you the *other* mode's block, whose numbers are not comparable at all.

**① Tray, `CA_SIZING='INTER-SIZING'` (the shipped state of the plate file).** Report block `***** TRAY SIZING CALCULATIONS *****`, two `*** SECTION   n ***` blocks:

| Item in the report | CS-1 (stages 2–12) | CS-2 (stages 13–23) | Maps to input |
| --- | --- | --- | --- |
| `PEAK CAPACITY FACTOR` | 1.00000 | 1.00000 | `CA_OVER_DSGN` |
| `SYSTEM FOAMING FACTOR` | 1.00000 | 1.00000 | `CA_SYSFAC` |
| `FLOODING FACTOR` (design) | 0.80000 | 0.80000 | `CA_BASE_FLD` |
| `MINIMUM COLUMN DIAMETER` | 0.30480 m | 0.30480 m | `CA_MIN_DIAM` |
| `MINIMUM DC AREA/COLUMN AREA` | 0.100000 | 0.100000 | the `.bkp`'s `MIN-PCT-DCA$` |
| `HOLE AREA/ACTIVE AREA` | 0.100000 | 0.100000 | `CA_HOLE_AREA` |
| `TRAY TYPE` / `NUMBER OF PASSES` / `TRAY SPACING` | SIEVE / 1 / 0.50000 m | SIEVE / 1 / 0.50000 m | `CA_TRAYTYPE` / `CA_NPASS` / `CA_TRAY_SPC` |
| `STAGE WITH MAXIMUM DIAMETER` | **12** | **23** | — |
| `COLUMN DIAMETER` | **1.40000 m** | **1.40000 m** | `CA_DIAM` |
| `DOWNCOMER VELOCITY` | 0.026722 m/s | 0.066408 m/s | — |
| `FLOW PATH LENGTH PER PANEL` | 0.96187 m | 0.96187 m | — |
| `SIDE DOWNCOMER WIDTH` / `SIDE WEIR LENGTH` | 0.21907 / 1.01726 m | 0.21907 / 1.01726 m | — |
| `CENTER DOWNCOMER WIDTH` / `CENTER WEIR LENGTH` | 0.0 / `MISSING` | 0.0 / `MISSING` | single-pass tray → no centre downcomer |
| `**** SIZING PROFILES ****` (per stage) | D=1.4000, TOTAL 1.5394, ACTIVE 1.2315, SIDE DC 0.15394 m² | same | — |
| `**** ADDITIONAL SIZING PROFILES ****` | FLOODING FACTOR **68.23–68.78 %**, ΔP 0.7212–0.7289E-02 bar, DC BACKUP 0.1830–0.1850 m, DC BACKUP/(TSPC+WHT) 33.89–34.26 % | same order | — |
| (second additional block) | HEIGHT OVER WEIR 0.05457–0.05573 m, DC REL FROTH DENS 0.6077, TR LIQ REL FROTH DENS 0.1900, FRA APPR TO SYS LIMIT 43.9–44.4 % | same order | — |

Reading it: at the specified 1.4 m the *sizing* pass puts both sections at **≈68 % flooding factor** with a 0.183 m downcomer backup — comfortably inside the envelope, so 1.4 m is not the binding constraint of this flowsheet.

**② Tray, `CA_SIZING='RATING'`** (write it on both sections, then `Run2`). The heading changes to `***** TRAY RATING CALCULATIONS *****`, the `TRAY SIZING CALCULATIONS` text disappears, and the block gains a pictorial tray diagram plus a `***** RATING RESULTS *****` block — this is the 校核 path and it yields the numbers you compare against the limits:

| Item | CS-1 | CS-2 |
| --- | --- | --- |
| `DIAMETER` | 1.40000 m | 1.40000 m |
| `STAGE-MAX FLOODING FACTOR` | 2 | 23 |
| **`FLOODING FACTOR`** | **0.75526** | **0.76365** |
| `STAGE-MAX DC BACKUP/(TSPC+WHT)` | 2 | — |
| `DC BACKUP` / `DC BACKUP/(TSPC+WHT)` | 0.20149 m / 0.37312 | — |
| `STAGE-MAX DC VELOCITY` / `DC VELOCITY` | 12 / 0.018832 m/s | 12 / — |
| `STAGE-MAX WEIRLOADING` / `WEIR LOADING` | 12 (PANEL A) / 36.8526 SQCM/SEC | 12 / — |
| `SECTION PRESSURE DROP` | 0.089506 bar | — |
| `MAX APPROACH TO SYSTEM LIMIT` / `STAGE-MAX SYSTEM LIMIT` | 0.45885 / 2 | — |

Extra specs the rating mode prints (they are the geometry the engine actually used): `DOWNCOMER ARRANGEMENT` CONVENTIONAL, `DECK THICKNESS` 0.0034036 m, `HOLE DIAMETER` 0.014000 m, `WEIR HEIGHT` 0.040000 m, `DC CLEARANCE` 0.030000 m, `TOP/BOTTOM DC WIDTH` 0.28000 m. And `**** RATING PROFILES ****` gives the per-stage walk (CS-1 stages 2→12): flooding factor 0.7553→0.7378, DC velocity 0.1819E-01→0.1883E-01, DC backup 0.2015→0.1965 m, DC backup ratio 0.3731→0.3639, ΔP 0.8399E-02→0.7916E-02 bar.

**The design check, straight out of ②:** flooding factor **0.755 / 0.764** against the file's `CA_MAX_FLD_F = 0.85` → **pass**; DC backup ratio **0.373** against `MAX-PCT-DCB = 65 %` → **pass**. That is the whole 校核 exercise done from COM, with no GUI.

**③ Packing, `CA_INTERNAL='PACKING'`.** Written on B2 of the second file — `CA_INTERNAL='PACKING'`, `CA_PACKTYPE='MELLAPAK'`, `CA_VENDOR='SULZER'`, `CA_PACK_MAT='STANDARD'`, `CA_PACK_SIZE='250X'`, `CA_PKTYPE='MELLAPAK'`, `CA_PACK_HT=7.0`, `CA_HETP=0.5` on both sections, all 16 writes accepted — then `Run2` → heading becomes `***** PACKING SIZING CALCULATIONS *****`:

* Methods: `CAPACITY CALCULATION METHOD` **SULZER**, `PRESSURE DROP CALCULATION METHOD` **SULZER**, `LIQUID HOLDUP CALCULATION METHOD` **STICHL**, `PRESSURE PROFILE UPDATED` NO.
* `DESIGN PARAMETERS`: OVERDESIGN FACTOR 1.00000, SYSTEM FOAMING FACTOR 1.00000, FRAC. APP. TO MAXIMUM CAPACITY 0.80000, then `MAXIMUM CAPACITY FACTOR` / `DESIGN CAPACITY FACTOR` / `PRESSURE DROP FOR THE SECTION` / `PRESSURE DROP PER UNIT HEIGHT` all read **`MISSING`**. **This is not a failure** — those lines echo design *targets* you did not set; the achieved values are in the results block below them.
* `PACKING SPECIFICATIONS`: PACKING TYPE **MELLAPAK**, PACKING MATERIAL STANDARD, PACKING SIZE **250X**, VENDOR SULZER, PACKING FACTOR `MISSING`, **PACKING SURFACE AREA 2.56000 SQCM/CC**, **PACKING VOID FRACTION 0.98700**, STICHLMAIR constants 1.0 / 1.0 / 0.32, **HETP 0.58333 m**, PACKING HEIGHT 7.00000 m, PACKING SHEET THICKNESS 0.000100000 m.
* `***** SIZING RESULTS *****`: COLUMN DIAMETER 1.40000 m, **MAXIMUM FRACTIONAL CAPACITY 0.48555**, MAXIMUM CAPACITY FACTOR 0.068075 M/SEC, PRESSURE DROP FOR THE SECTION 0.0060084 bar, AVERAGE PRESSURE DROP/HEIGHT 8.75260 MM-WATER/M, MAXIMUM LIQUID HOLDUP/STAGE 0.026985 CUM, MAX LIQ SUPERFICIAL VELOCITY 9.75950 CUM/HR/SQM.
* `**** RATING PROFILES AT MAXIMUM COLUMN DIAMETER ****` per stage: HEIGHT FROM TOP OF SECTION, FRACTIONAL CAPACITY, PRESSURE DROP, PRESSURE DROP/HEIGHT, LIQUID HOLDUP, HETP, LIQUID SUPERFICIAL VELOCITY.

**Two traps in ③.**
1. **Aspen auto-fills the vendor data.** `CA_SPAREA` and `CA_VOIDFR` were `None` before the write and read **2.56 / 0.98** afterwards, for both sections — the engine looked them up from `CA_PACKTYPE`/`CA_PACK_SIZE`. Do **not** hand-enter surface area / void fraction for a library packing; write the type + size and read them back.
2. **The reported HETP is not your `CA_HETP`.** You wrote 0.5 m and the report says **0.58333 m** — that is `PACKING HEIGHT / stages in section` (7.0 / 12). The *design* HETP stays in `Input\CA_HETP`; the *achieved* HETP is the reported one. Quote the right one.
3. And the mode switch is `CA_INTERNAL`, not a `CA_SIZING` value: writing only `CA_PACK_*` while `CA_INTERNAL` is still `'TRAY'` leaves the report in tray mode.

#### 39.3.5 ❌ What does NOT work (exhausted this round — do not re-spend probe time)

Every one of these was run to completion on the plate file; none of them populates `Output\CA_*`:

| Route tried | Result |
| --- | --- |
| `app.Engine.Run2()` | sizing block ✅ in report, `CA_*` tree still empty |
| `app.Run2(False)` / `app.Run()` / `app.Engine.Run()` | same |
| `Reinit()` + `Run2()` | same |
| `Reinit(4, "")` + `Run2()` (`HAP_REINIT_*`) | same |
| `HYDRAUL='YES'` and/or `HYDRAULIC='HYDRAULIC'` before `Run2` | same sizing **result** (identical diameters / stage-max / flooding factor / DC area ratio; the report *text* differs only in last-digit jitter, a page-banner shift and the `HYDRAULIC PARAMETER CALCULATIONS  NO → YES` echo), and `CA_*` stays empty; but `HYD_PARM\1`, `HYD_PARM\2`, `HYD_MUL\1`, `HYD_MUL\2` **do** fill (1 = 0.05838, 2 = 0.03873 / 0.31963, 0.31918) — that is the *legacy plant-side* hydraulics, a different thing |
| `app.Export(1..4, path)` | no file at all |
| `IHAPEngine.RunControl` / `Engine.ControlPanel` | raise — not exposed |
| Typelib sweep of all 79 `Apwn` interfaces | **no** Column-Analysis runner exists: `IHAPEngine` has only `Run`, `Run2`, `RunControl`, `ControlPanel`, `Step`, `Stop`, `Reinit(object_type, object_id)`, `IsRunning`, `ProcessInput`, `ExportReport(filename, contents, object_id)`, `SynchronizeEO`, `ReinitializeEO` |
| `\Data\SharedData` / `\Data\Blocks\<b>\SharedData` | does not exist as a node |

The GUI-side machinery (which is why the *report* is the answer) lives in `AspenTech.AspenPlus.ColumnAnalysisIntegration.dll` / `AspenTech.ColumnAnalysis.UserInterfaces.dll` — strings `RunWithHydraulicFlagOnVM` / `RunWithHydraulicFlagOnFN`, `get_HydraulicDataMissingTriggerRun`, `GetHydraulicData`, `RunCASection`, `PopulateHydraulicStageProfile`, `IsHydraulicProfilePresent`, and the WPF page ids `mmradfrac_columninternals_option / _sizing_design / _hydraulicresults`. Those pages exist to *drive* the same solve that `Run2` already performs and to *display* the same numbers that `ExportReport` already prints — which is exactly why the COM route works and the tree does not.

### 39.4 Prerequisite: how the `Column Internals` **instance** comes to exist (COM cannot create it — an `.inp` can)

If you are starting from one of the supplied teaching files you can skip this — they already carry internals. This section matters when you are starting from your **own** bare RadFrac (e.g. the §26 DSTWU → RadFrac output) and want to put internals design on it.

**Verified: there is no COM factory for it.**

| Attempt | Result |
| --- | --- |
| `tree.FindNode(r"\Data\Blocks\B1\Subobjects\Column Internals")` on a bare RadFrac | node **exists**, `Elements.Count == 0` (§39.1) |
| `...\Subobjects\NewChild("Column Internals")` | returns `'Column Internals'` — **looks like success, creates nothing**; `Elements.Count` stays 0 |
| `...\Subobjects\Elements.Add("Column Internals")` / `.Add()` / `.Add(0, …)` | `com_error (-2147352567) Aspen.Navigation: 该功能尚未生效` |
| `app.NewObject(...)`, `app.Elements` | `AttributeError` — not exposed on `Apwn.Document` |
| `Node.Delete()` on an existing instance | `(2025) 无法删除仍附加在主对象上的节点，先使用移除方法` |

The instance is created by **input translation of the `INTERNALS` sentences** — which is exactly what the GUI's *Design and specify column internals* button does when you click **Generate** in the "Missing Hydraulic Data" dialog (§39.7). So the COM route to create it is to **write a text input file carrying those sentences and load it**.

**Recipe (verified end-to-end this round).**

1. **Get a readable input template.** Aspen drops the exact input it runs into the loaded file's own directory on every solve, as `_<runid>.inm` — single-byte text, ~2.8 KB for the plate example. (You can also just save the flowsheet through the GUI as a `.inp`.) Note `.bkp` files come in two flavours and both are NUL-free text, but only one keeps the input language: the plate file has a readable `BLOCK RADFRAC B1 ? ; "METCHEM_MOLE" ; ; FRACT1 ; \ PARAM NSTAGE = 24 … \ INTERNALS CA-OPTION = "INT-1" …` block, whereas the Aspen-shipped `mch.bkp` is a compiled `DSET` record dump you cannot hand-edit. **Use the `.inm`.**
2. **Inject / edit the internals sentences** inside the block's own sentence group. The grammar, as the engine itself emits it:
   ```
   BLOCK B1 RADFRAC
       PARAM NSTAGE=24 ALGORITHM=STANDARD HYDRAULIC=YES MAXOL=25  &
           DAMPING=NONE
       COL-CONFIG CONDENSER=TOTAL CA-CONFIG=INT-1
       FEEDS S1 13
       COL-SPECS D:F=0.435408 MOLE-RR=1.97
       REPORT NOHYDRAULIC
       SUBOBJECTS INTERNALS = CS-1 CS-2                       <- optional; marks active sections
       INTERNALS CS-1 STAGE1=2 STAGE2=12 TRAY-SPACE=0.6 DIAM=2.0  &
           WEIR-HT=50. <mm> DC-CLEAR=40. <mm> HOLE-DIAM=12.7 <mm>  &
           MAX-PCT-DCB=60.
       TRAY-SIZE 1 2 12 SIEVE
       INTERNALS CS-2 STAGE1=13 STAGE2=23 TRAY-SPACE=0.6 DIAM=2.0  &
           WEIR-HT=50. <mm> DC-CLEAR=40. <mm>  &
           MAX-PCT-DCB=60.
       TRAY-SIZE 2 13 23 SIEVE
   ```
   * `<mm>`, `<17> <3>`, `<75> <5>` … are Aspen's inline unit tags; the trailing `TRAY-SIZE <n> <s1> <s2> <TYPE>` sentence is the section's tray spec. For a packed section use `PACK-SIZE` / packing keywords instead of `TRAY-SIZE` and set `CA-INTERNAL = PACKING` (or write `CA_INTERNAL` over COM after loading, §39.3.4 ③).
   * The `.bkp`-facing keyword spellings are the `-`-separated, `$`-suffixed forms of the COM node names — `CA-DIAM` ↔ `CA_DIAM`, `CA-TRAY-SPC` ↔ `CA_TRAY_SPC`, `CA-WEIR-HT$` ↔ `CA_WEIR_HT`, `MAX-PCT-DCB` ↔ the max-DC-backup limit (§39.2).
3. **Save it as `<name>.inp` and `app.InitFromFile(<name>.inp)`.** `InitFromFile` accepts plain-text `.inp` — verified.

**⚠️ Three syntax traps, each of which fails the load with nothing but `Aspen Plus 37.0 OLE服务 (2041) 无法打开文件`:**

1. **A wrapped sentence must end its line with `&`.** A bare newline *terminates* the sentence, and the continuation is then read as a new sentence starting with `WEIR-HT=…` → translation error. This one cost three failed loads.
2. **Keep the physical records short.** Do not "tidy" the file by joining the `&`-continuations into one long line — Aspen input records are length-limited and a ~300-char joined `IN-UNITS` line broke the load even though the content was correct.
3. **`SUBOBJECTS INTERNALS` and `CA-CONFIG` are not what create the instance — the `INTERNALS` sentences are.** Verified three ways: `INTERNALS` sentences present → ✅ instance created (with or without the `SUBOBJECTS INTERNALS` line, i.e. `SUBOBJECTS INTERNALS` is optional); `SUBOBJECTS INTERNALS` present but no `INTERNALS` sentence → ✅ loads, but `Column Internals` stays empty; `INTERNALS` sentence malformed (no `&`, or joined too long) → ❌ the whole file is rejected.

**Verified outcome of loading that text.** `Column Internals\INT-1` exists; `Subobjects\Sections` = `['CS-1','CS-2']`; read back through the tree: `CA_DIAM = 2.0` on both sections, `CA_TRAY_SPC = 0.6`, `CA_WEIR_HT = 0.05` (m, i.e. the 50 mm you wrote), `CA_SIZING = 'INTER-SIZING'`. Then `Run2()` → `BLKSTAT = 0` and a `TRAY SIZING CALCULATIONS` report reading **`COLUMN DIAMETER 2.00000` for both sections with stage ranges 2→12 and 13→23** — i.e. the text-created internals are fully live and the round trip text → internals → solve → results works. So the design loop is: build the sentences → `InitFromFile` → `SetValue` whatever you want to iterate on (§39.5) → `Run2` → `ExportReport` → parse (§39.3).

> **One more `InitFromFile` rule.** It can be called **once per `Apwn.Document` instance**. A second call on the same object — even with a perfectly valid file — fails with `(2041) 无法打开文件`. So: `Dispatch` → `InitFromFile(one file)` → work → `Close`/`Quit` → fresh instance (or fresh process) for the next file. `case19` does this with one process per phase (§39.5).

**When you have no `.inm` yet** (a flowsheet you just built in-session and never solved), just solve it once — the engine writes the `.inm` as a side effect — or write the sentence block by hand from the template above.

### 39.5 Verified read/write recipe

```python
# --- connect (this machine: STA apartment, kill residue first) -----------------
import win32com.client as win32, pythoncom, subprocess, time
pythoncom.CoInitializeEx(pythoncom.COINIT_APARTMENTTHREADED)
app = win32.Dispatch("Apwn.Document"); app.SuppressDialogs = 1
# work on an ASCII-path copy: InitFromFile on a CJK path works but is fragile
app.InitFromFile(r"...\plate_copy.bkp")
tree = app.Tree                      # MUST be fetched AFTER InitFromFile

CA = r"\Data\Blocks\B1\Subobjects\Column Internals\INT-1"
IN, OUTP = CA + r"\Input", CA + r"\Output"

# --- read the section table ----------------------------------------------------
secs = ca_sections(tree, "B1", "INT-1")                       # ['CS-1','CS-2']
for s in secs:
    print(s,
          tree.FindNode(IN + r"\CA_DIAM\INT-1\%s" % s).Value,        # 1.4   [m]
          tree.FindNode(IN + r"\CA_WEIR_HT\INT-1\%s" % s).Value,     # 40.0  [mm]
          tree.FindNode(IN + r"\CA_NHOLES\INT-1\%s" % s).Value,      # 715 (engine-recomputed)
          tree.FindNode(IN + r"\CA_SIZING\INT-1\%s" % s).Value)      # 'INTER-SIZING'

# --- write geometry (sizing path: round the diameter up to engineering sizes) ---
import math
d = tree.FindNode(IN + r"\CA_DIAM\INT-1\CS-1").Value
d_round = math.ceil(d * 10) / 10.0                             # 1.4 -> 1.4 ; 1.53525 -> 1.6
tree.FindNode(IN + r"\CA_DIAM\INT-1\CS-1").Value = d_round
tree.FindNode(IN + r"\CA_SIZING\INT-1\CS-1").Value = "RATING"  # enum: RATING | INTER-SIZING only

# --- re-solve in-session (§35) -------------------------------------------------
# In a LONG-lived session `Reinit()`+`Run2` is the cleanest full re-solve.
# In a SHORT per-phase session `Reinit()` is the call that drops the RPC channel on
# this build -- use a plain `Run2` there instead (a changed geometry still re-solves).
app.Engine.Reinit(); app.Engine.Run2()
t0 = time.time()
while app.Engine.IsRunning and time.time() - t0 < 600:
    time.sleep(0.5)

# --- read results: the internals Output carries the whole RadFrac profile ------
print(tree.FindNode(OUTP + r"\BOTTOM_TEMP").Value)             # 111.566366  (METCHEM -> degC here)
print(tree.FindNode(OUTP + r"\TOP_TEMP").Value)                # 80.2338059
print(tree.FindNode(OUTP + r"\BU_RATIO").Value)                # 2.17371026
print(tree.FindNode(OUTP + r"\BOT_LFLOW").Value)               # 98.5145656  (kmol/h)
for i in range(1, 25):                                         # per-stage profile
    print(i, tree.FindNode(OUTP + r"\B_TEMP\%d" % i).Value,
             tree.FindNode(OUTP + r"\B_PRES\%d" % i).Value)     # degC, atm
print(tree.FindNode(OUTP + r"\BLKSTAT").Value)                 # 0

# --- the hydraulic / sizing results: from the REPORT, not the tree (§39.3) -----
import re
rep = os.path.join(work_dir, "block_report.txt")
app.Engine.ExportReport(rep, 13, "")                           # contents=13 = full REPORT
t = open(rep, "rb").read().decode("latin-1")                   # single-byte text + CRLF
mode = ("TRAY SIZING" if "TRAY SIZING CALCULATIONS" in t else
        "TRAY RATING" if "TRAY RATING CALCULATIONS" in t else
        "PACKING SIZING" if "PACKING SIZING CALCULATIONS" in t else "?")
print(mode, re.findall(r"COLUMN DIAMETER\s+METER\s+([\d.]+)", t))     # ['0.30480','1.40000',...]
print(re.findall(r"FLOODING FACTOR\s+([\d.]+)", t))                   # rating: ['0.75526','0.76365']
print(len(re.findall(r"\*\*\*\s*SECTION\s+\d+\s*\*\*\*", t)))         # 2

# --- switch to rating (校核) and re-read --------------------------------------
for s in secs:
    tree.FindNode(IN + r"\CA_SIZING\INT-1\%s" % s).Value = "RATING"
app.Engine.Run2()
t2 = (app.Engine.ExportReport(rep, 13, ""), open(rep, "rb").read().decode("latin-1"))[1]
assert "TRAY RATING CALCULATIONS" in t2
# flooding factor 0.755/0.764 vs CA_MAX_FLD_F 0.85 -> pass ; DC backup ratio 0.373 vs 65 % -> pass

# --- switch a section to packing (CA_INTERNAL, not CA_SIZING) ------------------
PACK = (("CA_INTERNAL", "PACKING"), ("CA_PACKTYPE", "MELLAPAK"), ("CA_VENDOR", "SULZER"),
        ("CA_PACK_MAT", "STANDARD"), ("CA_PACK_SIZE", "250X"), ("CA_PKTYPE", "MELLAPAK"),
        ("CA_PACK_HT", 7.0), ("CA_HETP", 0.5))
for s in secs:
    for f, v in PACK:                                              # f = the full CA_* field name
        tree.FindNode(IN + "\\" + f + "\\INT-1\\" + s).Value = v    # all 16 writes accepted
# after Run2 the report reads: PACKING SIZING CALCULATIONS,
#   PACKING SURFACE AREA 2.56000 / VOID FRACTION 0.98700  <- AUTO-FILLED vendor data
#   MAXIMUM FRACTIONAL CAPACITY 0.48555, PACKING HEIGHT 7.00000, HETP 0.58333
print(tree.FindNode(IN + r"\CA_SPAREA\INT-1\CS-1").Value)     # 2.56 (was None before the write)
```

**Do not forget the §21.1 hygiene rules**, all of which bit during this probe:
single-backslash paths; chained calls only; `Tree` fetched **after** `InitFromFile` (accessing `.Tree` on a fresh document raises *"未初始化应用程序…必须先调用 InitNew 或 InitFromFile"*); and **kill residual `AspenPlus.exe` / `apmain.exe` before the next run**

```python
def kill_aspen():
    out = subprocess.run(["tasklist", "/FO", "CSV"], capture_output=True).stdout.decode("gbk", errors="replace")
    for line in out.splitlines()[1:]:
        q = line.split('","')
        if len(q) > 1 and q[0].strip('"').lower() in ("aspenplus.exe", "apmain.exe"):
            subprocess.run(["taskkill", "/F", "/PID", q[1].strip('"')], capture_output=True)
```

Without the kill, `Dispatch("Apwn.Document")` fails with `-2146959355 服务器运行失败` and `InitFromFile`/`Run2` fail with `-2147023170/–2147023174 RPC 服务器不可用` — which *looks* like a broken recipe but is only process pollution.

> **⚠️ Split the work into short-lived sessions (learned while writing `case19`).** This is distinct from the pollution case above: even with a clean start, a **long** single COM session on this build loses the RPC channel partway through (`-2147023174` on a plain `tree.FindNode`, or `-2147023170` on `Run2`) — and it takes the whole Python script down with it, losing every earlier result. The fix is structural: **one COM phase per session, each on a fresh ASCII copy of the source `.bkp`**, with the phase result written to a module-level dict before the session closes:
>
> ```python
> @contextlib.contextmanager
> def session(src_bkp, tag):
>     work = os.path.join(OUT, "case19_%s_work.bkp" % tag)
>     shutil.copyfile(src_bkp, work)     # always start from the PRISTINE file
>     kill_aspen(); time.sleep(10)
>     pythoncom.CoInitializeEx(pythoncom.COINIT_APARTMENTTHREADED)
>     app = connect()
>     try:
>         app.InitFromFile(work)
>         yield app, app.Tree            # Tree fetched AFTER InitFromFile
>     finally:
>         try: app.Quit()
>         except Exception: pass
>         time.sleep(6)
> ```
>
> Two corollaries that bit the first draft of `case19`: (1) **never re-load a previous phase's `Export`** — the exported file already carries your earlier edits (the first draft re-read its own output and "baseline" `CA_DIAM` was 1.6, and `CA_SIZING` was already `RATING`), so each phase must copy from the *source* again; (2) wrap each phase call in `try/except` and record the error — a dropped channel then costs one phase, not the run. Cost of the split: ≈6 s of `taskkill` + `sleep` per phase, which is cheap next to losing the whole script.

### 39.6 Engineering design rules (from the supplied course material — 塔内件设计.pdf + 精馏塔水力学设计与校核.pptx)

These are the **design-side** rules the automation must respect; they come from the course appendix (Aspen Plus Column Analysis, pp. 560–566), the CUP-Tower appendix, and the 沧海化工 workshop slides. They are what you sanity-check the numbers against.

**Tray column internals (板式塔)**

| Item | Rule |
| --- | --- |
| Tray spacing | **≥ 300 mm**; standard ladder 300 / 350 / 450 / 500 / 600 / 650 / 700 mm |
| Column diameter | step in **100 or 200 mm** increments |
| Flow pattern | single-pass (单溢流) by default; **double-pass (双溢流) or four-pass (四溢流)** when the diameter is large; **avoid 3-pass** |
| Weir length | single-pass ≈ **60 %–80 % of the column diameter** |
| Weir height | atmospheric & pressurised towers **40–60 mm**; **vacuum towers 15–25 mm** |
| Hole size | F-1 float valve: hole Ø39 mm / valve Ø48 mm; sieve holes 0.9–25 mm, **large towers 10–25 mm** |
| Open area | atmospheric/vacuum **≈10 %–15 %**; pressurised **6 %–9 %**, down to 3–4 % |
| Design basis (appendix) | *Percent jet flood for design* **80–85 %**, *max % downcomer backup* **65 %**, *max % jet flood* **85–90 %**, *max % entrainment* **10 %**, *minimum downcomer area / total tray area* **0.1**, *max acceptable pressure drop* **2500 Pa (0.025 bar)**, *min weir liquid load* **≈4.47 m³/(h·m)**, *max weir liquid load* **≈79.2 m³/(h·m)** |

**Loading-performance diagram — the six lines and what to do about them** (from the slides; this is the diagnostic table to reach for when a section fails):

| Limit line | Cause | Remediation |
| --- | --- | --- |
| Weep line 漏液线 | vapour rate too low | shrink **diameter**, reduce hole count |
| Entrainment line 雾沫夹带线 | vapour too fast / tray spacing too small | larger **diameter**, more holes, larger **tray spacing** |
| Jet-flood line 喷射液泛线 | vapour too fast + liquid too high | larger diameter, more holes, larger tray spacing |
| Downcomer-flood line 降液管液泛线 | downcomer too small / spacing too small | larger **downcomer**, larger tray spacing |
| Liquid upper limit 液相负荷上限线 | liquid flow too high | larger diameter, larger downcomer |
| Liquid lower limit 液相负荷下限线 | liquid flow too low | shrink diameter |
| Downcomer residence time | — | **≥ 4 s**; larger downcomer area & tray spacing raise it |

Then: when the diagram has no feasible window, change what you *can* change and watch the numbers — and always look the parameter up rather than tuning until the diagram "looks green".

**Packed column (填料塔)** — simpler hydraulics, no tray-level detail:

- Fix the **packing type, vendor, size and HETP** first. Course default `MELLAPAK 250X`, **HETP = 0.5 m**.
- Drive it through **`Column Internals`, not the standalone pre-V11 sizing/rating tools**: write `CA_INTERNAL = 'PACKING'` plus `CA_PACKTYPE` / `CA_VENDOR` / `CA_PACK_MAT` / `CA_PACK_SIZE` / `CA_PKTYPE` / `CA_PACK_HT` / `CA_HETP` and read the `PACKING SIZING CALCULATIONS` report (§39.3.4 ③). **All of those fields are writable**, and Aspen **auto-fills `CA_SPAREA` / `CA_VOIDFR`** (verified: `None` → 2.56 / 0.98 for MELLAPAK 250X) — do not hand-enter them for a library packing.
- Prefer a packing that actually exists in Aspen's library (`MELLAPAK`, `KERAPAK`, …); vendor data / HETP from *现代填料塔技术指南* or Sulzer product literature.
- **There is no packed example flowsheet on disk.** Both supplied files are **tray** columns — the second one (`example 精馏塔水力学设计.bkp`) is *not* a packed design despite the "packed" label the earlier version of this section gave it: its `CA_*` table holds `SIEVE` trays (`CA_TRAYTYPE='SIEVE'`, `CA_NHOLES=972`, `CA_HOLE_DIAM=12.7`) and it renders a `TRAY SIZING CALCULATIONS` block. The packed path above was verified by *converting* that block over COM (§39.3.4 ③).
- Note the reported HETP is `PACKING HEIGHT / stages`, not the `CA_HETP` you wrote (§39.3.4 ③ trap 2).

**Column-level engineering notes (from the slides' summary):**

1. When stripping and rectifying section loads differ a lot and a constant-diameter tower is infeasible → **variable-diameter tower** (变径塔); Aspen handles this as two sections `CS-1` / `CS-2` with different `CA_DIAM` — exactly what the supplied plate file does after the appendix's step of setting 4.0 m / 3.8 m.
2. Sections should use the **same** tray structure / packing type where possible; if the hydraulics cannot be closed with identical internals, differing them is allowed.
3. The whole point of the exercise is understanding what each line of the loading diagram means and how each parameter moves the operating point.

#### 39.6.1 The GUI workflow (reference — and how to prepare a skeleton when you must)

The appendix of the supplied course material (*Column Analysis*, Aspen Plus 9.0+) documents the click path. It is **not needed to get results** (§39.3 does that from COM), but it is what generates the `INTERNALS` sentences of §39.4, so read it as the specification of what those sentences mean:

1. Open a converged RadFrac. `Blocks | RADFRAC | Specification | Setup | Configuration` → tick **"Design and specify column internals"**.
2. The **"Missing Hydraulic Data"** dialog appears → click **Generate**. (This is the button whose behaviour §39.4 reproduces in text: it writes the `INTERNALS` / `SUBOBJECTS INTERNALS` sentences.) Note the input-language spelling it writes is `SUBOBJECTS INTERNALS = CS-1 CS-2` + one `INTERNALS` sentence per section + one `TRAY-SIZE` sentence per section.
3. The internals editor opens with **Auto Section → *Based on Flows*** — the engine proposes the section split from the converged internal profiles (the supplied files' 2→12 / 13→23 split is exactly such a proposal). Also available: **Duplicate**, **Import Template**, and the pressure-drop options *Don't update pressure drop* / *Update pressure drop from top stage* / *Include static vapor head*.
4. `Blocks | RADFrac | Column Internals | Sections | CS-n | Design Parameters` — the eleven numbers the appendix enumerates, and what each maps to in `CA_*`:

   | # | GUI label | COM field |
   | --- | --- | --- |
   | ① | % jet flood for design (*Interactive Sizing*) | `CA_BASE_FLD` (the report's `FLOODING FACTOR` / `FRAC. APP. TO MAXIMUM CAPACITY`) |
   | ② | Jet flooding limit (hydraulic targeting) | `CA_MAX_FLD_F` |
   | ③ | Minimum downcomer area / total tray area | the `.bkp`'s `MIN-PCT-DCA$` (report: `MINIMUM DC AREA/COLUMN AREA`) — *not* `CA_CS_PCT_AP` |
   | ④ | Maximum acceptable pressure drop (default 2500 Pa) | `MAX-ACC-DP$` / `CA_MAX_ACC_DP` |
   | ⑤ | Maximum percent jet flood (default 100 %) | `MAX-PCT-JET` |
   | ⑥ | Maximum percent downcomer backup (default 100 %) | `MAX-PCT-DCB` / `CA_MAX_DCB_F` |
   | ⑦ | Maximum percent liquid entrainment (default 10 %) | `MAX-PCT-ENT` / `CA_MAX_PCT_ENT` |
   | ⑧ | Minimum weir loading | `MIN-WEIR-LD$` / `CA_MIN_WEIR_LD` |
   | ⑨ | Maximum weir loading | `MAX-WEIR-LD$` / `CA_MAX_WEIR_LD` |
   | ⑩ | Warning status (% to limit) | — (GUI display threshold) |
   | ⑪ | System foaming factor | `CA_SYSFAC` |
5. **View Hydraulic Plots** → the loading-performance diagram. The envelope the appendix draws = **100 % jet flood / maximum entrainment / minimum weir load / 0 % weep**; in the appendix's worked example CS-1 and CS-2 are set to *max % jet flood **85*** and *max % downcomer backup **65***, and hitting 85 % raises a warning.
6. Adjust `Column Internals | Sections` diameters (the appendix goes to **CS-1 4.0 m / CS-2 3.8 m**) until the warnings clear; `Profiles → Plot → Pressure` shows the pressure profile (0.060 → 0.140 bar over stages 1–66 in the appendix's example).
7. Finally switch the section **from Interactive Sizing to Rating** (in the appendix, CS-2) and tick **Update pressure drop from the top stage** — that is `CA_SIZING = 'RATING'` + the `P-UPDATE` option of §39.3.1. In Rating mode the pressure-drop choices are: *Don't update pressure drop* (RadFrac uses the `Specifications | Setup | Pressure` values and no hydraulic calc runs) vs *Update pressure drop from the top stage* (the hydraulic calc drives the profile).

> The one GUI action that COM genuinely **cannot** do is *Generate* (creating the internals instance, §39.4). Everything else on that list is a `SetValue` plus a `Run2`, and every number the GUI displays comes out of the same report `ExportReport` gives you.

#### 39.6.2 The `Geometry` tab parameter map — **blue = you may enter it, grey = the engine computes it**

`Column Internals | Sections | CS-n | Geometry` is where every *dimensional* tray parameter actually lives (the `Design Parameters` tab of §39.6.1 ④ holds only the eleven design limits ①–⑪). Reading the tab correctly is what stops you writing values the engine will silently overwrite.

**Rule of thumb: the numbers rendered in blue are user inputs; the numbers rendered in grey/disabled are derived and will fight any write.** Single-pass (conventional) layout, both sections:

| GUI label | Colour | COM field | Native unit |
| --- | --- | --- | --- |
| Diameter | blue | `CA_DIAM` | m |
| Weir Height | blue | `CA_WEIR_HT` | **m** in the GUI (`0.05`), **mm** on the `.bkp`/COM side (`40.0`/`50.0`) — §39.2 unit note |
| Downcomer Clearance | blue | `CA_DC_CLEAR` | m (GUI) / mm (COM) |
| Tray Spacing | blue | `CA_TRAY_SPC` | m |
| **Side Downcomer Width — Top** | blue | `CA_DC_WTOP_S` | mm |
| **Side Downcomer Width — Bottom** | blue | `CA_DC_WBOT_S` | mm |
| **Side Weir Length** | blue | `CA_WEIRLN_SD` | m |
| Number of passes | blue | `CA_NPASS` | — (1/2/4; avoid 3) |
| Tray type | blue | `CA_TRAYTYPE` | enum `SIEVE` / `BUBBLE-CAP` / `VALVE`-family |
| Weir modifications (None / Picket / Swept-back) | blue | `CA_WEIR_M` + `PICKET_WEIR` + `CA_OPT_WEIR` | enum; `STRAIGHT` = None |
| Active area under downcomer (checkbox) | blue | downcomer-area flag family (`CA_HAS_DC`, `CA_U_HLDC_NO`) | `YES`/`NO` |
| Balance downcomers based on | blue **but disabled at `CA_NPASS=1`** | `CA_DC_BAL` | enum `MAX. LOADING` → reads back `YES`/`NO` |
| Number of holes / Number of caps | **grey** | `CA_NHOLES` | count — derived from `CA_HOLE_AREA` × active area, **never hand-writable** |
| Deck thickness (mm) | **grey** | — | auto from the GAUGE enum (`10 GAUGE` → 3.4 mm) |

Per tray type, the left-hand group swaps content (all blue unless noted). Field names **measured on V11 this round** by enumerating the section-level `Input` node (`CA_SKIRT_HT`, `CA_SLOT_AREA`, `CA_VALVE_*`, `DECK_GAUGE` read back with values; `CA_NHOLES`/`CA_NVALVES` read `None` = engine-derived):

| Tray type | Editable inputs (GUI) | Verified COM field |
| --- | --- | --- |
| `SIEVE` | Hole Diameter (m), Hole area / Active area (default `0.1`), Deck thickness gauge | `CA_HOLE_DIAM`, `CA_HOLE_AREA` (`CA_NHOLES` is **grey/derived**) |
| `BUBBLE-CAP` | Skirt Height (`1.0 IN (25.4 MM)`, verified), Slot area / Active area (`0.12`, verified), Cap Diameter (`3 IN (76.2 MM)`), **Number of caps per active area** (`50 1/sqm`) *or* Number of caps (grey), Deck thickness gauge | `CA_SKIRT_HT`, `CA_SLOT_AREA` are at section level; **`CA_CAP_DIAM` / caps-density are NOT in the section-level `Input` table** — they live under a tray-type sub-object in the GUI. To drive them from COM, enumerate the node tree (§39.9 method) rather than guessing; do not assume `CA_CAP_DIAM` exists at `...\Input\...` |
| Valve family (`NUTTER-BDP`, `NUTTER-BDH`, `BALLAST-V1`, `FLEX-TO`) | Leg Length (`0.375 IN (9.53 MM)` — default readback `.313 IN (7.95 MM)`, varies by type), Valve Thickness (`14/16 GAUGE`, verified `16 GAUGE`), Valve material (`CS`, verified), **Number of valves per active area** *or* Number of valves (grey), Deck thickness gauge | `CA_VALVE_LFT` (leg length), `CA_VALVE_TCK` (thickness), `CA_VALVE_MAT`, `CA_VALVE_DEN` (per-area density), `CA_VALVE_TYP`, `CA_NVALVES` (grey/derived) |
| Any | Deck thickness | `DECK_GAUGE` (reads `None` until a gauge is chosen; GUI renders e.g. `10 GAUGE`) |

> **The mechanism you actually need: the downcomer area is *not* a field — it is the geometric consequence of the downcomer width or the weir length.** With a single side downcomer of width `w` on diameter `D`, the weir is the chord at that width and the two are locked to each other:
>
> ```
> Lw = 2·sqrt(R² − (R − w)²)          R = D/2      # side weir length  ↔  downcomer width
> A_dc/A_c ≈ (strip area)/A_c          # 10 % default ⇒ w ≈ 0.156·D  (measured: w = 0.14865 at D = 0.95)
> ```
>
> So **editing Side Downcomer Width (Top/Bottom) recomputes Side Weir Length, and editing Side Weir Length recomputes the width — either input sets the downcomer area.** In the GUI this one-field-at-a-time coupling is handled for you. `CA_MIN_DCAR` / `MIN_PCT_DCA` is the *minimum* the auto-sizer honours (default `0.1`), **not** a command to enlarge: writing `CA_MIN_DCAR = 0.18` makes the Sizing report echo `DC AREA/COLUMN AREA = 0.180` but Rating still re-derives to the 10 % auto-width.
>
> **Verified COM limits on this path (V11, this round — this is the honest correction to "the downcomer width is read-only"):**
> * `CA_WEIRLN_SD` **is** writable and reads back — but in `RATING`/`INTER-SIZING` the auto-sizer **overrides it** to whatever chord matches the ~10 % auto-width. Measured at `D = 0.95`: wrote `0.75`, engine used `0.690` (= chord of `w = 0.14865`), downcomer width unchanged at `0.1487`. Weir length therefore moves only within the ±10 %-area band; it is **not** a way to enlarge the downcomer.
> * `CA_DC_WTOP_S` / `CA_DC_WBOT_S` raise `com_error(-2147352567, '值超出范围')` on a raw `SetValue` — the GUI's edit path applies the coupled weir-length recompute first, plain COM `SetValue` does not, so the value fails the constraint check. (`CA_DC_WTOP_C` / `CA_DC_WBOT_C` / `CA_DC_WTOP_O` / `CA_DC_WBOT_O` behave the same; `CA_DC_CLR_SD` / `CA_DC_HT_SD` are output-side and read `None`.)
> * `CA_AREADC = "YES"` and `CA_DCA_RATIO` change the downcomer *model*, not its *geometry* — in the tested case `CA_DC_BAL`/`CA_AREADC` moved DC backup `0.373 → 0.321 m` while the width field stayed at `0.1487`.
>
> **Consequence for design work:** if a hydraulic check needs a downcomer **larger than Aspen's auto ~10 %** (the classic symptom — a bubble-cap or high-liquid-load tray passes flood 0.6–0.85 only at a diameter where DC-backup/(TSPC+WHT) > 0.5, because bubble-cap tray ΔP alone is ~0.15–0.16 m liquid head and no diameter satisfies both), the enlargement must be made **in the GUI** (Side Downcomer Width box, or `View Hydraulic Plots` → iterate) — or by supplying the downcomer keyword in the `INTERNALS` sentence of a text `.inp` (§39.4). Do **not** burn probe rounds on `CA_DC_WTOP_S` / `CA_MIN_DCAR` / `CA_DCA_RATIO`; they cannot do it. If the enlarged downcomer is unavailable, the *defensible* report is: keep the auto geometry, pass flood / weir loading / residence / entrainment, and **state the DC-backup ratio as a limit imposed by the tray type**, not by the diameter.

### 39.7 Corroborating facts from the supplied `.bkp` files (V10 format, load cleanly into V11)

* **Plate file** `example 板式塔水力学设计与校核.bkp` — block `B1` (`FRACT1`), `NSTAGE=24`, `P-UPDATE=YES`, `P-FIX=TOP`, `PRES1 = 1 atm`, `D:F = 0.435408`, `BASIS_RR = 1.97`, PENG-ROB, components C6H6/C7H8, unit set `METCHEM_MOLE`. Internals `CA-CONFIG = "INT-1"` with two sections. `.bkp` also keeps the section list `CASECTS @L_67 ( "CS-1" "CS-2" )` and per-tray hydraulic profiles `TRAY_HYD @L_48..L_66` (22 property columns × 24 stages) — a second, offline source for the hydraulic data if you want to verify a COM read.
* **Second tray file** `example 精馏塔水力学设计.bkp` — block `B2` (`RADFRAC`), `NSTAGE=24`, `D:F = 0.4354`, `BASIS_RR = 1.99`, `CA-CONFIG="INT-1"`, two sections **`CS-1` stages 2→13 / `CS-2` 14→23**, `CA_TRAYTYPE='SIEVE'`, `CA_NPASS=1`, `CA_TRAY_SPC=0.5`, `CA_DIAM=1.4`, `CA_HOLE_DIAM=12.7`, `CA_NHOLES=972`, `CA_MAX_DCB_F=0.5`, `CA_CS_PCT_AP=80.0`, `CA_MAX_FLD_F=0.85`, flood method `GLITSCH6`. **It is a tray column, not a packed one** — earlier versions of this section called it the "packed/design stage" and pointed it at the standalone `Pack Sizing` tool, which is wrong on both counts (§39.6). Its `.bkp` also carries the S-1/S-2 **Sensitivity** blocks (`VARYVARIABLE="FEED-STAGE"` 8→17, `VARYVARIABLE="MOLE-RR"` 1.5→2.5, tabulating `DPURITY`/`WPURITY` by mass fraction) — an example of using §25 Sensitivity around a hydraulics study.
* Both files are `RUN-CLASS = FLOWSHEET` and both run clean: `BLKSTAT = 0` on the RadFrac, `BOTTOM_TEMP` 111.566366 °C (plate) / 111.570849 °C (second file), `TOP_TEMP` 80.2338059 / 80.2309437 °C, `BU_RATIO` 2.17371026 / 2.1876999.
* **Live-readback sanity (V11, fresh load, no edit):** plate B1 solved `BLKSTAT=0`, `TOP_TEMP≈80.246` °C, `BOTTOM_TEMP≈115.55` °C, `BU_RATIO≈2.206`; B2 solved `BLKSTAT=0`, `TOP_TEMP≈80.231` °C, `BOTTOM_TEMP≈111.571` °C. The plate's numbers differ slightly from the `.bkp`'s own saved values because the engine re-solves and recomputes `CA_NHOLES` etc. on load (see the note under the §39.2 field table).
* **The `.bkp` files are NUL-free single-byte text, and the plate one keeps the input language in the clear** — its RadFrac appears as `BLOCK RADFRAC B1 ? ; "METCHEM_MOLE" ; ; FRACT1 ; \ PARAM NSTAGE = 24 HYDRAUL = NO P-UPDATE = YES P-FIX = TOP NSTAGEMAX = 25 \ \ PARAM2 STATIC-DP = YES \ \ "COL-CONFIG" CONDENSER = TOTAL CA-CONFIG = "INT-1" \ … \ INTERNALS CA-OPTION = "INT-1" CA-SECNO = "CS-1" CA-ACTIVE = YES CA-STAGE1 = 2 CA-STAGE2 = 12 …`. Aspen-shipped examples such as `Getting Started/Process/mch.bkp` are instead compiled `DSET` dumps. For text surgery prefer the engine's own `_<runid>.inm` (§39.4) — it is the canonical, always-readable form.
* **The engine writes a full per-stage hydraulic profile into the run directory** — the plate file's `TRAY_HYD @L_48..L_66` (22 property columns × 24 stages), plus `<runid>.ia1` (usually the compact ~22 KB report containing the sizing block; the size varies run to run, §39.3.3) and `<runid>.his`/`.sum`/`.jnl`. Useful as an independent cross-check of the report; note the `.sum` does **not** contain the hydraulic tables, only the `.ia1` does.
* **Writing `CA_DIAM` on both sections then `Reinit()+Run2` moved the result** (plate: `BOTTOM_TEMP` 115.55→115.67 °C region, `BU_RATIO` 2.206→2.207) and the pinned `D:F`/`BASIS_RR` spec can leave `BLKSTAT=2` — a modelling consequence of enlarging the diameter under fixed specs, **not** a COM failure. That is exactly why a real design differs the sections (`CS-1`/`CS-2` different `CA_DIAM`) rather than scaling both (§39.6 note 1).
* **Non-obvious node-path gotcha**: the internal instance path in a `.bkp` dump is `INT-1\Input\CA_DIAM\INT-1\` with **two** index levels *after* the field name — one for the instance, one for the section. A naive `CA_DIAM\1` guess is what returns `None` (§39.2).
* **`CA_PACKTYPE`/`CA_PACK_SIZE` are `None` in both supplied files — measured, and the earlier claim that the plate file's `CS-1` read `PALL` / `1.5-IN OR 38-MM` was a misattribution.** Neither `.bkp` contains a single `CA-PACK*` or `PACK-SIZE` keyword. Still, never assume a *third-party* tray file has empty packing fields; read them (§39.2 note).

### 39.8 ⚠️ The standalone pre-V11 sizing/rating tools CANNOT coexist with `Column Internals` on the same block

This is the finding that cost the most probe rounds in this session, and it **corrects a wrong path** the first draft of `case19` took. State it as an iron rule:

> **A block that carries `Subobjects\Column Internals` cannot also run the standalone pre-V11 `Tray Sizing` / `Tray Rating` / `Pack Sizing` / `Pack Rating` tools.** Adding them makes the input translator reject the block and the block silently drops out of the flowsheet.

**The mechanism, traced end-to-end.** `Elements.Add("1","TRAY-SIZE")` on an internals-equipped block *succeeds* (count 0→1, kid `'1'`), and every field writes and reads back cleanly:

```python
tree.FindNode(r"...\Subobjects\Tray Sizing\1\Input\TS_STAGE1\1").Value   = 2      # reads back 2
tree.FindNode(r"...\Subobjects\Tray Sizing\1\Input\TS_TRAYTYPE\1").Value = "SIEVE"  # reads back 'SIEVE'
```

So by every COM-level signal the configuration looks correct — and `Output\...` will even show 944 keys, because it is the **internals mirror**, not the tool's result set. But the `.his` file tells the real story:

```
**  ERROR IN THE "BLOCK" PARAGRAPH WHICH BEGINS ON LINE 70
    BLOCK NAME: B1    MODEL NAME: RADFRAC     SKW: TRAY-RATE          (DEFINT.1)
    VALUE IS REQUIRED FOR TERTIARY KEYWORD: TRAYTYPE
    BUT WAS NOT ENTERED.  PARAGRAPH IGNORED.
*** SEVERE ERROR                                                (EDBSEM.1)
    BLOCK: "B1" APPEARS IN THE FLOWSHEET, BUT
    NO BLOCK PARAGRAPH HAS BEEN ENTERED FOR IT.
****DUE TO PREVIOUS SEVERE ERROR(S), FLOWSHEET ANALYSIS
    AND PROGRAM GENERATION WILL NOT TAKE PLACE.
```

**Why.** `Column Internals` owns the block's per-section `TRAY-SIZE` sentences. Dump the `.inm` of such a run and you see **both** families at once:

```
TRAY-SIZE 1 2 21 SIEVE NPASS=1 TRAY-SPACE=0.5     <- added by the standalone pre-V11 tool (whole column)
TRAY-RATE 1 2 21 SIEVE NPASS=1 TRAY-SPACE=0.5 DIAM=1.6  <- added by the standalone pre-V11 tool
INTERNALS CS-1 STAGE1=2 STAGE2=12 TRAY-SPACE=0.5 DIAM=1.4 ...
TRAY-SIZE 1 2 12 SIEVE                            <- owned by Column Internals (per section)
INTERNALS CS-2 STAGE1=13 STAGE2=23 TRAY-SPACE=0.5 DIAM=1.4 ...
TRAY-SIZE 2 13 23 SIEVE                           <- owned by Column Internals (per section)
```

The whole-column `TRAY-SIZE` and the internals' per-section `TRAY-SIZE` are the same keyword namespace, and the translator resolves them against each other; the losing paragraph is dropped and the "VALUE IS REQUIRED FOR TERTIARY KEYWORD: TRAYTYPE" is the surface symptom. (The same conflict is why `P-UPDATE=YES` in `TRAY-RATE` triggers `ZTSAR.41` — *`PRESSURE UPDATING MAY BE SPECIFIED FOR AN INDIVIDUAL RATING SECTION ONLY IF "P-UPDATE=YES" IS SPECIFIED IN THE "PARAM" STATEMENT`* — whenever the internals' sections and the tool's rating section disagree about pressure updating.)

**Two practical consequences, and the decision table for which tool to use:**

| Situation | Use | Why |
| --- | --- | --- |
| Block has **`Column Internals`** (the normal case for a designed column, and the **supported V11+ route**) | **§39** — read geometry from `Input\CA_*`, solve with `Run2`, read the diameter / flood % / DC backup out of the **report** (`Engine.ExportReport(path, 13, "")`, §39.3) | the standalone tools cannot be added to this block at all |
| Block has **no** `Column Internals` (a bare RadFrac you just built — e.g. the bare `case8_radfrac.bkp`) | the standalone pre-V11 `Tray Sizing` → `DIAM4`, `Tray Rating` → `FLOOD_FAC6`, **or** better: give it internals per §39.4 and use §39 | that is the context the standalone tools were verified in; the legacy tools work there, but they are the old route |

If you need sizing numbers **on a column that already has internals**, you no longer need any workaround: use §39.3. In particular the earlier advice in this section — *"drive the GUI's Interactive Sizing / Rating page, or build a throwaway bare RadFrac"* — **is obsolete**: a plain `Run2` already performs the sizing/rating solve and the report already prints the numbers. Do **not** try to `Remove()` the internals just to free the namespace — you lose the very geometry you are checking.

> **How to catch this class of failure in your own scripts.** A rejected block still leaves `Output\BLKSTAT` readable and often `0`/stale, so `BLKSTAT` **is not sufficient**. Always scan the newest `.his` in the run directory after each solve and surface any line containing `ERROR`, `SEVERE`, `REQUIRED`, `NOT ENTERED` or `IGNORED`:
>
> ```python
> def translation_errors(out_dir, newest_than):
>     import glob, os
>     c = [f for f in glob.glob(os.path.join(out_dir, "*.his"))
>          if os.path.getmtime(f) >= newest_than]
>     if not c:
>         return "(no .his)"
>     t = open(max(c, key=os.path.getmtime), "rb").read().decode("gbk", errors="replace")
>     i = t.find("INPUT TRANSLATOR MESSAGES")
>     seg = t[i:] if i >= 0 else ""
>     bad = [ln.strip() for ln in seg.splitlines()
>            if any(w in ln for w in ("ERROR", "SEVERE", "REQUIRED", "NOT ENTERED", "IGNORED"))]
>     return " | ".join(bad[:4]) if bad else "OK"
> ```
>
> The `.his`/`.inm`/`.scr`/`.cod` side files land next to a working directory set by `Directory Runid <RUNID>` — read them from the folder the run wrote into (for `case19` that is `<outputs_root()>/case19_column_hydraulics/`; see `examples/_paths.py` for the root). They are **GBK**, so always decode `"gbk", errors="replace"`.

### 39.9 The standalone pre-V11 tool field layout and its Add/Remove surface (bare-RadFrac case only)

> **Legacy route — read the banner first.** Everything below describes the *standalone* `Tray Sizing` / `Tray Rating` / `Pack Sizing` / `Pack Rating` tools (the pre-V11 / old-version route), i.e. the **pre-V11 / old-version** approach to 塔内件设计. On V11 and above, do the design with `Column Internals` (§39.1–§39.6) instead. This subsection is kept because (a) the legacy tools still work on a bare RadFrac and the pre-V11 route is verified against them, and (b) their `Output` node on an internals-equipped block is a genuine read trap worth documenting.

**Add/Remove surface.** All four containers accept an instance with **bare `Elements.Add(id, type)`**:

```python
SO = r"\Data\Blocks\B1\Subobjects"
for sub, typ in (("Tray Sizing", "TRAY-SIZE"), ("Tray Rating", "TRAY-RATE"),
                 ("Pack Sizing", "PACK-SIZE"), ("Pack Rating", "PACK-RATE")):
    node = SO + "\\" + sub
    tree.FindNode(node).Elements.Add("1", typ)      # OK
```

* A **second** `Add` with the same id → `Aspen.HA: 此 ID 或 ID 组合已经指定过了` (`This ID or ID combination has already been specified`). Use a different id (`"2"`) for a second instance, or `Remove("1")` first.
* The `"1!TRAY-SIZE"` concatenated form is **not** right here (it collides with the already-created id) — unlike §4's stream/block syntax, these are plain `Add(id, type)`.
* After adding, the instance's `Input` is **pre-seeded** with the full Column-Internals parameter set (the same 1248 leaves as `Column Internals\<inst>\Input`), but the *tool-specific* geometry names (`TS_STAGE1`, `TR_DIAM`, `PS_PACKTYPE`, …) read back **`None`** until you write them — that matches the standalone tools' `write_row_field` three-stage pattern. Only create these objects when you actually intend to run the tool; adding them to an already-converged flowsheet made `BLKSTAT` read **`None`** in the probe (input-check not satisfied) — `Remove()` them again if you only wanted to look.
* **⚠️ `Add` succeeding is not the same as the tool being usable.** On a block that already carries `Column Internals`, all of the above succeeds and every field round-trips — but the run then **dies in input translation** and the block leaves the flowsheet (§39.8). The add is harmless as long as you do not solve.

Recorded here because §39 needed it to prove §39.8. All tool fields are **row tables keyed by the instance id**, exactly like the `field\1` form of the standalone tools — but note the **double prefix in the path is not a typo**:

```python
SO  = r"\Data\Blocks\<blk>\Subobjects"
TS  = SO + r"\Tray Sizing\1\Input"          # container \ instantiated-id \ Input
TR  = SO + r"\Tray Rating\1\Input"

# --- Tray Sizing (engine computes the diameter) -------------------------------
tree.FindNode(TS + r"\TS_STAGE1\1").Value   = 2          # start stage
tree.FindNode(TS + r"\TS_STAGE2\1").Value   = 21         # end stage
tree.FindNode(TS + r"\TS_NPASS\1").Value    = 1
tree.FindNode(TS + r"\TS_TSPACE\1").Value   = 0.5        # tray spacing [m]
tree.FindNode(TS + r"\TS_TRAYTYPE\1").Value = "SIEVE"    # <-- the sizing tool's tray type

# --- Tray Rating (check a given diameter) -------------------------------------
tree.FindNode(TR + r"\TR_STAGE1\1").Value   = 2
tree.FindNode(TR + r"\TR_STAGE2\1").Value   = 21
tree.FindNode(TR + r"\TR_DIAM\1").Value     = 1.6        # the diameter you are checking [m]
tree.FindNode(TR + r"\TR_TSPACE\1").Value   = 0.5
tree.FindNode(TR + r"\TR_NPASS\1").Value    = 1
tree.FindNode(TR + r"\TA_TRAYTYPE\1").Value = "SIEVE"    # <-- MIXED PREFIX: TA_, per the standalone Tray Rating tool
```

Verified field list of each tool's `Input` (the ~1250-key sheet is the **same** for both tools, and is the internals mirror plus the tool fields):

| Family | Fields | Belongs to |
| --- | --- | --- |
| `TS_*` | `TS_STAGE1`, `TS_STAGE2`, `TS_NPASS`, `TS_TSPACE`, `TS_TRAYTYPE`, `TS_HOLE_AREA`, `TS_SLOT_AREA`, `TS_MIN_DCA`, `TS_MIN_DIAM`, `TS_FLOOD_FAC`, `TS_FLOOD_MET`, `TS_FLOOD_ME2`, `TS_SYSFAC`, `TS_OVER_DSGN` | Tray Sizing |
| `TR_*` | `TR_STAGE1`, `TR_STAGE2`, `TR_DIAM`, `TR_TSPACE`, `TR_NPASS`, `TR_HOLE_DIAM`, `TR_HOLE_AREA`, `TR_WEIRHT_A..D`, `TR_DC_*`, `TR_NROWS1..4`, `TR_NVALVES1..4`, `TR_*_CORR`, `TR_LHLDP`, `TR_VHLDP`, `TR_SYSFAC`, `TR_RATEBASED`, `TR_OVERDSGN`, … | Tray Rating |
| `TA_*` | `TA_TRAYTYPE` (the rating tray type — **the standalone Tray Rating tool's mixed prefix**), `TA_P_UPDATE`, `TA_FLOOD_MET`, `TA_FLOOD_ME2`, `TA_VALVE_TYP`, `TA_VALVE_MAT`, `TA_DC_EDGE1..3` | Tray Rating |
| result-ish | `RATE_PRDIAM`, `RATE_TRDIAM`, `TSINP_*`, `TRINP_*`, `PRINP_*`, `HYD_*`, `QUAL1..10`, `RATESEP` | shared Output |

> **Two write traps confirmed here.** (1) **`TS_FLOOD_MET` is NOT free-text** — `"GLITSCH6"` is rejected with `无效符号值`; get the legal spellings from the field's own enumeration before writing. (2) **Do not write `TR_TRAYTYPE` to configure sizing** — the sizing tool's tray type is `TS_TRAYTYPE`, and the rating tool's is `TA_TRAYTYPE`; `TR_TRAYTYPE` does not exist. Writing the wrong one leaves the tray type unset and produces the `(DEFINT.1)` `TRAYTYPE ... NOT ENTERED` error of §39.9.
>
> **And the read trap.** Under an internals-equipped block the tools' `Output` node is the **internals mirror** (`CA_DIAM*` all 0, plus `DIAM`/`DIAM2..5`, `TSINP_*`, `TRINP_*`, `HYD_*`) — reading `DIAM4` there returns **0**, not a sizing result. The whole-column diameter the sizing tool computes appears as **`RATE_PRDIAM` / `RATE_TRDIAM`** in that mirror. Treat a `0` as "this tool never ran", never as "diameter = 0".

### 39.10 Honest scope

- **Verified on the real machine** (V11.0, `Apwn.Document` 37.0 + a full re-verification pass on 2026-10-08): the tree shape of `Subobjects\Column Internals` including the per-section `Subobjects\Sections\<CS-n>` mirror (§39.1); the field→instance→**section-name** keying of the `CA_*` tables and the `CA_SECNAME` `['CACFG','NPOINT']` header (§39.2); the `[CACFG][NPOINTS]([Stage])` index declaration of every `CA_*` output feature read out of `Engine\Dat\BlockRadfrac.xml` (§39.2); the `CA_SIZING` enum (`INTER-SIZING` / `RATING` only — the other spellings are rejected with `无效符号值`) and `CA_INTERNAL` = `TRAY`/`PACKING` (§39.3.1); **the fact that a plain `Run2` runs the hydraulic/sizing solve** and that its results are reachable over COM through `Engine.ExportReport(path, 13, "")`, with worked tray-sizing, tray-rating and packing-sizing numbers for both supplied files (§39.3.3–§39.3.4); the exhaustively-tested negative list (§39.3.5); the **creation recipe for the internals instance** (there is no COM factory; a text `.inp` carrying the `INTERNALS` sentences loaded with `InitFromFile` creates it, verified through `BLKSTAT=0` and a matching sizing report) and its three syntax traps (§39.4); the **§39.8 coexistence conflict** (the standalone pre-V11 tools add successfully, write/read back cleanly, then get the whole block dropped by the input translator with `(DEFINT.1) TRAYTYPE ... NOT ENTERED` / `(ZTSAR.41)` pressure-updating errors — traced to the `.inm` carrying both the tool's whole-column `TRAY-SIZE` and the internals' per-section `TRAY-SIZE`); and the §39.9 legacy tool field layout (`TS_*` / `TR_*` / `TA_TRAYTYPE`, all keyed `field\1`, plus the `RATE_PRDIAM`/`RATE_TRDIAM` results and the `TSINP_*`/`TRINP_*`/`HYD_*` mirrors). Template `examples/case19_column_hydraulics.py` runs the checklist on both supplied files.
- **Closed this round (was listed as "not closed")**: *"driving the Column-Analysis hydraulic solve from COM so that `Output\CA_*` becomes non-zero."* The solve was never the problem — `Run2` already does it. What was missing was (a) the recognition that the `Output\CA_*` nodes are index-keyed and legitimately store nothing, and (b) `Engine.ExportReport`. Both are now documented, so **no GUI step is required for a hydraulic result** (§39.3). The only GUI-only action left in this subsystem is the *Generate* button that creates the internals instance in the first place — and even that has a text-file substitute (§39.4).
- **Known limits that remain.**
  * There is **no COM object exposing the sizing numbers as structs** — you parse the report. If you need typed data, keep your regex layer next to your model.
  * The report's column layout is **version- and locale-sensitive**. The regexes in §39.3.3 were verified on V11.0 (37.0) with an English report; re-verify the anchors if you move to another version or a localised build.
  * The `.ia1` copy in the run directory is only the **compact** report (≈22 KB when it is written at all — the size varies, §39.3.3); the full 31 KB report is not persisted unless you call `ExportReport` yourself.
  * `InitFromFile` is **once per `Apwn.Document` instance** (§39.4), so multi-file sweeps need one process per file — the same discipline `case19` uses.
- **Operational caveat**: on this build a long single COM session can lose the RPC channel mid-run; `case19` therefore splits into short-lived per-phase sessions on fresh source copies (§39.5 "split the work into short-lived sessions"). Budget ≈6 s per phase for the `taskkill` + settle. Related: a rejected block leaves `Output\BLKSTAT` readable and often stale/`0`, so **always scan the newest `.his` for translation errors** — `BLKSTAT` alone will not tell you the block fell out of the flowsheet (§39.8). And **a rejected input file fails at `InitFromFile` with `(2041) 无法打开文件` and no other diagnostic** — when a text-input load fails, check `&`-continuations and record length first (§39.4).
- The design rules in §39.6 are from the supplied course material (Aspen Plus Column Analysis appendix + 沧海化工 slides), not from an Aspen manual; treat them as engineering guidance for choosing inputs, and the §39.3 numbers as the verification.
