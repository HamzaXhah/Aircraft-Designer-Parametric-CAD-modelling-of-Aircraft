"""Coordinate text, clipboard-free copy/paste, events, the Modify report, comparing
airfoils and saving / restoring a whole session.
"""
import os

import pythonfoil as pf

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")
os.makedirs(OUT, exist_ok=True)

s = pf.Session()

# Log every change (this is how the GUI keeps itself in sync)
s.subscribe(lambda ev: ev.name == "message" and print("  status:", s.message))

# The Coordinates field: edit the text, then "Update View"
s.decimals = 5                                           # "decimal digits"
print(s.coordinates_text.splitlines()[0])                # first line of the field
diamond = """Diamond
1.0 0.0
0.5 0.06
0.0 0.0
0.5 -0.06
1.0 0.0"""
s.update_view(diamond)                                   # applies the text
s.repanel(41)                                            # spline re-panelling

# Copy / paste without touching the system clipboard
text = s.copy_text(to_clipboard=False)
other = pf.Session(create_default=False).paste_text(text)
print("pasted:", other.airfoil)

# Compare with a reference section ("Compare...")
s.compare(pf.naca("0012", num_points=41))
print(f"largest distance to NACA 0012: {s.comparison_deviation:.3f}% chord")

# Modify card "Copy (Text)": curvature, camber line and thickness distribution
report = s.modify_report()
print([ln for ln in report.splitlines() if ln.startswith("t/c")][0])

# Save the whole workspace and restore it later
state = os.path.join(OUT, "session.json")
s.save_state(state)
restored = pf.Session.load_state(state)
print("restored:", restored, "| comparison:", restored.comparison.name)
