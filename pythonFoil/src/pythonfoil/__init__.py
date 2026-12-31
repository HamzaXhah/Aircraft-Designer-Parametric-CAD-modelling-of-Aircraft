"""pythonFoil - airfoil geometry tool, fully scriptable from Python.

Two levels of API:

* :class:`Airfoil` - an immutable airfoil contour with generators
  (:meth:`Airfoil.naca`, :meth:`Airfoil.generate`), analysis (thickness, camber,
  curvature, ...) and modifications that return new airfoils
  (:meth:`~Airfoil.with_thickness`, :meth:`~Airfoil.with_flap`, ...).
* :class:`Session` - the complete state of a pythonFoil window (elements,
  selection, undo, history, forms) with one method per GUI action. The GUI is a
  view of a session, so scripts and the window stay in sync
  (see :mod:`pythonfoil.gui`).

Quick start::

    import pythonfoil as pf

    af = pf.naca("4415", num_points=161)
    print(af.thickness, af.camber)               # ~15.0 ~4.0
    af.with_flap(25, 10).save("4415_flap.dat")

    s = pf.Session()                             # like a freshly opened window
    s.create_airfoil("23012", closed_te=True)
    s.duplicate().scale(30).translate(95, -3).rotate(20, pivot=(95, -3))
    s.save_file("two_element.txt")

Units: coordinates in chord units; lengths, positions, thickness and camber
arguments in percent of chord; angles in degrees (positive = trailing edge down).
"""
from ._version import __version__
from .airfoil import (MODIFY_LIMITS, Airfoil, Properties, format_airfoils, max_deviation, naca,
                      parse_airfoils, read_airfoils, save_airfoils)
from .errors import (AirfoilError, AirfoilIOError, ClipboardError, GeometryError, GuiUnavailableError,
                     PythonFoilError, SelectionError, StateError, ValidationError)
from .families import (COMMON_NACA_4DIGIT, COMMON_NACA_5DIGIT, Family, FamilyInfo, detect_family,
                       list_families, resolve_family)
from .session import EVENTS, HistoryEntry, Message, Session, SessionEvent
from .settings import GeneratorSettings, ModifySettings
from . import core, plotting  # noqa: F401  (plotting imports matplotlib lazily)

#: File extensions accepted by :func:`read_airfoils` / ``Session.open_file``.
OPEN_FORMATS = core.fileio.OPEN_FORMATS
#: File extensions accepted by :func:`save_airfoils` / ``Session.save_file``.
SAVE_FORMATS = core.fileio.SAVE_FORMATS


def __getattr__(name):
    # ``pythonfoil.gui`` is imported on demand so that the package works without PyQt5.
    if name == "gui":
        import importlib
        return importlib.import_module(".gui", __name__)
    raise AttributeError(f"module 'pythonfoil' has no attribute '{name}'")


__all__ = [
    "__version__",
    # objects
    "Airfoil", "Properties", "Session", "SessionEvent", "Message", "HistoryEntry", "EVENTS",
    "GeneratorSettings", "ModifySettings", "MODIFY_LIMITS",
    # families
    "Family", "FamilyInfo", "list_families", "resolve_family", "detect_family",
    "COMMON_NACA_4DIGIT", "COMMON_NACA_5DIGIT",
    # functions
    "naca", "parse_airfoils", "read_airfoils", "format_airfoils", "save_airfoils", "max_deviation",
    "OPEN_FORMATS", "SAVE_FORMATS",
    # errors
    "PythonFoilError", "ValidationError", "AirfoilError", "GeometryError", "AirfoilIOError",
    "SelectionError", "StateError", "ClipboardError", "GuiUnavailableError",
    # modules
    "core", "plotting", "gui",
]
