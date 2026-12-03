# -*- coding: utf-8 -*-
"""
case14_solids_drying_screening.py  --  Aspen Plus Solids Modeling example
=====================================================================
Conceptual "drying + screening" flowsheet (reproduction of the tutorial SolidsModeling_ExFinal.bkp):

    SLURRY --CFUGE(centrifuge)--> SUPERNAT + LIQUID
    SUPERNAT + AIR --DRYER(dryer)--> DRYSOL + OFFGAS
    DRYSOL --SCREEN(double-deck screen)--> OVER + UNDER + PRODUCT
    OVER --MILL(crusher)--> CRUSHED
    CRUSHED + UNDER --MIX(mixer)--> FINES

------------------------------------------------------------------
Section 32 core conclusions (measured while debugging; see recipes section 32)
------------------------------------------------------------------
1) Aspen's .bkp parser is **sensitive to the physical line layout (fixed-width wrapping + "\\" continuations)**.
   Even a hand-built bkp that is TOKEN-identical to a loadable file (only whole lines too long)
   makes the COM server crash on InitFromFile:
       pywintypes.com_error: (-2147023170, 'The remote procedure call failed.', ...)
   Ruled out: zombie processes / BOM / CRLF / datetime / float trailing zeros / SUBSATT paren spacing.
   **Reliable reproduction = template replacement**: take a known-loadable native fixed-width .bkp as the
   blueprint (the blueprint is embedded in this script as base64, i.e. the full data-section dump of
   ExFinal, decoded at runtime), read it in byte-for-byte + do targeted parameter .replace(), and write it
   back preserving column padding and CRLF byte-for-byte.

2) These nodes **cannot** be addressed via COM directly and must go through bkp text (the blueprint
   already contains them):
   PSD global grid (50 intervals, stored in in) / CISOLID / MOIST component types /
   CIPSD substream SUBS-ATTR (PSD weight vector) / SCREEN DECK-DATA (double-deck screen apertures) /
   MILL OVALL-DISTFN (crusher product size distribution) / DRYER EXITMOIST (outlet moisture) /
   CFUGE SOLIDS-SEP (solid-liquid split ratio). COM-tunable: stream TEMP/PRES/FLOW,
   SCREEN CUT-SIZE, MILL OV-D50, etc. (this script achieves the equivalent via .replace).

3) Unit pitfalls: values are written in MET base units (TEMP=degC, PRES=bar, MASS-FLOW=kg/h),
   declared by IN-UNITS INSET=SET1; PSD particle sizes use the ENG unit set, stored in in (<17> <2>).
   The unit code must match the UNITSET in use, otherwise the COM default K/atm misreads temperature/pressure.

4) Result-reading pitfalls: stream mass flow is at \\Data\\Streams\\<S>\\Output\\RES_MASSFLOW
   (a **direct child node** of Output), and is **not** under STR_MAIN. At the same level there are also
   RES_MOLEFLOW / RES_TEMP / RES_PRES / PER_ERROR / PROPSTAT.
   The global run status is at \\Data\\Results Summary\\Run-Status\\Output (there is no \\Data\\Results node).

This script: (1) generates the Final bkp via parameterized template replacement of the embedded
blueprint; (2) loads and solves it; (3) compares mass flows + convergence status against the source ExFinal.bkp.
Dependencies: pywin32 (Aspen V11 COM; must use an interpreter with pywin32 installed, e.g. system Python).
"""
import os, time, sys, base64
import win32com.client as win32

HERE     = os.path.dirname(os.path.abspath(__file__))
BLUEPRINT_B64 = "IEFTUEVOICIzNy4wIiBEQVRFVElNRSAiMDkvMjkvMjAyNiAgMjM6MTM6NDg6OTkiIE1BQ0hJTkUgIldJTi1YNjQiIFNJVEVJRCAiIiAgICANCiBVU0VSICJFcmljIFllIiAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgDQogPyBTRVRVUCBVTklUUy1TRVQgU0VUMSA/IFwgVU5JVFNFVCBCQVNFU0VUID0gTUVUICgzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgIA0KIDMgMyAzIDMgMyA1IDMgNCAzIDMgMyAzIDMgMyAzIDMgNCAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzICANCiAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyA1IDMgMyAzIDMgMyAzIDUgMyAzIDMgMyAzIDMgMyAzIDMgMyAgDQogMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgMyAzIDMgIA0KIDMgMyAzIDMgMyAzIDcgMyAzIDMgMyAzIDMgMyAzKSBcICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICANCiA/IFNFVFVQIEdMT0JBTCA/IFwgSU4tVU5JVFMgSU5TRVQgPSBTRVQxIFwgPyAlTSBGTE9XU0hFRVQgR0xPQkFMID8gOyAgICAgICAgICAgDQogU0VUMSA7IFwgQkxPQ0sgQkxLSUQgPSBDRlVHRSBJTiA9IChTTFVSUlkgWCkgT1VUID0gKExJUVVJRCBYIFNVUEVSTkFUIFgpIFwgXCAgIA0KIEJMT0NLIEJMS0lEID0gRFJZRVIgSU4gPSAoU1VQRVJOQVQgWCBBSVIgWCkgT1VUID0gKERSWVNPTCBYIE9GRkdBUyBYKSBcIFwgICAgICANCiBCTE9DSyBCTEtJRCA9IFNDUkVFTiBJTiA9IChEUllTT0wgWCkgT1VUID0gKE9WRVIgWCBVTkRFUiBYIFBST0RVQ1QgWCkgXCBcICAgICAgDQogQkxPQ0sgQkxLSUQgPSBNSUxMIElOID0gKE9WRVIgWCkgT1VUID0gKENSVVNIRUQgWCkgXCBcIEJMT0NLIEJMS0lEID0gTUlYIElOID0gIA0KIChDUlVTSEVEIFggVU5ERVIgWCkgT1VUID0gKEZJTkVTIFgpIFwgPyBDT01QT05FTlRTIE1BSU4gPyA7IFNFVDEgOyBcICAgICAgICAgICANCiBDT01QT05FTlRTIENJRCA9IE8yIEFOQU1FID0gIk8yIiAvIENJRCA9IE4yIEFOQU1FID0gIk4yIiAvIENJRCA9IEgyTyBBTkFNRSA9ICAgDQogIkgyTyIgLyBDSUQgPSBTVUNST1NFIEFOQU1FID0gIkMxMkgyMk8xMSIgXCA/IENPTVBPTkVOVFMgQ0lTT0xJRCA/IDsgICAgICAgICAgIA0KIFNFVDEgOyBcIENJU09MSUQtQ09NUCBDSUQgPSAoU1VDUk9TRSkgXCA/IENPTVBPTkVOVFMgTU9JU1QtQ09NUFMgPyA7ICAgICAgICAgICANCiBTRVQxIDsgXCBNT0lTVC1DT01QUyBDT01QID0gKEgyTykgXCA/ICVNIFBST1BFUlRJRVMgTUFJTiA/IFwgR1BST1BFUlRJRVMgICAgICAgDQogR09QU0VUTkFNRSA9IElERUFMIFwgPyAlTSBEQVRBQkFOS1MgPyBcIERBVEFCQU5LUyBGSUxFLVNZTS1OQU0gPSAoICAgICAgICAgICAgIA0KICJBUFYxMTAgUFVSRTM2IiAiQVBWMTEwIEFRVUVPVVMiICJBUFYxMTAgU09MSURTIiAiQVBWMTEwIElOT1JHQU5JQyIgICAgICAgICAgICANCiAiQVBFU1YxMTAgQVAtRU9TIiAiTklTVFYxMTAgTklTVC1UUkMiIE5PQVNQRU5QICkgXCA/IFNFVFVQIFVOSVRTLVNFVCAgICAgICAgICAgDQogU0VUMiA/IFwgVU5JVFNFVCBCQVNFU0VUID0gRU5HICgyIDIgMiAyIDIgMiAyIDIgMiAyIDIgMiAyIDIgMiAyIDIgMiAyIDIgMiAyIDIgIA0KIDIgMiAyIDIgMiAyIDIgMiAyIDIgMiAyIDIgMiAyIDIgMiAyIDIgMiAyIDIgMiAyIDIgMiAyIDIgMiAyIDIgMiAyIDIgMiAyIDIgMiAyICANCiAyIDIgMiAyIDIgMiAyIDIgMiAyIDIgMiAyIDIgMiAyIDIgMiAyIDIgMiAyIDIgMiAyIDIgMiAyIDIgMiAyIDIgMiAyIDIgMiAyIDIgMiAgDQogMiAyIDIgMiAyIDIgMiAyIDIgMiAyIDIgMiAyIDIgMiAyIDIgMiAyIDIgMiAyIDIgMiAyIDIgMiAyIDIgMiAyIDIgMiAyIDIgNSAyIDIgIA0KIDIgMiAyIDIgMiAyKSBcICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICANCiA/IFNUUkVBTS1DTEFTUyBTVUJTLUFUVFIgUFNEIFBTRCA/IDsgU0VUMiA7IFwgSU5URVJWQUxTIElOVEVSVkFMUyA9IDUwIFwgXCAgICAgDQogU0laRS1MSU1JVFMgUEFSVElDTEVTSVpFID0gMC4wIDwxNz4gPDI+IFBBUlRJQ0xFU0laMiA9IC4wMDAxOTY4NTAzOSA8MTc+IDwyPiAvIA0KIFBBUlRJQ0xFU0laRSA9IC4wMDAxOTY4NTAzOSA8MTc+IDwyPiBQQVJUSUNMRVNJWjIgPSAuMDAwMzkzNzAwNzggPDE3PiA8Mj4gLyAgICANCiBQQVJUSUNMRVNJWkUgPSAuMDAwMzkzNzAwNzggPDE3PiA8Mj4gUEFSVElDTEVTSVoyID0gLjAwMDU5MDU1MTE4IDwxNz4gPDI+IC8gICAgDQogUEFSVElDTEVTSVpFID0gLjAwMDU5MDU1MTE4IDwxNz4gPDI+IFBBUlRJQ0xFU0laMiA9IC4wMDA3ODc0MDE1NyA8MTc+IDwyPiAvICAgIA0KIFBBUlRJQ0xFU0laRSA9IC4wMDA3ODc0MDE1NyA8MTc+IDwyPiBQQVJUSUNMRVNJWjIgPSAuMDAwOTg0MjUxOTYgPDE3PiA8Mj4gLyAgICANCiBQQVJUSUNMRVNJWkUgPSAuMDAwOTg0MjUxOTYgPDE3PiA8Mj4gUEFSVElDTEVTSVoyID0gLjAwMTE4MTEwMjM2IDwxNz4gPDI+IC8gICAgDQogUEFSVElDTEVTSVpFID0gLjAwMTE4MTEwMjM2IDwxNz4gPDI+IFBBUlRJQ0xFU0laMiA9IC4wMDEzNzc5NTI3NSA8MTc+IDwyPiAvICAgIA0KIFBBUlRJQ0xFU0laRSA9IC4wMDEzNzc5NTI3NSA8MTc+IDwyPiBQQVJUSUNMRVNJWjIgPSAuMDAxNTc0ODAzMTQgPDE3PiA8Mj4gLyAgICANCiBQQVJUSUNMRVNJWkUgPSAuMDAxNTc0ODAzMTQgPDE3PiA8Mj4gUEFSVElDTEVTSVoyID0gLjAwMTc3MTY1MzU0IDwxNz4gPDI+IC8gICAgDQogUEFSVElDTEVTSVpFID0gLjAwMTc3MTY1MzU0IDwxNz4gPDI+IFBBUlRJQ0xFU0laMiA9IC4wMDE5Njg1MDM5MyA8MTc+IDwyPiAvICAgIA0KIFBBUlRJQ0xFU0laRSA9IC4wMDE5Njg1MDM5MyA8MTc+IDwyPiBQQVJUSUNMRVNJWjIgPSAuMDAyMTY1MzU0MzMgPDE3PiA8Mj4gLyAgICANCiBQQVJUSUNMRVNJWkUgPSAuMDAyMTY1MzU0MzMgPDE3PiA8Mj4gUEFSVElDTEVTSVoyID0gLjAwMjM2MjIwNDcyIDwxNz4gPDI+IC8gICAgDQogUEFSVElDTEVTSVpFID0gLjAwMjM2MjIwNDcyIDwxNz4gPDI+IFBBUlRJQ0xFU0laMiA9IC4wMDI1NTkwNTUxMSA8MTc+IDwyPiAvICAgIA0KIFBBUlRJQ0xFU0laRSA9IC4wMDI1NTkwNTUxMSA8MTc+IDwyPiBQQVJUSUNMRVNJWjIgPSAuMDAyNzU1OTA1NTEgPDE3PiA8Mj4gLyAgICANCiBQQVJUSUNMRVNJWkUgPSAuMDAyNzU1OTA1NTEgPDE3PiA8Mj4gUEFSVElDTEVTSVoyID0gLjAwMjk1Mjc1NTkwIDwxNz4gPDI+IC8gICAgDQogUEFSVElDTEVTSVpFID0gLjAwMjk1Mjc1NTkwIDwxNz4gPDI+IFBBUlRJQ0xFU0laMiA9IC4wMDMxNDk2MDYyOSA8MTc+IDwyPiAvICAgIA0KIFBBUlRJQ0xFU0laRSA9IC4wMDMxNDk2MDYyOSA8MTc+IDwyPiBQQVJUSUNMRVNJWjIgPSAuMDAzMzQ2NDU2NjkgPDE3PiA8Mj4gLyAgICANCiBQQVJUSUNMRVNJWkUgPSAuMDAzMzQ2NDU2NjkgPDE3PiA8Mj4gUEFSVElDTEVTSVoyID0gLjAwMzU0MzMwNzA4IDwxNz4gPDI+IC8gICAgDQogUEFSVElDTEVTSVpFID0gLjAwMzU0MzMwNzA4IDwxNz4gPDI+IFBBUlRJQ0xFU0laMiA9IC4wMDM3NDAxNTc0OCA8MTc+IDwyPiAvICAgIA0KIFBBUlRJQ0xFU0laRSA9IC4wMDM3NDAxNTc0OCA8MTc+IDwyPiBQQVJUSUNMRVNJWjIgPSAuMDAzOTM3MDA3ODcgPDE3PiA8Mj4gLyAgICANCiBQQVJUSUNMRVNJWkUgPSAuMDAzOTM3MDA3ODcgPDE3PiA8Mj4gUEFSVElDTEVTSVoyID0gLjAwNDEzMzg1ODI2IDwxNz4gPDI+IC8gICAgDQogUEFSVElDTEVTSVpFID0gLjAwNDEzMzg1ODI2IDwxNz4gPDI+IFBBUlRJQ0xFU0laMiA9IC4wMDQzMzA3MDg2NiA8MTc+IDwyPiAvICAgIA0KIFBBUlRJQ0xFU0laRSA9IC4wMDQzMzA3MDg2NiA8MTc+IDwyPiBQQVJUSUNMRVNJWjIgPSAuMDA0NTI3NTU5MDUgPDE3PiA8Mj4gLyAgICANCiBQQVJUSUNMRVNJWkUgPSAuMDA0NTI3NTU5MDUgPDE3PiA8Mj4gUEFSVElDTEVTSVoyID0gLjAwNDcyNDQwOTQ0IDwxNz4gPDI+IC8gICAgDQogUEFSVElDTEVTSVpFID0gLjAwNDcyNDQwOTQ0IDwxNz4gPDI+IFBBUlRJQ0xFU0laMiA9IC4wMDQ5MjEyNTk4NCA8MTc+IDwyPiAvICAgIA0KIFBBUlRJQ0xFU0laRSA9IC4wMDQ5MjEyNTk4NCA8MTc+IDwyPiBQQVJUSUNMRVNJWjIgPSAuMDA1MTE4MTEwMjMgPDE3PiA8Mj4gLyAgICANCiBQQVJUSUNMRVNJWkUgPSAuMDA1MTE4MTEwMjMgPDE3PiA8Mj4gUEFSVElDTEVTSVoyID0gLjAwNTMxNDk2MDYyIDwxNz4gPDI+IC8gICAgDQogUEFSVElDTEVTSVpFID0gLjAwNTMxNDk2MDYyIDwxNz4gPDI+IFBBUlRJQ0xFU0laMiA9IC4wMDU1MTE4MTEwMiA8MTc+IDwyPiAvICAgIA0KIFBBUlRJQ0xFU0laRSA9IC4wMDU1MTE4MTEwMiA8MTc+IDwyPiBQQVJUSUNMRVNJWjIgPSAuMDA1NzA4NjYxNDEgPDE3PiA8Mj4gLyAgICANCiBQQVJUSUNMRVNJWkUgPSAuMDA1NzA4NjYxNDEgPDE3PiA8Mj4gUEFSVElDTEVTSVoyID0gLjAwNTkwNTUxMTgxIDwxNz4gPDI+IC8gICAgDQogUEFSVElDTEVTSVpFID0gLjAwNTkwNTUxMTgxIDwxNz4gPDI+IFBBUlRJQ0xFU0laMiA9IC4wMDYxMDIzNjIyMCA8MTc+IDwyPiAvICAgIA0KIFBBUlRJQ0xFU0laRSA9IC4wMDYxMDIzNjIyMCA8MTc+IDwyPiBQQVJUSUNMRVNJWjIgPSAuMDA2Mjk5MjEyNTkgPDE3PiA8Mj4gLyAgICANCiBQQVJUSUNMRVNJWkUgPSAuMDA2Mjk5MjEyNTkgPDE3PiA8Mj4gUEFSVElDTEVTSVoyID0gLjAwNjQ5NjA2Mjk5IDwxNz4gPDI+IC8gICAgDQogUEFSVElDTEVTSVpFID0gLjAwNjQ5NjA2Mjk5IDwxNz4gPDI+IFBBUlRJQ0xFU0laMiA9IC4wMDY2OTI5MTMzOCA8MTc+IDwyPiAvICAgIA0KIFBBUlRJQ0xFU0laRSA9IC4wMDY2OTI5MTMzOCA8MTc+IDwyPiBQQVJUSUNMRVNJWjIgPSAuMDA2ODg5NzYzNzcgPDE3PiA8Mj4gLyAgICANCiBQQVJUSUNMRVNJWkUgPSAuMDA2ODg5NzYzNzcgPDE3PiA8Mj4gUEFSVElDTEVTSVoyID0gLjAwNzA4NjYxNDE3IDwxNz4gPDI+IC8gICAgDQogUEFSVElDTEVTSVpFID0gLjAwNzA4NjYxNDE3IDwxNz4gPDI+IFBBUlRJQ0xFU0laMiA9IC4wMDcyODM0NjQ1NiA8MTc+IDwyPiAvICAgIA0KIFBBUlRJQ0xFU0laRSA9IC4wMDcyODM0NjQ1NiA8MTc+IDwyPiBQQVJUSUNMRVNJWjIgPSAuMDA3NDgwMzE0OTYgPDE3PiA8Mj4gLyAgICANCiBQQVJUSUNMRVNJWkUgPSAuMDA3NDgwMzE0OTYgPDE3PiA8Mj4gUEFSVElDTEVTSVoyID0gLjAwNzY3NzE2NTM1IDwxNz4gPDI+IC8gICAgDQogUEFSVElDTEVTSVpFID0gLjAwNzY3NzE2NTM1IDwxNz4gPDI+IFBBUlRJQ0xFU0laMiA9IC4wMDc4NzQwMTU3NCA8MTc+IDwyPiAvICAgIA0KIFBBUlRJQ0xFU0laRSA9IC4wMDc4NzQwMTU3NCA8MTc+IDwyPiBQQVJUSUNMRVNJWjIgPSAuMDA4MDcwODY2MTQgPDE3PiA8Mj4gLyAgICANCiBQQVJUSUNMRVNJWkUgPSAuMDA4MDcwODY2MTQgPDE3PiA8Mj4gUEFSVElDTEVTSVoyID0gLjAwODI2NzcxNjUzIDwxNz4gPDI+IC8gICAgDQogUEFSVElDTEVTSVpFID0gLjAwODI2NzcxNjUzIDwxNz4gPDI+IFBBUlRJQ0xFU0laMiA9IC4wMDg0NjQ1NjY5MiA8MTc+IDwyPiAvICAgIA0KIFBBUlRJQ0xFU0laRSA9IC4wMDg0NjQ1NjY5MiA8MTc+IDwyPiBQQVJUSUNMRVNJWjIgPSAuMDA4NjYxNDE3MzIgPDE3PiA8Mj4gLyAgICANCiBQQVJUSUNMRVNJWkUgPSAuMDA4NjYxNDE3MzIgPDE3PiA8Mj4gUEFSVElDTEVTSVoyID0gLjAwODg1ODI2NzcxIDwxNz4gPDI+IC8gICAgDQogUEFSVElDTEVTSVpFID0gLjAwODg1ODI2NzcxIDwxNz4gPDI+IFBBUlRJQ0xFU0laMiA9IC4wMDkwNTUxMTgxMSA8MTc+IDwyPiAvICAgIA0KIFBBUlRJQ0xFU0laRSA9IC4wMDkwNTUxMTgxMSA8MTc+IDwyPiBQQVJUSUNMRVNJWjIgPSAuMDA5MjUxOTY4NTAgPDE3PiA8Mj4gLyAgICANCiBQQVJUSUNMRVNJWkUgPSAuMDA5MjUxOTY4NTAgPDE3PiA8Mj4gUEFSVElDTEVTSVoyID0gLjAwOTQ0ODgxODg5IDwxNz4gPDI+IC8gICAgDQogUEFSVElDTEVTSVpFID0gLjAwOTQ0ODgxODg5IDwxNz4gPDI+IFBBUlRJQ0xFU0laMiA9IC4wMDk2NDU2NjkyOSA8MTc+IDwyPiAvICAgIA0KIFBBUlRJQ0xFU0laRSA9IC4wMDk2NDU2NjkyOSA8MTc+IDwyPiBQQVJUSUNMRVNJWjIgPSAuMDA5ODQyNTE5NjggPDE3PiA8Mj4gXCA/ICANCiBTRVRVUCBHTE9CQUwgPyBcIFNUUkVBTS1DTEFTUyBTQ0xBU1MgPSBNSVhDSVBTRCBcID8gU1RSRUFNIE1BVEVSSUFMIEFJUiA/IDsgICAgDQogU0VUMSA7IFwgU1VCU1RSRUFNIFNTSUQgPSBNSVhFRCBURU1QID0gMTAwLjAgPDIyPiA8ND4gUFJFUyA9IDEuMCA8MjA+IDw1PiAgICAgIA0KIEZMT1dCQVNFID0gTUFTUyBUT1RGTE9XID0gMTAwMC4wIDwtODA+IDwzPiBCQVNJUyA9IE1PTEUtRlJBQyBcIFwgTU9MRS1GTE9XICAgICANCiBTU0lEMSA9IE1JWEVEIENJRCA9IE8yIEZMT1cgPSAuMjEwIDwtND4gPDA+IC8gU1NJRDEgPSBNSVhFRCBDSUQgPSBOMiBGTE9XID0gICAgDQogLjc5MCA8LTQ+IDwwPiBcID8gU1RSRUFNIE1BVEVSSUFMIFNMVVJSWSA/IDsgU0VUMSA7IFwgU1VCU1RSRUFNIFNTSUQgPSBNSVhFRCAgIA0KIFRFTVAgPSAyNS4wIDwyMj4gPDQ+IFBSRVMgPSAxLjAgPDIwPiA8NT4gRkxPV0JBU0UgPSBNQVNTIFRPVEZMT1cgPSAgICAgICAgICAgICANCiAxMDAwLjAgPC04MD4gPDM+IEJBU0lTID0gTUFTUy1GUkFDIFwgXCBNT0xFLUZMT1cgU1NJRDEgPSBNSVhFRCBDSUQgPSBIMk8gRkxPVyAgDQogPSAxLjAgPC0zPiA8MD4gXCBcIFNVQlNUUkVBTSBTU0lEID0gQ0lQU0QgVEVNUCA9IDI1LjAgPDIyPiA8ND4gUFJFUyA9ICAgICAgICAgIA0KIDEuMCA8MjA+IDw1PiBGTE9XQkFTRSA9IE1BU1MgVE9URkxPVyA9IDIwMDAuMCA8LTgwPiA8Mz4gQkFTSVMgPSBNQVNTLUZSQUMgXCBcICANCiBNT0xFLUZMT1cgU1NJRDEgPSBDSVBTRCBDSUQgPSBIMk8gRkxPVyA9IC4xMCA8LTM+IDwwPiAvIFNTSUQxID0gQ0lQU0QgQ0lEID0gICAgDQogU1VDUk9TRSBGTE9XID0gLjkwIDwtMz4gPDA+IFwgXCBTVUJTLUFUVFIgU0FUVFNVQiA9IENJUFNEIFBTRElEID0gUFNEIFNVQlNBVFQgIA0KID0gKC4wMDE5OTExMzAgPDA+IDwwPiAuMDAwOTAyOTAyMCA8MD4gPDA+IC4wMDEyNTY5MTAgPDA+IDwwPiAuMDAxNzI0NzUwIDwwPiAgICANCiA8MD4gLjAwMjMzMjkyMCA8MD4gPDA+IC4wMDMxMTA0ODAgPDA+IDwwPiAuMDA0MDg3OTkwIDwwPiA8MD4gLjAwNTI5NTk2MCA8MD4gICAgDQogPDA+IC4wMDY3NjI5MjAgPDA+IDwwPiAuMDA4NTEyODgwIDwwPiA8MD4gLjAxMDU2MjYwIDwwPiA8MD4gLjAxMjkxODgwIDwwPiA8MD4gIA0KIC4wMTU1NzQ4MCA8MD4gPDA+IC4wMTg1MDg4MCA8MD4gPDA+IC4wMjE2ODE0MCA8MD4gPDA+IC4wMjUwMzUyMCA8MD4gPDA+ICAgICAgICANCiAuMDI4NDk0OTAgPDA+IDwwPiAuMDMxOTY5NzAgPDA+IDwwPiAuMDM1MzU2MCA8MD4gPDA+IC4wMzg1NDI3MCA8MD4gPDA+ICAgICAgICAgDQogLjA0MTQxNjUwIDwwPiA8MD4gLjA0Mzg2OTEwIDwwPiA8MD4gLjA0NTgwMzQwIDwwPiA8MD4gLjA0NzE0MCA8MD4gPDA+ICAgICAgICAgIA0KIC4wNDc4MjMwIDwwPiA8MD4gLjA0NzgyMzAgPDA+IDwwPiAuMDQ3MTQwIDwwPiA8MD4gLjA0NTgwMzQwIDwwPiA8MD4gICAgICAgICAgICANCiAuMDQzODY5MTAgPDA+IDwwPiAuMDQxNDE2NTAgPDA+IDwwPiAuMDM4NTQyNzAgPDA+IDwwPiAuMDM1MzU2MCA8MD4gPDA+ICAgICAgICAgDQogLjAzMTk2OTcwIDwwPiA8MD4gLjAyODQ5NDkwIDwwPiA8MD4gLjAyNTAzNTIwIDwwPiA8MD4gLjAyMTY4MTQwIDwwPiA8MD4gICAgICAgIA0KIC4wMTg1MDg4MCA8MD4gPDA+IC4wMTU1NzQ4MCA8MD4gPDA+IC4wMTI5MTg4MCA8MD4gPDA+IC4wMTA1NjI2MCA8MD4gPDA+ICAgICAgICANCiAuMDA4NTEyODgwIDwwPiA8MD4gLjAwNjc2MjkyMCA8MD4gPDA+IC4wMDUyOTU5NjAgPDA+IDwwPiAuMDA0MDg3OTkwIDwwPiA8MD4gICAgDQogLjAwMzExMDQ4MCA8MD4gPDA+IC4wMDIzMzI5MjAgPDA+IDwwPiAuMDAxNzI0NzUwIDwwPiA8MD4gLjAwMTI1NjkxMCA8MD4gPDA+ICAgIA0KIC4wMDA5MDI5MDIwIDwwPiA8MD4gLjAwMDYzOTMzODAgPDA+IDwwPiApIFwgPyBCTE9DSyBNSVhFUiBNSVggPyA7IFNFVDEgOyBcICAgICANCiBQQVJBTSBcID8gQkxPQ0sgQ1JVU0hFUiBNSUxMID8gOyBTRVQxIDsgXCBQQVJBTSBQU0QtQ0FMQy1NRVQgPSBVU0VSLVNQRUMgXCBcICAgDQogQldJIFNTSUQgPSBNSVhFRCAvIFNTSUQgPSBDSVBTRCBcIFwgT1ZBTEwtRElTVEZOIE9WLURJU1RGVU5JRCA9IDEgT1YtRElTVEZVTiA9IA0KIE5PUk1BTCBPVi1ENTAgPSAuMDAwNTAgPDE3PiA8Mz4gT1YtU1REREVWID0gLjAwMDI1MCA8MTc+IDwzPiBcID8gQkxPQ0sgU0NSRUVOICANCiBTQ1JFRU4gPyA7IFNFVDEgOyBcIFBBUkFNIFwgXCBERUNLLURBVEEgREVDS05PID0gMSBDVVQtU0laRSA9IC4wMDIwIDwxNz4gPDM+ICAgDQogTU9ERUwgPSBJREVBTCBDT0FSU0UtU1RSTSA9IE9WRVIgLyBERUNLTk8gPSAyIENVVC1TSVpFID0gLjAwMTAgPDE3PiA8Mz4gTU9ERUwgIA0KID0gSURFQUwgQ09BUlNFLVNUUk0gPSBQUk9EVUNUIFwgPyBCTE9DSyBEUllFUiBEUllFUiA/IDsgU0VUMSA7IFwgT1BFUkFUSU9OICAgICANCiBIRUFUSU4gPSAwLjAgPDEzPiA8Mz4gXCBcIEVYSVRNT0lTVCBDT01QLUlEID0gSDJPIFNVQlMtSUQgPSBDSVBTRCBFWC1NQVNTRlJBQyAgDQogPSAuMDEwIDwwPiA8MD4gXCA/IEJMT0NLIENGVUdFIENGVUdFID8gOyBTRVQxIDsgXCBQQVJBTSBUWVBFID0gU09MSURTLVNFUCBQUkVTIA0KID0gMS4wIDwyMD4gPDU+IFwgXCBTT0xJRFMtU0VQIFNPTElELVNQTElUID0gMS4wIDwwPiA8MD4gRkxVSUQtU1BMSVQgPSAgICAgICAgICANCiAxLjAgPDA+IDwwPiBcID8gRU8tQ09OVi1PUFRJID8gOyBTRVQxIDsgPyBTT0xWRSA/IDsgU0VUMSA7IFwgUlVOLU1PREUgTU9ERSA9ICAgDQogU0lNIFwgPyBSRVBPUlQgU1RSRUFNLVJFUE9SID8gOyBTRVQxIDsgXCBPUFRJT05TIE1PTEVGTE9XID0gTU9MRUZMT1cgXCAiXEAiICAgIA0K"
# The blueprint (full data-section dump of ExFinal, native fixed-width .bkp) is embedded in base64,
# so the skill can run without shipping a .bkp file; an external blueprint may be placed at this path
# (optional override):
BLUEPRINT = os.path.join(HERE, "solids_native.bkp")
def _load_blueprint():
    """Decode the embedded blueprint into latin-1 text (default parameter path)."""
    return base64.b64decode(BLUEPRINT_B64).decode("latin-1")
# Tutorial source file (optional; used only to validate against the official ExFinal; comparison is skipped if missing)
EXFINAL = r"C:\Users\Eric Ye\Desktop\Overview of Solids Modeling in Aspen Plus\SolidsModeling_ExFinal.bkp"
REBUILT = os.path.join(HERE, "solids_case14.bkp")            # default-parameter reproduction (= blueprint)
TWEAKED = os.path.join(HERE, "solids_case14_tweak.bkp")      # demo of parameter tweaking

# ---------- Parameterized blueprint ----------
PARAM_DEFAULT = dict(
    AIR_T=100.0, AIR_P=1.0, AIR_FLOW=1000.0, AIR_O2=0.210, AIR_N2=0.790,
    SLR_T=25.0, SLR_P=1.0, SLR_MIXFLOW=1000.0, SLR_H2O=1.0,
    SLR_CIPSD_FLOW=2000.0, SLR_CIPSD_H2O=0.10, SLR_CIPSD_SUC=0.90,
    MILL_D50=0.00050, MILL_STD=0.000250,
    SCR_CUT1=0.0020, SCR_CUT2=0.0010,
    DRY_EXIT=0.010,
    CFUGE_SOLID=1.0, CFUGE_FLUID=1.0,
)

def af(x):
    """Number -> Aspen-style string: append .0 to integers; strip trailing zeros from decimals, keep leading dot."""
    s = ("%.6f" % x).rstrip("0").rstrip(".")
    if s.startswith("."):
        s = "." + s
    if "." not in s:
        s += ".0"
    return s

# Replacement anchors: each must be a unique fragment within a **single physical line** (bkp records
# wrap across lines, so anchors spanning CRLF cannot match). On the default-value path new==old,
# guaranteeing a byte-level match with the blueprint.
# (key, old_fragment, [dependent parameter keys], builder(params)->new fragment)
REPL_SPECS = [
    ("AIR_TP", "TEMP = 100.0 <22> <4> PRES = 1.0 <20> <5>", ("AIR_T", "AIR_P"),
     lambda p: "TEMP = %s <22> <4> PRES = %s <20> <5>" % (af(p["AIR_T"]), af(p["AIR_P"]))),
    ("AIR_FLOW", "FLOWBASE = MASS TOTFLOW = 1000.0 <-80> <3>", ("AIR_FLOW",),
     lambda p: "FLOWBASE = MASS TOTFLOW = %s <-80> <3>" % af(p["AIR_FLOW"])),
    ("AIR_O2", "CID = O2 FLOW = .210 <-4> <0>", ("AIR_O2",),
     lambda p: "CID = O2 FLOW = %s <-4> <0>" % af(p["AIR_O2"])),
    ("AIR_N2", ".790 <-4> <0>", ("AIR_N2",),
     lambda p: "%s <-4> <0>" % af(p["AIR_N2"])),
    ("SLR_MIX_TP", "TEMP = 25.0 <22> <4> PRES = 1.0 <20> <5> FLOWBASE = MASS TOTFLOW =",
     ("SLR_T", "SLR_P"),
     lambda p: "TEMP = %s <22> <4> PRES = %s <20> <5> FLOWBASE = MASS TOTFLOW =" % (af(p["SLR_T"]), af(p["SLR_P"]))),
    ("SLR_MIX_FLOW", "1000.0 <-80> <3> BASIS = MASS-FRAC", ("SLR_MIXFLOW",),
     lambda p: "%s <-80> <3> BASIS = MASS-FRAC" % af(p["SLR_MIXFLOW"])),
    ("SLR_MIX_H2O", "1.0 <-3> <0>", ("SLR_H2O",),
     lambda p: "%s <-3> <0>" % af(p["SLR_H2O"])),
    ("SLR_CIPSD_FLOW", "FLOWBASE = MASS TOTFLOW = 2000.0 <-80> <3>", ("SLR_CIPSD_FLOW",),
     lambda p: "FLOWBASE = MASS TOTFLOW = %s <-80> <3>" % af(p["SLR_CIPSD_FLOW"])),
    ("SLR_CIPSD_H2O", "CID = H2O FLOW = .10 <-3> <0>", ("SLR_CIPSD_H2O",),
     lambda p: "CID = H2O FLOW = %s <-3> <0>" % af(p["SLR_CIPSD_H2O"])),
    ("SLR_CIPSD_SUC", "SUCROSE FLOW = .90 <-3> <0>", ("SLR_CIPSD_SUC",),
     lambda p: "SUCROSE FLOW = %s <-3> <0>" % af(p["SLR_CIPSD_SUC"])),
    ("MILL_D50", "OV-D50 = .00050 <17> <3>", ("MILL_D50",),
     lambda p: "OV-D50 = %s <17> <3>" % af(p["MILL_D50"])),
    ("MILL_STD", "OV-STDDEV = .000250 <17> <3>", ("MILL_STD",),
     lambda p: "OV-STDDEV = %s <17> <3>" % af(p["MILL_STD"])),
    ("SCR_C1", "CUT-SIZE = .0020 <17> <3>", ("SCR_CUT1",),
     lambda p: "CUT-SIZE = %s <17> <3>" % af(p["SCR_CUT1"])),
    ("SCR_C2", "CUT-SIZE = .0010 <17> <3>", ("SCR_CUT2",),
     lambda p: "CUT-SIZE = %s <17> <3>" % af(p["SCR_CUT2"])),
    ("DRY", ".010 <0> <0>", ("DRY_EXIT",),
     lambda p: "%s <0> <0>" % af(p["DRY_EXIT"])),
    ("CFUGE_SOLID", "SOLID-SPLIT = 1.0 <0> <0>", ("CFUGE_SOLID",),
     lambda p: "SOLID-SPLIT = %s <0> <0>" % af(p["CFUGE_SOLID"])),
    # FLUID-SPLIT's 1.0 <0> <0> is on the next physical line (the record wraps); anchor it via its continuation context
    ("CFUGE_FLUID", "1.0 <0> <0> \\ ? EO-CONV-OPTI", ("CFUGE_FLUID",),
     lambda p: "%s <0> <0> \\ ? EO-CONV-OPTI" % af(p["CFUGE_FLUID"])),
]

def build_bkp(params=PARAM_DEFAULT, src=None, out=None):
    """Read the blueprint in byte-for-byte, do targeted per-parameter replacements, preserving all column padding and CRLF."""
    raw = _load_blueprint() if src is None else open(src, "rb").read().decode("latin-1")
    for key, old, pkeys, builder in REPL_SPECS:
        assert old in raw, "blueprint anchor missing: %s" % key
        new = old if all(params[k] == PARAM_DEFAULT[k] for k in pkeys) else builder(params)
        raw = raw.replace(old, new, 1)
    data = raw.encode("latin-1")
    if out:
        open(out, "wb").write(data)
        print("wrote", out, len(data), "bytes")
    return data

# ---------- Load + solve + read results ----------
def solve(path):
    app = win32.DispatchEx("Apwn.Document")
    app.SuppressDialogs = 1
    app.InitFromFile(path)
    t0 = time.time()
    app.Engine.Run2()
    dt = time.time() - t0
    tree = app.Tree
    results = {"time": dt, "blocks": {}, "streams": {}, "runstatus": {}}
    blocks = [e.Name for e in tree.FindNode(r"\Data\Blocks").Elements]
    streams = [e.Name for e in tree.FindNode(r"\Data\Streams").Elements]
    for b in blocks:
        n = tree.FindNode(r"\Data\Blocks\%s\Output\BLKSTAT" % b)
        results["blocks"][b] = (n.Value if n is not None else None)
    for s in streams:
        # RES_MASSFLOW etc. are [direct child nodes] of Output, not under STR_MAIN
        base = r"\Data\Streams\%s\Output" % s
        d = {}
        for fld in ["RES_MASSFLOW", "RES_MOLEFLOW", "RES_TEMP", "RES_PRES", "PER_ERROR", "PROPSTAT"]:
            n = tree.FindNode(base + "\\" + fld)
            d[fld] = (n.Value if n is not None else None)
        results["streams"][s] = d
    rs = tree.FindNode(r"\Data\Results Summary\Run-Status\Output")
    if rs is not None:
        for el in rs.Elements:
            try:
                results["runstatus"][el.Name] = el.Value
            except Exception:
                pass
    app.Quit()
    return results

def summarize(name, r):
    print("\n==== %s ==== (solve %.1fs)" % (name, r["time"]))
    bad = [b for b, v in r["blocks"].items() if v != 0]
    print("BLKSTAT:", r["blocks"], "  -> ALL OK" if not bad else "BAD:%s" % bad)
    print("%-10s %12s %10s %10s %8s" % ("STREAM", "MASSFLOW", "TEMP", "PRES", "PERERR"))
    for s in sorted(r["streams"]):
        d = r["streams"][s]
        print("%-10s %12.3f %10.3f %10.4f %8s" % (
            s, d.get("RES_MASSFLOW") or 0, d.get("RES_TEMP") or 0,
            d.get("RES_PRES") if d.get("RES_PRES") is not None else 0, d.get("PER_ERROR")))

def compare(a, b):
    print("\n==== COMPARE rebuilt vs ExFinal (mass flows) ====")
    maxdiff = 0.0
    for s in sorted(set(a["streams"]) | set(b["streams"])):
        va = (a["streams"].get(s, {}).get("RES_MASSFLOW") or 0)
        vb = (b["streams"].get(s, {}).get("RES_MASSFLOW") or 0)
        diff = abs(va - vb)
        maxdiff = max(maxdiff, diff)
        flag = "OK" if diff < 1e-3 else "**DIFF**"
        print("%-10s  rebuilt=%12.4f  exfinal=%12.4f  diff=%10.5f  %s" % (s, va, vb, diff, flag))
    ca = [v for v in a["blocks"].values() if v != 0]
    cb = [v for v in b["blocks"].values() if v != 0]
    print("blocks converged: rebuilt=%s exfinal=%s" % (not ca, not cb))
    print("MAX MASSFLOW DIFF = %.6f  -> %s" % (maxdiff, "MATCH" if maxdiff < 1e-3 else "MISMATCH"))
    return maxdiff < 1e-3

if __name__ == "__main__":
    # (1) default-parameter reproduction (blueprint bytes unchanged)
    build_bkp(PARAM_DEFAULT, None, REBUILT)
    r_built = solve(REBUILT)
    summarize("REBUILT (case14 template-replace, default params)", r_built)

    # (2) validate against the source ExFinal
    if os.path.exists(EXFINAL):
        r_ex = solve(EXFINAL)
        summarize("ExFinal (source)", r_ex)
        ok = compare(r_built, r_ex)
        print("\nREPRODUCTION (blueprint vs ExFinal): %s" % ("SUCCESS" if ok else "MISMATCH"))
    else:
        print("ExFinal not found, skipping comparison")
        ok = True

    # (3) parameter-tweak demo (change the screen apertures + outlet moisture), proving the template method is parameterizable and still solves stably
    tweak = dict(PARAM_DEFAULT)
    tweak.update(SCR_CUT1=0.0018, SCR_CUT2=0.0009, DRY_EXIT=0.005)
    build_bkp(tweak, None, TWEAKED)
    try:
        r_tw = solve(TWEAKED)
        summarize("TWEAKED (cut1=1.8mm cut2=0.9mm dry=0.5%%)", r_tw)
    except Exception as e:
        print("TWEAKED solve failed:", repr(e))

    sys.exit(0 if ok else 2)
