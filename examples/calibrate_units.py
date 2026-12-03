# -*- coding: utf-8 -*-
r"""Calibrate the units of block QNET / stream HMX_FLOW under the V11 MET unit set

Experiment: pure water 2000 kg/h, 25C(298.15K) -> Heater 60C(333.15K), 1 atm, no vaporization.
Theoretical power = 2000 x 4.18 x (60-25) / 3600 = 81.28 kW = 292,600 kJ/h
Read the QNET/QCALC/HMX_FLOW differences and compare with the theoretical value to obtain the units.
"""
import os
import sys
import time

import pythoncom
import win32com.client

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
from common_aspen import table_row   # noqa: E402  (v3.7.0 verified writes)


def val(tree, path):
    try:
        n = tree.FindNode(path)
        return n.Value if n is not None else None
    except Exception:
        return None


def setval(tree, path, v):
    n = tree.FindNode(path)
    if n is None:
        raise RuntimeError("NO NODE: " + path)
    n.Value = v


def run_and_wait(app, timeout=400):
    app.Run2()
    t0 = time.time()
    while True:
        try:
            if not app.Engine.IsRunning:
                break
        except Exception:
            break
        if time.time() - t0 > timeout:
            raise RuntimeError("run timeout")
        time.sleep(1)
    time.sleep(2)


def main():
    pythoncom.CoInitialize()
    app = win32com.client.DispatchEx("Apwn.Document")
    app.InitNew()
    app.SuppressDialogs = 1
    tree = app.Tree
    setval(tree, r"\Data\Setup\Global\Input\INSET", "MET")
    setval(tree, r"\Data\Properties\Specifications\Input\GOPSETNAME", "NRTL")

    tbl = tree.FindNode(r"\Data\Components\Specifications\Input\TYPE").Elements
    table_row(tbl, "WATER")   # v3.7.0: verified write (was InsertRow + sleep 0.3 x2)

    tree.FindNode(r"\Data\Streams").Elements.Add("S1!MATERIAL")
    tree.FindNode(r"\Data\Streams").Elements.Add("S2!MATERIAL")
    tree.FindNode(r"\Data\Blocks").Elements.Add("H1!Heater")
    tree.FindNode(r"\Data\Blocks\H1\Ports\F(IN)").Elements.Add("S1")
    tree.FindNode(r"\Data\Blocks\H1\Ports\P(OUT)").Elements.Add("S2")

    setval(tree, r"\Data\Streams\S1\Input\TEMP\MIXED", 298.15)   # 25C
    setval(tree, r"\Data\Streams\S1\Input\PRES\MIXED", 1.01325)  # 1 atm
    setval(tree, r"\Data\Streams\S1\Input\FLOW\MIXED\WATER", round(2000.0 / 18.01528, 3))
    setval(tree, r"\Data\Blocks\H1\Input\TEMP", 333.15)          # 60C
    setval(tree, r"\Data\Blocks\H1\Input\PRES", 1.01325)

    run_and_wait(app)

    qnet = val(tree, r"\Data\Blocks\H1\Output\QNET")
    qcalc = val(tree, r"\Data\Blocks\H1\Output\QCALC")
    tot = val(tree, r"\Data\Blocks\H1\Output\TOT_ENTH_REL")
    hf1 = val(tree, r"\Data\Streams\S1\Output\HMX_FLOW\MIXED")
    hf2 = val(tree, r"\Data\Streams\S2\Output\HMX_FLOW\MIXED")
    hm1 = val(tree, r"\Data\Streams\S1\Output\HMX_MASS\MIXED")
    hm2 = val(tree, r"\Data\Streams\S2\Output\HMX_MASS\MIXED")

    print("=== calibration: pure water 2000kg/h 25C->60C ===")
    print("theory      : 81.28 kW = 292600 kJ/h = 69890 kcal/h = 19414 cal/s")
    print("QNET        =", qnet)
    print("QCALC       =", qcalc)
    print("TOT_ENTH_REL=", tot)
    print("HMX_FLOW d  =", None if (hf1 is None or hf2 is None) else round(hf2 - hf1, 2))
    print("HMX_MASS 1/2=", hm1, hm2, " diff=", None if (hm1 is None or hm2 is None) else round(hm2 - hm1, 4))
    app.Quit()
    pythoncom.CoUninitialize()


if __name__ == "__main__":
    main()
