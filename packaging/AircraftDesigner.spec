# PyInstaller spec for the Aircraft Designer - build it with packaging\build_exe.bat.
#
# One-folder build (dist\AircraftDesigner\): AircraftDesigner.exe plus an
# _internal folder with Python and every library, so the target PC needs no
# Python installation. The same exe also runs the CAD builds
# (AircraftDesigner.exe --run aircraft_sw ..., see aircraft_sw.script_command).
#
# This file lives in packaging\; every path below is taken from the project root.

import os

from PyInstaller.utils.hooks import collect_data_files

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))
SRC = os.path.join(ROOT, "src")

hiddenimports = [
    # imported inside functions, so PyInstaller cannot see them
    "catia_builder",
    "win32com",
    "win32com.client",
    "win32com.client.dynamic",
    "win32com.client.gencache",
    "pythoncom",
    "pywintypes",
    "winreg",
    "matplotlib.backends.backend_tkagg",
    "matplotlib.backends.backend_agg",
]

a = Analysis(
    [os.path.join(SRC, "aircraft_gui.py")],
    pathex=[SRC],
    binaries=[],
    # the default configuration is also bundled, as a fallback for the copy
    # next to the exe; customtkinter needs its theme and font files
    datas=[(os.path.join(ROOT, "configs", "aircraft_config.json"), ".")]
          + collect_data_files("customtkinter"),
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["pytest", "IPython", "jupyter", "notebook", "PyQt5", "PyQt6",
              "PySide2", "PySide6", "wx"],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="AircraftDesigner",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,              # UPX-packed files are often flagged by antivirus
    console=False,          # GUI app: no console window
    disable_windowed_traceback=False,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="AircraftDesigner",
)
