# -*- coding: utf-8 -*-
"""Shared Aspen Plus COM helpers (V11 verified; V14 structurally compatible).

MET units: TEMP=K, PRES=atm, FLOW=kmol/h. Connection is version-agnostic:
`DispatchEx("Apwn.Document")` (no version) auto-resolves to the default-registered
Aspen Plus (V11 or V14) via the VersionIndependentProgID. To lock a specific
version use `connect_aspen(version=...)` from references/com_recipes.md §1.1
— the V14 ProgID suffix is community-unverified, so prefer the versionless form.
"""
import sys
sys.dont_write_bytecode = True       # before any local import: never leave
                                     # examples/__pycache__/*.pyc inside the skill
                                     # (a .pyc is a build artifact and is not a
                                     # packageable/uploadable file type)
import time
import os
import re
import subprocess
import threading
import win32com.client

# Runtime artifacts (exported .bkp / .json) must NEVER land inside the installed
# skill -- `_paths.outputs_root()` resolves to a per-user directory outside it
# (override with $ASPEN_AUTOMATION_OUTDIR); nothing written there is committed.
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:                     # keep `_paths` importable from anywhere
    sys.path.insert(0, _HERE)
from _paths import outputs_root              # noqa: E402  (stdlib only, no Aspen)

OUTPUT_DIR = outputs_root()


# ============================================================================
# TIMING POLICY (v3.7.0) -- wait on evidence, not on the clock
# ----------------------------------------------------------------------------
# The pre-3.7.0 module waited with unconditional sleeps: 0.3 s after every
# InsertRow and every SetLabel (a 10-component build paid 6 s of pure sleep), a
# 1 s poll interval while the engine finished, and a flat `time.sleep(2)` after
# every run "so the result tree can fill".  Every one of those is now a *poll
# for the effect* with a cap identical to the old sleep, so:
#
#     best case  = the effect is already there  -> 10-50 ms per step
#     worst case = identical to the pre-3.7.0 timing (the cap IS the old sleep)
#
# Nothing here can hang longer than before, and `ASPEN_AUTOMATION_SAFE_WAITS=1`
# restores the legacy code path verbatim (for A/B timing experiments).
# See references/com_recipes.md §42.
# ============================================================================
_SAFE = os.environ.get("ASPEN_AUTOMATION_SAFE_WAITS", "").strip().lower() in (
    "1", "true", "yes", "on")

#: legacy/capped step durations, seconds
STEP_CAP = 0.3          # was `time.sleep(0.3)` after InsertRow / SetLabel
SETTLE_CAP = 2.0        # was `time.sleep(2)` after a run
SETTLE_FLOOR = 0.3      # empirical minimum the result tree needs after Run2


def safe_waits():
    """True when the caller forced the pre-3.7.0 timings."""
    return _SAFE


def poll_until(cond, cap=STEP_CAP, first=0.02, step=0.02):
    """Poll `cond()` until truthy or `cap` seconds elapsed.

    Sleeps `first` before the first probe (a healthy COM write is already there
    by then), then probes every `step`.  Returns True on success.  A `cond()`
    that raises counts as "not yet" -- when the effect cannot be observed at
    all the call simply burns `cap` seconds, i.e. exactly the old fixed sleep.
    """
    t0 = time.time()
    time.sleep(first)
    while True:
        try:
            if cond():
                return True
        except Exception:
            pass
        if time.time() - t0 >= cap:
            return False
        time.sleep(step)


def _row_count(table):
    try:
        return int(table.Count)
    except Exception:
        return None


def _label_at(table, i):
    try:
        v = table.ItemName(i)
    except Exception:
        try:
            v = table(i).Name
        except Exception:
            return None
    return None if v is None else str(v)


def table_row(table, label, cap=STEP_CAP):
    """`InsertRow` + `SetLabel` at row 0, waiting on the TABLE for each effect.

    Drop-in replacement for the old idiom::

        table.InsertRow(0, 0); time.sleep(0.3)
        table.SetLabel(0, 0, False, label); time.sleep(0.3)

    Row 0 is used (and the label applied immediately) exactly like the legacy
    sequence, so the resulting table layout is byte-for-byte the same; only the
    two 0.3 s sleeps became polls capped at 0.3 s.
    Returns True when the label was confirmed read-back.
    """
    if _SAFE:
        table.InsertRow(0, 0)
        time.sleep(cap)
        table.SetLabel(0, 0, False, label)
        time.sleep(cap)
        return True
    before = _row_count(table)
    table.InsertRow(0, 0)
    if before is not None:
        poll_until(lambda: (_row_count(table) or 0) > before, cap=cap)
    else:
        time.sleep(min(0.05, cap))
    table.SetLabel(0, 0, False, label)
    want = str(label).strip().upper()
    return poll_until(lambda: (_label_at(table, 0) or "").strip().upper() == want, cap=cap)


def table_fill(table, labels, cap=STEP_CAP):
    """Fill a name/label-keyed COM row table with `labels` (row 0, in order).

    One call replaces a loop of `table_row()`; returns the number of labels
    confirmed by read-back (== len(labels) in the normal case).
    """
    ok = 0
    for lab in labels:
        if table_row(table, lab, cap=cap):
            ok += 1
    return ok


def table_open(table, cap=STEP_CAP):
    """`InsertRow(0, 0)` + wait for the row to exist -- for tables whose value is
    written by index afterwards instead of via `SetLabel` (Calculator
    `READ_VAR`/`FORTRAN_EXEC`, crystallizer solubility columns, ...).
    Returns True when the row counter was seen to grow.
    """
    if _SAFE:
        table.InsertRow(0, 0)
        time.sleep(cap)
        return True
    before = _row_count(table)
    table.InsertRow(0, 0)
    if before is None:
        time.sleep(min(0.05, cap))
        return False
    return poll_until(lambda: (_row_count(table) or 0) > before, cap=cap)


def connect():
    app = win32com.client.DispatchEx("Apwn.Document")  # force a new instance to avoid attaching to a leftover process
    app.SuppressDialogs = 1
    app.InitNew()
    return app


def connect_open(path, *, version=None):
    """Open an EXISTING .bkp/.inp on a FRESH instance (the post-text-surgery reload).

    ⚠️ Do NOT reopen with `connect()` -- `connect()` always runs `InitNew()`, and an
    `Apwn.Document` instance that has been `InitNew()`-ed cannot also take an
    `InitFromFile()`; the second init raises `(2041) 无法打开文件` (see
    references/aspen_errors_warnings.md "reopen").  This helper mirrors the verified
    case25/case26 reopen: `DispatchEx` (force-new) + `InitFromFile` *only* -- never
    `InitNew()`.

    `version` (e.g. "37.0") locks V11; None = the default-registered version.
    """
    ctor = "Apwn.Document" if version is None else "Apwn.Document.%s" % version
    app = win32com.client.DispatchEx(ctor)
    app.SuppressDialogs = 1
    app.InitFromFile(path)
    return app


def list_aspen_installs():
    """Return [(version_label, aspenplus_exe_path)] for every Aspen Plus install found
    on this machine (V11, V14, ...). Searches known install dirs plus the registry."""
    found = []
    dirs = [
        r"D:\Aspen V14\Aspen Plus V14.0\GUI\Xeq",
        r"D:\Aspen V14\Aspen Plus V14.0\GUI",
        r"C:\Program Files\AspenTech\Aspen Plus V14.0\GUI\Xeq",
        r"D:\Aspen V11\Aspen Plus V11.0\GUI\Xeq",
        r"C:\Program Files\AspenTech\Aspen Plus V11.0\GUI\Xeq",
    ]
    labels = {14: "V14", 11: "V11"}
    for d in dirs:
        exe = os.path.join(d, "aspenplus.exe") if d.endswith("Xeq") else os.path.join(d, "Xeq", "aspenplus.exe")
        if os.path.isfile(exe):
            ver = 14 if "V14" in d else 11
            found.append((labels.get(ver, str(ver)), exe))
    # de-dup, keep first per label
    seen = set(); out = []
    for lab, exe in found:
        if lab in seen:
            continue
        seen.add(lab); out.append((lab, exe))
    return out


def find_aspen_exe(preferred_version=None):
    """Return the path to aspenplus.exe for `preferred_version` (e.g. 14 or 11),
    or the first install found if None. Returns None if no Aspen Plus is installed.
    Use this when you must launch a document via subprocess + GetActiveObject
    (the mount pattern); for plain COM control prefer `connect()`."""
    installs = list_aspen_installs()
    if not installs:
        return None
    if preferred_version is not None:
        for lab, exe in installs:
            if str(preferred_version) in lab:
                return exe
    return installs[0][1]


def setval(tree, path, v):
    n = tree.FindNode(path)
    if n is None:
        raise RuntimeError("node not found: " + path)
    n.Value = v
    return n.Value


def getval(tree, path):
    n = tree.FindNode(path)
    if n is None:
        return None
    try:
        return n.Value
    except Exception:
        return None


def add_comps(tree, cids):
    """Add component ids to `\\Data\\Components\\Specifications\\Input\\TYPE`.

    v3.7.0: the two `sleep(0.3)` per component became read-back polls (`table_row`),
    so a 10-component build no longer pays 6 s of blind sleep.  Worst case is the
    old timing, and the write sequence (InsertRow row 0, label immediately) is
    unchanged, so the finished table layout is identical.
    """
    tbl = tree.FindNode(r"\Data\Components\Specifications\Input\TYPE").Elements
    for cid in cids:
        table_row(tbl, cid)


def add_stream(tree, name, stype="MATERIAL"):
    tree.FindNode(r"\Data\Streams").Elements.Add("%s!%s" % (name, stype))


def add_block(tree, name, model):
    tree.FindNode(r"\Data\Blocks").Elements.Add("%s!%s" % (name, model))


def port(tree, block, portname, stream):
    tree.FindNode(r"\Data\Blocks\%s\Ports\%s" % (block, portname)).Elements.Add(stream)


def set_feed(tree, name, temp_k, pres_atm, comp_flows):
    """comp_flows: {component_id: kmol/h} (MET unit-set per-component molar flow input)"""
    setval(tree, r"\Data\Streams\%s\Input\TEMP\MIXED" % name, temp_k)
    setval(tree, r"\Data\Streams\%s\Input\PRES\MIXED" % name, pres_atm)
    for cid, flow in comp_flows.items():
        setval(tree, r"\Data\Streams\%s\Input\FLOW\MIXED\%s" % (name, cid), flow)


# ============================================================================
# ELECTROLYTE WIZARD HELPERS (§44) -- V11 field-tested core (generalizes §31)
# ----------------------------------------------------------------------------
# Aspen's Electrolyte Wizard wires electrolyte chemistry off the GLOBAL level.
# Via COM there is no wizard, so these reproduce its effect node-by-node. Every
# node path below was field-tested in §31 / case13. The TRUE-COMPS=YES deadlock
# is BLOCK-level only -- setting GTRUE_COMPS globally (the wizard's recommendation)
# is safe; never write block-level CHEMISTRY/CHEM_METHOD.
# ============================================================================

def setup_electrolyte(tree, *, op_set="ELECNRTL", true_comps="YES",
                      henry_comps=None, gfree_water="STEAM-TA", gsolu_water=3):
    """Global electrolyte wiring -- the only correct hook for electrolyte chemistry.

    Encapsulates the §31.1 / §44.2 lesson: chemistry hangs off
    ``\\Data\\Properties\\Specifications\\Input`` (GHEN/GCHEMISTRY/GTRUE_COMPS), NEVER
    block-level. ``true_comps`` defaults to "YES" (true-component method, wizard-recommended,
    ion-level reporting). ``henry_comps`` (sparingly-soluble gases) is optional.

    ⚠️ `GHEN=GLOBAL` is set ONLY when `henry_comps` is given. An *empty* Henry component
    list is rejected by the input translator ("NO COMPONENTS GIVEN FOR SUPERCRITICAL
    COMPONENT LIST GLOBAL" / "INVALID SUPERCRITICAL COMPONENT LIST: GLOBAL"), which aborts
    the run before the solver ever starts. A minimal electrolyte system with no Henry gases
    (e.g. aqueous HCl, fully miscible) must leave Henry disabled entirely.
    """
    P = r"\Data\Properties\Specifications\Input"
    for k, v in [("GBASEOPSET", op_set), ("GOPSETNAME", op_set),
                 ("GCHEMISTRY", "GLOBAL"),
                 ("GTRUE_COMPS", true_comps),
                 ("GSOLU_WATER", gsolu_water), ("GFREE_WATER", gfree_water)]:
        setval(tree, P + "\\" + k, v)
    if henry_comps:
        setval(tree, P + "\\GHEN", "GLOBAL")
        add_henry_comps(tree, henry_comps)


def add_henry_comps(tree, cids):
    """Register sparingly-soluble gases as the global Henry component set (§44.4).

    Writing GHEN=GLOBAL first makes Aspen auto-create HENRY-COMPS(GLOBAL), so the
    Add is wrapped in try/except. Then InsertRow opens CID rows + index assignment.
    """
    try:
        tree.FindNode(r"\Data\Components\Henry-Comps").Elements.Add("GLOBAL")
    except Exception:
        pass
    time.sleep(0.3)
    els = tree.FindNode(r"\Data\Components\Henry-Comps\GLOBAL\Input\CID").Elements
    for _ in cids:
        els.InsertRow(-1, -1)
        time.sleep(0.25)
    for i, c in enumerate(cids):
        els(i).Value = c
        time.sleep(0.25)


def write_chemistry_scalars(tree, *, kbasis="MOLEFRAC", gamma="UNSYMMETRIC",
                            opt="REACTION", hydrate="RIGOROUS"):
    """Write the COM-writable scalar parameters of CHEMISTRY GLOBAL (§44.5 part A).

    Reaction ROWS cannot be created via COM (InsertRow -> AE_UNKERR) -> use a
    ``? CHEMISTRY GLOBAL`` bkp clause (see §44.5 / case27).
    """
    try:
        tree.FindNode(r"\Data\Reactions\Chemistry").Elements.Add("GLOBAL")
    except Exception:
        pass
    time.sleep(0.3)
    base = r"\Data\Reactions\Chemistry\GLOBAL\Input"
    for k, v in [("KBASIS", kbasis), ("GAMMA_BASIS", gamma),
                 ("OPT_REACTYPE", opt), ("HYDRATE_CHEC", hydrate)]:
        setval(tree, base + "\\" + k, v)


def strip_block_true_comps(bkp_path):
    """Delete any block-level ``PROPERTIES OPSETNAME=... CHEMISTRY=GLOBAL ... TRUE-COMPS=YES``
    clause from a .bkp (the §31.1 / §44.2 deadlock guard). Idempotent.

    Returns the number of clauses removed. Operates on the text file (latin-1, newline="").
    """
    txt = open(bkp_path, encoding="latin-1", newline="").read()
    new, n = re.subn(r"\ \\ PROPERTIES OPSETNAME[\s\S]*?TRUE-COMPS = YES", "", txt)
    if n:
        open(bkp_path, "w", encoding="latin-1", newline="").write(new)
    return n


def run_status_node(tree):
    """The cheapest authoritative "the engine has finished and stored results"
    signal: `\\Data\\Results Summary\\Run-Status\\Output` starts existing only
    after a *successful* run (it is absent when input translation failed)."""
    try:
        return tree.FindNode(r"\Data\Results Summary\Run-Status\Output")
    except Exception:
        return None


def wait_ready(app, tree=None, floor=SETTLE_FLOOR, timeout=SETTLE_CAP, probe=True):
    """Replace the unconditional `time.sleep(2)` that followed every Run2.

    v3.7.0: the flat 2 s settle "so the result tree can fill" is now a `floor`
    (0.3 s, the empirically needed minimum) followed by a poll for the
    Run-Status node.  **The cap is still the old 2 s**, so a run can never be
    slower than before; a normal run returns after ~0.3-0.6 s.

    Returns the seconds actually waited.  `probe=False` (or no tree, or a
    document whose translation failed) degrades to the plain `floor` sleep.
    """
    t0 = time.time()
    if _SAFE or not probe:
        time.sleep(timeout if _SAFE else floor)
        return round(time.time() - t0, 3)
    if tree is None:
        try:
            tree = app.Tree
        except Exception:
            tree = None
    if tree is None:
        time.sleep(floor)
        return round(time.time() - t0, 3)
    time.sleep(floor)
    while time.time() - t0 < timeout:
        if run_status_node(tree) is not None:
            break
        time.sleep(0.1)
    return round(time.time() - t0, 3)


def _poll_interval(elapsed):
    """Poll cadence while the engine is busy: 0.1 s for the first 2 s (fast
    cases finish here), then a 1 s cap -- a deadlock is still detected by the
    outer `timeout` in the calling loop."""
    return 0.1 if elapsed < 2.0 else 1.0


def run_and_wait(app, timeout=300, settle=None, tree=None):
    """Run2 + wait.  v3.7.0: adaptive poll (0.1 s -> 1 s) instead of a flat 1 s
    interval, and `wait_ready()` instead of the fixed 2 s settle.  A 12-20 s
    case run now returns ~1-2 s earlier with identical results; the worst case
    (engine busy, no Run-Status node) is the pre-3.7.0 timing."""
    app.Engine.Run2()
    t0 = time.time()
    finished = False
    while True:
        try:
            if not app.Engine.IsRunning:
                finished = True
                break
        except Exception:
            finished = True
            break
        if time.time() - t0 > timeout:
            print("!! engine timeout after %ss" % timeout)
            break
        time.sleep(1 if _SAFE else _poll_interval(time.time() - t0))
    if settle is not None:
        time.sleep(settle)
        return
    if finished:
        wait_ready(app, tree=tree)
    else:
        # the engine may still be solving -- do not touch the tree, just settle
        time.sleep(SETTLE_CAP)


def kill_aspen(proc_names=("apmain.exe", "AspenPlus.exe")):
    """Force-kill all Aspen Plus processes (for a deadlock watchdog).
    Note: killing by image name kills all same-named processes on the machine; to kill only this instance, use a precise PID kill (see §34).
    Returns the list of process names killed by taskkill (for logging)."""
    killed = []
    for name in proc_names:
        try:
            r = subprocess.run(["taskkill", "/F", "/IM", name],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                               timeout=10, check=False)
            if r.returncode == 0:
                killed.append(name)
        except Exception:
            pass
    return killed


def run_with_watchdog(app, timeout=600, proc_names=("apmain.exe", "AspenPlus.exe")):
    """Run with a hard timeout (deadlock protection).

    Run2 is a **blocking** COM call: a true deadlock (engine hang / hidden dialog / §31.9 apmain.exe alive but no output)
    makes the Python main thread hang forever -- the polling timeout of the plain run_and_wait only handles the soft hang
    where "IsRunning stays True after Run2 returns", and cannot handle this kind of true deadlock.

    Mechanism: before calling Run2, start a separate watchdog thread; if Run2 does not return within timeout seconds, then:
        kill_aspen() kills the Aspen process + os._exit(1) hard-exits the whole script.
    (sys.exit cannot break a hung COM call in the main thread; only os._exit hard-kills.)

    Normal completion: the watchdog is cancelled and it returns safely.
    Extra fallback: if Run2 returns but the engine has not actually stopped (IsRunning stays True, soft hang), give it another 30s; if it still does not end, likewise kill the process and hard-exit.

    Must be called on the main thread; the watchdog thread only does subprocess + os._exit, never touches COM, so there is no apartment issue.
    os._exit skips all cleanup (files not flushed, __exit__ not run), but in a deadlock scenario that is exactly what we want.
    """
    _done = threading.Event()

    def _watchdog():
        if not _done.wait(timeout):
            # timeout: Run2 still deadlocked -> kill the software + hard exit
            try:
                kill_aspen(proc_names)
            except Exception:
                pass
            os._exit(1)

    wd = threading.Thread(target=_watchdog, daemon=True)
    wd.start()
    try:
        try:
            app.Engine.Run2()
        except AttributeError:
            app.Run2()
    finally:
        _done.set()
    # soft-hang fallback: Run2 returned but the engine has not actually stopped
    t0 = time.time()
    while True:
        try:
            if not app.Engine.IsRunning:
                break
        except Exception:
            break
        if time.time() - t0 > 30:
            kill_aspen(proc_names)
            os._exit(1)
        time.sleep(1 if _SAFE else _poll_interval(time.time() - t0))
    # v3.7.0: was a flat `time.sleep(2)`; now a 0.3 s floor + readiness probe
    # capped at the same 2 s (see wait_ready()).
    wait_ready(app)


def blkstat(tree, blk):
    v = getval(tree, r"\Data\Blocks\%s\Output\BLKSTAT" % blk)
    return v


def stream_res(tree, name, comps):
    base = r"\Data\Streams\%s\Output" % name

    def g(sub):
        try:
            v = getval(tree, base + "\\" + sub)
            return round(v, 6) if isinstance(v, float) else v
        except Exception:
            return None

    r = {
        "T_C": (lambda x: round(x - 273.15, 2) if isinstance(x, (int, float)) else x)(g("TEMP_OUT\\MIXED")),
        "P_atm": g("PRES_OUT\\MIXED"),
        "mole_kmolh": g("MOLEFLMX\\MIXED"),
        "mass_kgh": g("MASSFLMX\\MIXED"),
        "VFRAC": g("VFRAC_OUT\\MIXED"),
    }
    for c in comps:
        r["y_" + c] = g("MOLEFRAC\\MIXED\\" + c)
        r["w_" + c] = g("MASSFRAC\\MIXED\\" + c)
        r["f_" + c] = g("MOLEFLOW\\MIXED\\" + c)
    return r


def dump_node(tree, base, depth=2):
    """For diagnostics: enumerate node subtree structure (leaf nodes return value, list nodes return names)"""
    n = tree.FindNode(base)
    if n is None:
        return None
    try:
        els = n.Elements
        cnt = els.Count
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
            nm = els(i).Name
        except Exception:
            nm = "?%d" % i
        try:
            out[nm] = dump_node(tree, base + "\\" + nm, depth - 1)
        except Exception as e:
            out[nm] = "<err %s>" % str(e)[:50]
    return out


def export_bkp(app, filename):
    import os
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    p = os.path.join(OUTPUT_DIR, filename)
    app.Export(1, p)
    return p


# ============================================================================
# Convergence rescue helpers (recipes §38, v3.4.0)
# For a tear loop that is *trending* toward convergence (monotone, or an
# oscillation with a shrinking envelope) but runs out of iterations.
# ============================================================================

def find_solver(tree):
    """Return the auto-created convergence solver name (e.g. '$OLVER01'), or None.
    V11 creates it only after the first Run2; changing TEAR_METHOD renames it (§1.10)."""
    base = r"\Data\Convergence\Convergence"
    n = tree.FindNode(base)
    if n is None:
        return None
    try:
        els, cnt = n.Elements, n.Elements.Count
    except Exception:
        return None
    if not cnt:
        return None
    for i in range(cnt):
        try:
            nm = els(i).Name
        except Exception:
            nm = None
        if nm == "$OLVER01":
            return nm
    try:
        return els(0).Name
    except Exception:
        return None


def _safe_set(tree, path, v, report=None):
    """Set a node value. When `report` (dict with keys set/absent/rejected/clamped) is
    passed, record the outcome AND verify by read-back. This is the fix for the earlier
    '写入容易出错' problem: a failed / clamped cap is never silently lost.

    - node missing       -> report["absent"]
    - write rejected     -> report["rejected"]  (node present but the COM write raised)
    - written but clamped -> report["clamped"]   (Aspen stored a different value)
    - ok                 -> report["set"]
    With `report=None` it degrades to the old silent behaviour (kept for other callers).
    """
    n = tree.FindNode(path)
    if n is None:
        if report is not None:
            report.setdefault("absent", []).append(path)
        return False
    try:
        n.Value = v
    except Exception as e:                       # node present but the write is rejected
        if report is not None:
            report.setdefault("rejected", []).append({"path": path, "error": repr(e)[:160]})
        return False
    if report is not None:
        try:
            got = n.Value
        except Exception:
            got = None
        if got is not None and got != v:
            # Aspen accepted the write but stored a different (clamped) value
            report.setdefault("clamped", []).append({"path": path, "requested": v, "actual": got})
        report.setdefault("set", []).append(path)
    return True


def set_all_iter_caps(tree, cap=200, *, flash=True, radfrac=True, eo=True):
    """§38.2 / §40 — pin EVERY convergence iteration cap to `cap` (default 200, the V11 ceiling).

    Covers all convergence algorithms in one call:
      1. Global tear-method caps in `\\Data\\Convergence\\Conv-Options\\Input`:
         WEG_MAXIT, BR_MAXIT, NEW_MAXIT, SEC_MAXIT, DIR_MAXIT, SQP_MAXIT, BOBY_MAXIT.
      2. Per block-level convergence block `MAXIT` under
         `\\Data\\Convergence\\Convergence\\<block>\\Input` — the auto tear solvers `$OLVERxx`
         have no Input node, so they are skipped automatically.
      3. RadFrac block caps (clamped to Aspen legal limits: MAXOL<=200, MAXIL<=50,
         LL_MAXIT<=100, RS_MAXIT<=200 — SKILL.md §limits).
      4. Equation-oriented mode `EO-Conv-Options\\Input\\MAXIT` (if the node exists).
      5. Per-block `FLASH_MAXIT` (clamped to 200, the safe value) when `flash=True`.

    ⚠️ Must be re-pinned BEFORE EVERY Run2 on a reloaded tree — `Export`/`InitFromFile`
    resets these knobs, exactly like `DAMPING=SEVERE`.

    Robustness fix (was '写入容易出错'): every write is verified by a read-back and the
    return dict reports each node as set / absent / rejected / clamped — a failed cap can
    never pass unnoticed.

    Returns {"set":[paths], "absent":[paths], "rejected":[{path,error}],
             "clamped":[{path,requested,actual}], "total_set":int}.
    """
    report = {"set": [], "absent": [], "rejected": [], "clamped": [], "total_set": 0}
    # 1) global tear-method caps
    B = r"\Data\Convergence\Conv-Options\Input"
    for k in ("WEG_MAXIT", "BR_MAXIT", "NEW_MAXIT", "SEC_MAXIT",
              "DIR_MAXIT", "SQP_MAXIT", "BOBY_MAXIT"):
        _safe_set(tree, B + "\\" + k, cap, report)
    # 2) per block-level convergence blocks
    cv = tree.FindNode(r"\Data\Convergence\Convergence")
    if cv is not None:
        try:
            els, cnt = cv.Elements, cv.Elements.Count
        except Exception:
            els, cnt = None, 0
        for i in range(cnt or 0):
            try:
                nm = els(i).Name
            except Exception:
                continue
            if nm.startswith("$OLVER"):   # auto tear solver: no Input node
                continue
            _safe_set(tree, r"\Data\Convergence\Convergence\%s\Input\MAXIT" % nm, cap, report)
    # 3) RadFrac block caps (clamped to legal limits, recorded)
    if radfrac:
        _set_radfrac_caps(tree, cap, report)
    # 4) EO mode
    if eo:
        _safe_set(tree, r"\Data\Convergence\EO-Conv-Options\Input\MAXIT", cap, report)
    # 5) flash iteration caps
    if flash:
        _set_flash_maxit(tree, cap, report)
    report["total_set"] = len(report["set"])
    return report


def _set_radfrac_caps(tree, cap, report):
    """RadFrac block iteration caps — clamped to Aspen legal limits (SKILL.md §limits).
    MAXOL<=200, RS_MAXIT<=200, MAXIL<=50, LL_MAXIT<=100. Each clamp is recorded so the
    caller sees exactly where the requested `cap` was reduced by Aspen's hard ceiling."""
    blocks = tree.FindNode(r"\Data\Blocks")
    if blocks is None:
        return
    try:
        els, cnt = blocks.Elements, blocks.Elements.Count
    except Exception:
        return
    limits = {"MAXOL": 200, "RS_MAXIT": 200, "MAXIL": 50, "LL_MAXIT": 100}
    for i in range(cnt):
        try:
            nm = els(i).Name
        except Exception:
            continue
        base = r"\Data\Blocks\%s\Input" % nm
        if tree.FindNode(base + r"\MAXOL") is None:
            continue   # not a RadFrac (or has no MAXOL) -> skip
        for k, lim in limits.items():
            path = base + "\\" + k
            if tree.FindNode(path) is None:
                continue
            req = min(cap, lim)             # never ask Aspen for an out-of-range value
            _safe_set(tree, path, req, report)
            if req != cap:
                report.setdefault("clamped", []).append(
                    {"path": path, "requested": cap, "actual": req})


def _set_flash_maxit(tree, cap, report):
    """Set FLASH_MAXIT on every block that exposes the node (clamped to 200, the safe value)."""
    blocks = tree.FindNode(r"\Data\Blocks")
    if blocks is None:
        return
    try:
        els, cnt = blocks.Elements, blocks.Elements.Count
    except Exception:
        return
    for i in range(cnt):
        try:
            nm = els(i).Name
        except Exception:
            continue
        base = r"\Data\Blocks\%s\Input" % nm
        path = base + r"\FLASH_MAXIT"
        if tree.FindNode(path) is None:
            continue
        _safe_set(tree, path, min(cap, 200), report)


def set_iter_caps(tree, cap=200):
    """§38.2 — backward-compatible alias of `set_all_iter_caps` (case18/case20 still work).
    Now pins EVERY convergence cap in one shot and returns the set/absent/clamped report.
    Re-pin before every Run2 on a reloaded tree."""
    return set_all_iter_caps(tree, cap)


def apply_trending_rescue(tree, cap=200):
    """§38.2 — THE convergence-cap rescue entry point (one-shot, no ramp).

    Rule (2026-10 feedback): when the flowsheet is TRENDING (heading to convergence but
    running out of iterations), pin EVERY cap to `cap` (default 200) AT ONCE. Do NOT ramp
    the cap gradually (30→50→100→200) — that wastes runs and confuses the reader.

    Steps:
      1. `detect_trending(tree)` reads each solver's CVSTAT/ROWSTAT3/TOT_ITER + global Run-Status.
      2. if trending -> `set_all_iter_caps(tree, cap)` ONCE (verified single write of all caps).
      3. returns the verdict + the written-caps report, so the caller can assert nothing failed.

    Returns {"trending":bool, "action":str, "report":dict|None, "diag":dict}.
    """
    diag = detect_trending(tree, cap=cap)
    if diag["trending"]:
        report = set_all_iter_caps(tree, cap)
        return {"trending": True, "action": "set_all_caps_to_%d_one_shot" % cap,
                "report": report, "diag": diag}
    return {"trending": False, "action": "none", "report": None, "diag": diag}


def detect_trending(tree, *, cap=200):
    """§38.1 — classify whether the flowsheet is *trending* (heading for convergence but
    running out of iterations) versus *divergent* (raising the cap won't help).

    Strategy rule: when this returns `trending=True`, call `apply_trending_rescue(tree)` —
    which pins EVERY cap to 200 AT ONCE (one shot, never a gradual 30→50→100→200 ramp) —
    BEFORE the next Run2. The loop would converge given more passes.

    Heuristic (tree-readable, no extra run needed): a solver is 'trending' when it did NOT
    converge (CVSTAT != 0 / ROWSTAT3 != 'OK') AND it stopped because it hit the iteration
    cap (TOT_ITER >= ~0.9 * cap) — i.e. it was capped, not divergent. The `.his` string
    "NOT CONVERGED IN N ITERATIONS" is the manual corroboration of the same condition.

    Returns {"trending": bool, "divergent": bool,
             "solvers": [{name, cvstat, rowstat3, tot_iter, verdict}],
             "global_cvstat": int|None, "global_per_error": int|None}.
    """
    cv = tree.FindNode(r"\Data\Convergence\Convergence")
    solvers = []
    trending = False
    divergent = False
    if cv is not None:
        try:
            els, cnt = cv.Elements, cv.Elements.Count
        except Exception:
            els, cnt = None, 0
        for i in range(cnt or 0):
            try:
                nm = els(i).Name
            except Exception:
                continue
            base = r"\Data\Convergence\Convergence\%s\Output" % nm
            cvstat = getval(tree, base + r"\CVSTAT")
            rowstat3 = getval(tree, base + r"\ROWSTAT3")
            tot = getval(tree, base + r"\TOT_ITER")
            converged = (cvstat == 0) or (rowstat3 in ("OK", 0, "0"))
            hit_cap = isinstance(tot, (int, float)) and tot >= 0.9 * cap
            if converged:
                verdict = "converged"
            elif hit_cap:
                verdict = "trending"
                trending = True
            else:
                verdict = "divergent"
                divergent = True
            solvers.append({"name": nm, "cvstat": cvstat, "rowstat3": rowstat3,
                            "tot_iter": tot, "verdict": verdict})
    # ---- global run status: the overall flowsheet may fail to converge even when every
    #      *sampled* solver block reports "converged" (e.g. a RadFrac/Design-Spec hitting
    #      its own starved cap, which lives outside \Convergence\Convergence).  Treat a
    #      non-zero global CVSTAT as a convergence problem the cap-raise strategy addresses. ----
    gstat = getval(tree, r"\Data\Results Summary\Run-Status\Output\CVSTAT")
    gperr = getval(tree, r"\Data\Results Summary\Run-Status\Output\PER_ERROR")
    try:
        gcvstat = int(gstat) if gstat is not None else None
    except Exception:
        gcvstat = gstat
    if gcvstat not in (0, None):
        trending = True
    return {"trending": trending, "divergent": divergent, "solvers": solvers,
            "global_cvstat": gcvstat, "global_per_error": gperr}


def read_solver_streams(tree, solver):
    """Best-effort list of stream names associated with a convergence block.
    Falls back to the labelled TEARS rows; returns [] if nothing is addressable."""
    names = []
    tn = tree.FindNode(r"\Data\Convergence\Convergence\%s\Input\TEARS" % solver)
    try:
        els, cnt = tn.Elements, tn.Elements.Count
        for i in range(cnt):
            try:
                nm = els(i).Name
            except Exception:
                nm = None
            if nm and nm not in names:
                names.append(nm)
    except Exception:
        pass
    if names:
        return names
    for sub in ("STREAMID", "STRMID"):
        try:
            n = tree.FindNode(r"\Data\Convergence\Convergence\%s\Output\%s" % (solver, sub))
            cnt = n.Elements.Count
            for i in range(1, cnt + 1):
                v = getval(tree, r"\Data\Convergence\Convergence\%s\Output\%s\%d"
                           % (solver, sub, i))
                if v and v not in names:
                    names.append(v)
        except Exception:
            pass
    return names


def replace_tear_from_result(tree, solver, comps, sub="MIXED", verbose=True):
    """§38.3 -- REPLACE strategy. Copy each tear stream's current Output (T, P,
    per-component molar flow) into its own Input, so the next Run2 starts from the
    partially-converged state instead of the original estimate.

    Returns {stream: {"T_K":.., "P_atm":.., "flows": {comp: kmol/h}}} of what was written.
    Keep the stream's FLOW\\\\MIXED BASIS consistent with the source node you read."""
    tears = tree.FindNode(r"\Data\Convergence\Convergence\%s\Input\TEARS" % solver)
    names = []
    try:
        els, cnt = tears.Elements, tears.Elements.Count
        for i in range(cnt):
            try:
                nm = els(i).Name
            except Exception:
                nm = None
            if nm:
                names.append(nm)
    except Exception:
        pass
    if not names:
        names = read_solver_streams(tree, solver)

    written = {}
    for s in names:
        o, i = r"\Data\Streams\%s\Output" % s, r"\Data\Streams\%s\Input" % s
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
            print("  replace tear %-8s T=%.2fK P=%.4fatm %s"
                  % (s, T or 0.0, P or 0.0, flows))
    return written


def rowstat3(tree, solver):
    """Official tear-loop convergence verdict (§33.5): 0 = converged."""
    return getval(tree, r"\Data\Convergence\Convergence\%s\Output\ROWSTAT3" % solver)


# ============================================================================
# DIAGNOSTICS -- complete error/warning capture (recipes §41, v3.6.0)
#
# Why this exists: per-block `Output\BLKSTAT` only sees *unit-operation* health.
# A flowsheet can have every BLKSTAT=0 and still carry property-system warnings,
# input-translator messages, convergence-block complaints and EO messages.  Those
# live in three other places, all reachable over COM:
#   1. `\Data\Results Summary\Run-Status\Output` -- a 40-field status matrix
#      (UOSSTAT / PROPSTAT / SENSSTAT / ITSTAT / PPSTAT / CVSTAT / PER_ERROR ...)
#      whose `PER_ERROR` list node carries the actual message text.
#   2. per-block `Output\BLKMSG` + `Output\PER_ERROR` (short message + detail rows).
#   3. the engine's TEXT artifacts -- `app.Export(13)` = History (.his, the most
#      complete one), `app.Export(2)` = Report (.rep, has the PROBLEM STATUS /
#      BLOCK STATUS verdict box).  `app.Export(6)` (.cpm run messages) is 0 bytes
#      in steady state - do not rely on it.
#
# The enum tables below were READ FROM `happ.tlb` ("Aspen Plus GUI 37.0 Type
# Library", the tlb shipped with V11) and each route was exercised on a live
# V11.0 document - see references/aspen_errors_warnings.md §1.15.
# ============================================================================

# app.Export(code, stem)   -- note: Aspen REPLACES the extension you pass, so
# always discover the real file by globbing `stem + ".*"` afterwards.
HAP_EXPORT = {
    0: "USRDEF", 1: "BACKUP", 2: "REPORT", 3: "SUMMARY", 4: "INPUT",
    5: "INPUT_GRAPHICS", 6: "RUNMSG", 7: "REPORT_INPUT", 8: "REPORT_SUMMARY",
    9: "FLOWDYN", 10: "PDYN", 11: "DXF", 12: "SUMXML", 13: "HISTORY",
    14: "PFS", 15: "PDF", 16: "EOATSLV", 17: "EOATACT",
    18: "INPUT_WITH_GRAPHICS", 19: "APRBACKUP", 20: "APRPDF", 21: "APRREPORT",
}
# Extensions observed on V11.0 for the codes that actually produce output.
EXPORT_EXT = {1: ".bkp", 2: ".rep", 3: ".sum", 4: ".inp", 5: ".apmbd",
              6: ".cpm", 7: ".rep", 8: ".sum", 12: ".xml", 13: ".his",
              14: ".pfs", 15: ".appdf", 18: ".apmbd", 19: ".aprbkp",
              20: ".aprpdf", 21: ".aprrep"}

# app.Engine.ExportReport(path, contents, object_id)
HAP_REPORT = {
    0: "INTERACTIVE", 1: "BLOCK", 2: "CONVERGENCE", 3: "COST", 4: "ECONOMIC",
    5: "SENSITIVITY", 6: "TRANSFER", 7: "CALCULATOR", 8: "UTILITY",
    9: "STREAMS", 10: "BALANCE", 11: "PRES_RELIEF", 12: "REGRESSION",
    13: "REPORT", 14: "TOC", 15: "FLOWSHEET_BALANCE", 16: "PROP_TABLE",
    17: "DESIGN_SPEC", 18: "CONNECTING_STREAMS", 19: "CONSTRAINT",
    20: "OPTIMIZATION",
}
# Measured V11 semantics: contents=0 returns nothing; contents=1 + object_id=""
# = every block, contents=1 + object_id="<blk>" = that block only; contents=13 =
# the whole default report; contents=14 = table of contents; contents>=15 empty
# unless the matching tool exists (Design-Spec / Sensitivity / Data-Fit / ...).

# node.AttributeValue(12)   -- HAP_COMPSTATUS bit flags
HAP_COMPSTATUS = {
    "RESULTS_SUCCESS": 1, "NORESULTS": 2, "RESULTS_WARNINGS": 4,
    "RESULTS_INACCESS": 8, "RESULTS_INCOMPAT": 16, "RESULTS_ERRORS": 32,
    "INPUT_INCOMPLETE": 64, "INPUT_COMPLETE": 128, "INPUT_INACCESS": 256,
    "INPUT_NEUTRAL": 512, "UNRECONCILED": 1024, "RECONCILED": 2048,
    "DISABLED": 4096, "ENABLED": 8192, "EOSYNC": 16384,
    "EOSYNC_WARNINGS": 32768, "EOSYNC_ERRORS": 65536, "EOFAIL": 262144,
    "EOERROR": 524288, "EOSYNC_UNSYNC": 1048576, "NOT_RUN": 2097152,
}
# IHNode attribute ids used below
HAP_ATTR_COMPSTATUS = 12
HAP_ATTR_HASEOMSG = 69
HAP_ATTR_SHOWEOMSG = 70

# `\Data\Results Summary\Run-Status\Output` has 40 children on V11.0 - the whole
# matrix, not just the 7 keys the earlier docs listed.  `ITSTAT` = input
# translation, `UOSSTAT` = unit-operation, `PROPSTAT`/`PPSTAT` = physical
# property, `SENSSTAT` = model-analysis tools, `CVSTAT` = convergence blocks,
# `CSSTAT` = convergence severity.  The `*2` siblings are the "severity" mirror.
RUN_STATUS_KEYS = (
    "RSTAT", "RSTAT2", "SSTAT", "SSTAT2", "CSSTAT", "CSSTAT2", "CVSTAT",
    "CVSTAT2", "BLKSTAT", "TOTSTAT", "ITSTAT", "UOSSTAT", "UOSSTAT2",
    "PROPSTAT", "PPSTAT", "PCESSTAT", "FORSTAT", "RPTSTAT", "SENSSTAT",
    "SENSSTAT2", "PER_ERROR",
)
RUN_STATUS_INFO = ("INPUT", "RUNID", "ITDATE", "SPDATE", "USER", "USER2",
                   "MACHINE", "NODENAME", "VERNO", "PAMB", "NUMBER",
                   "SITEID", "DESCRIPTION")

# `\Data\Setup\Diagnostics\Input` -- how much detail the engine writes to the
# .his. Fresh V11 documents already default to 4; raise to 6+ for a deep trace
# (measured: a 2-block flowsheet's .his grew 6.5 kB -> 64 kB at level 6, the
# extra being per-unit property/flash iteration traces).
DIAG_LEVEL_FIELDS = ("SIM_LEVEL", "SYS_LEVEL", "PROP_LEVEL", "STREAM_LEVEL",
                     "CONV_LEVEL", "VAR_LEVEL", "TVAR_LEVEL", "ECON_LEVEL",
                     "COST_LEVEL")
DIAG_LIMIT_FIELDS = ("SIM_LIMIT", "SYS_LIMIT", "PROP_LIMIT")
DIAG_SORTED = "SORTED"


def com_error_detail(exc):
    """Decompose a pywintypes.com_error into a readable dict.

    `pywintypes.com_error` carries (hresult, text, excepinfo, argerror); the
    useful part is usually excepinfo = (wCode, source, description, helpFile,
    helpContext, scode).  Aspen raises e.g.
        (-2147352567, '发生意外。',
         (1, 'Aspen.Navigation', '请求了一个不可用的操作', None, 0, 0), None)
    where the third element names the true fault ('Aspen.Navigation',
    '(2041) 无法打开文件' on the OLE service, '无效符号值 USER不是一个有效值', ...).
    """
    d = {"hresult": None, "text": None, "source": None, "description": None,
         "help_file": None, "help_context": None, "scode": None}
    try:
        args = getattr(exc, "args", ())
        if len(args) >= 1:
            d["hresult"] = args[0]
            d["hresult_hex"] = "0x%08X" % (args[0] & 0xFFFFFFFF) if isinstance(args[0], int) else None
        if len(args) >= 2:
            d["text"] = args[1]
        if len(args) >= 3 and args[2]:
            ei = args[2]
            d["source"] = ei[1] if len(ei) > 1 else None
            d["description"] = ei[2] if len(ei) > 2 else None
            d["help_file"] = ei[3] if len(ei) > 3 else None
            d["help_context"] = ei[4] if len(ei) > 4 else None
            d["scode"] = ei[5] if len(ei) > 5 else None
    except Exception:
        pass
    return d


def com_error_str(exc):
    """One-line readable rendering of a com_error (use in except blocks)."""
    d = com_error_detail(exc)
    bits = [x for x in (d.get("source"), d.get("description"), d.get("text")) if x]
    return "%s [HRESULT=%s]" % (" / ".join(str(b) for b in bits) or "?", d.get("hresult_hex"))


def export_as(app, code, stem, outdir=None):
    """Call app.Export(code, stem) and return the REAL path.

    Aspen replaces whatever extension you pass with its own (Export(13,'x.dat')
    lands as 'x.his'), so the file is located by globbing `stem + '.*'`.
    Returns {"code","kind","path","size"} - `path` is None (size 0) when the
    code produced nothing (Export(6) .cpm is 0 bytes in steady state;
    0/9/10/11/14/16/17 produce nothing on V11.0 in steady-state mode).
    """
    import glob
    if outdir:
        os.makedirs(outdir, exist_ok=True)
        stem = os.path.join(outdir, stem)
    try:
        app.Export(code, stem + ".dat")
    except Exception as e:
        return {"code": code, "kind": HAP_EXPORT.get(code), "path": None,
                "size": 0, "error": com_error_str(e)}
    hits = [p for p in glob.glob(stem + ".*") if os.path.getsize(p) > 0]
    if not hits:
        hits = glob.glob(stem + ".*")
    p = hits[0] if hits else None
    return {"code": code, "kind": HAP_EXPORT.get(code), "path": p,
            "size": os.path.getsize(p) if p else 0}


def export_history(app, stem="aspen_run", outdir=None):
    """Export the History file (app.Export(13)) - the single most complete text
    record of translator messages, warnings, errors and the calculation trace."""
    return export_as(app, 13, stem, outdir)


def export_report(app, stem="aspen_run", outdir=None):
    """Export the Report file (app.Export(2)) - contains the PROBLEM STATUS /
    BLOCK STATUS verdict box plus block and stream results."""
    return export_as(app, 2, stem, outdir)


def export_summary(app, stem="aspen_run", outdir=None):
    """Export the Summary file (app.Export(3))."""
    return export_as(app, 3, stem, outdir)


def export_report_text(app, path, contents=13, object_id=None):
    """app.Engine.ExportReport(path, contents, object_id) into an exact path.

    Unlike Export(), ExportReport writes to *exactly* the path you give (no
    extension rewrite).  Measured V11 behaviour:
      contents=13            -> the default report body (.rep-like; the block /
                                internals section §39 relies on)
      contents=14            -> table of contents
      contents=1, oid=""     -> every block's report
      contents=1, oid="B2"   -> just block B2
      contents=0             -> nothing (delegates to the GUI)
      contents>=15           -> empty unless the matching tool exists
    `contents` accepts either the int or the HAP_REPORT name (case-insensitive).
    """
    if isinstance(contents, str):
        inv = {v.upper(): k for k, v in HAP_REPORT.items()}
        contents = inv[contents.upper()]
    app.Engine.ExportReport(path, contents, object_id if object_id is not None else "")
    return path if os.path.isfile(path) else None


def read_run_status(tree):
    """Read the whole `Run-Status\\Output` matrix (all 40 children on V11)."""
    base = r"\Data\Results Summary\Run-Status\Output"
    out = {}
    n = tree.FindNode(base)
    if n is None:
        return out
    try:
        els, cnt = n.Elements, n.Elements.Count
        for i in range(cnt):
            ch = els(i)
            if ch is None:
                continue
            nm = ch.Name
            try:
                out[nm] = ch.Value
            except Exception:
                out[nm] = "<list node>"
    except Exception:
        for k in RUN_STATUS_KEYS + RUN_STATUS_INFO:
            out[k] = getval(tree, base + "\\" + k)
    return out


def per_error_lines(tree, container=r"\Data\Results Summary\Run-Status\Output\PER_ERROR",
                    maxn=60):
    """`PER_ERROR` is a list node: read its Elements, not its scalar value.
    Returns the message lines (this is where translator/property warnings and
    convergence-block error summaries actually surface)."""
    lines = []
    n = tree.FindNode(container)
    if n is None:
        return lines
    try:
        els, cnt = n.Elements, n.Elements.Count
    except Exception:
        cnt = 0
    for i in range(1, min(cnt, maxn) + 1):
        try:
            v = els(i).Value
        except Exception:
            v = None
        if v is not None and str(v).strip():
            lines.append(str(v).strip())
    if not lines:                       # fall back to the \1..\n addressing
        for i in range(1, maxn + 1):
            v = getval(tree, container + "\\" + str(i))
            if v is None:
                break
            if str(v).strip():
                lines.append(str(v).strip())
    return lines


def collect_block_messages(tree):
    """Every block's BLKSTAT / BLKMSG / PER_ERROR detail rows.

    Returns [{block, blkstat, blkmsg, per_error:[...]}]; entries with a real
    message or a non-zero status come first."""
    out = []
    bl = tree.FindNode(r"\Data\Blocks")
    if bl is None:
        return out
    try:
        els, cnt = bl.Elements, bl.Elements.Count
    except Exception:
        return out
    for i in range(cnt):
        try:
            ch = els(i)
            name = ch.Name
        except Exception:
            continue
        base = r"\Data\Blocks\%s\Output" % name
        rec = {"block": name,
               "blkstat": getval(tree, base + r"\BLKSTAT"),
               "blkmsg": getval(tree, base + r"\BLKMSG"),
               "per_error": per_error_lines(tree, base + r"\PER_ERROR")}
        try:
            rec["compstatus"] = ch.AttributeValue(HAP_ATTR_COMPSTATUS)
            rec["compstatus_names"] = compstatus_names(rec["compstatus"])
            rec["eo_msg"] = ch.AttributeValue(HAP_ATTR_HASEOMSG)
        except Exception:
            pass
        out.append(rec)
    out.sort(key=lambda r: (r.get("blkstat") in (0, None) and not r.get("blkmsg")
                            and not r.get("per_error")))
    return out


def compstatus_names(v):
    """Decode a HAP_COMPSTATUS bitmask into a list of flag names."""
    try:
        v = int(v)
    except Exception:
        return []
    return [n for n, b in HAP_COMPSTATUS.items() if v & b]


def scan_tree_status(tree, roots=None, depth=1, fast=True):
    """Walk the given containers and report every node carrying HAP_COMPSTATUS.

    WARNING: on V11.0 this attribute is NOT refreshed by `Engine.Run2()` - a
    block that just converged still reports `NOT_RUN`.  Treat it as a coarse
    "is this node even instantiated / enabled / input-complete" probe, and get
    the *result* verdict from BLKSTAT / BLKMSG / PER_ERROR / the .his instead.

    COST (v3.7.0): 2-3 COM round trips per visited node, so the default is now
    `fast=True` -- roots = `\\Data\\Blocks` only, depth 1 -- and
    `collect_diagnostics()` skips the sweep entirely unless you ask for it
    (`tree_status=True`), because `collect_block_messages()` already returns the
    same per-block bitmask for free.  Pass `roots=(...)`/`depth=N`/`fast=False`
    for the full sweep over streams + convergence + model-analysis tools.
    """
    hits = []
    if roots is None:
        roots = ((r"\Data\Blocks",) if fast else
                 (r"\Data\Blocks", r"\Data\Streams",
                  r"\Data\Convergence\Convergence",
                  r"\Data\Model Analysis Tools"))

    def walk(node, path, d):
        try:
            if node.HasAttribute(HAP_ATTR_COMPSTATUS):
                cs = node.AttributeValue(HAP_ATTR_COMPSTATUS)
                hits.append({"path": path, "compstatus": cs,
                             "names": compstatus_names(cs)})
        except Exception:
            pass
        if d <= 0:
            return
        try:
            els, cnt = node.Elements, node.Elements.Count
        except Exception:
            return
        for i in range(cnt):
            try:
                ch = els(i)
            except Exception:
                continue
            if ch is None:
                continue
            try:
                walk(ch, path + "\\" + ch.Name, d - 1)
            except Exception:
                pass

    for r in roots:
        n = tree.FindNode(r)
        if n is not None:
            walk(n, r, depth)
    return hits


def set_diagnostics(tree, level=4, limit=None):
    """Set `\\Data\\Setup\\Diagnostics\\Input\\*` so the engine writes a deeper
    calculation trace into the .his.  Fresh V11 documents default to 4; 6+ gives
    per-unit property/flash iteration detail (measured 6.5 kB -> 64 kB on a
    2-block flowsheet).  `limit` also caps the per-subsystem message count."""
    base = r"\Data\Setup\Diagnostics\Input"
    written = {}
    for k in DIAG_LEVEL_FIELDS:
        try:
            written[k] = setval(tree, base + "\\" + k, level)
        except Exception:
            pass
    if limit is not None:
        for k in DIAG_LIMIT_FIELDS:
            try:
                written[k] = setval(tree, base + "\\" + k, limit)
            except Exception:
                pass
    return written


# ===================== .his message grammars (v3.6.0) ========================
# Verified against Aspen Plus V11.0 exports.  Three structural facts do the work:
#
#  1. A *real* message header puts its severity keyword IMMEDIATELY after the
#     asterisk run  ("  *** SEVERE ERROR        (EDBSEM.1)"), while a
#     calculation-trace row puts free text there ("      *** OUTSIDE LOOP ITER
#     NO.  1   RMS ERROR: 0.00000   *********").  The earlier star-count
#     heuristic counted that trace row as an ERROR and flagged clean runs.
#  2. Section banners sit at 0-1 spaces of indent; the form feed (0x0C) that
#     precedes "INPUT TRANSLATOR MESSAGES" must be tolerated.  In-body banners
#     such as "  *** THIS RUN USES THE PROPERTIES ENTERPRISE DATABASE ***" are
#     indented further and are NOT sections.
#  3. Asterisk-led free text worth keeping (the follow-up summary
#     "  ****DUE TO PREVIOUS SEVERE ERROR(S), ...") starts at <=3 spaces with
#     2+ asterisks.  Table legends ("               *      DEFAULT VALUE",
#     "                    *STREAM CONNECTION TABLE*") are indented far more and
#     must not become messages.
#  4. DO NOT trust a leading asterisk count as a severity.  Aspen also uses `***`
#     as a *delimiter pair* inside the Wegstein convergence-history table:
#          *** OUTSIDE LOOP ***    1    1    9  0.67490E-01
#                 ** INSIDE LOOP **    1  0.50701
#     These are iteration traces that appear in EVERY converging recycle
#     flowsheet.  Their signature -- and the only reliable one -- is that a
#     SECOND asterisk run follows the leading one and the row ends in numbers
#     only.  A real message never has a second asterisk run, so this shape
#     routes to `banners`.  (Found on a real 8-block RCSTR + 3-column flowsheet
#     where 37 such rows were counted as errors and buried the one genuine
#     warning.)
_HIS_SECTION_RE = re.compile(
    r"^[\f]{0,2}[ \t]?\*{3,}[ \t]*(?P<name>[A-Za-z][^*]*?)[ \t]*\*{3,}[ \t]*$")
_HIS_SECTION_EXCLUDE = re.compile(r"THIS RUN USES|ENTERPRISE DATABASE", re.I)
_HIS_MSG_RE = re.compile(
    r"^[ \t]*(?P<stars>\*+)?[ \t]*"
    r"(?P<kind>SEVERE[ \t]+ERROR|SEVERE[ \t]+WARNING|ERROR|WARNING|CAUTION|"
    r"INFORMATION|NOTE)\b(?P<rest>.*)$", re.I)
_HIS_BANNER_RE = re.compile(r"^[ \t]+\*{3,}.*\*{3,}[ \t]*$")
# Wegstein/Newton convergence-history delimiter rows (see note 4 above):
# an asterisk RUN, a label, a SECOND asterisk run, then digits only.
#   " *** OUTSIDE LOOP ***    1    1    9  0.67490E-01"
#   "        ** INSIDE LOOP **    1  0.50701"
#   " *** OUTSIDE LOOP ***    3  0.73090E-02"
_HIS_TRACE_RE = re.compile(
    r"^[ \t]{0,10}\*{2,}[^*]+?\*{2,}[ \t]*[0-9][0-9 \t.+\-Ee]*$")
_HIS_STARMARK_RE = re.compile(r"^[ \t]{0,3}(?P<stars>\*{2,})[ \t]*(?P<text>\S.*)$")
# Not every 6-space-indented group is a message continuation: the translator
# section repeats the boilerplate pair
#     "      STREAM HOUT HAS BEEN ASSIGNED TO"
#     "      STREAM CLASS: CONVEN   BY BLOCK OUTLET."
# with NO blank line after the preceding message, so a purely blank-line-terminated
# parser swallows it into the message body (measured on case21 part C).  These
# structural openers therefore terminate the current message.
_HIS_GROUP_START_RE = re.compile(
    r"^[ \t]{0,7}(?:STREAM[ \t]+\S+[ \t]+HAS[ \t]+BEEN[ \t]+ASSIGNED[ \t]+TO"
    r"|STREAM[ \t]+CLASS[ \t]*:)\s*$", re.I)
_HIS_TAG_RE = re.compile(r"\(\s*(?P<tag>[A-Z][A-Z0-9]*\.[0-9A-Z]+)\s*\)")
_HIS_FATAL_RE = re.compile(
    r"(SIMULATION PROGRAM CANNOT BE EXECUTED|"
    r"ERRORS? IN INPUT TRANSLATION|"
    r"THE PROGRAM HAS STOPPED|"
    r"CALCULATIONS ABORTED|"
    r"EXECUTION TERMINATED)", re.I)


def _his_severity(kind, stars, text):
    """Bucketing rule.  The declared `kind` wins; free-text scan is the fallback
    used for asterisk-led summaries such as `****DUE TO PREVIOUS SEVERE ERROR(S)`."""
    k = (kind or "").strip().upper()
    if k:
        if k in ("SEVERE ERROR", "SEVERE WARNING"):
            return "severe"
        if k == "ERROR":
            return "error"
        if k in ("WARNING", "CAUTION"):
            return "warning"
        if k in ("INFORMATION", "NOTE"):
            return "info"
    t = (text or "").upper()
    if "SEVERE" in t:
        return "severe"
    if "ERROR" in t:
        return "error"
    if "WARNING" in t or "CAUTION" in t:
        return "warning"
    # Nothing below here has a keyword.  A SECOND asterisk run means the line is a
    # convergence-trace delimiter row ("*** OUTSIDE LOOP ***  1 1 9 0.67E-01"),
    # so never let it become an "error" -- that is the bug this fallback caused.
    if "**" in t:
        return "info"
    if stars and len(stars) == 1:
        return "warning"
    if stars and len(stars) >= 2:
        return "error"
    return "info"


def parse_history_messages(path, enc="latin-1"):
    """Parse an exported `.his` into its message buckets -- noise-free.

    Layout (verified on V11.0):
      * Section banners are wrapped in asterisks and sit at 0-1 spaces of indent:
        ` *** INPUT SUMMARY ***`, `\f *** INPUT TRANSLATOR MESSAGES ***`,
        ` *** CALCULATION TRACE ***`, ` *** FLOWSHEET ANALYSIS MESSAGES ***`.
      * A message header is `<indent><asterisks><severity keyword> ... <(TAG)>`
        where the tag is Aspen's own error code, e.g. `(EDBSEM.1)`, `(DELDAN.1)`.
        `INFORMATION`/`NOTE` headers appear with no asterisks at all.
      * Continuation lines are indented and never start with `*`; the message
        ends at the first blank line, or at a repeated structural opener such as
        `STREAM <name> HAS BEEN ASSIGNED TO` (which the engine emits with no
        blank-line separator).  They are merged into `text`.
      * Calculation-trace / banner rows (`*** OUTSIDE LOOP ITER NO. 1  RMS
        ERROR: 0.00000 *********`, `*** THIS RUN USES THE PROPERTIES ENTERPRISE
        DATABASE ***`) are collected separately in `banners` and never counted
        as errors or warnings -- a clean run must not be flagged by them.
      * The same applies to the **Wegstein convergence-history table**, whose rows
        bracket their label with asterisks: `*** OUTSIDE LOOP ***    1    1    9
        0.67490E-01` and `** INSIDE LOOP **    1  0.50701`.  The signature is a
        *second* asterisk run followed by digits only; real messages never have
        one.  A converging recycle flowsheet emits dozens of these, so a
        star-count rule buries the one genuine warning under false errors.

    Returns a dict::

        {"sections":   {name: [raw lines]},
         "translator": [...],            # raw lines of INPUT TRANSLATOR MESSAGES
         "records":    [{section, kind, stars, tag, headline, body, text,
                         severity, line}],
         "messages":   [text, ...],      # every message, deduped
         "severe":     [text, ...],      # severity == severe  (subset of errors)
         "errors":     [text, ...],      # severe + error
         "warnings":   [text, ...],
         "info":       [text, ...],      # INFORMATION / NOTE
         "banners":    [line, ...],      # trace/banner noise, excluded above
         "fatal":      [line, ...],      # "SIMULATION PROGRAM CANNOT BE EXECUTED",
                                         # "ERRORS IN INPUT TRANSLATION", ...
         "path":       path}
    """
    res = {"sections": {}, "translator": [], "records": [], "messages": [],
           "severe": [], "errors": [], "warnings": [], "info": [],
           "banners": [], "fatal": [], "path": path}
    if not path or not os.path.isfile(path):
        return res
    with open(path, "r", encoding=enc, errors="replace") as f:
        raw = f.read().splitlines()

    current, bucket = "preamble", []
    open_rec = [None]      # mutable cell so the nested closer can clear it

    def _close():
        rec = open_rec[0]
        if rec is None:
            return
        open_rec[0] = None
        rest = re.sub(r"[ \t]+$", "", rec["rest"] or "")
        tag = None
        mt = _HIS_TAG_RE.search(rest)
        if mt:
            tag = mt.group("tag")
        headline = _HIS_TAG_RE.sub("", rest).strip()
        body = [b for b in rec["body"]]
        text = " ".join([headline] + [b.strip() for b in body if b.strip()]).strip()
        if not text:
            text = headline or "(empty message)"
        sev = _his_severity(rec["kind"], rec["stars"], text)
        out = {"section": rec["section"], "kind": (rec["kind"] or "").strip().upper(),
               "stars": rec["stars"] or "", "tag": tag, "headline": headline,
               "body": body, "text": text, "severity": sev, "line": rec["line"]}
        res["records"].append(out)
        res["messages"].append(text)
        if sev == "severe":
            res["severe"].append(text)
            res["errors"].append(text)
        elif sev == "error":
            res["errors"].append(text)
        elif sev == "warning":
            res["warnings"].append(text)
        else:
            res["info"].append(text)

    for idx, line in enumerate(raw, 1):
        st = line.strip()
        # fatal markers can appear anywhere (incl. flush-left, past the message)
        if _HIS_FATAL_RE.search(line):
            res["fatal"].append(st)
        # 1) section banner (tolerates the leading form feed; excludes in-body
        #    banners such as the PEDB notice)
        msec = _HIS_SECTION_RE.match(line)
        if msec and not _HIS_SECTION_EXCLUDE.search(msec.group("name")):
            _close()
            res["sections"][current] = bucket
            current, bucket = msec.group("name").strip(), []
            continue
        # 2) real message header (severity keyword directly after the asterisks,
        #    or a bare INFORMATION/NOTE header carrying a (TAG) code)
        m = _HIS_MSG_RE.match(line)
        if m and not _HIS_BANNER_RE.match(line):
            _close()
            open_rec[0] = {"section": current, "kind": m.group("kind"),
                           "stars": m.group("stars") or "",
                           "rest": m.group("rest"), "body": [], "line": idx}
            bucket.append(line)
            continue
        # 3) banner / calculation-trace row -> noise bucket, never a message
        if _HIS_BANNER_RE.match(line):
            _close()
            res["banners"].append(st)
            bucket.append(line)
            continue
        # 3b) convergence-history delimiter row ("*** OUTSIDE LOOP ***  1  1  9  0.67E-01")
        #     -- asterisk run, label, asterisk run, digits.  Always trace noise.
        if _HIS_TRACE_RE.match(line):
            _close()
            res["banners"].append(st)
            bucket.append(line)
            continue
        # 4) asterisk-led free text, e.g. "  ****DUE TO PREVIOUS SEVERE ERROR(S),"
        ms = _HIS_STARMARK_RE.match(line)
        if ms:
            _close()
            open_rec[0] = {"section": current, "kind": "", "stars": ms.group("stars"),
                           "rest": ms.group("text"), "body": [], "line": idx}
            bucket.append(line)
            continue
        # 5) continuation of the open message (blank line terminates it)
        if open_rec[0] is not None:
            if st == "" or _HIS_GROUP_START_RE.match(line):
                _close()
            else:
                open_rec[0]["body"].append(st)
        bucket.append(line)
    _close()
    res["sections"][current] = bucket
    res["translator"] = list(res["sections"].get("INPUT TRANSLATOR MESSAGES", []))
    for k in ("messages", "warnings", "errors", "severe", "info", "fatal"):
        seen, uniq = set(), []
        for x in res[k]:
            if x not in seen:
                seen.add(x)
                uniq.append(x)
        res[k] = uniq
    return res


def is_clean(status, block_msgs=None, history=None):
    """Verdict + reasons, using the corrected V11 criterion.

    ⚠️ `CVSTAT==0` is NOT a valid clean test on its own: `CVSTAT`/`CSSTAT`
    encode "is there a convergence block", so a loop-less flowsheet reports
    `CVSTAT=2` (N/A) even when perfectly clean.      Truth table used here:
      * `Run-Status\\Output` node ABSENT (status dict empty) -> FAILED: the
        engine never entered the solver (input-translation failure).  This is
        the class of failure where every other COM surface is empty and only
        the `.his`/`COMPSTATUS` carries the message.
      * any `.his` FATAL marker (`SIMULATION PROGRAM CANNOT BE EXECUTED`,
        `ERRORS IN INPUT TRANSLATION`, ...) -> FAILED
      * any `.his` SEVERE ERROR line                  -> FAILED
      * any `.his` ERROR line                         -> FAILED
      * any block `BLKSTAT == 2`                      -> FAILED
      * `UOSSTAT == 2` / `ITSTAT == 2`                -> FAILED
      * any block `BLKMSG` / `PER_ERROR`              -> report it
      * `PER_ERROR` counter non-zero                  -> report it
      * `SSTAT != 0`                                  -> report it
      * `CVSTAT` outside (0, 2)                       -> report it
      * `.his` WARNING lines                          -> NOT a failure (they are
        surfaced by `report_diagnostics()` under "warnings")
      * otherwise                                     -> CLEAN
    Returns (ok: bool, reasons: [str]).
    """
    reasons = []
    status = status or {}
    hist = history or {}
    if not status or "RSTAT" not in status:
        reasons.append("Run-Status\\Output ABSENT -> the engine never entered the "
                       "solver (input-translation failure); read the .his / "
                       "COMPSTATUS INPUT_INCOMPLETE flag")
    if status.get("UOSSTAT") == 2:
        reasons.append("UOSSTAT=2 (unit-operation subsystem reported failure)")
    if status.get("ITSTAT") == 2:
        reasons.append("ITSTAT=2 (input translation failed)")
    if status.get("SSTAT") not in (0, None):
        reasons.append("SSTAT=%r (severity status)" % status.get("SSTAT"))
    if status.get("CVSTAT") not in (0, 2, None):
        reasons.append("CVSTAT=%r (convergence blocks reported a problem)" % status.get("CVSTAT"))
    if status.get("PER_ERROR") not in (0, None):
        reasons.append("PER_ERROR=%r (see per_error_lines())" % status.get("PER_ERROR"))
    for x in (hist.get("fatal") or []):
        reasons.append(".his FATAL: " + x)
    severe = hist.get("severe") or []
    for x in severe:
        reasons.append(".his SEVERE ERROR: " + x)
    for x in (hist.get("errors") or []):
        if x not in severe:
            reasons.append(".his ERROR: " + x)
    for rec in (block_msgs or []):
        bs, msg, pe = rec.get("blkstat"), rec.get("blkmsg"), rec.get("per_error")
        if bs == 2:
            reasons.append("block %s FAILED (BLKSTAT=2) %s" % (rec.get("block"), msg or ""))
        elif msg:
            reasons.append("block %s message: %s" % (rec.get("block"), msg))
        elif pe:
            reasons.append("block %s PER_ERROR: %s" % (rec.get("block"), " | ".join(pe[:3])))
    return (len(reasons) == 0), reasons


def channels_inconclusive(status, blocks, per_error=None):
    """True when the CHEAP channels (Run-Status matrix, global PER_ERROR, per-block
    BLKSTAT/BLKMSG) cannot certify the run -- i.e. when the expensive `.his`
    export+parse is actually needed.

    v3.7.0 cost model.  The `.his` remains the *only* channel that sees the
    input-translation `SEVERE ERROR` class, but that class is precisely the one
    where `Run-Status\\Output` does not exist at all (status == {}), so a
    "export the .his only when the cheap channels are dirty *or* absent/partial"
    rule keeps every documented detection case while skipping the export on a
    clean run.  Used by `collect_diagnostics(history="auto")`; see recipes §42.
    Returns (bool, reason).
    """
    status = status or {}
    if not status or "RSTAT" not in status:
        return True, "Run-Status\\Output absent/partial -> the .his is the only witness"
    if status.get("ITSTAT") not in (0, None):
        return True, "ITSTAT=%r (translator produced messages)" % status.get("ITSTAT")
    if status.get("UOSSTAT") == 2:
        return True, "UOSSTAT=2"
    if status.get("SSTAT") not in (0, None):
        return True, "SSTAT=%r" % status.get("SSTAT")
    if status.get("CVSTAT") not in (0, 2, None):
        return True, "CVSTAT=%r" % status.get("CVSTAT")
    if status.get("PER_ERROR") not in (0, None):
        return True, "PER_ERROR=%r" % status.get("PER_ERROR")
    for x in (per_error or []):
        if str(x).strip():
            return True, "global PER_ERROR rows present"
    for rec in (blocks or []):
        if rec.get("blkstat") == 2 or rec.get("blkmsg") or rec.get("per_error"):
            return True, "block %s reports a message/status" % rec.get("block")
    return False, "cheap channels clean"


def collect_diagnostics(app, tree=None, outdir=None, stem="aspen_diag",
                        export=True, history="auto", report="auto",
                        summary=False, levels=None, tree_status=False,
                        verbose=False):
    """ONE-CALL error/warning capture.  Call after Run2 (and before Quit).

    Returns a dict:
      {"status": {...},                  # the 40-field Run-Status matrix
       "per_error": [...],               # global PER_ERROR message lines
       "blocks": [{block, blkstat, blkmsg, per_error, compstatus...}],
       "tree_status": [...],             # COMPSTATUS sweep (opt-in, coarse probe)
       "files": {"history": path, "report": path, ...},
       "history": {translator/warnings/errors/messages},
       "clean": bool, "reasons": [...],
       "channels": {...},                # v3.7.0: which channels were actually read
       "notes": [...],                   # v3.7.0: skipped-channel explanations
       "com_errors": [...]}              # anything the capture itself hit

    **Cost model (v3.7.0) -- unchanged detection, up to ~2 Aspen exports and a
    full-tree COM sweep saved per call:**

      * `tree_status=False` (new default).  The full `scan_tree_status()` walk
        costs 2-3 COM round trips *per node* and the `HAP_COMPSTATUS` attribute
        is documented as **not refreshed by `Run2()`** (a block that just
        converged still reads `NOT_RUN`), while `blocks[]` already carries the
        per-block `COMPSTATUS` bitmask via `collect_block_messages()`.  Pass
        `tree_status=True` only when you want the coarse "is this node even
        instantiated" sweep as well.
      * `history="auto"` (new default).  The `Export(13)` `.his` + parse runs
        only when `channels_inconclusive()` says the cheap channels cannot
        certify the run (absent/partial Run-Status, `ITSTAT!=0`, `UOSSTAT=2`,
        non-zero `SSTAT/CVSTAT/PER_ERROR`, or any block message).  A clean run
        therefore skips it; the input-translation `SEVERE ERROR` class -- the
        one only the `.his` sees -- trips the rule because `Run-Status` does not
        exist in that case.  Force with `history=True`, switch off with `False`.
      * `report="auto"` (new default) exports `Export(2)` (`.rep`) on the same
        condition as `history`.  `True`/`False` still work.

    `levels=(level, limit)` optionally raises `\\Data\\Setup\\Diagnostics`
    before export (must be set BEFORE Run2 to influence that run's .his).
    """
    tree = tree or app.Tree
    res = {"status": {}, "per_error": [], "blocks": [], "tree_status": [],
           "files": {}, "channels": {}, "notes": [], "com_errors": []}
    if levels:
        try:
            set_diagnostics(tree, level=levels[0],
                            limit=levels[1] if len(levels) > 1 else None)
        except Exception as e:
            res["com_errors"].append("set_diagnostics: " + com_error_str(e))
    # ---- cheap channels first: they decide whether the .his is needed -------
    try:
        res["status"] = read_run_status(tree)
        res["channels"]["run_status"] = bool(res["status"])
    except Exception as e:
        res["com_errors"].append("read_run_status: " + com_error_str(e))
    try:
        res["per_error"] = per_error_lines(tree)
        res["channels"]["per_error"] = len(res["per_error"])
    except Exception as e:
        res["com_errors"].append("per_error_lines: " + com_error_str(e))
    try:
        res["blocks"] = collect_block_messages(tree)
        res["channels"]["blocks"] = len(res["blocks"])
    except Exception as e:
        res["com_errors"].append("collect_block_messages: " + com_error_str(e))
    if tree_status:
        try:
            res["tree_status"] = scan_tree_status(tree)
            res["channels"]["tree_status"] = len(res["tree_status"])
        except Exception as e:
            res["com_errors"].append("scan_tree_status: " + com_error_str(e))
    else:
        res["notes"].append(
            "tree_status sweep skipped (opt-in; the COMPSTATUS attribute is stale "
            "after Run2 and blocks[] already carries each block's bitmask)")
    need_hist, why = channels_inconclusive(res["status"], res["blocks"],
                                           res["per_error"])
    if history == "auto":
        want_hist = export and need_hist
        if want_hist:
            res["notes"].append("history channel read: " + why)
        else:
            res["notes"].append("history channel SKIPPED (cheap channels clean: "
                                + why + "); pass history=True to force it")
    else:
        want_hist = export and bool(history)
    want_report = (need_hist if report == "auto" else bool(report)) and export
    if export:
        for tag, code, want in (("history", 13, want_hist),
                                ("report", 2, want_report),
                                ("summary", 3, summary),
                                ("sumxml", 12, False),
                                ("backup", 1, False)):
            if not want:
                continue
            try:
                r = export_as(app, code, "%s_%s" % (stem, tag), outdir)
                res["files"][tag] = r.get("path")
                if r.get("error"):
                    res["com_errors"].append("Export(%d): %s" % (code, r["error"]))
            except Exception as e:
                res["com_errors"].append("Export(%d): %s" % (code, com_error_str(e)))
        hp = res["files"].get("history")
        if not hp:
            hp = (res.get("history") or {}).get("path")
        if hp:
            try:
                res["history"] = parse_history_messages(hp)
                res["channels"]["history"] = True
            except Exception as e:
                res["com_errors"].append("parse_history: " + str(e))
    ok, reasons = is_clean(res["status"], res["blocks"], res.get("history"))
    res["clean"], res["reasons"] = ok, reasons
    if verbose:
        print(report_diagnostics(res))
    return res


def report_diagnostics(diag):
    """Render a collect_diagnostics() result as a compact text block."""
    L = []
    s = diag.get("status", {})
    L.append("== ASPEN DIAGNOSTICS ==  %s"
             % ("CLEAN" if diag.get("clean") else "PROBLEMS FOUND"))
    if s:
        L.append("  status : " + "  ".join(
            "%s=%r" % (k, s.get(k)) for k in
            ("RSTAT", "SSTAT", "CSSTAT", "CVSTAT", "UOSSTAT", "ITSTAT",
             "PROPSTAT", "SENSSTAT", "PER_ERROR") if k in s))
    else:
        L.append("  status : <Run-Status\\Output node does not exist "
                 "-> input-translation failure>")
    for r in diag.get("reasons", []):
        L.append("  [!] " + r)
    for n in diag.get("notes", []):
        L.append("  (cost) " + n)
    pe = diag.get("per_error") or []
    if pe:
        L.append("  global PER_ERROR (%d lines):" % len(pe))
        for x in pe[:12]:
            L.append("      " + x)
    for b in diag.get("blocks", []):
        if b.get("blkstat") in (0, None) and not b.get("blkmsg") and not b.get("per_error"):
            continue
        L.append("  block %-8s BLKSTAT=%r BLKMSG=%r COMPSTATUS=%s"
                 % (b.get("block"), b.get("blkstat"), b.get("blkmsg"),
                    ",".join(b.get("compstatus_names") or [])))
        for x in (b.get("per_error") or [])[:6]:
            L.append("      " + str(x))
    h = diag.get("history") or {}
    if h:
        for label, key in (("fatal", "fatal"), ("severe", "severe"),
                           ("errors", "errors"), ("warnings", "warnings"),
                           ("info", "info")):
            seen = set()
            items = []
            for x in (h.get(key) or []):
                if key == "errors" and x in (h.get("severe") or []):
                    continue
                if x in seen:
                    continue
                seen.add(x)
                items.append(x)
            if not items:
                continue
            L.append("  .his %s (%d):" % (label, len(items)))
            for x in items[:12]:
                L.append("      " + x)
        if h.get("banners"):
            L.append("  .his banners/trace rows suppressed: %d" % len(h["banners"]))
    for k, v in (diag.get("files") or {}).items():
        if v:
            L.append("  file %-8s %s" % (k, v))
    for e in diag.get("com_errors", []):
        L.append("  [capture-error] " + e)
    return "\n".join(L)
