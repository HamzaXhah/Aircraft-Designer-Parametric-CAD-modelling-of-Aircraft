"""Make the pythonfoil package importable when the app is run from this folder
without installing it (the package lives in ../src)."""
import os
import sys

_SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
if os.path.isdir(os.path.join(_SRC, "pythonfoil")) and _SRC not in sys.path:
    sys.path.insert(0, _SRC)
