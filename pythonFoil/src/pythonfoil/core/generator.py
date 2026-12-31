"""Airfoil geometry generators (NACA 4-digit, modified 4-digit, 5-digit,
reflexed 5-digit and 16-series).

All generators return coordinates in the JavaFoil / Selig order:
trailing edge -> upper surface -> leading edge -> lower surface -> trailing edge,
with a single leading-edge point and cosine spacing towards both ends.
"""
import re
import math
from dataclasses import dataclass, field
from typing import Tuple

import numpy as np

_trapz = getattr(np, "trapezoid", None) or np.trapz

# ---------------------------------------------------------------------------
# Families
# ---------------------------------------------------------------------------
FAMILY_4 = "naca4"
FAMILY_4MOD = "naca4mod"
FAMILY_5 = "naca5"
FAMILY_5R = "naca5r"
FAMILY_16 = "naca16"

FAMILY_LABELS = {
    FAMILY_4: "NACA 4-digit (e.g. 2412)",
    FAMILY_4MOD: "NACA 4-digit, modified (e.g. 0012-74)",
    FAMILY_5: "NACA 5-digit (e.g. 23012)",
    FAMILY_5R: "NACA 5-digit (reflexed e.g. 23112)",
    FAMILY_16: "NACA 16-series (e.g. 16-412)",
}
FAMILY_ORDER = [FAMILY_4, FAMILY_4MOD, FAMILY_5, FAMILY_5R, FAMILY_16]

FAMILY_EXAMPLES = {
    FAMILY_4: "2412",
    FAMILY_4MOD: "0012-74",
    FAMILY_5: "23012",
    FAMILY_5R: "23112",
    FAMILY_16: "16-412",
}

FAMILY_DESCRIPTIONS = {
    FAMILY_4: "Two parabolic camber-line arcs; maximum thickness fixed at 30% chord.",
    FAMILY_4MOD: "4-digit section with variable leading-edge radius and thickness location.",
    FAMILY_5: "Cubic camber line followed by a straight line; set by design Cl.",
    FAMILY_5R: "A modification with reflexed camber line (low pitching moment).",
    FAMILY_16: "NACA 16-series: a=1.0 camber line, thickness and camber fixed at 50% chord.",
}

# Limits used for validation
T_MIN, T_MAX = 0.5, 50.0          # thickness t/c [%]
F_MAX = 9.5                       # 4-digit camber f/c [%]
CL_MIN, CL_MAX = -1.5, 1.5        # design lift coefficient
N_MIN, N_MAX = 11, 2001           # number of points

LE_RADIUS_FACTOR = 1.1019         # r/c = 1.1019 (t/c)^2 for the plain 4-digit section


from ..errors import AirfoilError  # noqa: E402  (re-exported for compatibility)


@dataclass
class AirfoilParams:
    family: str = FAMILY_4
    thickness: float = 12.0       # t/c [%]
    thickness_loc: float = 30.0   # x_t/c [%]
    camber: float = 2.0           # f/c [%] (4-digit families)
    design_cl: float = 0.3        # design Cl (5-digit, 16-series)
    camber_loc: float = 40.0      # x_f/c [%]
    le_index: float = 6.0         # leading-edge radius index I (modified 4-digit)
    closed_te: bool = False
    num_points: int = 201


# ---------------------------------------------------------------------------
# Point distribution
# ---------------------------------------------------------------------------
def cosine_stations(num_points: int) -> np.ndarray:
    """Chord stations for one surface so that the closed contour has
    `num_points` points (rounded up to an odd number, as JavaFoil does)."""
    n_side = int(num_points) // 2 + 1
    beta = np.linspace(0.0, np.pi, n_side)
    x = 0.5 * (1.0 - np.cos(beta))
    x[0], x[-1] = 0.0, 1.0
    return x


def assemble(x, yc, dyc, yt) -> Tuple[np.ndarray, np.ndarray]:
    """Erect the thickness perpendicular to the camber line and return a
    Selig-ordered contour with a single leading-edge point."""
    theta = np.arctan(dyc)
    xu = x - yt * np.sin(theta)
    yu = yc + yt * np.cos(theta)
    xl = x + yt * np.sin(theta)
    yl = yc - yt * np.cos(theta)
    X = np.concatenate([xu[::-1], xl[1:]])
    Y = np.concatenate([yu[::-1], yl[1:]])
    return X, Y


# ---------------------------------------------------------------------------
# Thickness distributions
# ---------------------------------------------------------------------------
def thickness_naca4(x, t):
    """Half thickness of the NACA 4-digit section (t as fraction)."""
    return 5.0 * t * (0.2969 * np.sqrt(x) - 0.1260 * x - 0.3516 * x ** 2
                      + 0.2843 * x ** 3 - 0.1015 * x ** 4)


def thickness_naca4_modified(x, t, le_index, m):
    """Half thickness of the modified 4-digit section (NASA TM-4741).

    t        thickness as fraction
    le_index leading-edge radius index I (6 = normal 4-digit radius, 0 = sharp)
    m        chordwise position of maximum thickness as fraction (0.2 .. 0.6)
    """
    if not 0.1 <= m <= 0.9:
        raise AirfoilError("Thickness location must be between 10% and 90% chord.")
    # Aft part: y = d0 + d1 (1-x) + d2 (1-x)^2 + d3 (1-x)^3, with the trailing-edge
    # slope d1 from TM-4741 and value 0.1 / zero slope at the maximum (x = m).
    d0 = 0.002
    d1 = 0.1 * (2.24 - 5.42 * m + 12.3 * m ** 2) / (1.0 - 0.878 * m)
    c = 1.0 - m
    d2, d3 = np.linalg.solve(np.array([[c ** 2, c ** 3], [2 * c, 3 * c ** 2]]),
                             np.array([0.1 - d0 - d1 * c, -d1]))
    # Forward part: y = a0 sqrt(x) + a1 x + a2 x^2 + a3 x^3, with a0 from the
    # leading-edge index and value, slope and curvature matched at x = m.
    a0 = 0.296904 * le_index / 6.0
    curv = 2.0 * d2 + 6.0 * d3 * c                      # y'' of the aft part at x = m
    A = np.array([[m, m ** 2, m ** 3],
                  [1.0, 2 * m, 3 * m ** 2],
                  [0.0, 2.0, 6 * m]])
    b = np.array([0.1 - a0 * math.sqrt(m),
                  -0.5 * a0 / math.sqrt(m),
                  curv + 0.25 * a0 * m ** -1.5])
    a1, a2, a3 = np.linalg.solve(A, b)
    y = np.empty_like(x)
    f = x <= m
    xf = x[f]
    y[f] = a0 * np.sqrt(xf) + a1 * xf + a2 * xf ** 2 + a3 * xf ** 3
    r = 1.0 - x[~f]
    y[~f] = d0 + d1 * r + d2 * r ** 2 + d3 * r ** 3
    return y * (t / 0.2)


# ---------------------------------------------------------------------------
# Camber lines
# ---------------------------------------------------------------------------
def camber_naca4(x, m, p):
    """NACA 4-digit camber line, m and p as fractions."""
    yc = np.zeros_like(x)
    dy = np.zeros_like(x)
    if m == 0.0:
        return yc, dy
    if not 0.0 < p < 1.0:
        raise AirfoilError("Camber location must be between 0% and 100% chord when camber is non-zero.")
    f = x < p
    yc[f] = m / p ** 2 * (2 * p * x[f] - x[f] ** 2)
    dy[f] = 2 * m / p ** 2 * (p - x[f])
    b = ~f
    yc[b] = m / (1 - p) ** 2 * ((1 - 2 * p) + 2 * p * x[b] - x[b] ** 2)
    dy[b] = 2 * m / (1 - p) ** 2 * (p - x[b])
    return yc, dy


def _glauert_A(dy_func, k):
    """Fourier coefficient A_k of a camber-line slope (thin airfoil theory)."""
    th = np.linspace(0.0, np.pi, 4001)
    xs = 0.5 * (1.0 - np.cos(th))
    return 2.0 / np.pi * _trapz(dy_func(xs) * np.cos(k * th), th)


def _cubic_5digit(r, k21):
    """Slope / ordinate functions of the 5-digit camber line with k1 = 1."""
    def yc(x):
        x = np.asarray(x, dtype=float)
        out = np.empty_like(x)
        f = x < r
        out[f] = ((x[f] - r) ** 3 - k21 * (1 - r) ** 3 * x[f] - r ** 3 * x[f] + r ** 3) / 6.0
        out[~f] = (k21 * (x[~f] - r) ** 3 - k21 * (1 - r) ** 3 * x[~f] - r ** 3 * x[~f] + r ** 3) / 6.0
        return out

    def dy(x):
        x = np.asarray(x, dtype=float)
        out = np.empty_like(x)
        f = x < r
        out[f] = (3 * (x[f] - r) ** 2 - k21 * (1 - r) ** 3 - r ** 3) / 6.0
        out[~f] = (3 * k21 * (x[~f] - r) ** 2 - k21 * (1 - r) ** 3 - r ** 3) / 6.0
        return out
    return yc, dy


def _bisect(fun, a, b, tol=1e-12):
    fa = fun(a)
    fb = fun(b)
    if fa * fb > 0:
        raise AirfoilError("No valid camber line for these parameters.")
    for _ in range(200):
        c = 0.5 * (a + b)
        fc = fun(c)
        if fa * fc <= 0:
            b, fb = c, fc
        else:
            a, fa = c, fc
        if b - a < tol:
            break
    return 0.5 * (a + b)


# xf -> (r, k1 for Cl = 0.3, k2/k1)
_TABLE_5 = {0.05: (0.0580, 361.400, 0.0), 0.10: (0.1260, 51.640, 0.0), 0.15: (0.2025, 15.957, 0.0),
            0.20: (0.2900, 6.643, 0.0), 0.25: (0.3910, 3.230, 0.0)}
_TABLE_5R = {0.10: (0.1300, 51.990, 0.000764), 0.15: (0.2170, 15.793, 0.00677),
             0.20: (0.3180, 6.520, 0.0303), 0.25: (0.4410, 3.191, 0.1355)}


def naca5_constants(cl, xf, reflexed=False):
    """Return (r, k1, k2/k1) of the NACA 5-digit camber line for a design
    lift coefficient `cl` and position of maximum camber `xf` (fraction).

    Standard series (Cl = 0.3, xf = 0.15) gives r = 0.2025, k1 = 15.957;
    reflexed series gives r = 0.2170, k1 = 15.793, k2/k1 = 0.00677.
    """
    if not 0.0 < xf < 0.5:
        raise AirfoilError("5-digit camber location must be between 0% and 50% chord.")
    # Standard positions use the published constants (Abbott & von Doenhoff,
    # NASA TM-4741); these are defined for Cl = 0.3 and scale linearly.
    table = _TABLE_5R if reflexed else _TABLE_5
    for xf_tab, (r_tab, k1_tab, k21_tab) in table.items():
        if abs(xf - xf_tab) < 1e-9:
            return r_tab, k1_tab * cl / 0.3, k21_tab
    if not reflexed:
        # maximum camber where the cubic has zero slope: xf = r (1 - sqrt(r/3))
        r = _bisect(lambda r: r * (1 - math.sqrt(r / 3.0)) - xf, 1e-6, 1.0)
        k21 = 0.0
    else:
        def k21_of(r):
            return (3 * (r - xf) ** 2 - r ** 3) / (1 - r) ** 3

        def cm(r):
            _, dy = _cubic_5digit(r, k21_of(r))
            return _glauert_A(dy, 1) - _glauert_A(dy, 2)  # Cm_c/4 = pi/4 (A2 - A1)
        r = _bisect(cm, xf + 1e-6, min(0.999, 3 * xf))
        k21 = k21_of(r)
    _, dy = _cubic_5digit(r, k21)
    cl_unit = math.pi * _glauert_A(dy, 1)       # ideal-angle lift for k1 = 1
    k1 = cl / cl_unit if cl != 0 else 0.0
    return r, k1, k21


def camber_naca5(x, cl, xf, reflexed=False):
    if cl == 0.0:
        return np.zeros_like(x), np.zeros_like(x)
    r, k1, k21 = naca5_constants(cl, xf, reflexed)
    ycf, dyf = _cubic_5digit(r, k21)
    return k1 * ycf(x), k1 * dyf(x)


def camber_a1(x, cl):
    """NACA a = 1.0 (uniform load) mean line."""
    if cl == 0.0:
        return np.zeros_like(x), np.zeros_like(x)
    xe = np.clip(x, 1e-12, 1 - 1e-12)
    g = -cl / (4 * np.pi)
    yc = g * ((1 - xe) * np.log(1 - xe) + xe * np.log(xe))
    dy = g * (np.log(xe) - np.log(1 - xe))
    yc[(x <= 0) | (x >= 1)] = 0.0
    return yc, dy


# ---------------------------------------------------------------------------
# Generator front end
# ---------------------------------------------------------------------------
def validate(p: AirfoilParams):
    if p.family not in FAMILY_LABELS:
        raise AirfoilError(f"Unknown airfoil family: {p.family}")
    if not T_MIN <= p.thickness <= T_MAX:
        raise AirfoilError(f"Thickness must be between {T_MIN}% and {T_MAX}% chord.")
    if not N_MIN <= int(p.num_points) <= N_MAX:
        raise AirfoilError(f"Number of points must be between {N_MIN} and {N_MAX}.")
    if p.family in (FAMILY_4, FAMILY_4MOD):
        if not 0.0 <= p.camber <= F_MAX:
            raise AirfoilError(f"Camber must be between 0% and {F_MAX}% chord.")
        if p.camber > 0 and not 5.0 <= p.camber_loc <= 95.0:
            raise AirfoilError("Camber location must be between 5% and 95% chord.")
    if p.family == FAMILY_4MOD:
        if not 10.0 <= p.thickness_loc <= 90.0:
            raise AirfoilError("Thickness location must be between 10% and 90% chord.")
        if not 0.0 <= p.le_index <= 9.0:
            raise AirfoilError("Leading-edge radius index must be between 0 and 9.")
    if p.family in (FAMILY_5, FAMILY_5R, FAMILY_16):
        if not CL_MIN <= p.design_cl <= CL_MAX:
            raise AirfoilError(f"Design lift coefficient must be between {CL_MIN} and {CL_MAX}.")
    if p.family in (FAMILY_5, FAMILY_5R):
        if not 2.5 <= p.camber_loc <= 40.0:
            raise AirfoilError("5-digit camber location must be between 2.5% and 40% chord.")


def generate(p: AirfoilParams) -> Tuple[np.ndarray, np.ndarray]:
    validate(p)
    x = cosine_stations(p.num_points)
    t = p.thickness / 100.0
    if p.family == FAMILY_4:
        yc, dy = camber_naca4(x, p.camber / 100.0, p.camber_loc / 100.0)
        yt = thickness_naca4(x, t)
    elif p.family == FAMILY_4MOD:
        yc, dy = camber_naca4(x, p.camber / 100.0, p.camber_loc / 100.0)
        yt = thickness_naca4_modified(x, t, p.le_index, p.thickness_loc / 100.0)
    elif p.family in (FAMILY_5, FAMILY_5R):
        yc, dy = camber_naca5(x, p.design_cl, p.camber_loc / 100.0, p.family == FAMILY_5R)
        yt = thickness_naca4(x, t)
    elif p.family == FAMILY_16:
        yc, dy = camber_a1(x, p.design_cl)
        yt = thickness_naca4_modified(x, t, 4.0, 0.5)
    else:  # pragma: no cover - validate() guards this
        raise AirfoilError(p.family)
    if p.closed_te:
        # JavaFoil closes the section by removing the trailing-edge thickness
        # linearly along the chord: yt_closed(x) = yt(x) - x * yt(1).
        yt = yt - x * yt[-1]
    X, Y = assemble(x, yc, dy, yt)
    if not (np.isfinite(X).all() and np.isfinite(Y).all()):
        raise AirfoilError("Geometry could not be computed for these parameters.")
    return X, Y


def airfoil_name(p: AirfoilParams) -> str:
    t = int(round(p.thickness))
    f = int(round(p.camber))
    xf = int(round(p.camber_loc / 10.0)) if f > 0 else 0
    if p.family == FAMILY_4:
        return f"NACA {f}{xf}{t:02d}"
    if p.family == FAMILY_4MOD:
        return f"NACA {f}{xf}{t:02d}-{int(round(p.le_index))}{int(round(p.thickness_loc / 10.0))}"
    if p.family in (FAMILY_5, FAMILY_5R):
        L = int(round(p.design_cl * 20.0 / 3.0))
        if L == 0:
            return f"NACA 00{'1' if p.family == FAMILY_5R else '0'}{t:02d}"
        PQ = int(round(2.0 * p.camber_loc / 10.0)) * 10 + (1 if p.family == FAMILY_5R else 0)
        return f"NACA {L}{PQ:02d}{t:02d}"
    if p.family == FAMILY_16:
        return f"NACA 16-{int(round(p.design_cl * 10.0))}{t:02d}"
    return "Airfoil"


def le_radius_from_index(thickness_pct, le_index):
    """Leading-edge radius r/c [%] for index I: r/c = 1.1019 (t/c)^2 (I/6)^2."""
    t = thickness_pct / 100.0
    return 100.0 * LE_RADIUS_FACTOR * t * t * (le_index / 6.0) ** 2


def le_index_from_radius(thickness_pct, radius_pct):
    t = thickness_pct / 100.0
    if t <= 0:
        return 0.0
    return 6.0 * math.sqrt(max(radius_pct, 0.0) / 100.0 / (LE_RADIUS_FACTOR * t * t))


_RE4 = re.compile(r"^([0-9])([0-9])([0-9]{2})$")
_RE4MOD = re.compile(r"^([0-9])([0-9])([0-9]{2})-([0-9])([0-9])$")
_RE5 = re.compile(r"^([0-9])([0-9])([01])([0-9]{2})$")
_RE16 = re.compile(r"^16-([0-9])([0-9]{2})$")


def detect_family(code: str):
    """Family implied by the form of a NACA code, or None if it is not recognised."""
    c = (code or "").strip().upper().replace("NACA", "").strip()
    if not c.isascii():
        return None
    if _RE4.match(c):
        return FAMILY_4
    if _RE4MOD.match(c):
        return FAMILY_4MOD
    if _RE16.match(c):
        return FAMILY_16
    m = re.match(r"^[0-9]{2}([0-9])[0-9]{2}$", c)
    if m:
        return FAMILY_5R if m.group(1) == "1" else FAMILY_5
    return None


def parse_code(code: str, family: str, base: AirfoilParams = None) -> AirfoilParams:
    """Translate a NACA designation into parameters for the given family."""
    code = (code or "").strip().upper().replace("NACA", "").strip()
    if not code.isascii():
        raise AirfoilError("Use ASCII digits only in the airfoil code.")
    p = AirfoilParams(**(base.__dict__ if base else {}))
    p.family = family
    if family == FAMILY_4:
        m = _RE4.match(code)
        if not m:
            raise AirfoilError("A NACA 4-digit code has exactly 4 digits, e.g. 2412.")
        p.camber, p.camber_loc, p.thickness = int(m[1]), int(m[2]) * 10, int(m[3])
        p.thickness_loc = 30.0
        if p.camber > 0 and p.camber_loc == 0:
            raise AirfoilError("Camber location digit must be 1-9 when the camber digit is non-zero.")
    elif family == FAMILY_4MOD:
        m = _RE4MOD.match(code)
        if not m:
            raise AirfoilError("A modified 4-digit code looks like 0012-74 (4 digits, dash, 2 digits).")
        p.camber, p.camber_loc, p.thickness = int(m[1]), int(m[2]) * 10, int(m[3])
        p.le_index, p.thickness_loc = int(m[4]), int(m[5]) * 10
        if p.camber > 0 and p.camber_loc == 0:
            raise AirfoilError("Camber location digit must be 1-9 when the camber digit is non-zero.")
        if p.thickness_loc == 0:
            raise AirfoilError("Thickness location digit must be 1-9.")
    elif family in (FAMILY_5, FAMILY_5R):
        m = _RE5.match(code)
        if not m:
            raise AirfoilError("A NACA 5-digit code has 5 digits and the 3rd digit is 0 (standard) or 1 (reflexed), e.g. 23012.")
        L, P, Q, t = int(m[1]), int(m[2]), int(m[3]), int(m[4])
        if P == 0:
            raise AirfoilError("The 2nd digit (camber location) of a 5-digit code must be 1-9.")
        if (Q == 1) != (family == FAMILY_5R):
            raise AirfoilError("3rd digit 1 means reflexed: use the reflexed 5-digit family "
                               "(and 0 for the standard family).")
        p.design_cl, p.camber_loc, p.thickness = L * 0.15, P * 5.0, t
        p.thickness_loc = 30.0
    elif family == FAMILY_16:
        m = _RE16.match(code)
        if not m:
            raise AirfoilError("A NACA 16-series code looks like 16-412.")
        p.design_cl, p.thickness = int(m[1]) / 10.0, int(m[2])
        p.thickness_loc, p.camber_loc = 50.0, 50.0
    else:
        raise AirfoilError(f"Unknown family {family}")
    validate(p)
    return p


# ---------------------------------------------------------------------------
# Backwards compatible helpers
# ---------------------------------------------------------------------------
class NACAGenerator:
    @staticmethod
    def naca_4digit(code: str, num_points: int = 201, closed_te: bool = False):
        p = parse_code(code, FAMILY_4)
        p.num_points, p.closed_te = num_points, closed_te
        return generate(p)

    @staticmethod
    def naca_5digit(code: str, num_points: int = 201, closed_te: bool = False):
        code = code.strip()
        fam = FAMILY_5R if len(code) == 5 and code[2] == "1" else FAMILY_5
        p = parse_code(code, fam)
        p.num_points, p.closed_te = num_points, closed_te
        return generate(p)
