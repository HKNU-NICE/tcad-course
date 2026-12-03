# -*- coding: utf-8 -*-
# LAB 9 (Week 12) post-processing: OAT sensitivities -> ML surrogate -> target design.
# Run in the folder that holds lab9_base.log and the 8 OAT logs lab9_<factor>_<90|110>.log :
#     python lab9_post.py                      (sensitivity table + bar chart + target prediction)
#     python lab9_post.py lab9_target.log      (also compares the target run with the prediction)
#     python lab9_post.py --vt=0.40 --ion=300e-6 --knobs=nch,wf   (other target / other knobs)
# Needs numpy, scipy, matplotlib, scikit-learn (Anaconda has all of them).
import sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.optimize import fsolve
from sklearn.linear_model import LinearRegression

VDD, IREF = 1.2, 1e-7
FACT = ["tox", "lg", "nch", "wf"]                         # factor names used in the log names
X0 = dict(tox=3.0, lg=150.0, nch=1e18, wf=4.2)            # baseline (deck units: nm, nm, cm-3, eV)
DX = dict(tox=0.3, lg=15.0, nch=1e17, wf=0.1)             # one-side perturbation (10 %, 10 %, 10 %, 0.1 eV)
TARGET = dict(vt=0.35, ion=357.5e-6)                      # target Vt [V] and Ion [A/um]
KNOBS = ["tox", "wf"]                                     # two factors adjusted to hit the two targets
IOFF_MAX = 1e-11                                          # Ioff specification checked afterwards [A/um]
ARGS = []
for a in sys.argv[1:]:
    if a.startswith("--vt="): TARGET["vt"] = float(a[5:])
    elif a.startswith("--ion="): TARGET["ion"] = float(a[6:])
    elif a.startswith("--knobs="): KNOBS = a[8:].split(",")
    else: ARGS.append(a)


def read_idvg(path):
    elecs, rows = None, []
    for ln in open(path, errors="replace"):
        if ln.startswith("f "):
            elecs = ln.split()[2:]
        elif ln.startswith("d "):
            rows.append([float(x) for x in ln.split()[1:]])
    a = np.array(rows)
    g, d = elecs.index("gate"), elecs.index("drain")
    vg, idd = a[:, 3 * g + 1], np.abs(a[:, 3 * d + 2])
    o = np.argsort(vg)
    return vg[o], idd[o]


def extract(path):
    vg, idd = read_idvg(path)
    ly = np.log10(np.maximum(idd, 1e-30))
    k = np.argmax(ly >= np.log10(IREF))
    vt = vg[k - 1] + (np.log10(IREF) - ly[k - 1]) * (vg[k] - vg[k - 1]) / (ly[k] - ly[k - 1])
    return dict(vt=vt, ion=float(np.interp(VDD, vg, idd)), logioff=np.log10(np.interp(0.0, vg, idd)))


# ===== STEP 5 : normalized sensitivities from the OAT runs =====
y0 = extract("lab9_base.log")
Y = {f: (extract("lab9_%s_90.log" % f), extract("lab9_%s_110.log" % f)) for f in FACT}
S, Sm, Sp = {}, {}, {}                     # central, backward, forward normalized sensitivities
for f in FACT:
    m, p = Y[f]
    rel = DX[f] / X0[f]                    # relative step dx/x0
    for k in ("vt", "ion"):
        S[f, k] = (p[k] - m[k]) / (2 * y0[k] * rel)
        Sm[f, k] = (y0[k] - m[k]) / (y0[k] * rel)
        Sp[f, k] = (p[k] - y0[k]) / (y0[k] * rel)
    ln10 = np.log(10)                      # Ioff : d(ln Ioff)/d(ln x)
    S[f, "ioff"] = ln10 * (p["logioff"] - m["logioff"]) / (2 * rel)
    Sm[f, "ioff"] = ln10 * (y0["logioff"] - m["logioff"]) / rel
    Sp[f, "ioff"] = ln10 * (p["logioff"] - y0["logioff"]) / rel
with open("lab9_sens.csv", "w") as fo:
    fo.write("factor,x0,dx,S_Vt,S_Ion,S_Ioff\n")
    for f in FACT:
        fo.write("%s,%g,%g,%.4f,%.4f,%.4f\n" % (f, X0[f], DX[f], S[f, "vt"], S[f, "ion"], S[f, "ioff"]))
        print("%-4s S_Vt=%+.3f  S_Ion=%+.3f  S_Ioff=%+.2f" % (f, S[f, "vt"], S[f, "ion"], S[f, "ioff"]))

fig, axs = plt.subplots(1, 3, figsize=(14, 4.2))
for ax, k in zip(axs, ("vt", "ion", "ioff")):
    v = [S[f, k] for f in FACT]
    e = [abs(Sp[f, k] - Sm[f, k]) / 2 for f in FACT]    # half spread = nonlinearity indicator
    ax.barh(FACT, v, xerr=e, color=["C0" if x > 0 else "C3" for x in v])
    ax.axvline(0, color="k", lw=0.8); ax.set_title("S(%s)" % k); ax.set_xlabel("normalized sensitivity")
fig.tight_layout(); fig.savefig("lab9_sens.png", dpi=130)


# ===== STEP 6 : separable quadratic ML surrogate and the target design =====
# coded factor u = (x - x0)/dx  ->  u = -1, 0, +1 for the three runs of each factor
U, T = [], {"vt": [], "ion": [], "logioff": []}
U.append([0, 0, 0, 0]); [T[k].append(y0[k]) for k in T]
for i, f in enumerate(FACT):
    for s, r in zip((-1, 1), Y[f]):
        u = [0, 0, 0, 0]; u[i] = s
        U.append(u); [T[k].append(r[k]) for k in T]
U = np.array(U, float)
feat = lambda u: np.hstack([u, u ** 2])                    # features u_i and u_i^2 (no interaction)
model = {k: LinearRegression().fit(feat(U), np.array(T[k])) for k in T}
lin = {k: LinearRegression().fit(U, np.array(T[k])) for k in T}   # first-order (sensitivity) model
idx = [FACT.index(k) for k in KNOBS]


def pred(m, uk):
    u = np.zeros((1, 4)); u[0, idx] = uk
    return {k: (m[k].predict(feat(u)) if m is model else m[k].predict(u))[0] for k in m}


def solve(m):
    g = lambda uk: [pred(m, uk)["vt"] - TARGET["vt"], (pred(m, uk)["ion"] - TARGET["ion"]) / TARGET["ion"]]
    return fsolve(g, [0.0, 0.0])

for name, m in (("linear", lin), ("quadratic", model)):
    uk = solve(m)
    xs = {f: X0[f] + uk[j] * DX[f] for j, f in enumerate(KNOBS)}
    print("%-9s surrogate -> %s" % (name, "  ".join("%s=%.4g" % (f, v) for f, v in xs.items())))
uq = solve(model)
RND = dict(tox="%.2f", lg="%.1f", nch="%.3g", wf="%.3f")    # rounding: 0.01 nm, 0.1 nm, 3 digits, 1 meV
xr = {f: float(RND[f] % (X0[f] + uq[j] * DX[f])) for j, f in enumerate(KNOBS)}      # rounded design
ur = [(xr[f] - X0[f]) / DX[f] for f in KNOBS]
pq, pl = pred(model, ur), pred(lin, ur)
print("target design (rounded): " + "  ".join("%s=%g" % kv for kv in xr.items()))
print("predicted (quadratic): Vt=%.3f V  Ion=%.1f uA/um  Ioff=%.2e A/um"
      % (pq["vt"], pq["ion"] * 1e6, 10 ** pq["logioff"]))
print("predicted (linear)   : Vt=%.3f V  Ion=%.1f uA/um  Ioff=%.2e A/um"
      % (pl["vt"], pl["ion"] * 1e6, 10 ** pl["logioff"]))

# ===== STEP 7 : verification run at the target design (lab9_base.in with run=target) =====
if ARGS:
    v = extract(ARGS[0])
    print("target run           : Vt=%.3f V  Ion=%.1f uA/um  Ioff=%.2e A/um  (Ioff spec %.0e : %s)"
          % (v["vt"], v["ion"] * 1e6, 10 ** v["logioff"], IOFF_MAX, "OK" if 10 ** v["logioff"] <= IOFF_MAX else "FAIL"))
    for name, p in (("quadratic", pq), ("linear", pl)):
        print("error (%-9s)    : dVt=%.1f mV  dIon=%.2f %%  dlogIoff=%.3f dec" % (name, 1e3 * (p["vt"] - v["vt"]),
              100 * (p["ion"] / v["ion"] - 1), p["logioff"] - v["logioff"]))
