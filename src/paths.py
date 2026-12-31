"""
Project folders, in one place
=============================

Source checkout                          Packaged app (build_exe.bat)
-------------------------------------    -------------------------------------------
<root>/src/          the .py modules     AircraftDesigner/_internal/   bundled code
<root>/configs/      aircraft_config     AircraftDesigner/             config next to the exe
<root>/output/       --plot previews,    AircraftDesigner/output/      exported images,
                     exported images,                                 STEP files
                     STEP files
<root>/Airfoils/     airfoil .dat files  AircraftDesigner/Airfoils/    airfoil .dat files
                     (pythonFoil saves
                     there)

APP_DIR is the project root (or the folder holding AircraftDesigner.exe).
"""

from __future__ import annotations

import os
import sys

FROZEN = bool(getattr(sys, "frozen", False))
SRC_DIR = os.path.dirname(os.path.abspath(__file__))
APP_DIR = os.path.dirname(sys.executable) if FROZEN else os.path.dirname(SRC_DIR)
CONFIG_DIR = APP_DIR if FROZEN else os.path.join(APP_DIR, "configs")
OUTPUT_DIR = os.path.join(APP_DIR, "output")
AIRFOIL_DIR_NAME = "Airfoils"
AIRFOIL_DIR = os.path.join(APP_DIR, AIRFOIL_DIR_NAME)
CONFIG_NAME = "aircraft_config.json"


def _default_config() -> str:
    path = os.path.join(CONFIG_DIR, CONFIG_NAME)
    if FROZEN and not os.path.exists(path):         # fall back to the bundled copy
        bundled = os.path.join(getattr(sys, "_MEIPASS", APP_DIR), CONFIG_NAME)
        if os.path.exists(bundled):
            return bundled
    return path


DEFAULT_CONFIG = _default_config()


def output_path(name: str = "") -> str:
    """Path inside the output folder (created on first use)."""
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    return os.path.join(OUTPUT_DIR, name) if name else OUTPUT_DIR


def airfoil_dir() -> str:
    """The airfoil library folder (created on first use)."""
    os.makedirs(AIRFOIL_DIR, exist_ok=True)
    return AIRFOIL_DIR


def resolve_airfoil(path: str) -> str:
    """Absolute path of an airfoil file as written in a configuration.

    Absolute paths are kept. A relative path is taken from the current folder
    if the file is there (as before), otherwise from the program folder - so
    'Airfoils/sd7062.dat' works whatever folder a build is started from."""
    if not path or os.path.isabs(path):
        return path
    here = os.path.abspath(path)
    return here if os.path.exists(here) else os.path.join(APP_DIR, path)


def portable_airfoil(path: str) -> str:
    """How to store an airfoil path in a configuration: 'Airfoils/<name>.dat'
    for a file in the library folder (so configurations move with the program
    folder), otherwise the absolute path."""
    if not path:
        return path
    full = os.path.abspath(resolve_airfoil(path))
    if os.path.normcase(os.path.dirname(full)) == os.path.normcase(AIRFOIL_DIR):
        return f"{AIRFOIL_DIR_NAME}/{os.path.basename(full)}"
    return full


STEP_EXTS = (".step", ".stp")


def step_path(step_arg: str | None, save_path: str | None, default_name: str) -> str | None:
    """Where to write the STEP copy of a part, or None if none was asked for.

    step_arg is the value of --step: None = no STEP file, "" = a STEP file next
    to the saved part (same name, .step) or output/<default_name>.step if the
    part is not saved, anything else = that path. The extension is set to .step
    unless the path already ends in .step or .stp."""
    if step_arg is None:
        return None
    path = os.path.abspath(step_arg or save_path or output_path(default_name))
    root, ext = os.path.splitext(path)
    return path if ext.lower() in STEP_EXTS else root + STEP_EXTS[0]
