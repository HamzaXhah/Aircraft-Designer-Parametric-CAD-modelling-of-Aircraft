"""
Airfoil library and the link to pythonFoil
==========================================

pythonFoil (the airfoil design tool in the pythonFoil/ folder) stays a
separate program with its own Python environment and PyQt5 window. The two
tools share nothing but .dat files in one folder:

    Airfoils/            the airfoil library (paths.AIRFOIL_DIR)

* launch_pythonfoil() starts pythonFoil with Airfoils/ as its working folder,
  so its "Save .dat..." and "Open..." dialogs start there;
* list_airfoils() / snapshot() let the Aircraft Designer list the library and
  notice files that pythonFoil has just saved;
* check_file() reads a .dat exactly as the aircraft build will
  (wing_solidworks.load_airfoil), so a file is rejected before it is used.

Configurations store library files as 'Airfoils/<name>.dat' (see
paths.portable_airfoil), so they keep working when the program folder moves.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field

import numpy as np

import wing_solidworks as W
from paths import AIRFOIL_DIR, AIRFOIL_DIR_NAME, APP_DIR, airfoil_dir, resolve_airfoil

AIRFOIL_EXT = ".dat"
PYTHONFOIL_TEXT_EXT = ".txt"              # what pythonFoil's plain "Save..." writes
PYTHONFOIL_ENV = "PYTHONFOIL_DIR"         # optional: where pythonFoil is installed
PYTHONFOIL_FOLDER = "pythonFoil"
PYTHONFOIL_TITLE = "pythonFoil - Airfoil Geometry Tool"     # its main window title
_WIN = sys.platform == "win32"


# =============================================================================
# 1. LIBRARY FOLDER
# =============================================================================
def list_airfoils() -> list[str]:
    """Every .dat file in the library as 'Airfoils/<name>.dat', sorted by name."""
    try:
        names = os.listdir(airfoil_dir())
    except OSError:
        return []
    return [f"{AIRFOIL_DIR_NAME}/{n}" for n in sorted(names, key=str.lower)
            if n.lower().endswith(AIRFOIL_EXT) and os.path.isfile(os.path.join(AIRFOIL_DIR, n))]


def snapshot(ext: str = AIRFOIL_EXT) -> dict[str, tuple[int, int]]:
    """{absolute path: (modification time, size)} of the library's files with
    extension `ext` (.dat by default)."""
    out = {}
    try:
        with os.scandir(AIRFOIL_DIR) as it:
            for e in it:
                if e.name.lower().endswith(ext) and e.is_file():
                    st = e.stat()
                    out[os.path.normcase(e.path)] = (st.st_mtime_ns, st.st_size)
    except OSError:
        pass
    return out


def check_file(path: str) -> W.Airfoil:
    """Read an airfoil file the way the aircraft build does. Raises ValueError
    with a readable reason if it is missing or cannot be used."""
    return W.load_airfoil(path)


def describe(af: W.Airfoil) -> str:
    """Short summary for status messages, e.g. '159 points, t/c 12.0 %, sharp TE'."""
    xs = np.linspace(0.0, 1.0, 400)
    u = af.upper[np.argsort(af.upper[:, 0])]
    lo = af.lower[np.argsort(af.lower[:, 0])]
    t = float((np.interp(xs, u[:, 0], u[:, 1]) - np.interp(xs, lo[:, 0], lo[:, 1])).max())
    return (f"{len(af.upper) + len(af.lower) - 1} points, t/c {100 * t:.1f} %, "
            f"{'sharp' if af.sharp_te else 'blunt'} TE")


# =============================================================================
# 2. FINDING AND STARTING PYTHONFOIL
# =============================================================================
def is_pythonfoil_dir(folder: str | None) -> bool:
    """True for a pythonFoil folder (app/main.py and the src/pythonfoil package)."""
    return bool(folder) and os.path.isfile(os.path.join(folder, "app", "main.py")) \
        and os.path.isdir(os.path.join(folder, "src", "pythonfoil"))


def find_pythonfoil(preferred: str | None = None) -> str | None:
    """pythonFoil's folder: `preferred` (the remembered choice), the
    PYTHONFOIL_DIR environment variable, or a 'pythonFoil' folder inside or
    next to the program folder. None if there is none."""
    for folder in (preferred, os.environ.get(PYTHONFOIL_ENV),
                   os.path.join(APP_DIR, PYTHONFOIL_FOLDER),
                   os.path.join(os.path.dirname(APP_DIR), PYTHONFOIL_FOLDER)):
        if is_pythonfoil_dir(folder):
            return os.path.normpath(folder)
    return None


def pythonfoil_interpreter(root: str) -> list[str] | None:
    """Python to run pythonFoil with: its own environment (pythonFoil/.venv,
    which has PyQt5), otherwise a Python found on PATH - as run_pythonFoil.bat
    does. The Aircraft Designer's own Python is not used: it has no PyQt5 (and
    the packaged app has no Python at all)."""
    names = ("pythonw.exe", "python.exe") if _WIN else ("python3", "python")
    venv = os.path.join(root, ".venv", "Scripts" if _WIN else "bin")
    for name in names:
        exe = os.path.join(venv, name)
        if os.path.isfile(exe):
            return [exe]
    candidates = (["pyw", "-3"], ["pythonw"], ["py", "-3"], ["python"]) if _WIN \
        else (["python3"], ["python"])
    for cand in candidates:
        exe = shutil.which(cand[0])
        if exe and "windowsapps" not in exe.lower():       # skip the Microsoft Store stub
            return [exe, *cand[1:]]
    return None


def start_argument(airfoil_file: str, naca: str) -> str | None:
    """What pythonFoil should open first: the component's current airfoil file,
    else its NACA code (when pythonFoil accepts it: a 4-digit code with a
    camber digit needs a camber-location digit), else nothing (NACA 2412)."""
    if airfoil_file:
        full = resolve_airfoil(airfoil_file)
        return full if os.path.isfile(full) else None
    if len(naca) == 4 and naca.isdigit() and (naca[0] == "0" or naca[1] != "0"):
        return naca
    return None


@dataclass
class PythonFoilProcess:
    """A running pythonFoil window started by launch_pythonfoil()."""
    proc: subprocess.Popen
    command: list = field(default_factory=list)
    log_path: str = ""

    def running(self) -> bool:
        return self.proc.poll() is None

    def failure(self) -> str | None:
        """The error output if pythonFoil stopped with an error, else None."""
        code = self.proc.poll()
        if code in (None, 0):
            return None
        try:
            with open(self.log_path, errors="replace") as fh:
                lines = fh.read().strip().splitlines()
        except OSError:
            lines = []
        return "\n".join(lines[-12:]) or f"exit code {code}"


def bring_to_front(title: str = PYTHONFOIL_TITLE) -> bool:
    """Restore and activate pythonFoil's window (Windows). False if no such
    window is shown (yet). A window started from the Aircraft Designer would
    otherwise often open behind it."""
    if not _WIN:
        return False
    import ctypes
    import ctypes.wintypes as wt
    user32 = ctypes.windll.user32
    found = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def match(hwnd, _):
        n = user32.GetWindowTextLengthW(hwnd)
        if n == len(title) and user32.IsWindowVisible(hwnd):
            buf = ctypes.create_unicode_buffer(n + 1)
            user32.GetWindowTextW(hwnd, buf, n + 1)
            if buf.value == title:
                found.append(hwnd)
                return False                            # stop enumerating
        return True

    user32.EnumWindows(match, 0)
    if not found:
        return False
    if user32.IsIconic(found[0]):
        user32.ShowWindow(found[0], 9)                  # SW_RESTORE
    user32.SetForegroundWindow(found[0])
    return True


def launch_pythonfoil(root: str, start: str | None = None) -> PythonFoilProcess:
    """Start pythonFoil (non-blocking) in its own process, with the airfoil
    library as working folder. Raises RuntimeError if no Python is found and
    OSError if the process cannot be started."""
    interp = pythonfoil_interpreter(root)
    if interp is None:
        raise RuntimeError("No Python installation was found to run pythonFoil. Install "
                           "Python 3 and run pythonFoil's run_pythonFoil.bat once to set "
                           "up its packages (PyQt5, matplotlib, numpy).")
    cmd = [*interp, os.path.join(root, "app", "main.py")] + ([start] if start else [])
    env = {k: v for k, v in os.environ.items()
           if k not in ("PYTHONHOME", "PYTHONPATH", "VIRTUAL_ENV")}
    log_path = os.path.join(tempfile.gettempdir(), "aircraft_designer_pythonfoil.log")
    flags = subprocess.CREATE_NO_WINDOW if _WIN else 0
    if _WIN:                         # let pythonFoil's window come to the front
        try:
            import ctypes
            ctypes.windll.user32.AllowSetForegroundWindow(-1)      # ASFW_ANY
        except (AttributeError, OSError):
            pass
    with open(log_path, "w") as log:
        proc = subprocess.Popen(cmd, cwd=airfoil_dir(), env=env, stdin=subprocess.DEVNULL,
                                stdout=log, stderr=subprocess.STDOUT, creationflags=flags)
    return PythonFoilProcess(proc, cmd, log_path)
