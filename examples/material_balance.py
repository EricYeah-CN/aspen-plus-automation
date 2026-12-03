# -*- coding: utf-8 -*-
r"""Pure-Python material-balance helpers for the v3.9.0 material-balance methodology (recipes §43, optional).

**No COM, no Aspen, no third-party imports** -- this module is the stage-1 toolbox: it must run
on any machine, before a flowsheet exists, and be unit-testable offline
(`test_material_balance.py`).

The rule it implements:

    1. 物料衡算 (material balance)   <- THIS MODULE.  Mass only.  No energy balance at all.
    2. build the flowsheet + run    <- Aspen Plus via COM (recipes §1-§8)
    3. 能量衡算 (energy balance)     <- READ IT FROM ASPEN (QNET / COND_DUTY / REB_DUTY / BRAKE)

Molecular weights are kg/kmol.  Only ids of <= 8 characters are listed, because that is the
component-id cap Aspen's COM input enforces (recipes §42.6); unknown ids raise rather than guess.

Usage::

    from material_balance import (to_kmolh, sharp_split, recovery_corner,
                                  closure, stream_table, compare_to_preflight)

    feed = {"METHANOL": 5000.0, "WATER": 5000.0}          # kg/h
    dmax = recovery_corner(feed, "METHANOL", 0.995)       # 5025.1 kg/h  <-- keep BASIS_D below it
    D, B = sharp_split(feed, "METHANOL", 0.995)           # mass dicts
    print(stream_table({"FEED": feed, "D": D, "B": B}))
    print(closure([feed], [D, B]))                        # {'rel': 0.0, ...}
"""
from __future__ import annotations

import sys as _sys
_sys.dont_write_bytecode = True      # never leave examples/__pycache__ behind (.pyc is not
                                     # a packageable file type) -- see _paths.py
del _sys

# --------------------------------------------------------------------------------------
# Molecular weights, kg/kmol.  Aspen databank values; ids are <= 8 chars by construction.
# --------------------------------------------------------------------------------------
MW = {
    # permanent gases / inorganics
    "H2": 2.01588, "N2": 28.01340, "O2": 31.99880, "CO2": 44.00950, "CO": 28.01010,
    "H2O": 18.01528, "WATER": 18.01528, "NH3": 17.03052, "AMMONIA": 17.03052,
    "HCL": 36.46094, "H2S": 34.08088, "SO2": 64.06380, "SO3": 80.06320, "NO": 30.00610,
    "NO2": 46.00550, "H2SO4": 98.07848, "NAOH": 39.99711, "NACL": 58.44277,
    "H3PO4": 97.99518, "CACO3": 100.08690, "CAO": 56.07740,
    # light hydrocarbons
    "METHANE": 16.04246, "ETHANE": 30.06904, "PROPANE": 44.09562, "N-BUTANE": 58.12320,
    "N-PENTAN": 72.15028, "PENTANE": 72.15028, "HEXANE": 86.17776, "HEPTANE": 100.20490,
    "OCTANE": 114.23140, "NONANE": 128.25810, "ETHYLENE": 28.05376, "PROPYLEN": 42.08088,
    "BUTENE": 56.10632, "ACETYLE": 26.03728,
    # organics / solvents
    "METHANOL": 32.04186, "ETHANOL": 46.06844, "PROPANOL": 60.09502, "IPA": 60.09502,
    "BUTANOL": 74.12160, "GLYCOL": 62.06780, "GLYCEROL": 92.09382, "ACETONE": 58.07914,
    "ACETIC": 60.05200, "FORMIC": 46.02536, "BENZENE": 78.11360, "TOLUENE": 92.14180,
    "O-XYLENE": 106.16700, "P-XYLENE": 106.16700, "M-XYLENE": 106.16700,
    "STYRENE": 104.15280, "EB": 106.16700, "CUMENE": 120.19420, "PHENOL": 94.11320,
    "CHCL3": 119.37764, "CCl4": 153.82270, "DCM": 84.93260, "TCE": 131.38850,
    "THF": 72.10572, "DMF": 73.09384, "NMP": 99.13360, "DMSO": 78.13300,
    "HEXANOL": 102.17480, "CYCLOHEX": 84.16140, "CYCLOHXA": 84.16140,
    "DME": 46.06844, "MTBE": 88.14860, "ETBE": 102.17700, "PO": 58.07914,
}

_EXTRA_MW = {}


def register_mw(cid, value):
    """Add / override a molecular weight (kg/kmol).  Use for ids outside the shipped table."""
    _EXTRA_MW[str(cid).upper()] = float(value)


def mw(cid):
    """Molecular weight kg/kmol.  Raises KeyError with a hint -- never silently guesses."""
    key = str(cid).upper()
    if key in _EXTRA_MW:
        return _EXTRA_MW[key]
    if key in MW:
        return MW[key]
    raise KeyError(
        "unknown molecular weight for %r -- add it with register_mw(%r, <kg/kmol>) "
        "(Aspen's own value is readable from the run results; see recipes §43.6)" % (cid, cid))


# --------------------------------------------------------------------------------------
# Unit hand-off: stage 1 speaks kg/h, Aspen's MET input nodes speak kmol/h (§1.6 / §43.3)
# --------------------------------------------------------------------------------------
def to_kmolh(mass_kgh):
    """{cid: kg/h} -> {cid: kmol/h}."""
    return {c: m / mw(c) for c, m in mass_kgh.items()}


def to_kgh(mole_kmolh):
    """{cid: kmol/h} -> {cid: kg/h}."""
    return {c: n * mw(c) for c, n in mole_kmolh.items()}


def total(flows):
    return float(sum(flows.values()))


def mass_frac(mass_kgh):
    t = total(mass_kgh)
    return {} if t == 0 else {c: m / t for c, m in mass_kgh.items()}


def mole_frac(mole_kmolh):
    t = total(mole_kmolh)
    return {} if t == 0 else {c: n / t for c, n in mole_kmolh.items()}


def mass_to_mole_frac(mass_kgh):
    """Mass fractions -> mole fractions (the conversion people get backwards)."""
    return mole_frac(to_kmolh(mass_kgh))


# --------------------------------------------------------------------------------------
# Closure / comparison  (§43.4)
# --------------------------------------------------------------------------------------
def _union(rows):
    out = []
    for r in rows:
        for c in r:
            if c not in out:
                out.append(c)
    return out


def closure(streams_in, streams_out, comps=None, rel_tol=1e-9):
    """Mass closure: per-component and overall **relative** residual.

    `streams_in` / `streams_out` are lists of {cid: kg/h}.  Returns
    {'per_component': {...abs residual...}, 'in': kg/h, 'out': kg/h,
     'abs': kg/h, 'rel': -, 'ok': bool}.
    """
    comps = comps or _union(list(streams_in) + list(streams_out))
    sin = {c: sum(s.get(c, 0.0) for s in streams_in) for c in comps}
    sout = {c: sum(s.get(c, 0.0) for s in streams_out) for c in comps}
    per = {c: sin[c] - sout[c] for c in comps}
    tin, tout = total(sin), total(sout)
    denom = max(abs(tin), abs(tout), 1e-30)
    return {
        "per_component": per,
        "in": tin, "out": tout,
        "abs": tin - tout,
        "rel": abs(tin - tout) / denom,
        "ok": abs(tin - tout) / denom <= rel_tol and all(abs(v) / denom <= rel_tol for v in per.values()),
    }


def compare_to_preflight(pre, aspen, comps=None, tol=1e-3, per_stream=False):
    """Compare Aspen's post-run mass flows against the stage-1 pre-flight (§43.4).

    `pre` / `aspen` are {stream_name: {cid: kg/h}}.  Verdict 'MATCH' means every shared
    stream agrees within `tol` (relative); a mismatch is a **flowsheet** problem, not an
    algebra problem -- the pre-flight has no property model to be wrong about.
    """
    comps = comps or _union(list(pre.values()) + list(aspen.values()))
    rows, worst = {}, 0.0
    for name in pre:
        if name not in aspen:
            rows[name] = {"status": "MISSING_IN_ASPEN"}
            continue
        a, p = aspen[name], pre[name]
        ta, tp = total(a), total(p)
        denom = max(abs(tp), 1e-30)
        dev = abs(ta - tp) / denom
        per_c = {c: (a.get(c, 0.0) - p.get(c, 0.0)) / max(abs(p.get(c, 0.0)), 1e-30) for c in comps}
        worst = max(worst, dev, max(abs(v) for v in per_c.values()))
        rec = {"pre_kgh": tp, "aspen_kgh": ta, "rel_dev": dev, "ok": dev <= tol}
        if per_stream:
            rec["per_component_rel"] = per_c
        rows[name] = rec
    allin = closure(list(pre.values()), [v for k, v in aspen.items() if k in pre], comps)
    return {
        "streams": rows,
        "worst_rel_dev": worst,
        "closure_rel": allin["rel"],
        "verdict": "MATCH" if (worst <= tol and all(r.get("ok", False) for r in rows.values())) else "MISMATCH",
        "tol": tol,
    }


# --------------------------------------------------------------------------------------
# The closed forms (§43.5)
# --------------------------------------------------------------------------------------
def recovery_corner(feed_kgh, light, x_top):
    """§43.5.4 -- D_max: the distillate/top rate at which the light key is exhausted.

    `D_max = F * z_light / x_top`.  Above it the purity is algebraically pinned and no
    manipulated variable can recover it (measured: xD moved 1.0e-5 over D 150->156 kmol/h
    vs 6.3e-3 over RR 1.2->3.2 on the methanol-water reference duty).
    Returns {'kgh':..., 'kmolh':..., 'w_top':..., 'feed_light_kgh':...}.
    """
    if not 0 < x_top <= 1:
        raise ValueError("x_top must be in (0, 1]")
    light_kgh = feed_kgh.get(light, 0.0)
    d = light_kgh / x_top
    return {"kgh": d, "kmolh": d / mw(light), "w_top": x_top,
            "feed_light_kgh": light_kgh, "feasible": d <= total(feed_kgh)}


def sharp_split(feed_kgh, light, x_top=None, recovery=1.0, heavies=None):
    """§43.5.2 -- two-product split from the light-key recovery and top purity.

    If `x_top` is None it is implied by full recovery of the light key with all heavies
    to the bottoms (perfect split).  Returns (D, B) as {cid: kg/h}.
    """
    light_kgh = feed_kgh.get(light, 0.0)
    to_top = recovery * light_kgh
    if x_top is None:
        x_top = 1.0
    d = to_top / x_top
    if d > total(feed_kgh):
        raise ValueError(
            "infeasible: needs D = %.3f kg/h > F = %.3f kg/h (recovery corner, §43.5.4)"
            % (d, total(feed_kgh)))
    heavies = heavies or [c for c in feed_kgh if c != light]
    d_water = d - to_top                       # non-light carry-over to the top
    heavy_tot = sum(feed_kgh.get(c, 0.0) for c in heavies)
    if heavy_tot <= 0:
        D = {light: d}
        B = {c: feed_kgh.get(c, 0.0) - D.get(c, 0.0) for c in feed_kgh}
        return D, B
    scale = d_water / heavy_tot
    if scale > 1.0:
        raise ValueError("infeasible: x_top = %g needs more heavy key overhead than the feed holds" % x_top)
    D = {light: to_top}
    for c in heavies:
        D[c] = feed_kgh.get(c, 0.0) * scale
    B = {c: feed_kgh.get(c, 0.0) - D.get(c, 0.0) for c in feed_kgh}
    return D, B


def split_from_top_rate(feed_kgh, d_kmolh, light, x_top):
    """§43.5.2 (binary form) -- pin the top *molar* rate and the top purity, solve the split.

    This is the form the reference column actually runs: `BASIS_D = 156.0 kmol/h` is fixed and
    the Design Spec drives RR to reach `w = 0.995`, so the flows are known from the balance
    alone.  Two equations (mass fraction + molar rate), two unknowns -- binary feed only.
    Returns {'D': {cid: kg/h}, 'B': {...}, 'recovery_light':..., 'd_kgh':...}.
    """
    comps = list(feed_kgh)
    heavies = [c for c in comps if c != light]
    if len(heavies) != 1:
        raise ValueError("split_from_top_rate is the binary form; use sharp_split for n-ary feeds")
    h = heavies[0]
    # xD*D/MW_L + (1-xD)*D/MW_H = D_kmol/h
    d_kgh = d_kmolh / (x_top / mw(light) + (1 - x_top) / mw(h))
    D = {light: x_top * d_kgh, h: (1 - x_top) * d_kgh}
    if any(D[c] > feed_kgh.get(c, 0.0) + 1e-9 for c in comps):
        raise ValueError("infeasible: the requested top rate/purity needs more %s than the feed holds" % light)
    B = {c: feed_kgh.get(c, 0.0) - D[c] for c in comps}
    return {"D": D, "B": B, "d_kgh": d_kgh,
            "recovery_light": D[light] / feed_kgh.get(light, 0.0) if feed_kgh.get(light) else 0.0}


def split_by_fraction(feed_kgh, frac_to_top):
    """Generic splitter: `frac_to_top` is {cid: fraction (0..1) going to the top outlet}."""
    D = {c: feed_kgh.get(c, 0.0) * frac_to_top.get(c, 0.0) for c in feed_kgh}
    B = {c: feed_kgh.get(c, 0.0) - D[c] for c in feed_kgh}
    return D, B


def extent(n0_kmolh, nu, xi):
    """§43.5.5 -- reactor outlet from reaction extent: n_i = n_i0 + nu_i * xi.

    Moles are NOT conserved when sum(nu) != 0 -- balance mass, then convert.
    """
    out = dict(n0_kmolh)
    for c, v in nu.items():
        out[c] = out.get(c, 0.0) + v * xi
    for c, v in list(out.items()):
        if v < -1e-12:
            raise ValueError("extent %.6g drives component %s negative (%.6g kmol/h)" % (xi, c, v))
    return {c: (0.0 if abs(v) < 1e-15 else v) for c, v in out.items()}


def recycle_fixed_point(g, x0, tol=1e-9, maxit=200):
    """§43.5.6 -- mass-only loop steady state: iterate m <- g(m).

    Returns {'value':..., 'iters':..., 'converged': bool, 'rel_step':..., 'trace': [...]}.
    A monotone-but-slow convergence says the loop is stiff (raise the tear caps, §38);
    a growing trace says the loop has no purge and is infeasible (§30).
    """
    x = float(x0)
    trace = [x]
    rel = float("inf")
    for k in range(1, maxit + 1):
        xn = float(g(x))
        denom = max(abs(x), 1e-30)
        rel = abs(xn - x) / denom
        trace.append(xn)
        x = xn
        if rel <= tol:
            return {"value": x, "iters": k, "converged": True, "rel_step": rel, "trace": trace}
    return {"value": x, "iters": maxit, "converged": False, "rel_step": rel, "trace": trace}


# --------------------------------------------------------------------------------------
# Reporting
# --------------------------------------------------------------------------------------
def stream_table(streams, comps=None, unit="kg/h"):
    """Printable mass table -- the §43.1.1 deliverable."""
    comps = comps or _union(list(streams.values()))
    head = ["stream"] + list(comps) + ["TOTAL"]
    lines = ["| " + " | ".join(head) + " |",
             "|" + "|".join(["---"] * len(head)) + "|"]
    for name, row in streams.items():
        tot = total(row)
        lines.append("| " + " | ".join([name] + ["%.3f" % row.get(c, 0.0) for c in comps] + ["%.3f" % tot]) + " |")
    lines.append("")
    lines.append("unit: %s   (material balance only -- no energy balance, recipes §43)" % unit)
    return "\n".join(lines)


if __name__ == "__main__":
    feed = {"METHANOL": 5000.0, "WATER": 5000.0}
    print("feed kmol/h:", {k: round(v, 3) for k, v in to_kmolh(feed).items()})
    print("D_max      :", {k: round(v, 3) for k, v in recovery_corner(feed, "METHANOL", 0.995).items()})
    D, B = sharp_split(feed, "METHANOL", 0.995)
    print(stream_table({"FEED": feed, "D": D, "B": B}))
    print("closure    :", closure([feed], [D, B]))
