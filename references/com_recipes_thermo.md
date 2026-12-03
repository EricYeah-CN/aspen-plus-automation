# Aspen Plus V11 Native COM Recipes — Thermodynamic Data (BIP injection & fitting)

> **Companion volume to [`com_recipes.md`](com_recipes.md)** (the core manual — read that first). This file holds §36, §37 only: Thermodynamics data work: external binary interaction parameters via .bkp surgery (the decisive BDBANK strip) and parameter fitting through the Data-Fit Regression object..
>
> All paths are node-by-node probe-verified on a real Aspen Plus V11.0 machine; unit conventions live in [`unit_systems.md`](unit_systems.md).


## 36. Binary Interaction Parameters: COM Cannot Write Them → bkp Text Surgery (2026-10 field-verified; **BDBANK correction v3.3.0**)

> Positioning: **reproducing a literature flowsheet when the paper supplies its own regressed binary parameters**. Classic failure mode: the paper's regressed parameters are never actually loaded, so the built-in APV110 databank defaults run instead — a column that should split cleanly reports a completely different split (e.g. the "pure" bottoms comes back at 0.6 impurity fraction), yet converges normally with `BLKSTAT=0`. **Whenever a paper gives its own binary parameters, inject them first; do not trust the database defaults.**

### 36.1 [COM] binary parameters are NOT writable — verified dead ends

| Attempt | Path | Result |
|---|---|---|
| Write the value node | `\Data\Properties\Parameters\Binary Interaction\WILSON-1\Input\UVAL1..12` | `(-2147352567, 'VASetValue ... errcode 10')` — node exists but write throws |
| Add a component-pair record | `...\WILSON-1\Output` (`Elements.Add('CH4O!C2H3N')`) | `(2001, 'Aspen.Variable Access')` — `Output` holds only a single-record template (`CID1=0 CID2=0 VALUE=0`) |
| Switch only the databank | `Input\BDBANK\WILSON` = `APV110 VLE-IG` / `APV110 VLE-LIT` | read-only listing, no per-pair data |

Structural fact: each `<PARAM>-1` object has `Input` (65 children: `LABEL1..LABEL12`, `UVAL1..UVAL12`, `VAL1..VAL12`, `NEL`, `SETNO`, `UNITROW`, `TUNITROW`, `BDBANK`) and `Output` (13 children). **The parameters are per-pair records; COM exposes the template but cannot instantiate a pair.** → the only route is bkp text surgery.

### 36.2 bkp injection format (template harvested from `Examples\How To\Data Fit\datafit2.bkp`, NRTL-1 record)

Anchor: the end of the `? PROPERTIES PARAMETERS BINARY "T-DEPENDENT" "<PARAM>-1"` declaration line, i.e. immediately after `NEL = 12`. Verify by looking back ~400 chars for `PARAMNAME = WILSON` before inserting.

```
\ BPVAL PARAMNAME2 = WILSON CID1 = <A> CID2 = <B> UNITROW2 = 0 TUNITROW2 = 22 \
TUNITLABEL2 = K \ UVAL1 = x <0> <0> UVAL2 = x <0> <0> ... UVAL12 = x <0> <0> \
VAL1 = "0$x" VAL2 = "0$x" ... VAL12 = "0$x" \
```

Rules:
- `UVALn` and `VALn` must **agree**; `VALn` is the expression string `"0$<value>"` — Aspen prefers `VAL`.
- Zero is written `.0`, not `0`.
- `PARAMNAME2` must match the declared databank name (`WILSON` for a WILSON-1 option set).
- Write the file as `latin-1` (the bkp contains non-UTF8 bytes); parse/insert with regex on the raw text, never decode as utf-8.

### 36.3 [CORRECTED v3.3.0] The decisive lever: delete `BDBANK` — otherwise your record is silently discarded

> **v3.3.0 correction (2026-10-07, ethanol-water NRTL field-verified).** §36.1–§36.2 are correct as far as they go (COM cannot write BIPs; surgery is the only route), **but they omitted the one clause that decides whether the injection takes effect**. The parameter-list **declaration** line carries a databank clause:
>
> ```
> ? PROPERTIES PARAMETERS BINARY "T-DEPENDENT" "NRTL-1" \
>       PARAMNAME = NRTL BDBANK = ( "APV110 VLE-IG" "APV110 VLE-RK" ... ) NEL = 12 ESTIMATE = YES \
> ```
>
> While `BDBANK = ( ... )` is present, Aspen **re-sources the pair from the built-in databank and silently discards the `BPVAL` record you injected** — the run converges normally (`BLKSTAT=0`) with the *databank* values, so the failure looks like "my parameters have no effect" rather than an error. On re-export Aspen even rewrites `VAL1..12 = "APV110 VLE-IG"` back over your values.
>
> **Fix = delete only the `BDBANK = ( ... )` clause from that declaration line and leave everything else untouched.**

Field evidence (**ethanol–water** NRTL, 20-stage RadFrac, D = 45 kmol/h, RR = 2, MET; injected aij = 1000, aji = 2000, bij = 0.5 — the original v3.3.0 measurement, kept as provenance):

| variant | change to the skeleton | D top x(ethanol) | Δ vs base | BLKSTAT |
|---|---|---|---|---|
| V0 base | — | 0.815148 | 0.0 | 0 |
| V1 record only | replace BPVAL only | 0.815148 | 0.0 | 0 |
| V2 + `ESTIMATE = NO` | V1 + ESTIMATE | 0.815148 | 0.0 | 0 |
| **V3 drop BDBANK** | **V1 + drop BDBANK** | **0.988472** | **+0.173324** | 0 |
| V4 drop BDBANK + ESTIMATE | V3 + ESTIMATE | 0.988472 | +0.173324 | 0 |

**v3.8.0 re-measurement on the new reference medium (methanol–water).** The template `case17_binary_param_fit.py` now runs methanol–water, so these are the current numbers — and the interesting part is *why the column shrank*. Measured, same injected set (`aij = 1000`, `aji = 2000`), `BLKSTAT = 0` on both arms:

- **20 stages / feed 10 / RR 2** (the previous geometry): base `D\MOLEFRAC\MIXED\METHANOL` = **0.9982** (already against the purity ceiling), effect of dropping `BDBANK` = **+0.001772**. `took_effect` is still `true`, but the demo shows almost nothing.
- **10 stages / feed 5 / RR 0.5** (**shipped**): base = **0.908955** → injected = **0.931877**, effect = **+0.022922** — far from the ceiling, so the effect is unmistakable (**≈13× the old signal**).

**Iron rule for building a parameter-injection demo: never pick the working point at the top of the achievable range.** A near-ceiling spec still passes `took_effect = true` while demonstrating nothing, and a reader can reasonably conclude the `BDBANK` surgery failed. (The same trap in reverse is §9's "pinned-down" region — there D has no gradient; here the *parameter* has no leverage.)

Conclusions: **dropping `BDBANK` is both necessary and sufficient**; `ESTIMATE = NO` makes no difference (V3 ≡ V4) but is harmless and matches what the GUI writes, so it is kept. Both runs converge, so the shift is a genuine parameter effect, not a convergence artefact. Runnable template: `examples/case17_binary_param_fit.py --part A` (`_strip_bdbank()` is the entire fix).

### 36.4 COM-side facts about this subtree (v3.3.0 additions)

| Attempt | Result |
|---|---|
| `...\<PARAM>-1\Input\ESTIMATE` write | **writable**, but enum is only `NO` / `YES` — `'USER'` → `无效符号值 USER不是一个有效值` |
| `...\<PARAM>-1\Input\OPT_SOURCE` write | `AE_UNDERSPEC` for every candidate value → not writable |
| `...\<PARAM>-1\Input\UVAL1` write | `AE_UNDERSPEC` (re-confirms §36.1's "unwritable" finding; a slightly different errcode family than the `errcode 10` recorded in v3.2.0 — same verdict) |
| `...\<PARAM>-1\Input\LABEL1..12\<PARAM>` read | **works, and is authoritative** — always read the label order here |

### 36.5 LABEL order is build- and method-specific — read `Input\LABEL1..12`, never assume

Measured on this V11.0 build, both lists were read off the live document (`Input\LABELn\<METHOD>`):

| LABEL | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **WILSON-1** | Tlower | Tupper | aij | aji | bij | bji | cij | cji | dij | dji | eij | eji |
| **NRTL-1** | aij | aji | bij | bji | cij | dij | eij | eji | fij | fji | Tlower | Tupper |

> ⚠️ **Both differ from the tables written in v3.2.0** (which listed WILSON as `aij,aji,bij,bji,cij,cji,dij,dji,Tlower,Tupper,eij,eji` and NRTL the same way). The tables above are the real readback. Note also that **NRTL-1 exposes no `cji` and no `bji`**, and the NRTL non-randomness parameter α is **not** a BPVAL label here — it lives in the separate `Alphaij` parameter list.
>
> Consequence for code: **map by name, never by index** (`read_label_order()` in `case17` does this and raises `KeyError` on an unknown name, so a wrong name fails loudly instead of silently writing the wrong column).

### 36.6 Reading a paper's parameter table from PDF — use coordinates, not text flow

Tables are often vector-drawn (no embedded image) and the plain text stream scrambles columns. Use a pypdf visitor and align by x-coordinate:

```python
import pypdf
p = pypdf.PdfReader(pdf).pages[1]
items = []
def v(text, cm, tm, fd, fs):
    if text.strip():
        items.append((round(tm[5],1), round(tm[4],1), text.strip()))   # (y, x, text)
p.extract_text(visitor_text=v)
for y, x, t in sorted(items, key=lambda r: (-r[0], r[1])):
    if <y_lo> < y < <y_hi> and x > <x_lo>:
        print(f"{y:6.1f} {x:6.1f}  {t!r}")
```

Column identity comes from the x-position of the header row; group each data row's tokens by nearest header x. `"/C0"` fragments in the output are the minus sign `−` rendered as a symbol-glyph pair.

### 36.7 Verification recipe (must do this, it is the whole point)

Run the **single critical column alone** with the paper's own feed composition, before/after injection, and compare against the figure:

```
before injection (databank defaults) : D=...  B=...  B[key=...]  Ttop=... K
after  injection (paper params)      : D=...  B=...  B[key=...]  Ttop=... K
paper figure / literature value      : D=...  B=...  B[key=...]  Ttop=... K
```

(fill in the three lines with your own before/after/literature numbers)

A large jump between the "before" and "after" lines is the signature that the parameters were the missing piece. **If the before/after results are identical, the injection did not take effect** — check in this order: (1) **is `BDBANK` still on the declaration line?** (§36.3 — this is the cause ~90 % of the time); (2) did the `BPVAL` record land after the declaration's `NEL = <n>` and before the `\ \ ? ` that closes it; (3) does `CID1`/`CID2` match the document's own component order; (4) does `PARAMNAME2` match the declared name.

### 36.8 Related RadFrac spec facts

- `COL-SPECS` encodes **which spec is active via the status code**, not via `SPC_D`/`SPC_RR`: `BASIS-RR = 2.13 <-1> <0>` → `<-1>` = active, `<-89>` = inactive estimate. Writing `BASIS_RR`/`BASIS_D` through COM keeps the existing codes; writing the wrong node makes `BLKSTAT=None`.
- `SPC_D`/`SPC_RR`/`SPC_Q1`/... under `Block\Input` are **Design-Spec availability flags**, not the main-spec selector; toggling them changed nothing in testing.
- `BASIS_D` has a hard lower bound of `3.6e-12` (cannot be zeroed) — zeroing it makes the column emit ~0 distillate with RR→1e8.
- `TRAY-SIZE`-dependent outputs (`DIAM`, `B_TEMP`, `TOP_TEMP`, `BOTTOM_TEMP`) are only populated after Tray Sizing is enabled; to report a bottom temperature without it, read the bottoms product stream's `TEMP_OUT\MIXED`.
- **Recycle/tear loops**: when the paper's figure supplies the recycle composition, the fastest faithful route is the **fixed-tear method** — set the recycle stream to the paper's value and solve each column; do not attempt to build a convergence block. In this build a `CV-1` block could not be created via COM (`Elements.Add('CV1!Convergence')` → `Aspen.MicroDMS: Unable create object`) nor reliably via bkp surgery (`SPEC` tear list stayed empty). Report the residual tear mismatch honestly instead of hiding it.
- **Figure self-consistency check**: convert the figure's mass flows + mass fractions to molar flows *before* claiming they do not balance. Balances that look broken usually close to <0.1 % mol once converted — the apparent mismatch is a mass-fraction/mole-fraction mix-up.

---

## 37. Parameter Fitting: Data-Fit Regression (`Regression` is COM-creatable, `Data-Set` is not) (2026-10 v3.3.0 field-verified)

> Positioning: **fitting your own binary interaction parameters (or any model parameter) to experimental data inside Aspen**. Use it when the literature supplies *experimental data points* instead of fitted parameters, or when you must re-fit the databank values to your own VLE/LLE/heat-of-mixing set. The product is a set of parameters that is then injected back into the flowsheet through §36's surgery — §37 and §36 are two halves of the same workflow: **§37 produces the numbers, §36 loads them**.

### 37.1 Where it lives, and what COM can and cannot create

Tree location: `\Data\Model Analysis Tools\Data-Fit\{Regression, Data-Set}` (a Model Analysis Tool, so per the skill's default policy it is **opt-in** — create it only when the user asks for fitting).

| Object | Path | `Elements.Add(...)` | Verdict |
|---|---|---|---|
| **Regression** | `...\Data-Fit\Regression` | `Add("REG1")` — **bare name, no `!Type` suffix** | ✅ **creatable** |
| **Data-Set** | `...\Data-Fit\Data-Set` | `Add("SET1")` / `Add("DS1!Data-Set")` | ❌ `Aspen.MicroDMS: Unable create object` |
| Convergence block | `...\Convergence` | `Add("CV1!Convergence")` | ❌ same error (re-confirms §36.8) |
| Properties analysis | `\Data\Properties\Analysis` | `Add(...)` | ❌ same error |

> `Regression` being creatable is what makes a **hybrid** route possible and cheap: create/configure `REG1` through COM (its `Input` is flat and writable), and transplant only the `Data-Set` (and the `VARY`/`USING`/`DATA` grammar that describes the fit) by text surgery. In practice the whole DATA-FIT section is transplanted together — see §37.4.

### 37.2 `Regression` input/output shape (measured)

- `...\Regression\<name>\Input` = **54 FLAT fields** (not list nodes): `ALGORITHM`, `MAX_ITER`, `RFCTOL`, `XCTOL`, `OBJECT_FUNC`, `SIM_LEVEL`, plus a `VARY*` group (`VARY-VARTYPE`, `VARYPARAMNO`, `LOWER`, `UPPER`, `VARYLINE1`, `VARYLINE2`) — each individually writable via `FindNode(...).Value = x`.
- `...\Regression\<name>\Output` = **45 FLAT fields**, read-only results: `BLKSTAT`, `CVSTAT`, `OBJ_FUNC`, `STAND_DEV`, `VAL1`, `ESTVALUE`, `RESIDUAL`, `SIGMA`, `ITER` … Read the fitted parameter value from the `VAL*` fields and the goodness of fit from `OBJ_FUNC`/`STAND_DEV`.

### 37.3 `Data-Set` input shape (measured after a transplant)

`...\Data-Set\<name>\Input` has 26 children: a `FVN_*` list group keyed by the **DEFINE variable name** (one row per defined experimental variable), plus `USE` and `VALUE` lists and `OPT_CATEG`. Concretely each define row carries `FVN` (the variable name), `FVN-VARTYPE`, `FVN-STREAM`, `FVN-SUBS`, `FVN-COMPONEN`, `FVN-UOM`.

Semantics: a **DEFINE** declares one measured/known quantity; each **DATA** row attaches a value to one DEFINE at one experimental point index, tagged `PROPLABEL = INPUT` (a value you impose, e.g. the composition) or `RESULT` (a value you compare against, e.g. the measured bubble T). The regression then varies the parameters so the simulated `RESULT`s match.

### 37.4 bkp grammar for the DATA-FIT section (extracted verbatim from `Examples\How To\Data Fit\datafit2.bkp`)

Two records, both inserted **before the `? "STREAM-GROUP"` section** of the skeleton:

```
? "DATA-FIT" REGRESSION <regname> ? ; "<unit-set>" ; \
      DESCRIPTION DESCRIPTION = "..." \
      \ VARY VARY-VARTYPE = PARAMETER VARYPARAMNO = <n> LOWER = <v> <0> <0> UPPER = <v> <0> <0> \
             VARYLINE1 = "<param-list>" VARYLINE2 = "<sub-dataset>" \
      \ ALGORITHM RFCTOL = 1E-4 <0> <0> XCTOL = 1E-4 <0> <0> \
      \ BLOCKOPS SIM-LEVEL = <n> \

? "DATA-FIT" "DATA-SET" "POINT-DATA" <setname> ? ; "<unit-set>" ; \
      DESCRIPTION DESCRIPTION = "..." \
      \ DEFINE FVN = <var> FVN-VARTYPE = "<type>" FVN-STREAM = <stream> FVN-SUBS = MIXED \
               FVN-COMPONEN = <comp> FVN-UOM = "<uom>" \
      \ USING USE = <mode> \
      \ DATA 1 PROPLIST = <var> PROPLABEL = INPUT|RESULT VALUE = <v> <0> <0> / ... \
```

Iron rules:
- **`VARYPARAMNO` = 1** with `VARYLINE1 = "<parameter-list>"` (e.g. `"NRTL-1"`) and `VARYLINE2 = "<sub>"` selects *which* parameter group is being fitted; to fit a specific elementary parameter, one VARY record per parameter with `VARYPARAMNO = <index>`.
- **Every dimensional value carries the `<value> <0> <0>` unit triplet** — omit it and the record is silently malformed (regression never runs, `BLKSTAT=None`). This is the single most common cause of "the transplant loads but does nothing".
- `SIM-LEVEL` = the block-operation simulation level (`datafit2` uses 9; 3–4 also work for simple PROP-only fits — match what the source file uses when possible).
- `USING USE = ...` — one `USE` row per DEFINE; `STD-DEV` treats the DEFINE as accompanied by a standard deviation, `DATA` as a plain datum.
- `FVN-VARTYPE` accepted values seen: `MOLE-FLOW`, `MASS-FLOW`, `MOLE-FRAC`, `MASS-FRAC`, `COMPOSITION`, `TEMPERATURE`, `PRESSURE`, `STREAM-VAR`, `BLOCK-VAR`. **The exact enum is build-specific** — read a native `datafit*.bkp` for the type you need before production use.
- Unit set on both records must match the document's `INSET` (`datafit2` uses `METCKGCM`; `MET_MOLE` also loads).

### 37.5 Verified results on this build (2026-10-07)

Transplanting the `REGRESSION` + `DATA-SET` records into a fresh NRTL **methanol/water** document loads **cleanly** and materialises **both** objects:

```
Regression\REG1  count=1  names=['REG1']     REG1\Input\ALGORITHM  -> 'NL2SOL'
Data-Set\SET1    count=1  names=['SET1']     SET1\Input\DESCRIPTION -> 'Experimental VLE points'
```

Runnable template: `examples/case17_binary_param_fit.py --part B` (`make_datafit_section()` builds both records; `part_b()` performs the transplant and asserts both counts).

**v3.8.0 — where the experimental points come from, and why that matters.** The shipped data set is not borrowed from a literature table: the four `FIT_POINTS` are **standard-pressure bubble points computed by this document's own NRTL on this build** — `(x_METHANOL, T °C) = (0.10, 88.16) · (0.30, 78.52) · (0.50, 73.49) · (0.70, 69.71)` — obtained with a Heater block (`F(IN)`/`P(OUT)` + `SPEC_OPT="PV"` + `VFRAC=0`; note a **Flash2** needs **both** `V(OUT)` and `L(OUT)` or the block silently drops out of the run). `part_b`'s feed temperature was likewise moved to its own atmospheric bubble point (`346.64 K`, was `350.0`). **Why:** a self-consistent data set makes the transplant a *test of the mechanism* rather than a comparison against a third party's numbers — the objective function's magnitude then tells you whether the regression ran, not whether the source data matched your property method. If you are fitting real experimental data instead, the same structure applies; just do not mix a data set and a property method that disagree, or a working mechanism will look broken.

> **Scope note (honest):** this skill verifies that the DATA-FIT section *loads and materialises* with writable inputs and readable outputs. Driving the regression to convergence is done from the Aspen GUI's **Data-Fit** ribbon (or by starting the run with the regression as the active run target) — the COM-side driver for a regression-only run was not established in this session, so **do not claim a full COM-only fit** until you verify it on your build. The reliable division of labour is: build the regression by surgery → run the fit in the GUI (or via your verified run path) → read the fitted `VAL*` from `Regression\<name>\Output` → inject them into the flowsheet via **§36**.

### 37.6 Recommended §37 → §36 workflow

1. Build a minimal document (property method + components + the experimental setup streams/blocks) via COM; `Export(1, skel)`.
2. `_strip_bdbank()` on the parameter declaration (**§36.3**) — required, otherwise the fitted values will be discarded on reload too.
3. Transplant the DATA-FIT section (**§37.4**) before `? "STREAM-GROUP"`.
4. Load, run the fit, read `OBJ_FUNC` / `STAND_DEV` / `VAL1..n` from `Regression\<name>\Output`.
5. Feed those `VAL`s into the `BPVAL` record of a production document via §36.1–§36.2, and verify with the before/after single-column test of §36.7.
