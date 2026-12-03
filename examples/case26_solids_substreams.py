# -*- coding: utf-8 -*-
"""
case26_solids_substreams.py  --  Aspen Plus multiple-substream (MIXCIPSD) example
=================================================================================
Reproduces the official tutorial "Aspen Plus Solids Modeling - Multiple Particle
Types" (`Solids Modeling/Multiple Particle Types/Multiple Substreams Demo.bkp`)
-- a **MIXCIPSD** stream class with THREE user-defined CI-solid substreams,
screened by particle size:

    MIXTURE (MIXCIPSD)
      MIXED   (conventional substream, EMPTY here)
      CIPSD   (built-in CI-solid substream, EMPTY here)
      SUBST-A = SIO2  1000 kg/h, PSD on 0-1.8 mm   (TYPE=SOLID component)
      SUBST-B = AL2O3 1000 kg/h, PSD on 2.1-3.9 mm
      SUBST-C = CACO3 1000 kg/h, PSD on 4.2-6.0 mm
      --SCREEN1 (Screen, 1 deck, cut 4 mm, IDEAL)--> CACO3 (coarse) + S3 (fine)
    S3 --SCREEN2 (Screen, 1 deck, cut 2 mm, IDEAL)--> AL2O3 (coarse) + SIO2 (fine)

------------------------------------------------------------------
CI vs NC solids and the substream zoo (from the two study articles)
------------------------------------------------------------------
* **CI (conventional) solids**: components WITH a molecular structure
  (SIO2 / AL2O3 / CACO3 here; declared `TYPE = SOLID` in COMPONENTS, pulled
  from the APV110 SOLIDS databank). They have molecular weights and take part
  in chemistry (salt-out, reactions).
* **NC (non-conventional) solids**: coal / char / ash / polymer -- no molecular
  structure, inert carriers of enthalpy (case25's MIXNCPSD flowsheet).
* **Stream classes** (Setup > Stream Class): CONVEN (no solids) / MIXNC
  (conventional + NC) / MIXCISLD (conventional + CI solid, no PSD) / MIXNCPSD /
  **MIXCIPSD** (conventional + CI solid WITH PSD -- this case) / MIXCINC
  (CI + NC) / MCINCPSD. PSD attributes require the *PSD stream class.
* A MIXCIPSD document declares its substreams twice: `DEF-SUBS-CLA SUBSTREAMS =
  <name> TYPE = CISOLID ATTRIBUTES = PSD` per substream, then
  `DEFINITION SCLASS = MIXCIPSD SUBSTREAMS = ( MIXED CIPSD "SUBST-A" ... )`.
  Built-ins MIXED/CIPSD may stay empty -- only the user substreams carry flow.
* **Component groups** (`COMP-GROUP`, used e.g. by `How To/Hierarchy.bkp`):
  `COMPONENTS "COMP-GROUP" <name> ? \\ COMP-GROUP SUBSTREAM = <SSID> L1 = ( c1
  c2 ... )` -- assign a LIST of components to a substream in one record.
* Dryer SHORT-CUT mode requires a CI or NC substream to exist (article note).

------------------------------------------------------------------
Key measured findings (V11.0 real machine; see recipes §32.8/§32.9)
------------------------------------------------------------------
1) **Substream declarations are bkp-level structure.** The seven stream classes
   and the substream table are READ-visible via COM at
   `\\Data\\Setup\\Stream-Class\\Substreams\\Input` (MIXED/CISOLID/NC/NCPSD/
   CIPSD + user names; base TYPE mapping CIPSD->CISOLID with ATTRIBUTES=PSD)
   and `\\Data\\Setup\\Stream-Class\\Stream-Class\\Input` -- but read-only, the
   same bkp-surgery situation as case25.
2) **Per-substream conditions live under a per-substream child of the flat
   node**: `Streams\\<S>\\Input\\TEMP\\<SSID>`, `PRES\\<SSID>`, `TOTFLOW\\<SSID>`,
   `TOTAL\\<SSID>`, `BASIS\\<SSID>` (BASIS = MASS-FRAC here). ALL are
   COM-writable and LIVE on the next Run2 (measured: T=50 C, P=2 bar,
   TOTFLOW 1000->1200 kg/h all took effect). The flat node (`Input\\TEMP`) is a
   collection parent (reads None) -- same trap as case25.
3) **Screen block**: bkp `DECK-DATA DECKNO = <deck> COARSE-STRM = <product>
   CUT-SIZE = <mm> <17> <7> MODEL = IDEAL`; `PARAM NDECKS = 1 OVER-STRM =
   <coarse product>`. COM: `Blocks\\SCREEN1\\Input\\CUT_SIZE\\<deckno>` is
   writable and LIVE (deck-keyed); NDECKS / OVER-STRM readable. OVER-STRM names
   the stream that receives the COARSE fraction.
4) **IDEAL screen + PSD-interval semantics (measured)**: intervals entirely
   above the cut -> coarse; entirely below -> fine; an interval STRADDLING the
   cut is split proportionally to its width above the cut. Measured: cut 5.0 mm
   on the 4.8-5.1 mm interval (weight 0.25) -> 1/3 of that interval (0.0833)
   reports coarse; CACO3 product 1000 -> 583.3333 kg/h.
5) **Screen routes by PARTICLE SIZE, not by component or substream identity**:
   moving SIO2's PSD from 0-1.8 mm up to 1.8-3.9 mm sent 933.33 kg/h of SIO2 to
   the AL2O3-named stream (SCREEN2's coarse product) -- the stream NAMES are
   just labels; the model only sees size distributions.
6) **PSD weights via COM**: `Streams\\MIXTURE\\Input\\SUBSATT\\<SSID>\\#i` is
   0-based (#0..#19), writable and LIVE. Aspen RENORMALIZES the weights (wrote a
   set summing to 1.1 -> total flow unchanged at 1000 kg/h).
7) **PSD result table semantics VARY BY FILE (trap)**: here BOTH the input
   `SUBSATT\\<SSID>\\#i` and the result `Output\\SUBS-ATTR\\<SSID>\\<i>\\PSD`
   (1-based rows 1..20, each row has a PSD child; the collection-level value is
   just a row index) hold INTERVAL WEIGHTS -- while in solid4/case25 the same
   COM node was CUMULATIVE. Always measure the semantics before writing.
8) **Results per substream**: `Output\\MASSFLOW\\<SSID>\\<CID>` (and MOLEFLOW /
   MASSFRAC), `Output\\SUBS-ATTR\\<SSID>\\<i>\\PSD`, totals at
   `Output\\RES_MASSFLOW` / `RES_TEMP` / `RES_PRES`.
9) **PER_ERROR = 1 here is a benign translator warning**: RKTZRA/ELEMENT 1
   (data set 1) lower bound violated for SIO2 (0.3781E-01 vs 0.6000E-01) during
   input translation. Both screens BLKSTAT=0, RSTAT=0, SSTAT=0.
10) **Units are METCBAR**: TEMP degC, PRES bar, mass flow kg/h; PSD sizes in mm
    (LIMUNITS = mm, CUT-SIZE `<17> <7>`). COM reads/writes use the document's
    own unit set.

Verified baseline (default params, METCBAR): both screens BLKSTAT=0, run ~11 s
    MIXTURE=3000  S3=2000  CACO3=1000  AL2O3=1000  SIO2=1000  (kg/h)
Each substream carries its single component at 1000 kg/h; every PSD interval of
a substream sits on ONE side of both cuts, so the products come out pure.
Mass closure: CACO3+S3 = MIXTURE; AL2O3+SIO2 = S3; CACO3+AL2O3+SIO2 = MIXTURE.

This script: (1) rebuilds the flowsheet from the embedded base64 blueprint
(data section only -- loads and runs standalone, no .bkp ships in the repo);
(2) runs it and checks against the pinned baseline and the source bkp;
(3) demonstrates a bkp-parameter tweak (CACO3 load + SCREEN1 cut);
(4) demonstrates the COM routes (substream T/P/TOTFLOW + screen CUT_SIZE);
(5) demonstrates the PSD route (SUBSATT weight writes) and the size-routing
consequence. Dependencies: pywin32 + the shared helpers (managed venv python).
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
OUT_DIR = os.path.join(outputs_root(), "case26_solids_substreams")
os.makedirs(OUT_DIR, exist_ok=True)

# The blueprint (data section of the native Multiple Substreams Demo.bkp, native
# fixed-width, directly InitFromFile-able) embedded as base64 -- the repo ships
# no .bkp. An external copy of the full tutorial file may override it (optional):
BLUEPRINT = os.path.join(HERE, "substreams_native.bkp")
BLUEPRINT_B64 = "TU0gIjM3LjAiIEZMQVZPUiAiTk8iIFZFUlNJT04gIjM3LjAiIERBVEVUSU1FICJUdWUgTm92IDEzIDAxOjE3OjU0IDIwMTgiIA0KTUFDSElORSAiV0lOLU5UL1ZDIiAgOyANCnN0YXJ0bGlicmFyeQ0KdmVyc2lvbjENCk51bUxpYnMgPSAyDQpCdWlsdC1Jbg0KQUNNIEJ1aWx0LUluDQpOdW1DYXRzID0gMTINCk1peGVycy9TcGxpdHRlcnMNCmFjdGl2ZQ0KU2VwYXJhdG9ycw0KYWN0aXZlDQpFeGNoYW5nZXJzDQphY3RpdmUNCkNvbHVtbnMNCmFjdGl2ZQ0KUmVhY3RvcnMNCmFjdGl2ZQ0KUHJlc3N1cmUgQ2hhbmdlcnMNCmFjdGl2ZQ0KTWFuaXB1bGF0b3JzDQphY3RpdmUNClNvbGlkcw0KYWN0aXZlDQpTb2xpZHMgU2VwYXJhdG9ycw0KYWN0aXZlDQpVc2VyIE1vZGVscw0KYWN0aXZlDQpDb250cm9sbGVycw0KYWN0aXZlDQpCYXRjaCBNb2RlbHMNCmFjdGl2ZQ0KZW5kbGlicmFyeQ0KOyANCjINCj5WRVJTSU9OIDANClNDUkVFTjENClNjcmVlbg0KQnVpbHQtSW4NClNDUkVFTg0KPlZFUlNJT04gMA0KU0NSRUVOMg0KU2NyZWVuDQpCdWlsdC1Jbg0KU0NSRUVODQo/IFNFVFVQIE1BSU4gPyBcICJSVU4tQ0xBU1MiIFJVTi1DTEFTUyA9IEZMT1dTSEVFVCBcIFwgU0lNVUxBVEUgSU5URVJBQ1RJVkUNCiA9IE5PIE1PTEVGTE9XID0gTU9MRUZMT1cgXCA/IFNFVFVQIEdMT0JBTCA/IFwgIklOLVVOSVRTIiBJTlNFVCA9IE1FVENCQVIgXCBcIA0KIlNUUkVBTS1DTEFTUyIgU0NMQVNTID0gTUlYQ0lQU0QgXCA/IFNFVFVQIERJQUdOT1NUSUNTID8gPyBTRVRVUCAiU0lNLU9QVElPTlMiIA0KPyA7ICJNRVRDQkFSX01PTEUiIDsgPyBTRVRVUCAiVU5JVFMtU0VUIiBNRVRDQkFSID8gXCBERVNDUklQVElPTiBERVNDUklQVElPTg0KID0gIlVzZXItZGVmaW5lZCB1bml0cyBzZXQiIFwgXCBNTUxPQ0FMIFwgXCBVTklUU0VUIEJBU0VTRVQgPSBNRVQgKCAzIDMgMyAzIDMgDQozIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgNSAzIDQgMyAzIDMgMyAzIDMgMyAzIDQgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyANCjMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDUgMyAzIDMgMyAzIDMgNSAzIA0KMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgDQozIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyApIFwgPyBPREFUQUJBTktTID8gXCANCk9EQVRBQkFOS1MgQVVUTy1QQVJBTSA9IFlFUyBcID8gREFUQUJBTktTID8gXCBEQVRBQkFOS1MgRklMRS1TWU0tTkFNID0gKCANCiJBUFYxMTAgUFVSRTM3IiAiQVBWMTEwIEFRVUVPVVMiICJBUFYxMTAgU09MSURTIiAiQVBWMTEwIElOT1JHQU5JQyIgKSBcID8gDQpDT01QT05FTlRTIE1BSU4gPyBcIENPTVBPTkVOVFMgQ0lEID0gU0lPMiBBTkFNRSA9IFNJTzIgT1VUTkFNRSA9IFNJTzIgVFlQRSA9IA0KU09MSUQgREJOQU1FMSA9ICJTSUxJQ09OLURJT1hJREUiIEFOQU1FMSA9ICJTSU8yIiAvICBDSUQgPSBBTDJPMyBBTkFNRSA9IA0KQUwyTzMgT1VUTkFNRSA9IEFMMk8zIFRZUEUgPSBTT0xJRCBEQk5BTUUxID0gIkFMVU1JTklVTS1PWElERS1BTFBIQS1DT1JVTkRVTSIgDQpBTkFNRTEgPSAiQUwyTzMiIC8gIENJRCA9IENBQ08zIEFOQU1FID0gQ0FDTzMgT1VUTkFNRSA9IENBQ08zIFRZUEUgPSBTT0xJRCANCkRCTkFNRTEgPSAiQ0FMQ0lVTS1DQVJCT05BVEUtQ0FMQ0lURSIgQU5BTUUxID0gIkNBQ08zIiBcID8gQ09NUE9ORU5UUyAiQURBL1BDUyIgDQoiTEUtUFJPUC1EQVRBIiA/IDsgIk1FVENCQVJfTU9MRSIgOyA/IENPTVBPTkVOVFMgIkNPTVAtTElTVCIgR0xPQkFMID8gPyANCkNPTVBPTkVOVFMgIk1PSVNULUNPTVBTIiA/ID8gQ09NUE9ORU5UUyAiVU5JRkFDLUdST1VQIiA/ID8gU09MVkUgPyBcICJSVU4tTU9ERSIgDQpNT0RFID0gU0lNIFwgPyAiRFlOLU9QVElPTlMiID8gPyBGTE9XU0hFRVQgR0xPQkFMID8gXCBCTE9DSyBCTEtJRCA9IFNDUkVFTjEgDQpCTEtUWVBFID0gU0NSRUVOIE1ETFRZUEUgPSAiU2NyZWVuIiBJTiA9ICggTUlYVFVSRSBNMC0xICkgT1VUID0gKCBDQUNPMyBNMC0xIA0KUzMgTTEtMiApIFwgXCBCTE9DSyBCTEtJRCA9IFNDUkVFTjIgQkxLVFlQRSA9IFNDUkVFTiBNRExUWVBFID0gIlNjcmVlbiIgDQpJTiA9ICggUzMgTTAtMSApIE9VVCA9ICggQUwyTzMgTTAtMSBTSU8yIE0xLTIgKSBcIFwgIkRFRi1TVFJFQU0iIFNDTEFTUyA9IA0KTUlYQ0lQU0QgXCA/IFBST1BFUlRJRVMgTUFJTiA/IFwgR1BST1BFUlRJRVMgR0JBU0VPUFNFVCA9IElERUFMIEdPUFNFVE5BTUUgPSANCklERUFMIFBBUkNPTiA9IC0yIFwgPyBQUk9QRVJUSUVTICJPUFRJT04tU0VUUyIgSURFQUwgPyBcIFBBUkFNIEJBU0UgPSBJREVBTCBcIA0KPyBQUk9QRVJUSUVTICJNT0xFQy1TVFJVQ1QiIEFMMk8zID8gPyBQUk9QRVJUSUVTICJNT0xFQy1TVFJVQ1QiIENBQ08zID8gPyANClBST1BFUlRJRVMgIk1PTEVDLVNUUlVDVCIgU0lPMiA/ID8gUFJPUEVSVElFUyBQQVJBTUVURVJTIEJJTkFSWSBTQ0FMQVIgDQoiTUxRS0lKLTEiID8gOyAiRU5HX01PTEUiIDsgXCBQUk9QLUxJU1QgUEFSQU1OQU1FID0gTUxRS0lKIFNFVE5PID0gMSBVTklUUk9XDQogPSAwIFwgPyBQUk9QRVJUSUVTIFBBUkFNRVRFUlMgQklOQVJZIFNDQUxBUiAiUktUS0lKLTEiID8gOyAiRU5HX01PTEUiIDsgXCANClBST1AtTElTVCBQQVJBTU5BTUUgPSBSS1RLSUogU0VUTk8gPSAxIFVOSVRST1cgPSAwIFwgPyBQUk9QRVJUSUVTIFBBUkFNRVRFUlMgDQpCSU5BUlkgIlQtREVQRU5ERU5UIiAiQU5ES0lKLTEiID8gOyAiRU5HX01PTEUiIDsgXCBQUk9QLUxJU1QgUEFSQU1OQU1FID0gDQpBTkRLSUogU0VUTk8gPSAxIFVOSVRST1cgPSAwIFRVTklUUk9XID0gMjIgVFVOSVRMQUJFTCA9IEYgTkVMID0gMiBcID8gDQpQUk9QRVJUSUVTIFBBUkFNRVRFUlMgQklOQVJZICJULURFUEVOREVOVCIgIkFORE1JSi0xIiA/IDsgIkVOR19NT0xFIiA7IFwgDQpQUk9QLUxJU1QgUEFSQU1OQU1FID0gQU5ETUlKIFNFVE5PID0gMSBVTklUUk9XID0gMCBUVU5JVFJPVyA9IDIyIFRVTklUTEFCRUwNCiA9IEYgTkVMID0gMiBcID8gUFJPUEVSVElFUyBQQVJBTUVURVJTIEJJTkFSWSAiVC1ERVBFTkRFTlQiICJIRU5SWS0xIiA/IDsgDQoiTUVUQ0JBUl9NT0xFIiA7IFwgUFJPUC1MSVNUIFBBUkFNTkFNRSA9IEhFTlJZIFNFVE5PID0gMSBVTklUUk9XID0gMjAgDQpVTklUTEFCRUwgPSBiYXIgVFVOSVRST1cgPSAyMiBUVU5JVExBQkVMID0gQyBCREJBTksgPSAoICJBUFYxMTAgQklOQVJZIiApIE5FTA0KID0gNyBcID8gUFJPUEVSVElFUyBQQVJBTUVURVJTIEJJTkFSWSAiVC1ERVBFTkRFTlQiICJNVUtJSi0xIiA/IDsgIkVOR19NT0xFIiANCjsgXCBQUk9QLUxJU1QgUEFSQU1OQU1FID0gTVVLSUogU0VUTk8gPSAxIFVOSVRST1cgPSAwIFRVTklUUk9XID0gMjIgDQpUVU5JVExBQkVMID0gRiBORUwgPSA2IFwgPyBQUk9QRVJUSUVTIFBBUkFNRVRFUlMgQklOQVJZICJULURFUEVOREVOVCIgIk1VTElKLTEiIA0KPyA7ICJFTkdfTU9MRSIgOyBcIFBST1AtTElTVCBQQVJBTU5BTUUgPSBNVUxJSiBTRVROTyA9IDEgVU5JVFJPVyA9IDAgVFVOSVRST1cNCiA9IDIyIFRVTklUTEFCRUwgPSBGIE5FTCA9IDExIFwgPyBQUk9QRVJUSUVTICJBVFRSLUNPTVBTIiA/ID8gUE9MWU1FUlMgPyA/IA0KIlNUUkVBTS1DTEFTUyIgIlNVQlMtQVRUUiIgUFNEIFBTRCA/IDsgIkVOR19NQVNTIiA7IFwgSU5URVJWQUxTIElOVEVSVkFMUyA9IDIwIA0KVFlQRSA9IEVRVUlESVNUQU5UIExPV0VSID0gMC4gPDE3PiA8Nz4gVVBQRVIgPSA2LiA8MTc+IDw3PiBcIFwgU0laRS1MSU1JVFMgDQpJTlRFUlZBTCA9IDEgUEFSVElDTEVTSVpFID0gMCA8MTc+IDw3PiBQQVJUSUNMRVNJWjIgPSAwLjMgPDE3PiA8Nz4gLyAgDQpJTlRFUlZBTCA9IDIgUEFSVElDTEVTSVpFID0gMC4zIDwxNz4gPDc+IFBBUlRJQ0xFU0laMiA9IDAuNiA8MTc+IDw3PiAvICANCklOVEVSVkFMID0gMyBQQVJUSUNMRVNJWkUgPSAwLjYgPDE3PiA8Nz4gUEFSVElDTEVTSVoyID0gMC45IDwxNz4gPDc+IC8gIA0KSU5URVJWQUwgPSA0IFBBUlRJQ0xFU0laRSA9IDAuOSA8MTc+IDw3PiBQQVJUSUNMRVNJWjIgPSAxLjIgPDE3PiA8Nz4gLyAgDQpJTlRFUlZBTCA9IDUgUEFSVElDTEVTSVpFID0gMS4yIDwxNz4gPDc+IFBBUlRJQ0xFU0laMiA9IDEuNSA8MTc+IDw3PiAvICANCklOVEVSVkFMID0gNiBQQVJUSUNMRVNJWkUgPSAxLjUgPDE3PiA8Nz4gUEFSVElDTEVTSVoyID0gMS44IDwxNz4gPDc+IC8gIA0KSU5URVJWQUwgPSA3IFBBUlRJQ0xFU0laRSA9IDEuOCA8MTc+IDw3PiBQQVJUSUNMRVNJWjIgPSAyLjEgPDE3PiA8Nz4gLyAgDQpJTlRFUlZBTCA9IDggUEFSVElDTEVTSVpFID0gMi4xIDwxNz4gPDc+IFBBUlRJQ0xFU0laMiA9IDIuNCA8MTc+IDw3PiAvICANCklOVEVSVkFMID0gOSBQQVJUSUNMRVNJWkUgPSAyLjQgPDE3PiA8Nz4gUEFSVElDTEVTSVoyID0gMi43IDwxNz4gPDc+IC8gIA0KSU5URVJWQUwgPSAxMCBQQVJUSUNMRVNJWkUgPSAyLjcgPDE3PiA8Nz4gUEFSVElDTEVTSVoyID0gMyA8MTc+IDw3PiAvICANCklOVEVSVkFMID0gMTEgUEFSVElDTEVTSVpFID0gMyA8MTc+IDw3PiBQQVJUSUNMRVNJWjIgPSAzLjMgPDE3PiA8Nz4gLyAgDQpJTlRFUlZBTCA9IDEyIFBBUlRJQ0xFU0laRSA9IDMuMyA8MTc+IDw3PiBQQVJUSUNMRVNJWjIgPSAzLjYgPDE3PiA8Nz4gLyAgDQpJTlRFUlZBTCA9IDEzIFBBUlRJQ0xFU0laRSA9IDMuNiA8MTc+IDw3PiBQQVJUSUNMRVNJWjIgPSAzLjkgPDE3PiA8Nz4gLyAgDQpJTlRFUlZBTCA9IDE0IFBBUlRJQ0xFU0laRSA9IDMuOSA8MTc+IDw3PiBQQVJUSUNMRVNJWjIgPSA0LjIgPDE3PiA8Nz4gLyAgDQpJTlRFUlZBTCA9IDE1IFBBUlRJQ0xFU0laRSA9IDQuMiA8MTc+IDw3PiBQQVJUSUNMRVNJWjIgPSA0LjUgPDE3PiA8Nz4gLyAgDQpJTlRFUlZBTCA9IDE2IFBBUlRJQ0xFU0laRSA9IDQuNSA8MTc+IDw3PiBQQVJUSUNMRVNJWjIgPSA0LjggPDE3PiA8Nz4gLyAgDQpJTlRFUlZBTCA9IDE3IFBBUlRJQ0xFU0laRSA9IDQuOCA8MTc+IDw3PiBQQVJUSUNMRVNJWjIgPSA1LjEgPDE3PiA8Nz4gLyAgDQpJTlRFUlZBTCA9IDE4IFBBUlRJQ0xFU0laRSA9IDUuMSA8MTc+IDw3PiBQQVJUSUNMRVNJWjIgPSA1LjQgPDE3PiA8Nz4gLyAgDQpJTlRFUlZBTCA9IDE5IFBBUlRJQ0xFU0laRSA9IDUuNCA8MTc+IDw3PiBQQVJUSUNMRVNJWjIgPSA1LjcgPDE3PiA8Nz4gLyAgDQpJTlRFUlZBTCA9IDIwIFBBUlRJQ0xFU0laRSA9IDUuNyA8MTc+IDw3PiBQQVJUSUNMRVNJWjIgPSA2IDwxNz4gPDc+IFwgPyANCiJTVFJFQU0tQ0xBU1MiIFNVQlNUUkVBTVMgPyBcIERFRi1TVUJTLUNMQSBTVUJTVFJFQU1TID0gTUlYRUQgXCBcIA0KREVGLVNVQlMtQ0xBIFNVQlNUUkVBTVMgPSBDSVNPTElEIFwgXCBERUYtU1VCUy1DTEEgU1VCU1RSRUFNUyA9IE5DIFwgXCANCkRFRi1TVUJTLUNMQSBTVUJTVFJFQU1TID0gTkNQU0QgXCBcIERFRi1TVUJTLUNMQSBTVUJTVFJFQU1TID0gQ0lQU0QgXCBcIA0KREVGLVNVQlMtQ0xBIFNVQlNUUkVBTVMgPSAiU1VCU1QtQSIgVFlQRSA9IENJU09MSUQgQVRUUklCVVRFUyA9IFBTRCBcIFwgDQpERUYtU1VCUy1DTEEgU1VCU1RSRUFNUyA9ICJTVUJTVC1CIiBUWVBFID0gQ0lTT0xJRCBBVFRSSUJVVEVTID0gUFNEIFwgXCANCkRFRi1TVUJTLUNMQSBTVUJTVFJFQU1TID0gIlNVQlNULUMiIFRZUEUgPSBDSVNPTElEIEFUVFJJQlVURVMgPSBQU0QgXCA/IA0KIlNUUkVBTS1DTEFTUyIgIlNUUkVBTS1DTEFTUyIgPyBcIERFRklOSVRJT04gU0NMQVNTID0gQ09OVkVOIFNVQlNUUkVBTVMgPSAoIA0KTUlYRUQgKSBcIFwgREVGSU5JVElPTiBTQ0xBU1MgPSBNSVhOQyBcIFwgREVGSU5JVElPTiBTQ0xBU1MgPSBNSVhDSVNMRCBcIFwgDQpERUZJTklUSU9OIFNDTEFTUyA9IE1JWE5DUFNEIFwgXCBERUZJTklUSU9OIFNDTEFTUyA9IE1JWENJUFNEIFNVQlNUUkVBTVMgPSAoIA0KTUlYRUQgQ0lQU0QgIlNVQlNULUEiICJTVUJTVC1CIiAiU1VCU1QtQyIgKSBcIFwgREVGSU5JVElPTiBTQ0xBU1MgPSBNSVhDSU5DIFwgDQpcIERFRklOSVRJT04gU0NMQVNTID0gTUNJTkNQU0QgXCBcIEhFQVQtREVGSU5FIEgtU0NMQVNTID0gSEVBVCBTVFJFQU0tQVRUUiA9IA0KSEVBVCBcIFwgSEVBVC1ERUZJTkUgSC1TQ0xBU1MgPSBMT0FEIFNUUkVBTS1BVFRSID0gTE9BRCBcID8gIlNUUkVBTS1OQU1FUyIgPyANCj8gIlNUUkVBTS1HUk9VUCIgQWxsID8gXCBERVNDUklQVElPTiBERVNDUklQVElPTiA9ICJBbGwgc3RyZWFtcyIgXCA/IA0KIlNUUkVBTS1HUk9VUCIgQm91bmRhcnkgPyBcIERFU0NSSVBUSU9OIERFU0NSSVBUSU9OID0gIkJvdW5kYXJ5IHN0cmVhbXMiIFwgPyANCiJTVFJFQU0tR1JPVVAiIENoYXJnZSA/IFwgREVTQ1JJUFRJT04gREVTQ1JJUFRJT04gPSAiQ2hhcmdlIHN0cmVhbXMiIFwgPyANCiJTVFJFQU0tR1JPVVAiIEZlZWRzID8gXCBERVNDUklQVElPTiBERVNDUklQVElPTiA9ICJGZWVkIHN0cmVhbXMiIFwgPyANCiJTVFJFQU0tR1JPVVAiIEluaXRpYWwgPyBcIERFU0NSSVBUSU9OIERFU0NSSVBUSU9OID0gDQoiU3RyZWFtcyB3aXRoIHVzZXItc3BlY2lmaWVkIHZhbHVlcyBlbnRlcmVkIiBcID8gIlNUUkVBTS1HUk9VUCIgUHJvZHVjdHMgPyBcIA0KREVTQ1JJUFRJT04gREVTQ1JJUFRJT04gPSAiUHJvZHVjdCBzdHJlYW1zIiBcID8gIlNUUkVBTS1HUk9VUCIgVGVhcnMgPyBcIA0KREVTQ1JJUFRJT04gREVTQ1JJUFRJT04gPSANCiJUZWFyIHN0cmVhbXMgbWFuaXB1bGF0ZWQgYnkgdGhlIGNvbnZlcmdlbmNlIGFsZ29yaXRobXMiIFwgPyBTVFJFQU0gTUFURVJJQUwgDQpNSVhUVVJFID8gOyAiTUVUQ0JBUl9NT0xFIiA7IFwgU1VCU1RSRUFNIFNTSUQgPSBNSVhFRCBUT1RBTCA9IDAuIDwwPiA8MD4gXCBcIA0KU1VCU1RSRUFNIFNTSUQgPSBDSVBTRCBUT1RBTCA9IDAuIDwwPiA8MD4gXCBcIFNVQlNUUkVBTSBTU0lEID0gIlNVQlNULUEiIFRFTVANCiA9IDIwLiA8MjI+IDw0PiBQUkVTID0gMS4gPDIwPiA8NT4gQkFTSVMgPSAiTUFTUy1GUkFDIiBGTE9XQkFTRSA9IE1BU1MgDQpUT1RGTE9XID0gMTAwMC4gPC04MD4gPDM+IFRPVEFMID0gMS4gPC04OT4gPDA+IEpVTksgPSAxIFwgXCBTVUJTVFJFQU0gU1NJRCA9IA0KIlNVQlNULUIiIFRFTVAgPSAyMC4gPDIyPiA8ND4gUFJFUyA9IDEuIDwyMD4gPDU+IEJBU0lTID0gIk1BU1MtRlJBQyIgRkxPV0JBU0UNCiA9IE1BU1MgVE9URkxPVyA9IDEwMDAuIDwtODA+IDwzPiBUT1RBTCA9IDEuIDwtODk+IDwwPiBKVU5LID0gMSBcIFwgU1VCU1RSRUFNIA0KU1NJRCA9ICJTVUJTVC1DIiBURU1QID0gMjAuIDwyMj4gPDQ+IFBSRVMgPSAxLiA8MjA+IDw1PiBCQVNJUyA9ICJNQVNTLUZSQUMiIA0KRkxPV0JBU0UgPSBNQVNTIFRPVEZMT1cgPSAxMDAwLiA8LTgwPiA8Mz4gVE9UQUwgPSAxLiA8LTg5PiA8MD4gSlVOSyA9IDEgXCBcIA0KTU9MRS1GTE9XIFNTSUQxID0gIlNVQlNULUEiIENJRCA9IFNJTzIgRkxPVyA9IDEuIDwtMz4gPDA+IC8gIFNTSUQxID0gIlNVQlNULUIiIA0KQ0lEID0gQUwyTzMgRkxPVyA9IDEuIDwtMz4gPDA+IC8gIFNTSUQxID0gIlNVQlNULUMiIENJRCA9IENBQ08zIEZMT1cgPSAxLiANCjwtMz4gPDA+IFwgXCBTVUJTLUFUVFIgU0FUVFNVQiA9ICJTVUJTVC1BIiBQU0RJRCA9IFBTRCBMSU1VTklUUyA9IG1tIElOVEVSVkFMDQogPSAoIDEgMiAzIDQgNSA2IDcgOCA5IDEwIDExIDEyIDEzIDE0IDE1IDE2IDE3IDE4IDE5IDIwICkgTE9XRVIgPSAoIDAgPDA+IDwwPiANCjAuMyA8MD4gPDA+IDAuNiA8MD4gPDA+IDAuOSA8MD4gPDA+IDEuMiA8MD4gPDA+IDEuNSA8MD4gPDA+IDEuOCA8MD4gPDA+IDIuMSANCjwwPiA8MD4gMi40IDwwPiA8MD4gMi43IDwwPiA8MD4gMyA8MD4gPDA+IDMuMyA8MD4gPDA+IDMuNiA8MD4gPDA+IDMuOSA8MD4gPDA+IA0KNC4yIDwwPiA8MD4gNC41IDwwPiA8MD4gNC44IDwwPiA8MD4gNS4xIDwwPiA8MD4gNS40IDwwPiA8MD4gNS43IDwwPiA8MD4gKSANClVQUEVSID0gKCAwLjMgPDA+IDwwPiAwLjYgPDA+IDwwPiAwLjkgPDA+IDwwPiAxLjIgPDA+IDwwPiAxLjUgPDA+IDwwPiAxLjggPDA+IA0KPDA+IDIuMSA8MD4gPDA+IDIuNCA8MD4gPDA+IDIuNyA8MD4gPDA+IDMgPDA+IDwwPiAzLjMgPDA+IDwwPiAzLjYgPDA+IDwwPiAzLjkgDQo8MD4gPDA+IDQuMiA8MD4gPDA+IDQuNSA8MD4gPDA+IDQuOCA8MD4gPDA+IDUuMSA8MD4gPDA+IDUuNCA8MD4gPDA+IDUuNyA8MD4gDQo8MD4gNiA8MD4gPDA+ICkgU1VCU0FUVCA9ICggMC4xIDwwPiA8MD4gMC4xNSA8MD4gPDA+IDAuMjUgPDA+IDwwPiAwLjI1IDwwPiANCjwwPiAwLjE1IDwwPiA8MD4gMC4xIDwwPiA8MD4gKSBcIFwgU1VCUy1BVFRSIFNBVFRTVUIgPSAiU1VCU1QtQiIgUFNESUQgPSBQU0QgDQpMSU1VTklUUyA9IG1tIElOVEVSVkFMID0gKCAxIDIgMyA0IDUgNiA3IDggOSAxMCAxMSAxMiAxMyAxNCAxNSAxNiAxNyAxOCAxOSAyMCANCikgTE9XRVIgPSAoIDAgPDA+IDwwPiAwLjMgPDA+IDwwPiAwLjYgPDA+IDwwPiAwLjkgPDA+IDwwPiAxLjIgPDA+IDwwPiAxLjUgPDA+IA0KPDA+IDEuOCA8MD4gPDA+IDIuMSA8MD4gPDA+IDIuNCA8MD4gPDA+IDIuNyA8MD4gPDA+IDMgPDA+IDwwPiAzLjMgPDA+IDwwPiAzLjYgDQo8MD4gPDA+IDMuOSA8MD4gPDA+IDQuMiA8MD4gPDA+IDQuNSA8MD4gPDA+IDQuOCA8MD4gPDA+IDUuMSA8MD4gPDA+IDUuNCA8MD4gDQo8MD4gNS43IDwwPiA8MD4gKSBVUFBFUiA9ICggMC4zIDwwPiA8MD4gMC42IDwwPiA8MD4gMC45IDwwPiA8MD4gMS4yIDwwPiA8MD4gDQoxLjUgPDA+IDwwPiAxLjggPDA+IDwwPiAyLjEgPDA+IDwwPiAyLjQgPDA+IDwwPiAyLjcgPDA+IDwwPiAzIDwwPiA8MD4gMy4zIDwwPiANCjwwPiAzLjYgPDA+IDwwPiAzLjkgPDA+IDwwPiA0LjIgPDA+IDwwPiA0LjUgPDA+IDwwPiA0LjggPDA+IDwwPiA1LjEgPDA+IDwwPiANCjUuNCA8MD4gPDA+IDUuNyA8MD4gPDA+IDYgPDA+IDwwPiApIFNVQlNBVFQgPSAoIDAgPDA+IDwwPiAwIDwwPiA8MD4gMCA8MD4gPDA+IA0KMCA8MD4gPDA+IDAgPDA+IDwwPiAwIDwwPiA8MD4gMCA8MD4gPDA+IDAuMSA8MD4gPDA+IDAuMTUgPDA+IDwwPiAwLjI1IDwwPiA8MD4gDQowLjI1IDwwPiA8MD4gMC4xNSA8MD4gPDA+IDAuMSA8MD4gPDA+ICkgXCBcIFNVQlMtQVRUUiBTQVRUU1VCID0gIlNVQlNULUMiIA0KUFNESUQgPSBQU0QgTElNVU5JVFMgPSBtbSBJTlRFUlZBTCA9ICggMSAyIDMgNCA1IDYgNyA4IDkgMTAgMTEgMTIgMTMgMTQgMTUgMTYgDQoxNyAxOCAxOSAyMCApIExPV0VSID0gKCAwIDwwPiA8MD4gMC4zIDwwPiA8MD4gMC42IDwwPiA8MD4gMC45IDwwPiA8MD4gMS4yIDwwPiANCjwwPiAxLjUgPDA+IDwwPiAxLjggPDA+IDwwPiAyLjEgPDA+IDwwPiAyLjQgPDA+IDwwPiAyLjcgPDA+IDwwPiAzIDwwPiA8MD4gMy4zIA0KPDA+IDwwPiAzLjYgPDA+IDwwPiAzLjkgPDA+IDwwPiA0LjIgPDA+IDwwPiA0LjUgPDA+IDwwPiA0LjggPDA+IDwwPiA1LjEgPDA+IA0KPDA+IDUuNCA8MD4gPDA+IDUuNyA8MD4gPDA+ICkgVVBQRVIgPSAoIDAuMyA8MD4gPDA+IDAuNiA8MD4gPDA+IDAuOSA8MD4gPDA+IA0KMS4yIDwwPiA8MD4gMS41IDwwPiA8MD4gMS44IDwwPiA8MD4gMi4xIDwwPiA8MD4gMi40IDwwPiA8MD4gMi43IDwwPiA8MD4gMyA8MD4gDQo8MD4gMy4zIDwwPiA8MD4gMy42IDwwPiA8MD4gMy45IDwwPiA8MD4gNC4yIDwwPiA8MD4gNC41IDwwPiA8MD4gNC44IDwwPiA8MD4gDQo1LjEgPDA+IDwwPiA1LjQgPDA+IDwwPiA1LjcgPDA+IDwwPiA2IDwwPiA8MD4gKSBTVUJTQVRUID0gKCAwIDwwPiA8MD4gMCA8MD4gDQo8MD4gMCA8MD4gPDA+IDAgPDA+IDwwPiAwIDwwPiA8MD4gMCA8MD4gPDA+IDAgPDA+IDwwPiAwIDwwPiA8MD4gMCA8MD4gPDA+IDAgDQo8MD4gPDA+IDAgPDA+IDwwPiAwIDwwPiA8MD4gMCA8MD4gPDA+IDAgPDA+IDwwPiAwLjEgPDA+IDwwPiAwLjE1IDwwPiA8MD4gMC4yNSANCjwwPiA8MD4gMC4yNSA8MD4gPDA+IDAuMTUgPDA+IDwwPiAwLjEgPDA+IDwwPiApIFwgPyAiRU8tVkFSUyIgPyA/IEJMT0NLIA0KU0NSRUVOIFNDUkVFTjEgPyA7ICJNRVRDQkFSX01PTEUiIDsgOyAiT25lIERlY2siIDsgXCBQQVJBTSBOREVDS1MgPSAxIA0KT1ZFUi1TVFJNID0gQ0FDTzMgXCBcIERFQ0stREFUQSBERUNLTk8gPSAxIENPQVJTRS1TVFJNID0gQ0FDTzMgQ1VULVNJWkUgPSA0LiANCjwxNz4gPDc+IE1PREVMID0gSURFQUwgXCA/IEJMT0NLIFNDUkVFTiBTQ1JFRU4yID8gOyAiTUVUQ0JBUl9NT0xFIiA7IDsgDQoiT25lIERlY2siIDsgXCBQQVJBTSBOREVDS1MgPSAxIE9WRVItU1RSTSA9IEFMMk8zIFwgXCBERUNLLURBVEEgREVDS05PID0gMSANCkNPQVJTRS1TVFJNID0gQUwyTzMgQ1VULVNJWkUgPSAyLiA8MTc+IDw3PiBNT0RFTCA9IElERUFMIFwgPyAiU1RSRUFNLVBSSUNFIiA/IA0KOyAiTUVUQ0JBUl9NT0xFIiA7ID8gIkVPLUNPTlYtT1BUSSIgPyBcIERNTy1QQVJBTVMgTU9ERSA9IERFRkFVTFQgXCBcIA0KRE1PLVBBUkFNUyBNT0RFID0gU0lNVUxBVElPTiBcIFwgRE1PLVBBUkFNUyBNT0RFID0gIlBBUkFNRVRFUi1FU1RJTUFUSU9OIiBcIFwgDQpETU8tUEFSQU1TIE1PREUgPSBSRUNPTkNJTElBVElPTiBcIFwgRE1PLVBBUkFNUyBNT0RFID0gT1BUSU1JWkFUSU9OIFwgXCANCkxTU1FQLVBBUkFNUyBNT0RFLUwgPSBERUZBVUxUIFwgXCBMU1NRUC1QQVJBTVMgTU9ERS1MID0gU0lNVUxBVElPTiBcIFwgDQpMU1NRUC1QQVJBTVMgTU9ERS1MID0gIlBBUkFNRVRFUi1FU1RJTUFUSU9OIiBcIFwgTFNTUVAtUEFSQU1TIE1PREUtTCA9IA0KUkVDT05DSUxJQVRJT04gXCBcIExTU1FQLVBBUkFNUyBNT0RFLUwgPSBPUFRJTUlaQVRJT04gXCBcIE5TT0xWRS1QQVJBTSANCk5TT0xWRS1NT0RFID0gREVGQVVMVCBcIFwgTlNPTFZFLVBBUkFNIE5TT0xWRS1NT0RFID0gU0lNVUxBVElPTiBcIFwgDQpOU09MVkUtUEFSQU0gTlNPTFZFLU1PREUgPSAiUEFSQU1FVEVSLUVTVElNQVRJT04iIFwgXCBYU0xQLVBBUkFNUyBYU0xQLU1PREUNCiA9IERFRkFVTFQgXCBcIFhTTFAtUEFSQU1TIFhTTFAtTU9ERSA9IFNJTVVMQVRJT04gXCBcIFhTTFAtUEFSQU1TIFhTTFAtTU9ERQ0KID0gIlBBUkFNRVRFUi1FU1RJTUFUSU9OIiBcIFwgWFNMUC1QQVJBTVMgWFNMUC1NT0RFID0gUkVDT05DSUxJQVRJT04gXCBcIA0KWFNMUC1QQVJBTVMgWFNMUC1NT0RFID0gT1BUSU1JWkFUSU9OIFwgPyBSRVBPUlQgIkJMT0NLLVJFUE9SVCIgPyA/IFJFUE9SVCANCiJTVFJFQU0tUkVQT1IiID8gXCBPUFRJT05TIE1PTEVGTE9XID0gTU9MRUZMT1cgXCANCg=="

# Official source file (optional; comparison skipped when missing)
SOURCE = (r"D:\workBuddy-skills\Examples\Solids Modeling\Multiple Particle Types"
          r"\Multiple Substreams Demo.bkp")


def _load_blueprint():
    """Decode the embedded blueprint into latin-1 text (default parameter path)."""
    return base64.b64decode(BLUEPRINT_B64).decode("latin-1")


# ---------- Parameterized blueprint ----------
# All values in the DOCUMENT's own unit set (METCBAR: degC / bar / kg/h / mm).
PARAM_DEFAULT = dict(
    SUB_A_T=20.0, SUB_B_T=20.0, SUB_C_T=20.0,          # substream temperatures
    SUB_A_FLOW=1000.0, SUB_B_FLOW=1000.0, SUB_C_FLOW=1000.0,   # TOTFLOW kg/h
    SCR1_CUT=4.0, SCR2_CUT=2.0,                        # screen cut sizes, mm
)

# Pinned baseline measured on V11.0 (default params) -- the script self-checks
# against these even when the source bkp is absent.
EXPECTED = {
    "MIXTURE": 3000.0, "S3": 2000.0, "CACO3": 1000.0,
    "AL2O3": 1000.0, "SIO2": 1000.0,
}

# Default PSD interval weights per substream (20 intervals, 0.3 mm wide each).
PSD_A = [0.1, 0.15, 0.25, 0.25, 0.15, 0.1] + [0.0] * 14      # intervals 1-6  (0-1.8 mm)
PSD_B = [0.0] * 7 + [0.1, 0.15, 0.25, 0.25, 0.15, 0.1] + [0.0] * 7   # 8-13 (2.1-3.9)
PSD_C = [0.0] * 14 + [0.1, 0.15, 0.25, 0.25, 0.15, 0.1]      # 15-20 (4.2-6.0)
PSD_DEFAULT = {"SUBST-A": PSD_A, "SUBST-B": PSD_B, "SUBST-C": PSD_C}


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
    # MIXTURE substream temperatures -- three near-identical records; the line
    # prefix/suffix around each TEMP is what makes the anchor unique.
    # NOTE: af() already appends ".0" to integers (Aspen style), so the builder
    # templates must NOT add another dot after %s (double dot = parse failure).
    ("SUB_A_T", ' = 20. <22> <4> PRES = 1. <20> <5> BASIS = "MASS-FRAC" FLOWBASE = MASS ',
     ("SUB_A_T",),
     lambda p: ' = %s <22> <4> PRES = 1. <20> <5> BASIS = "MASS-FRAC" FLOWBASE = MASS '
               % af(p["SUB_A_T"])),
    ("SUB_B_T", '"SUBST-B" TEMP = 20. <22> <4> PRES = 1. <20> <5> BASIS = "MASS-FRAC" FLOWBASE',
     ("SUB_B_T",),
     lambda p: '"SUBST-B" TEMP = %s <22> <4> PRES = 1. <20> <5> BASIS = "MASS-FRAC" FLOWBASE'
               % af(p["SUB_B_T"])),
    ("SUB_C_T", 'SSID = "SUBST-C" TEMP = 20. <22> <4> PRES = 1. <20> <5> BASIS = "MASS-FRAC" ',
     ("SUB_C_T",),
     lambda p: 'SSID = "SUBST-C" TEMP = %s <22> <4> PRES = 1. <20> <5> BASIS = "MASS-FRAC" '
               % af(p["SUB_C_T"])),
    # substream TOTFLOWs -- unique by their line suffix (what follows JUNK = 1)
    ("SUB_A_FLOW", 'TOTFLOW = 1000. <-80> <3> TOTAL = 1. <-89> <0> JUNK = 1 \\ \\ SUBSTREAM SSID = ',
     ("SUB_A_FLOW",),
     lambda p: 'TOTFLOW = %s <-80> <3> TOTAL = 1. <-89> <0> JUNK = 1 \\ \\ SUBSTREAM SSID = '
               % af(p["SUB_A_FLOW"])),
    ("SUB_B_FLOW", ' = MASS TOTFLOW = 1000. <-80> <3> TOTAL = 1. <-89> <0> JUNK = 1 \\ \\ SUBSTREAM ',
     ("SUB_B_FLOW",),
     lambda p: ' = MASS TOTFLOW = %s <-80> <3> TOTAL = 1. <-89> <0> JUNK = 1 \\ \\ SUBSTREAM '
               % af(p["SUB_B_FLOW"])),
    ("SUB_C_FLOW", 'FLOWBASE = MASS TOTFLOW = 1000. <-80> <3> TOTAL = 1. <-89> <0> JUNK = 1 \\ \\ ',
     ("SUB_C_FLOW",),
     lambda p: 'FLOWBASE = MASS TOTFLOW = %s <-80> <3> TOTAL = 1. <-89> <0> JUNK = 1 \\ \\ '
               % af(p["SUB_C_FLOW"])),
    # screen cut sizes (SCREEN1 keyed on its COARSE-STRM product name)
    ("SCR1_CUT", 'COARSE-STRM = CACO3 CUT-SIZE = 4. ', ("SCR1_CUT",),
     lambda p: 'COARSE-STRM = CACO3 CUT-SIZE = %s ' % af(p["SCR1_CUT"])),
    ("SCR2_CUT", 'CUT-SIZE = 2. <17> <7> MODEL = IDEAL', ("SCR2_CUT",),
     lambda p: 'CUT-SIZE = %s <17> <7> MODEL = IDEAL' % af(p["SCR2_CUT"])),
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
BLOCKS = ["SCREEN1", "SCREEN2"]
STREAMS = ["MIXTURE", "S3", "CACO3", "AL2O3", "SIO2"]
SUBS = ["SUBST-A", "SUBST-B", "SUBST-C"]
COMPS = ["SIO2", "AL2O3", "CACO3"]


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
        # per-substream component mass flows + PSD result curves (solids-aware)
        for sub in SUBS:
            row = {}
            for c in COMPS:
                n = tree.FindNode(base + r"\MASSFLOW\%s\%s" % (sub, c))
                if n is not None and n.Value:
                    row[c] = n.Value
            if row:
                res["subflows"]["%s\\%s" % (s, sub)] = row
            curve = []
            for i in range(1, 21):
                n = tree.FindNode(base + r"\SUBS-ATTR\%s\%d\PSD" % (sub, i))
                curve.append(n.Value if n is not None else None)
            if any(v is not None for v in curve):
                res["psd"]["%s\\%s" % (s, sub)] = curve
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
    print("%-10s %14s %10s %10s" % ("STREAM", "MASSFLOW(kg/h)", "T(C)", "P(bar)"))
    for s in STREAMS:
        d = r["streams"][s]
        print("%-10s %14.4f %10.2f %10.4f" % (
            s, d.get("RES_MASSFLOW") or 0, d.get("RES_TEMP") or 0,
            d.get("RES_PRES") if d.get("RES_PRES") is not None else 0))
    if r["subflows"]:
        print("per-substream component mass flows (kg/h):")
        for k in sorted(r["subflows"]):
            print("   %-22s %s" % (k, r["subflows"][k]))
    if r["psd"]:
        print("PSD result curves (interval weights, 20 x 0.3 mm):")
        for k in sorted(r["psd"]):
            vals = [v if v is not None else 0 for v in r["psd"][k]]
            nz = [(i + 1, round(v, 4)) for i, v in enumerate(vals) if v]
            print("   %-18s nonzero: %s  sum=%.4f" % (k, nz, sum(vals)))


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
    # PSD curves must equal the declared interval weights
    for s, sub in (("SIO2", "SUBST-A"), ("AL2O3", "SUBST-B"), ("CACO3", "SUBST-C")):
        key = "%s\\%s" % (s, sub)
        curve = r["psd"].get(key)
        if curve is None:
            print("  PSD CURVE MISSING:", key)
            ok = False
            continue
        got = [v if v is not None else 0 for v in curve]
        if any(abs(a - b) > 1e-6 for a, b in zip(got, PSD_DEFAULT[sub])):
            print("  PSD CURVE MISMATCH %s: got %s" % (key, got))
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
        ("SCREEN1: CACO3+S3 == MIXTURE", g("CACO3") + g("S3"), g("MIXTURE")),
        ("SCREEN2: AL2O3+SIO2 == S3", g("AL2O3") + g("SIO2"), g("S3")),
        ("overall: CACO3+AL2O3+SIO2 == MIXTURE",
         g("CACO3") + g("AL2O3") + g("SIO2"), g("MIXTURE")),
    ]
    ok = True
    for name, lhs, rhs in checks:
        rel = abs(lhs - rhs) / max(abs(rhs), 1e-12)
        print("  %-42s %12.4f vs %12.4f  rel=%.2e %s" % (name, lhs, rhs, rel, "OK" if rel < 1e-6 else "**BAD**"))
        ok = ok and rel < 1e-6
    return ok


if __name__ == "__main__":
    # (1) default-parameter reproduction (blueprint bytes unchanged)
    rebuilt = os.path.join(OUT_DIR, "substreams_rebuilt.bkp")
    build_bkp(PARAM_DEFAULT, None, rebuilt)
    r_built = solve(rebuilt, label="REBUILT (case26 template-replace, default params)")
    summarize(r_built)
    ok = check_baseline(r_built)
    ok = closure(r_built) and ok

    # (2) validate against the official source file when present
    if os.path.exists(SOURCE):
        r_src = solve(SOURCE, label="SOURCE Multiple Substreams Demo.bkp")
        ok = compare(r_built, r_src) and ok
    else:
        print("source %s not found, skipping source comparison" % SOURCE)

    # (3) SAFE bkp-parameter tweak: heavier CACO3 load + coarser SCREEN1 cut.
    #     cut 4->5 mm splits CACO3's PSD: intervals fully above 5 mm (0.5 of the
    #     distribution) plus 1/3 of the straddling 4.8-5.1 interval (0.0833)
    #     report coarse -> CACO3 = 0.5833*1500 = 875 kg/h; the 625 kg/h fine
    #     fraction rides S3 through SCREEN2 (all > 2 mm) into the AL2O3 stream.
    tweak = dict(PARAM_DEFAULT)
    tweak.update(SUB_C_FLOW=1500.0, SCR1_CUT=5.0)
    tw_path = os.path.join(OUT_DIR, "substreams_tweak.bkp")
    build_bkp(tweak, None, tw_path)
    try:
        r_tw = solve(tw_path, label="TWEAKED (CACO3 1500 kg/h, SCREEN1 cut 5 mm)")
        summarize(r_tw)
        ok = closure(r_tw) and ok
        ok = (all(v == 0 for v in r_tw["blocks"].values())) and ok
        exp_tw = {"MIXTURE": 3500.0, "S3": 2625.0, "CACO3": 875.0,
                  "AL2O3": 1625.0, "SIO2": 1000.0}
        for s, v in exp_tw.items():
            got = r_tw["streams"][s]["RES_MASSFLOW"] or 0
            mark = "OK" if abs(got - v) < 1e-3 else "**DIFF**"
            print("  tweak %-8s got %12.4f expect %12.4f %s" % (s, got, v, mark))
            ok = (abs(got - v) < 1e-3) and ok
    except Exception as e:
        print("TWEAKED solve failed:", repr(e))
        ok = False

    # (4) COM route demo on a fresh load: substream T/P/TOTFLOW + screen CUT_SIZE
    #     -- all LIVE on the next Run2 (no bkp surgery needed).
    print("\n==== COM ROUTE DEMO (fresh document, same session re-run) ====")
    com_writes = [
        (r"\Data\Streams\MIXTURE\Input\TEMP\SUBST-A", 50.0),      # flat Input\TEMP would AE_UNDERSPEC
        (r"\Data\Streams\MIXTURE\Input\PRES\SUBST-B", 2.0),
        (r"\Data\Streams\MIXTURE\Input\TOTFLOW\SUBST-A", 1200.0),
        (r"\Data\Blocks\SCREEN1\Input\CUT_SIZE\1", 5.0),          # deck-keyed
    ]
    r_com = solve(rebuilt, com_writes=com_writes,
                  label="COM-WRITES (T=50C, P=2bar, SIO2 1200 kg/h, cut 5 mm)")
    summarize(r_com)
    changed = [s for s in STREAMS
               if abs((r_com["streams"][s]["RES_MASSFLOW"] or 0) - (r_built["streams"][s]["RES_MASSFLOW"] or 0)) > 1e-6]
    print("streams changed by the COM writes:", changed)
    ok = (all(v == 0 for v in r_com["blocks"].values())) and (len(changed) >= 4) and ok
    ok = closure(r_com) and ok
    exp_com = {"MIXTURE": 3200.0, "S3": 2616.666667, "CACO3": 583.333333,
               "AL2O3": 1416.666667, "SIO2": 1200.0}
    for s, v in exp_com.items():
        got = r_com["streams"][s]["RES_MASSFLOW"] or 0
        mark = "OK" if abs(got - v) < 1e-3 else "**DIFF**"
        print("  com   %-8s got %12.4f expect %12.4f %s" % (s, got, v, mark))
        ok = (abs(got - v) < 1e-3) and ok

    # (5) PSD route demo: move SUBST-A's (SIO2) distribution from 0-1.8 mm up to
    #     1.8-3.9 mm (intervals 7-12). All of it now passes SCREEN1 (< 4 mm) but
    #     STRADDLES SCREEN2's 2 mm cut: 1/3 of interval 7 (1.8-2.1 mm) plus all
    #     of 8-12 report coarse -> 933.33 kg/h of SIO2 leaves in the AL2O3-named
    #     stream, only 66.67 kg/h stays in SIO2. Size routing, not identity.
    print("\n==== PSD ROUTE DEMO (SUBSATT weight writes, SUBST-A -> 1.8-3.9 mm) ====")
    psd_writes = []
    for i in range(20):
        w = [0.1, 0.15, 0.25, 0.25, 0.15, 0.1][i - 6] if 6 <= i <= 11 else 0.0
        psd_writes.append((r"\Data\Streams\MIXTURE\Input\SUBSATT\SUBST-A\#%d" % i, w))
    r_psd = solve(rebuilt, com_writes=psd_writes,
                  label="PSD-WRITES (SUBST-A weights on intervals 7-12)")
    summarize(r_psd)
    ok = (all(v == 0 for v in r_psd["blocks"].values())) and ok
    ok = closure(r_psd) and ok
    exp_psd = {"MIXTURE": 3000.0, "S3": 2000.0, "CACO3": 1000.0,
               "AL2O3": 1933.333333, "SIO2": 66.666667}
    for s, v in exp_psd.items():
        got = r_psd["streams"][s]["RES_MASSFLOW"] or 0
        mark = "OK" if abs(got - v) < 1e-3 else "**DIFF**"
        print("  psd   %-8s got %12.4f expect %12.4f %s" % (s, got, v, mark))
        ok = (abs(got - v) < 1e-3) and ok
    sio2_in_al = (r_psd["subflows"].get("AL2O3\\SUBST-A") or {}).get("SIO2")
    print("SIO2 (SUBST-A) reporting to the AL2O3-named stream:", sio2_in_al)
    ok = (sio2_in_al is not None and abs(sio2_in_al - 933.333333) < 1e-3) and ok

    print("\nCASE26 VERDICT:", "SUCCESS" if ok else "CHECK FAILURES ABOVE")
    sys.exit(0 if ok else 2)
