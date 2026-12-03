# -*- coding: utf-8 -*-
"""
case25_solids_separation.py  --  Aspen Plus Solids SEPARATION models example
=====================================================================
Reproduces the official tutorial "Aspen Plus Getting Started - Modeling Processes
with Solids" session 4 (`Getting Started/Solids/solid4.bkp`) -- a **solids
separation** train built on the **MIXNCPSD** stream class:

    FEED (MIXED: ACETONE 1000 lb/h + NCPSD: POLYMER 100 lb/h, PSD 0-200 um)
      --HCLONE (HyCyc hydrocyclone, liquid-solid)--> ACETONE + TO-CCD
    TO-CCD + WASH-H2O --CCD (counter-current decanter, washing)--> WASH-OUT + SLURRY
    SLURRY + HOT-N2 --DRIER (Mixer)--> TO-CYCL
    TO-CYCL --CYCLONE (gas-solid)--> VENT + POLYMER

------------------------------------------------------------------
Solid SEPARATION vs solid MODEL (classification, from the two study articles)
------------------------------------------------------------------
* **Solids-separation models** (Cyclone / HyCyc / CCD / Filter / CfFilter /
  VScrub / ESP / FabFl / Classifier / Swash): pull the solid OUT of a fluid
  phase (gas-solid or liquid-solid) and do NOT change the solid's own
  properties (PSD is conserved through the split).
* **Solids models** (Crystallizer / Crusher(Mill) / Screen / Dryer / Granulator /
  Fluidbed ...): change the solid itself -- PSD, moisture, crystal size
  (case14_solids_drying_screening.py + recipes §32 cover that family).

------------------------------------------------------------------
Key measured findings (V11.0 real machine; see recipes §32.8/§32.9)
------------------------------------------------------------------
1) **Stream class / substream declarations are bkp-level structure.** The seven
   stream classes and the substream definitions are READ-visible via COM at
   `\\Data\\Setup\\Stream-Class\\Substreams\\Input` (MIXED/CISOLID/NC/NCPSD/CIPSD,
   base TYPE mapping NCPSD->NC, CIPSD->CISOLID, ATTRIBUTES=PSD) and
   `\\Data\\Setup\\Stream-Class\\Stream-Class\\Input` (CONVEN/MIXNC/MIXCISLD/
   MIXNCPSD/MIXCIPSD/MIXCINC/MCINCPSD). Switching a document between them is a
   bkp-surgery job (template replacement), exactly like case14.
2) **Substream-level stream conditions live under a per-substream child of the
   flat node**: `Streams\\<S>\\Input\\TEMP\\<SSID>`, `PRES\\<SSID>`, `TOTAL\\<SSID>`,
   `TOTFLOW\\<SSID>`, `BASIS\\<SSID>`, `MIXED_SPEC\\<SSID>`. The FLAT node itself
   (`Input\\TEMP`) is a collection parent: it reads None and a write raises
   `AE_UNDERSPEC` (com_error -2147352567). Component flows:
   `Input\\FLOW\\<SSID>\\<CID>` (COM-writable).
3) **PSD data is COM-visible but CUMULATIVE**: `Input\\SUBSATT\\#i` holds the
   CUMULATIVE fractions (0,0,0,0,0,0.2,0.5,0.8,1.0 for the bkp interval weights
   0,0,0,0,0,0.2,0.3,0.3,0.2) -- writing interval weights there is a silent trap.
   `LOWER\\#i` / `UPPER\\#i` / `INTERVAL` / `LIMUNITS\\<SSID>` / `PSDID\\<SSID>`
   are also exposed. The mesh itself is safest via the bkp blueprint.
4) **Block scalar parameters ARE COM-writable and LIVE** (measured): writing
   `Blocks\\CYCLONE\\Input\\EFF` (mirrors the bkp `DESIGN EFF`) and
   `Blocks\\HCLONE\\Input\\EFF` changed EVERY outlet stream on the next Run2
   (POLYMER 99.50 -> 87.00 lb/h with EFF 0.999/0.95 -> 0.90/0.80, feed
   unchanged, all blocks still BLKSTAT=0). Same for DIAM_PART / MAX_DIAM /
   OVER / MAX_PDROP / CALC_MODE / METHOD / TYPE, CCD NSTAGE / PRES / MEFF\\1 /
   RATIO\\1 / FEED_STAGE / PROD_STAGE, DRIER PRES.
5) **Results per substream**: `Output\\MASSFLOW\\<SSID>\\<CID>` (and MOLEFLOW /
   MASSFRAC), `Output\\SUBS-ATTR\\<SSID>` (PSD result table), totals at
   `Output\\RES_MASSFLOW` / `RES_TEMP` / `RES_PRES`.
6) **Units are ENG** in this tutorial (IN-UNITS INSET = ENG): TEMP degF, PRES
   psia, mass flow lb/h; PSD particle size in um (`<17> <6>`), MAX-DIAM in ft
   (`<17> <2>`), MAX-PDROP in psi (`<75> <2>`). COM reads/writes use the
   document's own unit set, so no conversion is needed inside one session.
7) **PER_ERROR = 1 here is a benign translator warning, not a failure**: the
   NRTL pure-component parameter DCPLS for ACETONE violates its upper bound
   (0.667E+14 vs 0.1E+10) during input translation. All blocks BLKSTAT=0,
   RSTAT=0, SSTAT=0; ITSTAT=4 = "translation completed WITH warnings".
8) **WET-INLET trap (measured, the instructive failure)**: a gas-solid Cyclone
   needs its inlet's MIXED substream to be vapor-only. Loading more polymer
   (FEED_POLYMER 100 -> 200 lb/h) drags extra wash water through the CCD
   underflow; the N2 can no longer vaporize it all at the mixer outlet and
   CYCLONE drops to **BLKSTAT=2** with
   `BLKMSG: LIQUID EXISTS IN THE MIXED SUBSTREAM OF INLEL STREAM`.
   The block still produces its split and the closure still holds -- BLKSTAT=2
   is "spec failed", not "no output". (In the default case TO-CYCL is fully
   vapor: H2O partial 1.30 psia < vp 1.55 psia at 118.4 degF.)

Verified baseline (default params, ENG): all blocks BLKSTAT=0, run ~11 s
    FEED=1100  ACETONE=839.354417  TO-CCD=260.645583  WASH-OUT=361.840552
    SLURRY=298.805031  TO-CYCL=3298.80503  VENT=3199.3027  POLYMER=99.5023348
Mass closure: ACETONE+TO-CCD=1100=FEED; WASH-OUT+SLURRY=660.646=TO-CCD+WASH-H2O;
TO-CYCL=SLURRY+HOT-N2=3298.805; VENT+POLYMER=3298.805=TO-CYCL.

This script: (1) rebuilds the flowsheet from the embedded base64 blueprint
(data section only -- loads and runs standalone, no .bkp ships in the repo);
(2) runs it and checks against the pinned baseline and the source bkp;
(3) demonstrates a bkp-parameter tweak; (4) demonstrates the COM routes
(substream T/P + component flow writes, block EFF writes) with a live re-run.
Dependencies: pywin32 + the shared helpers (run the managed venv python).
"""
import os
import sys
import time
import base64

sys.dont_write_bytecode = True          # never leave __pycache__ inside the skill
import win32com.client as win32         # noqa: E402
from _paths import outputs_root         # noqa: E402  (stdlib only)
from common_aspen import run_with_watchdog, per_error_lines  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(outputs_root(), "case25_solids_separation")
os.makedirs(OUT_DIR, exist_ok=True)

# The blueprint (data section of the native solid4.bkp, native fixed-width,
# directly InitFromFile-able) embedded as base64 -- the repo ships no .bkp.
# An external copy of the full tutorial file may override it (optional):
BLUEPRINT = os.path.join(HERE, "solids_sep_native.bkp")
BLUEPRINT_B64 = "TU0gIjM3LjAiIEZMQVZPUiAiTk8iIFZFUlNJT04gIjM3LjAiIERBVEVUSU1FICJNb24gTm92IDEyIDIyOjUyOjU3IDIwMTgiIA0KTUFDSElORSAiV0lOLU5UL1ZDIiAgOyANCnN0YXJ0bGlicmFyeQ0KdmVyc2lvbjENCk51bUxpYnMgPSAyDQpCdWlsdC1Jbg0KQUNNIEJ1aWx0LUluDQpOdW1DYXRzID0gMTINCk1peGVycy9TcGxpdHRlcnMNCmFjdGl2ZQ0KU2VwYXJhdG9ycw0KYWN0aXZlDQpFeGNoYW5nZXJzDQphY3RpdmUNCkNvbHVtbnMNCmFjdGl2ZQ0KUmVhY3RvcnMNCmFjdGl2ZQ0KUHJlc3N1cmUgQ2hhbmdlcnMNCmFjdGl2ZQ0KTWFuaXB1bGF0b3JzDQphY3RpdmUNClNvbGlkcw0KYWN0aXZlDQpTb2xpZHMgU2VwYXJhdG9ycw0KYWN0aXZlDQpVc2VyIE1vZGVscw0KYWN0aXZlDQpDb250cm9sbGVycw0KYWN0aXZlDQpCYXRjaCBNb2RlbHMNCmFjdGl2ZQ0KZW5kbGlicmFyeQ0KOyANCjQNCj5WRVJTSU9OIDANCkhDTE9ORQ0KSHlDeWMNCkJ1aWx0LUluDQpIWUNZQw0KPlZFUlNJT04gMA0KQ0NEDQpDQ0QNCkJ1aWx0LUluDQpDQ0QNCj5WRVJTSU9OIDANCkNZQ0xPTkUNCkN5Y2xvbmUNCkJ1aWx0LUluDQpDWUNMT05FDQo+VkVSU0lPTiAwDQpEUklFUg0KTWl4ZXINCkJ1aWx0LUluDQpNSVhFUg0KPyBTRVRVUCBNQUlOID8gXCBUSVRMRSBUSVRMRSA9ICJHRVRUSU5HIFNUQVJURUQgV0lUSCBTT0xJRFMtLVNFU1NJT04gNCIgXCBcIA0KIlJVTi1DTEFTUyIgUlVOLUNMQVNTID0gRkxPV1NIRUVUIFwgXCBTSU1VTEFURSBJTlRFUkFDVElWRSA9IE5PIE1PTEVGTE9XID0gDQpNT0xFRkxPVyBNQVNTRkxPVyA9IE1BU1NGTE9XIFBST1BFUlRJRVMgPSAoICJBTEwtU1VCUyIgKSBURkZGSUxFID0gU09MSURTIFwgPyANClNFVFVQIEdMT0JBTCA/IFwgIklOLVVOSVRTIiBJTlNFVCA9IEVORyBcIFwgIlNUUkVBTS1DTEFTUyIgU0NMQVNTID0gTUlYTkNQU0QgDQpCQVNJUyA9IE1BU1MgXCA/IFNFVFVQIERJQUdOT1NUSUNTID8gXCBURVJNSU5BTCBULVNJTS1MRVZFTCA9IDQgVC1DT05WLUxFVkVMDQogPSA0IFQtQ09TVC1MRVZFTCA9IDQgVC1QUk9QLUxFVkVMID0gNCBULUVDT04tTEVWRUwgPSA0IFQtU1RSTS1MRVZFTCA9IDQgDQpULVNZUy1MRVZFTCA9IDQgXCA/IFNFVFVQICJTSU0tT1BUSU9OUyIgPyA7ICJFTkdfTU9MRSIgOyA/IFNFVFVQICJVTklUUy1TRVQiIA0KTUVUQ0JBUiA/IFwgREVTQ1JJUFRJT04gREVTQ1JJUFRJT04gPSANCiJNZXRyaWMgVW5pdHMgd2l0aCBDLCBCQVIsIE1NS0NBTC9IUiwgYW5kIENVTSIgXCBcIE1NTE9DQUwgXCBcIFVOSVRTRVQgDQpCQVNFU0VUID0gTUVUICggMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDcgNyAzIDMgNSAzIDMgMyA1IDMgNCAzIDMgMyAzIDEgMyAzIDMgNCANCjMgNyAzIDMgMyAxIDEgNCA0IDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDUgMyAzIDMgMyAzIDMgMyAzIDMgMyA0IDMgMyAzIDMgMyAzIA0KMyAzIDMgMyA1IDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgDQozIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzICkgXCANCj8gU0VUVVAgIlVOSVRTLVNFVCIgTUVUQ0tHQ00gPyBcIERFU0NSSVBUSU9OIERFU0NSSVBUSU9OID0gDQoiTWV0cmljIFVuaXRzIHdpdGggQywgS0cvU1FDTSwgTU1LQ0FML0hSLCBhbmQgQ1VNIiBcIFwgTU1MT0NBTCBcIFwgVU5JVFNFVCANCkJBU0VTRVQgPSBNRVQgKCAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgNyA3IDMgMyA1IDMgMyAzIDggMyA0IDMgMyAzIDMgMSAzIDMgMyA0IA0KMyA3IDMgMyAzIDMgMyA0IDQgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgNSAzIDMgMyAzIDMgMyAzIDMgMyAzIDQgMyAzIDMgMyAzIDMgDQozIDMgMyAzIDggMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyANCjMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgKSBcIA0KPyBTRVRVUCAiVU5JVFMtU0VUIiBNRVRTT0xJRCA/IFwgREVTQ1JJUFRJT04gREVTQ1JJUFRJT04gPSANCiJNZXRyaWMgVW5pdHMgZm9yIFNvbGlkIFByb2Nlc3NpbmcgQXBwbGljYXRpb25zIiBcIFwgTU1MT0NBTCBcIFwgVU5JVFNFVCANCkJBU0VTRVQgPSBNRVQgKCAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgNyA3IDMgMyA1IDMgMyAzIDUgMyA0IDMgMyAzIDMgMSAzIDMgMyA0IA0KMyA3IDMgMyAzIDMgMSA0IDQgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgNSAzIDMgMyAzIDMgMyAzIDMgMyAzIDQgMyAzIDMgMyAzIDMgDQozIDMgMyAzIDUgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyANCjMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgKSBcIA0KPyBTRVRVUCAiVU5JVFMtU0VUIiAiU0ktQ0JBUiIgPyBcIERFU0NSSVBUSU9OIERFU0NSSVBUSU9OID0gDQoiSW50ZXJuYXRpb25hbCBTeXN0ZW0gVW5pdHMgd2l0aCBDIGFuZCBCQVIiIFwgXCBNTUxPQ0FMIFwgXCBVTklUU0VUIEJBU0VTRVQgPSANClNJICggMSAxIDEgMSAxIDEgMSAxIDEgMSAxIDEgMSAxIDEgMSAxIDEgMSA1IDEgNCAxIDEgMSAxIDEgMSAxIDEgNCAxIDEgMSAxIDEgDQoxIDEgMSAxIDEgMSAxIDEgMSAxIDEgMSAxIDEgMSAxIDEgMSAxIDEgMSAxIDEgMSAxIDEgMSAxIDEgMSAxIDEgMSAxIDEgMSAxIDQgNSANCjEgMSAxIDEgMSAxIDEgMSAxIDEgMSAxIDEgMSAxIDEgMSAxIDEgMSAxIDEgMSAxIDEgMSAxIDEgMSAxIDEgMSAxIDEgMSAxIDEgMSAxIA0KMSAxIDEgMSAxIDEgMSAxIDEgMSAxIDEgMSAxIDEgMSAxIDEgMSAxIDEgMSAxIDEgMSAxIDEgMSAxIDEgMSAxICkgXCA/IFNFVFVQIA0KIlJVTi1DT05UUk9MIiA/ID8gU0VUVVAgREVTQ1JJUFRJT04gPyBcIERFU0NSSVAgREVTQ1JJUCA9ICggDQoiVGhpcyBleGFtcGxlIGlzIHVzZWQgaW4gY2hhcHRlciA0IG9mICdBc3BlbiBQbHVzIEdldHRpbmcgU3RhcnRlZCAtICIgDQoiTW9kZWxpbmcgUHJvY2Vzc2VzIHdpdGggU29saWRzJy4iICkgXCA/IE9EQVRBQkFOS1MgPyBcIE9EQVRBQkFOS1MgQVVUTy1QQVJBTQ0KID0gWUVTIFwgPyBEQVRBQkFOS1MgPyBcIERBVEFCQU5LUyBGSUxFLVNZTS1OQU0gPSAoICJBUFYxMTAgUFVSRTM3IiANCiJBUFYxMTAgQVFVRU9VUyIgIkFQVjExMCBTT0xJRFMiICJBUFYxMTAgSU5PUkdBTklDIiApIFwgPyBDT01QT05FTlRTIE1BSU4gPyBcIA0KQ09NUE9ORU5UUyBDSUQgPSBIMk8gQU5BTUUgPSBIMk8gT1VUTkFNRSA9IEgyTyBEQk5BTUUxID0gIldBVEVSIiBBTkFNRTEgPSAiSDJPIiANCi8gIENJRCA9IEFDRVRPTkUgQU5BTUUgPSBDM0g2Ty0xIE9VVE5BTUUgPSBBQ0VUT05FIERCTkFNRTEgPSAiQUNFVE9ORSIgQU5BTUUxDQogPSAiQzNINk8tMSIgLyAgQ0lEID0gTjIgQU5BTUUgPSBOMiBPVVROQU1FID0gTjIgREJOQU1FMSA9ICJOSVRST0dFTiIgQU5BTUUxDQogPSAiTjIiIC8gIENJRCA9IFBPTFlNRVIgT1VUTkFNRSA9IFBPTFlNRVIgVFlQRSA9IE5DIFwgXCBOT05DT05WUyBcID8gDQpDT01QT05FTlRTICJBREEvUENTIiAiTEUtUFJPUC1EQVRBIiA/IDsgIkVOR19NQVNTIiA7ID8gQ09NUE9ORU5UUyAiQ09NUC1MSVNUIiANCkdMT0JBTCA/ID8gQ09NUE9ORU5UUyAiVU5JRkFDLUdST1VQIiA/ID8gU09MVkUgPyBcICJSVU4tTU9ERSIgTU9ERSA9IFNJTSBcID8gDQoiRFlOLU9QVElPTlMiID8gPyBGTE9XU0hFRVQgR0xPQkFMID8gXCBCTE9DSyBCTEtJRCA9IEhDTE9ORSBCTEtUWVBFID0gSFlDWUMgDQpNRExUWVBFID0gIkh5Q3ljIiBJTiA9ICggRkVFRCBNMC0xICkgT1VUID0gKCBBQ0VUT05FIE0wLTEgIlRPLUNDRCIgTTEtMiApIFwgXCANCkJMT0NLIEJMS0lEID0gQ0NEIEJMS1RZUEUgPSBDQ0QgTURMVFlQRSA9ICJDQ0QiIElOID0gKCAiVE8tQ0NEIiBNMC0xICJXQVNILUgyTyIgDQpNMS0yICkgT1VUID0gKCAiV0FTSC1PVVQiIE0xLTIgU0xVUlJZIE0wLTEgKSBcIFwgQkxPQ0sgQkxLSUQgPSBDWUNMT05FIA0KQkxLVFlQRSA9IENZQ0xPTkUgTURMVFlQRSA9ICJDeWNsb25lIiBJTiA9ICggIlRPLUNZQ0wiIE0wLTEgKSBPVVQgPSAoIFZFTlQgDQpNMC0xIFBPTFlNRVIgTTEtMiApIFwgXCBCTE9DSyBCTEtJRCA9IERSSUVSIEJMS1RZUEUgPSBNSVhFUiBNRExUWVBFID0gIk1peGVyIiANCklOID0gKCBTTFVSUlkgTTAtMiAiSE9ULU4yIiBNMC0xICkgT1VUID0gKCAiVE8tQ1lDTCIgTTAtMSApIFwgXCAiREVGLVNUUkVBTSIgDQpTQ0xBU1MgPSBNSVhOQ1BTRCBcID8gUFJPUEVSVElFUyBNQUlOID8gXCBHUFJPUEVSVElFUyBHQkFTRU9QU0VUID0gTlJUTCANCkdPUFNFVE5BTUUgPSBOUlRMIFBBUkNPTiA9IC0xIFwgPyBQUk9QRVJUSUVTICJPUFRJT04tU0VUUyIgTlJUTCA/IFwgUEFSQU0gDQpCQVNFID0gTlJUTCBcID8gUFJPUEVSVElFUyAiTkMtUFJPUFMiID8gXCBBVFRSLUNPTVBTIENPTVAgPSBQT0xZTUVSIFRZUEUtTElTVA0KID0gKCBHRU5BTkFMICkgRU5USC1NT0RFTCA9IEVOVEhHRU4gREVOUy1NT0RFTCA9IEROU1RZR0VOIE5UQlNZTSA9IFBPTFlNRVIgXCANCj8gUFJPUEVSVElFUyAiTU9MRUMtU1RSVUNUIiBBQ0VUT05FID8gPyBQUk9QRVJUSUVTICJNT0xFQy1TVFJVQ1QiIEgyTyA/ID8gDQpQUk9QRVJUSUVTICJNT0xFQy1TVFJVQ1QiIE4yID8gPyBQUk9QRVJUSUVTIFBBUkFNRVRFUlMgVU5BUlkgIk5DLVBBUkFNUyIgIlUtMSIgDQo/IDsgIkVOR19NQVNTIiA7IFwgUFJPUC1MSVNUIFBBUkFNTkFNRSA9IEhDR0VOIFVOSVRST1cgPSA0OSBVTklUTEFCRUwgPSANCiJCdHUvbGItUiIgVFVOSVRST1cgPSAyMiBUVU5JVExBQkVMID0gRiBORUwgPSA4MCBcIFwgUFJPUC1MSVNUIFBBUkFNTkFNRSA9IA0KREVOR0VOIFVOSVRST1cgPSAzOCBVTklUTEFCRUwgPSAibGIvY3VmdCIgVFVOSVRST1cgPSAyMiBUVU5JVExBQkVMID0gRiBORUwgPSANCjgwIFwgXCBQVkFMIFBBUkFNTkFNRTIgPSBIQ0dFTiBDSUQgPSBQT0xZTUVSIFZBTCA9ICggMC40NSA8MD4gPDA+ICkgXCBcIFBWQUwgDQpQQVJBTU5BTUUyID0gREVOR0VOIENJRCA9IFBPTFlNRVIgVkFMID0gKCA4MCA8MD4gPDA+ICkgXCA/IFBST1BFUlRJRVMgDQpQQVJBTUVURVJTIEJJTkFSWSBTQ0FMQVIgIk1MUUtJSi0xIiA/IDsgIkVOR19NT0xFIiA7IFwgUFJPUC1MSVNUIFBBUkFNTkFNRSA9IA0KTUxRS0lKIFNFVE5PID0gMSBVTklUUk9XID0gMCBcID8gUFJPUEVSVElFUyBQQVJBTUVURVJTIEJJTkFSWSBTQ0FMQVIgIlJLVEtJSi0xIiANCj8gOyAiRU5HX01PTEUiIDsgXCBQUk9QLUxJU1QgUEFSQU1OQU1FID0gUktUS0lKIFNFVE5PID0gMSBVTklUUk9XID0gMCBcID8gDQpQUk9QRVJUSUVTIFBBUkFNRVRFUlMgQklOQVJZICJULURFUEVOREVOVCIgIkFOREtJSi0xIiA/IDsgIkVOR19NT0xFIiA7IFwgDQpQUk9QLUxJU1QgUEFSQU1OQU1FID0gQU5ES0lKIFNFVE5PID0gMSBVTklUUk9XID0gMCBUVU5JVFJPVyA9IDIyIFRVTklUTEFCRUwNCiA9IEYgTkVMID0gMiBcID8gUFJPUEVSVElFUyBQQVJBTUVURVJTIEJJTkFSWSAiVC1ERVBFTkRFTlQiICJBTkRNSUotMSIgPyA7IA0KIkVOR19NT0xFIiA7IFwgUFJPUC1MSVNUIFBBUkFNTkFNRSA9IEFORE1JSiBTRVROTyA9IDEgVU5JVFJPVyA9IDAgVFVOSVRST1cgPSANCjIyIFRVTklUTEFCRUwgPSBGIE5FTCA9IDIgXCA/IFBST1BFUlRJRVMgUEFSQU1FVEVSUyBCSU5BUlkgIlQtREVQRU5ERU5UIiANCiJIRU5SWS0xIiA/IDsgIkVOR19NQVNTIiA7IFwgUFJPUC1MSVNUIFBBUkFNTkFNRSA9IEhFTlJZIFNFVE5PID0gMSBVTklUUk9XID0gDQoyMCBVTklUTEFCRUwgPSBwc2kgVFVOSVRST1cgPSAyMiBUVU5JVExBQkVMID0gRiBCREJBTksgPSAoICJBUFYxMTAgQklOQVJZIiApIA0KTkVMID0gNyBcID8gUFJPUEVSVElFUyBQQVJBTUVURVJTIEJJTkFSWSAiVC1ERVBFTkRFTlQiICJNVUtJSi0xIiA/IDsgIkVOR19NT0xFIiANCjsgXCBQUk9QLUxJU1QgUEFSQU1OQU1FID0gTVVLSUogU0VUTk8gPSAxIFVOSVRST1cgPSAwIFRVTklUUk9XID0gMjIgDQpUVU5JVExBQkVMID0gRiBORUwgPSA2IFwgPyBQUk9QRVJUSUVTIFBBUkFNRVRFUlMgQklOQVJZICJULURFUEVOREVOVCIgIk1VTElKLTEiIA0KPyA7ICJFTkdfTU9MRSIgOyBcIFBST1AtTElTVCBQQVJBTU5BTUUgPSBNVUxJSiBTRVROTyA9IDEgVU5JVFJPVyA9IDAgVFVOSVRST1cNCiA9IDIyIFRVTklUTEFCRUwgPSBGIE5FTCA9IDExIFwgPyBQUk9QRVJUSUVTIFBBUkFNRVRFUlMgQklOQVJZICJULURFUEVOREVOVCIgDQoiTlJUTC0xIiA/IDsgIkVOR19NQVNTIiA7IFwgUFJPUC1MSVNUIFBBUkFNTkFNRSA9IE5SVEwgU0VUTk8gPSAxIFVOSVRST1cgPSAwIA0KVFVOSVRST1cgPSAyMiBUVU5JVExBQkVMID0gRiBCREJBTksgPSAoICJBUFYxMTAgVkxFLUlHIiAiQVBWMTEwIExMRS1BU1BFTiIgDQoiQVBWMTEwIFZMRS1MSVQiICkgTkVMID0gMTIgRVNUSU1BVEUgPSBOTyBcIFwgQlBWQUwgUEFSQU1OQU1FMiA9IE5SVEwgQ0lEMSA9IA0KSDJPIENJRDIgPSBBQ0VUT05FIFVOSVRST1cyID0gMCBUVU5JVFJPVzIgPSAyMiBUVU5JVExBQkVMMiA9IEYgVkFMMSA9IA0KIkFQVjExMCBWTEUtSUciIFZBTDIgPSAiQVBWMTEwIFZMRS1JRyIgVkFMMyA9ICJBUFYxMTAgVkxFLUlHIiBWQUw0ID0gDQoiQVBWMTEwIFZMRS1JRyIgVkFMNSA9ICJBUFYxMTAgVkxFLUlHIiBWQUw2ID0gIkFQVjExMCBWTEUtSUciIFZBTDcgPSANCiJBUFYxMTAgVkxFLUlHIiBWQUw4ID0gIkFQVjExMCBWTEUtSUciIFZBTDkgPSAiQVBWMTEwIFZMRS1JRyIgVkFMMTAgPSANCiJBUFYxMTAgVkxFLUlHIiBWQUwxMSA9ICJBUFYxMTAgVkxFLUlHIiBWQUwxMiA9ICJBUFYxMTAgVkxFLUlHIiBcID8gDQpQUk9QRVJUSUVTICJBVFRSLUNPTVBTIiA/ID8gUE9MWU1FUlMgPyA/ICJQUk9QLVNFVCIgTUFJTiAiQUxMLVNVQlMiID8gOyANCiJFTkdfTUFTUyIgOyBcIFAxIElEID0gVk9MRkxNWCBcIFwgUDEgSUQgPSBNQVNTVkZSQSBcIFwgUDEgSUQgPSBNQVNTU0ZSQSBcIFwgDQpQMSBJRCA9IFJIT01YIFVOSVRTID0gKCAibGIvY3VmdCIgKSBcIFwgUDEgSUQgPSBNQVNTRkxPVyBcIFwgUDEgSUQgPSBURU1QIFwgXCANClAxIElEID0gUFJFUyBcIFwgUDIgU1VCU1RSRUFNID0gQUxMIFNZU1BSRVMgPSBZRVMgXCBcIERFU0NSSVBUSU9OIERFU0NSSVBUSU9ODQogPSAiRW50aXJlIFN0cmVhbSBGbG93cywgRGVuc2l0eSwgUGhhc2UgRnJhYywgVCwgUCIgXCA/ICJQUk9QLVNFVCIgTUFJTiANCkhYREVTSUdOID8gOyAiRU5HX01BU1MiIDsgXCBQMSBJRCA9IE1BU1NWRlJBIFwgXCBQMSBJRCA9IE1BU1NGTE1YIFVOSVRTID0gKCANCiJrZy9zZWMiICkgXCBcIFAxIElEID0gSE1YIFVOSVRTID0gKCAiSi9rZyIgKSBcIFwgUDEgSUQgPSBSSE9NWCBVTklUUyA9ICggDQoia2cvY3VtIiApIFwgXCBQMSBJRCA9IENQTVggVU5JVFMgPSAoICJKL2tnLUsiICkgXCBcIFAxIElEID0gUENNWCBVTklUUyA9ICggDQoiTi9zcW0iICkgXCBcIFAxIElEID0gTVVNWCBVTklUUyA9ICggIk4tc2VjL3NxbSIgKSBcIFwgUDEgSUQgPSBLTVggVU5JVFMgPSAoIA0KIldhdHQvbS1LIiApIFwgXCBQMSBJRCA9IFNJR01BTVggVU5JVFMgPSAoICJOL20iICkgXCBcIFAxIElEID0gTVdNWCBcIFwgUDIgDQpQSEFTRSA9ICggVCBWIEwgKSBTWVNQUkVTID0gWUVTIFwgXCBERVNDUklQVElPTiBERVNDUklQVElPTiA9IA0KIlRoZXJtYWwgYW5kIFRyYW5zcG9ydCwgZm9yIGhlYXQgZXhjaGFuZ2VyIGRlc2lnbiIgXCA/ICJQUk9QLVNFVCIgTUFJTiANCk1BU1NDT05DID8gOyAiRU5HX01BU1MiIDsgXCBQMSBJRCA9IE1BU1NDT05DIFwgXCBQMiBTVUJTVFJFQU0gPSBBTEwgU1lTUFJFUw0KID0gWUVTIFwgXCBERVNDUklQVElPTiBERVNDUklQVElPTiA9IA0KIk1hc3MgQ29uY2VuIChjb21wb25lbnQgbWFzcy9lbnRpcmUgc3RyZWFtIHZvbHVtZSkiIFwgPyAiUFJPUC1TRVQiIE1BSU4gDQpNT0xFQ09OQyA/IDsgIkVOR19NQVNTIiA7IFwgUDEgSUQgPSBNT0xFQ09OQyBcIFwgUDIgU1VCU1RSRUFNID0gQUxMIFNZU1BSRVMNCiA9IFlFUyBcIFwgREVTQ1JJUFRJT04gREVTQ1JJUFRJT04gPSANCiJNb2xlIENvbmNlbiAoY29tcG9uZW50IG1vbGUvZW50aXJlIHN0cmVhbSB2b2x1bWUpIiBcID8gIlBST1AtU0VUIiBNQUlOIA0KVEhFUk1BTCA/IDsgIkVOR19NQVNTIiA7IFwgUDEgSUQgPSBITVggVU5JVFMgPSAoICJCdHUvbGIiICkgXCBcIFAxIElEID0gQ1BNWCANClVOSVRTID0gKCAiQnR1L2xiLVIiICkgXCBcIFAxIElEID0gS01YIFwgXCBQMiBTVUJTVFJFQU0gPSBNSVhFRCBQSEFTRSA9ICggViBMIA0KKSBTWVNQUkVTID0gWUVTIFwgXCBERVNDUklQVElPTiBERVNDUklQVElPTiA9IA0KIkVudGhhbHB5LCBoZWF0IGNhcGFjaXR5LCBhbmQgdGhlcm1hbCBjb25kdWN0aXZpdHkiIFwgPyAiUFJPUC1TRVQiIE1BSU4gDQpUWFBPUlQgPyA7ICJFTkdfTUFTUyIgOyBcIFAxIElEID0gUkhPTVggVU5JVFMgPSAoICJsYi9jdWZ0IiApIFwgXCBQMSBJRCA9IA0KTVVNWCBcIFwgUDEgSUQgPSBTSUdNQU1YIFwgXCBQMiBTVUJTVFJFQU0gPSBNSVhFRCBQSEFTRSA9ICggViBMICkgU1lTUFJFUyA9IA0KWUVTIFwgXCBERVNDUklQVElPTiBERVNDUklQVElPTiA9ICJEZW5zaXR5LCB2aXNjb3NpdHksIGFuZCBzdXJmYWNlIHRlbnNpb24iIFwgDQo/ICJQUk9QLVNFVCIgTUFJTiBWTEUgPyA7ICJFTkdfTUFTUyIgOyBcIFAxIElEID0gUEhJTVggXCBcIFAxIElEID0gR0FNTUEgXCBcIA0KUDEgSUQgPSBQTCBcIFwgUDIgU1VCU1RSRUFNID0gTUlYRUQgUEhBU0UgPSAoIFYgTCApIFNZU1BSRVMgPSBZRVMgXCBcIA0KREVTQ1JJUFRJT04gREVTQ1JJUFRJT04gPSAiRnVnYWNpdHksIGFjdGl2aXR5LCBhbmQgdmFwb3IgcHJlc3N1cmUiIFwgPyANCiJQUk9QLVNFVCIgTUFJTiBWTExFID8gOyAiRU5HX01BU1MiIDsgXCBQMSBJRCA9IFBISU1YIFwgXCBQMSBJRCA9IEdBTU1BIFwgXCANClAxIElEID0gUEwgXCBcIFAyIFNVQlNUUkVBTSA9IE1JWEVEIFBIQVNFID0gKCBWIEwxIEwyICkgU1lTUFJFUyA9IFlFUyBcIFwgDQpERVNDUklQVElPTiBERVNDUklQVElPTiA9ICJGdWdhY2l0eSwgYWN0aXZpdHksIGFuZCB2YXBvciBwcmVzc3VyZSIgXCA/IA0KIlBST1AtU0VUIiBNQUlOIFZNT0xGTE9XID8gOyAiRU5HX01BU1MiIDsgXCBQMSBJRCA9IE1PTEVGTE9XIFwgXCBQMiBQSEFTRSA9ICggDQpWICkgU1lTUFJFUyA9IFlFUyBcIFwgREVTQ1JJUFRJT04gREVTQ1JJUFRJT04gPSANCiJDb21wb25lbnQgbW9sZSBmbG93cyBpbiB0aGUgdmFwb3IgcGhhc2UiIFwgPyAiUFJPUC1TRVQiIE1BSU4gVk1PTEZSQUMgPyA7IA0KIkVOR19NQVNTIiA7IFwgUDEgSUQgPSBNT0xFRlJBQyBcIFwgUDIgUEhBU0UgPSAoIFYgKSBTWVNQUkVTID0gWUVTIFwgXCANCkRFU0NSSVBUSU9OIERFU0NSSVBUSU9OID0gIkNvbXBvbmVudCBtb2xlIGZyYWN0aW9ucyBpbiB0aGUgdmFwb3IgcGhhc2UiIFwgPyANCiJTVFJFQU0tTkFNRVMiID8gPyAiU1RSRUFNLUdST1VQIiBBbGwgPyBcIERFU0NSSVBUSU9OIERFU0NSSVBUSU9OID0gDQoiQWxsIHN0cmVhbXMiIFwgPyAiU1RSRUFNLUdST1VQIiBCb3VuZGFyeSA/IFwgREVTQ1JJUFRJT04gREVTQ1JJUFRJT04gPSANCiJCb3VuZGFyeSBzdHJlYW1zIiBcID8gIlNUUkVBTS1HUk9VUCIgQ2hhcmdlID8gXCBERVNDUklQVElPTiBERVNDUklQVElPTiA9IA0KIkNoYXJnZSBzdHJlYW1zIiBcID8gIlNUUkVBTS1HUk9VUCIgRmVlZHMgPyBcIERFU0NSSVBUSU9OIERFU0NSSVBUSU9OID0gDQoiRmVlZCBzdHJlYW1zIiBcID8gIlNUUkVBTS1HUk9VUCIgSW5pdGlhbCA/IFwgREVTQ1JJUFRJT04gREVTQ1JJUFRJT04gPSANCiJTdHJlYW1zIHdpdGggdXNlci1zcGVjaWZpZWQgdmFsdWVzIGVudGVyZWQiIFwgPyAiU1RSRUFNLUdST1VQIiBQcm9kdWN0cyA/IFwgDQpERVNDUklQVElPTiBERVNDUklQVElPTiA9ICJQcm9kdWN0IHN0cmVhbXMiIFwgPyAiU1RSRUFNLUdST1VQIiBUZWFycyA/IFwgDQpERVNDUklQVElPTiBERVNDUklQVElPTiA9IA0KIlRlYXIgc3RyZWFtcyBtYW5pcHVsYXRlZCBieSB0aGUgY29udmVyZ2VuY2UgYWxnb3JpdGhtcyIgXCA/IFNUUkVBTSBNQVRFUklBTCANCkZFRUQgPyA7ICJFTkdfTUFTUyIgOyBcIFNVQlNUUkVBTSBTU0lEID0gTUlYRUQgVEVNUCA9IDkwLjAgPDIyPiA8Mj4gUFJFUyA9IA0KMTYuMCA8MjA+IDwyPiBCQVNJUyA9ICJNQVNTLUZMT1ciIE1JWEVELVNQRUMgPSBUUCBUT1RBTCA9IDEwMDAuIDwtODA+IDwwPiANCkpVTksgPSAxIFwgXCBTVUJTVFJFQU0gU1NJRCA9IE5DUFNEIFRFTVAgPSA5MC4wIDwyMj4gPDI+IFBSRVMgPSAxNi4wIDwyMD4gPDI+IA0KVE9UQUwgPSAxMDAuIDwtODA+IDwwPiBKVU5LID0gMSBcIFwgTU9MRS1GTE9XIFNTSUQxID0gTUlYRUQgQ0lEID0gQUNFVE9ORSANCkZMT1cgPSAxMDAwIDwtODA+IDwyPiAvICBTU0lEMSA9IE5DUFNEIENJRCA9IFBPTFlNRVIgRkxPVyA9IDEwMCA8LTgwPiA8Mj4gXCBcIA0KQ09NUC1BVFRSIENBVFRTVUIgPSBOQ1BTRCBDQVRUQ0lEID0gUE9MWU1FUiBDQVRUUklCVVRFID0gR0VOQU5BTCBFTEVNID0gKCAxMDAgDQo8MD4gPDA+ICkgQVRUT1RBTCA9IDEwMC4gPDA+IDwwPiBcIFwgU1VCUy1BVFRSIFNBVFRTVUIgPSBOQ1BTRCBQU0RJRCA9IFBTRCANCkxJTVVOSVRTID0gbXUgSU5URVJWQUwgPSAoIDEgMiAzIDQgNSA2IDcgOCA5IDEwICkgTE9XRVIgPSAoIDAuMCA8MD4gPDA+IA0KMjAuMDAwMDAgPDA+IDwwPiA0MC4wMDAwMCA8MD4gPDA+IDYwLjAwMDAwIDwwPiA8MD4gODAuMDAwMDAgPDA+IDwwPiAxMDAuMDAwMCANCjwwPiA8MD4gMTIwLjAwMDAgPDA+IDwwPiAxNDAuMDAwMCA8MD4gPDA+IDE2MC4wMDAwIDwwPiA8MD4gMTgwLjAwMDAgPDA+IDwwPiApIA0KVVBQRVIgPSAoIDIwLjAwMDAwIDwwPiA8MD4gNDAuMDAwMDAgPDA+IDwwPiA2MC4wMDAwMCA8MD4gPDA+IDgwLjAwMDAwIDwwPiA8MD4gDQoxMDAuMDAwMCA8MD4gPDA+IDEyMC4wMDAwIDwwPiA8MD4gMTQwLjAwMDAgPDA+IDwwPiAxNjAuMDAwMCA8MD4gPDA+IDE4MC4wMDAwIA0KPDA+IDwwPiAyMDAuMDAwMCA8MD4gPDA+ICkgU1VCU0FUVCA9ICggMCA8MD4gPDA+IDAgPDA+IDwwPiAwIDwwPiA8MD4gMCA8MD4gDQo8MD4gMCA8MD4gPDA+IDAuMiA8MD4gPDA+IDAuMyA8MD4gPDA+IDAuMyA8MD4gPDA+IDAuMiA8MD4gPDA+ICkgXCA/IFNUUkVBTSANCk1BVEVSSUFMICJIT1QtTjIiID8gOyAiRU5HX01BU1MiIDsgXCBTVUJTVFJFQU0gU1NJRCA9IE1JWEVEIFRFTVAgPSAzNTAuMCA8MjI+IA0KPDI+IFBSRVMgPSAxNi4wIDwyMD4gPDI+IEJBU0lTID0gIk1BU1MtRkxPVyIgTUlYRUQtU1BFQyA9IFRQIFRPVEFMID0gMzAwMC4gDQo8LTgwPiA8MD4gSlVOSyA9IDEgXCBcIFNVQlNUUkVBTSBTU0lEID0gTkNQU0QgVE9UQUwgPSAwIDwwPiA8MD4gXCBcIE1PTEUtRkxPVyANClNTSUQxID0gTUlYRUQgQ0lEID0gTjIgRkxPVyA9IDMwMDAgPC04MD4gPDI+IFwgPyBTVFJFQU0gTUFURVJJQUwgIldBU0gtSDJPIiA/IA0KOyAiRU5HX01BU1MiIDsgXCBTVUJTVFJFQU0gU1NJRCA9IE1JWEVEIFRFTVAgPSAyMDAuMCA8MjI+IDwyPiBQUkVTID0gMTYuMCANCjwyMD4gPDI+IEJBU0lTID0gIk1BU1MtRkxPVyIgTUlYRUQtU1BFQyA9IFRQIFRPVEFMID0gNDAwLiA8LTgwPiA8MD4gSlVOSyA9IDEgDQpcIFwgU1VCU1RSRUFNIFNTSUQgPSBOQ1BTRCBUT1RBTCA9IDAgPDA+IDwwPiBcIFwgTU9MRS1GTE9XIFNTSUQxID0gTUlYRUQgQ0lEDQogPSBIMk8gRkxPVyA9IDQwMCA8LTgwPiA8Mj4gXCA/ICJFTy1WQVJTIiA/ID8gQkxPQ0sgTUlYRVIgRFJJRVIgPyA7ICJFTkdfTUFTUyIgDQo7IDsgVFJJQU5HTEUgOyBcIFBBUkFNIFBSRVMgPSAxNS4wIDwyMD4gPDI+IFZJU0lURUQgPSAxIFwgPyBCTE9DSyBDWUNMT05FIA0KQ1lDTE9ORSA/IDsgIkVOR19NQVNTIiA7IDsgSUNPTiA7IFwgUEFSQU0gTU9ERSA9IERFU0lHTiBNT0RFTCA9IENZQ0xPTkUgDQpNRVRIT0QgPSAiTEVJVEgtTElDSFQiIFRZUEUgPSAiU1RBSVJNQU5ELUhFIiBcIFwgREVTSUdOIEVGRiA9IDAuOTk5IDwwPiA8MD4gXCANCj8gQkxPQ0sgSFlDWUMgSENMT05FID8gOyAiRU5HX01BU1MiIDsgOyBJQ09OIDsgXCBQQVJBTSBDQUxDLU1PREUgPSBERVNJR04gDQpNT0RFTCA9IEhZRFJPQ1lDTE9ORSBNRVRIT0QgPSBCUkFETEVZIFRZUEUgPSAiVVNFUi1SQVRJTyIgQ09ORklHLUlOTEVUID0gDQpST1VORCBcIFwgREVTSUdOIEVGRiA9IDAuOTUgPDA+IDwwPiBESUFNLVBBUlQgPSAxMDAgPDE3PiA8Nj4gTUFYLURJQU0gPSAxLjUgDQo8MTc+IDwyPiBNQVgtUERST1AgPSA1LjAgPDc1PiA8Mj4gXCBcIFJBVElPUyBPVkVSID0gMC4zIDwwPiA8MD4gXCA/IEJMT0NLIENDRCANCkNDRCA/IDsgIkVOR19NQVNTIiA7IDsgSUNPTiA7IFwgUEFSQU0gTlNUQUdFID0gMyBQUkVTID0gMTUuMCA8MjA+IDwyPiBOUEhBU0UNCiA9IDEgUEhBU0UgPSBMIFwgXCBGRUVEUyBGRUVELVNJRCA9ICJUTy1DQ0QiIEZFRUQtU1RBR0UgPSAxIEZFRUQtRElSQ09ERSA9IA0KVU5ERVIgLyAgRkVFRC1TSUQgPSAiV0FTSC1IMk8iIEZFRUQtU1RBR0UgPSAzIEZFRUQtRElSQ09ERSA9IE9WRVIgXCBcIA0KUFJPRFVDVFMgUFJPRC1TVFJFQU0gPSAiV0FTSC1PVVQiIFBST0QtU1RBR0UgPSAxIFBST0QtRElSQ09ERSA9IE9WRVIgLyAgDQpQUk9ELVNUUkVBTSA9IFNMVVJSWSBQUk9ELVNUQUdFID0gMyBQUk9ELURJUkNPREUgPSBVTkRFUiBcIFwgTUlYLUVGRiANCk1JWC1TVEFHRSA9IDEgTUVGRiA9IDAuOSA8MD4gPDA+IFwgXCBMUy1SQVRJTyBMUy1TVEFHRSA9IDEgUkFUSU8gPSAyLjAgPDA+IA0KPDA+IFwgPyAiRU8tQ09OVi1PUFRJIiA/IFwgRE1PLVBBUkFNUyBNT0RFID0gREVGQVVMVCBcIFwgRE1PLVBBUkFNUyBNT0RFID0gDQpTSU1VTEFUSU9OIFwgXCBETU8tUEFSQU1TIE1PREUgPSAiUEFSQU1FVEVSLUVTVElNQVRJT04iIFwgXCBETU8tUEFSQU1TIE1PREUNCiA9IFJFQ09OQ0lMSUFUSU9OIFwgXCBETU8tUEFSQU1TIE1PREUgPSBPUFRJTUlaQVRJT04gXCBcIExTU1FQLVBBUkFNUyBNT0RFLUwNCiA9IERFRkFVTFQgXCBcIExTU1FQLVBBUkFNUyBNT0RFLUwgPSBTSU1VTEFUSU9OIFwgXCBMU1NRUC1QQVJBTVMgTU9ERS1MID0gDQoiUEFSQU1FVEVSLUVTVElNQVRJT04iIFwgXCBMU1NRUC1QQVJBTVMgTU9ERS1MID0gUkVDT05DSUxJQVRJT04gXCBcIA0KTFNTUVAtUEFSQU1TIE1PREUtTCA9IE9QVElNSVpBVElPTiBcIFwgTlNPTFZFLVBBUkFNIE5TT0xWRS1NT0RFID0gREVGQVVMVCBcIFwgDQpOU09MVkUtUEFSQU0gTlNPTFZFLU1PREUgPSBTSU1VTEFUSU9OIFwgXCBOU09MVkUtUEFSQU0gTlNPTFZFLU1PREUgPSANCiJQQVJBTUVURVItRVNUSU1BVElPTiIgXCBcIFhTTFAtUEFSQU1TIFhTTFAtTU9ERSA9IERFRkFVTFQgXCBcIFhTTFAtUEFSQU1TIA0KWFNMUC1NT0RFID0gU0lNVUxBVElPTiBcIFwgWFNMUC1QQVJBTVMgWFNMUC1NT0RFID0gIlBBUkFNRVRFUi1FU1RJTUFUSU9OIiBcIFwgDQpYU0xQLVBBUkFNUyBYU0xQLU1PREUgPSBSRUNPTkNJTElBVElPTiBcIFwgWFNMUC1QQVJBTVMgWFNMUC1NT0RFID0gDQpPUFRJTUlaQVRJT04gXCA/IFJFUE9SVCAiQkxPQ0stUkVQT1JUIiA/ID8gUkVQT1JUICJTVFJFQU0tUkVQT1IiID8gXCBPUFRJT05TIA0KTU9MRUZMT1cgPSBNT0xFRkxPVyBNQVNTRkxPVyA9IE1BU1NGTE9XIFBST1BFUlRJRVMgPSAoICJBTEwtU1VCUyIgKSBcIA0KDQo="

# Official source file (optional; comparison skipped when missing)
SOURCE = r"D:\workBuddy-skills\Examples\Getting Started\Solids\solid4.bkp"


def _load_blueprint():
    """Decode the embedded blueprint into latin-1 text (default parameter path)."""
    return base64.b64decode(BLUEPRINT_B64).decode("latin-1")


# ---------- Parameterized blueprint ----------
# All values in the DOCUMENT's own unit set (ENG: degF / psia / lb/h / um / ft).
PARAM_DEFAULT = dict(
    FEED_MIX_T=90.0, FEED_MIX_P=16.0, FEED_ACETONE=1000.0,     # MIXED substream
    FEED_NC_T=90.0, FEED_NC_P=16.0, FEED_POLYMER=100.0,        # NCPSD substream
    N2_T=350.0, N2_FLOW=3000.0,                                # HOT-N2
    H2O_T=200.0, H2O_FLOW=400.0,                               # WASH-H2O
    CYC_EFF=0.999,                                             # Cyclone design efficiency
    HYC_EFF=0.95, HYC_DIAM_PART=100.0, HYC_MAX_DIAM=1.5,       # HyCyc design params
    DRIER_P=15.0, CCD_NSTAGE=3, CCD_MEFF=0.9, CCD_RATIO=2.0,   # Mixer / CCD
)

# Pinned baseline measured on V11.0 (default params) -- the script self-checks
# against these even when the source bkp is absent.
EXPECTED = {
    "FEED": 1100.0, "ACETONE": 839.354417, "TO-CCD": 260.645583,
    "WASH-OUT": 361.840552, "SLURRY": 298.805031, "TO-CYCL": 3298.80503,
    "VENT": 3199.3027, "POLYMER": 99.5023348,
}


def af(x):
    """Number -> Aspen-style string: append .0 to integers; strip trailing zeros, keep leading dot."""
    s = ("%.6f" % x).rstrip("0").rstrip(".")
    if s.startswith("."):
        s = "." + s
    if "." not in s:
        s += ".0"
    return s


# Replacement anchors: each must be a unique fragment within a SINGLE physical
# line (bkp records wrap across CRLF; anchors spanning lines cannot match).
# On the default-value path new==old -> byte-identical to the blueprint.
# (key, old_fragment, [dependent parameter keys], builder(params)->new fragment)
REPL_SPECS = [
    # FEED / MIXED substream: TEMP on line 1, PRES+TOTAL on the continuation line
    ("FEED_MIX_T", "MIXED TEMP = 90.0 <22> <2>", ("FEED_MIX_T",),
     lambda p: "MIXED TEMP = %s <22> <2>" % af(p["FEED_MIX_T"])),
    ("FEED_MIX_P", '16.0 <20> <2> BASIS = "MASS-FLOW" MIXED-SPEC = TP TOTAL = 1000.',
     ("FEED_MIX_P",),
     lambda p: '%s <20> <2> BASIS = "MASS-FLOW" MIXED-SPEC = TP TOTAL = 1000.' % af(p["FEED_MIX_P"])),
    # FEED / NCPSD substream: TEMP+PRES on one line, TOTAL on the next
    ("FEED_NC_TP", "NCPSD TEMP = 90.0 <22> <2> PRES = 16.0 <20> <2>",
     ("FEED_NC_T", "FEED_NC_P"),
     lambda p: "NCPSD TEMP = %s <22> <2> PRES = %s <20> <2>" % (af(p["FEED_NC_T"]), af(p["FEED_NC_P"]))),
    ("FEED_NC_TOTAL", "TOTAL = 100. <-80> <0>", ("FEED_POLYMER",),
     lambda p: "TOTAL = %s <-80> <0>" % af(p["FEED_POLYMER"])),
    # both component flows share one physical line (MIXED ACETONE + NCPSD POLYMER)
    ("FEED_FLOWS", "FLOW = 1000 <-80> <2> /  SSID1 = NCPSD CID = POLYMER FLOW = 100 <-80> <2>",
     ("FEED_ACETONE", "FEED_POLYMER"),
     lambda p: "FLOW = %s <-80> <2> /  SSID1 = NCPSD CID = POLYMER FLOW = %s <-80> <2>"
               % (af(p["FEED_ACETONE"]), af(p["FEED_POLYMER"]))),
    # HOT-N2
    ("N2_T", "TEMP = 350.0 <22>", ("N2_T",),
     lambda p: "TEMP = %s <22>" % af(p["N2_T"])),
    ("N2_TOTAL", "MIXED-SPEC = TP TOTAL = 3000.", ("N2_FLOW",),
     lambda p: "MIXED-SPEC = TP TOTAL = %s." % af(p["N2_FLOW"])),
    ("N2_FLOW", "SSID1 = MIXED CID = N2 FLOW = 3000 <-80> <2>", ("N2_FLOW",),
     lambda p: "SSID1 = MIXED CID = N2 FLOW = %s <-80> <2>" % af(p["N2_FLOW"])),
    # WASH-H2O
    ("H2O_T", "TEMP = 200.0 <22> <2>", ("H2O_T",),
     lambda p: "TEMP = %s <22> <2>" % af(p["H2O_T"])),
    ("H2O_TOTAL", "MIXED-SPEC = TP TOTAL = 400. <-80> <0>", ("H2O_FLOW",),
     lambda p: "MIXED-SPEC = TP TOTAL = %s. <-80> <0>" % af(p["H2O_FLOW"])),
    ("H2O_FLOW", "= H2O FLOW = 400 <-80> <2>", ("H2O_FLOW",),
     lambda p: "= H2O FLOW = %s <-80> <2>" % af(p["H2O_FLOW"])),
    # blocks
    ("DRIER_P", "PARAM PRES = 15.0 <20> <2> VISITED = 1", ("DRIER_P",),
     lambda p: "PARAM PRES = %s <20> <2> VISITED = 1" % af(p["DRIER_P"])),
    ("CYC_EFF", "DESIGN EFF = 0.999 <0> <0>", ("CYC_EFF",),
     lambda p: "DESIGN EFF = %s <0> <0>" % af(p["CYC_EFF"])),
    ("HYC_EFF", "DESIGN EFF = 0.95 <0> <0>", ("HYC_EFF",),
     lambda p: "DESIGN EFF = %s <0> <0>" % af(p["HYC_EFF"])),
    ("HYC_DIAM_PART", "DIAM-PART = 100 <17> <6>", ("HYC_DIAM_PART",),
     lambda p: "DIAM-PART = %s <17> <6>" % af(p["HYC_DIAM_PART"])),
    ("HYC_MAX_DIAM", "MAX-DIAM = 1.5", ("HYC_MAX_DIAM",),
     lambda p: "MAX-DIAM = %s" % af(p["HYC_MAX_DIAM"])),
    ("CCD_NSTAGE", "NSTAGE = 3", ("CCD_NSTAGE",),
     lambda p: "NSTAGE = %s" % af(p["CCD_NSTAGE"])),
    ("CCD_MEFF", "MEFF = 0.9 <0> <0>", ("CCD_MEFF",),
     lambda p: "MEFF = %s <0> <0>" % af(p["CCD_MEFF"])),
    ("CCD_RATIO", "RATIO = 2.0 <0>", ("CCD_RATIO",),
     lambda p: "RATIO = %s <0>" % af(p["CCD_RATIO"])),
]


def build_bkp(params=PARAM_DEFAULT, src=None, out=None):
    """Read the blueprint byte-for-byte, targeted per-parameter .replace(),
    preserving column padding + CRLF byte-for-byte (guaranteed parseable)."""
    raw = _load_blueprint() if src is None else open(src, "rb").read().decode("latin-1")
    for key, old, pkeys, builder in REPL_SPECS:
        assert old in raw, "blueprint anchor missing: %s" % key
        new = old if all(params[k] == PARAM_DEFAULT[k] for k in pkeys) else builder(params)
        raw = raw.replace(old, new, 1)
    data = raw.encode("latin-1")
    if out:
        open(out, "wb").write(data)
        print("wrote %s (%d bytes)" % (out, len(data)))
    return data


# ---------- Load + solve + read results ----------
BLOCKS = ["CYCLONE", "HCLONE", "CCD", "DRIER"]
STREAMS = ["FEED", "HOT-N2", "WASH-H2O", "ACETONE", "TO-CCD", "WASH-OUT",
           "SLURRY", "TO-CYCL", "VENT", "POLYMER"]


def solve(path, com_writes=None, label=""):
    """InitFromFile -> optional COM writes -> Run2 (watchdog) -> read results."""
    app = win32.DispatchEx("Apwn.Document")
    app.SuppressDialogs = 1
    app.InitFromFile(path)
    tree = app.Tree
    if com_writes:
        for nodepath, val in com_writes:
            n = tree.FindNode(nodepath)
            assert n is not None, "COM node missing: %s" % nodepath
            n.Value = val
            print("  COM write %s = %r" % (nodepath, val))
    t0 = time.time()
    run_with_watchdog(app, timeout=600)
    dt = time.time() - t0
    res = {"label": label, "time": dt, "blocks": {}, "streams": {}, "subflows": {}, "psd": {}}
    for b in BLOCKS:
        n = tree.FindNode(r"\Data\Blocks\%s\Output\BLKSTAT" % b)
        res["blocks"][b] = n.Value if n is not None else None
        m = tree.FindNode(r"\Data\Blocks\%s\Output\BLKMSG" % b)
        res["blocks_msg"] = res.get("blocks_msg", {})
        res["blocks_msg"][b] = m.Value if m is not None else None
    for s in STREAMS:
        base = r"\Data\Streams\%s\Output" % s
        d = {}
        for fld in ["RES_MASSFLOW", "RES_TEMP", "RES_PRES"]:
            n = tree.FindNode(base + "\\" + fld)
            d[fld] = n.Value if n is not None else None
        res["streams"][s] = d
        # per-substream component mass flows (solids-aware readback)
        for sub, comps in (("MIXED", ["ACETONE", "N2", "H2O"]), ("NCPSD", ["POLYMER"])):
            row = {}
            for c in comps:
                n = tree.FindNode(base + r"\MASSFLOW\%s\%s" % (sub, c))
                if n is not None and n.Value is not None:
                    row[c] = n.Value
            if row:
                res["subflows"]["%s\\%s" % (s, sub)] = row
    # PSD result table on the solid product stream (SUBS-ATTR\NCPSD)
    n = tree.FindNode(r"\Data\Streams\POLYMER\Output\SUBS-ATTR\NCPSD")
    if n is not None:
        try:
            res["psd"]["POLYMER\\NCPSD"] = [e.Name for e in n.Elements]
        except Exception:
            pass
    res["per_error"] = per_error_lines(tree)
    rs = tree.FindNode(r"\Data\Results Summary\Run-Status\Output")
    if rs is not None:
        for el in rs.Elements:
            if el.Name in ("RSTAT", "SSTAT", "ITSTAT", "CVSTAT", "PER_ERROR"):
                try:
                    res[el.Name] = el.Value
                except Exception:
                    pass
    app.Quit()
    return res


def summarize(r):
    print("\n==== %s ==== (solve %.1fs)" % (r["label"], r["time"]))
    bad = [b for b, v in r["blocks"].items() if v != 0]
    print("BLKSTAT:", r["blocks"], "-> ALL OK" if not bad else "BAD: %s" % bad)
    for b, msg in (r.get("blocks_msg") or {}).items():
        if msg:
            print("  BLKMSG %s: %s" % (b, str(msg).strip()[:160]))
    print("Run-Status: RSTAT=%s SSTAT=%s ITSTAT=%s PER_ERROR=%s"
          % (r.get("RSTAT"), r.get("SSTAT"), r.get("ITSTAT"), r.get("PER_ERROR")))
    if r["per_error"]:
        print("PER_ERROR lines (%d):" % len(r["per_error"]))
        for l in r["per_error"][:8]:
            print("   ", l[:110])
    print("%-10s %14s %10s %10s" % ("STREAM", "MASSFLOW(lb/h)", "T(F)", "P(psia)"))
    for s in STREAMS:
        d = r["streams"][s]
        print("%-10s %14.4f %10.2f %10.3f" % (
            s, d.get("RES_MASSFLOW") or 0, d.get("RES_TEMP") or 0,
            d.get("RES_PRES") if d.get("RES_PRES") is not None else 0))
    if r["subflows"]:
        print("per-substream component mass flows (lb/h):")
        for k in sorted(r["subflows"]):
            print("   %-22s %s" % (k, r["subflows"][k]))
    if r["psd"]:
        print("PSD result table POLYMER\\NCPSD children:", r["psd"]["POLYMER\\NCPSD"])


def check_baseline(r, tol=1e-4):
    ok = True
    for s, v in EXPECTED.items():
        got = r["streams"][s]["RES_MASSFLOW"] or 0
        if abs(got - v) > tol:
            print("  BASELINE MISMATCH %s: got %.6f expect %.6f" % (s, got, v))
            ok = False
    bad = [b for b, v in r["blocks"].items() if v != 0]
    if bad:
        print("  BLOCK FAILURE:", bad)
        ok = False
    print("baseline check:", "MATCH" if ok else "MISMATCH")
    return ok


def compare(a, b):
    print("\n==== COMPARE %s vs %s (mass flows) ====" % (a["label"], b["label"]))
    maxdiff = 0.0
    for s in STREAMS:
        va = a["streams"][s]["RES_MASSFLOW"] or 0
        vb = b["streams"][s]["RES_MASSFLOW"] or 0
        diff = abs(va - vb)
        maxdiff = max(maxdiff, diff)
        print("%-10s  A=%12.4f  B=%12.4f  diff=%9.5f  %s"
              % (s, va, vb, diff, "OK" if diff < 1e-3 else "**DIFF**"))
    print("MAX MASSFLOW DIFF = %.6f -> %s" % (maxdiff, "MATCH" if maxdiff < 1e-3 else "MISMATCH"))
    return maxdiff < 1e-3


def closure(r):
    """Mass-balance closure on the engine results (tier-1 check)."""
    g = lambda s: r["streams"][s]["RES_MASSFLOW"] or 0
    checks = [
        ("HyCyc: ACETONE+TO-CCD == FEED", g("ACETONE") + g("TO-CCD"), g("FEED")),
        ("CCD: WASH-OUT+SLURRY == TO-CCD+WASH-H2O", g("WASH-OUT") + g("SLURRY"), g("TO-CCD") + g("WASH-H2O")),
        ("DRIER: TO-CYCL == SLURRY+HOT-N2", g("TO-CYCL"), g("SLURRY") + g("HOT-N2")),
        ("CYCLONE: VENT+POLYMER == TO-CYCL", g("VENT") + g("POLYMER"), g("TO-CYCL")),
    ]
    ok = True
    for name, lhs, rhs in checks:
        rel = abs(lhs - rhs) / max(abs(rhs), 1e-12)
        print("  %-42s %12.4f vs %12.4f  rel=%.2e %s" % (name, lhs, rhs, rel, "OK" if rel < 1e-6 else "**BAD**"))
        ok = ok and rel < 1e-6
    return ok


if __name__ == "__main__":
    # (1) default-parameter reproduction (blueprint bytes unchanged)
    rebuilt = os.path.join(OUT_DIR, "solid4_rebuilt.bkp")
    build_bkp(PARAM_DEFAULT, None, rebuilt)
    r_built = solve(rebuilt, label="REBUILT (case25 template-replace, default params)")
    summarize(r_built)
    ok = check_baseline(r_built)
    ok = closure(r_built) and ok

    # (2) validate against the official source file when present
    if os.path.exists(SOURCE):
        r_src = solve(SOURCE, label="SOURCE solid4.bkp")
        ok = compare(r_built, r_src) and ok
    else:
        print("source %s not found, skipping source comparison" % SOURCE)

    # (3) SAFE bkp-parameter tweak (liquid-side only): hotter feed + softer
    #     hydrocyclone cut + lower CCD mixing efficiency -> all blocks stay 0
    tweak = dict(PARAM_DEFAULT)
    tweak.update(FEED_MIX_T=110.0, HYC_EFF=0.90, CCD_MEFF=0.80)
    tw_path = os.path.join(OUT_DIR, "solid4_tweak.bkp")
    build_bkp(tweak, None, tw_path)
    try:
        r_tw = solve(tw_path, label="TWEAKED-SAFE (FEED 110F, HYC_EFF .90, CCD_MEFF .80)")
        summarize(r_tw)
        ok = closure(r_tw) and ok
        ok = (all(v == 0 for v in r_tw["blocks"].values())) and ok
    except Exception as e:
        print("TWEAKED solve failed:", repr(e))
        ok = False

    # (4) WET-INLET trap demo (bkp tweak): heavier polymer load drags wash water
    #     through the CCD underflow -> CYCLONE BLKSTAT=2 + "LIQUID EXISTS IN THE
    #     MIXED SUBSTREAM OF INLEL STREAM"; output still produced, closure holds.
    trap = dict(PARAM_DEFAULT)
    trap.update(FEED_POLYMER=200.0, N2_T=450.0)
    trap_path = os.path.join(OUT_DIR, "solid4_wet_trap.bkp")
    build_bkp(trap, None, trap_path)
    try:
        r_trap = solve(trap_path, label="WET-INLET TRAP (POLYMER 200 lb/h, N2 450F)")
        summarize(r_trap)
        cyc_msg = str((r_trap.get("blocks_msg") or {}).get("CYCLONE") or "")
        trap_ok = (r_trap["blocks"].get("CYCLONE") == 2
                   and "LIQUID EXISTS IN THE MIXED SUBSTREAM" in cyc_msg.upper()
                   and closure(r_trap))
        print("wet-inlet trap reproduced as expected:", "YES" if trap_ok else "NO")
        ok = trap_ok and ok
    except Exception as e:
        print("TRAP solve failed:", repr(e))
        ok = False

    # (5) COM route demo on a fresh load: substream T/P + component flow writes,
    #     block EFF writes -- all LIVE on the next Run2 (no bkp surgery needed).
    #     (Do NOT raise the polymer load here -- that is the wet-inlet trap above.)
    print("\n==== COM ROUTE DEMO (fresh document, same session re-run) ====")
    com_writes = [
        (r"\Data\Streams\FEED\Input\TEMP\MIXED", 100.0),        # flat Input\TEMP would AE_UNDERSPEC
        (r"\Data\Streams\FEED\Input\FLOW\MIXED\ACETONE", 1100.0),
        (r"\Data\Blocks\CYCLONE\Input\EFF", 0.95),
        (r"\Data\Blocks\HCLONE\Input\EFF", 0.85),
    ]
    r_com = solve(rebuilt, com_writes=com_writes,
                  label="COM-WRITES (FEED 100F, ACETONE 1100, EFF .95/.85)")
    summarize(r_com)
    changed = [s for s in STREAMS
               if abs((r_com["streams"][s]["RES_MASSFLOW"] or 0) - (r_built["streams"][s]["RES_MASSFLOW"] or 0)) > 1e-6]
    print("streams changed by the COM writes:", changed)
    ok = (all(v == 0 for v in r_com["blocks"].values())) and (len(changed) >= 6) and ok
    ok = closure(r_com) and ok

    print("\nCASE25 VERDICT:", "SUCCESS" if ok else "CHECK FAILURES ABOVE")
    sys.exit(0 if ok else 2)
