"""Drive the live GUI from a script: every change appears in the window at once,
and anything the user does in the window is visible to the script.

Run:  python examples/05_drive_the_gui.py        (needs PyQt5; the window stays open)
"""
import os

import pythonfoil as pf
from pythonfoil.gui import GuiApp

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")
os.makedirs(OUT, exist_ok=True)

app = GuiApp()                         # opens the pythonFoil window
s = app.session                        # ... and this is the session behind it

# Geometry card: walk through the families
for fam in pf.Family:
    s.set_family(fam)                  # family list, example section created
    app.pause(0.6)

s.create_airfoil("4415")
app.show_tab("modify")                 # plot now shows selection, pivot and read-out

# Animate a flap deflection sweep (each step is undoable in the GUI)
for deflection in range(0, 31, 5):
    s.flap(25, deflection)
    app.pause(0.3)
    s.undo()
s.flap(25, 20)
app.zoom(3.0, anchor=(0.8, 0.0)).pause(0.5)   # zoom on the hinge, like the mouse wheel
app.screenshot(os.path.join(OUT, "gui_flap.png"))
app.reset_zoom()


# React to what the user does in the window:
def on_change(event):
    if event.name == "elements" and s.airfoil is not None:
        p = s.properties()
        print(f"[script] {s.airfoil.name}: t/c={p.thickness:.2f}%  f/c={p.camber:.2f}%")


s.subscribe(on_change)
print("Window is open - edit the airfoil in the GUI and watch this console. Close the window to finish.")
app.run()
print("final airfoil:", s.airfoil)
