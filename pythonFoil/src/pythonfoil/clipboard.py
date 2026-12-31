"""System clipboard access used by Copy (Text) / Paste (Text).

The running Qt application's clipboard is used when the GUI (or any PyQt5
application) is running; otherwise tkinter's clipboard is used. If neither is
available a :class:`~pythonfoil.errors.ClipboardError` is raised.
"""
from .errors import ClipboardError


def _qt_clipboard():
    try:
        from PyQt5.QtWidgets import QApplication
    except ImportError:
        return None
    app = QApplication.instance()
    return app.clipboard() if app is not None else None


def set_text(text: str) -> None:
    """Put `text` on the system clipboard."""
    cb = _qt_clipboard()
    if cb is not None:
        cb.setText(text)
        return
    try:
        import tkinter
        root = tkinter.Tk()
    except Exception as e:  # no tkinter or no display
        raise ClipboardError(f"The clipboard is not available: {e}") from e
    try:
        root.withdraw()
        root.clipboard_clear()
        root.clipboard_append(text)
        root.update()
    finally:
        root.destroy()


def get_text() -> str:
    """Text currently on the system clipboard ("" if it holds no text)."""
    cb = _qt_clipboard()
    if cb is not None:
        return cb.text()
    try:
        import tkinter
        root = tkinter.Tk()
    except Exception as e:
        raise ClipboardError(f"The clipboard is not available: {e}") from e
    try:
        root.withdraw()
        try:
            return root.clipboard_get()
        except tkinter.TclError:
            return ""
    finally:
        root.destroy()


__all__ = ["set_text", "get_text"]
