"""Parametric study: sweep generator parameters, collect properties, export files.

Shows GeneratorSettings (the Geometry card's form) used without a GUI, input
validation, and writing a summary table.
"""
import csv
import os

import pythonfoil as pf

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output", "sweep")
os.makedirs(OUT, exist_ok=True)

rows = []

# 1) NACA 4-digit: camber x thickness grid
for camber in (0, 2, 4, 6):
    for thickness in (9, 12, 15, 18):
        af = pf.Airfoil.generate("naca4", camber=camber, camber_loc=40, thickness=thickness, num_points=121)
        af.save(os.path.join(OUT, af.name.replace(" ", "_") + ".dat"))
        rows.append((af.name, af.thickness, af.thickness_loc, af.camber, af.camber_loc))

# 2) NACA 5-digit: design lift coefficient sweep at 15 % camber location
for cl in (0.15, 0.3, 0.45, 0.6):
    af = pf.Airfoil.generate("naca5", design_cl=cl, camber_loc=15, thickness=12)
    rows.append((af.name, af.thickness, af.thickness_loc, af.camber, af.camber_loc))

# 3) Modified 4-digit: leading-edge radius index and thickness location
g = pf.GeneratorSettings(family="naca4mod")        # starts from the example 0012-74
for le_index in (2, 4, 6, 8):
    for t_loc in (30, 40, 50):
        g.update(le_index=le_index, thickness_loc=t_loc)
        af = g.generate()
        rows.append((af.name, af.thickness, af.thickness_loc, af.camber, af.camber_loc))

# 4) Invalid input raises a clear, catchable error
try:
    pf.Airfoil.generate("naca4", thickness=80)
except pf.ValidationError as err:
    print("rejected as expected:", err)

with open(os.path.join(OUT, "summary.csv"), "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["name", "t/c [%]", "x_t [%]", "f/c [%]", "x_f [%]"])
    for r in rows:
        w.writerow([r[0]] + [f"{v:.4f}" for v in r[1:]])
print(f"{len(rows)} airfoils, summary in {os.path.join(OUT, 'summary.csv')}")
