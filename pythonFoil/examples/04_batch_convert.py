"""Batch processing: open every coordinate file in a folder, re-panel, check the
geometry and export CAD files - with per-file error handling.

Usage:  python examples/04_batch_convert.py [input_folder] [output_folder]
(without arguments a demo input folder is generated first).
"""
import os
import sys

import pythonfoil as pf

HERE = os.path.dirname(os.path.abspath(__file__))
src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "output", "batch_in")
dst = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "output", "batch_out")
os.makedirs(dst, exist_ok=True)

if len(sys.argv) <= 1:                                   # demo input: a few files + one broken file
    os.makedirs(src, exist_ok=True)
    for code in ("0012", "2412", "23015", "16-309"):
        pf.naca(code, num_points=301).save(os.path.join(src, f"naca{code}.dat"))
    with open(os.path.join(src, "broken.dat"), "w") as fh:
        fh.write("not an airfoil\n1 2\nabc def\n")

ok, failed = 0, 0
for fname in sorted(os.listdir(src)):
    if os.path.splitext(fname)[1].lower() not in pf.OPEN_FORMATS:
        continue
    s = pf.Session(create_default=False)
    try:
        s.open_file(os.path.join(src, fname))            # "Open..."
        s.select_all().repanel(121)                      # "Number of Points" on all elements
        p = s.properties(0)
        if p.thickness < 5:
            print(f"  warning: {fname} is very thin ({p.thickness:.2f}%)")
        stem = os.path.splitext(fname)[0]
        s.save_file(os.path.join(dst, stem + ".dxf"), chord=300)
        s.save_file(os.path.join(dst, stem + ".igs"), chord=300)
        print(f"ok      {fname:14s} -> t/c {p.thickness:6.3f}%  f/c {p.camber:6.3f}%")
        ok += 1
    except pf.PythonFoilError as err:                    # any pythonFoil problem, with GUI's message
        print(f"failed  {fname:14s} -> {err}")
        failed += 1
print(f"{ok} converted, {failed} failed; output in {dst}")
