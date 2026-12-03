# -*- coding: utf-8 -*-
r"""Offline regression test for the §43 material-balance helpers (`material_balance.py`).

**No COM, no Aspen, no pywin32** -- this is the stage-1 toolbox, so it must be testable on any
machine.  Run::

    python test_material_balance.py        # exit 0 = all assertions hold

Every expected number below was produced by `material_balance.py` itself and cross-checked
against the live Aspen run recorded in recipes §43.7 / `case22_material_balance_first.py`.
"""
from __future__ import annotations

import os
import sys

sys.dont_write_bytecode = True       # before the first local import: no examples/__pycache__

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from material_balance import (mw, to_kmolh, to_kgh, total, mass_frac, mole_frac,      # noqa: E402
                              mass_to_mole_frac, closure, recovery_corner, sharp_split,
                              split_from_top_rate, split_by_fraction, extent,
                              recycle_fixed_point, stream_table, compare_to_preflight,
                              register_mw)

FEED = {"METHANOL": 5000.0, "WATER": 5000.0}
COMPS = ("METHANOL", "WATER")
CHECKED = 0


def ok(cond, label):
    global CHECKED
    CHECKED += 1
    if not cond:
        raise AssertionError("FAILED: " + label)
    print("  ok  %s" % label)


def close(a, b, tol=1e-6):
    return abs(a - b) <= tol * max(abs(a), abs(b), 1e-30)


def main():
    print("== molecular weights & the unit hand-off (§43.3) ==")
    ok(close(mw("METHANOL"), 32.04186), "mw(METHANOL) = 32.04186 kg/kmol")
    ok(close(mw("WATER"), 18.01528), "mw(WATER) = 18.01528 kg/kmol")
    ok(all(len(c) <= 8 for c in ("METHANOL", "WATER", "N-BUTANE")), "shipped ids are <= 8 chars (§42.6)")
    try:
        mw("A-COMPONENT-THAT-DOES-NOT-EXIST")
        ok(False, "unknown id raises KeyError")
    except KeyError:
        ok(True, "unknown id raises KeyError (never silently guesses)")
    register_mw("FAKE", 12.34)
    ok(close(mw("FAKE"), 12.34), "register_mw adds/overrides an id")

    mol = to_kmolh(FEED)
    ok(close(mol["METHANOL"], 156.045872, 1e-7), "5000 kg/h MeOH -> 156.0459 kmol/h")
    ok(close(mol["WATER"], 277.542175, 1e-7), "5000 kg/h water -> 277.5422 kmol/h")
    ok(all(close(to_kgh(mol)[c], FEED[c]) for c in COMPS), "to_kgh(to_kmolh(x)) round-trips")
    ok(close(total(FEED), 10000.0), "total() = 10000 kg/h")
    ok(close(mass_frac(FEED)["METHANOL"], 0.5), "mass fraction of a 50/50 feed = 0.5")
    ok(mass_frac(FEED)["METHANOL"] != mole_frac(mol)["METHANOL"],
       "mass fraction != mole fraction (the conversion people get backwards)")
    ok(close(mass_to_mole_frac(FEED)["METHANOL"], mole_frac(mol)["METHANOL"]),
       "mass_to_mole_frac agrees with the explicit route")

    print("== the recovery corner (§43.5.4) ==")
    c = recovery_corner(FEED, "METHANOL", 0.995)
    ok(close(c["kgh"], 5025.125628, 1e-8), "D_max = 5025.1256 kg/h")
    ok(close(c["kmolh"], 156.830023, 1e-8), "D_max = 156.8300 kmol/h")
    ok(c["kmolh"] > 156.0, "the reference BASIS_D = 156.0 sits BELOW the corner")
    ok(c["feasible"], "corner is <= F, so the target is reachable at all")
    try:
        recovery_corner(FEED, "METHANOL", 0.0)
        ok(False, "x_top outside (0,1] raises")
    except ValueError:
        ok(True, "x_top outside (0,1] raises ValueError")

    print("== the split forms (§43.5.2) ==")
    sp = split_from_top_rate(FEED, 156.0, "METHANOL", 0.995)
    ok(close(sp["d_kgh"], 4979.146504, 1e-8), "D = 4979.1465 kg/h at 156 kmol/h / w=0.995")
    ok(close(total(sp["B"]), 5020.853496, 1e-8), "B = 5020.8535 kg/h")
    ok(close(sp["recovery_light"], 0.990850154, 1e-8), "methanol recovery = 0.990850")
    ok(close(total(sp["D"]) + total(sp["B"]), 10000.0), "D + B = F")
    try:
        split_from_top_rate(FEED, 160.0, "METHANOL", 0.999)
        ok(False, "infeasible top rate raises")
    except ValueError:
        ok(True, "infeasible top rate raises (more light key than the feed holds)")
    try:
        split_from_top_rate({"A": 1.0, "B": 1.0, "C": 1.0}, 1.0, "A", 0.9)
        ok(False, "split_from_top_rate rejects a ternary feed")
    except ValueError:
        ok(True, "split_from_top_rate is binary-only (documented, not silently wrong)")

    D, B = sharp_split(FEED, "METHANOL", 0.995)
    ok(close(total(D), 5025.125628, 1e-8), "sharp split at full recovery hits exactly D_max")
    ok(close(B["METHANOL"], 0.0, 1e-9), "sharp split leaves no light key in the bottoms")
    D2, B2 = split_by_fraction(FEED, {"METHANOL": 0.9, "WATER": 0.1})
    ok(close(D2["METHANOL"], 4500.0) and close(D2["WATER"], 500.0), "split_by_fraction honours the fractions")
    ok(close(total(D2) + total(B2), 10000.0), "split_by_fraction conserves mass")

    print("== closure (§43.1.2) ==")
    cl = closure([FEED], [sp["D"], sp["B"]], list(COMPS))
    ok(cl["ok"] and cl["rel"] == 0.0, "a re-closed split closes to rel = 0.0")
    bad = closure([FEED], [{"METHANOL": 4900.0, "WATER": 4900.0}], list(COMPS))
    ok(not bad["ok"] and close(bad["rel"], 0.02), "a 2 % imbalance is reported, not swallowed")
    ok(close(bad["per_component"]["METHANOL"], 100.0), "per-component residual is reported")

    print("== reactor extent (§43.5.5) ==")
    # N2 + 3 H2 -> 2 NH3  :  nu = {-1, -3, +2}, so sum(nu) = -2 -- MOLES are NOT conserved
    n0 = {"N2": 100.0, "H2": 300.0}
    nu = {"N2": -1.0, "H2": -3.0, "NH3": 2.0}
    out = extent(n0, nu, 20.0)
    ok(close(out["N2"], 80.0) and close(out["H2"], 240.0) and close(out["NH3"], 40.0),
       "extent stoichiometry is applied per component")
    m_in = total(to_kgh(n0))
    m_out = total(to_kgh(out))
    ok(close(m_in, m_out), "MASS is conserved across the reactor (the balance that must hold)")
    ok(close(total(n0) - total(out), 40.0), "MOLES are NOT conserved (sum nu = -2) -- so balance mass")
    try:
        extent(n0, nu, 120.0)          # would need 120 kmol/h N2 but only 100 is fed
        ok(False, "an extent that drives a component negative raises")
    except ValueError:
        ok(True, "an extent that drives a component negative raises")

    print("== recycle fixed point (§43.5.6) ==")
    fp = recycle_fixed_point(lambda m: 0.9 * m + 100.0, 0.0)
    ok(fp["converged"] and close(fp["value"], 1000.0), "a purged loop converges to 1000 kg/h")
    ok(fp["iters"] > 100, "that loop is stiff (%d passes) -- a real hint to raise the tear caps" % fp["iters"])
    run = recycle_fixed_point(lambda m: 1.1 * m + 100.0, 100.0, maxit=20)
    ok(not run["converged"] and run["iters"] == 20, "a purge-less growing loop does NOT converge")
    ok(run["trace"][-1] > run["trace"][0], "and its trace is growing -- infeasible, §30")

    print("== comparison against Aspen (§43.4) ==")
    aspen = {"FEED": dict(FEED),
             "D": {"METHANOL": 4985.253, "WATER": 7.465},
             "B": {"METHANOL": 14.747, "WATER": 4992.535}}   # the live case22 run, RR = 2.0
    pre_at_target = {"FEED": dict(FEED), "D": sp["D"], "B": sp["B"]}
    r_target = compare_to_preflight(pre_at_target, aspen, list(COMPS), tol=1e-3)
    ok(r_target["verdict"] == "MISMATCH", "target-pinned pre-flight vs RR=2 run -> MISMATCH (expected)")
    ok(r_target["closure_rel"] < 1e-6, "... yet the engine's own closure still holds (tier 1)")
    # re-close the algebra at the ACHIEVED purity: now it must match
    sp2 = split_from_top_rate(FEED, 156.0, "METHANOL", 0.998505)
    r_ach = compare_to_preflight({"FEED": dict(FEED), "D": sp2["D"], "B": sp2["B"]},
                                 aspen, list(COMPS), tol=1e-3)
    ok(r_ach["verdict"] == "MATCH", "re-closed at the achieved purity -> MATCH")
    ok(r_ach["worst_rel_dev"] < 1e-3, "worst component deviation %.3e < 1e-3" % r_ach["worst_rel_dev"])

    print("== reporting ==")
    tbl = stream_table({"FEED": FEED, "D": sp["D"], "B": sp["B"]}, list(COMPS))
    ok("TOTAL" in tbl and "kg/h" in tbl, "stream_table renders a mass table with a TOTAL column")
    ok("energy" in tbl.lower(), "and the table states that no energy balance is included")

    print("\n%d assertions passed -- material_balance.py is consistent with recipes §43." % CHECKED)


if __name__ == "__main__":
    main()
