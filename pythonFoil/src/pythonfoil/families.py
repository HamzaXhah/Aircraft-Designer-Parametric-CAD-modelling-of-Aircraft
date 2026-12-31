"""Airfoil families offered by the generator (Geometry card, "Family" list).

Example::

    >>> from pythonfoil import Family, list_families, detect_family
    >>> Family.NACA4.example
    '2412'
    >>> detect_family("23112")
    <Family.NACA5_REFLEXED: 'naca5r'>
    >>> [f.key for f in list_families()]
    ['naca4', 'naca4mod', 'naca5', 'naca5r', 'naca16']
"""
from dataclasses import dataclass
from enum import Enum
from typing import Optional, Tuple, Union

from .core import data as _data
from .core import generator as _ag
from .errors import ValidationError


class Family(str, Enum):
    """NACA families. Members are also plain strings (``Family.NACA4 == "naca4"``)."""

    NACA4 = _ag.FAMILY_4
    """NACA 4-digit, e.g. 2412."""
    NACA4_MODIFIED = _ag.FAMILY_4MOD
    """NACA 4-digit modified (variable LE radius and thickness location), e.g. 0012-74."""
    NACA5 = _ag.FAMILY_5
    """NACA 5-digit (standard camber line), e.g. 23012."""
    NACA5_REFLEXED = _ag.FAMILY_5R
    """NACA 5-digit with reflexed camber line, e.g. 23112."""
    NACA16 = _ag.FAMILY_16
    """NACA 16-series (a = 1.0 mean line), e.g. 16-412."""

    def __str__(self):
        return self.value

    @property
    def key(self) -> str:
        """Internal key, e.g. ``"naca4"``."""
        return self.value

    @property
    def label(self) -> str:
        """Text shown in the GUI's Family list."""
        return _ag.FAMILY_LABELS[self.value]

    @property
    def example(self) -> str:
        """Example code loaded when the family is selected."""
        return _ag.FAMILY_EXAMPLES[self.value]

    @property
    def description(self) -> str:
        """One-sentence description shown below the generator form."""
        return _ag.FAMILY_DESCRIPTIONS[self.value]

    @property
    def parameters(self) -> Tuple[str, ...]:
        """Generator parameters that are editable for this family (others are
        greyed out in the GUI and ignored or fixed when generating)."""
        return FAMILY_PARAMETERS[self.value]


#: Generator parameters that are editable per family (mirrors which GUI fields are enabled).
FAMILY_PARAMETERS = {
    _ag.FAMILY_4: ("num_points", "thickness", "camber", "camber_loc", "closed_te"),
    _ag.FAMILY_4MOD: ("num_points", "thickness", "thickness_loc", "camber", "camber_loc", "le_radius", "closed_te"),
    _ag.FAMILY_5: ("num_points", "thickness", "design_cl", "camber_loc", "closed_te"),
    _ag.FAMILY_5R: ("num_points", "thickness", "design_cl", "camber_loc", "closed_te"),
    _ag.FAMILY_16: ("num_points", "thickness", "design_cl", "closed_te"),
}


@dataclass(frozen=True)
class FamilyInfo:
    """Read-only description of a family (see :func:`list_families`)."""
    key: str
    label: str
    example: str
    description: str
    parameters: Tuple[str, ...]


_ALIASES = {
    "4": _ag.FAMILY_4, "4digit": _ag.FAMILY_4, "naca4": _ag.FAMILY_4, "naca4digit": _ag.FAMILY_4,
    "4mod": _ag.FAMILY_4MOD, "4digitmodified": _ag.FAMILY_4MOD, "4modified": _ag.FAMILY_4MOD,
    "naca4mod": _ag.FAMILY_4MOD, "naca4modified": _ag.FAMILY_4MOD, "modified4digit": _ag.FAMILY_4MOD,
    "naca4digitmodified": _ag.FAMILY_4MOD,
    "5": _ag.FAMILY_5, "5digit": _ag.FAMILY_5, "naca5": _ag.FAMILY_5, "naca5digit": _ag.FAMILY_5,
    "5r": _ag.FAMILY_5R, "5reflexed": _ag.FAMILY_5R, "5digitreflexed": _ag.FAMILY_5R, "naca5r": _ag.FAMILY_5R,
    "naca5reflexed": _ag.FAMILY_5R, "reflexed": _ag.FAMILY_5R, "naca5digitreflexed": _ag.FAMILY_5R,
    "16": _ag.FAMILY_16, "16series": _ag.FAMILY_16, "naca16": _ag.FAMILY_16, "naca16series": _ag.FAMILY_16,
}

FamilyLike = Union[Family, str]


def resolve_family(value: FamilyLike) -> Family:
    """Return the :class:`Family` for a member, key, GUI label or common alias.

    Accepted (case-insensitive, spaces/dashes/underscores ignored): ``Family.NACA5``,
    ``"naca5"``, ``"5"``, ``"5-digit"``, ``"NACA 5-digit (e.g. 23012)"``, ``"reflexed"``, ``"16-series"``...

    Raises:
        ValidationError: if the value names no family.
    """
    if isinstance(value, Family):
        return value
    if not isinstance(value, str):
        raise ValidationError(f"Family must be a Family or a string, not {type(value).__name__}.")
    for key, label in _ag.FAMILY_LABELS.items():
        if value == label:
            return Family(key)
    norm = "".join(ch for ch in value.lower() if ch.isalnum())
    if norm in _ALIASES:
        return Family(_ALIASES[norm])
    raise ValidationError(f"Unknown airfoil family '{value}'. Use one of: "
                          + ", ".join(f.value for f in Family) + ".")


def list_families():
    """All families in GUI order, as :class:`FamilyInfo` records."""
    return [FamilyInfo(f.value, f.label, f.example, f.description, f.parameters)
            for f in (Family(k) for k in _ag.FAMILY_ORDER)]


def detect_family(code: str) -> Optional[Family]:
    """Family implied by the form of a NACA code (``"2412"``, ``"0012-74"``,
    ``"23012"``, ``"23112"``, ``"16-412"``, optionally prefixed by ``"NACA"``),
    or ``None`` if the code is not recognised."""
    f = _ag.detect_family(code)
    return Family(f) if f else None


#: Common NACA 4-digit designations.
COMMON_NACA_4DIGIT = tuple(_data.COMMON_NACA_4DIGIT)
#: Common NACA 5-digit designations.
COMMON_NACA_5DIGIT = tuple(_data.COMMON_NACA_5DIGIT)

__all__ = ["Family", "FamilyInfo", "FAMILY_PARAMETERS", "resolve_family", "list_families",
           "detect_family", "COMMON_NACA_4DIGIT", "COMMON_NACA_5DIGIT"]
