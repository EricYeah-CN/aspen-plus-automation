# -*- coding: utf-8 -*-
r"""case22 — "material balance first": the v3.9.0 optional methodology, end to end (recipes §43).

    Part A (OFFLINE, no Aspen)  物料衡算 — mass balance only, NO energy balance
    Part B (ASPEN)              build the flowsheet, run it, compare mass against Part A
    Part C (ASPEN)              能量衡算 — READ the duties out of Aspen, never hand-computed

The rule this template exists to make mechanical (SKILL.md Step 0.6, recipes §43.0):

    1. 物料衡算 (material balance)   <- Python / hand algebra.  Property-free, before any flowsheet.
    2. build + simulate             <- Aspen Plus via COM
    3. 能量衡算 (energy balance)     <- read QNET / COND_DUTY / REB_DUTY / BRAKE FROM ASPEN

Duty: the v3.8.0 methanol-water reference separation -- feed 50 wt% methanol, 10 000 kg/h,
RadFrac N=20 / feed stage 10, `BASIS_D` pinned at 156.0 kmol/h, top target 99.5 wt%.

Usage::

    python case22_material_balance_first.py                 # A (offline) + B/C (Aspen)
    python case22_material_balance_first.py --preflight-only  # Part A only, no COM at all

Standalone: no external .bkp.  Part A imports only `material_balance.py` (pure stdlib), so it
runs on a machine without Aspen; Part B/C need pywin32 + Aspen Plus V11 and are skipped with a
clear message if either is missing.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import traceback

sys.dont_write_bytecode = True       # before the first local import: no examples/__pycache__

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from material_balance import (mw, to_kmolh, to_kgh, total, mass_frac, closure,        # noqa: E402
                              recovery_corner, split_from_top_rate, recycle_fixed_point,
                              stream_table, compare_to_preflight)

# runtime artifacts go OUTSIDE the skill; auto-created, never committed
from _paths import outputs_root                                                        # noqa: E402
OUT_DIR = os.path.join(outputs_root(), "case22_material_balance_first")
os.makedirs(OUT_DIR, exist_ok=True)

# ================= Configurable parameters (edit only this block to reuse) =================
COMPS = ("METHANOL", "WATER")
FEED_KGH = {"METHANOL": 5000.0, "WATER": 5000.0}     # 10 000 kg/h, 50 wt% methanol
X_TOP = 0.995                                         # target top mass fraction of methanol
COLUMN = {
    "name": "B1", "nstage": 20, "feed_stage": 10,
    "pres": 1.01325,            # atm (MET)
    "condenser": "TOTAL",
    "basis_D": 156.0,           # kmol/h -- MUST stay below D_max (see Part A)
    "basis_RR": 2.0,
}
FEED_COND = {"T": 298.15, "P": 1.01325}               # K / atm (MET -- not degC!, §1.6)
PROPSET = "NRTL"

# A crude order-of-magnitude energy flag ONLY (§43.0.3): methanol ΔHvap ≈ 1100 kJ/kg at 1 atm.
# Used to shout if the engine is an order of magnitude away; NEVER reported as "the duty".
DHVAP_KJ_PER_KG = {"METHANOL": 1100.0, "WATER": 2260.0}


# ==========================================================================================
# Part A — 物料衡算 (mass balance only).  No Aspen, no COM, no temperatures, no duties.
# ==========================================================================================
def part_a(verbose=True):
    pre = {}
    feed_mol = to_kmolh(FEED_KGH)
    if verbose:
        print("=" * 78)
        print("PART A — 物料衡算 / MATERIAL BALANCE PRE-FLIGHT  (no Aspen, no energy balance)")
        print("=" * 78)
        print("feed          %10.3f kg/h  =  %s" % (
            total(FEED_KGH), "  ".join("%s %.3f" % (c, feed_mol[c]) for c in COMPS)) + " kmol/h")
        print("feed mass fr. %s" % {c: round(v, 6) for c, v in mass_frac(FEED_KGH).items()})

    # (1) the feasibility corner -- the single most useful number in the whole pre-flight
    corner = recovery_corner(FEED_KGH, "METHANOL", X_TOP)
    pre["D_max_kgh"] = corner["kgh"]
    pre["D_max_kmolh"] = corner["kmolh"]
    feasible = COLUMN["basis_D"] < corner["kmolh"]
    if verbose:
        print("\n[1] recovery corner  D_max = F*z_L/xD = %.2f kg/h = %.2f kmol/h" % (
            corner["kgh"], corner["kmolh"]))
        print("    BASIS_D = %.1f kmol/h  ->  %s   (above D_max the purity is algebraically"
              % (COLUMN["basis_D"], "OK, below the corner" if feasible else "INFEASIBLE")
              + " pinned; no manipulated variable can fix it, §43.5.4)")
    if not feasible:
        raise SystemExit("PRE-FLIGHT REJECTED: BASIS_D >= D_max -- stop before spending a Run2()")

    # (2) the split, from the two equations (purity + pinned molar rate)
    sp = split_from_top_rate(FEED_KGH, COLUMN["basis_D"], "METHANOL", X_TOP)
    D, B = sp["D"], sp["B"]
    pre["streams"] = {"FEED": dict(FEED_KGH), "D": D, "B": B}
    pre["recovery_light"] = sp["recovery_light"]
    if verbose:
        print("\n[2] split at pinned D = %.1f kmol/h and w_top = %.3f:" % (COLUMN["basis_D"], X_TOP))
        print(stream_table({"FEED": FEED_KGH, "D": D, "B": B}))
        print("    methanol recovery to the distillate = %.6f" % sp["recovery_light"])
        print("    B in kmol/h = %s" % {c: round(v, 3) for c, v in to_kmolh(B).items()})

    # (3) closure -- print the residual; a pre-flight that never printed one is not a pre-flight
    cl = closure([FEED_KGH], [D, B], list(COMPS))
    pre["closure"] = cl
    if verbose:
        print("\n[3] closure  in %.3f kg/h   out %.3f kg/h   abs %.3e   rel %.3e   -> %s" % (
            cl["in"], cl["out"], cl["abs"], cl["rel"], "CLOSED" if cl["ok"] else "NOT CLOSED"))
    if not cl["ok"]:
        raise SystemExit("PRE-FLIGHT REJECTED: mass balance does not close -- fix the algebra first")

    # (4) DOF check, stated as text: a 2-product column needs exactly 2 specs.
    #     Here they are BASIS_D and BASIS_RR (NSTAGE / feed stage are design choices, not specs).
    if verbose:
        print("\n[4] DOF: 1 column x 2 specs = 2.  Specs chosen: BASIS_D + BASIS_RR. "
              "DO NOT also pin BASIS_B (over-specified -> MASS IMBALANCE, §43.8.3)")

    # (5) recycle demo, mass only -- the value Aspen's tear stream wants as an initial guess (§33)
    #     A purge-less loop with 90 % recovery per pass: m <- 0.9*m + fresh.  Converges, but shows
    #     how many passes the loop needs; a *growing* trace would mean the loop is infeasible.
    fp = recycle_fixed_point(lambda m: 0.9 * m + 100.0, 0.0, tol=1e-9, maxit=200)
    pre["recycle_example"] = {"steady_kgh": fp["value"], "iters": fp["iters"],
                              "converged": fp["converged"]}
    if verbose:
        print("\n[5] recycle fixed point (mass only, no thermodynamics): "
              "steady %.3f kg/h in %d iterations -- hand this to the tear stream as its "
              "initial estimate (§33); a zero guess collapses the tear (§30)" % (
                  fp["value"], fp["iters"]))

    if verbose:
        print("\nPART A deliverable: mass flows, closure, D_max, DOF, recycle steady state.")
        print("PART A deliberately produced NO duty, NO temperature, NO work.  "
              "Those come from Aspen in Part C.")
    return pre


# ==========================================================================================
# Part B — build the flowsheet and run it.  Compare MASS against Part A.
# ==========================================================================================
def part_b(pre):
    import pythoncom
    from common_aspen import connect, setval, getval, table_fill, run_and_wait

    print("\n" + "=" * 78)
    print("PART B — build + run the flowsheet in Aspen Plus (mass compared against Part A)")
    print("=" * 78)
    pythoncom.CoInitialize()
    app = connect()
    tree = app.Tree
    out = {}
    try:
        setval(tree, r"\Data\Setup\Global\Input\INSET", "MET")      # K / atm / kmol/h
        setval(tree, r"\Data\Properties\Specifications\Input\GOPSETNAME", PROPSET)
        table_fill(tree.FindNode(r"\Data\Components\Specifications\Input\TYPE").Elements, COMPS)

        for s in ("FEED", "D", "B"):
            tree.FindNode(r"\Data\Streams").Elements.Add(s + "!MATERIAL")
        b = COLUMN["name"]
        tree.FindNode(r"\Data\Blocks").Elements.Add(b + "!RadFrac")
        tree.FindNode(r"\Data\Blocks\%s\Ports\F(IN)" % b).Elements.Add("FEED")
        tree.FindNode(r"\Data\Blocks\%s\Ports\LD(OUT)" % b).Elements.Add("D")
        tree.FindNode(r"\Data\Blocks\%s\Ports\B(OUT)" % b).Elements.Add("B")

        # feed: per-component kmol/h straight from the Part-A mass balance (§43.3)
        feed_mol = to_kmolh(FEED_KGH)
        setval(tree, r"\Data\Streams\FEED\Input\TEMP\MIXED", FEED_COND["T"])
        setval(tree, r"\Data\Streams\FEED\Input\PRES\MIXED", FEED_COND["P"])
        for c in COMPS:
            setval(tree, r"\Data\Streams\FEED\Input\FLOW\MIXED\%s" % c, feed_mol[c])

        for path, v in [
            (r"\Data\Blocks\%s\Input\NSTAGE" % b, COLUMN["nstage"]),
            (r"\Data\Blocks\%s\Input\CONDENSER" % b, COLUMN["condenser"]),
            (r"\Data\Blocks\%s\Input\FEED_STAGE\FEED" % b, COLUMN["feed_stage"]),
            (r"\Data\Blocks\%s\Input\PRES1" % b, COLUMN["pres"]),
            (r"\Data\Blocks\%s\Input\FLASH_MAXIT" % b, 200),
            (r"\Data\Blocks\%s\Input\FEED_CONVEN\FEED" % b, "ON-STAGE"),
            (r"\Data\Blocks\%s\Input\BASIS_D" % b, COLUMN["basis_D"]),
            (r"\Data\Blocks\%s\Input\BASIS_RR" % b, COLUMN["basis_RR"]),
        ]:
            setval(tree, path, v)

        run_and_wait(app, tree=tree, timeout=400)
        out["BLKSTAT"] = getval(tree, r"\Data\Blocks\%s\Output\BLKSTAT" % b)

        # ---- mass results, converted back to kg/h so the comparison is apples to apples ----
        aspen = {}
        for s in ("FEED", "D", "B"):
            mol = {c: (getval(tree, r"\Data\Streams\%s\Output\MOLEFLOW\MIXED\%s" % (s, c)) or 0.0)
                   for c in COMPS}
            aspen[s] = to_kgh(mol)
            out["%s_kgh" % s] = total(aspen[s])
            out["%s_kmolh" % s] = getval(tree, r"\Data\Streams\%s\Output\MOLEFLMX\MIXED" % s)
            out["w_METHANOL_%s" % s] = getval(
                tree, r"\Data\Streams\%s\Output\MASSFRAC\MIXED\METHANOL" % s)
        out["streams_kgh"] = {k: {c: round(v, 3) for c, v in row.items()} for k, row in aspen.items()}
        print(stream_table(aspen, list(COMPS)))

        # ---- the verdict, in TWO tiers (§43.4) -------------------------------------
        # Tier 1 -- the balance itself: does the engine conserve mass?  Always compare
        #           totals and the closure first; this must hold whatever the purity is.
        out["closure_rel"] = closure([aspen["FEED"]], [aspen["D"], aspen["B"]], list(COMPS))["rel"]
        print("tier 1 (mass conservation)  F vs D+B : rel %.3e  -> %s" % (
            out["closure_rel"], "CLOSED" if out["closure_rel"] <= 1e-6 else "NOT CLOSED"))

        # Tier 2 -- the split: re-close the SAME pure algebra at the purity the engine
        #           actually achieved (still no thermodynamics), then compare component
        #           by component.  A pre-flight pinned at the *target* purity instead
        #           differs on the trace impurity only -- see the note printed below.
        w_ach = out["w_METHANOL_D"]
        d_ach = out["D_kmolh"]
        sp2 = split_from_top_rate(FEED_KGH, d_ach, "METHANOL", w_ach)
        pre2 = {"FEED": dict(FEED_KGH), "D": sp2["D"], "B": sp2["B"]}
        cmp_res = compare_to_preflight(pre2, aspen, list(COMPS), tol=1e-3)
        out["compare_at_achieved_purity"] = cmp_res
        out["w_METHANOL_target"] = X_TOP
        out["target_hit"] = bool(w_ach is not None and w_ach >= X_TOP)
        print("tier 2 (split at the achieved purity w_D = %.6f, D = %.3f kmol/h): verdict=%s  "
              "worst rel dev=%.3e" % (w_ach, d_ach, cmp_res["verdict"], cmp_res["worst_rel_dev"]))
        for name, row in cmp_res["streams"].items():
            print("   %-5s pre %10.3f kg/h   aspen %10.3f kg/h   rel %.3e  %s" % (
                name, row["pre_kgh"], row["aspen_kgh"], row["rel_dev"],
                "ok" if row["ok"] else "MISMATCH"))
        print("target %g wt%% methanol: %s (achieved %.6f)" % (
            X_TOP * 100, "HIT" if out["target_hit"] else "NOT HIT", w_ach))
        # why the *target-pinned* pre-flight differs -- the teaching point of the run
        cmp_target = compare_to_preflight(pre["streams"], aspen, list(COMPS), tol=1e-3)
        out["compare_at_target_purity"] = cmp_target
        print("note: the same pre-flight pinned at the TARGET purity (w_D = %.3f) gives "
              "verdict=%s, worst rel dev=%.3e -- and it is the TRACE component that moves "
              "(water in D: %.3f vs %.3f kg/h).  Totals still agree to %.2e.  That is not a "
              "mass-balance failure: the pre-flight assumed a purity, the engine computed one. "
              "Re-close the algebra at the achieved purity for the apples-to-apples check." % (
                  X_TOP, cmp_target["verdict"], cmp_target["worst_rel_dev"],
                  pre["streams"]["D"]["WATER"], aspen["D"].get("WATER", 0.0),
                  cmp_target["streams"]["D"]["rel_dev"]))
        print("either way: a MASS mismatch that survives tier 1 + tier 2 is a FLOWSHEET bug "
              "(missing stream / mis-connected port / unit silently skipped, BLKSTAT=None, §15) "
              "-- the pre-flight has no property model to be wrong about.")

        # ---- Part C: 能量衡算 comes from Aspen, never from Part A ----
        print("\n" + "=" * 78)
        print("PART C — 能量衡算 / ENERGY BALANCE: read from Aspen (never hand-computed)")
        print("=" * 78)
        qc = getval(tree, r"\Data\Blocks\%s\Output\COND_DUTY" % b)     # cal/s
        qr = getval(tree, r"\Data\Blocks\%s\Output\REB_DUTY" % b)      # cal/s
        out["COND_DUTY_cal_s"] = qc
        out["REB_DUTY_cal_s"] = qr
        out["COND_DUTY_kW"] = None if qc is None else round(qc * 4.1868 / 1000.0, 3)
        out["REB_DUTY_kW"] = None if qr is None else round(qr * 4.1868 / 1000.0, 3)
        print("COND_DUTY = %s cal/s  = %s kW" % (qc, out["COND_DUTY_kW"]))
        print("REB_DUTY  = %s cal/s  = %s kW" % (qr, out["REB_DUTY_kW"]))
        # order-of-magnitude flag ONLY (§43.0.3) -- a flag, never a correction
        rough = sum(DHVAP_KJ_PER_KG[c] * FEED_KGH[c] for c in COMPS) / 3600.0   # kW, ΔHvap scale
        out["rough_dHvap_scale_kW"] = round(rough, 1)
        flag = "PLAUSIBLE (same order)" if (qr is not None and 0.1 * rough <= out["REB_DUTY_kW"] <= 10 * rough) \
            else "CHECK (order of magnitude away -- investigate the property method / §18)"
        print("rough ΔHvap scale of the whole feed = %.1f kW -> reboiler %s" % (rough, flag))
        print("this number is a REASONABLENESS FLAG ONLY.  Aspen is the authority on energy; "
              "the hand estimate is never reported as 'the duty'.")

        app.SaveAs(os.path.join(OUT_DIR, "case22.apw"))
        try:
            app.Export(1, os.path.join(OUT_DIR, "case22.bkp"))
        except Exception:
            pass
        app.Quit()
    except Exception:
        traceback.print_exc()
        try:
            app.Quit()
        except Exception:
            pass
        return None
    finally:
        pythoncom.CoUninitialize()

    with open(os.path.join(OUT_DIR, "results.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1, default=str)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--preflight-only", action="store_true",
                    help="run Part A only (no COM, no Aspen) -- the stage-1 gate")
    args = ap.parse_args()

    pre = part_a()
    with open(os.path.join(OUT_DIR, "preflight.json"), "w", encoding="utf-8") as f:
        json.dump(pre, f, ensure_ascii=False, indent=1, default=str)

    if args.preflight_only:
        print("\n(--preflight-only: Parts B/C skipped. Stage 1 done; build step is next.)")
        return
    try:
        import win32com.client  # noqa: F401
    except ImportError:
        print("\npywin32 not available -- Parts B/C skipped (Part A stands on its own).")
        return
    part_b(pre)


if __name__ == "__main__":
    main()
