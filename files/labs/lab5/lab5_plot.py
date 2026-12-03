# Lab 5 - plot design variable vs extracted metrics.
# Fill lab5_results.csv with the Victory Extract values (one row per Tox level), then run:
#     python lab5_plot.py                 -> lab5_trends.png
#     python lab5_plot.py task1_results.csv Nch_1e16cm3   (any CSV with the same columns)
import sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

plt.rcParams.update({"axes.unicode_minus": False, "font.size": 13})
csv = sys.argv[1] if len(sys.argv) > 1 else "lab5_results.csv"
xname = sys.argv[2] if len(sys.argv) > 2 else "Tox_nm"
d = np.genfromtxt(csv, delimiter=",", names=True)
d = d[np.argsort(d[d.dtype.names[0]])]
x = d[d.dtype.names[0]]
panels = [("vt_lin", "Vt,lin [V]"), ("ss", "SS [mV/dec]"), ("dibl", "DIBL [mV/V]"),
          ("ion", "Ion [A/um]"), ("ioff", "Ioff [A/um]"), ("vtcc_sat", "Vt,cc(sat) [V]")]
fig, ax = plt.subplots(2, 3, figsize=(14, 8))
for a, (k, lab) in zip(ax.ravel(), panels):
    if k not in d.dtype.names:
        a.set_visible(False); continue
    a.plot(x, d[k], "o-", lw=2, ms=7)
    if k == "ioff":
        a.set_yscale("log")
    a.set_xlabel(xname); a.set_ylabel(lab); a.grid(alpha=0.3)
fig.tight_layout()
out = csv.rsplit(".", 1)[0].replace("results", "trends") + ".png"
fig.savefig(out, dpi=150)
print("wrote", out)
