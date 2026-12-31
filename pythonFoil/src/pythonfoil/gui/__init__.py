"""Launch and drive the pythonFoil GUI from Python.

The window is a live view of a :class:`pythonfoil.Session`. Whatever a script does
to the session appears in the window at once, and whatever the user does in the
window is visible to the script::

    from pythonfoil.gui import GuiApp

    app = GuiApp()                     # opens the window (NACA 2412)
    s = app.session                    # the session behind the window
    s.create_airfoil("4415")           # the window shows NACA 4415
    app.show_tab("modify")
    s.flap(25, 15)                     # ... now with a deflected flap
    app.pause(1.0)                     # keep the window responsive for 1 s
    app.screenshot("flap.png")
    app.run()                          # hand control to the user until closed

Or simply open the GUI on a session prepared in a script::

    import pythonfoil as pf
    s = pf.Session("23012").set_thickness(15)
    pf.gui.launch(s)                   # blocks until the window is closed

Requires PyQt5 (``pip install pythonfoil[gui]``). Use the session from the GUI
thread only (the thread that created the GuiApp).
"""
import argparse
import sys
import time
from typing import Callable, Optional

from ..errors import GuiUnavailableError, ValidationError
from .printing import ensure_qapp

TABS = ("geometry", "modify")


def _main_window_cls():
    try:
        from .main_window import MainWindow
    except ImportError as e:
        raise GuiUnavailableError(f"The GUI needs PyQt5 and matplotlib ({e}). "
                                  "Install them with: pip install PyQt5 matplotlib") from e
    return MainWindow


class GuiApp:
    """A pythonFoil window bound to a session, controllable from a script.

    Args:
        session: the session to show (default: a new :class:`~pythonfoil.Session`).
        show: show the window immediately.
    """

    def __init__(self, session=None, show: bool = True):
        self._app = ensure_qapp()
        self._window = _main_window_cls()(session)
        if show:
            self.show()

    # -- objects --
    @property
    def session(self):
        """The :class:`~pythonfoil.Session` behind the window."""
        return self._window.session

    @property
    def window(self):
        """The Qt main window (:class:`pythonfoil.gui.main_window.MainWindow`)."""
        return self._window

    @property
    def qapp(self):
        """The QApplication."""
        return self._app

    # -- window --
    def show(self) -> "GuiApp":
        """Show (and raise) the window."""
        self._window.show()
        self._window.raise_()
        self.process_events()
        return self

    def hide(self) -> "GuiApp":
        self._window.hide()
        return self

    def close(self) -> None:
        """Close the window (the session stays usable)."""
        self._window.close()
        self.process_events()

    @property
    def is_visible(self) -> bool:
        return self._window.isVisible()

    def resize(self, width: int, height: int) -> "GuiApp":
        """Resize the window to `width` x `height` pixels."""
        self._window.resize(int(width), int(height))
        self.process_events()
        return self

    # -- tabs --
    @property
    def current_tab(self) -> str:
        """``"geometry"`` or ``"modify"``."""
        return TABS[self._window.tabs.currentIndex()]

    def show_tab(self, tab: str) -> "GuiApp":
        """Switch to the ``"geometry"`` or ``"modify"`` card (the plot follows the
        card: the Modify view shows selection, pivot and read-out)."""
        t = str(tab).lower()
        if t not in TABS:
            raise ValidationError(f"tab must be one of {TABS}.")
        self._window.tabs.setCurrentIndex(TABS.index(t))
        self.process_events()
        return self

    # -- plot view --
    @property
    def zoom_level(self) -> float:
        """Zoom relative to the fitted view (1.0 = fit)."""
        return self._window.canvas.zoom_level

    @property
    def view_limits(self):
        """((xmin, xmax), (ymin, ymax)) currently shown in the plot."""
        ax = self._window.canvas.ax
        return tuple(ax.get_xlim()), tuple(ax.get_ylim())

    def zoom(self, factor: float, anchor=None) -> "GuiApp":
        """Zoom by `factor` (>1 zooms in) about `anchor` = (x, y) in chord units
        (default: the view centre), like the mouse wheel."""
        if not factor or factor <= 0:
            raise ValidationError("Zoom factor must be positive.")
        self._window.canvas.zoom(float(factor), anchor)
        self.process_events()
        return self

    def zoom_in(self) -> "GuiApp":
        return self.zoom(self._window.canvas.ZOOM_STEP)

    def zoom_out(self) -> "GuiApp":
        return self.zoom(1.0 / self._window.canvas.ZOOM_STEP)

    def reset_zoom(self) -> "GuiApp":
        """Fit the view to the airfoil (double-click in the plot)."""
        self._window.canvas.reset_zoom()
        self.process_events()
        return self

    def set_view(self, center, width: float) -> "GuiApp":
        """Show `width` chord units of x around `center` = (x, y)."""
        if width <= 0:
            raise ValidationError("View width must be positive.")
        self._window.canvas.set_view(center, width)
        self.process_events()
        return self

    # -- event loop --
    def process_events(self) -> "GuiApp":
        """Let the window repaint and handle input once."""
        self._app.processEvents()
        return self

    def pause(self, seconds: float) -> "GuiApp":
        """Keep the window responsive for `seconds` (useful for demonstrations)."""
        end = time.monotonic() + max(0.0, float(seconds))
        while True:
            self._app.processEvents()
            if time.monotonic() >= end:
                break
            time.sleep(0.01)
        return self

    def run(self, script: Optional[Callable] = None) -> int:
        """Enter the Qt event loop until the window is closed.

        Args:
            script: optional callable ``script(session)`` (or ``script(app)`` if it
                takes a parameter named ``app``) run once the loop has started.

        Returns:
            The application's exit code.
        """
        if script is not None:
            from PyQt5.QtCore import QTimer
            import inspect
            try:
                wants_app = "app" in inspect.signature(script).parameters
            except (TypeError, ValueError):
                wants_app = False
            QTimer.singleShot(0, lambda: script(self if wants_app else self.session))
        if not self._window.isVisible():
            self.show()
        return self._app.exec_()

    # -- output --
    def screenshot(self, path, settle: float = 0.3) -> str:
        """Save a picture of the whole window (PNG/JPG by extension). Returns the path."""
        self.pause(settle)
        pix = self._window.grab()
        if not pix.save(str(path)):
            raise ValidationError(f"Could not save the screenshot to {path}.")
        return str(path)

    def save_plot(self, path, dpi: int = 150) -> str:
        """Save the plot area exactly as shown (current zoom). Returns the path."""
        self._window.canvas.fig.savefig(str(path), dpi=dpi)
        return str(path)

    def print_dialog(self) -> bool:
        """Open the print dialog (as the Print... button)."""
        return self._window.print_airfoil()


def launch(session=None, block: bool = True):
    """Open the GUI on `session` (default: a new session).

    Args:
        block: run the event loop until the window is closed (returns the exit
            code); with ``block=False`` return the :class:`GuiApp` immediately.
    """
    app = GuiApp(session)
    if block:
        return app.run()
    return app


def main(argv=None):
    """Command line of the GUI: ``pythonfoil-gui [--screenshot FILE] [airfoil]``."""
    parser = argparse.ArgumentParser(prog="pythonfoil-gui", description="pythonFoil - Airfoil Geometry Tool")
    parser.add_argument("airfoil", nargs="?", help="NACA code or coordinate file to open")
    parser.add_argument("--screenshot", type=str, help="Save screenshot to file and exit")
    args = parser.parse_args(argv)
    from ..session import Session
    session = Session(args.airfoil) if args.airfoil else None

    if args.screenshot:
        from PyQt5.QtCore import Qt
        app = GuiApp(session, show=False)
        w = app.window
        w.setAttribute(Qt.WA_ShowWithoutActivating)
        try:
            w.setWindowOpacity(0)
            w.showMinimized()
            app.process_events()
            w.setWindowOpacity(1)
            w.show()
        except Exception:
            pass
        for _ in range(120):
            app.process_events()
            time.sleep(1 / 60.0)
        w.grab().save(args.screenshot)
        return 0
    return GuiApp(session).run()


__all__ = ["GuiApp", "launch", "main", "ensure_qapp", "TABS"]
