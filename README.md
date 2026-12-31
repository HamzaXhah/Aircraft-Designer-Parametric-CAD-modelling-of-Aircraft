# Parametric Aircraft for SolidWorks and CATIA V5
One difference from SolidWorks. CATIA's automation interface won't accept a single point as a loft section, so the fuselage can't loft from a nose-tip point the way it does in SolidWorks. Every variant I tried failed. Instead, the fuselage starts at a tiny section about 1% of the maximum width, taken from the same body shape, and a pointed tail end is closed the same way. That's what causes the 0.26% volume difference.

Design a complete fixed-wing aircraft (wing, fuselage and tail) from one
configuration file and build it in **SolidWorks or CATIA V5** as a single solid
body. The same configuration gives the same aircraft in either system. You can
edit every parameter in a desktop GUI with live validation and a three-view
preview. A design sweep can generate whole families of aircraft. Only designs
that satisfy every parameter limit and every cross-component rule are built.

![Default aircraft: top, side and front view](docs/images/aircraft_preview.png)

*The default design: a 3.6 m span, high-wing UAV with a conventional tail.*

---

## Contents

- [Features](#features)
- [Requirements](#requirements)
- [Installation](#installation)
- [Stand-alone app for PCs without Python](#stand-alone-app-for-pcs-without-python)
- [Quick start](#quick-start)
- [Project structure](#project-structure)
- [How the aircraft is built](#how-the-aircraft-is-built)
- [The configuration file](#the-configuration-file)
- [Parameter reference](#parameter-reference)
- [Cross-component constraints](#cross-component-constraints)
- [The GUI (Aircraft Designer)](#the-gui-aircraft-designer)
- [Design sweep](#design-sweep)
- [Command-line reference](#command-line-reference)
- [The SolidWorks model](#the-solidworks-model)
- [The CATIA model](#the-catia-model)
- [Using the component scripts on their own](#using-the-component-scripts-on-their-own)
- [Extending the project](#extending-the-project)
- [Troubleshooting](#troubleshooting)
- [Parameter guide: meaning and effects](#parameter-guide-meaning-and-effects)

---

## Features

- **One configuration file.** [`aircraft_config.json`](configs/aircraft_config.json)
  defines every geometric parameter of the wing, fuselage and tail. Each
  parameter has its own allowed range, and 23 cross-component rules keep the
  three parts compatible.
- **Realistic components.**
  - **Wing:** tapered, swept, dihedral and twisted, with NACA 4-digit or
    Selig/Lednicer `.dat` airfoils.
  - **Airfoils:** design them in **pythonFoil** (NACA 4/5-digit, modified,
    reflexed and 16-series, thickness, camber, flap and TE-gap edits). The
    sidebar's **Airfoil Designer** button opens it. Every `.dat` saved into the
    [`Airfoils/`](Airfoils/) library is assigned automatically and listed for
    selection.
  - **Fuselage:** superellipse cross-sections, a drooped nose, an avionics or
    canopy hump, a constant mid-body and an upswept tail cone.
  - **Tail:** seven layouts, sized with tail volume coefficients: conventional,
    T, cruciform, H, V, inverted V and Y.
- **Automatic integration.** The wing height is solved so its root always sits
  inside the fuselage. The tail is placed on the tail cone, and the tail arm
  and tail size are iterated until they agree.
- **Safe by design.** Nothing is built unless every value is inside its range,
  every constraint holds, and the hard fit checks pass (the roots fit and the
  tail does not overlap the wing). The same checks run in the GUI, on the
  command line and in the design sweep.
- **Desktop GUI** (CustomTkinter), with:
  - sliders and number fields limited to each parameter's range;
  - live checking after every change;
  - rendered formulas for each parameter and rule;
  - a three-view preview that always fits the complete aircraft;
  - light and dark themes.
- **Two CAD systems.** Choose SolidWorks or CATIA V5 in the GUI (or with
  `--cad` on the command line). Both builders use the same section geometry
  and the same workflow: loft the wing and mirror it, loft the fuselage, loft
  each tail panel, merge everything into one solid, record every parameter,
  save.
- **Design sweep.** Iterate any parameters (min, max, number of iterations, or
  a list of options) by full grid, linked or Latin-hypercube sampling. Export
  the valid designs and build them all in the chosen CAD system.
- **Re-runnable models.** Re-building in the same part deletes the previous
  aircraft first, so the model always follows the parameters. Every parameter
  and derived value is also written into the part (SolidWorks global variables
  or CATIA parameters).

---

## Requirements

| | |
|---|---|
| OS | Windows (CAD automation uses COM). Validation, preview and the sweep also run without any CAD system. |
| CAD | **SolidWorks** (any recent version, with a **default part template** set in *Tools › Options › System Options › Default Templates*) and/or **CATIA V5** (tested on V5-6R2022; Part Design and Generative Shape Design licences). You only need the one you build in. |
| Python | 3.10 or newer (developed with 3.14) |
| Packages | `numpy`, `matplotlib`, `customtkinter`, `pillow` (GUI) and `pywin32` (CAD automation), listed in [`requirements.txt`](requirements.txt) |

Versions used during development: numpy 2.5.3, matplotlib 3.11.2,
customtkinter 6.0.0, pillow 12.3.0, pywin32 312.

---

## Installation

**The easy way:** double-click [`run_bat.bat`](run_bat.bat). On the first run
it:
1. creates a virtual environment in `.venv`;
2. installs [`requirements.txt`](requirements.txt);
3. starts the GUI.

Later runs start straight away. The packages are reinstalled only when
`requirements.txt` has changed. Python 3.10 or newer must be installed, with
*"Add python.exe to PATH"* ticked, or the `py` launcher available.

```bat
run_bat.bat                 :: start the GUI
run_bat.bat configs\my_uav.json :: start the GUI with another configuration
run_bat.bat --install       :: only set up / update the environment
```

**Manually:**

```powershell
cd d:\FUll_aircraft_Solidworks_parametric_modelling
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
```

To check that Python can reach SolidWorks:

```powershell
python tools/connect.py
```

It attaches to a running SolidWorks (or starts one) and prints its revision.
For CATIA, a running CATIA V5 session is used (or one is started) when you
build; if CATIA cannot be reached, register it once for automation from an
administrator prompt with `cnext /regserver` (in CATIA's `win_b64\code\bin`).

---

## Stand-alone app for PCs without Python

[`packaging/build_exe.bat`](packaging/build_exe.bat) packages the Aircraft Designer with
PyInstaller into a folder that runs on a 64-bit Windows 10 or 11 PC with no
Python and no libraries installed, and needs no internet there.

**On a PC with Python (needs internet once):** double-click `packaging\build_exe.bat`.
It creates its own build environment (`.venv-build`), installs
`requirements.txt` and PyInstaller, and builds from
[`AircraftDesigner.spec`](packaging/AircraftDesigner.spec). The result:

| Output | Contents |
|---|---|
| `dist\AircraftDesigner\` | `AircraftDesigner.exe`, the `_internal` folder (Python and all libraries), `aircraft_config.json` and this README |
| `dist\AircraftDesigner-win64.zip` | the same folder, zipped (about 40 MB) |

**On the offline PC:** copy the zip, unzip it anywhere you can write to (for
example `Documents`, not `Program Files`), and double-click
`AircraftDesigner.exe`. Keep the whole folder together: the exe needs its
`_internal` folder.

- **Configuration.** The app opens `aircraft_config.json` from its own
  folder, and **Save** writes there. Your settings (the chosen CAD software)
  are kept in `%APPDATA%\AircraftDesigner`, as with the Python version.
- **CAD builds.** Building still needs SolidWorks or CATIA V5 installed on
  that PC. The app runs each build as a second copy of itself
  (`AircraftDesigner.exe --run aircraft_sw ...`), just as the Python version
  runs `src/aircraft_sw.py`; the log shows that command.
- **First start** takes a few seconds longer while matplotlib builds its
  font cache.
- **Antivirus.** Some scanners distrust new unsigned exes. If the app is
  blocked, allow the folder, or sign the exe with your code-signing
  certificate.

Rebuild after changing the code: run `packaging\build_exe.bat` again (the `build`,
`dist` and `.venv-build` folders are ignored by git).

---

## Quick start

**GUI (recommended):** double-click `run_bat.bat`, or

```powershell
python src/aircraft_gui.py                  # opens configs/aircraft_config.json
python src/aircraft_gui.py configs/my_uav.json # or another configuration
```

**Command line:**

```powershell
python src/aircraft_sw.py --check           # validate + full report, no SolidWorks
python src/aircraft_sw.py --check --plot    # ... and write output/aircraft_preview.png
python src/aircraft_sw.py                   # build in SolidWorks
python src/aircraft_sw.py --cad catia       # build in CATIA V5
python src/aircraft_sw.py --set wing.span_mm=4000 --set tail.configuration=v_tail
python src/aircraft_sw.py --save C:\work\uav.SLDPRT --new-part
python src/aircraft_sw.py --cad catia --save C:\work\uav.CATPart
python src/aircraft_sw.py --save C:\work\uav.SLDPRT --step   # + C:\work\uav.step
```

**Design sweep:**

```powershell
python src/aircraft_sweep.py run --vary wing.span_mm=3000:4200:5 --vary tail.configuration=conventional,v_tail --out designs
python src/aircraft_sweep.py build designs  # one .SLDPRT per valid design
python src/aircraft_sweep.py build designs --cad catia   # one .CATPart per valid design
```

---

## Project structure

```
├── README.md
├── requirements.txt          Python package requirements
├── run_bat.bat               Windows launcher: sets up .venv, then starts the GUI
├── src/                      all application code
├── configs/                  aircraft configurations (JSON)
├── Airfoils/                 airfoil library (.dat), shared with pythonFoil
├── pythonFoil/               airfoil design tool (own README and environment)
├── docs/                     API references and images
│   └── images/               preview images used in this README
├── examples/parts/           sample SolidWorks parts
├── tools/                    diagnostic scripts
├── packaging/                stand-alone Windows app (PyInstaller)
└── output/                   generated previews and exports (created on use, not in git)
```

Run every command from the project root, as in the examples
(`python src/aircraft_sw.py ...`). The modules in `src/` import each other by
name, so they work from any folder; the default configuration and the
`output/` folder are found from `src/paths.py`.

| File | Purpose |
|---|---|
| [`configs/aircraft_config.json`](configs/aircraft_config.json) | **The single source of truth:** all parameters with ranges, the constraint rules and the saved design sweep. Keep your own configurations (e.g. `my_uav.json`) next to it |
| [`src/aircraft_gui.py`](src/aircraft_gui.py) | Desktop GUI: editing, live checks, preview, design sweep, build and export |
| [`src/aircraft_sw.py`](src/aircraft_sw.py) | Loads and validates the configuration, integrates the three components, evaluates constraints, builds the aircraft in SolidWorks (or hands it to the CATIA builder), reports and plots |
| [`src/catia_builder.py`](src/catia_builder.py) | CATIA V5 builder: the same wing, fuselage and tail geometry built in a CATPart through the CATIA COM API; used for the aircraft, the sweep and the component scripts |
| [`src/aircraft_sweep.py`](src/aircraft_sweep.py) | Design sweep engine and CLI: sampling, checking, export, batch build |
| [`src/wing_solidworks.py`](src/wing_solidworks.py) | Wing geometry (planform, airfoils, sections) and SolidWorks wing builder; also usable on its own |
| [`src/fuselage_sw.py`](src/fuselage_sw.py) | Fuselage geometry (body lines, superellipse sections) and SolidWorks fuselage builder; also usable on its own |
| [`src/tail_sw.py`](src/tail_sw.py) | Tail geometry (7 layouts, volume-coefficient sizing) and SolidWorks tail builder; also usable on its own |
| [`src/airfoils.py`](src/airfoils.py) | Airfoil library (`Airfoils/`): lists and checks `.dat` files; finds and starts pythonFoil as a separate process |
| [`src/paths.py`](src/paths.py) | Project folders in one place: project root, `configs/`, `output/`, `Airfoils/` (or the exe's folder in the stand-alone app) |
| [`docs/solidworks_api.md`](docs/solidworks_api.md) | Every SolidWorks API call the aircraft build makes, in build order, with a one-line explanation each |
| [`docs/catia_api.md`](docs/catia_api.md) | Every CATIA V5 API call the aircraft build makes, in build order, with a one-line explanation each |
| [`docs/images/`](docs/images/) | Aircraft, wing, fuselage and tail preview images |
| [`examples/parts/`](examples/parts/) | Sample SolidWorks parts (`Wing.SLDPRT`, `simple_block.SLDPRT`) |
| [`tools/connect.py`](tools/connect.py) | Small connection test for the SolidWorks COM interface |
| [`packaging/build_exe.bat`](packaging/build_exe.bat) | Builds the stand-alone app with PyInstaller (`dist\AircraftDesigner\`, plus a zip) for PCs without Python |
| [`packaging/AircraftDesigner.spec`](packaging/AircraftDesigner.spec) | PyInstaller build settings used by `build_exe.bat` |
| `output/` | Preview images written by the `--plot` options; STEP files from `--step` when the part is not saved elsewhere; default folder for *Export image* / *Export report* in the GUI |

The three component modules provide the geometry. `aircraft_sw.py` combines
them, and the GUI and the sweep both use `aircraft_sw.py`, so every entry
point applies exactly the same checks.

```
aircraft_gui.py ──┐
                  ├──> aircraft_sw.py ──> wing_solidworks.py   (geometry)
aircraft_sweep.py ┘          │        ──> fuselage_sw.py
                             │        ──> tail_sw.py
                             ├──> SolidWorks (COM, pywin32)       --cad solidworks
                             └──> catia_builder.py ──> CATIA V5   --cad catia
```

The geometry (every section point) is computed once in Python; the two
builders only differ in the CAD API calls that turn it into a solid.

---

## How the aircraft is built

### Coordinate system and units

All lengths are in **millimetres** and all angles in **degrees**.

| Axis | Direction | Origin |
|---|---|---|
| X | along the fuselage, **+ aft** | fuselage nose tip |
| Y | vertical, **+ up** | fuselage reference line |
| Z | spanwise / lateral | aircraft plane of symmetry |

Sign conventions:
- **Sweep:** + is swept back.
- **Dihedral:** + is tips up.
- **Twist:** + is tip nose-up, so negative twist is washout.
- **Incidence:** + is nose-up.

### Integration steps (`aircraft_sw.integrate`)

1. **Validate.** Every parameter is checked against its type and its
   `[min, max]`, `choices` or `pattern`. Derived fields such as the tail arm
   cannot be set by hand.
2. **Fuselage.** The body lines (top, bottom, half-width and section exponent
   as functions of x) and the cross-section stations are computed. Stations
   are clustered in the nose and tail, where curvature is highest.
3. **Wing.**
   - The root leading edge goes at `x = wing_x_frac · L`, rotated by
     `wing_incidence_deg`.
   - The root height is solved so the rotated root airfoil fits between the
     fuselage's top and bottom lines. `wing_vertical_pos` chooses where:
     −1 lowest, 0 middle, +1 highest that still fits.
4. **Tail.**
   - The tail is placed so its aft-most root trailing edge is at the fuselage
     end, plus `tail_overhang_frac` × the tail root chord.
   - The tail arm follows from that position. The surfaces are then re-sized
     with the volume coefficients:
     - stabiliser area `S_h = V_h · S_w · MAC_w / l_t`
     - fin area `S_v = V_v · S_w · b_w / l_t`
     - where `S_w` is the wing area, `MAC_w` the wing's mean aerodynamic
       chord, `b_w` the wing span and `l_t` the tail arm.
   - Placing and re-sizing are repeated until the arm converges.
   - V-type tails use the Purser–Campbell rule: total panel area
     `S = S_h + S_v` and panel angle `Γ = atan(√(S_v/S_h))`.
5. **Fit the tail vertically.** The tail root height is solved inside the
   tail cone with `tail_vertical_pos`, the same way as the wing.
6. **Derived values.** About 40 derived values are computed, such as wing area,
   MAC, tail arm, root fits, wing–tail gap and overall dimensions.
   `python src/aircraft_sw.py --check` lists them all.
7. **Check.** All constraint expressions and the hard fit checks are
   evaluated. The aircraft is only built if all of them pass.

---

## The configuration file

[`aircraft_config.json`](configs/aircraft_config.json) has six top-level entries:

| Key | Content |
|---|---|
| `_about` | Comments (ignored) |
| `wing`, `fuselage`, `tail`, `integration` | Parameters, one entry per parameter |
| `constraints` | List of cross-component rules |
| `sweep` | Saved design-sweep definition (optional; used by the GUI and `aircraft_sweep.py`) |

### Parameter entries

Numeric parameter:

```json
"span_mm": {"value": 3600.0, "min": 500.0, "max": 30000.0, "unit": "mm",
            "description": "Full tip-to-tip span b"}
```

Choice parameter, and text parameter with a pattern:

```json
"configuration": {"value": "conventional", "choices": ["conventional", "t_tail", "..."], ...}
"naca":          {"value": "0010", "pattern": "^00[0-9]{2}$", ...}
```

Rules for the file:
- Every parameter of every section must be present.
- Integer parameters must be whole numbers.
- A value outside its range rejects the whole configuration, with a message
  naming the parameter.

### Constraint entries

```json
{"name": "tail_arm_to_mac",
 "expr": "derived.tail_arm_mm / derived.wing_mac_mm",
 "min": 2.0, "max": 5.0,
 "description": "Tail arm in wing MACs (typical 2.5-4)"}
```

Expressions are evaluated by a small, safe evaluator, not Python's `eval`. They
may use:
- **Variables:** `wing.<name>`, `fuselage.<name>`, `tail.<name>`,
  `integration.<name>` and `derived.<name>`.
- **Operators:** `+ − * / **` and parentheses.
- **Functions:** `sqrt`, `abs`, `min`, `max`, and `sin`, `cos`, `tan` (in
  degrees).

### Saved design sweep

```json
"sweep": {
  "mode": "grid", "samples": 20, "seed": 1, "fill_valid": true,
  "variables": [
    {"param": "wing.span_mm", "min": 3000, "max": 4200, "count": 5},
    {"param": "tail.configuration", "values": ["conventional", "v_tail"]}
  ]
}
```

The GUI writes this block when you save. It is ignored when building a single
aircraft.

---

## Parameter reference

These are the defaults in `aircraft_config.json`. Together they describe a
conventional, high-wing UAV:
- 3.6 m span, aspect ratio 10, wing area 1.30 m², MAC 370 mm
- 2.4 m fuselage
- tail arm 3.8 MAC; stabiliser 14.6 % and fin 11.6 % of the wing area

The defaults satisfy every constraint, with all seven tail layouts.

#### `wing`

| Parameter | Default | Allowed | Unit | Meaning |
|---|---|---|---|---|
| `span_mm` | 3600 | 500 – 30000 | mm | Full tip-to-tip span b |
| `aspect_ratio` | 10 | 4 – 25 |  | Span squared divided by the wing area |
| `taper_ratio` | 0.55 | 0.2 – 1 |  | Tip chord divided by the root chord |
| `sweep_deg` | 0 | -10 – 35 | ° | Sweep of the reference chord line (+ = swept back) |
| `sweep_ref` | 0.25 | 0 – 1 |  | Chord fraction the sweep is measured on (0 = leading edge, 0.25 = quarter chord) |
| `dihedral_deg` | 2 | -5 – 10 | ° | Dihedral angle (+ = tips up) |
| `twist_deg` | -2 | -6 – 2 | ° | Tip twist relative to the root (negative = washout) |
| `twist_axis` | 0.25 | 0 – 1 |  | Chord fraction the sections are twisted about |
| `n_stations` | 6 | 2 – 12 |  | Loft sections from root to tip |
| `naca` | `4412` | 4 digits |  | NACA 4-digit section (used when no airfoil file is set) |
| `airfoil_file` | (empty) | empty or `.dat` path |  | Selig / Lednicer .dat file (e.g. `Airfoils/sd7062.dat`); empty = use the NACA section |
| `n_points_per_surface` | 0 | 0 – 200 |  | 0 = use the airfoil points as they are, 10-200 = cosine resampling |

#### `fuselage`

| Parameter | Default | Allowed | Unit | Meaning |
|---|---|---|---|---|
| `length_mm` | 2400 | 300 – 30000 | mm | Total length L, nose tip to tail end |
| `max_width_mm` | 250 | 30 – 4000 | mm | Maximum width W |
| `max_height_mm` | 290 | 30 – 4000 | mm | Maximum height H (without the canopy hump) |
| `nose_frac` | 0.2 | 0.08 – 0.35 |  | Nose length as a fraction of the fuselage length |
| `tail_frac` | 0.45 | 0.25 – 0.6 |  | Tail-cone length as a fraction of the fuselage length |
| `nose_bluntness` | 2 | 1.3 – 4 |  | 2 = elliptical nose, > 2 blunter, < 2 more pointed |
| `nose_droop` | -0.15 | -0.7 – 0.3 |  | Nose tip height relative to half the height (negative = below the centreline) |
| `section_n_top` | 2.3 | 1.8 – 5 |  | Superellipse exponent of the upper half (2 = ellipse, larger = boxier) |
| `section_n_bottom` | 2.8 | 1.8 – 6 |  | Superellipse exponent of the lower half (larger = flatter floor) |
| `section_n_nose` | 2 | 1.8 – 3 |  | Section exponent at the nose tip |
| `section_n_tail` | 2 | 1.8 – 3 |  | Section exponent at the tail end |
| `canopy_start_frac` | 0.08 | 0 – 0.5 |  | Start of the canopy / avionics hump as a fraction of the length |
| `canopy_length_frac` | 0.3 | 0.05 – 0.6 |  | Length of the hump as a fraction of the fuselage length |
| `canopy_height_mm` | 30 | 0 – 1000 | mm | Extra height at the hump peak (0 = no hump) |
| `canopy_peak_pos` | 0.4 | 0.1 – 0.9 |  | Peak position within the hump (0 = front, 1 = rear) |
| `tail_end_width_mm` | 55 | 0 – 1000 | mm | Width of the tail-end section (0 together with the height = pointed tail) |
| `tail_end_height_mm` | 75 | 0 – 1000 | mm | Height of the tail-end section |
| `tail_upsweep` | 0.45 | -0.2 – 0.9 |  | Tail-end centre height relative to half the height (+ = up) |
| `tail_shape` | 1 | 0.5 – 2.5 |  | 1 = smooth cubic taper, > 1 keeps the body full for longer |
| `n_nose_stations` | 9 | 3 – 30 |  | Loft sections in the nose |
| `n_mid_stations` | 4 | 0 – 20 |  | Loft sections in the mid-body |
| `n_tail_stations` | 8 | 3 – 30 |  | Loft sections in the tail cone |
| `n_section_points` | 40 | 16 – 120 |  | Spline points around each section |

The cross-sections are superellipses, `|y/b|ⁿ + |z/a|ⁿ = 1`, where `a` is the
half width, `b` the upper or lower half height, and `n` the exponent. The upper
and lower halves have separate exponents, which blend to the nose and tail
values along the body.

#### `tail`

| Parameter | Default | Allowed | Unit | Meaning |
|---|---|---|---|---|
| `configuration` | `conventional` | `conventional`, `t_tail`, `cruciform`, `h_tail`, `v_tail`, `inverted_v`, `y_tail` |  | Empennage layout |
| `vh` | 0.55 | 0.3 – 0.9 |  | Horizontal tail volume coefficient |
| `vv` | 0.045 | 0.02 – 0.09 |  | Vertical tail volume coefficient |
| `h_area_mm2` | 0 | 0 – 100,000,000 | mm² | Fixed stabiliser area (0 = size it from the volume coefficient Vh) |
| `v_area_mm2` | 0 | 0 – 100,000,000 | mm² | Fixed fin area (0 = size it from the volume coefficient Vv) |
| `h_aspect_ratio` | 4.5 | 2.5 – 7 |  | Stabiliser aspect ratio (also used for the V-tail panels) |
| `h_taper_ratio` | 0.6 | 0.3 – 1 |  | Stabiliser tip chord divided by its root chord |
| `h_sweep_deg` | 6 | 0 – 40 | ° | Stabiliser quarter-chord sweep |
| `h_dihedral_deg` | 0 | -10 – 15 | ° | Stabiliser dihedral (ignored for V-tails) |
| `h_incidence_deg` | -1 | -5 – 3 | ° | Stabiliser setting angle (+ = nose up) |
| `v_aspect_ratio` | 1.6 | 0.8 – 2.5 |  | Fin aspect ratio (per fin) |
| `v_taper_ratio` | 0.55 | 0.3 – 1 |  | Fin tip chord divided by its root chord |
| `v_sweep_deg` | 30 | 0 – 55 | ° | Fin quarter-chord sweep |
| `v_tail_angle_deg` | 0 | 0 – 60 | ° | Panel angle of V, inverted-V and Y tails; 0 = automatic (Purser-Campbell), otherwise 15 to 60 |
| `stab_height_frac` | 0.5 | 0.2 – 0.9 |  | Cruciform: stabiliser height as a fraction of the fin height |
| `fin_below_frac` | 0.3 | 0.05 – 0.55 |  | H-tail: share of each endplate fin below the stabiliser |
| `ventral_fin_frac` | 0.3 | 0.05 – 0.55 |  | Y-tail: share of the fin area carried by the ventral fin |
| `fin_x_offset_mm` | 0 | -500 – 500 | mm | Move the fin(s) aft (+) or forward (-) from the default position |
| `naca` | `0010` | `00xx` (symmetric) |  | Symmetric NACA 4-digit section for all tail surfaces |
| `airfoil_file` | (empty) | empty or `.dat` path |  | .dat file used instead of the NACA section |
| `n_points_per_surface` | 0 | 0 – 200 |  | 0 = use the airfoil points as they are, 10-200 = cosine resampling |

The seven tail layouts:

| Layout | Description |
|---|---|
| `conventional` | Low-set horizontal stabiliser and a single vertical fin |
| `t_tail` | Stabiliser on top of the fin |
| `cruciform` | Stabiliser part-way up the fin (`stab_height_frac`) |
| `h_tail` | Stabiliser with twin endplate fins (`fin_below_frac`) |
| `v_tail` | Two inclined panels (ruddervators) |
| `inverted_v` | V-tail pointing down (A-tail) |
| `y_tail` | V-tail plus a ventral fin (`ventral_fin_frac`), MQ-9 style |

Parameters that do not apply to the chosen layout are ignored, and the GUI
greys them out. For example, fin aspect ratio, taper and sweep do nothing for a
V-tail.

#### `integration`

| Parameter | Default | Allowed | Unit | Meaning |
|---|---|---|---|---|
| `wing_x_frac` | 0.3 | 0.15 – 0.55 |  | Wing root leading-edge position as a fraction of the fuselage length |
| `wing_vertical_pos` | 0.6 | -1 – 1 |  | -1 = low wing, 0 = mid wing, +1 = high wing (the root always stays inside the fuselage) |
| `wing_incidence_deg` | 2 | -3 – 6 | ° | Wing root setting angle relative to the fuselage axis (+ = nose up) |
| `tail_overhang_frac` | 0 | -0.5 – 0.4 |  | How far the tail root trailing edge reaches past the fuselage end, as a fraction of the tail root chord (negative = ahead of the end) |
| `tail_vertical_pos` | 0 | -1 – 1 |  | Tail root height within the tail cone: -1 = lowest, 0 = middle, +1 = highest that still fits |

---

## Cross-component constraints

Every rule must hold before the aircraft is built. The limits are in the
`constraints` list of the configuration file and can be edited there.

| Rule | Expression | Allowed | Purpose |
|---|---|---|---|
| `fuselage_length_to_span` | `fuselage.length_mm / wing.span_mm` | 0.35 – 1.2 | Fuselage length versus wing span (UAVs 0.45-0.8, light aircraft 0.7-0.9) |
| `fuselage_width_to_span` | `fuselage.max_width_mm / wing.span_mm` | 0.03 – 0.2 | Fuselage must not swallow too much of the wing span |
| `fuselage_fineness` | `fuselage.length_mm / sqrt(fuselage.max_width_mm * fuselage.max_height_mm)` | 4 – 14 | Fineness ratio: length over the equivalent diameter |
| `fuselage_height_to_width` | `fuselage.max_height_mm / fuselage.max_width_mm` | 0.6 – 1.8 | Cross-section aspect: height over width |
| `fuselage_nose_plus_tail` | `fuselage.nose_frac + fuselage.tail_frac` | 0.3 – 0.9 | Leaves a mid-body for the wing box |
| `canopy_within_body` | `fuselage.canopy_start_frac + fuselage.canopy_length_frac` | 0 – 0.7 | Hump ends before the tail cone region |
| `canopy_height_ratio` | `fuselage.canopy_height_mm / fuselage.max_height_mm` | 0 – 0.35 | Hump height vs fuselage height |
| `tail_end_width_ratio` | `fuselage.tail_end_width_mm / fuselage.max_width_mm` | 0 – 0.5 | Tail-end section vs max section |
| `tail_end_height_ratio` | `fuselage.tail_end_height_mm / fuselage.max_height_mm` | 0 – 0.6 | Tail-end section vs max section |
| `wing_root_chord_to_length` | `derived.wing_root_chord_mm / fuselage.length_mm` | 0.08 – 0.4 | Wing root chord vs fuselage length |
| `wing_root_thickness_ratio` | `derived.wing_root_thickness_mm / derived.fuselage_height_at_wing_mm` | 0 – 0.85 | Wing root thickness must fit in the local fuselage height |
| `wing_root_fit` | `derived.wing_root_fit_mm / fuselage.max_height_mm` | 0 – 10 | Vertical room for the wing root inside the fuselage (< 0 = root sticks out) |
| `wing_root_te_position` | `derived.wing_root_te_x_mm / fuselage.length_mm` | 0.2 – 0.75 | Wing root trailing edge stays ahead of the thin tail cone |
| `wing_exposed_span` | `1 - fuselage.max_width_mm / wing.span_mm` | 0.8 – 1 | Share of the span outside the fuselage |
| `tail_arm_to_mac` | `derived.tail_arm_mm / derived.wing_mac_mm` | 2 – 5 | Tail arm in wing MACs (typical 2.5-4) |
| `wing_tail_gap` | `derived.wing_tail_gap_mm / derived.wing_mac_mm` | 0.25 – 10 | Tail leading edge behind the wing trailing edge, in wing MACs |
| `stab_span_to_wing_span` | `derived.tail_span_mm / wing.span_mm` | 0.15 – 0.5 | Tail span vs wing span |
| `fin_height_to_fuselage` | `derived.tail_height_mm / fuselage.max_height_mm` | 0.4 – 5 | Vertical extent of the tail from its root (up or down) vs fuselage height |
| `tail_root_fit` | `derived.tail_root_fit_mm / fuselage.max_height_mm` | 0 – 10 | Vertical room for the tail root inside the tail cone (< 0 = does not fit) |
| `tail_root_on_fuselage` | `derived.tail_root_overlap_frac` | 0.55 – 1 | Share of the tail root chord attached to the fuselage |
| `tail_below_fuselage` | `derived.tail_below_fuselage_mm / fuselage.max_height_mm` | -10 – 1 | How far tail surfaces hang below the fuselage bottom |
| `tail_volume_h` | `derived.tail_vh_ratio` | 0.85 – 1.15 | Achieved over target Vh (always 1 when a fixed stabiliser area is given) |
| `tail_volume_v` | `derived.tail_vv_ratio` | 0.85 – 1.15 | Achieved over target Vv (always 1 when a fixed fin area is given) |

In addition, these **hard checks** always apply, whatever the configuration:
- the wing root fits inside the fuselage;
- the tail root fits inside the tail cone;
- the tail root is attached to the fuselage;
- the tail does not overlap the wing in x;
- the wing span is larger than the fuselage width.

Some geometry cannot be constructed at all. For example, with a very short
fuselage there may be no room for the tail behind the wing. That is reported
as an error that names the parameters to change.

### Derived values available to constraints

Run `python src/aircraft_sw.py --check` to see every derived value for the current
configuration. They include:

- **Wing:** `wing_area_mm2`, `wing_root_chord_mm`, `wing_tip_chord_mm`,
  `wing_mac_mm`, `wing_sweep_le_deg`, `wing_root_le_x_mm`, `wing_root_te_x_mm`,
  `wing_ac_x_mm`, `wing_root_y_mm`, `wing_root_thickness_mm`,
  `wing_root_fit_mm`, `wing_tip_y_mm`.
- **Fuselage:** `fuselage_height_at_wing_mm`, `fuselage_nose_end_x_mm`,
  `fuselage_tail_start_x_mm`, `fuselage_fineness`, `fuselage_top_max_mm`,
  `fuselage_bottom_min_mm`.
- **Tail:** `tail_arm_mm`, `tail_origin_x_mm`, `tail_origin_y_mm`,
  `tail_s_h_mm2`, `tail_s_v_mm2`, `tail_v_angle_deg`, `tail_vh_effective`,
  `tail_vv_effective`, `tail_vh_ratio`, `tail_vv_ratio`, `tail_le_min_x_mm`,
  `tail_te_max_x_mm`, `tail_span_mm`, `tail_height_mm`, `tail_root_fit_mm`,
  `tail_root_overlap_frac`, `tail_below_fuselage_mm`.
- **Aircraft:** `wing_tail_gap_mm`, `aircraft_length_mm`, `aircraft_span_mm`,
  `aircraft_height_mm`.

---

## The GUI (Aircraft Designer)

```powershell
python src/aircraft_gui.py [config.json]
```

### Layout

| Area | Content |
|---|---|
| **Sidebar** | Pages: Wing, Fuselage, Tail, Placement, Constraints, Design sweep, Build & Export. Red badges count the problems on each page; the blue badge counts iterated parameters. File buttons: Open, Save, Save as, Reset all. Appearance (Light / Dark, remembered for the next start; the first start follows Windows) and UI scale. |
| **Parameter pages** | Parameters grouped into cards. Each row has: a status dot, the name and description (with the rendered formula where there is one), a slider, a number field, the unit, the min/max line, an **Iterate** button and a reset button (↺). A filter box searches by name or description. |
| **Status card** (top right) | "✓ Ready to build" or "✗ N issues" with the first problem (hover for the full text), and the **Build** button. |
| **Preview** tab | Live top, side and front views, with the tail arm dimensioned |
| **Checks** tab | Every problem in plain words, and which pages it involves |
| **Data** tab | Key figures (wing area, MAC, chords, tail arm, tail areas, achieved Vh/Vv, root fits) and every derived value |

### Input validation

- **Sliders** move only within the parameter's range.
- **Number fields** filter keystrokes:
  - only number syntax is accepted;
  - a minus sign is rejected when the minimum is 0 or more;
  - digits that would go past the limits are rejected.
- A value **below the minimum while typing** turns the field red and is not
  used. On **Enter** or leaving the field, out-of-range values snap to the
  nearest limit, with a message in the status bar.
- **Choice and text fields:** the tail layout is a dropdown; NACA codes are
  checked against their pattern (the tail code must be symmetric, `00xx`);
  airfoil files are picked with *Browse* and must exist.
- **Parameters that don't apply** to the current settings are greyed out:
  - fin settings for a V-tail;
  - the V-panel angle except for V-type tails;
  - the NACA code when an airfoil file is set;
  - the hump shape when the hump height is 0.

### Live checking

After every change (about 0.2 s after you stop typing or sliding), the whole
aircraft is integrated and checked:
- Parameters involved in a broken rule get an amber or red dot; hover for the
  reason.
- The page badges, the Constraints page and the status card update.
- **Build stays disabled** until everything passes.

The preview always draws the current settings, even when they break rules
(its caption then turns red and says how many issues block the build). For
example, a wing too big for the fuselage is drawn with the tail at the end of
the fuselage, sized for a 3 x MAC arm, so you can see the overlap. Only
contradictory inputs that have no geometry at all (for example a tail-end
section larger than the fuselage section) keep the previous design on screen,
with a caption saying so.

### Preview

- The three views are resized from the aircraft's proportions whenever the
  geometry changes or the window is resized, so the complete aircraft is always
  visible.
- Margins are sized to the label fonts, so labels are never clipped.
- For extreme proportions (very large span or a very long fuselage), every view
  keeps a readable height.
- While you drag a slider, the preview waits and redraws once when you release.

### Airfoils and pythonFoil

pythonFoil (the [`pythonFoil/`](pythonFoil/) folder) is the built-in airfoil
design tool with its own window and Python environment. The two programs share
only `.dat` files in the [`Airfoils/`](Airfoils/) folder:

1. Press **Airfoil Designer** in the sidebar. pythonFoil opens in its own window,
   on the current airfoil: the `.dat` file if one is set, otherwise the NACA
   code. Press it on the **Tail** page to design the tail airfoil; on any other
   page it designs the wing airfoil.
2. Design the section in pythonFoil and save it with **Save .dat…**. The
   dialog opens in `Airfoils/`.
3. The Aircraft Designer notices the new or changed file within a few seconds and
   checks it. If it is valid, the file becomes the wing (or tail) **Airfoil
   file**, and the aircraft is checked and previewed again. Saving the same
   file again updates the aircraft too. The status bar names the airfoil, or
   the reason it was rejected.

The **Airfoil file** row on the Wing and Tail pages is a list of every `.dat`
in `Airfoils/`. It updates when files are added or removed. *(NACA section)*
returns to the NACA code. **Browse…** (starting in `Airfoils/`) or a typed
path still accepts any `.dat` file elsewhere. Library files are stored in the
configuration as `Airfoils/<name>.dat`, so configurations stay valid when the
program folder moves. Builds use exactly the selected file, in SolidWorks and
CATIA alike.

Every file is read as the build reads it before it is used. A file is
refused, with the reason, if it is missing or unreadable, has too few points,
contains invalid numbers, holds several elements (pythonFoil's multi-element
`999.9` text), or has a surface that folds back in x (rotated or extreme flap
deflections, crossing surfaces). Mild flap deflections that stay single-valued
are accepted.

pythonFoil is found in `pythonFoil/` inside or next to the program folder, or
in the folder named by the `PYTHONFOIL_DIR` environment variable. Otherwise
you are asked for it once, and your choice is remembered. It runs with its own
`pythonFoil/.venv` (PyQt5); without one, a Python on `PATH` is used, as
`run_pythonFoil.bat` does. pythonFoil keeps working on its own exactly as
before.

### Building and exporting (Build & Export page)

- **CAD software.** *SolidWorks* or *CATIA V5*. The same selector is in the
  sidebar under the page list; both stay in sync. The choice is used by the
  **Build ▸** button, this page and the design sweep, and is remembered for
  the next start (`%APPDATA%\AircraftDesigner\settings.json`). If the chosen
  system is not installed you are warned before a build starts.
- **Always create a new part.** When this is off, SolidWorks rebuilds the
  aircraft in the active part, and CATIA builds in the active part only if it
  is completely empty (a part with anything in it is never changed; a new
  window opens instead). When it is on, every build opens a new part. It is
  on when the program starts and when a configuration is opened.
- **Save part as.** An optional `.SLDPRT` (SolidWorks) or `.CATPart` (CATIA)
  path. Switching the CAD software changes the extension of a typed path.
- **Also export a STEP file.** Writes a `.step` copy of the part as well: next
  to the saved part with the same name, or `output/aircraft.step` when no save
  path is given. The switch is shared with the *STEP files* box on the sweep
  page and is on when the program starts.
- **Build aircraft in SolidWorks / CATIA V5.** Runs `aircraft_sw.py --cad …`
  with the current values (written to `%TEMP%\aircraft_designer_config.json`)
  and streams the log into the page.
- **Stop build.** While a build runs, the build button (and **Build ▸** in the
  status card) turns into a red **Stop** button. It ends the build script.
  SolidWorks or CATIA stays open with what was built so far, unsaved. The sweep's
  *Build valid designs* button works the same way.
- **Export preview image…** Saves a PNG three-view drawing. The save dialogs
  for the image and the report start in `output/`.
- **Export report…** Saves a text report: parameters with ranges, derived
  values, constraint results and any issues.

### Files and shortcuts

- **Ctrl+S** saves and **Ctrl+O** opens a configuration. The title bar shows
  unsaved changes, and you are asked before closing with unsaved work.
- Saving writes the configuration with one parameter per line, including the
  sweep definition.
- **Reset all** and the per-row **↺** buttons return to the values in the
  loaded file.
- Rendered formula images are cached in `%LOCALAPPDATA%\AircraftDesigner\tex`.
  You can delete this folder at any time; it is rebuilt automatically.

---

## Design sweep

A design sweep generates a family of aircraft from the current configuration.
You choose which parameters to vary; all others stay fixed.

### Choosing parameters

In the GUI, press **Iterate** on a parameter:

| Parameter type | You set |
|---|---|
| Number | **Min**, **Max** and number of **Iterations** (2–200). The panel lists the exact values. Values must lie within the parameter's own limits; integers are rounded and duplicates removed. |
| Choice (tail layout) | Tick boxes for the layouts to include |
| NACA code | A list of codes, e.g. `0009, 0010, 0012`; invalid codes are dropped |

The Design sweep page lists the selected parameters, where you can edit or
remove them.

### Sampling modes

| Mode | Designs | Description |
|---|---|---|
| **Full grid** | product of the iterations | Every combination (e.g. 5 spans × 3 tails = 15) |
| **Linked** | the largest iteration count | All parameters step together; design *k* uses the *k*-th value of each |
| **Random (Latin hypercube)** | *N* (you choose) | Values spread evenly over each range, combined at random. Seeded, so results are reproducible. Optionally keeps sampling until *N* **valid** designs are found. |

A sweep is limited to 5000 designs. Checking one design takes about 5 ms.

### Results

- **Results table.** Every design is checked exactly like a single aircraft.
  The table shows its values, key figures (wing area, MAC, tail arm, tail areas,
  length) and, for rejected designs, the reason.
- **Selecting a design** previews it, and double-clicking loads it into the
  editor.
- **Export valid designs…** writes, into the chosen folder:
  - `design_###.json`: a complete configuration for each **valid** design,
    including a `_design` block recording its index and iterated values;
  - `sweep_summary.csv`: all designs with their status, values, metrics and
    issues;
  - optionally, a preview PNG per design.
- **Build valid designs in SolidWorks… / CATIA V5…** exports the designs, then
  builds each one in a new part of the chosen CAD software. Each part is saved
  as `design_###.SLDPRT` or `design_###.CATPart` (with *STEP files* ticked,
  also as `design_###.step`) and closed. Every file is checked again before it
  is built.

### Sweep from the command line

```powershell
# use the sweep stored in the configuration file
python src/aircraft_sweep.py run --out designs

# or define it on the command line (replaces the stored sweep)
python src/aircraft_sweep.py run --vary wing.span_mm=3000:4200:5 --vary wing.aspect_ratio=8:12:3 --out designs
python src/aircraft_sweep.py run --vary tail.configuration=conventional,t_tail,v_tail --mode linked
python src/aircraft_sweep.py run --vary wing.span_mm=3000:4200:2 --vary fuselage.length_mm=2000:2800:2 --mode random --samples 30 --seed 7 --out designs --previews

# build every design_*.json in a folder (one .SLDPRT each)
python src/aircraft_sweep.py build designs
python src/aircraft_sweep.py build designs --keep-open
python src/aircraft_sweep.py build designs --cad catia   # one .CATPart each
python src/aircraft_sweep.py build designs --step        # ... plus a .step each
```

`--vary` takes `SECTION.NAME=MIN:MAX:N` for numbers and `SECTION.NAME=A,B,C`
for choices or NACA codes.

---

## Command-line reference

### `aircraft_sw.py`: the complete aircraft

| Option | Meaning |
|---|---|
| `--config FILE` | Configuration file (default `configs/aircraft_config.json`) |
| `--set SECTION.NAME=VALUE` | Override a value; repeatable; still checked against its limits |
| `--cad solidworks\|catia` | CAD system to build in (default `solidworks`) |
| `--check`, `--dry-run` | Validate and print the report; do not start any CAD system |
| `--plot` | Write `output/aircraft_preview.png` (three views) |
| `--save PATH` | Save the part to this path: `.SLDPRT` for SolidWorks, `.CATPart` for CATIA (added if missing) |
| `--step [PATH]` | Also export a STEP file: to `PATH` (`.step` added unless it ends in `.step` / `.stp`), or without `PATH` next to the `--save` file with the same name, or `output/aircraft.step` if the part is not saved |
| `--new-part` | Always create a new part instead of rebuilding the active one (CATIA: instead of using an empty active part) |

Exit codes: `0` success; `2` configuration rejected (the reasons are listed);
`1` CAD automation is not available on this platform, or the part could not be
saved or exported to STEP.

### `aircraft_sweep.py`: design sweep

| Command / option | Meaning |
|---|---|
| `run` | Generate and check designs |
| `--config FILE` | Configuration file |
| `--vary SEC.NAME=MIN:MAX:N` / `SEC.NAME=A,B,C` | Iterate a parameter (repeatable) |
| `--mode grid\|linked\|random` | Sampling mode |
| `--samples N`, `--seed S` | Random sampling settings |
| `--out DIR` | Write the valid designs and `sweep_summary.csv` |
| `--previews` | Also write one preview PNG per design |
| `build DIR` | Build every `design_*.json` in `DIR` into its own part |
| `--cad solidworks\|catia` | CAD system for `build` (default `solidworks`): `.SLDPRT` or `.CATPart` files |
| `--keep-open` | Leave the built parts open in the CAD system |
| `--step` | With `build`: also export each part as `design_###.step` |

`run` returns `2` when the sweep definition is invalid. `build` returns `1` if
any design could not be built or saved.

---

## The SolidWorks model

- **Connection.** The scripts use the SolidWorks COM API through pywin32 and
  start SolidWorks if needed.
- **One part, one body.**
  - The wing is lofted through its sections and mirrored.
  - The fuselage is lofted from a nose-tip point through superellipse
    sections.
  - Each tail panel is lofted.
  - Everything merges into a **single solid body**.
  - The build log reports the body count, volume and surface area.
- **Feature names.** All features are prefixed: `Wing_…`, `Fus_…` /
  `Fuselage_Loft`, and `Tail_…`.
- **Rebuilding.** Running the build again on a part that already contains an
  aircraft deletes those features (last first) and rebuilds from the current
  parameters. Your own features are kept unless they depend on an aircraft
  feature; those children are deleted with it. Use `--new-part` (or the GUI
  switch) to start fresh instead.
- **Construction planes** are hidden after the build.
- **Global variables.** Every numeric parameter and derived value is written to
  the part's equations as `AC_<section>_<name>` and `AC_derived_<name>`, for
  example `"AC_wing_span_mm" = 3600` or `"AC_derived_tail_arm_mm" = 1393.83`.
  Use them for reference dimensions or downstream features.
- **Saving.** `--save` or the GUI's *Save part as* uses `SaveAs3` with a
  silent save. A failed save is retried and then reported as an error.
- **STEP export.** `--step` (or the GUI switch) calls `SaveAs3` once more with
  a `.step` path, saved as a copy, so the open document keeps its own name.
  SolidWorks uses its STEP export options (AP214 unless changed in
  *Tools > Options > System Options > Export*). Units are millimetres.

---

## The CATIA model

Built by [`catia_builder.py`](src/catia_builder.py) from exactly the same section
coordinates as the SolidWorks model, in the same coordinate system (X aft from
the nose tip, Y up, Z spanwise, mm). The steps map one to one:

| Step | SolidWorks | CATIA V5 |
|---|---|---|
| Document | New part from the default template | `Documents.Add("Part")` |
| Section profiles | Sketch on a reference plane per station: upper + lower spline (+ TE line) | 3-D splines through the same points, joined into one closed curve, in a geometrical set |
| Wing | Loft, then mirror the body about the Front Plane | Multi-sections solid, then *Mirror* of PartBody about the XY plane |
| Fuselage | Loft from a nose-tip point through the superellipse sections | Multi-sections solid through the same closed sections (see the nose note below) |
| Tail | One loft per panel side | One multi-sections solid per panel side |
| Merge | *Merge result* on every loft → one solid body | All solids are added in **PartBody** → one solid |
| Parameters | Global variables `AC_*` | Real parameters `AC_*` in the parameter set `Aircraft_Parameters` |
| Clean-up | Hide construction planes | Hide the geometrical sets |
| Report / save | Mass properties, `SaveAs3` (`.SLDPRT`) | SPA measure (volume, area), `SaveAs` (`.CATPart`) |
| STEP export | `SaveAs3` as a copy (`.step`) | `ExportData(path, "stp")` |

- **Model tree.** `PartBody` holds `Wing_Loft`, `Wing_Mirror`,
  `Fuselage_Loft` and `Tail_Loft_<panel>`. The section curves are in the
  geometrical sets `Wing_Sections`, `Fus_Sections` and `Tail_Sections` (hidden
  after the build), with the same names as the SolidWorks sketches
  (`Wing_Section_0`, `Fus_Section_3`, `Tail_Sk_HStab_R_0`, …). The spline
  points are kept inside their splines, so the tree stays short.
- **Which part is used.** The aircraft is built in the active CATPart only if
  that part is **completely empty** (no features, sketches, bodies,
  geometrical sets, parameters or relations). Otherwise a new CATPart opens in
  its own window, so parts with your own work - or an earlier aircraft - are
  never changed and earlier designs stay open side by side. `--new-part` (or
  the GUI switch) always opens a new part; the sweep always does. The
  component scripts use the active part when it is empty or holds only this
  program's geometry (so `tail_sw.py` can add a tail to a fuselage part).
- **Nose and tail tip.** CATIA's automation interface does not accept a point
  as a loft section, so the fuselage starts at a tiny section of the same body
  law (1 % of the maximum width, at most 0.05 mm from the tip) instead of the
  tip point. A pointed tail end is closed the same way. The difference to the
  SolidWorks body is negligible: for the default aircraft the volumes agree
  within 0.3 % and the surface areas within 0.1 %.
- **Loft fallback.** If a multi-sections solid cannot be built directly, the
  builder makes a multi-sections surface and closes it into a solid (*Close
  Surface*), and says so in the log.
- **Saving.** The extension `.CATPart` is added if missing, and a file that is
  not open is overwritten silently. CATIA cannot hold two documents with the
  same file name, so if that name is already open (for example the window of
  your previous build), the part is saved under the next free name
  (`uav_2.CATPart`, `uav_3.CATPart`, …) and the log says so.
- **STEP export.** `--step` (or the GUI switch) writes the part with
  `ExportData` in CATIA's STEP format (settings under *Tools > Options >
  General > Compatibility > STEP*). The part document itself is not renamed.

---

## Using the component scripts on their own

Each component script still works independently with its own parameters and
JSON overrides. Add `--cad catia` to build in CATIA V5 instead of SolidWorks:

```powershell
python src/wing_solidworks.py --dry-run --plot         # wing geometry only + preview
python src/wing_solidworks.py --airfoil sd7062.dat --save C:\work\wing.SLDPRT
python src/wing_solidworks.py --export sections        # section XYZ files

python src/fuselage_sw.py -L 4000 -W 450 -H 520        # quick size change
python src/fuselage_sw.py --config fuselage.json --dry-run --plot

python src/tail_sw.py --list                           # the seven layouts
python src/tail_sw.py -c v_tail --tail-arm 1500 --dry-run --plot
python src/tail_sw.py --wing-config wing.json --save C:\work\tail.SLDPRT

python src/wing_solidworks.py --cad catia --save C:\work\wing.CATPart
python src/fuselage_sw.py --step                       # also write output/fuselage.step
python src/fuselage_sw.py --cad catia --new-part       # fuselage in a new CATPart ...
python src/tail_sw.py -c t_tail --cad catia            # ... then the tail into it
```

Their `--config` files contain any subset of the dataclass fields
(`WingParams`, `FuselageParams`, `TailParams`). When run on their own, the
scripts use the defaults built into each dataclass, not `aircraft_config.json`.
`--plot` writes `output/wing_preview.png`, `output/fuselage_preview.png` or
`output/tail_preview.png`.

---

## Extending the project

**Add a constraint.** Append an entry to `constraints` in the configuration.
Use any parameter or derived value, then check the new rule with
`python src/aircraft_sw.py --check`. No code changes are needed: the GUI shows the
new rule, with its formula rendered, on the Constraints page.

**Change a limit.** Edit `min` / `max` of the parameter in the configuration.
The GUI sliders, number filters and sweep limits all follow automatically.

**Add a parameter:**
1. Add the field, with a default, to the component's dataclass (`WingParams`,
   `FuselageParams`, `TailParams`, or `IntegrationParams` in `aircraft_sw.py`).
2. Use it in that component's geometry code.
3. Add an entry with `value` / `min` / `max` / `unit` / `description` to the
   matching section of the configuration. The loader rejects a configuration
   that is missing a parameter.
4. Optionally, in `aircraft_gui.py`:
   - add it to `GROUPS` to place it in a card;
   - add it to `LABELS` for a friendly name;
   - add it to `FORMULAS` for a rendered formula;
   - add a rule to `relevant()` if it only applies to some layouts.

---

## Troubleshooting

| Problem | Solution |
|---|---|
| *"No default part template set"* | In SolidWorks: *Tools › Options › System Options › Default Templates*, choose a part template. |
| Cannot connect to SolidWorks | Run `python tools/connect.py`. Start SolidWorks and the terminal as the same Windows user with the same administrator rights. |
| Cannot connect to CATIA | Start CATIA V5 first, as the same Windows user and with the same administrator rights as the terminal / GUI. If it still fails, register CATIA for automation once: `cnext /regserver` from an administrator prompt in CATIA's `win_b64\code\bin` folder. |
| CATIA saved `uav_2.CATPart` instead of `uav.CATPart` | A part named `uav.CATPart` was still open in CATIA (usually the previous build). Close that window first if you want to overwrite the file. |
| *"Configuration rejected – nothing was built"* | The listed parameters or rules are out of range. `python src/aircraft_sw.py --check` shows every value and constraint. |
| *"tail arm is … mm: the tail does not fit behind the wing"* | The fuselage is too short for this wing position and tail size (for example a much larger span with the default fuselage: the wing chord grows with the span). Make the fuselage longer, move the wing forward (`integration.wing_x_frac`) or reduce the tail size. |
| *"tail root does not fit inside the tail cone"* | Increase `fuselage.tail_end_height_mm`, reduce `integration.tail_overhang_frac`, or use a thinner tail section. |
| Build button disabled in the GUI | At least one issue is open. See the Checks tab or the status card. |
| Save error in a batch build | The target `.SLDPRT` / `.CATPart` is probably open or locked; close it or choose another folder. |
| Components did not merge into one body | Check the intersections in SolidWorks. Usually the wing or tail root is very close to the fuselage surface; adjust `wing_vertical_pos` / `tail_vertical_pos` slightly. |
| GUI changes not visible | A running GUI keeps the code it was started with. Close and restart it after updating the files. |
| `run_bat.bat` says Python was not found | Install Python 3.10+ with *"Add python.exe to PATH"*, then run it again. If `.venv` was made with an older Python, delete the `.venv` folder first. |
| Packages seem out of date | Run `run_bat.bat --install`, or delete `.venv\requirements.installed` to force a reinstall on the next start. |
| *"pythonFoil stopped with an error"* / missing PyQt5 | Run `run_pythonFoil.bat` in the `pythonFoil` folder once. It installs pythonFoil's packages. The Aircraft Designer's own environment does not need PyQt5. |
| A saved airfoil is not picked up | Save it with pythonFoil's **Save .dat…** into `Airfoils/` (the default *Save…* writes JavaFoil `.txt`). Auto-assignment works for a pythonFoil started with the **Airfoil Designer** button; other files can be chosen from the list. |
| *"airfoil_file: … folds back in x"* / *"… multi-element"* | The section is not a single airfoil with two single-valued surfaces. Save one element without rotation or an extreme flap deflection. |
| Formulas look wrong after a matplotlib update | Delete `%LOCALAPPDATA%\AircraftDesigner\tex`; the cache is rebuilt automatically. |

---

## Parameter guide: meaning and effects

This section explains every input parameter: what it means, and what changes in
the aircraft when you change it. The [Parameter reference](#parameter-reference)
lists the defaults and allowed ranges.

The script builds **geometry**. The flight effects described here
(stability, drag, stall) are the usual design trends that explain *why* you
would change a value. The program does not compute them.

### Knock-on effects: the tail resizes itself

The tail is not a fixed size. It is placed at the end of the fuselage, and its
areas are recomputed from the tail volume coefficients:

```
S_h = V_h · S_w · MAC_w / l_t          S_v = V_v · S_w · b_w / l_t
```

So any change to the wing area `S_w`, wing MAC `MAC_w`, wing span `b_w` or tail
arm `l_t` changes the tail as well. Measured from the default design:

| Change | Tail arm | Stabiliser area | Why |
|---|---|---|---|
| `fuselage.length_mm` 2400 → 2800 | +21 % | −17 % | The tail moves aft with the fuselage end |
| `wing.sweep_deg` 0 → 20 | −23 % | +30 % | The wing's aerodynamic centre moves 296 mm aft |
| `integration.wing_x_frac` 0.30 → 0.25 | +9 % | −8 % | The wing moves forward |
| `wing.aspect_ratio` 10 → 14 (same span) | +5 % | −51 % | Smaller wing area and MAC |
| `integration.tail_overhang_frac` 0 → 0.3 | +6 % | −5 % | The tail reaches further past the fuselage end |
| `tail.fin_x_offset_mm` 0 → +50 | −3.5 % | +4 % | The fin's root trailing edge is now the aft-most, and it is kept at the fuselage end, so the whole tail moves forward |

The fuselage does **not** scale with the wing. If you make the wing much
larger or smaller, scale the fuselage lengths by the same factor. Otherwise
the tail will not fit behind the wing (see [Troubleshooting](#troubleshooting)).

### Wing parameters

| Parameter | What it is | What changing it does |
|---|---|---|
| `span_mm` | Tip-to-tip span `b`. | All wing lengths scale with it (AR and taper fixed): area ∝ b², chords ∝ b. A bigger wing lifts more. The tail grows quickly (S_h ∝ S_w·MAC), but the fuselage stays the same, so also scale the fuselage. Watch `fuselage_length_to_span`, `wing_exposed_span`, `wing_root_chord_to_length` and the tail-arm check. |
| `aspect_ratio` | Slenderness, `AR = b² / S_w`. | At a fixed span, a higher AR gives a smaller area and narrower chords (`c_root = 2b / (AR(1+λ))`). Aerodynamically: less induced drag, so a better glide ratio and endurance (gliders and long-endurance UAVs use 12–25). The cost is higher bending loads, a thinner root in mm and a lower Reynolds number. The tail shrinks with the wing area and MAC. |
| `taper_ratio` | Tip chord ÷ root chord, `λ`. | Area and span stay the same; a lower λ moves area inboard (bigger root, smaller tip). 0.4–0.6 is close to the ideal elliptical lift distribution (lowest induced drag) and a light structure. 1.0 is a rectangular wing: simple to build, gentle stall. Below about 0.3 the tips stall first, so add washout. A bigger root chord affects `wing_root_chord_to_length` and `wing_root_te_position`. |
| `sweep_deg` | Angle of the reference chord line (see `sweep_ref`); + = swept back. | Moves the tips aft and the wing's aerodynamic centre aft, which shortens the tail arm and enlarges the tail (+30 % at 20°). Aerodynamically: sweep raises the critical Mach number (only relevant near the speed of sound) and lowers the lift slope. Aft sweep adds roll stability and makes the tips stall first; forward sweep (negative) does the opposite. Low-speed UAVs use 0–5°. |
| `sweep_ref` | Chord fraction the sweep is measured on: 0 = leading edge, 0.25 = quarter chord, 1 = trailing edge. | Decides which line is straight. On a tapered wing this matters even at 0° sweep: 0 gives a straight leading edge and a forward-swept trailing edge, 0.25 a straight quarter-chord line (the aerodynamic standard), and 1 a straight trailing edge with a swept-back leading edge. It moves the tip chord fore and aft, and with it the wing's aerodynamic centre and the tail arm. |
| `dihedral_deg` | Upward angle of the wing panels; + = tips up. | The tips rise by `b/2 · tan Γ`. More dihedral increases roll stability: the aircraft returns to wings-level by itself. Too much causes Dutch roll (a wallowing motion) and slower roll response. A high wing already adds roll stability, so high-wing aircraft need less dihedral than low-wing ones. Anhedral (negative) is used where roll stability is already high. |
| `twist_deg` | Tip incidence relative to the root; negative = washout. | The tip sections are rotated nose-down along the span (linear from root to tip). Washout makes the root stall before the tips, so the ailerons keep working and the stall is gentle. It also reshapes the spanwise lift distribution. Typical values are −1° to −4°; too much costs efficiency in cruise. |
| `twist_axis` | Chord fraction the sections are rotated about. | Has almost no aerodynamic effect. It chooses which line stays on the dihedral line: 0 keeps the leading edge in place (the trailing edge moves), 0.25 is the usual choice, and 1 keeps the trailing edge straight. It slightly changes the tip leading- and trailing-edge heights. |
| `n_stations` | Number of loft sections from root to tip. | Model quality only; the size and shape of the planform do not change. Two sections are exact for an untwisted wing. With twist, more sections follow the linear twist more closely. More sections build more slowly. |
| `naca` | NACA 4-digit section, `MPTT`: max camber M % of the chord, at P tenths of the chord, thickness TT %. `4412` = 4 % camber at 40 %, 12 % thick. | **Camber**: more lift at a given angle and a higher maximum lift, but a stronger nose-down pitching moment that the tail must trim (see `h_incidence_deg`). **Thickness**: a deeper spar (stronger, lighter structure), more internal volume and a gentler stall, but a little more drag. The root thickness must fit inside the fuselage (`wing_root_thickness_ratio` ≤ 0.85, `wing_root_fit`). |
| `airfoil_file` | A Selig or Lednicer `.dat` file; overrides `naca`. | Use any real airfoil, for example from the UIUC airfoil database. Its thickness and camber have the same effects as above. Leave it empty to use `naca`. |
| `n_points_per_surface` | 0 = use the file's points as they are; 10 or more = resample each surface with that many points, packed towards the leading and trailing edges (cosine spacing). | Smoothness and robustness only. Use it when a `.dat` file has very many, very few or unevenly spaced points, which can make the loft bumpy or fail. |

### Fuselage parameters

| Parameter | What it is | What changing it does |
|---|---|---|
| `length_mm` | Total length `L`, nose tip to tail end. | The main lever on the tail arm: the wing sits at `wing_x_frac · L` and the tail at the end, so a longer fuselage gives a longer arm and a smaller tail (2400 → 2800: stabiliser −17 %). It also adds internal volume, weight and skin (friction drag). Watch `fuselage_length_to_span`, `fuselage_fineness` and `tail_arm_to_mac` (2–5 MAC). |
| `max_width_mm` | Maximum width `W`. | Payload space and frontal area (drag). A wider body covers more of the wing span (`wing_exposed_span`, `fuselage_width_to_span`) and lowers the fineness ratio. The canopy and tail-end checks are ratios to it. |
| `max_height_mm` | Maximum height `H`, without the canopy hump. | Room for the wing root (`wing_root_fit`, `wing_root_thickness_ratio`) and payload. The tail fit, the fin-height check and the canopy-height check are measured against it. Keep `H/W` within 0.6–1.8. |
| `nose_frac` | Nose length ÷ `L` (nose tip to the start of the full-size section). | Short = blunt, stubby nose; long = slender nose with less drag and more room for a camera or engine. The constant mid-body (where the wing usually sits) is `1 − nose_frac − tail_frac`, so a longer nose shortens it (`fuselage_nose_plus_tail` ≤ 0.9). A wing that ends up in the thin nose region has less room for its root. |
| `tail_frac` | Tail-cone length ÷ `L`. | A longer cone tapers more gently: less flow separation and drag (the script warns above a 22° upsweep). The body becomes thin earlier, though, so the wing must stay ahead of it (`wing_root_te_position`). It does not move the tail itself, which is always at the fuselage end. |
| `nose_bluntness` | Shape of the nose profile: 2 = elliptical, > 2 blunter, < 2 more pointed. | Higher values fill the nose out quickly (more volume, bus-like nose); lower values give a pointed, ogive-like nose. Only the nose changes. |
| `nose_droop` | Nose-tip height as a fraction of `H/2`; negative = below the centreline. | Negative values give the typical drooped nose (better downward view for a camera or pilot, and a flatter belly). Positive values raise the tip. Only the nose changes. |
| `section_n_top` | Superellipse exponent of the upper half of the cross-section: 2 = ellipse, larger = boxier. | Boxier shoulders give more internal volume and a flatter top for mounting a high wing, at a slightly higher wetted area. |
| `section_n_bottom` | Exponent of the lower half: larger = flatter floor. | A flat floor suits payload bays, camera hatches and belly landings. |
| `section_n_nose`, `section_n_tail` | Exponents at the nose tip and at the tail end. Values are blended along the body. | 2 keeps the nose and tail round; larger values make them squarer. |
| `canopy_start_frac` | Start of the canopy or avionics hump, as a fraction of `L`. | Moves the hump fore and aft. The hump must end before the tail-cone region (`canopy_within_body`: start + length ≤ 0.7). |
| `canopy_length_frac` | Length of the hump ÷ `L`. | Longer hump = more volume on top (avionics, satcom dome, cockpit). |
| `canopy_height_mm` | Extra height at the hump peak; 0 = no hump. | Changes the side profile and adds frontal area (drag). The hump raises the top line, so a high wing under it is placed higher. Limit: `canopy_height_ratio` ≤ 0.35 of `H`. |
| `canopy_peak_pos` | Position of the peak inside the hump: 0 = front, 1 = rear. | Front values give a steep windscreen and a long fairing behind; rear values the opposite. |
| `tail_end_width_mm`, `tail_end_height_mm` | Size of the small section at the very end of the fuselage, where the tail is mounted (tail post or boom). 0 for both = pointed tail. | Bigger values give the tail root more room (`tail_root_fit`) and a stiffer mounting, but a blunter end (base drag). Limits: ≤ 0.5 × W and ≤ 0.6 × H. |
| `tail_upsweep` | Height of the tail-end centre as a fraction of `H/2`; + = up. | Positive values sweep the underside upwards: ground clearance for take-off rotation and for a pusher propeller, and it raises the tail surfaces out of the wing wake. Too much gives a steep upsweep (separation drag, warning above 22°) or puts the tail end above the top line (error). |
| `tail_shape` | Taper law of the tail cone: 1 = smooth cubic, > 1 keeps the body full for longer. | Values above 1 keep more volume aft and close the cone quickly near the end; values below 1 start tapering earlier. |
| `n_nose_stations`, `n_mid_stations`, `n_tail_stations` | Loft sections in each part of the body (extra sections are added in the canopy automatically). | Model quality only: more sections follow the shape more closely but build more slowly; too few can leave bumps. |
| `n_section_points` | Spline points around each cross-section. | Smoothness of each section; the size does not change. |

### Tail parameters

| Parameter | What it is | What changing it does |
|---|---|---|
| `configuration` | Tail layout. Every layout is sized to the same `V_h` and `V_v`, so they have the same nominal pitch and yaw authority. | **conventional**: simple and light; the stabiliser sits in the wing and fuselage wake. **t_tail**: stabiliser out of the wake and propeller wash, and acts as an endplate on the fin; heavier fin, deep-stall risk. **cruciform**: in between. **h_tail**: twin endplate fins, short fins, used on twin-boom aircraft. **v_tail**: two surfaces instead of three (less wetted area and interference), but mixed ruddervator control. **inverted_v**: protects a pusher propeller, reduces ground clearance. **y_tail**: V-tail plus a ventral fin (MQ-9 style). |
| `vh` | Horizontal tail volume coefficient `S_h·l_t / (S_w·MAC_w)`. | The stabiliser area is directly proportional to it. Higher = more pitch stability and elevator authority (a wider usable CG range, trimming flaps), but more weight and drag. Typical: sailplane 0.5, homebuilt 0.5, single-engine GA 0.7, twin 0.8, jet transport 1.0. |
| `vv` | Vertical tail volume coefficient `S_v·l_t / (S_w·b_w)`. | The fin area is directly proportional to it. Higher = more weathercock (directional) stability and rudder authority (crosswind, engine failure on twins); too low gives weak yaw damping. Typical: sailplane 0.02, homebuilt and GA 0.04, twin 0.07, jet transport 0.09. |
| `h_area_mm2` | Fixed stabiliser area; 0 = size it from `vh`. | Use it to match an existing aircraft or kit. The area then stays fixed and the achieved `V_h` follows the arm (150 000 mm² on the default gives V_h = 0.44). The `tail_volume_h` check is skipped, so the stability is your responsibility. |
| `v_area_mm2` | Fixed fin area for all fins together; 0 = size it from `vv`. | As above, for the fin. On the H-tail it is split between the two fins; on the Y-tail between the V-panels and the ventral fin. |
| `h_aspect_ratio` | Stabiliser `b_h² / S_h` (full span); also used for the V-tail panels. | At the same area, a higher AR gives a wider span and narrower chords: more lift slope per area (more effective), but more bending and a weaker structure. Watch `stab_span_to_wing_span` (0.15–0.5). On the H-tail it also spreads the fins further apart. |
| `h_taper_ratio` | Stabiliser tip chord ÷ root chord. | Lower values give a bigger root chord (more root attached to the fuselage) and smaller tips; same trends as the wing taper. |
| `h_sweep_deg` | Stabiliser quarter-chord sweep. | Moves the tips aft. A swept stabiliser stalls later than the wing, which is good for recovery. On the H-tail it moves the fins aft. The tail is re-placed so its root still ends at the fuselage end, so the arm changes slightly. |
| `h_dihedral_deg` | Stabiliser dihedral. Ignored for V-type tails. | Raises the tips: more clearance from the ground and the wing wake, plus a small roll-stability contribution. Only the horizontal projection counts for pitch, so the area is enlarged automatically to keep `V_h`. |
| `h_incidence_deg` | Stabiliser setting angle relative to the fuselage axis; + = nose up. Also applied to V-tail panels. | Sets the trim. A cambered wing (for example 4412) pitches nose-down, so the stabiliser is set slightly negative to push the tail down at cruise. The difference between wing and stabiliser incidence (decalage: default 2 − (−1) = 3°) sets the trim speed and the neutral elevator position. Too large a value stalls the stabiliser or adds drag. |
| `v_aspect_ratio` | Fin `h² / S_v` per fin (also the ventral fin). | Higher = taller, narrower fin: more effective per area, but more root bending and height (`fin_height_to_fuselage`; a tall ventral fin hangs below the fuselage, `tail_below_fuselage`). Lower = long, low fin. |
| `v_taper_ratio` | Fin tip chord ÷ root chord. | Lower values give a longer root chord on the fuselage. A T-tail needs about 0.7 or more so the fin tip is long enough to carry the stabiliser (the script warns otherwise). |
| `v_sweep_deg` | Fin quarter-chord sweep. | Moves the fin tip aft. On a T-tail or cruciform the stabiliser sits on the fin, so more fin sweep moves it aft and lengthens its arm. A swept fin stalls later at large sideslip. |
| `v_tail_angle_deg` | V, inverted-V and Y tails: panel angle from horizontal; 0 = automatic `atan(√(S_v/S_h))` (about 42° with the defaults). | A steeper V gives more yaw and less pitch authority; a shallower V the opposite. With a manual angle, one of the two volume targets is no longer met exactly (`tail_volume_h` / `tail_volume_v` allow ±15 %). |
| `stab_height_frac` | Cruciform only: stabiliser height ÷ fin height. | Higher moves the stabiliser out of the wake (towards a T-tail) and, on a swept fin, aft. Lower moves it towards a conventional tail. |
| `fin_below_frac` | H-tail only: share of each endplate fin below the stabiliser. | Larger = fins extend further down (a more symmetric endplate, but less ground clearance, `tail_below_fuselage`). Smaller = fins mostly above. |
| `ventral_fin_frac` | Y-tail only: share of `S_v` carried by the ventral fin. | Larger = bigger ventral fin (less ground clearance). The V-panels then need less vertical area, so the automatic V angle becomes shallower. |
| `fin_x_offset_mm` | Moves the fin(s) aft (+) or forward (−) from the default position. | Moving the fin aft keeps the rudder out of the stabiliser's wake (better spin recovery). Because the aft-most root trailing edge stays at the fuselage end, an aft offset moves the whole tail forward (+50 mm: arm −49 mm, stabiliser +4 %). On a T-tail or cruciform the stabiliser is no longer centred on the fin. |
| `naca` | Symmetric NACA section `00TT` for every tail surface; TT = thickness %. | Thicker = stiffer, more room for hinges and servos, slightly more drag. The thickness is also used to fit the tail root inside the tail cone (`tail_root_fit`). |
| `airfoil_file` | `.dat` file instead of `naca`. | Same effects as above; it should be a symmetric section. |
| `n_points_per_surface` | Resampling of the tail airfoil, as for the wing. | Smoothness and robustness only. |

### Integration parameters

| Parameter | What it is | What changing it does |
|---|---|---|
| `wing_x_frac` | Wing root leading-edge position ÷ `L`. | Forward = longer tail arm and a smaller tail (0.30 → 0.25: stabiliser −8 %). It also moves the point the aircraft must balance at (the CG must be near the wing's aerodynamic centre; weight and CG are not computed here). Too far forward puts the root in the thin nose (`wing_root_fit`); too far aft breaks `wing_root_te_position` (≤ 0.75) or the tail-arm check. |
| `wing_vertical_pos` | Wing height inside the fuselage: −1 = low, 0 = mid, +1 = high. The root is always kept inside the body. | **High**: more roll stability, the fuselage hangs below (easy payload access, propeller clearance). **Low**: easy landing-gear mounting, more ground effect, needs more dihedral. **Mid**: lowest interference drag, but the spar passes through the payload space. It also changes the wing height relative to the tail, which affects how much wake reaches the stabiliser. |
| `wing_incidence_deg` | Wing root setting angle relative to the fuselage axis; + = nose up. | Set it to the wing's cruise angle of attack so the fuselage flies level, with minimum drag. A larger incidence makes the rotated root take more height (`wing_root_fit`) and changes the decalage with the stabiliser (see `h_incidence_deg`). |
| `tail_overhang_frac` | How far the tail root trailing edge reaches past the fuselage end, as a fraction of the tail root chord; negative = ahead of the end. | Positive = the tail moves aft: longer arm and smaller tail (0 → 0.3: stabiliser −5 %), but less of the root is attached (70 % at 0.3; `tail_root_on_fuselage` needs ≥ 55 %), giving a weaker joint. Negative keeps the whole root on the body. |
| `tail_vertical_pos` | Tail root height inside the tail cone: −1 = lowest, 0 = middle, +1 = highest that still fits. | Higher lifts the stabiliser further out of the wing wake, and reduces how far ventral, inverted-V and H-tail lower fins hang below the fuselage (`tail_below_fuselage`). Lower does the opposite. |

### Quick guide: what to change for a goal

| Goal | Parameters to change |
|---|---|
| Fix *"the tail does not fit behind the wing"* | Increase `fuselage.length_mm`, decrease `integration.wing_x_frac`, increase `integration.tail_overhang_frac`, or lower `tail.vh` / `tail.vv`. If you changed `wing.span_mm` a lot, scale the fuselage by the same factor. |
| Scale the whole aircraft | Multiply `wing.span_mm` and all fuselage lengths (`length_mm`, `max_width_mm`, `max_height_mm`, `canopy_height_mm`, `tail_end_*`) by the same factor. The tail follows automatically. |
| Longer endurance / better glide | Higher `wing.aspect_ratio`, `taper_ratio` around 0.45, a little washout (`twist_deg` −2°), a slender fuselage (higher fineness). |
| Gentler stall | More washout (more negative `twist_deg`), higher `taper_ratio`, a thicker airfoil. |
| More pitch stability | Higher `tail.vh`, or a longer arm (longer fuselage, wing forward). |
| More directional stability | Higher `tail.vv`, or a longer arm. |
| More roll stability | More `wing.dihedral_deg`, or a higher `integration.wing_vertical_pos`. |
| More payload volume | Larger `max_width_mm` / `max_height_mm`, boxier sections (`section_n_top`, `section_n_bottom`), a longer mid-body (smaller `nose_frac` + `tail_frac`). |
| More tail ground clearance | Higher `fuselage.tail_upsweep` and `integration.tail_vertical_pos`; a smaller `fin_below_frac` / `ventral_fin_frac`; avoid `inverted_v`. |
