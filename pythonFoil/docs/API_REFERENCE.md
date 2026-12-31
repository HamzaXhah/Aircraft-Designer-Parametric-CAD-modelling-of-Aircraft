# pythonFoil API reference

Version 1.0.0. Everything listed here is importable from `pythonfoil` (written `pf`
below) unless another module is named.

```python
import pythonfoil as pf
```

**Contents**

1. [Conventions](#1-conventions)
2. [Module functions](#2-module-functions)
3. [Airfoil](#3-airfoil)
4. [Properties](#4-properties)
5. [Families](#5-families)
6. [GeneratorSettings](#6-generatorsettings)
7. [ModifySettings and MODIFY_LIMITS](#7-modifysettings-and-modify_limits)
8. [Session](#8-session)
9. [Events, messages, history](#9-events-messages-history)
10. [pythonfoil.plotting](#10-pythonfoilplotting)
11. [pythonfoil.gui](#11-pythonfoilgui)
12. [pythonfoil.clipboard](#12-pythonfoilclipboard)
13. [pythonfoil.core (low level)](#13-pythonfoilcore-low-level)
14. [Errors](#14-errors)
15. [Command line](#15-command-line)

---

## 1. Conventions

| Topic | Rule |
|-------|------|
| Coordinates | chord units; Selig order: TE → upper surface → LE → lower surface → TE |
| Lengths, positions, t/c, f/c, gaps, translations | percent of chord (`25` = 25 %) |
| Angles | degrees; positive = trailing edge down |
| Element indices | 0-based (GUI "Element 1" = `0`); negative values count from the end |
| Numeric arguments | `int`, `float`, numpy numbers, or numeric strings (`"12.5"`, `"12,5"`); `bool` is rejected |
| Session action methods | return the `Session` (chainable); results are read from properties |
| Airfoil methods | never modify the object; transformations return a new `Airfoil` |
| Errors | subclasses of `pf.PythonFoilError` (a `ValueError`); state is unchanged after an error |

Typing aliases used below: `Number = int | float | str`; `IndexSpec = int | Iterable[int] | None`.

---

## 2. Module functions

### `pf.naca(code, num_points=201, closed_te=False) -> Airfoil`
Shortcut for [`Airfoil.naca`](#airfoilnacacode-num_points201-closed_tefalse-familynone---airfoil).
```python
af = pf.naca("2412")
```

### `pf.parse_airfoils(text, name="Airfoil") -> list[Airfoil]`
Parse coordinate text into one `Airfoil` per element.

| Parameter | Type | Description |
|-----------|------|-------------|
| `text` | `str` | Selig (optional name line + `x y` pairs), Lednicer (point counts in the first pair) or JavaFoil multi-element text (elements separated by `999.9 999.9`). Separators: spaces, tabs, `,` or `;`. Lines starting with `#` are ignored. |
| `name` | `str` | Name used if the text has no name line. Further elements are named `"name (2)"`, … |

Returns a list of airfoils in Selig order. Raises `AirfoilIOError` (no coordinates, unreadable line, fewer than 3 points) or `ValidationError` (`text` not a string).
```python
els = pf.parse_airfoils("Wedge\n1 0\n0 0\n1 0.1")
```

### `pf.read_airfoils(path) -> list[Airfoil]`
Read all elements of a `.txt`, `.dat`, `.cor`, `.csv` or `.xml` file (JavaFoil XML and
the CSV written by pythonFoil are recognised). `path` is a `str` or `os.PathLike`.
Raises `AirfoilIOError` for unsupported or malformed files and `OSError` if the file cannot be opened.

### `pf.save_airfoils(path, airfoils, decimals=8, chord=100.0, fmt=None) -> str`
Write one or more elements to a file and return the path.

| Parameter | Type | Description |
|-----------|------|-------------|
| `path` | `str \| PathLike` | target file |
| `airfoils` | `Sequence[Airfoil]` | elements (at least one) |
| `decimals` | `int` 1..15 | decimal digits for text formats (`.dat` uses at most 10) |
| `chord` | `float` 0.001..1e6 | chord length in mm for `.dxf` and `.igs` |
| `fmt` | `str \| None` | force a format (`"txt"`, `"dat"`, `"csv"`, `"xml"`, `"dxf"`, `"igs"`, `"iges"`) |

| Format | Content |
|--------|---------|
| `.txt` | JavaFoil text: name line, then `x<TAB>y`; elements separated by `999.9 999.9` |
| `.dat` | Selig: name line + points of the **first** element |
| `.csv` | `element,x,y` rows |
| `.xml` | JavaFoil XML incl. thickness/camber properties |
| `.dxf` | AutoCAD R12, one closed POLYLINE per element, layer `AIRFOIL_n` |
| `.igs` / `.iges` | IGES 5.3, one cubic B-spline (entity 126) per element + a line closing an open TE; units mm |

Raises `AirfoilIOError` or `ValidationError`.

### `pf.format_airfoils(airfoils, decimals=8, with_name=True) -> str`
The text written by Copy (Text): optional name line, then tab-separated pairs.

### `pf.max_deviation(a, b) -> float`
Largest distance from the points of `a` to the polyline of `b`, in chord units.

### Constants
* `pf.OPEN_FORMATS` – `(".txt", ".dat", ".cor", ".csv", ".xml")`
* `pf.SAVE_FORMATS` – `(".txt", ".dat", ".csv", ".xml", ".dxf", ".igs", ".iges")`
* `pf.COMMON_NACA_4DIGIT`, `pf.COMMON_NACA_5DIGIT` – tuples of common designations
* `pf.__version__`

---

## 3. Airfoil

`class pf.Airfoil(x, y=None, name="Airfoil")`

An immutable airfoil contour (one element). Coordinate arrays are read-only numpy
arrays. Airfoils compare equal when their name and coordinates are identical.

| Parameter | Type | Description |
|-----------|------|-------------|
| `x` | sequence of float, or (N, 2) array | x coordinates, or points when `y` is omitted |
| `y` | sequence of float | y coordinates (same length) |
| `name` | `str` | display name |

Raises `ValidationError` for unequal lengths, fewer than 3 points or non-finite values.
The points are used in the given order; use `from_points` / `from_coordinates` to
normalise the order.

### Constructors

#### `Airfoil.naca(code, num_points=201, closed_te=False, family=None) -> Airfoil`
Generate a NACA section from its designation.

| Parameter | Type | Description |
|-----------|------|-------------|
| `code` | `str` | `"2412"`, `"0012-74"`, `"23012"`, `"23112"`, `"16-412"`; an optional `NACA` prefix is ignored |
| `num_points` | `int` 11..2001 | total number of points (made odd: one LE point) |
| `closed_te` | `bool` | close the trailing edge (GUI check box) |
| `family` | `Family \| str \| None` | force a family instead of detecting it |

Returns an airfoil named `"NACA <code>"`. Raises `AirfoilError` (unknown or invalid code) or `ValidationError`.
```python
pf.Airfoil.naca("0012-74", num_points=121, closed_te=True)
```

#### `Airfoil.generate(family="naca4", **params) -> Airfoil`
Generate from generator parameters, i.e. the Geometry card form. Parameters not given
take the values of the family's example section (NACA 2412, 0012-74, 23012, 23112 or
16-412). `params` are any [`GeneratorSettings`](#6-generatorsettings) fields:
`num_points`, `thickness`, `thickness_loc`, `camber`, `design_cl`, `camber_loc`,
`le_radius`, `le_index`, `closed_te`.
```python
pf.Airfoil.generate("naca5", design_cl=0.45, camber_loc=12, thickness=14).name   # 'NACA 32014'
```

#### `Airfoil.from_params(params, name=None) -> Airfoil`
Generate from a low-level `pythonfoil.core.generator.AirfoilParams`.

#### `Airfoil.from_points(points, name="Airfoil") -> Airfoil`
From an (N, 2) sequence; the order is normalised to Selig.

#### `Airfoil.from_coordinates(x, y, name="Airfoil", normalize_order=True) -> Airfoil`
From separate x and y sequences, optionally normalised to Selig order.

#### `Airfoil.from_text(text, name=None, element=0) -> Airfoil`
Parse text (see `parse_airfoils`) and return one element.

#### `Airfoil.from_file(path, element=0) -> Airfoil`
Read one element from a file (see `read_airfoils`).

#### `Airfoil.from_dict(d) -> Airfoil`
Inverse of `to_dict()`; `d` needs `"x"` and `"y"` lists and may have `"name"`.

### Basic attributes

| Member | Type | Description |
|--------|------|-------------|
| `name` | `str` | display name |
| `x`, `y` | read-only `ndarray` | coordinates |
| `points` | `ndarray (N, 2)` | new writable array of the points |
| `num_points` / `len(af)` | `int` | number of points |
| `iter(af)` | `(x, y)` tuples | iterate over the points |
| `copy()` | `Airfoil` | equal, independent airfoil |
| `renamed(name)` | `Airfoil` | same contour, new (non-empty) name |

### Analysis

| Member | Returns | Description |
|--------|---------|-------------|
| `properties()` | `Properties` | thickness / camber read-out (cached) |
| `thickness`, `thickness_loc` | `float` | max. t/c [%] and its location x/c [%] |
| `camber`, `camber_loc` | `float` | max. f/c [%] (signed) and its location [%] |
| `chord` | `float` | distance LE → TE midpoint (chord units) |
| `le_index` | `int` | index of the leading-edge point |
| `leading_edge` | `(float, float)` | LE point |
| `trailing_edge` | `(float, float)` | TE midpoint |
| `te_gap` | `float` | trailing-edge gap (first y − last y) in % chord |
| `bounds` | `(xmin, xmax, ymin, ymax)` | extent |
| `upper_surface()` / `lower_surface()` | `(x, y)` arrays | surfaces, LE → TE |
| `camber_line(n=200)` | `(x, y)` arrays | camber line as drawn in the Modify view |
| `thickness_distribution()` | `(x, y_camber, t)` arrays | as listed by the Modify card's Copy (Text) |
| `curvature()` | `ndarray` | curvature 1/r at every point |
| `max_deviation(other)` | `float` | largest distance to `other` (chord units) |

```python
af = pf.naca("4415")
p = af.properties()
print(p.thickness, p.thickness_loc, af.te_gap)
xc, yc, t = af.thickness_distribution()
```

### Transformations (each returns a new `Airfoil`)

| Method | Arguments (range) | Description |
|--------|-------------------|-------------|
| `repaneled(num_points)` | `int`, abs. value 11..5001 | cosine-spaced re-panelling; negative = linear interpolation |
| `with_thickness(thickness)` | 0.01..100 [%] | scale the thickness, keep the camber line |
| `with_camber(camber)` | −50..50 [%] | scale the camber line, keep the thickness; `GeometryError` if symmetrical |
| `scaled(percent)` | 0.01..10000 [%] | scale about the origin |
| `with_flap(chord, deflection)` | 0.01..99.99 [%], −90..90 [°] | plain flap, hinge at mid-thickness |
| `with_te_gap(gap)` | 0..20 [%] | open/close the trailing edge (blended linearly from the LE) |
| `rotated(angle, pivot=(25, 0))` | −360..360 [°], pivot in % | rotate about the pivot |
| `translated(dx=0, dy=0)` | −1e4..1e4 [%] | move |
| `flipped(pivot_y=0)` | [%] | mirror about y = pivot_y |
| `smoothed(factor)` | −1..1 | >0 smoothing spline (0.1 mild), <0 3-point filter, 0 no change |

Raise `ValidationError` for out-of-range arguments and `GeometryError` if the
operation cannot be applied.
```python
slat = pf.naca("0012").scaled(15).rotated(-20, pivot=(0, 0)).translated(-12, -2)
```

### Output

| Method | Returns | Description |
|--------|---------|-------------|
| `to_array()` | `ndarray (N, 2)` | writable points |
| `to_dict()` | `dict` | `{"name", "x", "y"}` (JSON-friendly) |
| `to_text(decimals=8, with_name=True)` | `str` | Copy (Text) format |
| `save(path, decimals=8, chord=100.0, fmt=None)` | `str` | write a file (see `save_airfoils`) |
| `plot(ax=None, **kwargs)` | matplotlib `Axes` | see `plotting.plot` |

---

## 4. Properties

`pf.Properties` (dataclass) – the value returned by `Airfoil.properties()` and `Session.properties()`.

| Field | Type | Unit |
|-------|------|------|
| `thickness` | `float` | % chord |
| `thickness_loc` | `float` | % chord |
| `camber` | `float` | % chord (signed: largest absolute value) |
| `camber_loc` | `float` | % chord |
| `chord` | `float` | chord units |
| `x_le`, `y_le` | `float` | leading-edge point of the chord line |

Measured in the chord frame, so the values do not change when the airfoil is moved,
rotated or scaled. `dataclasses.asdict(p)` gives a dictionary.

---

## 5. Families

### `class pf.Family(str, Enum)`

| Member | Value | Example | Editable generator fields |
|--------|-------|---------|---------------------------|
| `NACA4` | `"naca4"` | 2412 | num_points, thickness, camber, camber_loc, closed_te |
| `NACA4_MODIFIED` | `"naca4mod"` | 0012-74 | + thickness_loc, le_radius |
| `NACA5` | `"naca5"` | 23012 | num_points, thickness, design_cl, camber_loc, closed_te |
| `NACA5_REFLEXED` | `"naca5r"` | 23112 | same as NACA5 |
| `NACA16` | `"naca16"` | 16-412 | num_points, thickness, design_cl, closed_te |

Properties: `key`, `label` (GUI text), `example`, `description`, `parameters`.
Members compare equal to their string value (`pf.Family.NACA4 == "naca4"`).

### `pf.resolve_family(value) -> Family`
Accepts a member, key, GUI label or alias (`"4"`, `"4-digit"`, `"4mod"`, `"5"`,
`"5r"`, `"reflexed"`, `"16"`, `"16-series"`, …; case, spaces and dashes are ignored).
Raises `ValidationError` for unknown names.

### `pf.detect_family(code) -> Family | None`
Family implied by the form of a code: `"2412"` → NACA4, `"0012-74"` → NACA4_MODIFIED,
`"23012"` → NACA5, `"23112"` → NACA5_REFLEXED, `"16-412"` → NACA16.

### `pf.list_families() -> list[FamilyInfo]`
`FamilyInfo(key, label, example, description, parameters)` for each family, in GUI order.

---

## 6. GeneratorSettings

`class pf.GeneratorSettings(family="naca4", **params)`

The Geometry card's "Create an Airfoil" form. A session owns one as `s.generator`;
changes made to it appear in an attached GUI immediately.

| Field | Type | Range | GUI field |
|-------|------|-------|-----------|
| `family` | `Family` | – | Family |
| `code` | `str` | – | Airfoil Code |
| `num_points` | `int` | 11..2001 | Number of Points |
| `thickness` | `float` | 0.5..50 | Thickness t/c [%] |
| `thickness_loc` | `float` | 10..90 | Thickness Location x/c [%] (modified 4-digit) |
| `camber` | `float` | 0..9.5 | Camber f/c [%] (4-digit families) |
| `design_cl` | `float` | −1.5..1.5 | Design Lift Coefficient (5-digit, 16-series) |
| `camber_loc` | `float` | 5..95 (2.5..40 for 5-digit) | Camber Location x/c [%] |
| `le_radius` | `float` | 0..75 | Leading Edge Radius r/c [%] (modified 4-digit) |
| `closed_te` | `bool` | – | closed trailing edge check box |

Read or assign fields as attributes (`g.thickness = 15`). Assignments are validated and
raise `ValidationError`; unknown attribute names raise `AttributeError`.

Rules copied from the GUI:
* Changing `family` loads that family's example section into the form.
* Setting `code` makes the next `generate()` / `create_airfoil()` use the code;
  setting any other parameter makes it use the parameters.
* The 4-digit and 5-digit families fix `thickness_loc` at 30 %; the 16-series fixes
  both locations at 50 %.

| Member | Returns | Description |
|--------|---------|-------------|
| `update(**params)` | `self` | validate all values first, then set them together; `family` is applied first |
| `set_family(family, load_example=True)` | `self` | select a family (optionally keep the values) |
| `apply_code(code=None)` | `bool` | set all parameters from a code, switching family if needed; returns True if the family changed; raises `AirfoilError` |
| `le_index` (property, assignable) | `float` | LE radius index I (0..9); r/c = 1.1019 (t/c)² (I/6)² |
| `name` | `str` | name the airfoil will get |
| `uses_code` | `bool` | True if the code was edited last |
| `editable_fields` | `tuple` | fields enabled for the current family |
| `to_params()` | `AirfoilParams` | low-level parameter object |
| `validate()` | `None` | raises `AirfoilError` if the set cannot be generated |
| `generate()` | `Airfoil` | generate the section |
| `copy()` | `GeneratorSettings` | independent copy |
| `to_dict()` / `from_dict(d)` | `dict` / `GeneratorSettings` | serialisation |

```python
g = pf.GeneratorSettings(family="naca4mod")    # 0012-74
g.update(thickness=15, camber=2, camber_loc=40, le_index=4)
g.name                                          # 'NACA 2415-44'
af = g.generate()
```

---

## 7. ModifySettings and MODIFY_LIMITS

`class pf.ModifySettings(**values)` – the Modify card's input fields (`s.modify_settings`).
Session methods use these values when called without an argument, and store the
argument when one is given. The GUI shows the stored values.

| Field | Type | Range | Default |
|-------|------|-------|---------|
| `name` | `str` | – | `"NACA 2412"` |
| `num_points` | `int` | −5001..5001 (abs. value ≥ 11) | 201 |
| `thickness` | `float` | 0.01..100 | 12 |
| `camber` | `float` | −50..50 | 2 |
| `scale` | `float` | 0.01..10000 | 100 |
| `flap_chord` | `float` | 0.01..99.99 | 25 |
| `flap_deflection` | `float` | −90..90 | 10 |
| `te_gap` | `float` | 0..20 | 0.5 |
| `pivot_x`, `pivot_y` | `float` | −1e4..1e4 | 25, 0 |
| `rotate` | `float` | −360..360 | 0 |
| `translate_x`, `translate_y` | `float` | −1e4..1e4 | 0, 0 |
| `smooth` | `float` | −1..1 | 0.1 |

Members: `update(**values)`, `pivot` (assignable `(x, y)`), `copy()`, `to_dict()`, `from_dict(d)`.

Selecting an element writes its name, point count, thickness and camber into `name`,
`num_points`, `thickness` and `camber`, as the GUI does.

`pf.MODIFY_LIMITS` – `dict` mapping each numeric field to `(label, low, high)`; the
label is used in error messages.

---

## 8. Session

`class pf.Session(airfoil=None, *, create_default=True)`

A complete pythonFoil workspace: the state of one GUI window.

| Parameter | Type | Description |
|-----------|------|-------------|
| `airfoil` | `str \| PathLike \| Airfoil \| list[Airfoil] \| None` | an existing file path is opened; another string is treated as a NACA code; airfoils are loaded as elements |
| `create_default` | `bool` | with no `airfoil`: create NACA 2412 (as the GUI does) or start empty |

Constants: `MAX_UNDO = 100`, `MAX_HISTORY = 50`, `MAX_LOG = 500`.

All action methods are listed below. Unless stated otherwise they return the session,
record an undo step and a history entry, set `message`, and notify subscribers. On
error they raise the exception, store its text in `message` (level `"error"`) and
change nothing.

### 8.1 State (read-only unless marked)

| Member | Type | Description |
|--------|------|-------------|
| `elements` | `tuple[Airfoil, ...]` | all elements |
| `airfoil` | `Airfoil \| None` | element 1 |
| `len(s)`, `s[i]`, `iter(s)` | – | element access |
| `selection` (assignable) | `list[int]` | selected indices |
| `selected_elements` | `tuple[Airfoil, ...]` | selected elements |
| `generator` | `GeneratorSettings` | Geometry card form (live) |
| `modify_settings` | `ModifySettings` | Modify card fields (live) |
| `pivot` (assignable) | `(float, float)` | pivot in % chord |
| `decimals` (assignable) | `int` | decimal digits 1..15 |
| `coordinates_text` (assignable) | `str` | Coordinates field |
| `message` | `Message` | last status message |
| `log` | `list[Message]` | all messages (last 500) |
| `can_undo` / `undo_depth` | `bool` / `int` | undo stack |
| `history` | `list[HistoryEntry]` | session history (last 50) |
| `comparison` | `Airfoil \| None` | comparison overlay |
| `comparison_deviation` | `float \| None` | largest distance element 1 ↔ comparison, % chord |

#### `properties(index=None) -> Properties`
Read-out of an element (default: the first selected one). Raises `StateError` for an
empty session and `SelectionError` for a bad index.

#### `coordinates(index=None) -> (ndarray, ndarray)`
Writable copies of x and y of an element (default: the first selected one).

### 8.2 Elements and selection

#### `set_elements(airfoils, selection=None)`
Replace all elements with an `Airfoil` or a non-empty list. Raises `ValidationError` or `SelectionError`.

#### `add_element(airfoil, select=True)`
Append an element and select it, e.g. to build a multi-element airfoil.
```python
s = pf.Session("23012")
s.add_element(pf.naca("0012").scaled(25).rotated(20, (0, 0)).translated(100, -3).renamed("Flap"))
```

#### `replace_element(index, airfoil)`
Replace one element.

#### `select(elements)` / `select_all()`
Select by index or list of indices (no undo step). Raises `SelectionError` for indices
that do not exist and `ValidationError` for non-integers. An empty list deselects all.

### 8.3 Geometry card

#### `create_airfoil(code=None, **params)`
The "Create Airfoil" button. `params` (any `GeneratorSettings` field) are set first.
If `code` is given it is applied as by `apply_code`. Otherwise the form decides: the
code if it was edited last, else the parameters. The new airfoil replaces all elements.
Raises `AirfoilError` or `ValidationError`.
```python
s.create_airfoil("4415")
s.create_airfoil("0012-74", num_points=121, closed_te=True)
s.create_airfoil(family="naca16", design_cl=0.5, thickness=9)
```

#### `apply_code(code=None)`
Enter in the code field: parse the code (default `generator.code`), switch family if
needed, then create. The status message notes a family switch, and warns when a code
starting with 6 is read as a 5-digit section (NACA 6-series is not supported).

#### `set_family(family, create=True)`
Select a family; its example section is loaded and, with `create`, generated.

#### `set_name(name)`
Rename element 1 (Name field). Raises `ValidationError` for an empty name.

#### `set_coordinates_text(text)` / `clear_coordinates()`
Edit or clear the Coordinates field. Not applied until `update_view`; no undo step.

#### `set_decimals(value)` (or `s.decimals = value`)
Decimal digits for the coordinate field, Copy (Text) and text files (1..15).

#### `update_view(text=None, name=None)`
Apply the Coordinates field, or `text` if given. `name` is used when the text has no
name line (default: current name of element 1). Raises `AirfoilIOError`
(`"Coordinates not applied: …"`).

### 8.4 Bottom button row (files, clipboard, print, compare)

#### `copy_text(to_clipboard=True) -> str`
Copy (Text): returns the coordinate text of all elements and puts it on the clipboard
unless `to_clipboard=False`. Raises `StateError` (empty session) or `ClipboardError`.

#### `paste_text(text=None)`
Paste (Text): load coordinates from `text`, or from the clipboard if omitted.
Raises `AirfoilIOError` or `ClipboardError`.

#### `open_file(path)`
Open `.txt/.dat/.cor/.csv/.xml`. Raises `AirfoilIOError` (`"Could not open name: …"`).

#### `save_file(path, chord=100.0, decimals=None, fmt=None)`
Save all elements. The format follows the extension (see `save_airfoils`); without an
extension `.txt` (or `fmt`) is appended. `chord` is the CAD chord in mm; `decimals`
defaults to `s.decimals`. No undo step. Raises `AirfoilIOError`.

#### `print_airfoil(pdf_path=None, printer_name=None)`
Print the plot and coordinate listing to the default printer, the named printer, or a
PDF file. Needs PyQt5 (`GuiUnavailableError` otherwise); raises `StateError` for an
unknown printer.

#### `compare(source)` / `clear_compare()`
Overlay a file (its first element) or an `Airfoil` drawn dashed; `None` or `""` removes
it. The deviation is in `comparison_deviation`. No undo step.

### 8.5 Modify card

Each method acts on the selected elements. `elements=` (an index or a list) selects
those elements first, as clicking in the element list does. A value left as `None`
uses the matching `modify_settings` field; a given value is stored there. With no
selection, `SelectionError` is raised.

| Method | Arguments | GUI |
|--------|-----------|-----|
| `rename(name=None, elements=None)` | non-empty `str`; with several elements selected each gets `"name (n)"` | Name |
| `repanel(num_points=None, elements=None)` | `int`, abs. value 11..5001; negative = linear | Number of Points |
| `set_thickness(thickness=None, elements=None)` | 0.01..100 % | Thickness t/c |
| `set_camber(camber=None, elements=None)` | −50..50 % | Camber f/c |
| `scale(percent=None, elements=None)` | 0.01..10000 % | Scale by |
| `flap(chord=None, deflection=None, elements=None)` | 0.01..99.99 %, −90..90 ° | Flap Chord + Deflection |
| `set_te_gap(gap=None, elements=None)` | 0..20 % | Trailing Edge Gap |
| `set_pivot(x=None, y=None)` | −1e4..1e4 % (no undo step) | Pivot x / y |
| `rotate(angle=None, pivot=None, elements=None)` | −360..360 °; `pivot=(x, y)` is stored | Rotate |
| `translate_x(dx=None, elements=None)` | −1e4..1e4 % | Translation x |
| `translate_y(dy=None, elements=None)` | −1e4..1e4 % | Translation y |
| `translate(dx=0, dy=0, elements=None)` | both in one undo step | – |
| `flip_y(pivot_y=None, elements=None)` | mirror about y = pivot y | Flip y |
| `smooth(factor=None, elements=None)` | −1..1 | Smooth y |
| `duplicate(elements=None)` | copies named `"… copy"` are appended and selected | Duplicate |
| `delete(elements=None)` | at least one element must remain (`StateError`) | Delete |

Status messages have the GUI's form, e.g. `"Flap 25.0% / 10.0° applied to element(s) 1, 2."`.
```python
s = pf.Session("2412")
s.duplicate().scale(30).translate(95, -3).rotate(20, pivot=(95, -3))   # element 2 = flap
s.select_all().set_te_gap(0.25)
s.set_thickness(10, elements=0)
```

### 8.6 Undo and history

#### `undo()`
Undo the last element change (up to 100 steps). Raises `StateError` (`"Nothing to undo."`).

#### `load_history(index)`
Load a history entry (negative indices count from the end). This can itself be undone.
Raises `ValidationError` for a bad index.

### 8.7 Reports and output

#### `modify_report() -> str`
The Modify card's Copy (Text) content. For each element: x, y and curvature 1/r, then
the camber line and thickness distribution, then a `t/c = … f/c = …` summary line.

#### `copy_report(to_clipboard=True) -> str`
`modify_report()` plus the clipboard copy and status message.

#### `plot(ax=None, mode="geometry", **kwargs) -> Axes`
Draw as the GUI does (see `plotting.plot`). `mode="modify"` adds the selection (red,
with camber line), the pivot and the t/c, f/c read-out.

#### `save_image(path, mode="geometry", **kwargs)`
Save the plot as `.png`, `.svg`, `.pdf`, … (see `plotting.save_image`).

### 8.8 Events and serialisation

#### `subscribe(callback) -> unsubscribe`
Call `callback(event: SessionEvent)` after each change; returns a function that
removes the subscription. Exceptions in callbacks are logged (logger `"pythonfoil"`),
not raised.

#### `to_dict() -> dict` / `Session.from_dict(d) -> Session`
Snapshot of elements, selection, decimals, generator form, modify fields and the
comparison. Undo and history are not included.

#### `save_state(path)` / `Session.load_state(path) -> Session`
The same snapshot as a JSON file. `load_state` raises `AirfoilIOError` if the file cannot be read.

---

## 9. Events, messages, history

### `pf.SessionEvent` (frozen dataclass)
| Field | Type | Description |
|-------|------|-------------|
| `name` | `str` | one of `pf.EVENTS` |
| `refit` | `bool` | the view should re-fit the plot |
| `reset_zoom` | `bool` | the view should reset the zoom (after compare) |
| `data` | `dict` | reserved |

`pf.EVENTS = ("elements", "selection", "generator", "modify_settings",
"coordinates_text", "decimals", "compare", "history", "message")`

### `pf.Message` (frozen dataclass)
`text: str`, `level: "info" | "error"`, `is_error: bool`. `str(msg)` gives the status
line text (errors prefixed with `"Error: "`).

### `pf.HistoryEntry` (frozen dataclass)
`index: int`, `name: str` (element 1 name, `"(+n)"` for extra elements),
`elements: tuple[Airfoil, ...]`.

---

## 10. pythonfoil.plotting

Requires matplotlib (`GuiUnavailableError` otherwise). No Qt needed.

| Function | Returns | Description |
|----------|---------|-------------|
| `plot(source, ax=None, mode="geometry", title=None, selected=None, pivot=None, compare=None, xlim=None, ylim=None, equal_aspect=True, show=False)` | `Axes` | plot a `Session`, an `Airfoil` or a list of airfoils; `pivot` in chord units |
| `figure(source, width=10, height=4, dpi=100, **kwargs)` | `Figure` | standalone figure (no pyplot; safe on servers) |
| `save_image(source, path, width=10, height=4, dpi=150, facecolor="white", **kwargs)` | `str` | save a picture |
| `render_png(source, width_px=1600, height_px=700, **kwargs)` | `bytes` | PNG bytes |
| `draw(ax, elements, title="", selected=(), mode="geometry", pivot=None, compare=None)` | `Axes` | the drawing routine shared with the GUI |
| `session_title(elements)` | `str` | GUI plot title |

```python
import matplotlib.pyplot as plt
fig, (a, b) = plt.subplots(2, 1)
pf.naca("2412").plot(ax=a)
pf.plotting.plot(pf.Session("23012").flap(25, 10), ax=b, mode="modify")
```

---

## 11. pythonfoil.gui

Requires PyQt5 and matplotlib (`GuiUnavailableError` otherwise).

### `class GuiApp(session=None, show=True)`
Opens a pythonFoil window bound to `session` (default: a new one).

| Member | Returns | Description |
|--------|---------|-------------|
| `session` | `Session` | the session behind the window |
| `window` | `MainWindow` | the Qt main window |
| `qapp` | `QApplication` | the Qt application |
| `show()` / `hide()` / `close()` | `self` / `self` / `None` | window visibility |
| `is_visible` | `bool` | |
| `resize(width, height)` | `self` | pixels |
| `current_tab` | `str` | `"geometry"` or `"modify"` |
| `show_tab(tab)` | `self` | switch card; the plot follows (Modify shows selection and pivot) |
| `zoom(factor, anchor=None)` | `self` | zoom like the mouse wheel; `anchor` = (x, y) in chord units |
| `zoom_in()` / `zoom_out()` | `self` | one wheel step (×1.15) |
| `reset_zoom()` | `self` | fit (double-click) |
| `set_view(center, width)` | `self` | show `width` chord units around `center` |
| `zoom_level` | `float` | 1.0 = fitted |
| `view_limits` | `((x0, x1), (y0, y1))` | visible range |
| `process_events()` | `self` | repaint / handle input once |
| `pause(seconds)` | `self` | keep the window responsive for a while |
| `run(script=None)` | `int` | event loop until the window closes; `script(session)` (or `script(app)`) runs first |
| `screenshot(path, settle=0.3)` | `str` | picture of the whole window |
| `save_plot(path, dpi=150)` | `str` | the plot as shown (current zoom) |
| `print_dialog()` | `bool` | the Print... dialog |

### `launch(session=None, block=True)`
Open the GUI on `session`. With `block=True`, returns the exit code when the window
closes; otherwise returns the `GuiApp`.

### `main(argv=None)`
Entry point of `pythonfoil-gui [airfoil] [--screenshot FILE]`.

### `ensure_qapp()`
Return the running `QApplication`, creating one if needed. On Linux without a display
it uses the offscreen platform.

### `pythonfoil.gui.main_window.MainWindow(session=None)`
The Qt window itself (embeddable in other PyQt5 applications). Its `session`
attribute is the bound session.

---

## 12. pythonfoil.clipboard

`set_text(text)` and `get_text() -> str` use the running Qt application's clipboard,
or tkinter if there is none. They raise `ClipboardError` if neither is available.

---

## 13. pythonfoil.core (low level)

The numerical engine on plain numpy arrays. These are the same functions the GUI has
always used, so their results are bit-identical to earlier versions.

* `core.generator` – `AirfoilParams`, `generate(params) -> (X, Y)`, `parse_code(code, family, base=None)`,
  `detect_family(code)`, `airfoil_name(params)`, `validate(params)`,
  `le_radius_from_index(t, I)`, `le_index_from_radius(t, r)`, thickness and camber-line
  functions (`thickness_naca4`, `thickness_naca4_modified`, `camber_naca4`,
  `camber_naca5`, `camber_a1`, `naca5_constants`), limits `T_MIN, T_MAX, F_MAX, CL_MIN, CL_MAX, N_MIN, N_MAX`.
* `core.ops` – `properties(x, y)`, `set_thickness`, `set_camber`, `scale`, `rotate`,
  `translate`, `flip_y`, `flap`, `set_te_gap`, `smooth`, `repanel`, `curvature`,
  `camber_line`, `split`, `le_index`.
* `core.fileio` – `parse_text`, `read_file`, `read_xml`, `read_csv`, `format_text`,
  `save_file(path, elements, decimals, chord, fmt=None)`, `write_txt/dat/csv/xml/dxf/iges`,
  `to_selig`, `read_iges_bsplines`, `Element`.
* `core.data` – family label lists and common codes.

The old module names in `app/` (`airfoil_generator`, `airfoil_ops`, `airfoil_io`,
`airfoil_data`, `main_window`) are aliases of these modules.

---

## 14. Errors

```
PythonFoilError (ValueError)
├── ValidationError      argument type / range
├── AirfoilError         NACA code or generator parameters
├── GeometryError        operation not applicable to the geometry
├── AirfoilIOError       file / text input or output
├── SelectionError       no or invalid element selection
├── StateError           nothing to undo, last element, empty session, printer
├── ClipboardError       clipboard unavailable
└── GuiUnavailableError  PyQt5 / matplotlib missing (also an ImportError)
```

Error texts are the GUI's status messages, e.g. `"Thickness: must be between 0.01 and 100."`.

---

## 15. Command line

`pythonfoil` (or `python -m pythonfoil`):

| Command | Description |
|---------|-------------|
| `families` | list families |
| `create CODE [-n N] [--closed-te] [-o FILE] [--chord MM] [--decimals D]` | generate; prints the text if `-o` is omitted |
| `info SOURCE [--json]` | properties of each element |
| `convert IN OUT [--chord MM] [--decimals D] [--points N]` | convert, optionally re-panelling |
| `modify SOURCE OP... -o OUT` | apply operations to all elements, in order |
| `plot SOURCE -o IMAGE [--mode geometry\|modify] [--dpi N]` | save a picture |
| `gui [SOURCE] [--screenshot FILE]` | open the GUI |

`SOURCE` is an existing file or a NACA code. Operations for `modify`: `name=TEXT`,
`points=N`, `thickness=T`, `camber=F`, `scale=PCT`, `flap=CHORD,DEG`, `te_gap=G`,
`pivot=X,Y`, `rotate=DEG`, `translate=DX,DY`, `flip`, `smooth=F`, `duplicate`,
`select=I[,J…]`, `select_all`. The exit code is 1 on error, with the message on stderr.
