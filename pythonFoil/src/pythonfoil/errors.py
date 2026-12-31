"""Exception hierarchy of the pythonFoil API.

Every error raised on purpose by pythonFoil derives from :class:`PythonFoilError`,
which itself derives from :class:`ValueError`. Code that already catches
``ValueError`` keeps working; new code can catch the specific classes::

    PythonFoilError (ValueError)
    ├── ValidationError      an argument is out of range or of the wrong type
    ├── AirfoilError         a NACA code or generator parameter set is invalid
    ├── GeometryError        a geometry operation cannot be applied
    ├── AirfoilIOError       a file or text cannot be read or written
    ├── SelectionError       no / invalid element selected in a Session
    ├── StateError           the session is in the wrong state (nothing to undo, ...)
    ├── ClipboardError       the system clipboard is not available
    └── GuiUnavailableError  PyQt5 (the GUI toolkit) is not installed
"""


class PythonFoilError(ValueError):
    """Base class of every pythonFoil error."""


class ValidationError(PythonFoilError):
    """An argument has the wrong type or lies outside its allowed range."""


class AirfoilError(PythonFoilError):
    """Raised for invalid airfoil parameters or codes (generator)."""


class GeometryError(PythonFoilError):
    """Raised when an operation cannot be applied to the given geometry."""


class AirfoilIOError(PythonFoilError):
    """Raised when coordinates cannot be read from or written to a file or text."""


class SelectionError(PythonFoilError):
    """Raised when an operation needs selected elements and there are none,
    or when an element index does not exist."""


class StateError(PythonFoilError):
    """Raised when the session cannot perform an action in its current state
    (e.g. nothing to undo, no airfoil loaded)."""


class ClipboardError(PythonFoilError):
    """Raised when the system clipboard cannot be accessed."""


class GuiUnavailableError(PythonFoilError, ImportError):
    """Raised when a GUI feature is used but PyQt5 is not installed."""


__all__ = [
    "PythonFoilError", "ValidationError", "AirfoilError", "GeometryError", "AirfoilIOError",
    "SelectionError", "StateError", "ClipboardError", "GuiUnavailableError",
]
