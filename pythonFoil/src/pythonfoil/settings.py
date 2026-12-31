"""Form state of the two GUI cards, as validated Python objects.

* :class:`GeneratorSettings` - the Geometry card's "Create an Airfoil" form
  (family, code, number of points, thickness, camber, ... closed trailing edge).
* :class:`ModifySettings`    - the input fields of the Modify card
  (name, number of points, thickness, camber, scale, flap, TE gap, pivot, ...).

Both can be used on their own or through a :class:`~pythonfoil.Session`
(``session.generator`` / ``session.modify_settings``); a session-owned object
notifies the session (and thus an attached GUI) of every change.

Fields are read and written as attributes or with :meth:`update`, which checks
all values first and applies them together::

    >>> g = GeneratorSettings(family="naca4mod")       # loads the example 0012-74
    >>> g.thickness = 15
    >>> _ = g.update(camber=2, camber_loc=40, le_index=4)
    >>> g.name
    'NACA 2415-44'
"""
from typing import Optional

from . import _validate as V
from .airfoil import MODIFY_LIMITS, Airfoil, check
from .core import generator as _ag
from .errors import AirfoilError, ValidationError
from .families import Family, resolve_family, detect_family


class _Settings:
    """Shared machinery: dict-backed fields, validation, change notification."""

    FIELDS = ()

    def __init__(self):
        object.__setattr__(self, "_values", {})
        object.__setattr__(self, "_listener", None)

    def __getattr__(self, key):
        values = self.__dict__.get("_values", {})
        if key in values:
            return values[key]
        raise AttributeError(f"{type(self).__name__} has no field '{key}'")

    def __setattr__(self, key, value):
        if key.startswith("_"):
            object.__setattr__(self, key, value)
        elif key in self.FIELDS or key in self._extra_fields():
            self.update(**{key: value})
        else:
            prop = getattr(type(self), key, None)
            if isinstance(prop, property) and prop.fset is not None:
                prop.fset(self, value)
            else:
                raise AttributeError(f"{type(self).__name__} has no field '{key}'. "
                                     f"Fields: {', '.join(self.FIELDS)}")

    def __dir__(self):
        return sorted(set(super().__dir__()) | set(self.FIELDS))

    def _extra_fields(self):
        return ()

    def _check_keys(self, kw):
        allowed = set(self.FIELDS) | set(self._extra_fields())
        bad = [k for k in kw if k not in allowed]
        if bad:
            raise ValidationError(f"Unknown {type(self).__name__} field(s): {', '.join(bad)}. "
                                  f"Valid fields: {', '.join(self.FIELDS)}.")

    def _commit(self, values, notify=True):
        changed = values != self._values
        object.__setattr__(self, "_values", values)
        if changed and notify and self._listener is not None:
            self._listener()
        return changed

    def to_dict(self) -> dict:
        """All fields as a plain dictionary."""
        return {k: (v.value if isinstance(v, Family) else v) for k, v in self._values.items()}

    def __eq__(self, other):
        return type(self) is type(other) and self.to_dict() == other.to_dict()

    __hash__ = None

    def __repr__(self):
        body = ", ".join(f"{k}={v!r}" for k, v in self.to_dict().items())
        return f"{type(self).__name__}({body})"


# ---------------------------------------------------------------------------
# Geometry card: "Create an Airfoil"
# ---------------------------------------------------------------------------
#: Upper limit of the leading-edge radius field [% c]; covers t/c = 50 % with I = 9.
LE_RADIUS_MAX = 75.0


def _camber_loc_range(family):
    return (2.5, 40.0) if family in (Family.NACA5, Family.NACA5_REFLEXED) else (5.0, 95.0)


class GeneratorSettings(_Settings):
    """Parameters of the airfoil generator (Geometry card, right-hand form).

    Fields (all optional keyword arguments of the constructor):

    =================  =======  ============  ======================================
    field              type     range         GUI field
    =================  =======  ============  ======================================
    ``family``         Family   see Family    Family
    ``code``           str      NACA code     Airfoil Code
    ``num_points``     int      11 .. 2001    Number of Points
    ``thickness``      float    0.5 .. 50     Thickness t/c [%]
    ``thickness_loc``  float    10 .. 90      Thickness Location x/c [%] (4-digit mod.)
    ``camber``         float    0 .. 9.5      Camber f/c [%] (4-digit families)
    ``design_cl``      float    -1.5 .. 1.5   Design Lift Coefficient (5-digit, 16)
    ``camber_loc``     float    5 .. 95 *     Camber Location x/c [%]  (*2.5 .. 40 for 5-digit)
    ``le_radius``      float    0 .. 75       Leading Edge Radius r/c [%] (4-digit mod.)
    ``closed_te``      bool                   "closed trailing edge" check box
    =================  =======  ============  ======================================

    ``le_index`` (0 .. 9) may be read or written instead of ``le_radius``; it is
    converted with r/c = 1.1019 (t/c)^2 (I/6)^2 at the current thickness.

    Selecting another ``family`` loads that family's example section (as the GUI
    does), after which the other fields given in the same call are applied.
    Setting ``code`` makes the next :meth:`generate` (and ``Session.create_airfoil``)
    use the code; setting any other parameter makes it use the parameters - exactly
    like typing into the GUI's code field or parameter fields.

    Raises:
        ValidationError: unknown field, wrong type or value out of range.
    """

    FIELDS = ("family", "code", "num_points", "thickness", "thickness_loc", "camber", "design_cl",
              "camber_loc", "le_radius", "closed_te")

    _NUMERIC = {
        "num_points": ("Number of points", _ag.N_MIN, _ag.N_MAX, True),
        "thickness": ("Thickness", _ag.T_MIN, _ag.T_MAX, False),
        "thickness_loc": ("Thickness location", 10.0, 90.0, False),
        "camber": ("Camber", 0.0, _ag.F_MAX, False),
        "design_cl": ("Design lift coefficient", _ag.CL_MIN, _ag.CL_MAX, False),
        "le_radius": ("Leading-edge radius", 0.0, LE_RADIUS_MAX, False),
    }

    def __init__(self, family="naca4", **params):
        super().__init__()
        object.__setattr__(self, "_last_edit", "params")
        # initial state of the GUI form (NACA 2412)
        self._commit({"family": Family.NACA4, "code": "2412", "num_points": 201, "thickness": 12.0,
                      "thickness_loc": 30.0, "camber": 2.0, "design_cl": 0.3, "camber_loc": 40.0,
                      "le_radius": 1.5867, "closed_te": False}, notify=False)
        fam = resolve_family(family)
        if fam != Family.NACA4:
            self._commit(self._switch_family(dict(self._values), fam), notify=False)
        if params:
            self.update(**params)

    def _extra_fields(self):
        return ("le_index",)

    # -- derived values --
    @property
    def le_index(self) -> float:
        """Leading-edge radius index I (6 = plain 4-digit radius, 0 = sharp)."""
        return _ag.le_index_from_radius(self._values["thickness"], self._values["le_radius"])

    @property
    def name(self) -> str:
        """Name the generated airfoil will get, e.g. ``"NACA 2412"``."""
        return _ag.airfoil_name(self.to_params())

    @property
    def uses_code(self) -> bool:
        """True if the code was edited last, so generating will read the code."""
        return self._last_edit == "code"

    @property
    def editable_fields(self):
        """Fields that apply to the current family (enabled in the GUI)."""
        return self._values["family"].parameters

    # -- updating --
    def update(self, **params) -> "GeneratorSettings":
        """Validate and set several fields at once (all-or-nothing). Returns self."""
        self._check_keys(params)
        v = dict(self._values)
        last = self._last_edit
        if "family" in params:
            fam = resolve_family(params.pop("family"))
            if fam != v["family"]:
                v = self._switch_family(v, fam)
                last = "params"
        if "code" in params:
            code = params.pop("code")
            if not isinstance(code, str):
                raise ValidationError("Airfoil code must be a string, e.g. '2412'.")
            v["code"] = code
            last = "code"
        le_index = params.pop("le_index", None)
        for key, value in params.items():
            if key == "closed_te":
                v[key] = V.flag(value, "Closed trailing edge")
            elif key == "camber_loc":
                lo, hi = _camber_loc_range(v["family"])
                v[key] = V.number(value, "Camber location", lo, hi)
            else:
                label, lo, hi, integer = self._NUMERIC[key]
                v[key] = V.number(value, label, lo, hi, integer)
            last = "params"
        if le_index is not None:
            idx = V.number(le_index, "Leading-edge radius index", 0.0, 9.0)
            v["le_radius"] = _ag.le_radius_from_index(v["thickness"], idx)
            last = "params"
        object.__setattr__(self, "_last_edit", last)
        self._commit(v)
        return self

    def set_family(self, family, load_example: bool = True) -> "GeneratorSettings":
        """Select a family. With `load_example` (the GUI behaviour) the family's
        example code is loaded into the form; otherwise only the fixed locations
        of the family are applied."""
        fam = resolve_family(family)
        v = dict(self._values)
        if load_example:
            v = self._switch_family(v, fam)
        else:
            v = self._configure(v, fam)
        object.__setattr__(self, "_last_edit", "params")
        self._commit(v)
        return self

    def _configure(self, v, fam):
        """Fixed locations and the camber-location range of a family (GUI _configure_family)."""
        v["family"] = fam
        lo, hi = _camber_loc_range(fam)
        v["camber_loc"] = min(max(v["camber_loc"], lo), hi)
        if fam == Family.NACA16:
            v["thickness_loc"] = 50.0
            v["camber_loc"] = 50.0
        elif fam != Family.NACA4_MODIFIED:
            v["thickness_loc"] = 30.0
        return v

    def _switch_family(self, v, fam):
        v = self._configure(v, fam)
        p = _ag.parse_code(fam.example, fam.value, self._params(v))
        v = self._load(v, p)
        v["code"] = fam.example
        return v

    def _load(self, v, p):
        """Copy parsed parameters into the form (GUI set_params)."""
        fam = Family(p.family)
        if fam != v["family"]:
            v = self._configure(v, fam)
        v["thickness"] = float(p.thickness)
        v["thickness_loc"] = float(p.thickness_loc)
        if fam in (Family.NACA4, Family.NACA4_MODIFIED):
            v["camber"] = float(p.camber)
        else:
            v["design_cl"] = float(p.design_cl)
        lo, hi = _camber_loc_range(fam)          # a symmetrical code gives 0: the field keeps 5 .. 95
        v["camber_loc"] = min(max(float(p.camber_loc), lo), hi)
        if fam == Family.NACA4_MODIFIED:
            v["le_radius"] = _ag.le_radius_from_index(p.thickness, p.le_index)
        return v

    def apply_code(self, code: Optional[str] = None) -> bool:
        """Set all parameters from a NACA code, switching family if the code
        belongs to another one (the GUI's Enter in the code field, without creating).

        Args:
            code: the designation; default: the current ``code`` field.

        Returns:
            True if the family was switched.

        Raises:
            AirfoilError: the code is not recognised or invalid.
        """
        code = self._values["code"] if code is None else code
        if not isinstance(code, str):
            raise ValidationError("Airfoil code must be a string, e.g. '2412'.")
        detected = detect_family(code)
        if detected is None:
            if not code.strip().isascii():
                raise AirfoilError("Use ASCII digits only in the airfoil code.")
            raise AirfoilError(f"'{code.strip()}' is not a recognised NACA code. Accepted forms: "
                               "2412 (4-digit), 0012-74 (modified 4-digit), 23012 (5-digit), "
                               "23112 (reflexed 5-digit), 16-412 (16-series).")
        p = _ag.parse_code(code, detected.value, self.to_params())
        switched = detected != self._values["family"]
        v = self._load(dict(self._values), p)
        v["code"] = code
        object.__setattr__(self, "_last_edit", "params")
        self._commit(v)
        return switched

    # -- output --
    @staticmethod
    def _params(v) -> _ag.AirfoilParams:
        fam = v["family"]
        p = _ag.AirfoilParams(family=fam.value, thickness=v["thickness"], thickness_loc=v["thickness_loc"],
                              camber=v["camber"], design_cl=v["design_cl"], camber_loc=v["camber_loc"],
                              le_index=_ag.le_index_from_radius(v["thickness"], v["le_radius"]),
                              closed_te=v["closed_te"], num_points=v["num_points"])
        if fam in (Family.NACA4, Family.NACA5, Family.NACA5_REFLEXED):
            p.thickness_loc = 30.0
        if fam == Family.NACA16:
            p.thickness_loc = p.camber_loc = 50.0
        return p

    def to_params(self) -> _ag.AirfoilParams:
        """Low-level :class:`pythonfoil.core.generator.AirfoilParams` for these settings
        (family-fixed values applied)."""
        return self._params(self._values)

    def validate(self) -> None:
        """Check the complete parameter set. Raises AirfoilError if it cannot be generated."""
        _ag.validate(self.to_params())

    def generate(self) -> Airfoil:
        """Generate the airfoil. If the code was edited last it is applied first.

        Returns:
            :class:`~pythonfoil.Airfoil` named after the parameters (e.g. ``"NACA 4415"``).
        """
        if self._last_edit == "code":
            self.apply_code()
        return Airfoil.from_params(self.to_params())

    def copy(self) -> "GeneratorSettings":
        """Independent copy (not attached to any session)."""
        g = GeneratorSettings()
        g._commit(dict(self._values), notify=False)
        object.__setattr__(g, "_last_edit", self._last_edit)
        return g

    @classmethod
    def from_dict(cls, d: dict) -> "GeneratorSettings":
        """Inverse of :meth:`to_dict`."""
        d = dict(d)
        g = cls(family=d.pop("family", "naca4"))
        code = d.pop("code", None)
        le_radius = d.pop("le_radius", None)
        g.update(**d)
        if le_radius is not None:
            g.update(le_radius=le_radius)
        if code is not None:
            g._values["code"] = code
        object.__setattr__(g, "_last_edit", "params")
        return g


# ---------------------------------------------------------------------------
# Modify card fields
# ---------------------------------------------------------------------------
class ModifySettings(_Settings):
    """Values of the Modify card's input fields.

    A :class:`~pythonfoil.Session` uses them as defaults: ``session.scale()`` scales
    by ``modify_settings.scale``; ``session.scale(80)`` also stores 80 in the field
    (so an attached GUI shows 80), just like typing 80 and pressing *Scale by*.

    ====================  ======  ===============  ===========================
    field                 type    range            GUI field
    ====================  ======  ===============  ===========================
    ``name``              str                      Name
    ``num_points``        int     +-11 .. 5001     Number of Points (<0: linear)
    ``thickness``         float   0.01 .. 100      Thickness t/c [%]
    ``camber``            float   -50 .. 50        Camber f/c [%]
    ``scale``             float   0.01 .. 10000    Scale by [%]
    ``flap_chord``        float   0.01 .. 99.99    Flap Chord x/c [%]
    ``flap_deflection``   float   -90 .. 90        Flap Deflection [deg]
    ``te_gap``            float   0 .. 20          Trailing Edge Gap [%]
    ``pivot_x``           float   -1e4 .. 1e4      Pivot x [%]
    ``pivot_y``           float   -1e4 .. 1e4      Pivot y [%]
    ``rotate``            float   -360 .. 360      Rotate [deg]
    ``translate_x``       float   -1e4 .. 1e4      Translation x [%]
    ``translate_y``       float   -1e4 .. 1e4      Translation y [%]
    ``smooth``            float   -1 .. 1          smoothing factor (next to Smooth y)
    ====================  ======  ===============  ===========================
    """

    FIELDS = ("name", "num_points", "thickness", "camber", "scale", "flap_chord", "flap_deflection",
              "te_gap", "pivot_x", "pivot_y", "rotate", "translate_x", "translate_y", "smooth")

    DEFAULTS = {"name": "NACA 2412", "num_points": 201, "thickness": 12.0, "camber": 2.0, "scale": 100.0,
                "flap_chord": 25.0, "flap_deflection": 10.0, "te_gap": 0.5, "pivot_x": 25.0, "pivot_y": 0.0,
                "rotate": 0.0, "translate_x": 0.0, "translate_y": 0.0, "smooth": 0.1}

    def __init__(self, **values):
        super().__init__()
        self._commit(dict(self.DEFAULTS), notify=False)
        if values:
            self.update(**values)

    def update(self, **values) -> "ModifySettings":
        """Validate and set several fields at once (all-or-nothing). Returns self."""
        self._check_keys(values)
        v = dict(self._values)
        for key, value in values.items():
            if key == "name":
                if not isinstance(value, str):
                    raise ValidationError("Name must be a string.")
                v[key] = value
            else:
                v[key] = check(key, value)
        self._commit(v)
        return self

    @property
    def pivot(self):
        """(pivot_x, pivot_y) in % of chord."""
        return self._values["pivot_x"], self._values["pivot_y"]

    @pivot.setter
    def pivot(self, value):
        try:
            px, py = value
        except (TypeError, ValueError):
            raise ValidationError("Pivot must be an (x, y) pair in % of chord.") from None
        self.update(pivot_x=px, pivot_y=py)

    def copy(self) -> "ModifySettings":
        """Independent copy (not attached to any session)."""
        return ModifySettings(**self._values)

    @classmethod
    def from_dict(cls, d: dict) -> "ModifySettings":
        """Inverse of :meth:`to_dict`."""
        return cls(**d)


__all__ = ["GeneratorSettings", "ModifySettings", "MODIFY_LIMITS"]
