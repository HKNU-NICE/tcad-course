# -*- coding: utf-8 -*-
# LAB 8 (Week 11) post-processing: DOE table -> response maps -> ML surrogate -> optimum.
# Run in the folder that holds the 9 logs lab8_t<toxnm>_L<lgnm>.log :
#     python lab8_post.py                 (DOE table, maps, surrogate, predicted optimum)
#     python lab8_post.py lab8_verify.log (also compares the verification run with the prediction)
#     python lab8_post.py --ioff_max=3e-12 task2_verify.log   (task 2 : tighter Ioff specification)
#     python lab8_post.py --prefix=task1_N                     (task 1 : logs task1_N<Nch/1e16>_L<lgnm>.log)
# Needs numpy, matplotlib, scikit-learn (Anaconda has all three).
import glob, re, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import PolynomialFeatures
from sklearn.linear_model import LinearRegression

VDD = 1.2          # Id-Vg was taken at Vd = Vdd [V]
IREF = 1e-7        # constant-current Vt criterion [A/um]
SPEC = dict(vt_min=0.25, vt_max=0.45, ioff_max=3e-11)   # target specification
PREFIX = "lab8_t"                                            # log names : <PREFIX><A>_L<lgnm>.log
for a in sys.argv[1:]:                                       # optional overrides, e.g. --ioff_max=3e-12
    if a.startswith("--") and "=" in a:
        k, v = a[2:].split("=")
        if k == "prefix":
            PREFIX = v
        else:
            SPEC[k] = float(v)
ANAME = "Tox_nm" if PREFIX == "lab8_t" else "A"              # first factor column name
CSV = "lab8_doe.csv" if PREFIX == "lab8_t" else PREFIX.split("_")[0] + "_doe.csv"
ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]


# ===== STEP 8 : DOE table from the 9 logs, then a quadratic ML surrogate =====
def read_idvg(path):
    """Victory Device SSF log -> (Vg, |Id|).  Each electrode has 3 columns (applied V, V, I)."""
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
    k = np.argmax(ly >= np.log10(IREF))                        # first point above IREF
    vt = vg[k - 1] + (np.log10(IREF) - ly[k - 1]) * (vg[k] - vg[k - 1]) / (ly[k] - ly[k - 1])
    return dict(vt=vt, ion=float(np.interp(VDD, vg, idd)), ioff=float(np.interp(0.0, vg, idd)))


rows = []
for f in sorted(glob.glob(PREFIX + "*_L*.log")):
    m = re.match(re.escape(PREFIX) + r"([\d.]+)_L([\d.]+)\.log$", f)
    if not m:
        continue
    r = dict(tox=float(m.group(1)), lg=float(m.group(2)), **extract(f))
    rows.append(r)
rows.sort(key=lambda r: (r["lg"], r["tox"]))
with open(CSV, "w") as fo:
    fo.write("run,%s,Lg_nm,Vt_V,Ion_A_um,Ioff_A_um\n" % ANAME)
    for i, r in enumerate(rows, 1):
        fo.write("%d,%g,%g,%.4f,%.4e,%.4e\n" % (i, r["tox"], r["lg"], r["vt"], r["ion"], r["ioff"]))
        print("run %d  A=%g  Lg=%g nm  Vt=%.3f V  Ion=%.1f uA/um  Ioff=%.2e A/um"
              % (i, r["tox"], r["lg"], r["vt"], r["ion"] * 1e6, r["ioff"]))

X = np.array([[r["tox"], r["lg"]] for r in rows])
Y = {"vt": np.array([r["vt"] for r in rows]),
     "ion_uA": np.array([r["ion"] for r in rows]) * 1e6,
     "logioff": np.log10([r["ioff"] for r in rows])}


# quadratic surrogate (scikit-learn) with a leave-one-out error check
def surrogate():
    return make_pipeline(PolynomialFeatures(degree=2), LinearRegression())

models, loo = {}, {}
for key, y in Y.items():
    models[key] = surrogate().fit(X, y)
    err = []
    for i in range(len(y)):                                    # leave-one-out prediction error
        keep = np.arange(len(y)) != i
        err.append(surrogate().fit(X[keep], y[keep]).predict(X[i:i + 1])[0] - y[i])
    loo[key] = np.sqrt(np.mean(np.square(err)))
    print("%-8s R2 = %.4f   LOO RMSE = %.4g" % (key, models[key].score(X, y), loo[key]))

# ===== STEP 9 : constrained optimum on the surrogate, maps, verification =====
# dense grid inside the DOE box -> maps and the constrained optimum
T, L = np.meshgrid(np.linspace(X[:, 0].min(), X[:, 0].max(), 201),
                   np.linspace(X[:, 1].min(), X[:, 1].max(), 201))
G = np.c_[T.ravel(), L.ravel()]
P = {k: m.predict(G).reshape(T.shape) for k, m in models.items()}
ok = (P["vt"] >= SPEC["vt_min"]) & (P["vt"] <= SPEC["vt_max"]) & (P["logioff"] <= np.log10(SPEC["ioff_max"]))
J = np.where(ok, P["ion_uA"], -np.inf)                         # objective: max Ion inside the spec
k = np.unravel_index(np.argmax(J), J.shape)
xb = np.array([[round(T[k], 1), round(L[k])]])                # rounded design: 0.1 nm, 1 nm
best = dict(tox=xb[0, 0], lg=xb[0, 1], vt=models["vt"].predict(xb)[0],
            ion_uA=models["ion_uA"].predict(xb)[0], ioff=10 ** models["logioff"].predict(xb)[0])
print("predicted optimum: A=%.2f  Lg=%.0f nm  ->  Vt=%.3f V  Ion=%.1f uA/um  Ioff=%.2e A/um"
      % (best["tox"], best["lg"], best["vt"], best["ion_uA"], best["ioff"]))

fig, axs = plt.subplots(1, 3, figsize=(15, 4.6))
for ax, key, title in zip(axs, ["vt", "ion_uA", "logioff"], ["Vt [V]", "Ion [uA/um]", "log10 Ioff [A/um]"]):
    cs = ax.contourf(T, L, P[key], 20, cmap="viridis")
    fig.colorbar(cs, ax=ax)
    ax.contour(T, L, ok.astype(float), [0.5], colors="w", linewidths=2)
    ax.plot(X[:, 0], X[:, 1], "ko")
    ax.plot(best["tox"], best["lg"], "r*", ms=16)
    ax.set_xlabel(ANAME); ax.set_ylabel("Lg [nm]"); ax.set_title(title)
fig.tight_layout(); fig.savefig(CSV.replace("_doe.csv", "_maps.png"), dpi=130)

# verification run at the predicted optimum (lab8_base.in with run=verify)
if ARGS:
    v = extract(ARGS[0])
    print("verification run : Vt=%.3f V  Ion=%.1f uA/um  Ioff=%.2e A/um" % (v["vt"], v["ion"] * 1e6, v["ioff"]))
    print("prediction error : dVt=%.1f mV  dIon=%.1f %%  dlogIoff=%.2f dec"
          % (1e3 * (best["vt"] - v["vt"]), 100 * (best["ion_uA"] / (v["ion"] * 1e6) - 1),
             np.log10(best["ioff"]) - np.log10(v["ioff"])))
