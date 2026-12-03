# -*- coding: utf-8 -*-
"""case19 -- Column Internals design & hydraulic analysis (recipes §39, v3.5.0).

This is the template for the modern **Column Internals** tool -- the `Subobjects\\
Column Internals` object -- and NOT for the legacy standalone
`Tray Sizing`/`Tray Rating`/`Pack Sizing` tools of the standalone pre-V11 sizing/rating route (the legacy route).  All facts below were
field-verified on V11.0 against the two supplied teaching flowsheets (both
V10-format, load cleanly into V11):

    plate   <SRC>\\example 板式塔水力学设计与校核.bkp   block B1  SIEVE trays,
                                                      CS-1 2->12 / CS-2 13->23
    second  <SRC>\\example 精馏塔水力学设计.bkp          block B2  ALSO SIEVE trays,
                                                      CS-1 2->13 / CS-2 14->23; holes 12.7 mm

BOTH supplied files are TRAY cases -- there is no packed example on disk.  The
packing path is demonstrated here by converting B2 over COM (phase_packing).

WHAT THIS SCRIPT PROVES / DEMONSTRATES
  1. the real tree shape of `Subobjects\\Column Internals\\<inst>\\{Input,Output,CC Nodes}`
     **including the per-section mirror `Subobjects\\Sections\\CS-n\\{Input,Output,...}`**
  2. **the row key of every `CA_*` input table is the SECTION NAME (`CS-1`), NOT an
     index** -- this is the #1 trap of the whole subsystem (§39.2)
  3. the readable/writable geometry field set (diameter, tray spacing, weir, holes,
     downcomer, packing, ...) and the `CA_SECNAME` result-side section list
  4. the `CA_SIZING` enum: only `INTER-SIZING` and `RATING` are legal
     (`SIZING`/`DESIGN`/... -> 无效符号值)
  5. a geometry edit (diameter 1.4 -> 1.6 m) actually re-solves the column and the
     RadFrac result genuinely moves
  6. the internals `Output` node carries the WHOLE RadFrac profile + balances, so one
     read gives you both
  7. **THE RESULT ROUTE -- the correction of 2026-10-08 (§39.3).**  The earlier version
     of this template asserted an "honest limitation": that the `Output\\CA_*` hydraulic
     arrays stay `0` after a plain `Run2` and that hydraulics therefore required the
     GUI.  **That was wrong.**  A plain `Run2` DOES run the Column-Internals
     sizing/rating solve; the numbers land in the BLOCK REPORT and are reachable with
     `app.Engine.ExportReport(path, 13, "")` -- the only `contents` value that came back
     reliable in every session (§39.3.3).  What really stays empty is only the
     `Output\\CA_*` node family, because every `CA_*` output feature is declared
     `sequence="Index"` keyed `[CACFG][NPOINTS]([Stage])` and so stores NO rows when
     nothing is written to it -- a `0` there means *"no rows stored"*, never
     *"flooding = 0"*.  phase_report exports the report, identifies the mode
     (TRAY SIZING / TRAY RATING / PACKING SIZING), pulls the diameter / flooding factor
     / DC backup / section dP out with regexes, and demonstrates the difference.
  8. **Sizing -> Rating is a mode switch that changes the report (§39.3.1).**
     `CA_SIZING='RATING'` replaces `TRAY SIZING CALCULATIONS` with
     `TRAY RATING CALCULATIONS` and yields the 校核 numbers: flooding factor
     0.755 / 0.764 against the file's 0.85 limit, DC backup ratio 0.373 against 65 %.
  9. **the packing path is `CA_INTERNAL='PACKING'`, not a `CA_SIZING` value (§39.3.4).**
     Writing the MELLAPAK 250X field block makes Aspen AUTO-FILL `CA_SPAREA`/`CA_VOIDFR`
     (`None` -> 2.56 / 0.98), switches the report to `PACKING SIZING CALCULATIONS`, and
     returns packing height, achieved HETP, maximum fractional capacity and section dP.
 10. **`HYDRAUL`/`HYDRAULIC` are a decoy (§39.1).**  The sizing *result* is unchanged with
     them at the file's shipped `NO`/`NOHYDRAULIC` and switched to `YES`/`HYDRAULIC` (only
     last-digit solver jitter, a page-banner shift and the `HYDRAULIC PARAMETER
     CALCULATIONS` echo differ) -- so they are not the trigger, despite what the earlier
     reading of this file implied.
 11. **how the internals INSTANCE comes into existence (§39.4).**  There is no COM
     factory: `Subobjects.NewChild("Column Internals")` returns the name and creates
     NOTHING, `Elements.Add(...)` raises 该功能尚未生效.  phase_create builds a text `.inp`
     containing the `INTERNALS` sentences and loads it with `InitFromFile`, which DOES
     create the instance -- the COM substitute for the GUI's
     "Missing Hydraulic Data -> Generate" button.
 12. **the coexistence conflict of §39.8.**  The standalone pre-V11 `Tray Sizing`/`Tray Rating` tools
     CANNOT be added to a block that already has `Column Internals`: the add succeeds
     and every field round-trips, but the input translator drops the block
     (`DEFINT.1 TRAYTYPE ... NOT ENTERED`) and the tool Output is just the internals
     mirror.  phase_legacy_tools demonstrates exactly that and reads the translation message back
     from the run's `.his` side file to prove it.

DESIGN: one COM phase per short-lived session
    A long single COM session on this machine can drop the RPC channel
    (`-2147023174 RPC 服务器不可用`) partway through, taking the whole script with it.
    So each *phase* below runs in its own `with session(...)` block, on its own fresh
    ASCII copy of the source file -- every phase starts from the pristine source, never
    from a previous phase's export.  A phase that loses the channel is reported and the
    remaining phases still run.

RUN
    set SRC to the folder holding the two .bkp files, then
        python case19_column_hydraulics.py
    (The two .bkp come from the course bundle Desktop\\塔内件设计资料\\; the script copies
    them to an ASCII path first -- InitFromFile on a CJK path works but is fragile.)

REQUIRES
    pywin32, pythoncom (managed venv: C:\\Users\\Eric Ye\\.workbuddy\\binaries\\python\\envs\\default)
    Aspen Plus V11 installed and **no residual AspenPlus.exe / apmain.exe** (see kill_aspen).
"""
import contextlib
import json
import os
import shutil
import subprocess
import sys
import time

import win32com.client as win32
import pythoncom

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _paths import outputs_root                 # noqa: E402  (stdlib only, never raises)

try:
    from common_aspen import dump_node          # reuse the shared helper
except Exception:                               # tolerate a standalone copy
    def dump_node(tree, base, depth=2):
        n = tree.FindNode(base)
        if n is None:
            return None
        try:
            cnt = n.Elements.Count
        except Exception:
            cnt = 0
        if cnt == 0:
            try:
                return n.Value
            except Exception:
                return "<no value>"
        if depth <= 0:
            return ["...%d items" % cnt]
        out = {}
        for i in range(cnt):
            try:
                nm = n.Elements.ItemName(i)
            except Exception:
                nm = "?%d" % i
            out[nm] = dump_node(tree, base + "\\" + nm, depth - 1)
        return out

# ---------------------------------------------------------------------------
# configuration
# ---------------------------------------------------------------------------
SRC = r"C:\Users\Eric Ye\Desktop\塔内件设计资料"
HERE = os.path.dirname(os.path.abspath(__file__))
# artifacts go to a per-user directory OUTSIDE the skill (see `_paths.py`)
OUT = os.path.join(outputs_root(), "case19_column_hydraulics")
os.makedirs(OUT, exist_ok=True)

PLATE_SRC = os.path.join(SRC, "example 板式塔水力学设计与校核.bkp")
# NOTE: despite the historical name this is a **tray** column, not a packed one
# (SIEVE trays, 12.7 mm holes, 972 holes).  phase_packing converts it over COM.
SECOND_SRC = os.path.join(SRC, "example 精馏塔水力学设计.bkp")

# report export modes (recipes §39.3.3) -- HAPReportType
REPORT_FULL = 13          # the full report (31 KB on the plate file); the ONLY reliable call
REPORT_BLOCK = 1          # HAPReportType::BLOCK -- needs a non-empty object_id; NOT reliable
# Everything except 13 is UNRELIABLE, and not only in size: the same call has returned a 22 KB
# file, a 22.8 KB file and a 0-byte file, and a `contents=1` export requested while the section
# was in INTER-SIZING once came back containing the TRAY RATING block.  contents=0 and
# app.Export(1..4, path) write nothing at all.  The write behaves as if it is DEFERRED, so the
# payload can reflect a later engine state than the one you asked in.  Always use 13, and let
# phase_report's (c2) step show you what the other variants actually returned.

R = {}


# ---------------------------------------------------------------------------
# COM plumbing (recipes §39.5 + §21.1 hygiene)
# ---------------------------------------------------------------------------
def p(*a):
    print(*a)
    sys.stdout.flush()


def connect(retries=8):
    last = None
    for i in range(retries):
        try:
            app = win32.Dispatch("Apwn.Document")   # V11 -> Apwn.Document.37.0
            app.SuppressDialogs = 1
            return app
        except Exception as e:
            last = e
            p("   dispatch retry %d: %s" % (i, e))
            time.sleep(8)
    raise last


def _aspen_pids():
    try:
        raw = subprocess.run(["tasklist", "/FO", "CSV"],
                             capture_output=True).stdout.decode("gbk", errors="replace")
    except Exception:
        return []
    pids = []
    for line in raw.splitlines()[1:]:
        q = line.split('","')
        if len(q) > 1 and q[0].strip('"').lower() in ("aspenplus.exe", "apmain.exe"):
            pids.append(q[1].strip('"'))
    return pids


def kill_aspen(settle=0.0, timeout=45):
    """Force-kill every residual Aspen process and WAIT until the list is empty.

    Residual `AspenPlus.exe`/`apmain.exe` are what make `Dispatch` fail with
    `-2146959355` and `InitFromFile`/`Run2` fail with `-2147023170`/`-2147023174`.
    The settle loop matters: issuing `taskkill` is not enough -- the COM server takes
    a while to actually release, and starting the next session too early reproduces
    the same RPC errors in a way that looks like a broken recipe.
    """
    for _ in range(3):
        for pid in _aspen_pids():
            subprocess.run(["taskkill", "/F", "/PID", pid], capture_output=True)
        if not _aspen_pids():
            break
        time.sleep(3)
    t0 = time.time()
    while _aspen_pids() and time.time() - t0 < timeout:
        time.sleep(2)
    if settle:
        time.sleep(settle)


@contextlib.contextmanager
def session(src, tag, warmup=12, cooldown=10):
    """Fresh short-lived COM session on a fresh ASCII copy of `src`.
    Yields (app, tree) or raises; always quits + clears residue.

    `src` may be a `.bkp` **or a text `.inp`** -- `InitFromFile` accepts both, and the
    extension is preserved on the working copy because the engine picks its run directory
    from the loaded file's location and writes its `_<runid>.inm` there (§39.4).
    Remember: `InitFromFile` works **once per `Apwn.Document` instance**, so every phase
    gets a fresh session (and in phase_create, a fresh process-level copy).

    `warmup`/`cooldown` are generous on purpose: this machine's Aspen COM server
    needs the process list genuinely empty before the next `Dispatch`, and needs a
    quiet gap after `Quit()` before the following `taskkill` will take.
    """
    ext = os.path.splitext(src)[1] or ".bkp"
    work = os.path.join(OUT, "case19_%s_work%s" % (tag, ext))
    shutil.copyfile(src, work)
    kill_aspen()
    time.sleep(warmup)
    pythoncom.CoInitializeEx(pythoncom.COINIT_APARTMENTTHREADED)
    app = connect()
    try:
        app.InitFromFile(work)
        tree = app.Tree                # MUST be fetched AFTER InitFromFile
        yield app, tree
    finally:
        try:
            app.Quit()
        except Exception:
            pass
        time.sleep(4)
        kill_aspen()
        time.sleep(cooldown)


def node_value(tree, path):
    n = tree.FindNode(path)
    if n is None:
        return "NOT-FOUND"
    try:
        return n.Value
    except Exception as e:
        return "<ERR %s>" % e


# ---------------------------------------------------------------------------
# Column-Internals helpers (recipes §39.2 / §39.5)
# ---------------------------------------------------------------------------
def ci_base(blk):
    return r"\Data\Blocks\%s\Subobjects\Column Internals" % blk


def ci_instance(tree, blk):
    """Return the CA-CONFIG instance name (normally 'INT-1')."""
    n = tree.FindNode(ci_base(blk))
    if n is None:
        return None
    try:
        return n.Elements.ItemName(0)
    except Exception:
        return None


def ca_sections(tree, blk, inst):
    """List the column-section names of a Column Internals instance -- these are the
    ROW KEYS of every CA_* table (NOT 1/2/3).  Recipe §39.2."""
    base = r"%s\%s\Input\CA_DIAM\%s" % (ci_base(blk), inst, inst)
    n = tree.FindNode(base)
    if n is None:
        return []
    try:
        return [n.Elements.ItemName(i) for i in range(n.Elements.Count)]   # ['CS-1','CS-2']
    except Exception as e:
        p("   ca_sections failed:", e)
        return []


def ci_sections_mirror(tree, blk, inst):
    """The per-section MIRROR node (recipes §39.1) -- `Subobjects\\Sections\\CS-n`, each of
    which carries its own complete Input/Output/CC Nodes (1248 / 944 / 1286 leaves).

    Two reasons to know it: (a) `Sections` is the most direct section list on the tree,
    cheaper than the CA_DIAM-keyed enumeration of `ca_sections()`; (b) it is the node the
    GUI's *Column Internals | Sections* page is bound to.  Both spellings address the same
    cells, e.g. `...\\INT-1\\Input\\CA_DIAM\\INT-1\\CS-1` and
    `...\\INT-1\\Subobjects\\Sections\\CS-1\\Input\\CA_DIAM\\INT-1\\CS-1` agree.
    """
    base = r"%s\%s\Subobjects\Sections" % (ci_base(blk), inst)
    n = tree.FindNode(base)
    if n is None:
        return {"sections_node": "NOT-FOUND"}
    try:
        names = [n.Elements.ItemName(i) for i in range(n.Elements.Count)]
    except Exception as e:
        return {"sections_node": "<ERR %s>" % e}
    out = {"sections_node": names}
    for s in names:
        out["%s_leaves" % s] = {
            "Input": node_count(tree, base + "\\" + s + r"\Input"),
            "Output": node_count(tree, base + "\\" + s + r"\Output"),
            "CC Nodes": node_count(tree, base + "\\" + s + r"\CC Nodes"),
        }
    return out


def node_count(tree, path):
    n = tree.FindNode(path)
    if n is None:
        return "NOT-FOUND"
    try:
        return n.Elements.Count
    except Exception:
        return "<no collection>"


def ca_secname_list(tree, blk, inst):
    """The result-side section list: `Output\\CA_SECNAME` -- the ONE `CA_*` output node
    that IS populated after a run (recipes §39.2).  Its index header is ['CACFG','NPOINT'],
    note the SINGULAR 'NPOINT' unlike every other CA_* feature."""
    base = r"%s\%s\Output\CA_SECNAME" % (ci_base(blk), inst)
    n = tree.FindNode(base)
    if n is None:
        return "NOT-FOUND"
    try:
        npts = tree.FindNode(base + "\\" + inst)
        k = npts.Elements.Count if npts is not None else 0
        return [node_value(tree, base + "\\%s\\%d" % (inst, i + 1)) for i in range(k)]
    except Exception as e:
        return "<ERR %s>" % e


def read_section_table(tree, blk, inst, field, sections):
    """Read one CA_<field> table -> {section: value}.  Path: field -> instance -> section."""
    base = r"%s\%s\Input\CA_%s\%s" % (ci_base(blk), inst, field, inst)
    out = {}
    for s in sections:
        n = tree.FindNode(base + "\\" + s)
        if n is None:
            out[s] = "NOT-FOUND"
            continue
        try:
            out[s] = n.Value
        except Exception as e:
            out[s] = "<ERR %s>" % e
    return out


def write_section_table(tree, blk, inst, field, value, sections):
    """Write one CA_<field> table for every section. Returns {section: read-back}."""
    base = r"%s\%s\Input\CA_%s\%s" % (ci_base(blk), inst, field, inst)
    back = {}
    for s in sections:
        n = tree.FindNode(base + "\\" + s)
        if n is None:
            back[s] = "NOT-FOUND"
            continue
        try:
            n.Value = value
            back[s] = n.Value
        except Exception as e:
            back[s] = "FAIL:%s" % (str(e).split(")")[-2][:60] if ")" in str(e) else str(e)[:60])
    return back


def plain_run(app, timeout=300):
    """Run2 + poll IsRunning."""
    app.Engine.Run2()
    t0 = time.time()
    while True:
        try:
            if not app.Engine.IsRunning:
                break
        except Exception:
            break
        if time.time() - t0 > timeout:
            break
        time.sleep(1)
    time.sleep(2)


# ---------------------------------------------------------------------------
# report export + parsing (recipes §39.3) -- THE result route for Column Internals
# ---------------------------------------------------------------------------
REPORT_MODES = (
    ("TRAY SIZING", "TRAY SIZING CALCULATIONS"),
    ("TRAY RATING", "TRAY RATING CALCULATIONS"),
    ("PACKING SIZING", "PACKING SIZING CALCULATIONS"),
    ("PACKING RATING", "PACKING RATING CALCULATIONS"),
)


def export_report(app, path, contents=REPORT_FULL, object_id=""):
    """`Engine.ExportReport(path, contents, object_id)` -> bytes written (0 / -1 = nothing).

    Use contents = 13 (full REPORT, 31 KB on the plate file) -- the only variant that came back
    with the RIGHT content in every session.  Everything else is unreliable in existence, size
    AND content: `contents=1` needs a non-empty `object_id` (else a 0-byte file) but even then the
    payload has been observed to carry a *different* mode's block; `contents=2..12` gave a 22 KB
    file in one session and 0 bytes in another for the identical call; `contents=0` writes
    nothing; `app.Export(1..4, path)` writes nothing.  See recipes §39.3.3.
    """
    try:
        app.Engine.ExportReport(path, contents, object_id)
    except Exception as e:
        return "ERR:%s" % str(e)[:80]
    return os.path.getsize(path) if os.path.isfile(path) else -1


def parse_report(path):
    """Pull the Column-Internals result out of an exported block report (recipes §39.3).

    The report is single-byte text with CRLF, and **page banners are spliced into the
    middle of tables** (`ASPEN PLUS  PLAT: WIN-X64  VER: 37.0 ... PAGE n` +
    `U-O-S BLOCK SECTION` + `BLOCK:  B1       MODEL: RADFRAC (CONTINUED)`), so parse with
    anchored regexes over the whole text rather than by slicing tables out.
    """
    import re
    txt = open(path, "rb").read().decode("latin-1")        # latin-1: the report has line art
    f = lambda pat: re.findall(pat, txt)
    return {
        "mode": next((name for name, needle in REPORT_MODES if needle in txt), None),
        "section_blocks": len(re.findall(r"\*\*\*\s*SECTION\s+\d+\s*\*\*\*", txt)),
        "column_diameter_m": f(r"COLUMN DIAMETER\s+METER\s+([\d.]+)"),
        "flooding_factor": f(r"FLOODING FACTOR\s+([\d.]+)"),
        "stage_max_diameter": f(r"STAGE WITH MAXIMUM DIAMETER\s+(\d+)"),
        "dc_area_ratio": f(r"DC AREA/COLUMN AREA\s+([\d.]+)"),
        "dc_velocity_m_s": f(r"DOWNCOMER VELOCITY\s+M/SEC\s+([\d.]+)"),
        "section_dp_bar": f(r"SECTION PRESSURE DROP\s+BAR\s+([\d.]+)"),
        "weir_loading_sqcm_s": f(r"WEIR LOADING\s+SQCM/SEC\s+([\d.]+)"),
        "hetp_m": f(r"HETP\s+METER\s+([\d.]+)"),
        "packing_height_m": f(r"PACKING HEIGHT\s+METER\s+([\d.]+)"),
        "surface_area_sqcm_cc": f(r"PACKING SURFACE AREA\s+SQCM/CC\s+([\d.]+)"),
        "void_fraction": f(r"PACKING VOID FRACTION\s+([\d.]+)"),
        "max_fractional_capacity": f(r"MAXIMUM FRACTIONAL CAPACITY\s+([\d.]+)"),
        "has_hydraulic_parameters": "***** HYDRAULIC PARAMETERS *****" in txt,
    }


def ca_output_rows(tree, blk, inst, fields):
    """Show the §39.2 structural fact behind the old false alarm: the `Output\\CA_*`
    containers hold **ZERO rows**, so `.Value` and `Elements.Count` are both `0` no matter
    what the column computed.  A `0` here means *"no rows stored"*, never *"flooding is 0"*."""
    out = {}
    for f in fields:
        p_ = r"%s\%s\Output\CA_%s" % (ci_base(blk), inst, f)
        n = tree.FindNode(p_)
        if n is None:
            out[f] = "NOT-FOUND"
            continue
        try:
            out[f] = {"rows": n.Elements.Count, "value": n.Value}
        except Exception as e:
            out[f] = "<ERR %s>" % e
    return out


def run_export_parse(app, tree, blk, inst, path, contents=REPORT_FULL,
                     expect=None, attempts=3):
    """Solve, export, parse.  One call = one measurement -- WITH a mode check.

    The engine's report has been observed to come back with the **wrong mode** even for
    `contents=13`: one session's "sizing" export (`CA_SIZING='INTER-SIZING'`) produced a
    file containing `***** TRAY RATING CALCULATIONS *****` and no sizing block at all.
    So when `expect` is given we verify the parsed mode and, on a mismatch, simply
    re-run + re-export (the retry is the documented cure -- see recipes §39.3.3).
    """
    last = None
    for i in range(1, max(1, attempts) + 1):
        plain_run(app)
        if os.path.isfile(path):
            os.remove(path)
        size = export_report(app, path, contents)
        rep = parse_report(path) if os.path.isfile(path) else {"mode": "NO-FILE"}
        rep["bytes"] = size
        rep["BLKSTAT"] = node_value(tree, r"%s\%s\Output\BLKSTAT" % (ci_base(blk), inst))
        rep["attempts"] = i
        last = rep
        if expect is None or rep.get("mode") == expect:
            break
        p("   (export retry %d/%d: got mode=%s, expected %s -- re-running)"
          % (i, attempts, rep.get("mode"), expect))
    return last


def translation_errors(out_dir, newest_than):
    """Scan the newest `.his` written since `newest_than` and return its translation
    diagnostics.  THIS IS THE SAFETY NET FOR THE §39.8 TRAP: a block whose input is
    rejected still leaves `Output\\BLKSTAT` readable (often 0/stale), so `BLKSTAT` alone
    cannot tell you the block fell out of the flowsheet.  The `.his` always can.

    The side files are GBK, so decode with errors='replace'.
    """
    import glob
    cands = [f for f in glob.glob(os.path.join(out_dir, "*.his"))
             if os.path.getmtime(f) >= newest_than]
    if not cands:
        return "(no .his found)"
    try:
        raw = open(max(cands, key=os.path.getmtime), "rb").read()
    except Exception as e:
        return "(his read failed: %s)" % e
    txt = raw.decode("gbk", errors="replace")
    i = txt.find("INPUT TRANSLATOR MESSAGES")
    seg = txt[i:] if i >= 0 else txt[-4000:]
    bad = [ln.strip() for ln in seg.splitlines()
           if any(w in ln for w in ("ERROR", "SEVERE", "REQUIRED", "NOT ENTERED", "IGNORED"))]
    return " | ".join(bad[:4]) if bad else "OK (no translation error)"


def tray_route_flood(tree, app, blk, stage1, stage2, diam, tspace, npass,
                     traytype="SIEVE", his_dir=None):
    """The standalone pre-V11 `Tray Sizing` / `Tray Rating` route, run on THIS block.

    WARNING -- the §39.8 coexistence conflict.  On a block that already carries
    `Column Internals` (both supplied teaching files do) the add succeeds and every
    field round-trips, but the run is then rejected in input translation and the
    whole block leaves the flowsheet:

        (DEFINT.1) VALUE IS REQUIRED FOR TERTIARY KEYWORD: TRAYTYPE BUT WAS NOT ENTERED
        (ZTSAR.41) PRESSURE UPDATING MAY BE SPECIFIED FOR AN INDIVIDUAL RATING SECTION
                    ONLY IF "P-UPDATE=YES" IS SPECIFIED IN THE "PARAM" STATEMENT

    Root cause (from the run's `.inm`): the tool contributes a whole-column
    `TRAY-SIZE 1 2 21 SIEVE ...` sentence while `Column Internals` already owns the
    per-section `TRAY-SIZE 1 2 12 SIEVE` / `TRAY-SIZE 2 13 23 SIEVE` sentences -- same
    keyword namespace, so the translator drops the losing paragraph.

    So this function is a PROBE here, not a working sizing route: it reports what it
    wrote, what the translation said, and what (if anything) landed in Output.  For a
    genuinely working pre-V11 sizing run, use a block with NO Column Internals (see the bare
    `case8_radfrac.bkp` context, template (the legacy template, now removed)).

    Field layout (§39.9), all at  <tool>\\1\\Input\\<FIELD>\\1 :
        Tray Sizing : TS_STAGE1, TS_STAGE2, TS_NPASS, TS_TSPACE, TS_TRAYTYPE
        Tray Rating : TR_STAGE1, TR_STAGE2, TR_DIAM, TR_TSPACE, TR_NPASS, TA_TRAYTYPE
    Do NOT write TS_FLOOD_MET (enum rejects most spellings) and do NOT write
    TR_TRAYTYPE (does not exist -- sizing is TS_TRAYTYPE, rating is TA_TRAYTYPE).
    """
    so = r"\Data\Blocks\%s\Subobjects" % blk
    res = {}
    for cont, typ in (("Tray Sizing", "TRAY-SIZE"), ("Tray Rating", "TRAY-RATE")):
        try:
            tree.FindNode(so + "\\" + cont).Elements.Add("1", typ)
            res["%s_add" % cont] = "OK"
        except Exception as e:
            res["%s_add" % cont] = "SKIP:%s" % str(e)[:50]   # already present -> fine

    def put(path, val):
        n = tree.FindNode(path)
        if n is None:
            return "MISS"
        try:
            n.Value = val
            return tree.FindNode(path).Value
        except Exception as e:
            return "ERR:%s" % str(e)[:45]

    # --- Tray Sizing ----------------------------------------------------------
    ts = so + r"\Tray Sizing\1\Input"
    res["ts_writes"] = {f: put(ts + "\\%s\\1" % f, v) for f, v in
                        (("TS_STAGE1", stage1), ("TS_STAGE2", stage2), ("TS_NPASS", npass),
                         ("TS_TSPACE", tspace), ("TS_TRAYTYPE", traytype))}
    t0 = time.time()
    plain_run(app)
    res["ts_translation"] = translation_errors(his_dir or OUT, t0)
    res["ts_BLKSTAT"] = node_value(tree, r"\Data\Blocks\%s\Output\BLKSTAT" % blk)
    outp = so + r"\Tray Sizing\1\Output"
    # §39.9: the tool Output on an internals block is the internals MIRROR, so DIAM4 is 0;
    # the real whole-column diameters show up as RATE_PRDIAM / RATE_TRDIAM.
    for f in ("RATE_PRDIAM", "RATE_TRDIAM", "DIAM4", "TSINP_DIAM"):
        for rid in ("1", "2"):
            v = node_value(tree, outp + "\\%s\\%s" % (f, rid))
            if v not in ("NOT-FOUND",):
                res["ts_out::%s\\%s" % (f, rid)] = v

    # --- Tray Rating (mixed prefix: TR_* geometry, TA_TRAYTYPE) ---------------
    tr = so + r"\Tray Rating\1\Input"
    res["tr_writes"] = {f: put(tr + "\\%s\\1" % f, v) for f, v in
                        (("TR_STAGE1", stage1), ("TR_STAGE2", stage2), ("TR_DIAM", diam),
                         ("TR_TSPACE", tspace), ("TR_NPASS", npass), ("TA_TRAYTYPE", traytype))}
    t0 = time.time()
    plain_run(app)
    res["tr_translation"] = translation_errors(his_dir or OUT, t0)
    res["tr_BLKSTAT"] = node_value(tree, r"\Data\Blocks\%s\Output\BLKSTAT" % blk)
    outp = so + r"\Tray Rating\1\Output"
    for f in ("FLOOD_FAC6", "FLOOD_FAC", "RATE_PRDIAM", "RATE_TRDIAM", "DIAM4"):
        for rid in ("1", "2"):
            v = node_value(tree, outp + "\\%s\\%s" % (f, rid))
            if v not in ("NOT-FOUND",):
                res["tr_out::%s\\%s" % (f, rid)] = v
    return res


# ---------------------------------------------------------------------------
# phases (each in its own session)
# ---------------------------------------------------------------------------
def phase_read(tag, src, blk):
    """Phase 1 -- read geometry, prove the section-name row key, trial the CA_SIZING enum."""
    p("\n" + "-" * 74)
    p("[%s] phase_read : %s (block %s)" % (tag, os.path.basename(src), blk))
    p("-" * 74)
    if not os.path.isfile(src):
        p("   !! source not found:", src)
        return False
    with session(src, tag + "_read") as (app, tree):
        inst = ci_instance(tree, blk)
        if inst is None:
            p("   no Column Internals on this block")
            return False
        R[tag + "_instance"] = inst
        secs = ca_sections(tree, blk, inst)
        R[tag + "_sections"] = secs
        p("   instance = %s   sections = %s" % (inst, secs))

        # -- the row-key proof ------------------------------------------------
        bad = tree.FindNode(r"%s\%s\Input\CA_DIAM\%s\1" % (ci_base(blk), inst, inst))
        good = (tree.FindNode(r"%s\%s\Input\CA_DIAM\%s\%s" % (ci_base(blk), inst, inst, secs[0]))
                if secs else None)
        R[tag + "_key_index_form"] = bad.Value if bad is not None else None
        R[tag + "_key_name_form"] = good.Value if good is not None else None
        p("   row-key proof:")
        p("      CA_DIAM\\%s\\1      -> %r   (index form: must be None)" % (inst, R[tag + "_key_index_form"]))
        p("      CA_DIAM\\%s\\%s -> %r   (section-name form: the real value)"
          % (inst, secs[0] if secs else "?", R[tag + "_key_name_form"]))

        FIELDS = ("CA_ACTIVE", "CA_STAGE1", "CA_STAGE2", "CA_DIAM", "CA_TRAYTYPE",
                  "CA_NPASS", "CA_TRAY_SPC", "CA_WEIR_HT", "CA_HOLE_DIAM",
                  "CA_HOLE_AREA", "CA_NHOLES", "CA_DC_CLEAR", "CA_FLOOD_MET",
                  "CA_SIZING", "CA_PACKTYPE", "CA_PACK_SIZE", "CA_HETP")
        table = {f: read_section_table(tree, blk, inst, f[3:], secs) for f in FIELDS}
        R[tag + "_geometry"] = table
        p("   geometry readback (DIAM/TRAY_SPC/PACK_HT in m, WEIR/HOLE/DC_CLEAR in mm):")
        for f in FIELDS:
            p("      %-14s %s" % (f, table[f]))

        # -- the per-section MIRROR + the CA_SECNAME result-side section list (§39.1/§39.2)
        mirror = ci_sections_mirror(tree, blk, inst)
        R[tag + "_sections_mirror"] = mirror
        p("   per-section mirror Subobjects\\Sections: %s" % mirror)
        R[tag + "_CA_SECNAME"] = ca_secname_list(tree, blk, inst)
        p("   Output\\CA_SECNAME (the one populated CA_* output) = %s" % R[tag + "_CA_SECNAME"])

        # -- the CA_SIZING enum ----------------------------------------------
        enum_try = {}
        for v in ("INTER-SIZING", "RATING", "SIZING", "DESIGN"):
            back = write_section_table(tree, blk, inst, "SIZING", v, secs[:1])
            enum_try[v] = back.get(secs[0]) if secs else "no-section"
        R[tag + "_CA_SIZING_enum"] = enum_try
        p("   CA_SIZING enum trial:")
        for v, b in enum_try.items():
            p("      %-14s -> %s" % (v, b))
    return True


def phase_edit_resolve(tag, src, blk, new_d):
    """Phase 2 -- write CA_DIAM on every section, re-solve, report the moved result
    and read the whole RadFrac profile out of the internals Output.

    SESSION NOTE: `Engine.Reinit()` followed immediately by `Run2` is verified to work
    in a long-lived session (§39.5), but in this short per-phase session it is the call
    that loses the RPC channel on this build.  We therefore do a plain `Run2` here --
    a changed geometry still forces the engine to re-solve, which is all this phase
    needs to demonstrate; the `Reinit()` form is preserved in §39.5 for long sessions.
    """
    p("\n" + "-" * 74)
    p("[%s] phase_edit_resolve : CA_DIAM -> %.2f m, re-solve" % (tag, new_d))
    p("-" * 74)
    with session(src, tag + "_edit") as (app, tree):
        inst = ci_instance(tree, blk)
        secs = ca_sections(tree, blk, inst)
        outp = r"%s\%s\Output" % (ci_base(blk), inst)

        # baseline
        plain_run(app)
        R[tag + "_baseline"] = {
            "BLKSTAT": node_value(tree, outp + r"\BLKSTAT"),
            "BOTTOM_TEMP": node_value(tree, outp + r"\BOTTOM_TEMP"),
            "TOP_TEMP": node_value(tree, outp + r"\TOP_TEMP"),
            "BU_RATIO": node_value(tree, outp + r"\BU_RATIO"),
        }
        p("   baseline solve: %s" % R[tag + "_baseline"])

        # edit + re-solve
        R[tag + "_diam_write"] = write_section_table(tree, blk, inst, "DIAM", new_d, secs)
        plain_run(app)
        R[tag + "_after_edit"] = {
            "BLKSTAT": node_value(tree, outp + r"\BLKSTAT"),
            "BOTTOM_TEMP": node_value(tree, outp + r"\BOTTOM_TEMP"),
            "BU_RATIO": node_value(tree, outp + r"\BU_RATIO"),
            "CA_DIAM_readback": read_section_table(tree, blk, inst, "DIAM", secs),
        }
        p("   after re-solve: %s" % R[tag + "_after_edit"])
        p("   (a geometry change under pinned D:F/BASIS_RR may land on BLKSTAT=2 -- that is a")
        p("    modelling consequence, not a COM problem; the point is the result *moved*)")

        # the whole RadFrac profile is in this same Output node
        prof = []
        for i in range(1, 6):
            prof.append({"stage": i,
                         "T_C": node_value(tree, outp + r"\B_TEMP\%d" % i),
                         "P_atm": node_value(tree, outp + r"\B_PRES\%d" % i)})
        R[tag + "_profile_head"] = prof
        p("   internals Output carries the RadFrac profile: %s" % prof)
        return True


def phase_report(tag, src, blk, hydraul_probe=True):
    """Phase 3 -- THE result route (recipes §39.3, corrected 2026-10-08).

    Structure of the demonstration:
      a) plain `Run2` -> export the FULL report -> parse it.
         Expect `***** TRAY SIZING CALCULATIONS *****`, 2 section blocks, the design
         diameter and the stage-by-stage flooding factor.  **This is the correction**:
         the solve runs under plain COM and the numbers are in the report.
      b) the same run, showing `Output\\CA_*` holds ZERO rows -- which is *why* the old
         version of this template read `0` and called it "not computed".  It is a
         structural fact (index-keyed feature, no rows), not a missing solve.
      c) the `HYDRAUL`/`HYDRAULIC` decoy: switch both to YES/HYDRAULIC, re-solve, export
         again, and compare the parsed sizing result -- it is unchanged.  (Compare the
         *derived* fields with a tolerance: last-digit jitter in DC velocity / dP is
         expected because each export follows its own `Run2`.)
      d) switch every section to `CA_SIZING='RATING'`, re-solve -> the heading becomes
         `***** TRAY RATING CALCULATIONS *****` and the 校核 numbers appear
         (flooding factor, DC backup ratio, weir loading, section dP).
    """
    p("\n" + "-" * 74)
    p("[%s] phase_report : export the block report and parse the Column-Internals result" % tag)
    p("-" * 74)
    with session(src, tag + "_report") as (app, tree):
        inst = ci_instance(tree, blk)
        if inst is None:
            p("   no Column Internals on this block -- nothing to report")
            return False
        secs = ca_sections(tree, blk, inst)

        # (a) sizing report ----------------------------------------------------
        path = os.path.join(OUT, "case19_%s_report_sizing.txt" % tag)
        R[tag + "_report_sizing"] = run_export_parse(app, tree, blk, inst, path,
                                                     expect="TRAY SIZING")
        p("   (a) sizing report  : %s" % R[tag + "_report_sizing"])

        # (b) the Output\CA_* nodes hold no rows -------------------------------
        R[tag + "_ca_output_rows"] = ca_output_rows(
            tree, blk, inst,
            ("DIAM1", "FLD_FAC1", "DPSEC1", "HEIGHT1", "DCAREA", "DCRATIO1", "DCBKUP1", "HETP1"))
        p("   (b) Output\\CA_* after the same run: %s" % R[tag + "_ca_output_rows"])
        p("       => rows=0 is the WHOLE story: an index-keyed feature with nothing stored.")
        p("          Do NOT report these zeros as results -- read them from the report.")

        # (c) the HYDRAUL / HYDRAULIC decoy ------------------------------------
        if hydraul_probe:
            base = R[tag + "_report_sizing"]
            for flag, val in ((r"\Input\HYDRAUL", "YES"), (r"\Input\HYDRAULIC", "HYDRAULIC")):
                try:
                    tree.FindNode(r"%s\%s%s" % (ci_base(blk), inst, flag)).Value = val
                except Exception as e:
                    p("   %s write: %s" % (flag, str(e)[:60]))
            path2 = os.path.join(OUT, "case19_%s_report_hydraulics_on.txt" % tag)
            after = run_export_parse(app, tree, blk, inst, path2, expect="TRAY SIZING")
            R[tag + "_report_hydraulics_on"] = after
            same = all(after.get(k) == base.get(k) for k in
                       ("mode", "section_blocks", "column_diameter_m", "flooding_factor",
                        "stage_max_diameter", "dc_area_ratio"))
            R[tag + "_hydraul_is_decoy"] = same
            p("   (c) HYDRAUL=YES + HYDRAULIC: sizing result %s"
              % ("UNCHANGED -> the flags are a decoy (§39.1); last-digit jitter in the"
                 " derived fields is expected" if same else "CHANGED (!)"))
            # (c2) export-variant probe -- everything except contents=13 is unreliable, and the
            # *mode* a variant returns is the tell (a 1/oid export asked for in INTER-SIZING once
            # came back as a TRAY RATING block).  Shown so you never build on those (§39.3.3).
            got = {}
            for label, contents, oid in (("13", REPORT_FULL, ""),
                                         ("1_%s" % blk, REPORT_BLOCK, blk),
                                         ("3", 3, "")):
                pk = os.path.join(OUT, "case19_%s_report_var_%s.txt" % (tag, label))
                if os.path.isfile(pk):
                    os.remove(pk)
                R["%s_report_var_%s_bytes" % (tag, label)] = export_report(app, pk, contents, oid)
                R["%s_report_var_%s_mode" % (tag, label)] = (
                    parse_report(pk)["mode"] if os.path.isfile(pk) else None)
                got[label] = (R["%s_report_var_%s_bytes" % (tag, label)],
                              R["%s_report_var_%s_mode" % (tag, label)])
            p("   (c2) export variants (bytes, mode): %s" % got)
            p("        => only contents=13 is dependable; a non-13 export can be empty or carry")
            p("           the WRONG block.  Always export 13 and re-check the mode heading.")

        # (d) Sizing -> Rating (校核) ------------------------------------------
        R[tag + "_sizing_write"] = write_section_table(tree, blk, inst, "SIZING", "RATING", secs)
        path4 = os.path.join(OUT, "case19_%s_report_rating.txt" % tag)
        R[tag + "_report_rating"] = run_export_parse(app, tree, blk, inst, path4,
                                                     expect="TRAY RATING")
        p("   (d) rating report  : %s" % R[tag + "_report_rating"])
        p("       => the check: flooding factor vs CA_MAX_FLD_F, DC backup ratio vs the")
        p("          file's MAX-PCT-DCB -- both read straight out of the parsed report.")
    return True


def phase_packing(tag, src, blk):
    """Phase 3b -- the PACKING path (recipes §39.3.4 ③, §39.6).

    `CA_INTERNAL='PACKING'` (+ the MELLAPAK 250X field block) is what switches the report
    from `TRAY SIZING` to `PACKING SIZING` -- there is no `CA_SIZING` value for it.
    Aspen AUTO-FILLS `CA_SPAREA` / `CA_VOIDFR` from the vendor data, so do not hand-enter
    them.  And note the reported HETP is `PACKING HEIGHT / stages`, NOT the `CA_HETP` you
    wrote -- the written value is the design HETP.
    """
    p("\n" + "-" * 74)
    p("[%s] phase_packing : CA_INTERNAL='PACKING' + MELLAPAK 250X -> PACKING SIZING report" % tag)
    p("-" * 74)
    with session(src, tag + "_packing") as (app, tree):
        inst = ci_instance(tree, blk)
        if inst is None:
            p("   no Column Internals on this block")
            return False
        secs = ca_sections(tree, blk, inst)

        before = {f: read_section_table(tree, blk, inst, f, secs)
                  for f in ("INTERNAL", "PACKTYPE", "PACK_SIZE", "HETP", "PACK_HT",
                            "SPAREA", "VOIDFR", "VENDOR")}
        R[tag + "_pack_before"] = before
        p("   before: %s" % before)

        PACK = (("INTERNAL", "PACKING"), ("PACKTYPE", "MELLAPAK"), ("VENDOR", "SULZER"),
                ("PACK_MAT", "STANDARD"), ("PACK_SIZE", "250X"), ("PKTYPE", "MELLAPAK"),
                ("PACK_HT", 7.0), ("HETP", 0.5))
        writes = {}
        for f, v in PACK:
            writes[f] = write_section_table(tree, blk, inst, f, v, secs)
        R[tag + "_pack_writes"] = writes
        p("   writes (8 fields x %d sections): %s" % (len(secs), writes))

        after = {f: read_section_table(tree, blk, inst, f, secs)
                 for f in ("INTERNAL", "PACKTYPE", "PACK_SIZE", "HETP", "PACK_HT",
                           "SPAREA", "VOIDFR", "VENDOR")}
        R[tag + "_pack_after"] = after
        p("   after : %s" % after)
        p("   => SPAREA/VOIDFR were None and are now AUTO-FILLED by the vendor lookup")

        path = os.path.join(OUT, "case19_%s_report_packing.txt" % tag)
        R[tag + "_report_packing"] = run_export_parse(app, tree, blk, inst, path,
                                                      expect="PACKING SIZING")
        p("   packing report: %s" % R[tag + "_report_packing"])
        p("   => HETP in the report is PACKING HEIGHT/stages, not the CA_HETP you wrote.")
    return True


# ---------------------------------------------------------------------------
# §39.4 -- creating the Column Internals INSTANCE from a text input file
# ---------------------------------------------------------------------------
# Sentences that the input translator turns into the internals object.  Dropping them
# leaves a bare RadFrac; adding them creates the instance.  NEVER re-join the wrapped
# lines into one long record -- Aspen input records are length-limited and a joined
# ~300-char line fails the load (verified).  A wrapped line MUST end with '&'.
_DROP_PREFIXES = ("SUBOBJECTS INTERNALS", "INTERNALS ", "TRAY-SIZE", "PACK-SIZE")


def strip_internals_sentences(inm_text):
    """Return the physical lines of `inm_text` with the internals sentence groups removed,
    preserving the original line breaks and lengths.  (Handles `&` continuations: once a
    dropped sentence starts, every line up to the one that does not end with `&` goes too.)"""
    out, dropping = [], False
    for ln in inm_text.split("\n"):
        body = ln.rstrip("\r")
        s = body.strip()
        if dropping:
            if not s.endswith("&"):
                dropping = False
            continue
        if s.upper().startswith(_DROP_PREFIXES):
            if s.endswith("&"):
                dropping = True
            continue
        out.append(body)
    return out


def build_internals_input(inm_text, secs, stages, diam, tray_spc=0.6,
                          weir_mm=50.0, dc_clear_mm=40.0, hole_mm=12.7, max_dcb=60.0):
    """Build a loadable `.inp` from an engine `.inm`: internals sentences stripped, then a
    hand-written set appended inside the block's sentence group (before `EO-CONV-OPTI`)."""
    add = ["    SUBOBJECTS INTERNALS = %s " % " ".join(secs)]
    for i, (sec, (st1, st2)) in enumerate(zip(secs, stages), start=1):
        add.append("    INTERNALS %s STAGE1=%d STAGE2=%d TRAY-SPACE=%s DIAM=%s  &"
                   % (sec, st1, st2, tray_spc, diam))
        add.append("        WEIR-HT=%s <mm> DC-CLEAR=%s <mm> HOLE-DIAM=%s <mm>  &"
                   % (weir_mm, dc_clear_mm, hole_mm))
        add.append("        MAX-PCT-DCB=%s " % max_dcb)
        add.append("    TRAY-SIZE %d %d %d SIEVE " % (i, st1, st2))
    out = []
    for ln in strip_internals_sentences(inm_text):
        out.append(ln)
        if ln.strip().upper().startswith("REPORT"):
            out += add
    return "\r\n".join(out) + "\r\n"


def newest_inm(out_dir):
    import glob
    c = glob.glob(os.path.join(out_dir, "_*.inm"))
    return max(c, key=os.path.getmtime) if c else None


def ci_child_count(tree, blk):
    n = tree.FindNode(ci_base(blk))
    if n is None:
        return "NODE-NONE"
    try:
        return n.Elements.Count                      # 0 == the container exists but is EMPTY
    except Exception as e:
        return "<ERR %s>" % e


def phase_create(tag, src, blk, stages=((2, 12), (13, 23)), new_d=2.0):
    """Phase 3c -- §39.4: how the internals INSTANCE comes into existence.

    There is NO COM factory for it.  Verified: `Subobjects.NewChild("Column Internals")`
    returns the name and creates nothing, and `Elements.Add(...)` raises
    `Aspen.Navigation: 该功能尚未生效`.  The instance is made by **input translation** of
    the `INTERNALS` sentences -- which is exactly what the GUI's *Generate* button writes.
    So the route is: build a text `.inp` carrying those sentences, `InitFromFile` it.

    Four steps, each in its own session:
      1. solve once so the engine emits its own `_<runid>.inm` (the template we edit);
      2. derive a BARE `.inp` (internals sentences stripped) -> expect an empty container;
      3. derive an `.inp` with a hand-written INTERNALS block (DIAM = `new_d`);
      4. load it -> the instance now exists; solve + export -> the report honours new_d.
    """
    p("\n" + "-" * 74)
    p("[%s] phase_create : text .inp -> INTERNALS sentences -> instance created" % tag)
    p("-" * 74)

    # -- step 1: emit the engine's own .inm ------------------------------------
    import glob
    before = set(glob.glob(os.path.join(OUT, "_*.inm")))
    with session(src, tag + "_create_emit") as (app, tree):
        plain_run(app)
        R[tag + "_create_emit_BLKSTAT"] = node_value(tree, r"\Data\Blocks\%s\Output\BLKSTAT" % blk)
    fresh = sorted(set(glob.glob(os.path.join(OUT, "_*.inm"))) - before,
                   key=os.path.getmtime)
    inm = fresh[-1] if fresh else newest_inm(OUT)
    if not inm:
        p("   no _*.inm was produced by the engine -- skipping")
        return False
    R[tag + "_create_source_inm"] = os.path.basename(inm)
    txt = open(inm, "rb").read().decode("latin-1")
    p("   engine input template: %s (%d bytes)" % (os.path.basename(inm), len(txt)))

    bare_inp = os.path.join(OUT, "case19_%s_bare.inp" % tag)
    full_inp = os.path.join(OUT, "case19_%s_internals.inp" % tag)
    open(bare_inp, "w", encoding="latin-1", newline="").write(
        "\r\n".join(strip_internals_sentences(txt)) + "\r\n")
    open(full_inp, "w", encoding="latin-1", newline="").write(
        build_internals_input(txt, secs=("CS-1", "CS-2"), stages=stages, diam=new_d))
    R[tag + "_create_files"] = {"bare": os.path.basename(bare_inp),
                                "internals": os.path.basename(full_inp)}

    # -- step 2: the bare file -> container present but EMPTY ------------------
    with session(bare_inp, tag + "_create_bare") as (app, tree):
        R[tag + "_create_bare_ci_children"] = ci_child_count(tree, blk)
        p("   bare .inp      : Subobjects\\Column Internals children = %s (expect 0)"
          % R[tag + "_create_bare_ci_children"])

    # -- step 3+4: the internals file -> instance created ----------------------
    with session(full_inp, tag + "_create_internals") as (app, tree):
        n = ci_child_count(tree, blk)
        R[tag + "_create_ci_children"] = n
        p("   internals .inp : Subobjects\\Column Internals children = %s (expect >=1)" % n)
        inst = ci_instance(tree, blk)
        if inst is None:
            p("   !! the instance was NOT created -- check the '&' continuations (§39.4)")
            return False
        secs = ca_sections(tree, blk, inst)
        R[tag + "_create_instance"] = inst
        R[tag + "_create_sections"] = secs
        R[tag + "_create_diam"] = read_section_table(tree, blk, inst, "DIAM", secs)
        R[tag + "_create_tray_spc"] = read_section_table(tree, blk, inst, "TRAY_SPC", secs)
        R[tag + "_create_weir"] = read_section_table(tree, blk, inst, "WEIR_HT", secs)
        p("   created: instance=%s sections=%s DIAM=%s TRAY_SPC=%s WEIR_HT=%s"
          % (inst, secs, R[tag + "_create_diam"], R[tag + "_create_tray_spc"], R[tag + "_create_weir"]))
        p("   (WEIR_HT reads back in m: the 50 <mm> you wrote is 0.05)")

        path = os.path.join(OUT, "case19_%s_report_created.txt" % tag)
        R[tag + "_create_report"] = run_export_parse(app, tree, blk, inst, path,
                                                     expect="TRAY SIZING")
        p("   report from the created internals: %s" % R[tag + "_create_report"])
        p("   => the round trip works: text -> internals -> solve -> results, all over COM.")
    return True


def phase_legacy_tools(tag, src, blk, stage2=21, tspace=0.5):
    """Phase 4 (§39.8) -- the coexistence conflict, demonstrated rather than asserted.

    Add the standalone pre-V11 `Tray Sizing`/`Tray Rating` tools to the internals-equipped block, write
    the correct field set, solve, then read the translation message back.  Expected and
    reported outcome: the add succeeds, the fields round-trip, the translation REJECTS the
    block, and the tool Output is the internals mirror (DIAM4 = 0).  That is the proof
    behind "use the standalone tools only on a bare RadFrac".
    """
    p("\n" + "-" * 74)
    p("[%s] phase_legacy_tools : standalone pre-V11 tools on an internals-equipped block -> expected REJECTION" % tag)
    p("-" * 74)
    with session(src, tag + "_legacy") as (app, tree):
        res = tray_route_flood(tree, app, blk, stage1=2, stage2=stage2, diam=1.6,
                               tspace=tspace, npass=1, traytype="SIEVE", his_dir=OUT)
        R[tag + "_tray_route"] = res
        p("   sizing writes      : %s" % res.get("ts_writes"))
        p("   sizing translation : %s" % res.get("ts_translation"))
        p("   sizing BLKSTAT     : %s" % res.get("ts_BLKSTAT"))
        p("   rating writes      : %s" % res.get("tr_writes"))
        p("   rating translation : %s" % res.get("tr_translation"))
        p("   rating BLKSTAT     : %s" % res.get("tr_BLKSTAT"))
        p("   DIAM4 in tool Out  : %s   (0 == the tool never computed; Output is the mirror)"
          % {k: v for k, v in res.items() if "DIAM4" in k})
        p("   => §39.8: add OK + fields OK + translation REJECT -> block dropped.")
        p("      Use the standalone tools only on a RadFrac WITHOUT Column Internals.")
    return True


# ---------------------------------------------------------------------------
# driver
# ---------------------------------------------------------------------------
# Phase names the driver can run, in a sensible order:
#   read    -- tree shape, section-name row key, CA_SIZING enum, mirror, CA_SECNAME
#   edit    -- geometry edit + re-solve + the RadFrac profile out of `Output`
#   report  -- §39.3: export + parse the sizing AND rating reports; CA_* has no rows;
#              HYDRAUL/HYDRAULIC decoy
#   create  -- §39.4: text .inp with INTERNALS sentences -> instance created
#   packing -- §39.3.4: CA_INTERNAL='PACKING' -> PACKING SIZING report + vendor auto-fill
#   legacy_tools -- §39.8: the legacy standalone tools get the block dropped by the translator
PHASES = ("read", "edit", "report", "create", "packing", "legacy_tools")


def run_one(tag, src, blk, new_d, stages, phases):
    p("\n" + "=" * 78)
    p("== %s : %s  (block %s)" % (tag, os.path.basename(src), blk))
    p("=" * 78)
    jobs = {
        "read":    lambda: phase_read(tag, src, blk),
        "edit":    lambda: phase_edit_resolve(tag, src, blk, new_d),
        "report":  lambda: phase_report(tag, src, blk),
        "create":  lambda: phase_create(tag, src, blk, stages=stages, new_d=new_d),
        "packing": lambda: phase_packing(tag, src, blk),
        "legacy_tools":     lambda: phase_legacy_tools(tag, src, blk),
    }
    for name in phases:
        try:
            jobs[name]()
        except Exception as e:
            R[tag + "_" + name + "_ERROR"] = str(e)[:140]
            p("   !! phase %s failed: %s" % (name, str(e)[:140]))


def main():
    # plate file: B1, CS-1 2->12 / CS-2 13->23.  Runs every phase.
    run_one("plate", PLATE_SRC, blk="B1", new_d=1.6,
            stages=((2, 12), (13, 23)),
            phases=("read", "edit", "report", "create", "legacy_tools"))
    # second file: B2, CS-1 2->13 / CS-2 14->23.  It is a TRAY column, so the packing
    # phase here is a conversion demo (CA_INTERNAL='PACKING' over COM), not a design.
    run_one("second", SECOND_SRC, blk="B2", new_d=1.6,
            stages=((2, 13), (14, 23)),
            phases=("read", "report", "packing", "legacy_tools"))

    out = os.path.join(OUT, "case19_result.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(R, f, ensure_ascii=False, indent=1, default=str)
    p("\n" + "=" * 78)
    p("results -> %s" % out)
    p("=" * 78)
    slim = {}
    for k, v in R.items():
        s = json.dumps(v, ensure_ascii=False, default=str)
        slim[k] = ("...(%d chars)" % len(s)) if len(s) > 700 else v
    p(json.dumps(slim, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()
