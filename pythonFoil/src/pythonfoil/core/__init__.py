"""Low-level numerical engine of pythonFoil.

These modules are the exact code the GUI has always used; the object-oriented
API (:class:`pythonfoil.Airfoil`, :class:`pythonfoil.Session`) is built on top
of them. They work on plain numpy arrays and may be used directly:

* :mod:`pythonfoil.core.generator` - NACA geometry generators and code parsing
* :mod:`pythonfoil.core.ops`       - geometry analysis and modification
* :mod:`pythonfoil.core.fileio`    - reading / writing coordinate and CAD files
* :mod:`pythonfoil.core.data`      - lists of common NACA designations

All coordinates are Selig ordered: trailing edge -> upper surface -> leading
edge -> lower surface -> trailing edge.
"""
from . import generator, ops, fileio, data  # noqa: F401

__all__ = ["generator", "ops", "fileio", "data"]
