# -*- coding: utf-8 -*-
# Final project - extract Vt(lin), Vt(sat), SS, DIBL, Ion, Ioff from the two Id-Vg logs
# written by fin_nmos_flow_template.in (fin_idvg_lo.log at Vd=0.05 V, fin_idvg_hi.log at Vd=Vdd).
#
#   python fin_extract.py <run_folder> <Lg_um> <Vdd_V>
#   python fin_extract.py . 0.18 1.5
#
# Definitions (same as the midterm project):
#   Vt      : constant-current method, Id = W/L * 100 nA  (2D, W = 1 um)
#   SS      : minimum of dVg/dlog10(Id) in the subthreshold part of the Vd=0.05 V curve [mV/dec]
#   DIBL    : (Vt_lin - Vt_sat) / (Vdd - 0.05) [mV/V]
#   Ion     : Id(Vg=Vdd, Vd=Vdd) [uA/um];  Ioff : Id(Vg=0, Vd=Vdd) [A/um]
# Electrode order in the deck is source, drain, gate, substrate -> Vgate = column 6, Idrain = column 5.
import os, sys, json
import numpy as np

def idvg(path):
    rows = [[float(x) for x in ln.split()[1:]] for ln in open(path, errors="replace") if ln.startswith("d ")]
    a = np.array(rows); vg, idd = a[:, 6], np.abs(a[:, 5]); o = np.argsort(vg)
    return vg[o], idd[o]

def extract(folder, Lg, Vdd):
    iref = 1e-7 / Lg
    vl, il = idvg(os.path.join(folder, "fin_idvg_lo.log"))
    vh, ih = idvg(os.path.join(folder, "fin_idvg_hi.log"))
    cc = lambda v, i: float(np.interp(np.log10(iref), np.log10(np.maximum(i, 1e-30)), v))
    m = (il > 1e-14) & (il < iref / 10)
    ss = np.diff(vl[m]) / np.diff(np.log10(il[m])) * 1000
    r = dict(Vt_lin=cc(vl, il), Vt_sat=cc(vh, ih),
             SS=float(np.min(ss[ss > 0])) if (ss > 0).any() else float("nan"),
             Ion=float(np.interp(Vdd, vh, ih)) * 1e6, Ioff=float(np.interp(0.0, vh, ih)))
    r["DIBL"] = (r["Vt_lin"] - r["Vt_sat"]) / (Vdd - 0.05) * 1000
    return r

if __name__ == "__main__":
    folder, Lg, Vdd = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
    r = extract(folder, Lg, Vdd)
    print("Vt_lin = %.3f V   Vt_sat = %.3f V   SS = %.1f mV/dec   DIBL = %.1f mV/V" % (r["Vt_lin"], r["Vt_sat"], r["SS"], r["DIBL"]))
    print("Ion = %.0f uA/um   Ioff = %.2e A/um" % (r["Ion"], r["Ioff"]))
    json.dump(r, open(os.path.join(folder, "fin_metrics.json"), "w"), indent=1)
