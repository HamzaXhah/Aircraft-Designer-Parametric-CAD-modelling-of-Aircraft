# pythonFoil

Airfoil geometry tool in the style of JavaFoil's *Geometry* and *Modify* cards:
NACA 4-digit, modified 4-digit, 5-digit, reflexed 5-digit and 16-series generators;
thickness, camber, flap, trailing-edge gap, rotation, scaling and smoothing operations;
multi-element airfoils; text, XML, CSV, DXF and IGES export.

Everything the GUI can do is available from Python. The GUI is a view of a Python
`Session` object, so a script and the window always show the same state.

```python
import pythonfoil as pf

s = pf.Session()                                   # same state as a freshly opened window
s.create_airfoil("23015", closed_te=True)          # Geometry card: code + "Create Airfoil"
s.duplicate().scale(30).translate(90, -2.5)        # Modify card: element 2 becomes a flap
s.rotate(25, pivot=(90, -2.5))
s.save_file("two_element.dxf", chord=500)          # "Save..." as CAD, chord 500 mm
print(s.message)                                   # the status line: "Saved two_element.dxf (chord 500 mm)."
```

---

## Contents

1. [Installation](#installation)
2. [Starting the GUI](#starting-the-gui)
3. [Two ways to use the API](#two-ways-to-use-the-api)
4. [Conventions](#conventions)
5. [GUI action → API call](#gui-action--api-call)
6. [Controlling the live GUI from a script](#controlling-the-live-gui-from-a-script)
7. [Errors](#errors)
8. [Command line](#command-line)
9. [Examples](#examples)
10. [Project layout](#project-layout)
11. [Tests](#tests)

The complete reference, with every class, method, parameter, return value and
exception, is in [docs/API_REFERENCE.md](docs/API_REFERENCE.md).

---

## Installation

Python 3.9 or newer. From the project folder (the one containing `pyproject.toml`):

```bash
pip install -e ".[gui]"      # API + GUI (PyQt5, matplotlib)
pip install -e ".[plot]"     # API + plotting, no GUI (servers)
pip install -e .             # API only (numpy is the only dependency)
```

`-e` (editable) keeps the installed package pointing to this folder, so changes take
effect without reinstalling. Drop it to install a copy. To install into another
project's environment, use that environment's `pip` and give the path:
`pip install "C:\path\to\pythonFoil[gui]"`.

Check the installation:

```bash
python -c "import pythonfoil as pf; print(pf.__version__, pf.naca('2412'))"
```

## Starting the GUI

* Double-click `run_pythonFoil.bat` (unchanged; it now runs the packaged GUI), or
* `pythonfoil-gui` (after installation), or `pythonfoil gui [2412 | file.dat]`, or
* from Python: `pythonfoil.gui.launch()`.

## Two ways to use the API

| Level | Class | Use it for |
|-------|-------|-----------|
| Value objects | `Airfoil` | Calculations: generate, measure and transform contours in a functional style. Each method returns a **new** airfoil. |
| Workspace | `Session` | Doing exactly what the GUI does: multi-element airfoils, selection, the generator form, undo, history, status messages, files, printing, and synchronisation with a GUI window. |

```python
# Value objects
af = pf.naca("4415", num_points=161)
print(af.thickness, af.camber, af.leading_edge)
flapped = af.with_thickness(12).with_flap(25, 15).renamed("4412 flap")
flapped.save("flapped.dat")

# Workspace
s = pf.Session("4415")                      # NACA code, file path, Airfoil, or nothing (NACA 2412)
s.set_thickness(12).flap(25, 15).rename("4412 flap")
s.undo().undo()                             # undo the rename and the flap: back to plain 12 %
x, y = s.coordinates()                      # numpy arrays of the selected element
```

## Conventions

* **Coordinates** are in chord units, in Selig order: trailing edge → upper surface →
  leading edge → lower surface → trailing edge.
* **Lengths, positions, thickness, camber, gaps and translations** are given in
  **percent of chord**, as in the GUI: `flap(25, 10)` means 25 % chord, 10°.
* **Angles** are in **degrees**; positive values turn the trailing edge **down**.
* **Element indices** are **0-based**: the GUI's "Element 1" is index `0`. Negative
  indices count from the end.
* **Numbers** may also be passed as numeric strings (`"12.5"` or `"12,5"`), exactly as
  typed into a GUI field.
* **Return values:** `Session` action methods return the session, so calls can be
  chained. Results are read from properties: `s.airfoil`, `s.elements`,
  `s.properties()`, `s.message`, and so on. `Airfoil` methods return new `Airfoil` objects.
* **Validation:** ranges are the GUI's ranges. An invalid value raises a
  `pythonfoil.PythonFoilError` and changes nothing.

## GUI action → API call

| GUI | `Session` API |
|-----|---------------|
| **Geometry card** | |
| Family list | `s.set_family("naca5")` (loads the example and creates it) |
| Airfoil Code + Enter | `s.apply_code("23012")` |
| Number of Points, Thickness, … fields | `s.generator.thickness = 15` / `s.generator.update(...)` |
| Closed trailing edge check box | `s.generator.closed_te = True` |
| Create Airfoil | `s.create_airfoil()` or `s.create_airfoil("4415", num_points=121)` |
| Name + Enter | `s.set_name("My airfoil")` |
| Coordinates field | `s.coordinates_text`, `s.set_coordinates_text(text)` |
| Clear | `s.clear_coordinates()` |
| decimal digits | `s.decimals = 6` |
| Update View | `s.update_view()` or `s.update_view(text)` |
| Copy (Text) / Paste (Text) | `s.copy_text()` / `s.paste_text()` (or `paste_text(text)`) |
| Open... / Save... | `s.open_file(path)` / `s.save_file(path, chord=100)` |
| Save .dat... | `s.save_file(path, fmt="dat")` (Selig coordinates, element 1) |
| Print... | `s.print_airfoil()` or `s.print_airfoil(pdf_path="a.pdf")` |
| Compare... / Cancel | `s.compare(path_or_airfoil)` / `s.clear_compare()` |
| **Modify card** | |
| Element list | `s.select([0, 1])`, `s.select_all()`, `s.selection` |
| Name | `s.rename("Flap")` |
| Number of Points | `s.repanel(121)` (negative: linear interpolation) |
| Thickness t/c / Camber f/c | `s.set_thickness(14)` / `s.set_camber(3)` |
| Scale by | `s.scale(30)` |
| Flap Chord + Flap Deflection | `s.flap(25, 10)` |
| Trailing Edge Gap | `s.set_te_gap(0.5)` |
| Pivot x / y, Rotate | `s.set_pivot(25, 0)`, `s.rotate(5)` or `s.rotate(5, pivot=(25, 0))` |
| Translation x / y | `s.translate_x(10)`, `s.translate_y(-2)` or `s.translate(10, -2)` |
| Duplicate / Delete | `s.duplicate()` / `s.delete()` |
| Flip y / Smooth y | `s.flip_y()` / `s.smooth(0.1)` |
| Undo (Ctrl+Z) | `s.undo()` |
| History drop-down | `s.history`, `s.load_history(i)` |
| Copy (Text) (Modify) | `s.copy_report()` / `s.modify_report()` |
| **Elsewhere** | |
| Status line | `s.message`, `s.log` |
| Plot | `s.plot()`, `s.save_image("a.png", mode="modify")` |
| Mouse-wheel zoom, double-click, tabs | `GuiApp.zoom()`, `GuiApp.reset_zoom()`, `GuiApp.show_tab()` |

Every Modify method also takes `elements=` (an index or a list of indices) to act on
other elements than the current selection. Without a value argument it uses the
field's current value, as pressing the button does: `s.modify_settings.scale = 50; s.scale()`.

## Controlling the live GUI from a script

```python
from pythonfoil.gui import GuiApp

app = GuiApp()                      # opens the window
s = app.session                     # the window's session
s.create_airfoil("4415")            # the window updates immediately
app.show_tab("modify")
s.flap(25, 15)
app.zoom(3, anchor=(0.75, 0)).pause(1.0)
app.screenshot("flap.png")
s.subscribe(lambda ev: print("user changed", ev.name))   # see what the user does
app.run()                           # hand over to the user until the window is closed
```

`pythonfoil.gui.launch(session)` opens the GUI on a session prepared in a script.
Call the session from the GUI thread only, i.e. the thread that created the `GuiApp`.

## Errors

All errors derive from `pythonfoil.PythonFoilError`, which is a subclass of `ValueError`:

| Exception | Raised when |
|-----------|-------------|
| `ValidationError` | an argument has the wrong type or is out of range |
| `AirfoilError` | a NACA code or a generator parameter set is invalid |
| `GeometryError` | an operation cannot be applied (e.g. camber of a symmetrical section) |
| `AirfoilIOError` | a file or text cannot be read or written |
| `SelectionError` | no element selected or an index does not exist |
| `StateError` | wrong state: nothing to undo, deleting the last element, empty session |
| `ClipboardError` | the system clipboard is not available |
| `GuiUnavailableError` | a GUI or printing feature is used without PyQt5 |

The message text is the one the GUI shows; a session also stores it in `s.message`:

```python
try:
    s.set_thickness(500)
except pf.ValidationError as e:
    print(e)              # Thickness: must be between 0.01 and 100.
```

## Command line

```bash
pythonfoil families
pythonfoil create 2412 -n 161 --closed-te -o naca2412.dat
pythonfoil info naca2412.dat --json
pythonfoil modify 2412 thickness=15 flap=25,10 duplicate scale=30 translate=95,-3 -o two.txt
pythonfoil convert two.txt two.igs --chord 250 --points 121
pythonfoil plot two.txt -o two.png --mode modify
pythonfoil gui 23012
```

`python -m pythonfoil ...` works the same way without installing the scripts.

## Examples

| File | Shows |
|------|-------|
| [examples/01_quickstart.py](examples/01_quickstart.py) | generate, inspect, modify, save and plot single airfoils |
| [examples/02_parametric_sweep.py](examples/02_parametric_sweep.py) | generator parameter sweeps, `GeneratorSettings`, a CSV summary |
| [examples/03_multi_element_session.py](examples/03_multi_element_session.py) | a complete GUI workflow: main element + flap, CAD export, PDF print, undo |
| [examples/04_batch_convert.py](examples/04_batch_convert.py) | batch conversion of a folder with per-file error handling |
| [examples/05_drive_the_gui.py](examples/05_drive_the_gui.py) | animating the live GUI and reacting to user edits |
| [examples/06_text_events_state.py](examples/06_text_events_state.py) | coordinate text, events, comparison, report, saving and restoring a session |

The examples write their files to `examples/output/`.

## Project layout

```
pythonFoil/
├── pyproject.toml              package definition (pip install)
├── run_pythonFoil.bat          double-click launcher (unchanged)
├── app/                        old entry points, now thin aliases of the package
├── src/pythonfoil/
│   ├── __init__.py             public API
│   ├── airfoil.py              Airfoil value object, file/text helpers
│   ├── session.py              Session: the full GUI state and actions
│   ├── settings.py             GeneratorSettings, ModifySettings (the card forms)
│   ├── families.py             Family enum, detection, aliases
│   ├── plotting.py             matplotlib drawing shared by GUI and API
│   ├── clipboard.py            clipboard access
│   ├── errors.py               exception hierarchy
│   ├── cli.py                  command line
│   ├── core/                   numerical engine (generator, ops, fileio, data)
│   └── gui/                    PyQt5 window (a view of a Session), GuiApp, printing
├── examples/                   runnable example scripts
├── tests/                      unit tests (API, GUI synchronisation, CLI)
└── docs/API_REFERENCE.md       complete API reference
```

To add a feature, put the numerical part in `core/`, a method on `Airfoil` and/or
`Session` (validate with `MODIFY_LIMITS` / `_validate`, record undo through
`Session._apply`), and then a button in `gui/main_window.py` that calls the session
method. The GUI then stays in sync automatically.

## Tests

```bash
python -m unittest discover -s tests       # API, GUI synchronisation (offscreen) and CLI
```
