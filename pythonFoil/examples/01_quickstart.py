"""Quick start: generate, inspect, modify and save single airfoils.

Run:  python examples/01_quickstart.py      (outputs go to examples/output/)
"""
import os

import pythonfoil as pf

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")
os.makedirs(OUT, exist_ok=True)

# --- generate --------------------------------------------------------------
af = pf.naca("4415", num_points=161)                 # any NACA code: 2412, 0012-74, 23012, 23112, 16-412
print(af)                                            # Airfoil('NACA 4415', 161 points, t/c=15.00%, f/c=4.00%)

# --- inspect ---------------------------------------------------------------
p = af.properties()
print(f"t/c = {p.thickness:.3f}% at {p.thickness_loc:.1f}% chord")
print(f"f/c = {p.camber:.3f}% at {p.camber_loc:.1f}% chord")
print("leading edge:", af.leading_edge, " trailing-edge gap:", round(af.te_gap, 4), "% c")
xu, yu = af.upper_surface()                           # numpy arrays, leading -> trailing edge
print("upper surface points:", len(xu), " max y:", yu.max().round(5))

# --- modify (each call returns a NEW airfoil; `af` is unchanged) ------------
flapped = (af.with_thickness(12)                     # t/c = 12 %
             .with_te_gap(0.5)                       # 0.5 % chord trailing-edge gap
             .with_flap(chord=25, deflection=15)     # 25 % flap, 15 deg down
             .renamed("NACA 4412 mod, flap 15 deg"))
print(flapped)

# --- save ------------------------------------------------------------------
flapped.save(os.path.join(OUT, "quick_flapped.dat"))             # Selig .dat
flapped.save(os.path.join(OUT, "quick_flapped.dxf"), chord=200)  # CAD, chord = 200 mm
print(flapped.to_text(decimals=5).splitlines()[:3])              # same text as "Copy (Text)"

# --- picture (needs matplotlib) ---------------------------------------------
pf.plotting.save_image([af, flapped], os.path.join(OUT, "quick_compare.png"), title="4415 vs. modified")
print("files written to", OUT)
