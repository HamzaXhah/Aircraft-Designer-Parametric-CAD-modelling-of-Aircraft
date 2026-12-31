"""Matplotlib drawing of airfoils - the same drawing the GUI's plot area shows.

:func:`draw` is used by both the GUI canvas and the API, so a picture made from a
script looks exactly like the GUI view. Nothing here needs Qt; images are rendered
with matplotlib's Agg backend, so it works on servers without a display.

Example::

    import pythonfoil as pf
    s = pf.Session()
    s.flap(25, 15)
    pf.plotting.save_image(s, "flap.png", mode="modify")   # or s.save_image(...)
"""
import io as _io
from typing import Iterable, Optional, Sequence, Tuple

from .core import ops as _ops
from .errors import GuiUnavailableError, ValidationError

PLOT_BG = "#FFFACD"
MODES = ("geometry", "modify")


def _need_matplotlib():
    try:
        import matplotlib  # noqa: F401
    except ImportError as e:
        raise GuiUnavailableError("Plotting needs matplotlib: pip install matplotlib") from e


def style_axes(ax):
    """Background, grid and axis labels of the GUI plot."""
    ax.set_facecolor(PLOT_BG)
    ax.grid(True, alpha=0.3)
    ax.set_xlabel("x/c")
    ax.set_ylabel("y/c")


def draw(ax, elements, title: str = "", selected: Iterable[int] = (), mode: str = "geometry",
         pivot: Optional[Tuple[float, float]] = None, compare=None):
    """Draw airfoil elements on a matplotlib Axes, as the GUI does.

    Args:
        ax: matplotlib Axes (cleared first).
        elements: sequence of objects with ``name``, ``x``, ``y`` (e.g. Airfoils).
        title: plot title.
        selected: element indices shown in red with their camber line ("modify" mode).
        mode: ``"geometry"`` (all black) or ``"modify"`` (selection, pivot and
            thickness / camber read-out of the first selected element).
        pivot: (x, y) in chord units, drawn as a blue cross in "modify" mode.
        compare: optional element drawn dashed blue (the Compare... overlay).
    """
    if mode not in MODES:
        raise ValidationError(f"mode must be one of {MODES}, not {mode!r}.")
    elements = list(elements)
    selected = set(selected or [])
    ax.clear()
    style_axes(ax)
    modify = mode == "modify"
    for i, e in enumerate(elements):
        sel = modify and i in selected
        color = "red" if sel else "black"
        ax.plot(e.x, e.y, "o-", color=color, markersize=2.5, linewidth=1, markerfacecolor="none")
        if sel:
            try:
                cx, cy = _ops.camber_line(e.x, e.y)
                ax.plot(cx, cy, "-", color="red", linewidth=0.8)
            except Exception:
                pass
    if compare is not None:
        ax.plot(compare.x, compare.y, "--", color="tab:blue", linewidth=1.2, label=f"compare: {compare.name}")
        if elements:
            ax.plot([], [], "o-", color="black", markersize=2.5, label=elements[0].name)
        ax.legend(loc="upper right", fontsize=8)
    if modify and pivot is not None:
        ax.plot([pivot[0]], [pivot[1]], "+", color="blue", markersize=12, mew=1.5)
        ax.annotate("Pivot", pivot, textcoords="offset points", xytext=(6, 6), color="blue", fontsize=8)
    if modify and selected and elements:
        i = min(selected)
        if i < len(elements):
            e = elements[i]
            try:
                p = _ops.properties(e.x, e.y)
                ax.text(0.01, 0.97, f"t/c = {p.thickness:.2f} % @ {p.thickness_loc:.2f} %\n"
                                    f"f/c = {p.camber:.2f} % @ {p.camber_loc:.2f} %",
                        transform=ax.transAxes, va="top", fontsize=9, family="monospace")
                j = _ops.le_index(e.x, e.y)
                ax.annotate(f"({e.x[j]:.3f}/{e.y[j]:.3f})", (e.x[j], e.y[j]), textcoords="offset points",
                            xytext=(-10, 8), ha="right", color="red", fontsize=8)
                ax.annotate(f"({e.x[0]:.3f}/{e.y[0]:.3f})", (e.x[0], e.y[0]), textcoords="offset points",
                            xytext=(6, 6), color="red", fontsize=8)
            except Exception:
                pass
    ax.set_title(title, fontsize=12)
    return ax


def session_title(elements) -> str:
    """Plot title used by the GUI: first element name plus the element count."""
    elements = list(elements)
    title = elements[0].name if elements else ""
    if len(elements) > 1:
        title += f"  ({len(elements)} elements)"
    return title


def _scene(source, mode, selected, pivot, compare):
    """Elements and decorations from a Session or a sequence of airfoils."""
    from .airfoil import Airfoil
    from .session import Session
    if isinstance(source, Session):
        els = list(source.elements)
        sel = source.selection if selected is None else selected
        pv = tuple(v / 100.0 for v in source.pivot) if pivot is None else pivot
        cmp_ = source.comparison if compare is None else compare
    else:
        els = [source] if isinstance(source, Airfoil) else list(source)
        sel = [0] if selected is None else selected
        pv, cmp_ = pivot, compare
    return els, sel, pv, cmp_


def plot(source, ax=None, mode: str = "geometry", title: Optional[str] = None, selected=None,
         pivot=None, compare=None, xlim=None, ylim=None, equal_aspect: bool = True, show: bool = False):
    """Plot a :class:`~pythonfoil.Session`, an :class:`~pythonfoil.Airfoil` or a list of airfoils.

    Args:
        source: Session (uses its selection, pivot and comparison) or airfoil(s).
        ax: Axes to draw on; a new pyplot figure is created if omitted.
        mode: ``"geometry"`` or ``"modify"`` (see :func:`draw`).
        title: plot title (default: as in the GUI).
        selected / pivot / compare: override the session's values. `pivot` is in chord units.
        xlim, ylim: (min, max) view limits (the GUI's zoom).
        equal_aspect: keep x and y to the same scale (as the GUI).
        show: call ``pyplot.show()`` at the end.

    Returns:
        The matplotlib Axes.
    """
    _need_matplotlib()
    els, sel, pv, cmp_ = _scene(source, mode, selected, pivot, compare)
    if ax is None:
        import matplotlib.pyplot as plt
        _, ax = plt.subplots(figsize=(10, 4), facecolor=PLOT_BG)
    draw(ax, els, session_title(els) if title is None else title, sel, mode, pv, cmp_)
    if equal_aspect:
        ax.set_aspect("equal", adjustable="datalim")
    if xlim is not None:
        ax.set_xlim(*xlim)
    if ylim is not None:
        ax.set_ylim(*ylim)
    if show:
        import matplotlib.pyplot as plt
        plt.show()
    return ax


def figure(source, width: float = 10.0, height: float = 4.0, dpi: int = 100, **kwargs):
    """A stand-alone matplotlib Figure (no pyplot, safe in threads / servers)."""
    _need_matplotlib()
    from matplotlib.figure import Figure
    fig = Figure(figsize=(width, height), dpi=dpi, facecolor=PLOT_BG)
    ax = fig.add_subplot(111)
    plot(source, ax=ax, **kwargs)
    try:
        fig.tight_layout(pad=0.6)
    except Exception:
        pass
    return fig


def save_image(source, path, width: float = 10.0, height: float = 4.0, dpi: int = 150,
               facecolor: str = "white", **kwargs) -> str:
    """Save a picture of the airfoil(s). The format follows the extension
    (.png, .svg, .pdf, .jpg, ...). Other keyword arguments go to :func:`plot`.

    Returns:
        The path written."""
    fig = figure(source, width, height, dpi, **kwargs)
    fig.savefig(str(path), dpi=dpi, facecolor=facecolor)
    return str(path)


def render_png(source, width_px: int = 1600, height_px: int = 700, **kwargs) -> bytes:
    """PNG bytes of the plot (used for printing)."""
    fig = figure(source, width_px / 100.0, height_px / 100.0, 100, **kwargs)
    buf = _io.BytesIO()
    fig.savefig(buf, format="png", dpi=100, facecolor="white")
    return buf.getvalue()


__all__ = ["draw", "plot", "figure", "save_image", "render_png", "style_axes", "session_title", "PLOT_BG"]
