"""Command-line interface: ``pythonfoil <command> ...`` (or ``python -m pythonfoil``).

Commands::

    pythonfoil families                              list generator families
    pythonfoil create 2412 [-n 161] [--closed-te] [-o naca2412.dat]
    pythonfoil info 2412 | file.dat [--json]         thickness / camber read-out
    pythonfoil convert in.dat out.dxf [--chord 250] [--points 121]
    pythonfoil modify 2412 thickness=15 flap=25,10 rotate=5 -o out.txt
    pythonfoil plot 23012 -o 23012.png [--mode modify]
    pythonfoil gui [2412 | file.dat] [--screenshot shot.png]

A SOURCE is either an existing coordinate file or a NACA code.
Modify operations (applied in the given order to all elements):
    name=TEXT  points=N  thickness=T  camber=F  scale=PCT  flap=CHORD,DEG  te_gap=G
    pivot=X,Y  rotate=DEG  translate=DX,DY  flip  smooth=F  duplicate  select=I[,J]
"""
import argparse
import json
import os
import sys

from . import __version__
from .errors import PythonFoilError
from .session import Session


def _session(source, num_points=None, closed_te=False):
    if os.path.exists(source):
        return Session(source)
    kw = {}
    if num_points is not None:
        kw["num_points"] = num_points
    if closed_te:
        kw["closed_te"] = True
    return Session(create_default=False).create_airfoil(source, **kw)


def _floats(text, n, op):
    parts = [p for p in text.replace(";", ",").split(",") if p.strip()]
    if len(parts) != n:
        raise PythonFoilError(f"'{op}' needs {n} comma-separated value(s).")
    return parts


def apply_operation(s: Session, op: str) -> None:
    """Apply one ``name=value`` modify operation to a session (used by ``modify``)."""
    name, _, value = op.partition("=")
    name = name.strip().lower().replace("-", "_")
    if name == "name":
        s.rename(value)
    elif name in ("points", "repanel", "num_points"):
        s.repanel(value)
    elif name == "thickness":
        s.set_thickness(value)
    elif name == "camber":
        s.set_camber(value)
    elif name == "scale":
        s.scale(value)
    elif name == "flap":
        s.flap(*_floats(value, 2, name))
    elif name in ("te_gap", "gap"):
        s.set_te_gap(value)
    elif name == "pivot":
        s.set_pivot(*_floats(value, 2, name))
    elif name == "rotate":
        s.rotate(value)
    elif name == "translate":
        s.translate(*_floats(value, 2, name))
    elif name in ("flip", "flip_y"):
        s.flip_y()
    elif name == "smooth":
        s.smooth(value)
    elif name == "duplicate":
        s.duplicate()
    elif name == "select":
        s.select([int(v) for v in value.replace(";", ",").split(",") if v.strip()])
    elif name == "select_all":
        s.select_all()
    else:
        raise PythonFoilError(f"Unknown operation '{name}'.")


def _props_dict(af):
    p = af.properties()
    return {"name": af.name, "points": len(af), "thickness": p.thickness, "thickness_loc": p.thickness_loc,
            "camber": p.camber, "camber_loc": p.camber_loc, "chord": p.chord, "te_gap": af.te_gap,
            "leading_edge": list(af.leading_edge)}


def build_parser():
    p = argparse.ArgumentParser(prog="pythonfoil", description="pythonFoil airfoil geometry tool")
    p.add_argument("--version", action="version", version=f"pythonfoil {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    sub.add_parser("families", help="list generator families")

    c = sub.add_parser("create", help="generate a NACA airfoil")
    c.add_argument("code")
    c.add_argument("-n", "--points", type=int, default=None, help="number of points (11..2001)")
    c.add_argument("--closed-te", action="store_true", help="close the trailing edge")
    c.add_argument("-o", "--output", help="output file (.txt .dat .csv .xml .dxf .igs); stdout if omitted")
    c.add_argument("--chord", type=float, default=100.0, help="chord for .dxf/.igs [mm]")
    c.add_argument("--decimals", type=int, default=8)

    i = sub.add_parser("info", help="thickness and camber of an airfoil")
    i.add_argument("source")
    i.add_argument("--json", action="store_true")

    v = sub.add_parser("convert", help="convert between file formats")
    v.add_argument("input")
    v.add_argument("output")
    v.add_argument("--chord", type=float, default=100.0)
    v.add_argument("--decimals", type=int, default=8)
    v.add_argument("--points", type=int, help="re-panel to this number of points first")

    m = sub.add_parser("modify", help="apply modify operations and save")
    m.add_argument("source")
    m.add_argument("operations", nargs="*", help="e.g. thickness=15 flap=25,10 rotate=5")
    m.add_argument("-o", "--output", required=True)
    m.add_argument("--chord", type=float, default=100.0)
    m.add_argument("--decimals", type=int, default=8)

    pl = sub.add_parser("plot", help="save a picture of the airfoil")
    pl.add_argument("source")
    pl.add_argument("-o", "--output", required=True, help=".png, .svg, .pdf ...")
    pl.add_argument("--mode", choices=("geometry", "modify"), default="geometry")
    pl.add_argument("--dpi", type=int, default=150)

    g = sub.add_parser("gui", help="open the graphical interface")
    g.add_argument("airfoil", nargs="?")
    g.add_argument("--screenshot")
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "families":
            from .families import list_families
            for f in list_families():
                print(f"{f.key:9s} {f.label:40s} example {f.example}")
        elif args.command == "create":
            s = _session(args.code, args.points, args.closed_te)
            if args.output:
                s.save_file(args.output, chord=args.chord, decimals=args.decimals)
                print(s.message.text)
            else:
                s.decimals = args.decimals
                print(s.copy_text(to_clipboard=False))
        elif args.command == "info":
            s = _session(args.source)
            rows = [_props_dict(e) for e in s.elements]
            if args.json:
                print(json.dumps(rows if len(rows) > 1 else rows[0], indent=1))
            else:
                for r in rows:
                    print(f"{r['name']}: {r['points']} points, t/c = {r['thickness']:.4f}% @ {r['thickness_loc']:.3f}%, "
                          f"f/c = {r['camber']:.4f}% @ {r['camber_loc']:.3f}%, TE gap = {r['te_gap']:.4f}%")
        elif args.command == "convert":
            s = Session(args.input)
            if args.points:
                s.select_all().repanel(args.points)
            s.save_file(args.output, chord=args.chord, decimals=args.decimals)
            print(s.message.text)
        elif args.command == "modify":
            s = _session(args.source)
            s.select_all()
            for op in args.operations:
                apply_operation(s, op)
                print(s.message.text)
            s.save_file(args.output, chord=args.chord, decimals=args.decimals)
            print(s.message.text)
        elif args.command == "plot":
            s = _session(args.source)
            s.save_image(args.output, mode=args.mode, dpi=args.dpi)
            print(s.message.text)
        elif args.command == "gui":
            from .gui import main as gui_main
            argv2 = ([args.airfoil] if args.airfoil else []) + (["--screenshot", args.screenshot] if args.screenshot else [])
            return gui_main(argv2)
    except PythonFoilError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
