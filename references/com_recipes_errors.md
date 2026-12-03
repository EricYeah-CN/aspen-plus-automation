# Aspen Plus V11 Native COM Recipes — Error & Warning Capture

> **Companion volume to [`com_recipes.md`](com_recipes.md)** (the core manual — read that first). This file holds §41 only: Complete error / warning capture: the four parallel surfaces and the .his History file, the corrected "is it clean?" criterion, and the diagnostics cost model..
>
> All paths are node-by-node probe-verified on a real Aspen Plus V11.0 machine; unit conventions live in [`unit_systems.md`](unit_systems.md).


## 41. Complete Error / Warning Capture (the four parallel surfaces + the History file) (2026-10-09 v3.6.0 — every claim below measured on V11.0 with a live document)

**Why this section exists.** Until v3.5.0 the skill judged health from `Block\Output\BLKSTAT` plus the seven `\Data\Results Summary\Run-Status\Output` keys (`RSTAT/SSTAT/CSSTAT/CVSTAT/TOTSTAT/BLKSTAT/PER_ERROR`). Field testing showed that combination **misses whole classes of messages**, and the most important miss is silent:

| What failed | `BLKSTAT` | `BLKMSG` | Run-Status node | `ExportReport` | Where the message ACTUALLY is |
|---|---|---|---|---|---|
| A block spec is missing at input-translation time (`*** SEVERE ERROR (EDBSEM.1) BLOCK: "H1" APPEARS IN THE FLOWSHEET, BUT NO BLOCK PARAGRAPH HAS BEEN ENTERED FOR IT.`) | `None` | `None` | **the whole `Run-Status\Output` node does not exist** | nothing written | **`.his` only** (+ `COMPSTATUS` bit `INPUT_INCOMPLETE`) |
| A property-system bound is violated (`* WARNING IN PHYSICAL PROPERTY SYSTEM (LCLIMS.4) UPPER BOUND VIOLATED FOR COMPONENT ACETONE`) | `0` on every block | `None` | `CVSTAT=0`, but `PER_ERROR=1` with the text in the `PER_ERROR` **list node** | — | `\Data\Results Summary\Run-Status\Output\PER_ERROR\1..n` **and** `.his` `*** INPUT TRANSLATOR MESSAGES ***` |
| A unit op fails at run time | `2` | short text | `UOSSTAT=2` | — | `BLKMSG` + `PER_ERROR` rows + `.his` `*** CALCULATION TRACE ***` + `.rep` `PROBLEM STATUS SECTION` |
| A tear loop stops short | `1` on the solver | — | `CVSTAT≠0`, `PER_ERROR` names `$OLVER01` | — | `$OLVERxx\Output` (§38) + `.his` |

**The four parallel surfaces — collect all four, they do not overlap.** The single entry point is now `common_aspen.collect_diagnostics(app, tree, outdir=...)`, which returns a dict and `report_diagnostics()` renders it. Template: `examples/case21_diagnostic_capture.py`.

### 41.1 Surface 1 — `app.Export(code, stem)`: the engine's own text files

The enum is `HAPEXPType`, read from the shipped type library `happ.tlb` ("Aspen Plus GUI 37.0 Type Library", `D:/Aspen V11\Aspen Plus V11.0\GUI\VBDotNetexample\happ.tlb`; the same library also backs the official VBA sample `RunAllExamples.bas` next to it). Measured on V11.0, steady state:

| code | name | extension actually written | size observed | note |
|---|---|---|---|---|
| 1 | `BACKUP` | `.bkp` | 56 552 B | the text bkp used by every surgery recipe |
| 2 | `REPORT` | `.rep` | 15–19 kB | **contains the `PROBLEM STATUS SECTION` → `BLOCK STATUS` verdict box** |
| 3 | `SUMMARY` | `.sum` | 26–31 kB | block + stream summary |
| 4 | `INPUT` | `.inp` | ~1.8 kB | input-language file |
| 5 | `INPUT_GRAPHICS` | `.apmbd` + `.inp` | 4 096 / 1 777 B | |
| 6 | `RUNMSG` | `.cpm` | **0 B** | ⚠️ dead end in steady state — do **not** rely on `.cpm` |
| 7 / 8 | `REPORT_INPUT` / `REPORT_SUMMARY` | `.rep` (+`.inp`/`.sum`) | | |
| 12 | `SUMXML` | `.xml` | 79–89 kB | machine-readable summary (`<Run-status name="RUN-STATUS">`, …) |
| **13** | **`HISTORY`** | **`.his`** | **6–64 kB** | ⭐ **the most complete text record — translator messages, warnings, severe errors, calculation trace** |
| 15 | `PDF` | `.appdf` + `.for` + **`.his`** | 298 kB / 0 B / 15 kB | side effect: writes a `.his` too |
| 18 / 19 / 20 / 21 | graphics inp / `APRBACKUP` / `APRPDF` / `APRREPORT` | `.apmbd`/`.aprbkp`/`.aprpdf`/`.aprrep` | | |
| 0, 9, 10, 11, 14, 16, 17 | `USRDEF`, `FLOWDYN`, `PDYN`, `DXF`, `PFS`, `EOATSLV`, `EOATACT` | — | nothing | silent no-op (9/10/11 need dynamic mode; 0 needs a user-defined engine-file mapping) |

⚠️ **The two traps:**

1. **Aspen rewrites the extension you pass.** `app.Export(13, r"...\x.dat")` lands as `x.his`. Never assert on the path you gave — glob `stem + ".*"` (that is exactly what `common_aspen.export_as()` does). Passing a `.bkp` name for `Export(1)` "works" only by coincidence of the same extension.
2. **`Export` raises nothing when a code produces no file.** Codes 0/9/10/11/14/16/17 return normally and write nothing; only a size check tells you.

The engine *also* drops `<document>.his` / `_<runid>.his`, `_<runid>.rp1` (TOC), `_<runid>.rp2` (report), `_<runid>.{sum,sor,scr,sin,inm,ads,jnl}` into the document's directory — but their contents/sizes differ run to run (measured 4 278 B / 5 094 B / 15 457 B for three different "same" histories). **Use the explicit `Export(13)`; it was bit-identical to `_<runid>.his` in one session and different in another — do not depend on the ad-hoc files.**

### 41.2 Surface 2 — `app.Engine.ExportReport(path, contents, object_id)`

`contents` is `HAPReportType`. **Measured V11 semantics** (correcting §39.3's "use `contents=13` and nothing else" — that is right for the *block/internals* report, but the enum has 21 members and `contents=1 + object_id` is the real per-block selector):

| `contents` | name | measured behaviour |
|---|---|---|
| 0 | `INTERACTIVE` | **writes nothing** (delegates to the GUI) |
| **1** | **`BLOCK`** | `object_id=""`/`None` → **all blocks' report** (~1.3 kB on a 2-block case); `object_id="B2"` → **just block B2** (2 029 B). *This is the per-block route.* |
| 2 | `CONVERGENCE` | writes the convergence portion |
| 13 | `REPORT` | the default report body — the section §39 reads for `TRAY SIZING/RATING CALCULATIONS`. **Size depends entirely on the document's `\Data\Setup\ReportOptions`**: 2 024 B on a 2-block flash, 12–15 kB on a flowsheet with a Design-Spec, 31 kB on the Column-Internals case of §39. |
| 14 | `TOC` | table of contents |
| 15 / 16 / 17 / 18 / 19 / 20 | `FLOWSHEET_BALANCE` / `PROP_TABLE` / `DESIGN_SPEC` / `CONNECTING_STREAMS` / `CONSTRAINT` / `OPTIMIZATION` | **0 bytes unless the document actually contains that tool** |
| 3–12 | `COST`…`REGRESSION` | only when the matching tool exists |

Unlike `Export`, **`ExportReport` writes to exactly the path you hand it** (no extension rewrite). It cannot be used to recover input-translation failures — the report generator never runs (Part A of `case21_diagnostic_capture.py` writes nothing at all).

### 41.3 Surface 3 — the `Run-Status\Output` matrix (40 children, not 7)

`\Data\Results Summary\Run-Status\Output` was enumerated field by field. The full set on V11.0 (measured values on a clean 2-block flash shown):

| group | fields | clean value |
|---|---|---|
| run | `RSTAT` `RSTAT2` | `0` / `None` |
| severity | `SSTAT` `SSTAT2` | `0` / `None` |
| convergence | `CSSTAT` `CSSTAT2` `CVSTAT` `CVSTAT2` `BLKSTAT` `TOTSTAT` | `2`/`None`/`0`/`None`/`None`/`None` |
| **subsystems** | **`ITSTAT`** (input translation) **`UOSSTAT` `UOSSTAT2`** (unit ops) **`PROPSTAT` `PPSTAT` `PCESSTAT`** (physical property) **`SENSSTAT` `SENSSTAT2`** (model-analysis tools) **`FORSTAT` `RPTSTAT`** | `0`/`0`/`8`/`None`/`2`/`None`/`2`/`None`/`None`/`None` |
| messages | `PER_ERROR` | `1` when the translator issued anything, `0` otherwise |
| provenance | `INPUT` `RUNID` `ITDATE` `SPDATE` `USER` `USER2` `MACHINE` `NODENAME` `VERNO` `PAMB` `NUMBER` `SITEID` `DESCRIPTION` | e.g. `RUNID='_4945udt'`, `ITDATE='OCTOBER 9, 2026  8:49:51 P.M.'` |
| unit/node | `Unit Set` `Prop Data` `User Table` `User Tree` | |

Three of these carry real information the pre-3.6.0 recipe ignored: **`UOSSTAT`/`UOSSTAT2`** (a second, independent unit-operation verdict — `UOSSTAT=0, UOSSTAT2=8` on a clean run), **`ITSTAT`** and **`SENSSTAT`** (`2` = the tool does not exist).

⭐ **`ITSTAT` semantics — corrected by a controlled A/B (2026-10-09).** The first measurement in this section read `ITSTAT=4` on every run and it was wrongly written down as "4 on a clean run". It is not. Same units (`MET`), same method (`PENG-ROB`), same topology (Heater → Flash2), **only the component list differs**:

| document | `ITSTAT` | `Run-Status\Output\PER_ERROR` counter | `.his` translator messages |
|---|---|---|---|
| `WATER` only | **`0`** | `0` | none |
| `WATER` + `ACETONE` | **`4`** | `1` (may read `0` on a re-run) | 1 WARNING, tag `LCLIMS.4` |
| translation failed (missing block paragraph) | **node ABSENT** | `0` | `SEVERE ERROR (EDBSEM.1)` |

⇒ **`ITSTAT == 0` = translation clean · `ITSTAT == 4` = translation completed WITH warning-class messages (go read the translator messages — the run itself may still be perfect) · `ITSTAT == 2` = translation failed · node absent = the engine never entered the solver.** Note `ITSTAT` in the `4` case is **not** accompanied by any block anomaly: every block stayed `BLKSTAT=0`, `BLKMSG=None`.

⚠️ **`PER_ERROR` is a list node.** Read `FindNode(base + r"\PER_ERROR").Elements(i).Value` for `i` in `1..Count` (or walk `\1`, `\2`, … until a missing node) — the *scalar* `PER_ERROR` value is only a counter, and the counter can read `0` while the rows are still there. **The row count and the leading sentence vary with where the messages came from.** Two measured shapes:

```
# (a) provider-library / specification messages -- 6 rows, sentence-prefixed
1='The following messages were issued during Input Translation:'   2=''
3='*  WARNING IN PHYSICAL PROPERTY SYSTEM'          4='   PARAMETER DCPLS/ELEMENT  1 (DATA SET 1)'
5='   UPPER BOUND VIOLATED FOR COMPONENT ACETONE'   6='   VALUE =  0.66696E+14, UPPER BOUND =  0.10000E+10'

# (b) fresh COM-built document, same warning -- 4 rows, no sentence
1='*  WARNING IN PHYSICAL PROPERTY SYSTEM'          2='PARAMETER DCPLS/ELEMENT  1 (DATA SET 1)'
3='UPPER BOUND VIOLATED FOR COMPONENT ACETONE'      4='VALUE =  0.66696E+14, UPPER BOUND =  0.10000E+10'
```
Note this **did not** appear in any block's `BLKSTAT`/`BLKMSG`. The DCPLS upper-bound warning is deterministic and therefore a useful **fixture** for testing a diagnostic collector: add `ACETONE` (with `WATER`, `PENG-ROB`) and you get a converged flowsheet that still carries a property-system warning.

### 41.4 Surface 4 — per-block `BLKMSG` / `PER_ERROR`, and the `HAP_COMPSTATUS` bitmask

- `\Data\Blocks\{blk}\Output\BLKSTAT` (`0`/`1`/`2`/`None`), `…\BLKMSG` (short sentence), `…\PER_ERROR` (list node with the long text). Unchanged from `errors §1.1`.
- **`node.AttributeValue(12)` = `HAP_COMPSTATUS`, a 21-flag bitmask** whose names come straight from the type library:

  `RESULTS_SUCCESS=1  NORESULTS=2  RESULTS_WARNINGS=4  RESULTS_INACCESS=8  RESULTS_INCOMPAT=16  RESULTS_ERRORS=32  INPUT_INCOMPLETE=64  INPUT_COMPLETE=128  INPUT_INACCESS=256  INPUT_NEUTRAL=512  UNRECONCILED=1024  RECONCILED=2048  DISABLED=4096  ENABLED=8192  EOSYNC=16384  EOSYNC_WARNINGS=32768  EOSYNC_ERRORS=65536  EOFAIL=262144  EOERROR=524288  EOSYNC_UNSYNC=1048576  NOT_RUN=2097152`

  Measured and genuinely useful: on a **pre-run input-translation failure** both offending blocks reported `0x202042 = NOT_RUN + ENABLED + INPUT_INCOMPLETE + NORESULTS` while `BLKSTAT` was `None` — i.e. this is the only COM-readable per-block signal that says *"your input is incomplete"* before the solver ever starts.
- ⚠️ **It is not refreshed by `Engine.Run2()`.** On a flowsheet that had just converged (`BLKSTAT=0` for every block) `AttributeValue(12)` still read `0x2081 = NOT_RUN + ENABLED + RESULTS_SUCCESS`, and `app.Readback()` raised `非选择性的参数` (E_INVALIDARG) rather than refreshing it. **Use it as a pre-run sanity probe, not as a result verdict.**
- Related attributes exist for equation-oriented users: `HAP_HASEOMSG=69` (readable, returned `0`), `HAP_SHOWEOMSG=70`, `HAP_EONODENAME=79`.
- `app.Engine.ControlPanel` and `app.Engine.RunControl` are declared on `IHAPEngine` but **raise `E_NOTIMPL (0x80004001)` on V11.0** — there is no COM handle on the GUI control-panel message list. The `.his` is the substitute.
- `tree.NextIncomplete()` on the document root raises `Aspen.Navigation: 该功能尚未生效`; call it on a sub-node.

### 41.5 The History file (`.his`) — anatomy and the diagnostic level

Sections (flush-left `*** NAME ***` headers, `latin-1`, CRLF), in order:

```
*** INPUT SUMMARY ***                 ← numbered echo of the translated input
*** INPUT TRANSLATOR MESSAGES ***     ← ⭐ translator warnings/severe errors live HERE
*** CALCULATION TRACE ***             ← per-unit trace, depth controlled by the diagnostic level
*** FLOWSHEET ANALYSIS MESSAGES ***   ← connectivity by stream/block + computation order
```

Severity is carried by leading asterisks — measured verbatim strings:

```
  *   WARNING IN PHYSICAL PROPERTY SYSTEM                      (LCLIMS.4)
  *** SEVERE ERROR                                             (EDBSEM.1)
      BLOCK: "H1" APPEARS IN THE FLOWSHEET, BUT
      NO BLOCK PARAGRAPH HAS BEEN ENTERED FOR IT.
      INFORMATION                                              (DELDAN.1)
      STREAM: "HOUT" HAS NO SOURCE OR DESTINATION.
      IT WILL BE SAVED TEMPORARILY.
  ****DUE TO PREVIOUS SEVERE ERROR(S), FLOWSHEET ANALYSIS
      AND PROGRAM GENERATION WILL NOT TAKE PLACE.
 SIMULATION PROGRAM CANNOT BE EXECUTED BECAUSE OF
 ERRORS IN INPUT TRANSLATION, PLEASE CHECK HISTORY FILE
```

#### 41.5.1 The severity grammar — why "count the asterisks" does not work

The naive rule ("`*` = warning, `**`/`***` = error/severe") **fails in both directions**, and both failures are reproducible:

**(a) FALSE POSITIVE — trace rows look like errors.** `*** FLOWSHEET ANALYSIS MESSAGES ***` contains per-iteration trace rows, and `*** CALCULATION TRACE ***` contains property dumps:

```
      *** OUTSIDE LOOP ITER NO.  1      RMS ERROR:  0.00000     *********
      *** OUTSIDE LOOP ITER NO.  2      RMS ERROR:  0.868715    *********
```
`RMS ERROR` contains the word `ERROR`, so a keyword rule counts a **perfectly converged** flowsheet's `RMS ERROR: 0.00000` line as an error. Also a false positive: `  *** THIS RUN USES THE PROPERTIES ENTERPRISE DATABASE ***` (a banner in the translator section) and two heavily-indented table artefacts — the `KEY TO SYMBOLS` legend (`               *      DEFAULT VALUE`) and the table title (`                    *STREAM CONNECTION TABLE*`).

**(a2) FALSE POSITIVE — the Wegstein convergence-history table (found 2026-10-09 on a real 8-block recycle flowsheet; the addendum that fixed `§41`).** The trace table in `*** FLOWSHEET ANALYSIS MESSAGES ***` brackets its **label** with asterisks instead of merely leading with them:

```
        ** INSIDE LOOP **    1  0.50701
        ** INSIDE LOOP **    2  0.25542
 *** OUTSIDE LOOP ***    1    1    9  0.67490E-01
 *** OUTSIDE LOOP ***    2    1    6  0.26513E-01
```

These rows have **no severity keyword at all**, so the keyword rule correctly ignores them — but the *fallback* rule ("2+ leading asterisks ⇒ error"), which exists only to catch `****DUE TO PREVIOUS SEVERE ERROR(S)`, promoted every one of them. A converging recycle loop emits dozens (measured: **37** on an 8-block RCSTR + 3-column flowsheet, `*** OUTSIDE LOOP ***` written once per Wegstein iteration), which drowned the flowsheet's **single genuine warning**. Two fixes, both structural: (i) a line matching `^\s{0,10}\*{2,}[^*]+?\*{2,}\s*[0-9][0-9 \t.+\-Ee]*$` — an asterisk run, a label, a **second** asterisk run, then digits only — goes to `banners`; (ii) the star-count fallback in `_his_severity()` now returns `info` instead of `error` whenever the text contains a second `**`, so nothing of that shape can ever become a false ERROR. ⚠️ **A real message never contains a second asterisk run**, and a legitimate follow-up summary (`****DUE TO PREVIOUS SEVERE ERROR(S)`) still buckets as `severe` because `SEVERE` is in its text. Regression guard: the synthetic case in `examples/test_history_parser.py`.

**(b) FALSE NEGATIVE — messages truncated to their header, and `INFORMATION` missed entirely.** `INFORMATION` / `NOTE` headers carry **no asterisks at all** (`      INFORMATION                      (DELDAN.1)`), so an asterisk-driven scanner never sees them; and the explanation always lives on the following **continuation lines**, which are dropped if you record only the header.

**The structural rule that does work** (this is what `parse_history_messages()` implements):

| element | form | handling |
|---|---|---|
| section banner | 0–1 space indent, `*** NAME ***` | section switch. ⚠️ `*** INPUT TRANSLATOR MESSAGES ***` is preceded by a **form feed (`0x0C`)** — a `startswith("***")` test misses it, so strip `\f` first. `  *** THIS RUN USES … DATABASE ***` is indented 2 and is **not** a section |
| message header | `<indent><asterisks><SEVERITY KEYWORD>` — the keyword sits **immediately after** the asterisk run; `(TAG)` code at the end | new message; extract the tag with `\(([A-Z][A-Z0-9]*\.[0-9A-Z]+)\)` |
| severity keywords | `SEVERE ERROR`, `SEVERE WARNING`, `ERROR`, `WARNING`, `CAUTION`, `INFORMATION`, `NOTE` | bucket: severe / error / warning / info |
| follow-up summary | `  ****DUE TO PREVIOUS SEVERE ERROR(S), …` — asterisk-led free text at ≤3 spaces, `DUE` is **not** a keyword | new message; severity comes from a free-text scan (`SEVERE` → severe) |
| continuation | indented, never starts with `*` | append to the open message; the message ends at the **first blank line** — or at a repeated structural opener, see below |
| trace / banner | asterisks at **both** ends, or ≥4 spaces indent with free text after the asterisks | `banners` bucket, **never** an error/warning |
| convergence-history row | asterisk run + label + **second** asterisk run + digits only (`*** OUTSIDE LOOP ***  1  1  9  0.67490E-01`, `** INSIDE LOOP **  1  0.50701`) | `banners` bucket, **never** an error/warning — see (a2); the star-count fallback must not promote it |

⚠️ **One trap that blank-line termination alone does not catch:** after a message the translator section repeats the boilerplate pair

```
      STREAM HOUT HAS BEEN ASSIGNED TO
      STREAM CLASS: CONVEN   BY BLOCK OUTLET.
      STREAM FEED HAS BEEN ASSIGNED TO
      STREAM CLASS: CONVEN   BY BLOCK INLET.
```
with **no blank line** in front of it, so a purely blank-line-terminated parser appends it to the preceding WARNING's text (measured: the `LCLIMS.4` warning body grew to include `STREAM HOUT HAS BEEN ASSIGNED TO STREAM CLASS: CONVEN BY BLOCK OUTLET. …`). Treat `STREAM <name> HAS BEEN ASSIGNED TO` / `STREAM CLASS:` as **terminators** for the open message.

**Fatal markers.** Two flush-left lines outside any message body state the verdict unconditionally — scan the whole file for them:

```
 SIMULATION PROGRAM CANNOT BE EXECUTED BECAUSE OF
 ERRORS IN INPUT TRANSLATION, PLEASE CHECK HISTORY FILE
```
`parse_history_messages()` puts them in `fatal`; `is_clean()` fails on them.

**Output shape of `parse_history_messages(path)`:**

```python
{"sections": {name: [raw lines]}, "translator": [...],
 "records":  [{section, kind, stars, tag, headline, body, text, severity, line}],
 "messages": [...],                 # every message text, deduped
 "severe":   [...],                 # severity == severe  (⊂ errors)
 "errors":   [...],                 # severe + error
 "warnings": [...], "info": [...],  # INFORMATION / NOTE
 "banners":  [...],                 # trace rows & banners, deliberately excluded
 "fatal":    [...], "path": path}
```
Measured on the three captures embedded in `examples/_gen_his_fixtures.py` (a `.his` is engine *output* — GBK bytes, form feeds, CRLF — so no `.his` file ships in the repo; `test_history_parser.py` calls `ensure_fixtures()` to write them byte-identically to `<outputs_root()>/case21_diagnostics/`):

| fixture | records | severe | errors | warnings | info | banners | fatal |
|---|---|---|---|---|---|---|---|
| `part_a_history.his` (block paragraph missing) | 3 | 2 | 2 | 0 | 1 | 1 | 2 |
| `part_b_history.his` (clean) | **0** | 0 | 0 | 0 | 0 | 3 | 0 |
| `part_c_history.his` (converged + property warning) | 1 | 0 | 0 | 1 | 0 | 12 | 0 |

An offline regression test for exactly these three cases ships as `examples/test_history_parser.py` (it materialises the embedded captures through `ensure_fixtures()` and replays them through the parser, so it needs no Aspen session); keep it in step if you refactor the parser.

**Diagnostic level — the knob the supplied "读取错误或警告的方式" note called "诊断级别为4或以上".** It is a real COM surface:

```
\Data\Setup\Diagnostics\Input\{SIM,SYS,PROP,STREAM,CONV,VAR,TVAR,ECON,COST}_LEVEL   (default 4)
\Data\Setup\Diagnostics\Input\{SIM,SYS,PROP}_LIMIT                                  (default 200)
\Data\Setup\Diagnostics\Input\SORTED  (default 'YES')   \Input\INSERT (default 'YES')
```
Measured effect on a 2-block flowsheet: at the **default 4** the `.his` is 6.5 kB (CALCULATION TRACE shows the per-unit `UOS BLOCK … MODEL: …` header plus the flash `KODE/NTRIAL/T/P/V/Q` line); at **level 6** it grew to **64 kB**, the extra being full NBS ideal-gas/departure property traces and `*** OUTSIDE LOOP ITER NO. n` dumps. Written values echo back into the input summary as `DIAGNOSTICS HISTORY SYS-LEVEL=4 SIM-LEVEL=4 …`. **Set it before `Run2`** — it only affects the run it precedes.

This closes the §40.9 open item ("the 'diagnostic level 5' verbose table … not measurable through this tree at all"). It is measurable; the path is above.

Also relevant, same subtree: `\Data\Setup\Run-Control\Input\{MAX_ERRORS, MAX_FILESIZE, MAX_FORT_ERR, MAX_TIME}` (how much the engine tolerates before aborting) and `\Data\Setup\ReportOptions\{Report,Block-Report,Stream-Report,Flowsheet-Report,Property-Report,ADA-Report,Batch-Operation,Stream-Names}\Input\…`, which is what makes `ExportReport(13)` big or small (e.g. `Report\Input\BLOCKS/STREAMS/PROPERTIES/…` booleans, `Stream-Report\Input\MOLEFLOW/MASSFRAC/WIDE/…`).

### 41.6 Python recipe — the one-call collector

`examples/common_aspen.py` (§ "DIAGNOSTICS -- complete error/warning capture"):

```python
from common_aspen import collect_diagnostics, report_diagnostics, set_diagnostics

set_diagnostics(tree, level=4, limit=200)   # optional; BEFORE Run2
run_and_wait(app)                           # or run_with_watchdog()

diag = collect_diagnostics(app, tree, outdir=r"...\diag", stem="run1")
print(report_diagnostics(diag))
print(diag["clean"], diag["reasons"])       # verdict + human-readable reasons
print(diag["status"])                       # the 40-field Run-Status matrix
print(diag["per_error"])                    # global PER_ERROR list lines
print(diag["blocks"])                       # per-block blkstat/blkmsg/per_error/compstatus
print(diag["history"]["severe"])            # .his SEVERE ERROR lines
print(diag["files"])                        # {"history": path, "report": path, ...}
```

The `.his` parser can also be driven on its own (no Aspen session needed) —
`examples/test_history_parser.py` materialises the three embedded fixtures through
`ensure_fixtures()` and asserts the whole grammar (24 checks, exit 0 when green):

```python
from common_aspen import parse_history_messages
h = parse_history_messages(r"...\part_c_history.his")
h["records"]          # [{section, kind, stars, tag, headline, body, text, severity, line}]
h["warnings"]         # ["IN PHYSICAL PROPERTY SYSTEM PARAMETER DCPLS/ELEMENT  1 (DATA SET 1) ..."]
h["banners"]          # trace rows, deliberately NOT errors
```

Helper inventory: `com_error_detail()` / `com_error_str()` (decompose `pywintypes.com_error` into `{hresult, source, description, scode}` — Aspen's useful text is in `excepinfo[1]/[2]`, e.g. `'Aspen.Navigation' / '请求了一个不可用的操作'`, `'(2041) 无法打开文件'`, `'无效符号值 USER不是一个有效值'`), `export_as()`, `export_history()`, `export_report()`, `export_summary()`, `export_report_text()`, `read_run_status()`, `per_error_lines()`, `collect_block_messages()`, `compstatus_names()`, `scan_tree_status()`, `set_diagnostics()`, `parse_history_messages()` (buckets: `sections` / `translator` / `records` / `messages` / `severe` / `errors` / `warnings` / `info` / `banners` / `fatal`), `is_clean()`, `collect_diagnostics()`, `report_diagnostics()`, plus the enum tables `HAP_EXPORT` / `HAP_REPORT` / `HAP_COMPSTATUS` / `RUN_STATUS_KEYS` / `DIAG_LEVEL_FIELDS`.

### 41.7 The corrected "is it clean?" criterion

`errors §1.9` said clean ⇔ `CVSTAT==0 and PER_ERROR==0`. **That is wrong in both directions** and is corrected here (and in `errors §1.9/§1.15`):

- **`CVSTAT`/`CSSTAT` encode "is there a convergence block", not "is there a warning".** A loop-less flowsheet reports `CVSTAT=2` (N/A) even when perfectly clean — measured on the acetone/water flash, the 2-feed mixer flash and the water heater, all with every block `BLKSTAT=0`. Requiring `CVSTAT==0` there produces a **false alarm**.
- **`RUN_CLASS` matters**: `CVSTAT=2` also appears on `PROP`/`PCES`-class documents.
- Use instead:

```python
ok, reasons = is_clean(read_run_status(tree), collect_block_messages(tree),
                       parse_history_messages(his_path))
```
which fails on: an **absent `Run-Status\Output` node** (input-translation failure), a `.his` **FATAL** marker (`SIMULATION PROGRAM CANNOT BE EXECUTED`, `ERRORS IN INPUT TRANSLATION`, …), any `.his` SEVERE ERROR or ERROR, any `BLKSTAT==2`, `UOSSTAT==2`, `ITSTAT==2`, a non-zero `PER_ERROR`, `SSTAT!=0`, `CVSTAT∉{0,2}`, and any block `BLKMSG`/`PER_ERROR` text — and lists every reason.

⚠️ **`ITSTAT==4` is NOT a failure** — it means the translator emitted warning-class messages; the run itself may be perfect. Report it, don't fail it (see §41.3). Likewise `.his` **WARNING** lines are surfaced but are not failures: `is_clean()` puts them in neither `reasons` nor a pass, `report_diagnostics()` prints them under `.his warnings (n)`. Only the `diag["clean"]` flag plus the reason list decide.

The two ends of the trap, as one table:

| scenario | `Run-Status\Output` | `BLKSTAT` | `BLKMSG` | `.his` | `ITSTAT` | pre-3.6.0 verdict | v3.6.0 verdict |
|---|---|---|---|---|---|---|---|
| block paragraph missing | **absent** | `None` | `None` | SEVERE ERROR + FATAL | absent | **CLEAN** ❌ | PROBLEMS FOUND ✅ |
| clean loop-less flash | present | `0` | `None` | no messages | `0` | **dirty** (`CVSTAT=2`) ❌ | CLEAN ✅ |
| clean loop-less flash (old trace rule) | present | `0` | `None` | `RMS ERROR: 0.00000` counted | `0` | **PROBLEMS FOUND** ❌ | CLEAN ✅ |
| loop-less flash + acetone | present | `0` | `None` | WARNING `LCLIMS.4` | **`4`** | CLEAN ❌ | PROBLEMS FOUND (warning) ✅ |

### 41.8 Honest scope

- **Measured on V11.0 this session** (2026-10-09, live documents, `D:/Aspen V11\Aspen Plus V11.0`): the whole `HAPEXPType` table's real output + extensions + sizes; `Export`'s extension rewrite; `ExportReport` semantics for `contents` 0/1/2/13/14 (incl. `object_id=""` vs a block name) and the empty 15–20; the 40-field `Run-Status\Output` enumeration with values; the `PER_ERROR` list-node content causing a property warning with all `BLKSTAT=0`; the `HAP_COMPSTATUS` values on three different flowsheets incl. the pre-run `INPUT_INCOMPLETE` case; `ControlPanel`/`RunControl` → `E_NOTIMPL`; `NextIncomplete()` on the root → `Aspen.Navigation 该功能尚未生效`; the `.his` section layout and the verbatim `EDBSEM.1` / `LCLIMS.4` strings; `\Data\Setup\Diagnostics\Input` defaults (all levels 4, limits 200) and the 6.5 kB→64 kB growth at level 6; `Run-Control` and `ReportOptions` child inventories; `Export(6)` `.cpm` = 0 bytes.
- **Enum names come from `happ.tlb`**, not from guessing — that file ships with V11 and also contains `IHNode`/`IHapp`/`IHAPEngine`/`IHNodeCol` member lists (`Node.AddClassAttribute`, `PrintUseful`, `ExportReport`, `EngineFilesSettings`, `OptionSettings`, …). `win32com.client.makepy.GenerateFromTypeLibSpec('<tlb path>')` generates readable Python modules from it (they land in `%TEMP%\gen_py`); that is how the tables here were obtained. V14 ships its own `happ.tlb` — **re-read it before relying on a code number on V14**.
**Completeness sweep (why "four channels" is the whole list).** To make sure no second message channel was being missed, the whole `\Data` subtree was walked recursively (depth 9) on a document that carries a real warning, collecting **every** node whose leaf name matches `(MSG|MESSAGE|ERROR|WARN|STATUS|STAT|NOTE|CAUTION)` — **62 nodes matched, and not one of them is a message carrier beyond the four channels above.** The only non-empty, non-counter matches were configuration scalars:

```
\Data\Convergence\Conv-Options\Input\STATE          = 'PH'    # convergence method state
\Data\Costing\Profit\Input\STATE                    = '0.074' # costing input
\Data\Properties\Specifications\Input\GLIQREFSTATE  = 'NO'    # reference-state switch
\Data\Setup\Run-Control\Input\MAX_ERRORS            = '50'    # tolerance knob, not a message
```

Two of the 62 are worth knowing about even though they were empty here: **`\Data\Flowsheet\Section\GLOBAL\Input\ERRMSG`** (the Flowsheet-Sections feature's own error field — user-facing, `None` on a normal document) and **`\Data\Properties\Estimation\Estimate\Output\PER_ERROR2/PER_ERROR3`** (property-estimation counters, read `'0'`). `\Data\Blocks\<blk>\Output\ROWSTAT/ROWSTATSG` also matched — those are the §40 `ROWSTAT3`-family convergence rows, not messages. And `\Data\Setup\Run-Control\Input\MAX_ERRORS` (**default 50**) is the engine's "how many errors before it aborts" tolerance, sitting next to `MAX_FILESIZE`/`MAX_FORT_ERR`/`MAX_TIME` — raise it if a run is being cut short by an error count rather than by converging.

- **Not established:** whether the native-Spanish/Chinese message text of a localized engine can be parsed by the English keyword patterns in `parse_history_messages()` (the engine here emits English bodies with localized OLE error text). Adjust the regexes if you run a localized build.
- **Not established:** the exact enum behind `ITSTAT` (only `0`, `4` and *absent* were observed; `ITSTAT==2` is inferred from the documented `UOSSTAT`/`CVSTAT` convention, not measured). Same for `UOSSTAT2=8` on a clean run — recorded, not explained.
- **Not established:** the `PER_ERROR` row ceiling. The largest list seen was 6 rows; `per_error_lines(maxn=60)` is a scan bound, not a measured limit.
- **Not established:** whether `HAP_COMPSTATUS` is refreshed on *some* code path — only that `Engine.Run2()` + `app.Readback()` do not refresh it (§41.4).
- **Still unreachable from COM:** the GUI control panel's own message list (`Engine.ControlPanel` / `Engine.RunControl` → `E_NOTIMPL`). If you need the panel's counters, the `.his` + `PER_ERROR` list are the closest substitutes, and the Open/Save-As path through the GUI is the only true source.
- **Related:** §39.3 (the `ExportReport(13)` internals read), §38 (`ROWSTAT3` / tear rescue), `errors §1.9/§1.10/§1.11/§1.15`.
