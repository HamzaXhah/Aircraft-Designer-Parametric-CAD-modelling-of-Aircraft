"""Compatibility alias: this module *is* pythonfoil.core.generator (NACA generators).

The implementation moved into the installable `pythonfoil` package; importing
this file gives the very same module object, so old scripts keep working.
"""
import sys

import _pf_bootstrap  # noqa: F401
import pythonfoil.core.generator as _module

sys.modules[__name__] = _module
