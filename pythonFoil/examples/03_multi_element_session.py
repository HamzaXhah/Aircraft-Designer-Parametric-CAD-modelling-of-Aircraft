"""A complete GUI workflow scripted with a Session: build a two-element airfoil
(main element + slotted flap), inspect it, export to CAD and print to PDF.

Every call below corresponds to a GUI action (see the comments).
"""
import os

import pythonfoil as pf

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")
os.makedirs(OUT, exist_ok=True)

s = pf.Session()                                       # = start the program (NACA 2412)

# Geometry card --------------------------------------------------------------
s.set_family("naca5")                                  # Family list -> NACA 23012 is created
s.generator.update(thickness=15, num_points=161, closed_te=True)  # edit the form fields
s.create_airfoil()                                     # "Create Airfoil"
print(s.message)                                       # status line text

# Modify card ---------------------------------------------------------------
s.rename("Main element")                               # Name + button
s.duplicate()                                          # Duplicate -> element 2 is selected
s.rename("Flap")
s.scale(30)                                            # Scale by 30 %
s.translate(90, -2.5)                                  # Translation x / y
s.rotate(25, pivot=(90, -2.5))                         # Pivot x/y + Rotate 25 deg (TE down)
s.select(0).set_te_gap(0.3)                            # select element 1, Trailing Edge Gap

for i, e in enumerate(s.elements, 1):
    p = e.properties()
    print(f"element {i}: {e.name:13s} {len(e)} pts  t/c={p.thickness:.2f}%  chord={p.chord:.3f}")

# Bottom row: save in every format, plot, print -------------------------------
for ext in ("txt", "xml", "csv"):
    s.save_file(os.path.join(OUT, f"two_element.{ext}"))
s.save_file(os.path.join(OUT, "two_element.dxf"), chord=500)   # chord in mm for CAD
s.save_file(os.path.join(OUT, "two_element.igs"), chord=500)
s.save_image(os.path.join(OUT, "two_element.png"), mode="modify")
try:
    s.print_airfoil(pdf_path=os.path.join(OUT, "two_element.pdf"))  # "Print..." to a PDF file
except pf.GuiUnavailableError:
    print("PyQt5 not installed - skipping the PDF print-out")

# Undo the last two steps, look at the session history
s.undo().undo()
print("after 2x undo:", [e.name for e in s], "| history:", [h.name for h in s.history][-3:])
print(s.message)
