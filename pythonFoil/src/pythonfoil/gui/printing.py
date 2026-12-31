"""Printing (and PDF output) of the plot plus the coordinate listing.

Shared by the GUI's Print... button and :meth:`pythonfoil.Session.print_airfoil`.
"""
import os
import sys

from ..errors import GuiUnavailableError, StateError

_APP = None     # keeps a QApplication created by the API alive


def ensure_qapp():
    """Return the running QApplication, creating one if needed.

    On Linux without a display the "offscreen" platform is used, so printing to
    PDF and screenshots also work on servers.
    """
    global _APP
    try:
        from PyQt5.QtWidgets import QApplication
    except ImportError as e:
        raise GuiUnavailableError("This feature needs PyQt5: pip install PyQt5") from e
    app = QApplication.instance()
    if app is None:
        if sys.platform.startswith("linux") and not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
            os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        app = QApplication(sys.argv[:1] or ["pythonfoil"])
        _APP = app
    return app


def mono_font(size=9):
    from PyQt5.QtGui import QFontDatabase
    f = QFontDatabase.systemFont(QFontDatabase.FixedFont)
    f.setPointSize(size)
    return f


def render_document(printer, title, image, lines):
    """Paint the title, the plot image and the coordinate lines (in columns,
    continued on further pages) onto `printer`."""
    from PyQt5.QtCore import QRectF, Qt
    from PyQt5.QtGui import QFont, QPainter
    from PyQt5.QtPrintSupport import QPrinter
    painter = QPainter()
    if not painter.begin(printer):
        raise StateError("Could not start printing.")
    try:
        page = printer.pageRect(QPrinter.DevicePixel)
        W, H = page.width(), page.height()
        painter.setFont(QFont("Arial", 12, QFont.Bold))
        painter.drawText(QRectF(0, 0, W, H * 0.04), Qt.AlignLeft | Qt.AlignVCenter, title)
        ih = W * image.height() / max(image.width(), 1)
        painter.drawImage(QRectF(0, H * 0.05, W, ih), image)
        painter.setFont(mono_font(8))
        line_h = painter.fontMetrics().height()
        top = H * 0.05 + ih + line_h
        col_w = painter.fontMetrics().horizontalAdvance("0" * 26)
        cols = max(1, int(W // col_w))
        i = 0
        y0 = top
        while i < len(lines):
            rows = max(1, int((H - y0) // line_h))
            for c in range(cols):
                for r in range(rows):
                    if i >= len(lines):
                        break
                    painter.drawText(int(c * col_w), int(y0 + (r + 1) * line_h), lines[i])
                    i += 1
            if i < len(lines):
                printer.newPage()
                y0 = 0
    finally:
        painter.end()


def document_lines(session):
    from ..core import fileio
    return fileio.format_text(list(session.elements), min(session.decimals, 8)).splitlines()


def print_session(session, printer=None, pdf_path=None, printer_name=None, image=None):
    """Print a session: plot (or the given QImage) plus its coordinates.

    Args:
        printer: a configured QPrinter (the GUI passes the one from the print dialog).
        pdf_path: write a PDF file instead.
        printer_name: name of the printer (default printer if omitted).
        image: QImage of the plot (default: rendered with :mod:`pythonfoil.plotting`).
    """
    if not session.elements:
        raise StateError("There is no airfoil to print.")
    ensure_qapp()
    from PyQt5.QtGui import QImage
    from PyQt5.QtPrintSupport import QPrinter
    if printer is None:
        printer = QPrinter(QPrinter.HighResolution)
        if pdf_path is not None:
            printer.setOutputFormat(QPrinter.PdfFormat)
            printer.setOutputFileName(os.fspath(pdf_path))
        elif printer_name:
            printer.setPrinterName(printer_name)
            if not printer.isValid():
                raise StateError(f"Printer '{printer_name}' is not available.")
    if image is None:
        from ..plotting import render_png
        image = QImage()
        image.loadFromData(render_png(session), "PNG")
    render_document(printer, f"pythonFoil - {session.elements[0].name}", image, document_lines(session))
