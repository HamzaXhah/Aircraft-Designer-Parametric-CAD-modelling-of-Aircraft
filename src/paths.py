"""
Project folders, in one place
=============================

Source checkout                          Packaged app (build_exe.bat)
-------------------------------------    -------------------------------------------
<root>/src/          the .py modules     AircraftDesigner/_internal/   bundled code
<root>/configs/      aircraft_config     AircraftDesigner/             config next to the exe
<root>/output/       --plot previews,    AircraftDesigner/output/      exported images
                     exported images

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
