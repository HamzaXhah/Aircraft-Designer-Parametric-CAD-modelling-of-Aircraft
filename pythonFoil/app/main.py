#!/usr/bin/env python3
"""Start the pythonFoil GUI: ``python main.py [airfoil] [--screenshot FILE]``."""
import sys

import _pf_bootstrap  # noqa: F401
from pythonfoil.gui import main

if __name__ == '__main__':
    sys.exit(main())
