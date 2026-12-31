"""Reading and writing airfoil coordinates.

Supported formats
  read : .txt/.dat (Selig, Lednicer, JavaFoil multi-element), .xml (JavaFoil), .csv
  write: .txt (JavaFoil), .dat (Selig), .xml (JavaFoil), .csv, .dxf (R12), .igs/.iges
Multi-element airfoils are separated by a line "999.9 999.9" in text files.
"""
import datetime
import os
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from typing import List

import numpy as np

SEPARATOR = 999.0


from ..errors import AirfoilIOError  # noqa: E402  (re-exported for compatibility)


@dataclass
class Element:
    name: str
    x: np.ndarray
    y: np.ndarray

    def copy(self):
        return Element(self.name, np.array(self.x, float), np.array(self.y, float))


# ---------------------------------------------------------------------------
# Ordering
# ---------------------------------------------------------------------------
def to_selig(x, y):
    """Return the contour as trailing edge -> upper -> leading edge -> lower -> trailing edge."""
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    keep = np.concatenate([[True], (np.abs(np.diff(x)) > 1e-12) | (np.abs(np.diff(y)) > 1e-12)])
    x, y = x[keep], y[keep]          # drop repeated consecutive points
    if len(x) < 3:
        raise AirfoilIOError("An airfoil needs at least 3 distinct points.")
    # a closed loop that starts at the leading edge (LE -> ... -> LE): restart it at the trailing edge
    span = x.max() - x.min()
    if abs(x[0] - x.min()) < 1e-6 * max(span, 1e-12) and abs(x[-1] - x.min()) < 1e-6 * max(span, 1e-12):
        i_te = int(np.argmax(x))
        x = np.concatenate([x[i_te:-1], x[:i_te + 1]])
        y = np.concatenate([y[i_te:-1], y[:i_te + 1]])
    # the contour must run counter-clockwise (upper surface first)
    area = 0.5 * np.sum(x[:-1] * y[1:] - x[1:] * y[:-1]) + 0.5 * (x[-1] * y[0] - x[0] * y[-1])
    if area < 0:
        x, y = x[::-1], y[::-1]
    return x, y


# ---------------------------------------------------------------------------
# Parsing
# ---------------------------------------------------------------------------
_NUM = r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?"
_PAIR = re.compile(rf"^\s*({_NUM})\s*[,;\s]\s*({_NUM})\s*[,;]?\s*$")


def parse_text(text: str, default_name: str = "Airfoil") -> List[Element]:
    """Parse coordinate text (Selig, Lednicer or JavaFoil multi-element)."""
    if text is None or not text.strip():
        raise AirfoilIOError("No coordinates found.")
    lines = text.replace("\r", "").split("\n")
    name = default_name
    rows = []           # list of (x, y) or None for a blank line
    bad = []
    for ln, raw in enumerate(lines, 1):
        s = raw.strip()
        if not s:
            rows.append(None)
            continue
        m = _PAIR.match(s)
        if m:
            rows.append((float(m.group(1)), float(m.group(2))))
        elif s.startswith("#"):
            continue
        elif not any(r is not None for r in rows):
            name = s
        else:
            bad.append(f"line {ln}: '{s[:40]}'")
    if bad:
        raise AirfoilIOError("Could not read " + "; ".join(bad[:3]) + (" ..." if len(bad) > 3 else ""))
    pts = [r for r in rows if r is not None]
    if not pts:
        raise AirfoilIOError("No coordinate pairs found.")

    # Lednicer: first pair holds the point counts of the upper and lower surface
    nu, nl = pts[0]
    if nu >= 2 and nl >= 2 and nu == int(nu) and nl == int(nl) and int(nu) + int(nl) == len(pts) - 1:
        up = np.array(pts[1:1 + int(nu)])
        lo = np.array(pts[1 + int(nu):])
        x = np.concatenate([up[::-1, 0], lo[1:, 0] if np.allclose(up[0], lo[0]) else lo[:, 0]])
        y = np.concatenate([up[::-1, 1], lo[1:, 1] if np.allclose(up[0], lo[0]) else lo[:, 1]])
        return [Element(name, *to_selig(x, y))]

    elements, cur = [], []
    for p in pts:
        if p[0] >= SEPARATOR and p[1] >= SEPARATOR:
            if cur:
                elements.append(cur)
            cur = []
        else:
            cur.append(p)
    if cur:
        elements.append(cur)
    out = []
    for i, e in enumerate(elements):
        a = np.array(e, float)
        if len(a) < 3:
            raise AirfoilIOError(f"Element {i + 1} has fewer than 3 points.")
        if not np.isfinite(a).all():
            raise AirfoilIOError(f"Element {i + 1} contains invalid numbers.")
        nm = name if i == 0 else f"{name} ({i + 1})"
        out.append(Element(nm, *to_selig(a[:, 0], a[:, 1])))
    return out


def read_xml(path) -> List[Element]:
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError as e:
        raise AirfoilIOError(f"Invalid XML file: {e}")
    name = (root.findtext("name") or os.path.splitext(os.path.basename(path))[0]).strip()
    out = []
    for i, el in enumerate(root.iter("element")):
        pts = [(float(p.findtext("x")), float(p.findtext("y"))) for p in el.iter("point")]
        if len(pts) < 3:
            continue
        a = np.array(pts)
        nm = (el.findtext("name") or name).strip()
        out.append(Element(nm if i == 0 or nm != name else f"{name} ({i + 1})", *to_selig(a[:, 0], a[:, 1])))
    if not out:
        pts = [(float(p.findtext("x")), float(p.findtext("y"))) for p in root.iter("point")]
        if len(pts) < 3:
            raise AirfoilIOError("The XML file contains no airfoil points.")
        a = np.array(pts)
        out = [Element(name, *to_selig(a[:, 0], a[:, 1]))]
    return out


def read_csv(path) -> List[Element]:
    """CSV written by write_csv (element,x,y) or plain x,y columns."""
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        text = fh.read()
    lines = [l.strip() for l in text.replace("\r", "").split("\n") if l.strip()]
    if lines and lines[0].lower().replace(" ", "").startswith("element,x,y"):
        groups = {}
        for ln, l in enumerate(lines[1:], 2):
            parts = l.split(",")
            try:
                k, a, b = int(parts[0]), float(parts[1]), float(parts[2])
            except (ValueError, IndexError):
                raise AirfoilIOError(f"Could not read line {ln}: '{l[:40]}'")
            groups.setdefault(k, []).append((a, b))
        name = os.path.splitext(os.path.basename(path))[0]
        out = []
        for k in sorted(groups):
            a = np.array(groups[k])
            if len(a) < 3 or not np.isfinite(a).all():
                raise AirfoilIOError(f"Element {k} is invalid.")
            out.append(Element(name if k == 1 else f"{name} ({k})", *to_selig(a[:, 0], a[:, 1])))
        return out
    return parse_text(text, os.path.splitext(os.path.basename(path))[0])


def read_file(path) -> List[Element]:
    ext = os.path.splitext(path)[1].lower()
    if ext == ".xml":
        return read_xml(path)
    if ext == ".csv":
        return read_csv(path)
    if ext in (".txt", ".dat", ".cor", ""):
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            text = fh.read()
        return parse_text(text, os.path.splitext(os.path.basename(path))[0])
    raise AirfoilIOError(f"Unsupported file type '{ext}'. Use .txt, .dat, .csv or .xml.")


# ---------------------------------------------------------------------------
# Writing
# ---------------------------------------------------------------------------
def format_text(elements: List[Element], decimals: int = 8, with_name: bool = True) -> str:
    lines = [elements[0].name] if with_name and elements else []
    for i, e in enumerate(elements):
        if i > 0:
            lines.append(f"{999.9:.{decimals}f}\t{999.9:.{decimals}f}")
        lines += [f"{a:.{decimals}f}\t{b:.{decimals}f}" for a, b in zip(e.x, e.y)]
    return "\n".join(lines)


def write_txt(path, elements, decimals=8):
    with open(path, "w", encoding="utf-8", newline="\r\n") as fh:
        fh.write(format_text(elements, decimals) + "\n")


def write_dat(path, elements, decimals=6):
    """Selig .dat (single element: the first one)."""
    e = elements[0]
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(e.name + "\n")
        for a, b in zip(e.x, e.y):
            fh.write(f" {a:.{decimals}f}  {b:.{decimals}f}\n")


def write_csv(path, elements, decimals=8):
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("element,x,y\n")
        for i, e in enumerate(elements, 1):
            for a, b in zip(e.x, e.y):
                fh.write(f"{i},{a:.{decimals}f},{b:.{decimals}f}\n")


def write_xml(path, elements, decimals=9):
    from .ops import properties
    root = ET.Element("airfoil")
    ET.SubElement(root, "name").text = elements[0].name
    els = ET.SubElement(root, "elements")
    for e in elements:
        el = ET.SubElement(els, "element")
        ET.SubElement(el, "name").text = e.name
        pts = ET.SubElement(el, "points")
        for a, b in zip(e.x, e.y):
            p = ET.SubElement(pts, "point")
            ET.SubElement(p, "x").text = f"{a:.{decimals}f}"
            ET.SubElement(p, "y").text = f"{b:.{decimals}f}"
        try:
            pr = properties(e.x, e.y)
            props = ET.SubElement(el, "properties")
            c = ET.SubElement(props, "camber")
            ET.SubElement(c, "x").text = f"{pr.camber_loc / 100:.{decimals}f}"
            ET.SubElement(c, "y").text = f"{pr.camber / 100:.{decimals}f}"
            t = ET.SubElement(props, "thickness")
            ET.SubElement(t, "x").text = f"{pr.thickness_loc / 100:.{decimals}f}"
            ET.SubElement(t, "y").text = f"{pr.thickness / 100:.{decimals}f}"
        except Exception:
            pass
    ET.indent(root)
    with open(path, "wb") as fh:
        fh.write(b'<?xml version="1.0"?>\n')
        fh.write(ET.tostring(root, encoding="utf-8"))
        fh.write(b"\n")


def write_dxf(path, elements, chord=100.0, close_te=True):
    """AutoCAD R12 DXF: one closed POLYLINE per element, scaled to `chord` drawing units."""
    out = ["0", "SECTION", "2", "HEADER", "9", "$ACADVER", "1", "AC1009"]
    allx = np.concatenate([e.x for e in elements]) * chord
    ally = np.concatenate([e.y for e in elements]) * chord
    out += ["9", "$EXTMIN", "10", f"{allx.min():.6f}", "20", f"{ally.min():.6f}",
            "9", "$EXTMAX", "10", f"{allx.max():.6f}", "20", f"{ally.max():.6f}",
            "9", "$INSUNITS", "70", "4", "0", "ENDSEC",
            "0", "SECTION", "2", "ENTITIES"]
    for i, e in enumerate(elements):
        layer = f"AIRFOIL_{i + 1}"
        xs, ys = e.x * chord, e.y * chord
        coincident = np.allclose([xs[0], ys[0]], [xs[-1], ys[-1]], atol=1e-9 * chord)
        if coincident:
            xs, ys = xs[:-1], ys[:-1]   # sharp trailing edge: do not duplicate the point
        closed = coincident or close_te   # flag 1 joins the last vertex to the first
        out += ["0", "POLYLINE", "8", layer, "66", "1", "70", "1" if closed else "0",
                "10", "0.0", "20", "0.0", "30", "0.0"]
        for a, b in zip(xs, ys):
            out += ["0", "VERTEX", "8", layer, "10", f"{a:.6f}", "20", f"{b:.6f}", "30", "0.0"]
        out += ["0", "SEQEND", "8", layer]
    out += ["0", "ENDSEC", "0", "EOF"]
    with open(path, "w", encoding="ascii", newline="\r\n") as fh:
        fh.write("\n".join(out) + "\n")


# --- IGES ------------------------------------------------------------------
def _bspline_interp(pts, degree=3):
    """Global cubic B-spline interpolation (chord-length parameters, averaged knots).
    Returns (knots, control_points, params)."""
    n = len(pts)
    p = min(degree, n - 1)
    d = np.sqrt(((pts[1:] - pts[:-1]) ** 2).sum(1))
    d = np.maximum(d, 1e-15)
    u = np.concatenate([[0.0], np.cumsum(d)]) / d.sum()
    knots = np.concatenate([np.zeros(p + 1),
                            [u[j:j + p].mean() for j in range(1, n - p)],
                            np.ones(p + 1)])
    N = np.zeros((n, n))
    for k in range(n):
        N[k] = _basis_all(knots, p, u[k], n)
    ctrl = np.linalg.solve(N, pts)
    return knots, ctrl, u, p


def _basis_all(knots, p, t, n):
    """All n basis functions of degree p at parameter t."""
    if t >= knots[n]:
        out = np.zeros(n)
        out[-1] = 1.0
        return out
    N = np.array([1.0 if knots[i] <= t < knots[i + 1] else 0.0 for i in range(len(knots) - 1)])
    for k in range(1, p + 1):
        Nk = np.zeros(len(knots) - 1 - k)
        for i in range(len(Nk)):
            a = 0.0 if knots[i + k] == knots[i] else (t - knots[i]) / (knots[i + k] - knots[i]) * N[i]
            b = 0.0 if knots[i + k + 1] == knots[i + 1] else (knots[i + k + 1] - t) / (knots[i + k + 1] - knots[i + 1]) * N[i + 1]
            Nk[i] = a + b
        N = Nk
    return N[:n]


def bspline_eval(knots, ctrl, p, t):
    return _basis_all(knots, p, t, len(ctrl)) @ ctrl


def _iges_real(v):
    s = f"{v:.10E}"
    return s


def write_iges(path, elements, chord=100.0, author="pythonFoil"):
    """IGES 5.3 file with one interpolating cubic B-spline curve (entity 126)
    per element, plus a straight line (entity 110) closing an open trailing edge.
    Units: millimetres, the chord is scaled to `chord`."""
    entities = []   # (type, parameter string)
    for e in elements:
        pts = np.column_stack([e.x * chord, e.y * chord, np.zeros(len(e.x))])
        keep = np.concatenate([[True], np.sqrt(((pts[1:] - pts[:-1]) ** 2).sum(1)) > 1e-12])
        pts = pts[keep]
        knots, ctrl, _, p = _bspline_interp(pts)
        K = len(ctrl) - 1
        params = [126, K, p, 1 if np.allclose(pts[0], pts[-1]) else 0, 0, 1, 0]
        params += list(knots) + [1.0] * len(ctrl)
        for c in ctrl:
            params += list(c)
        params += [0.0, 1.0, 0.0, 0.0, 1.0]
        entities.append((126, params))
        if not np.allclose(pts[0], pts[-1]):
            entities.append((110, [110, *pts[-1], *pts[0]]))

    def fmt_param(v):
        return str(v) if isinstance(v, int) else _iges_real(v)

    # Parameter section lines (64 columns of data, col 65-72 DE pointer, 73-80 sequence)
    p_lines, d_lines = [], []
    p_seq = 1
    for idx, (etype, params) in enumerate(entities):
        de = 2 * idx + 1
        tokens = [fmt_param(v) for v in params]
        text_lines, cur = [], ""
        for j, tk in enumerate(tokens):
            tk = tk + (";" if j == len(tokens) - 1 else ",")
            if len(cur) + len(tk) > 64:
                text_lines.append(cur)
                cur = ""
            cur += tk
        text_lines.append(cur)
        start = p_seq
        for tl in text_lines:
            p_lines.append(f"{tl:<64}{de:>8}P{p_seq:>7}")
            p_seq += 1
        count = len(text_lines)
        form = 0
        d_lines.append(f"{etype:>8}{start:>8}{0:>8}{0:>8}{0:>8}{0:>8}{0:>8}{0:>8}{'00000000':>8}D{de:>7}")
        d_lines.append(f"{etype:>8}{0:>8}{0:>8}{count:>8}{form:>8}{'':>8}{'':>8}{'':>8}{0:>8}D{de + 1:>7}")

    s_lines = [f"{'pythonFoil airfoil export (IGES 5.3)':<72}S{1:>7}"]
    now = datetime.datetime.now().strftime("%Y%m%d.%H%M%S")
    name = os.path.basename(path)
    maxc = max(1.0, float(np.max(np.abs(np.concatenate([np.concatenate([e.x, e.y]) for e in elements])))) * chord)
    g = [",", ";", f"{len(name)}H{name}", "9HpythonFoil", "3H1.0", "32", "38", "6", "308", "15",
         f"{len(name)}H{name}", "1.0", "2", "2HMM", "1", "0.01", f"15H{now}", "1.0E-06",
         _iges_real(maxc), f"{len(author)}H{author}", "0H", "11", "0", f"15H{now}"]
    g_text = "1H,,1H;," + ",".join(g[2:]) + ";"
    g_lines = [f"{g_text[i:i + 72]:<72}G{n + 1:>7}" for n, i in enumerate(range(0, len(g_text), 72))]
    t_line = f"S{len(s_lines):>7}G{len(g_lines):>7}D{len(d_lines):>7}P{len(p_lines):>7}{'':<40}T{1:>7}"
    with open(path, "w", encoding="ascii", newline="\r\n") as fh:
        fh.write("\n".join(s_lines + g_lines + d_lines + p_lines + [t_line]) + "\n")


def read_iges_bsplines(path):
    """Minimal reader for the B-spline curves written by write_iges (used for verification)."""
    with open(path, "r", encoding="ascii") as fh:
        lines = fh.read().splitlines()
    pdata = {}
    for ln in lines:
        if len(ln) >= 73 and ln[72] == "P":
            de = int(ln[64:72])
            pdata.setdefault(de, "")
            pdata[de] += ln[:64].strip()
    curves = []
    for de, txt in sorted(pdata.items()):
        vals = txt.rstrip(";").split(",")
        if vals[0] != "126":
            continue
        K, M = int(vals[1]), int(vals[2])
        nk = K + M + 2
        knots = np.array(vals[7:7 + nk], float)
        w0 = 7 + nk
        ctrl = np.array(vals[w0 + K + 1:w0 + K + 1 + 3 * (K + 1)], float).reshape(-1, 3)
        curves.append((knots, ctrl, M))
    return curves


SAVE_FORMATS = (".txt", ".dat", ".csv", ".xml", ".dxf", ".igs", ".iges")
OPEN_FORMATS = (".txt", ".dat", ".cor", ".csv", ".xml")


def save_file(path, elements, decimals=8, chord=100.0, fmt=None):
    """Write `elements` to `path`. The format follows the file extension unless
    `fmt` (e.g. "dat" or ".dxf") is given."""
    if not elements:
        raise AirfoilIOError("There is no airfoil to save.")
    ext = os.path.splitext(path)[1].lower() if fmt is None else "." + str(fmt).lower().lstrip(".")
    if ext == ".txt":
        write_txt(path, elements, decimals)
    elif ext == ".dat":
        write_dat(path, elements, min(decimals, 10))
    elif ext == ".csv":
        write_csv(path, elements, decimals)
    elif ext == ".xml":
        write_xml(path, elements)
    elif ext == ".dxf":
        write_dxf(path, elements, chord)
    elif ext in (".igs", ".iges"):
        write_iges(path, elements, chord)
    else:
        raise AirfoilIOError(f"Unsupported file type '{ext}'. Use .txt, .dat, .csv, .xml, .dxf or .igs.")
