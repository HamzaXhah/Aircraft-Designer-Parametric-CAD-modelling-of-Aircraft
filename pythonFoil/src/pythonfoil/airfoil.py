"""The :class:`Airfoil` value object: one closed airfoil contour (one "element").

An :class:`Airfoil` is immutable. Every modification returns a *new* airfoil, so
objects can be shared, stored and compared safely::

    >>> import pythonfoil as pf
    >>> base = pf.Airfoil.naca("2412")
    >>> thick = base.with_thickness(15)
    >>> flapped = thick.with_flap(25, 10).renamed("2412 flapped")
    >>> round(base.thickness, 2), round(thick.thickness, 2), flapped.name
    (12.0, 15.0, '2412 flapped')

Conventions (identical to the GUI / JavaFoil):

* coordinates are in chord units, Selig ordered: trailing edge -> upper surface ->
  leading edge -> lower surface -> trailing edge;
* lengths, positions, thicknesses and cambers passed to methods are in **percent of chord**;
* angles are in **degrees**, positive turns the trailing edge **down**.
"""
from typing import List, Optional, Sequence, Tuple

import numpy as np

from . import _validate as V
from .core import fileio as _io
from .core import generator as _ag
from .core import ops as _ops
from .errors import AirfoilError, GeometryError, PythonFoilError, ValidationError

#: Thickness / camber read-out of a contour (all values in % of chord except
#: ``chord``, ``x_le`` and ``y_le``, which are in coordinate units).
Properties = _ops.Properties

#: Allowed ranges of the Modify operations: name -> (label, low, high).
#: These are the limits enforced by the GUI's Modify card.
MODIFY_LIMITS = {
    "num_points": ("Number of points", -5001, 5001),
    "thickness": ("Thickness", 0.01, 100),
    "camber": ("Camber", -50, 50),
    "scale": ("Scale", 0.01, 10000),
    "flap_chord": ("Flap chord", 0.01, 99.99),
    "flap_deflection": ("Flap deflection", -90, 90),
    "te_gap": ("Trailing edge gap", 0, 20),
    "pivot_x": ("Pivot x", -1e4, 1e4),
    "pivot_y": ("Pivot y", -1e4, 1e4),
    "rotate": ("Rotate", -360, 360),
    "translate_x": ("Translation x", -1e4, 1e4),
    "translate_y": ("Translation y", -1e4, 1e4),
    "smooth": ("Smoothing factor", -1, 1),
}


def check(key, value):
    """Validate a Modify value against :data:`MODIFY_LIMITS` (accepts numeric strings)."""
    label, lo, hi = MODIFY_LIMITS[key]
    return V.number(value, label, lo, hi, integer=(key == "num_points"))


def _as_arrays(x, y):
    if y is None:
        pts = np.asarray(x, dtype=float)
        if pts.ndim != 2 or pts.shape[1] != 2:
            raise ValidationError("Points must be an (N, 2) array of x, y pairs.")
        x, y = pts[:, 0], pts[:, 1]
    try:
        x = np.array(x, dtype=float).ravel() if np.ndim(x) else None
        y = np.array(y, dtype=float).ravel() if np.ndim(y) else None
    except (TypeError, ValueError):
        raise ValidationError("Coordinates must be numbers.") from None
    if x is None or y is None or x.shape != y.shape:
        raise ValidationError("x and y must be 1-D sequences of equal length.")
    if len(x) < 3:
        raise ValidationError("An airfoil needs at least 3 points.")
    if not (np.isfinite(x).all() and np.isfinite(y).all()):
        raise ValidationError("Coordinates contain invalid numbers (NaN or infinity).")
    x.setflags(write=False)
    y.setflags(write=False)
    return x, y


class Airfoil:
    """One airfoil contour (an *element* of a possibly multi-element airfoil).

    Args:
        x: x coordinates (sequence of floats), or an (N, 2) array of points when `y` is omitted.
        y: y coordinates (same length as `x`).
        name: display name (the GUI's "Name" field).

    Raises:
        ValidationError: unequal lengths, fewer than 3 points or non-finite values.

    The coordinate arrays are read-only numpy arrays; use :meth:`to_array` or
    ``np.array(af.x)`` for a writable copy.
    """

    __slots__ = ("_name", "_x", "_y", "_props")

    def __init__(self, x, y=None, name: str = "Airfoil"):
        self._x, self._y = _as_arrays(x, y)
        if not isinstance(name, str):
            raise ValidationError("Name must be a string.")
        self._name = name
        self._props = None

    # ------------------------------------------------------------------ basics
    @property
    def name(self) -> str:
        """Display name."""
        return self._name

    @property
    def x(self) -> np.ndarray:
        """x coordinates (read-only array)."""
        return self._x

    @property
    def y(self) -> np.ndarray:
        """y coordinates (read-only array)."""
        return self._y

    @property
    def points(self) -> np.ndarray:
        """(N, 2) array of the contour points (a new, writable array)."""
        return np.column_stack([self._x, self._y])

    @property
    def num_points(self) -> int:
        """Number of contour points."""
        return len(self._x)

    def __len__(self):
        return len(self._x)

    def __iter__(self):
        """Iterate over (x, y) tuples."""
        return iter(zip(self._x.tolist(), self._y.tolist()))

    def __eq__(self, other):
        if not isinstance(other, Airfoil):
            return NotImplemented
        return (self._name == other._name and np.array_equal(self._x, other._x)
                and np.array_equal(self._y, other._y))

    __hash__ = None

    def __repr__(self):
        try:
            p = self.properties()
            extra = f", t/c={p.thickness:.2f}%, f/c={p.camber:.2f}%"
        except PythonFoilError:
            extra = ""
        return f"Airfoil({self._name!r}, {len(self)} points{extra})"

    def copy(self) -> "Airfoil":
        """Return an equal, independent airfoil (kept for compatibility; airfoils are immutable)."""
        return Airfoil(self._x, self._y, self._name)

    def renamed(self, name: str) -> "Airfoil":
        """Same contour with a new name (must not be empty)."""
        return Airfoil(self._x, self._y, V.text(name, "Name"))

    # ------------------------------------------------------------ constructors
    @classmethod
    def naca(cls, code: str, num_points: int = 201, closed_te: bool = False, family=None) -> "Airfoil":
        """Generate a NACA section from its designation.

        Args:
            code: ``"2412"``, ``"0012-74"``, ``"23012"``, ``"23112"`` or ``"16-412"``
                (an optional ``"NACA"`` prefix is ignored).
            num_points: total number of contour points, 11..2001 (made odd).
            closed_te: close the trailing edge (as the GUI's check box).
            family: force a family instead of detecting it from the code.

        Returns:
            The generated :class:`Airfoil`, named e.g. ``"NACA 2412"``.

        Raises:
            AirfoilError: unrecognised code or invalid parameters.

        Example::

            >>> Airfoil.naca("0012-74", num_points=121, closed_te=True).name
            'NACA 0012-74'
        """
        from .families import resolve_family, detect_family
        if not isinstance(code, str):
            raise ValidationError("The airfoil code must be a string, e.g. '2412'.")
        fam = resolve_family(family) if family is not None else detect_family(code)
        if fam is None:
            raise AirfoilError(f"'{code.strip()}' is not a recognised NACA code. Accepted forms: "
                               "2412 (4-digit), 0012-74 (modified 4-digit), 23012 (5-digit), "
                               "23112 (reflexed 5-digit), 16-412 (16-series).")
        p = _ag.parse_code(code, fam.value)
        p.num_points = V.number(num_points, "Number of points", _ag.N_MIN, _ag.N_MAX, integer=True)
        p.closed_te = V.flag(closed_te, "Closed trailing edge")
        return cls.from_params(p)

    @classmethod
    def generate(cls, family="naca4", **params) -> "Airfoil":
        """Generate an airfoil from generator parameters (the Geometry card's form).

        Unspecified parameters take the values of the family's example section
        (e.g. NACA 23012 for ``"naca5"``), just as selecting the family in the GUI.

        Args:
            family: a :class:`~pythonfoil.Family` or alias (``"naca4"``, ``"4mod"``, ``"5"``, ...).
            **params: any :class:`~pythonfoil.GeneratorSettings` field: ``num_points``,
                ``thickness``, ``thickness_loc``, ``camber``, ``design_cl``, ``camber_loc``,
                ``le_radius``, ``le_index``, ``closed_te``.

        Example::

            >>> af = Airfoil.generate("naca5", design_cl=0.45, camber_loc=12, thickness=14)
            >>> af.name
            'NACA 32014'
        """
        from .settings import GeneratorSettings
        return GeneratorSettings(family=family, **params).generate()

    @classmethod
    def from_params(cls, params: "_ag.AirfoilParams", name: Optional[str] = None) -> "Airfoil":
        """Generate from a low-level :class:`pythonfoil.core.generator.AirfoilParams`."""
        X, Y = _ag.generate(params)
        return cls(X, Y, name or _ag.airfoil_name(params))

    @classmethod
    def from_points(cls, points, name: str = "Airfoil") -> "Airfoil":
        """Build from an (N, 2) sequence of points. The order is normalised to Selig
        (trailing edge, upper surface, leading edge, lower surface)."""
        a = np.asarray(points, dtype=float)
        if a.ndim != 2 or a.shape[1] != 2:
            raise ValidationError("Points must be an (N, 2) array of x, y pairs.")
        return cls(*_io.to_selig(a[:, 0], a[:, 1]), name=name)

    @classmethod
    def from_coordinates(cls, x, y, name: str = "Airfoil", normalize_order: bool = True) -> "Airfoil":
        """Build from separate x and y sequences. With `normalize_order` the points
        are re-ordered to Selig order (as done when reading files)."""
        x, y = _as_arrays(x, y)
        if normalize_order:
            x, y = _io.to_selig(x, y)
        return cls(x, y, name)

    @classmethod
    def from_text(cls, text: str, name: Optional[str] = None, element: int = 0) -> "Airfoil":
        """Parse coordinate text (Selig, Lednicer or JavaFoil multi-element) and
        return one element (default: the first). See :func:`parse_airfoils`."""
        els = parse_airfoils(text, name or "Airfoil")
        return _pick(els, element)

    @classmethod
    def from_file(cls, path, element: int = 0) -> "Airfoil":
        """Read one element (default: the first) from a .txt/.dat/.cor/.csv/.xml file.
        See :func:`read_airfoils`."""
        return _pick(read_airfoils(path), element)

    @classmethod
    def from_dict(cls, d: dict) -> "Airfoil":
        """Inverse of :meth:`to_dict`."""
        try:
            return cls(d["x"], d["y"], d.get("name", "Airfoil"))
        except (KeyError, TypeError):
            raise ValidationError("An airfoil dictionary needs 'x' and 'y' lists.") from None

    # ---------------------------------------------------------------- analysis
    def properties(self) -> Properties:
        """Thickness and camber read-out (cached).

        Returns:
            :class:`Properties` with ``thickness`` [% c], ``thickness_loc`` [% c],
            ``camber`` [% c, signed], ``camber_loc`` [% c], ``chord`` (length),
            ``x_le``, ``y_le`` (leading-edge point of the chord line).
        """
        if self._props is None:
            p = _ops.properties(self._x, self._y)
            self._props = Properties(*(float(v) for v in (p.thickness, p.thickness_loc, p.camber, p.camber_loc,
                                                           p.chord, p.x_le, p.y_le)))
        return self._props

    @property
    def thickness(self) -> float:
        """Maximum thickness t/c [%]."""
        return self.properties().thickness

    @property
    def thickness_loc(self) -> float:
        """Location of maximum thickness x/c [%]."""
        return self.properties().thickness_loc

    @property
    def camber(self) -> float:
        """Maximum camber f/c [%] (signed)."""
        return self.properties().camber

    @property
    def camber_loc(self) -> float:
        """Location of maximum camber x/c [%]."""
        return self.properties().camber_loc

    @property
    def chord(self) -> float:
        """Chord length (distance leading edge -> trailing-edge midpoint)."""
        return self.properties().chord

    @property
    def le_index(self) -> int:
        """Index of the leading-edge point in the coordinate arrays."""
        return _ops.le_index(self._x, self._y)

    @property
    def leading_edge(self) -> Tuple[float, float]:
        """(x, y) of the leading-edge point."""
        i = self.le_index
        return float(self._x[i]), float(self._y[i])

    @property
    def trailing_edge(self) -> Tuple[float, float]:
        """(x, y) of the trailing-edge midpoint."""
        return float(0.5 * (self._x[0] + self._x[-1])), float(0.5 * (self._y[0] + self._y[-1]))

    @property
    def te_gap(self) -> float:
        """Trailing-edge gap (first minus last y) in % of chord."""
        return 100.0 * float(self._y[0] - self._y[-1]) / self.chord

    @property
    def bounds(self) -> Tuple[float, float, float, float]:
        """(xmin, xmax, ymin, ymax)."""
        return float(self._x.min()), float(self._x.max()), float(self._y.min()), float(self._y.max())

    def upper_surface(self) -> Tuple[np.ndarray, np.ndarray]:
        """Upper surface (x, y), ordered from leading to trailing edge."""
        (xu, yu), _ = _ops.split(self._x, self._y)
        return np.array(xu), np.array(yu)

    def lower_surface(self) -> Tuple[np.ndarray, np.ndarray]:
        """Lower surface (x, y), ordered from leading to trailing edge."""
        _, (xl, yl) = _ops.split(self._x, self._y)
        return np.array(xl), np.array(yl)

    def camber_line(self, n: int = 200) -> Tuple[np.ndarray, np.ndarray]:
        """Camber line (x, y) as drawn in the GUI's Modify view."""
        return _ops.camber_line(self._x, self._y, n)

    def thickness_distribution(self) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Camber line and local thickness, as listed by the Modify card's
        "Copy (Text)" report.

        Returns:
            (x, y_camber, t) arrays in chord units.
        """
        pr = _ops._pairs(self._x, self._y)
        if pr is not None:
            xc, yc, hx, hy = pr
            return xc, yc, 2 * np.hypot(hx, hy)
        xc, yc = _ops.camber_line(self._x, self._y)
        (xu, yu), (xl, yl) = _ops.split(self._x, self._y)
        return xc, yc, _ops._interp_surface(xc, xu, yu) - _ops._interp_surface(xc, xl, yl)

    def curvature(self) -> np.ndarray:
        """Local curvature 1/r at every contour point."""
        return _ops.curvature(self._x, self._y)

    def max_deviation(self, other: "Airfoil") -> float:
        """Largest distance from the points of this contour to the polyline of
        `other`, in coordinate (chord) units. The GUI's Compare reports this x 100 as % chord."""
        if not isinstance(other, Airfoil):
            raise ValidationError("max_deviation() needs another Airfoil.")
        return max_deviation(self, other)

    # ------------------------------------------------------------ modification
    def _op(self, func, *args) -> "Airfoil":
        try:
            x, y = func(self._x, self._y, *args)
        except PythonFoilError:
            raise
        except (ValueError, ArithmeticError) as e:     # numerical failure in the engine
            raise GeometryError(str(e)) from e
        return Airfoil(np.asarray(x, float), np.asarray(y, float), self._name)

    def repaneled(self, num_points: int) -> "Airfoil":
        """Redistribute on `num_points` points (cosine spacing per surface).

        A negative number uses linear instead of cubic-spline interpolation.
        |num_points| must be 11..5001."""
        return self._op(_ops.repanel, check("num_points", num_points))

    def with_thickness(self, thickness: float) -> "Airfoil":
        """Scale the thickness distribution to t/c = `thickness` [%] (0.01..100),
        keeping the camber line."""
        return self._op(_ops.set_thickness, check("thickness", thickness))

    def with_camber(self, camber: float) -> "Airfoil":
        """Scale the camber line to f/c = `camber` [%] (-50..50), keeping the
        thickness. Raises GeometryError for symmetrical sections."""
        return self._op(_ops.set_camber, check("camber", camber))

    def scaled(self, percent: float) -> "Airfoil":
        """Scale all coordinates about the origin by `percent` (0.01..10000)."""
        return self._op(_ops.scale, check("scale", percent))

    def with_flap(self, chord: float, deflection: float) -> "Airfoil":
        """Deflect a plain flap of `chord` [% c] (0.01..99.99) by `deflection`
        [deg] (-90..90, positive = trailing edge down)."""
        return self._op(_ops.flap, check("flap_chord", chord), check("flap_deflection", deflection))

    def with_te_gap(self, gap: float) -> "Airfoil":
        """Open or close the trailing edge to `gap` [% c] (0..20)."""
        return self._op(_ops.set_te_gap, check("te_gap", gap))

    def rotated(self, angle: float, pivot: Sequence[float] = (25.0, 0.0)) -> "Airfoil":
        """Rotate by `angle` [deg] (-360..360, positive = trailing edge down) about
        `pivot` = (x, y) in % of chord (default: quarter chord)."""
        px, py = _pivot(pivot)
        return self._op(_ops.rotate, px, py, check("rotate", angle))

    def translated(self, dx: float = 0.0, dy: float = 0.0) -> "Airfoil":
        """Move by (`dx`, `dy`) in % of chord."""
        return self._op(_ops.translate, check("translate_x", dx), check("translate_y", dy))

    def flipped(self, pivot_y: float = 0.0) -> "Airfoil":
        """Mirror about the horizontal line y = `pivot_y` [% c]."""
        return self._op(_ops.flip_y, check("pivot_y", pivot_y))

    def smoothed(self, factor: float) -> "Airfoil":
        """Smooth the y coordinates. `factor` in -1..1: positive = smoothing spline
        (0.1 is mild), negative = JavaFoil's 3-point filter, 0 = no change."""
        return self._op(_ops.smooth, check("smooth", factor))

    # ------------------------------------------------------------------ output
    def to_array(self) -> np.ndarray:
        """Writable (N, 2) array of the points."""
        return self.points

    def to_dict(self) -> dict:
        """JSON-friendly ``{"name", "x", "y"}`` dictionary."""
        return {"name": self._name, "x": self._x.tolist(), "y": self._y.tolist()}

    def to_text(self, decimals: int = 8, with_name: bool = True) -> str:
        """Coordinates as tab-separated text (the "Copy (Text)" format)."""
        return format_airfoils([self], decimals, with_name)

    def save(self, path, decimals: int = 8, chord: float = 100.0, fmt: Optional[str] = None) -> str:
        """Write to a file; the format follows the extension (see :func:`save_airfoils`).

        Returns:
            The path written (as a string)."""
        return save_airfoils(path, [self], decimals=decimals, chord=chord, fmt=fmt)

    def plot(self, ax=None, **kwargs):
        """Plot with matplotlib (see :func:`pythonfoil.plotting.plot`). Returns the Axes."""
        from .plotting import plot
        return plot([self], ax=ax, **kwargs)


# ---------------------------------------------------------------------------
# Module-level helpers (multi-element text and files)
# ---------------------------------------------------------------------------
def _pivot(pivot):
    try:
        px, py = pivot
    except (TypeError, ValueError):
        raise ValidationError("Pivot must be an (x, y) pair in % of chord.") from None
    return check("pivot_x", px), check("pivot_y", py)


def _pick(els, element):
    if not isinstance(element, int) or isinstance(element, bool):
        raise ValidationError("element must be an integer index.")
    try:
        return els[element]
    except IndexError:
        raise ValidationError(f"Element {element} does not exist (there are {len(els)}).") from None


def _from_element(e) -> Airfoil:
    return Airfoil(e.x, e.y, e.name)


def parse_airfoils(text: str, name: str = "Airfoil") -> List[Airfoil]:
    """Parse coordinate text into a list of airfoils (one per element).

    Recognises Selig (name line + x y pairs), Lednicer (point counts in the first
    pair) and JavaFoil multi-element text (elements separated by ``999.9 999.9``).
    Commas, semicolons, tabs or spaces may separate the numbers.

    Raises:
        AirfoilIOError: no coordinates or unreadable lines.
    """
    if not isinstance(text, str):
        raise ValidationError("Text must be a string.")
    return [_from_element(e) for e in _io.parse_text(text, name)]


def read_airfoils(path) -> List[Airfoil]:
    """Read all elements of a .txt, .dat, .cor, .csv or .xml file.

    Raises:
        AirfoilIOError: unsupported or malformed file.
        OSError: the file cannot be opened.
    """
    return [_from_element(e) for e in _io.read_file(str(path))]


def format_airfoils(airfoils: Sequence[Airfoil], decimals: int = 8, with_name: bool = True) -> str:
    """Tab-separated text of one or more elements (separated by ``999.9 999.9``)."""
    airfoils = list(airfoils)
    if not airfoils:
        raise ValidationError("There is no airfoil to format.")
    d = V.number(decimals, "Decimal digits", 1, 15, integer=True)
    return _io.format_text(airfoils, d, with_name)


def save_airfoils(path, airfoils: Sequence[Airfoil], decimals: int = 8, chord: float = 100.0,
                  fmt: Optional[str] = None) -> str:
    """Write one or more elements to a file.

    Formats (chosen by extension, or by `fmt`):
    ``.txt`` JavaFoil text (all elements), ``.dat`` Selig (first element),
    ``.csv`` (element,x,y), ``.xml`` JavaFoil XML, ``.dxf`` AutoCAD R12 polylines,
    ``.igs``/``.iges`` IGES B-spline curves.

    Args:
        decimals: decimal digits for text formats (1..15; .dat uses at most 10).
        chord: chord length in drawing units (mm) for .dxf and .igs.

    Returns:
        The path written, as a string.
    """
    airfoils = list(airfoils)
    if not airfoils:
        raise _io.AirfoilIOError("There is no airfoil to save.")
    d = V.number(decimals, "Decimal digits", 1, 15, integer=True)
    c = V.number(chord, "Chord length", 0.001, 1e6)
    path = str(path)
    _io.save_file(path, airfoils, d, c, fmt)
    return path


def naca(code: str, num_points: int = 201, closed_te: bool = False) -> Airfoil:
    """Shortcut for :meth:`Airfoil.naca`."""
    return Airfoil.naca(code, num_points, closed_te)


def max_deviation(a, b) -> float:
    """Largest distance from the points of contour `a` to the polyline of contour `b`."""
    P = np.column_stack([a.x, a.y])
    A = np.column_stack([b.x[:-1], b.y[:-1]])
    B = np.column_stack([b.x[1:], b.y[1:]])
    AB = B - A
    L2 = np.maximum((AB ** 2).sum(1), 1e-30)
    best = 0.0
    for p in P:
        t = np.clip(((p - A) * AB).sum(1) / L2, 0, 1)
        best = max(best, float(np.sqrt(((A + AB * t[:, None] - p) ** 2).sum(1)).min()))
    return best


__all__ = ["Airfoil", "Properties", "MODIFY_LIMITS", "parse_airfoils", "read_airfoils",
           "format_airfoils", "save_airfoils", "naca", "max_deviation"]
