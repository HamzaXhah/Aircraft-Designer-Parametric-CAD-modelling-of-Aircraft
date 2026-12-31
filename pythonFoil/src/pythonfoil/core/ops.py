"""Geometry operations used by the Modify card.

Every function takes and returns Selig-ordered coordinates
(trailing edge -> upper surface -> leading edge -> lower surface -> trailing edge)
and works with the JavaFoil conventions:
  * lengths, positions and thicknesses are given in percent of chord,
  * angles are given in degrees, positive values turn the trailing edge down,
  * thickness and camber changes work in y-direction only.
"""
import math
from dataclasses import dataclass

import numpy as np


from ..errors import GeometryError  # noqa: E402  (re-exported for compatibility)


def _arr(x, y):
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    if x.shape != y.shape or x.ndim != 1:
        raise GeometryError("x and y must be 1-D arrays of equal length.")
    if len(x) < 3:
        raise GeometryError("An airfoil needs at least 3 points.")
    if not (np.isfinite(x).all() and np.isfinite(y).all()):
        raise GeometryError("Coordinates contain invalid numbers.")
    return x.copy(), y.copy()


def le_index(x, y):
    """Index of the leading-edge point (point furthest from the trailing edge)."""
    xte = 0.5 * (x[0] + x[-1])
    yte = 0.5 * (y[0] + y[-1])
    return int(np.argmax((x - xte) ** 2 + (y - yte) ** 2))


def split(x, y):
    """Upper and lower surfaces, both ordered from leading to trailing edge."""
    i = le_index(x, y)
    return (x[:i + 1][::-1], y[:i + 1][::-1]), (x[i:], y[i:])


def _interp_surface(xs, x, y):
    o = np.argsort(x, kind="mergesort")
    return np.interp(xs, x[o], y[o])


# ---------------------------------------------------------------------------
# Analysis (thickness and camber read-outs)
# ---------------------------------------------------------------------------
@dataclass
class Properties:
    thickness: float       # t/c [%]
    thickness_loc: float   # x/c [%]
    camber: float          # f/c [%] (largest absolute value, signed)
    camber_loc: float      # x/c [%]
    chord: float
    x_le: float
    y_le: float


def _pairs(x, y):
    """For contours with matching upper/lower stations (odd point count, single
    leading-edge point in the middle, as written by NACA generators and JavaFoil)
    return (xc, yc, hx, hy): camber-line points and half-thickness vectors,
    ordered from leading to trailing edge. Otherwise return None."""
    n = len(x)
    if n % 2 == 0 or n < 5:
        return None
    i = n // 2
    xu, yu = x[:i + 1][::-1], y[:i + 1][::-1]
    xl, yl = x[i:], y[i:]
    xc, yc = 0.5 * (xu + xl), 0.5 * (yu + yl)
    chord = max(xc[-1] - xc[0], 1e-12)
    if np.any(np.diff(xc) <= 0) or np.max(np.abs(xu - xl)) > 0.1 * chord:
        return None
    if not (yu[1:-1] >= yl[1:-1]).all() and not (yu[1:-1] <= yl[1:-1]).all():
        return None
    return xc, yc, xu - xc, yu - yc


def _perpendicular(pr):
    """True if the half-thickness vectors of the pairs stand at right angles on
    the camber line (NACA construction), so that 2|h| is the local thickness."""
    xc, yc, hx, hy = pr
    tx, ty = np.gradient(xc), np.gradient(yc)
    hn, tn = np.hypot(hx, hy), np.hypot(tx, ty)
    m = hn > 1e-9 * max(xc[-1] - xc[0], 1e-12)
    m[0] = m[-1] = False
    if m.sum() < 3:
        return False
    cosang = np.abs(hx[m] * tx[m] + hy[m] * ty[m]) / (hn[m] * tn[m])
    return float(cosang.max()) < 0.02


def _chord_line(x, y):
    """Reference chord line from the leading edge to the trailing-edge midpoint."""
    pr = _pairs(x, y)
    x_te, y_te = 0.5 * (x[0] + x[-1]), 0.5 * (y[0] + y[-1])
    if pr is not None:
        x_le, y_le = pr[0][0], pr[1][0]
    else:
        i = le_index(x, y)
        x_le, y_le = x[i], y[i]
    return x_le, y_le, x_te, y_te, max(x_te - x_le, 1e-12)


def properties(x, y) -> Properties:
    """Thickness and camber (in % of the chord) measured in the chord frame, so the
    values do not change when the airfoil is moved, rotated or scaled."""
    x, y = _arr(x, y)
    x_le, y_le, x_te, y_te, _ = _chord_line(x, y)
    length = math.hypot(x_te - x_le, y_te - y_le)
    if length <= 1e-12:
        raise GeometryError("The airfoil has no chord (leading and trailing edge coincide).")
    ca, sa = (x_te - x_le) / length, (y_te - y_le) / length
    xn = ((x - x_le) * ca + (y - y_le) * sa) / length
    yn = (-(x - x_le) * sa + (y - y_le) * ca) / length
    p = _properties_normalised(xn, yn)
    return Properties(p.thickness, p.thickness_loc, p.camber, p.camber_loc, length, x_le, y_le)


def _properties_normalised(x, y) -> Properties:
    x_le, y_le, x_te, y_te, chord = _chord_line(x, y)
    pr = _pairs(x, y)
    (xu, yu), (xl, yl) = split(x, y)
    xf = np.linspace(x_le, max(xu.max(), xl.max()), 4001)[1:-1]
    if pr is not None and _perpendicular(pr):
        xc, yc, hx, hy = pr
        xt_s, th = xc, 2.0 * np.hypot(hx, hy)
    else:
        xt_s, th = xf, _interp_surface(xf, xu, yu) - _interp_surface(xf, xl, yl)
    if pr is not None:
        xc_s, yc_s = pr[0], pr[1]
    else:
        xc_s = xf
        yc_s = 0.5 * (_interp_surface(xf, xu, yu) + _interp_surface(xf, xl, yl))
    cm = yc_s - (y_le + (xc_s - x_le) * (y_te - y_le) / chord)

    def refine(xs, v, i):
        """Refine a maximum with a parabola through the neighbouring samples."""
        if 0 < i < len(v) - 1:
            x0, x1, x2 = xs[i - 1], xs[i], xs[i + 1]
            A = np.array([[x0 * x0, x0, 1], [x1 * x1, x1, 1], [x2 * x2, x2, 1]])
            try:
                a, b, c = np.linalg.solve(A, v[i - 1:i + 2])
            except np.linalg.LinAlgError:
                return v[i], xs[i]
            if a != 0:
                xm = -b / (2 * a)
                if x0 <= xm <= x2:
                    return a * xm * xm + b * xm + c, xm
        return v[i], xs[i]
    t_val, t_loc = refine(xt_s, th, int(np.argmax(th)))
    i_c = int(np.argmax(np.abs(cm)))
    c_val, c_loc = refine(xc_s, cm, i_c) if cm[i_c] >= 0 else tuple(
        (-v if k == 0 else v) for k, v in enumerate(refine(xc_s, -cm, i_c)))
    return Properties(100 * t_val / chord, 100 * (t_loc - x_le) / chord,
                      100 * c_val / chord, 100 * (c_loc - x_le) / chord,
                      chord, x_le, y_le)


def camber_line(x, y, n=200):
    """Camber line for plotting."""
    x, y = _arr(x, y)
    pr = _pairs(x, y)
    if pr is not None:
        return pr[0], pr[1]
    (xu, yu), (xl, yl) = split(x, y)
    xs = np.linspace(x[le_index(x, y)], 0.5 * (x[0] + x[-1]), n)
    return xs, 0.5 * (_interp_surface(xs, xu, yu) + _interp_surface(xs, xl, yl))


def _decompose(x, y):
    """Camber c(x) and half thickness h(x) at every contour point (y-direction)."""
    (xu, yu), (xl, yl) = split(x, y)
    other = np.where(np.arange(len(x)) <= le_index(x, y),
                     _interp_surface(x, xl, yl), _interp_surface(x, xu, yu))
    c = 0.5 * (y + other)
    h = 0.5 * (y - other)          # +h on the upper surface, -h on the lower
    return c, h


def _from_pairs(xc, yc, hx, hy):
    xu, yu, xl, yl = xc + hx, yc + hy, xc - hx, yc - hy
    return np.concatenate([xu[::-1], xl[1:]]), np.concatenate([yu[::-1], yl[1:]])


# ---------------------------------------------------------------------------
# Modifications
# ---------------------------------------------------------------------------
def set_thickness(x, y, thickness_pct):
    """Scale the thickness distribution to the given t/c [%], keeping the camber line."""
    x, y = _arr(x, y)
    if not 0.0 < thickness_pct <= 100.0:
        raise GeometryError("Thickness must be greater than 0% and at most 100%.")
    p = properties(x, y)
    if p.thickness <= 1e-9:
        raise GeometryError("The airfoil has no thickness to scale.")
    k = thickness_pct / p.thickness
    pr = _pairs(x, y)
    if pr is not None and _perpendicular(pr):
        xc, yc, hx, hy = pr
        return _from_pairs(xc, yc, k * hx, k * hy)
    c, h = _decompose(x, y)
    return x, c + h * k


def set_camber(x, y, camber_pct):
    """Scale the camber line to the given f/c [%] (cambered airfoils only)."""
    x, y = _arr(x, y)
    if abs(camber_pct) > 50.0:
        raise GeometryError("Camber must be between -50% and 50%.")
    p = properties(x, y)
    if abs(p.camber) < 1e-6:
        raise GeometryError("The airfoil is symmetrical: there is no camber line to scale.")
    k = camber_pct / p.camber
    x_le, y_le, x_te, y_te, chord = _chord_line(x, y)
    pr = _pairs(x, y)
    if pr is not None:
        xc, yc, hx, hy = pr
        base = y_le + (xc - x_le) * (y_te - y_le) / chord
        return _from_pairs(xc, base + (yc - base) * k, hx, hy)
    c, h = _decompose(x, y)
    base = y_le + (x - x_le) * (y_te - y_le) / chord
    return x, base + (c - base) * k + h


def scale(x, y, percent):
    """Scale the coordinates by percent about the origin."""
    x, y = _arr(x, y)
    if percent <= 0:
        raise GeometryError("Scale factor must be positive.")
    f = percent / 100.0
    return x * f, y * f


def rotate(x, y, pivot_x_pct, pivot_y_pct, angle_deg):
    """Rotate about the pivot; positive angles turn the trailing edge down."""
    x, y = _arr(x, y)
    px, py = pivot_x_pct / 100.0, pivot_y_pct / 100.0
    a = math.radians(angle_deg)
    ca, sa = math.cos(a), math.sin(a)
    dx, dy = x - px, y - py
    return px + dx * ca + dy * sa, py - dx * sa + dy * ca


def translate(x, y, dx_pct, dy_pct):
    x, y = _arr(x, y)
    return x + dx_pct / 100.0, y + dy_pct / 100.0


def flip_y(x, y, pivot_y_pct):
    """Mirror across the horizontal line through the pivot; the point order is
    reversed so that the contour keeps the trailing edge -> upper -> lower order."""
    x, y = _arr(x, y)
    py = pivot_y_pct / 100.0
    return x[::-1], (2 * py - y)[::-1]


def flap(x, y, flap_chord_pct, deflection_deg):
    """Deflect a plain flap. The hinge lies at (1 - flap chord) on the line
    midway between upper and lower surface; positive deflection is trailing edge down."""
    x, y = _arr(x, y)
    if not 0.0 < flap_chord_pct < 100.0:
        raise GeometryError("Flap chord must be between 0% and 100%.")
    if abs(deflection_deg) > 90.0:
        raise GeometryError("Flap deflection must be between -90 and 90 degrees.")
    p = properties(x, y)
    xh = p.x_le + p.chord * (1.0 - flap_chord_pct / 100.0)
    (xu, yu), (xl, yl) = split(x, y)
    yh = 0.5 * (_interp_surface(np.array([xh]), xu, yu)[0] + _interp_surface(np.array([xh]), xl, yl)[0])
    a = math.radians(deflection_deg)
    ca, sa = math.cos(a), math.sin(a)
    m = x > xh
    dx, dy = x[m] - xh, y[m] - yh
    xn, yn = x.copy(), y.copy()
    xn[m] = xh + dx * ca + dy * sa
    yn[m] = yh - dx * sa + dy * ca
    # remove points of the compressed side which now lie inside the flap
    keep = np.ones(len(x), bool)
    i_le = le_index(x, y)
    for lo, hi, upper in ((0, i_le, True), (i_le, len(x), False)):
        idx = np.arange(lo, hi)
        fixed = idx[~m[idx]]
        moved = idx[m[idx]]
        if len(fixed) == 0 or len(moved) == 0:
            continue
        # on the side towards which the flap turns, moved points may cross back over
        # the fixed part; drop fixed points behind the first moved one
        x_first_moved = xn[moved].min()
        bad = fixed[(xn[fixed] > x_first_moved) & (abs(xn[fixed] - xh) < p.chord * flap_chord_pct / 100.0)]
        keep[bad] = False
    return xn[keep], yn[keep]


def set_te_gap(x, y, gap_pct):
    """Open or close the trailing edge to the given gap [% chord]. The change
    is blended in linearly from the leading edge, as for the closed NACA sections."""
    x, y = _arr(x, y)
    if not 0.0 <= gap_pct <= 20.0:
        raise GeometryError("Trailing-edge gap must be between 0% and 20%.")
    p = properties(x, y)
    current = y[0] - y[-1]
    delta = gap_pct / 100.0 * p.chord - current
    i = le_index(x, y)
    w = np.clip((x - p.x_le) / p.chord, 0.0, None)
    sign = np.where(np.arange(len(x)) <= i, 0.5, -0.5)
    return x, y + sign * delta * w


def smooth(x, y, factor):
    """Smooth the y-coordinates.

    factor > 0: smoothing spline (penalised least squares, larger is smoother);
    factor < 0: JavaFoil's 3-point filter, y_i = (1-f) y_i + f * (linear interpolation of
                its neighbours), with f = |factor|.
    The trailing-edge points are kept fixed (the spline also keeps the leading-edge point)."""
    x, y = _arr(x, y)
    if factor == 0:
        return x, y
    if abs(factor) > 1.0:
        raise GeometryError("Smoothing factor must be between -1 and 1.")
    i_le = le_index(x, y)
    s = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(x), np.diff(y)))])
    yn = y.copy()
    if factor < 0:
        f = -factor
        for i in range(1, len(x) - 1):   # as JavaFoil: every point except the two trailing-edge points
            lin = y[i - 1] + (y[i + 1] - y[i - 1]) * (s[i] - s[i - 1]) / (s[i + 1] - s[i - 1])
            yn[i] = (1 - f) * y[i] + f * lin
        return x, yn
    # positive: smoothing spline on each surface, i.e. minimise
    #   sum (y - y0)^2 + lam * integral (d2y/ds2)^2 ds
    # with the arc length s scaled to the chord; the end points stay fixed.
    lam = 1e-7 * 10.0 ** (6.0 * factor)
    for lo, hi in ((0, i_le), (i_le, len(x) - 1)):
        n = hi - lo + 1
        if n < 4:
            continue
        ss = s[lo:hi + 1] / max(s[-1] / 2.0, 1e-12)
        h = np.diff(ss)
        D = np.zeros((n - 2, n))
        for k in range(n - 2):
            h0, h1 = h[k], h[k + 1]
            D[k, k], D[k, k + 1], D[k, k + 2] = 2 / (h0 * (h0 + h1)), -2 / (h0 * h1), 2 / (h1 * (h0 + h1))
        W = np.diag(0.5 * (h[:-1] + h[1:]))
        A = np.eye(n) + lam * D.T @ W @ D
        A[0, :], A[-1, :] = 0.0, 0.0
        A[0, 0] = A[-1, -1] = 1.0
        yn[lo:hi + 1] = np.linalg.solve(A, y[lo:hi + 1])
    return x, yn


# ---------------------------------------------------------------------------
# Re-panelling
# ---------------------------------------------------------------------------
def _natural_spline(t, v):
    """Coefficients of a natural cubic spline through (t, v)."""
    n = len(t)
    h = np.diff(t)
    A = np.zeros((n, n))
    r = np.zeros(n)
    A[0, 0] = A[-1, -1] = 1.0
    for i in range(1, n - 1):
        A[i, i - 1] = h[i - 1]
        A[i, i] = 2 * (h[i - 1] + h[i])
        A[i, i + 1] = h[i]
        r[i] = 3 * ((v[i + 1] - v[i]) / h[i] - (v[i] - v[i - 1]) / h[i - 1])
    c = np.linalg.solve(A, r)
    b = (v[1:] - v[:-1]) / h - h * (2 * c[:-1] + c[1:]) / 3
    d = (c[1:] - c[:-1]) / (3 * h)
    return b, c[:-1], d


def _eval_spline(t, v, coef, tq):
    b, c, d = coef
    i = np.clip(np.searchsorted(t, tq) - 1, 0, len(t) - 2)
    dt = tq - t[i]
    return v[i] + b[i] * dt + c[i] * dt ** 2 + d[i] * dt ** 3


def repanel(x, y, num_points):
    """Redistribute the contour on `num_points` points (cosine spacing in x on
    each surface). A negative count uses linear interpolation (polyline) instead
    of a cubic spline, as in JavaFoil."""
    x, y = _arr(x, y)
    linear = num_points < 0
    n = abs(int(num_points))
    if not 11 <= n <= 5001:
        raise GeometryError("Number of points must be between 11 and 5001 (negative for linear interpolation).")
    i_le0 = len(x) // 2 if _pairs(x, y) is not None else le_index(x, y)
    keep = np.concatenate([[True], np.hypot(np.diff(x), np.diff(y)) > 1e-14])
    i_le0 = int(np.cumsum(keep)[i_le0] - 1)
    x, y = x[keep], y[keep]
    s = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(x), np.diff(y)))])
    # dense samples that contain the original leading-edge point exactly
    dense = np.unique(np.concatenate([np.linspace(0, s[-1], 20001), [s[i_le0]]]))
    if linear:
        xd, yd = np.interp(dense, s, x), np.interp(dense, s, y)
    else:
        xd = _eval_spline(s, x, _natural_spline(s, x), dense)
        yd = _eval_spline(s, y, _natural_spline(s, y), dense)
    i_le = int(np.searchsorted(dense, s[i_le0]))
    n_side = n // 2 + 1
    beta = np.linspace(0, np.pi, n_side)
    out_x, out_y = [], []
    for seg, rev in ((slice(0, i_le + 1), True), (slice(i_le, None), False)):
        xs, ys, ss = xd[seg], yd[seg], dense[seg]
        if rev:
            xs, ys, ss = xs[::-1], ys[::-1], ss[::-1]
        if np.all(np.diff(xs) > 0):
            # x increases monotonically along the surface: cosine spacing in x
            xt = xs[0] + (xs[-1] - xs[0]) * 0.5 * (1 - np.cos(beta))
            st = np.interp(xt, xs, ss if not rev else ss)
        else:
            # e.g. a deflected flap: cosine spacing in arc length instead
            st = ss[0] + (ss[-1] - ss[0]) * 0.5 * (1 - np.cos(beta))
        o = np.argsort(ss)
        xs_t = np.interp(st, ss[o], xs[o])
        ys_t = np.interp(st, ss[o], ys[o])
        if rev:
            xs_t, ys_t = xs_t[::-1], ys_t[::-1]
            out_x.append(xs_t)
            out_y.append(ys_t)
        else:
            out_x.append(xs_t[1:])
            out_y.append(ys_t[1:])
    return np.concatenate(out_x), np.concatenate(out_y)


def curvature(x, y):
    """Local curvature 1/r along the contour (finite differences on arc length)."""
    x, y = _arr(x, y)
    s = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(x), np.diff(y)))])
    s = s + np.arange(len(s)) * 1e-15
    dx, dy = np.gradient(x, s), np.gradient(y, s)
    ddx, ddy = np.gradient(dx, s), np.gradient(dy, s)
    return (dx * ddy - dy * ddx) / np.maximum((dx * dx + dy * dy) ** 1.5, 1e-15)
