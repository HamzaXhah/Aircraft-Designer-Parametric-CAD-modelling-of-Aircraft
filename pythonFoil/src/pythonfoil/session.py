"""The :class:`Session`: a complete, GUI-free pythonFoil workspace.

A session holds exactly the state of one pythonFoil window - the airfoil elements,
the element selection, the undo stack, the session history, the Geometry card form,
the Modify card fields, the coordinate text, the comparison overlay and the status
message - and offers one method per GUI action. The GUI itself is a view of a
session: every button calls the method listed below, and every change made from
Python is shown in an attached window immediately.

==========================================  ==============================================
GUI action                                  Session API
==========================================  ==============================================
Geometry - Name field + Enter               :meth:`set_name`
Geometry - Coordinates field                :attr:`coordinates_text`, :meth:`set_coordinates_text`
Geometry - Clear                            :meth:`clear_coordinates`
Geometry - decimal digits                   :attr:`decimals`
Geometry - Family list                      :meth:`set_family`
Geometry - Airfoil Code + Enter             :meth:`apply_code`
Geometry - parameter fields / check box     :attr:`generator` (:class:`GeneratorSettings`)
Geometry - Create Airfoil                   :meth:`create_airfoil`
Update View                                 :meth:`update_view`
Copy (Text) / Paste (Text)                  :meth:`copy_text` / :meth:`paste_text`
Open... / Save...                           :meth:`open_file` / :meth:`save_file`
Print...                                    :meth:`print_airfoil`
Compare...                                  :meth:`compare`, :meth:`clear_compare`
Modify - Element list                       :meth:`select`, :attr:`selection`
Modify - Name                               :meth:`rename`
Modify - Number of Points                   :meth:`repanel`
Modify - Thickness / Camber                 :meth:`set_thickness` / :meth:`set_camber`
Modify - Scale by                           :meth:`scale`
Modify - Flap Chord + Flap Deflection       :meth:`flap`
Modify - Trailing Edge Gap                  :meth:`set_te_gap`
Modify - Pivot x / Pivot y                  :attr:`pivot`, :meth:`set_pivot`
Modify - Rotate                             :meth:`rotate`
Modify - Translation x / y                  :meth:`translate_x` / :meth:`translate_y` (:meth:`translate`)
Modify - Duplicate / Delete                 :meth:`duplicate` / :meth:`delete`
Modify - Flip y / Smooth y                  :meth:`flip_y` / :meth:`smooth`
Modify - Undo (Ctrl+Z)                      :meth:`undo`
Modify - history list                       :attr:`history`, :meth:`load_history`
Modify - Copy (Text)                        :meth:`copy_report` / :meth:`modify_report`
status line                                 :attr:`message`, :attr:`log`
plot area                                   :meth:`plot`, :meth:`save_image`
==========================================  ==============================================

Return values: action methods return the session itself so calls can be chained
(``s.create_airfoil("4415").flap(25, 10).save_file("f.dat")``); results are read
from properties (:attr:`airfoil`, :attr:`elements`, :meth:`properties`, ...).

Errors: invalid input raises a :class:`~pythonfoil.errors.PythonFoilError`
subclass; the session is left unchanged and the error text (the same text the GUI
shows) is also stored in :attr:`message`.

Element indices are 0-based (the GUI's "Element 1" is index 0). Lengths are in %
of chord, angles in degrees (positive = trailing edge down).

Threading: a session is not thread-safe; when a GUI is attached, use it from the
GUI thread (see :mod:`pythonfoil.gui`).
"""
import functools
import json
import logging
import os
from dataclasses import dataclass, field
from typing import Callable, Iterable, List, Optional, Sequence, Tuple, Union

import numpy as np

from . import _validate as V
from . import clipboard as _clipboard
from .airfoil import Airfoil, Properties, check, max_deviation
from .core import fileio as _io
from .core import generator as _ag
from .core import ops as _ops
from .errors import (AirfoilIOError, PythonFoilError, SelectionError, StateError, ValidationError)
from .families import Family
from .settings import GeneratorSettings, ModifySettings

log = logging.getLogger("pythonfoil")
log.addHandler(logging.NullHandler())

IndexSpec = Union[int, Iterable[int], None]


@dataclass(frozen=True)
class Message:
    """A status-line message: ``level`` is ``"info"`` or ``"error"``."""
    text: str
    level: str = "info"

    @property
    def is_error(self) -> bool:
        return self.level == "error"

    def __str__(self):
        return ("Error: " if self.is_error else "") + self.text


@dataclass(frozen=True)
class HistoryEntry:
    """One entry of the session history (the Modify card's drop-down list)."""
    index: int
    name: str
    elements: Tuple[Airfoil, ...]


@dataclass(frozen=True)
class SessionEvent:
    """Change notification passed to :meth:`Session.subscribe` callbacks.

    ``name`` is one of :data:`EVENTS`. ``refit`` tells a view whether to re-fit
    the plot (as the GUI does after creating or modifying an airfoil);
    ``reset_zoom`` asks it to reset the zoom (after Compare...).
    """
    name: str
    refit: bool = False
    reset_zoom: bool = False
    data: dict = field(default_factory=dict)


#: Event names emitted by a session.
EVENTS = ("elements", "selection", "generator", "modify_settings", "coordinates_text", "decimals",
          "compare", "history", "message")


def _command(method):
    """Record PythonFoilErrors raised by a session command as the status message."""
    @functools.wraps(method)
    def wrapper(self, *args, **kwargs):
        try:
            return method(self, *args, **kwargs)
        except PythonFoilError as e:
            if self._message.text != str(e) or not self._message.is_error:
                self._set_message(str(e), "error")
            raise
    return wrapper


class Session:
    """A pythonFoil workspace (one GUI window's worth of state) controlled from Python.

    Args:
        airfoil: optional starting airfoil, list of airfoils, file path or NACA code.
            Default: NACA 2412, as when the GUI starts.
        create_default: if False and no `airfoil` is given, start empty.

    Example::

        >>> import pythonfoil as pf
        >>> s = pf.Session()                       # NACA 2412, like a fresh GUI
        >>> s.create_airfoil("23012").set_thickness(15).flap(25, 10)
        <Session: 1 element(s) ['NACA 23012'], selection [0]>
        >>> round(s.properties().thickness, 1)        # t/c changes slightly with the flap
        15.1
        >>> s.undo().undo().airfoil.name
        'NACA 23012'
    """

    MAX_UNDO = 100
    MAX_HISTORY = 50
    MAX_LOG = 500

    def __init__(self, airfoil=None, *, create_default: bool = True):
        self._elements: List[Airfoil] = []
        self._selection: List[int] = []
        self._undo: List[Tuple[Airfoil, ...]] = []
        self._history: List[Tuple[str, Tuple[Airfoil, ...]]] = []
        self._decimals = 8
        self._coords_text = ""
        self._compare: Optional[Airfoil] = None
        self._message = Message("")
        self._log: List[Message] = []
        self._listeners: List[Callable[[SessionEvent], None]] = []
        self._generator = GeneratorSettings()
        self._generator._listener = lambda: self._emit("generator")
        self._modify = ModifySettings()
        self._modify._listener = lambda: self._emit("modify_settings")
        if airfoil is not None:
            if isinstance(airfoil, str) and not os.path.exists(airfoil):
                self.create_airfoil(airfoil)
            elif isinstance(airfoil, (str, os.PathLike)):
                self.open_file(airfoil)
            else:
                self.set_elements(airfoil)
            self._undo.clear()
        elif create_default:
            self.create_airfoil()
            self._undo.clear()

    # ================================================================== events
    def subscribe(self, callback: Callable[[SessionEvent], None]) -> Callable[[], None]:
        """Call `callback(event)` after every change (see :class:`SessionEvent`).

        Returns:
            A function that removes the subscription.

        Example::

            >>> s = Session()
            >>> unsubscribe = s.subscribe(lambda ev: print("changed:", ev.name))
            >>> s.decimals = 4
            changed: decimals
            changed: coordinates_text
            >>> unsubscribe()
        """
        if not callable(callback):
            raise ValidationError("callback must be callable.")
        self._listeners.append(callback)

        def unsubscribe():
            if callback in self._listeners:
                self._listeners.remove(callback)
        return unsubscribe

    def _emit(self, name, **kw):
        ev = SessionEvent(name, **kw)
        for cb in list(self._listeners):
            try:
                cb(ev)
            except Exception:       # a broken listener must not break the model
                log.exception("pythonFoil session listener failed on %r", name)

    def _set_message(self, text, level="info"):
        self._message = Message(text, level)
        self._log.append(self._message)
        del self._log[:-self.MAX_LOG]
        (log.warning if level == "error" else log.info)(text)
        self._emit("message")

    def _info(self, text):
        self._set_message(text, "info")
        return self

    # ============================================================ state access
    @property
    def elements(self) -> Tuple[Airfoil, ...]:
        """All elements (immutable :class:`Airfoil` objects), element 1 first."""
        return tuple(self._elements)

    @property
    def airfoil(self) -> Optional[Airfoil]:
        """The first element (``None`` in an empty session)."""
        return self._elements[0] if self._elements else None

    def __len__(self):
        return len(self._elements)

    def __getitem__(self, index) -> Airfoil:
        return self._elements[index]

    def __iter__(self):
        return iter(tuple(self._elements))

    def __repr__(self):
        names = [e.name for e in self._elements]
        return f"<Session: {len(names)} element(s) {names}, selection {self._selection}>"

    @property
    def selection(self) -> List[int]:
        """Selected element indices (0-based, sorted). Assignable."""
        return list(self._selection)

    @selection.setter
    def selection(self, indices):
        self.select(indices)

    @property
    def selected_elements(self) -> Tuple[Airfoil, ...]:
        """The selected elements."""
        return tuple(self._elements[i] for i in self._selection)

    @property
    def generator(self) -> GeneratorSettings:
        """The Geometry card's generator form (live: changes are shown in the GUI)."""
        return self._generator

    @property
    def modify_settings(self) -> ModifySettings:
        """The Modify card's field values (live)."""
        return self._modify

    @property
    def pivot(self) -> Tuple[float, float]:
        """Pivot (x, y) in % of chord, used by Rotate and Flip y. Assignable."""
        return self._modify.pivot

    @pivot.setter
    def pivot(self, value):
        self.set_pivot(*value)

    @property
    def message(self) -> Message:
        """The last status message (what the GUI's status line shows)."""
        return self._message

    @property
    def log(self) -> List[Message]:
        """All status messages of this session (most recent last, up to 500)."""
        return list(self._log)

    @property
    def can_undo(self) -> bool:
        """True if :meth:`undo` has something to undo."""
        return bool(self._undo)

    @property
    def undo_depth(self) -> int:
        """Number of steps that can be undone (at most 100)."""
        return len(self._undo)

    @property
    def history(self) -> List[HistoryEntry]:
        """Airfoils created, opened or modified in this session (at most 50)."""
        return [HistoryEntry(i, n, els) for i, (n, els) in enumerate(self._history)]

    @property
    def comparison(self) -> Optional[Airfoil]:
        """The airfoil shown dashed for comparison, or None."""
        return self._compare

    @property
    def comparison_deviation(self) -> Optional[float]:
        """Largest distance between element 1 and the comparison airfoil in % of
        chord (as reported by Compare...), or None."""
        if self._compare is None or not self._elements:
            return None
        return 100.0 * max_deviation(self._elements[0], self._compare)

    def properties(self, index: Optional[int] = None) -> Properties:
        """Thickness / camber read-out of an element (default: first selected one).

        Returns:
            :class:`~pythonfoil.Properties` (values in % of chord)."""
        return self._element(index).properties()

    def coordinates(self, index: Optional[int] = None) -> Tuple[np.ndarray, np.ndarray]:
        """Writable copies of the (x, y) arrays of an element (default: first selected one)."""
        e = self._element(index)
        return np.array(e.x), np.array(e.y)

    def _element(self, index):
        if not self._elements:
            raise StateError("There is no airfoil in the session.")
        if index is None:
            index = self._selection[0] if self._selection else 0
        return self._elements[self._index(index)]

    def _index(self, i):
        if isinstance(i, bool) or not isinstance(i, (int, np.integer)):
            raise ValidationError(f"Element index must be an integer, not {i!r}.")
        n = len(self._elements)
        j = int(i) + n if i < 0 else int(i)
        if not 0 <= j < n:
            raise SelectionError(f"Element index {i} does not exist (the session has {n} element(s)).")
        return j

    def _indices(self, spec) -> List[int]:
        if isinstance(spec, (int, np.integer)) and not isinstance(spec, bool):
            spec = [spec]
        try:
            items = list(spec)
        except TypeError:
            raise ValidationError("Elements must be an index or a list of indices.") from None
        return sorted({self._index(i) for i in items})

    # ======================================================== element changes
    def _set_elements(self, elements, record=True, refit=True, selection=None):
        if record and self._elements:
            self._undo.append(tuple(self._elements))
            del self._undo[:-self.MAX_UNDO]
        self._elements = list(elements)
        if record:
            self._add_history()
        sel = self._selection if selection is None else selection
        sel = sorted({i for i in sel if 0 <= i < len(self._elements)})
        if not sel and self._elements:
            sel = [0]
        self._selection = sel
        self._sync_modify_fields()
        self._coords_text = _io.format_text(self._elements, self._decimals, with_name=False) if self._elements else ""
        self._emit("elements", refit=refit)
        self._emit("history")

    def _add_history(self):
        if not self._elements:
            return
        n = len(self._elements)
        name = self._elements[0].name + (f" (+{n - 1})" if n > 1 else "")
        snap = tuple(self._elements)
        if self._history and self._history[-1][0] == name and len(self._history[-1][1]) == n and all(
                np.array_equal(a.x, b.x) and np.array_equal(a.y, b.y) for a, b in zip(self._history[-1][1], snap)):
            return
        self._history.append((name, snap))
        del self._history[:-self.MAX_HISTORY]

    def _sync_modify_fields(self):
        """Show name, point count, thickness and camber of the first selected element
        in the Modify fields (GUI update_fields)."""
        if not self._selection:
            return
        e = self._elements[self._selection[0]]
        v = dict(self._modify._values)
        v["name"] = e.name
        v["num_points"] = len(e)
        try:
            p = e.properties()
            v["thickness"] = round(p.thickness, 3)
            v["camber"] = round(p.camber, 3)
        except Exception:
            pass
        self._modify._commit(v)

    @_command
    def set_elements(self, airfoils, selection: IndexSpec = None) -> "Session":
        """Replace all elements (recorded for undo and history).

        Args:
            airfoils: an :class:`Airfoil` or a non-empty sequence of them.
            selection: indices to select (default: keep / first element).
        """
        els = [airfoils] if isinstance(airfoils, Airfoil) else list(airfoils)
        if not els:
            raise ValidationError("Provide at least one airfoil.")
        if not all(isinstance(e, Airfoil) for e in els):
            raise ValidationError("set_elements() needs Airfoil objects.")
        sel = None
        if selection is not None:
            sel = [i for i in ([selection] if isinstance(selection, int) else list(selection))]
            if any(not 0 <= i < len(els) for i in sel):
                raise SelectionError("Selection refers to elements that do not exist.")
        self._set_elements(els, record=True, refit=True, selection=sel)
        return self._info(f"Loaded {len(els)} element(s).")

    @_command
    def add_element(self, airfoil: Airfoil, select: bool = True) -> "Session":
        """Append an element (e.g. a slat or flap of a multi-element airfoil)."""
        if not isinstance(airfoil, Airfoil):
            raise ValidationError("add_element() needs an Airfoil.")
        els = self._elements + [airfoil]
        self._set_elements(els, record=True, refit=True, selection=[len(els) - 1] if select else None)
        return self._info(f"Added element {len(els)}: {airfoil.name}.")

    @_command
    def replace_element(self, index: int, airfoil: Airfoil) -> "Session":
        """Replace one element (recorded for undo)."""
        if not isinstance(airfoil, Airfoil):
            raise ValidationError("replace_element() needs an Airfoil.")
        i = self._index(index)
        els = list(self._elements)
        els[i] = airfoil
        self._set_elements(els, record=True, refit=True)
        return self._info(f"Replaced element {i + 1} by {airfoil.name}.")

    # =============================================================== selection
    @_command
    def select(self, elements: IndexSpec) -> "Session":
        """Select elements by 0-based index (an int or a list; negative counts from the end).

        Raises:
            SelectionError: an index does not exist.
        """
        rows = self._indices(elements)
        if rows != self._selection:
            self._selection = rows
            self._sync_modify_fields()
            self._emit("selection")
        return self

    def select_all(self) -> "Session":
        """Select every element."""
        return self.select(range(len(self._elements)))

    def _targets(self, elements, empty_msg="Select at least one element in the Element list."):
        if elements is not None:
            self.select(elements)
        if not self._selection:
            raise SelectionError(empty_msg)
        return list(self._selection)

    # ========================================================== Geometry card
    @_command
    def set_family(self, family, create: bool = True) -> "Session":
        """Choose a generator family; its example section is loaded into the form
        and (with `create`, as in the GUI) generated.

        Args:
            family: :class:`~pythonfoil.Family` or alias (``"naca4"``, ``"4mod"``, ``"5"``,
                ``"5r"``, ``"16"`` ...).
            create: create the airfoil right away.
        """
        self._generator.set_family(family)
        if create:
            self._create_from_params()
        return self

    @_command
    def apply_code(self, code: Optional[str] = None) -> "Session":
        """Set all generator parameters from a NACA code and create the airfoil,
        switching the family when needed (Enter in the "Airfoil Code" field).

        Args:
            code: ``"2412"``, ``"0012-74"``, ``"23012"``, ``"23112"``, ``"16-412"``
                (optional ``NACA`` prefix); default: ``generator.code``.

        Raises:
            AirfoilError: the code is not recognised or invalid.
        """
        code = self._generator.code if code is None else code
        switched = self._generator.apply_code(code)
        self._create_from_params()
        notes = []
        if switched:
            notes.append(f"Family switched to {self._generator.family.label.split(' (')[0]}.")
        c = code.strip().upper().replace("NACA", "").strip()
        if self._generator.family in (Family.NACA5, Family.NACA5_REFLEXED) and c[:1] == "6":
            notes.append("Note: read as a 5-digit section (design Cl "
                         f"{self._generator.design_cl:.2f}); NACA 6-series sections are not supported.")
        if notes:
            self._info(self._message.text + "  " + " ".join(notes))
        return self

    @_command
    def create_airfoil(self, code: Optional[str] = None, **params) -> "Session":
        """Create an airfoil with the generator ("Create Airfoil" button).

        Args:
            code: optional NACA code; when given it is applied as by :meth:`apply_code`.
            **params: generator fields to set first (see :class:`GeneratorSettings`):
                ``family``, ``num_points``, ``thickness``, ``thickness_loc``, ``camber``,
                ``design_cl``, ``camber_loc``, ``le_radius``, ``le_index``, ``closed_te``.

        Without arguments the current form is used (the code if it was edited last,
        else the parameters), exactly like the button. The new airfoil replaces all
        elements and is recorded for undo and history.

        Examples::

            s.create_airfoil("4415")
            s.create_airfoil("0012-74", num_points=121, closed_te=True)
            s.create_airfoil(family="naca5", design_cl=0.45, camber_loc=12, thickness=14)
        """
        if params:
            self._generator.update(**params)
        if code is not None:
            return self.apply_code(code)
        if self._generator.uses_code:
            return self.apply_code()
        return self._create_from_params()

    def _create_from_params(self):
        p = self._generator.to_params()
        X, Y = _ag.generate(p)
        name = _ag.airfoil_name(p)
        v = dict(self._generator._values)
        v["code"] = name.replace("NACA ", "")
        self._generator._commit(v)
        af = Airfoil(X, Y, name)
        self._set_elements([af], record=True, refit=True)
        pr = af.properties()
        return self._info(f"Created {name}: {len(X)} points, t/c = {pr.thickness:.3f}% @ {pr.thickness_loc:.1f}%, "
                          f"f/c = {pr.camber:.3f}% @ {pr.camber_loc:.1f}%"
                          + (", closed trailing edge" if p.closed_te else ""))

    @_command
    def set_name(self, name: str) -> "Session":
        """Rename element 1 (the Geometry card's Name field)."""
        name = V.text(name, "Name")
        if not self._elements:
            return self
        els = list(self._elements)
        els[0] = els[0].renamed(name)
        self._set_elements(els, record=True, refit=False)
        return self._info(f"Renamed to '{name}'.")

    # -- coordinate text field --
    @property
    def coordinates_text(self) -> str:
        """Content of the Coordinates field (x y pairs, elements separated by
        ``999.9 999.9``). Refreshed whenever the elements change."""
        return self._coords_text

    @coordinates_text.setter
    def coordinates_text(self, text):
        self.set_coordinates_text(text)

    def set_coordinates_text(self, text: str) -> "Session":
        """Edit the Coordinates field (not applied until :meth:`update_view`)."""
        if not isinstance(text, str):
            raise ValidationError("Coordinates text must be a string.")
        if text != self._coords_text:
            self._coords_text = text
            self._emit("coordinates_text")
        return self

    def clear_coordinates(self) -> "Session":
        """Empty the Coordinates field (the airfoil itself is kept)."""
        self.set_coordinates_text("")
        return self._info("Coordinate field cleared (the airfoil itself is kept; press Update View to apply text).")

    @property
    def decimals(self) -> int:
        """Decimal digits of the coordinate text, copies and text files (1..15). Assignable."""
        return self._decimals

    @decimals.setter
    def decimals(self, value):
        self.set_decimals(value)

    @_command
    def set_decimals(self, value: int) -> "Session":
        """Set the number of decimal digits (1..15)."""
        d = V.number(value, "Decimal digits", 1, 15, integer=True)
        if d != self._decimals:
            self._decimals = d
            if self._elements:
                self._coords_text = _io.format_text(self._elements, d, with_name=False)
            self._emit("decimals")
            self._emit("coordinates_text")
        return self

    @_command
    def update_view(self, text: Optional[str] = None, name: Optional[str] = None) -> "Session":
        """Apply coordinate text ("Update View").

        Args:
            text: coordinates to apply; default: :attr:`coordinates_text`.
            name: name for element 1 if the text has no name line;
                default: the current name of element 1.

        Raises:
            AirfoilIOError: the text holds no valid coordinates.
        """
        if text is not None:
            self.set_coordinates_text(text)
        if name is None:
            name = self._elements[0].name if self._elements else "Airfoil"
        name = (name or "").strip() or "Airfoil"
        try:
            els = _io.parse_text(self._coords_text, name)
        except AirfoilIOError as e:
            raise AirfoilIOError(f"Coordinates not applied: {e}") from e
        self._set_elements([Airfoil(e.x, e.y, e.name) for e in els], record=True, refit=True)
        return self._info(f"View updated from the coordinate field: {len(els)} element(s), "
                          f"{sum(len(e.x) for e in els)} points.")

    # -- bottom row --
    @_command
    def copy_text(self, to_clipboard: bool = True) -> str:
        """Coordinates of all elements as text ("Copy (Text)").

        Args:
            to_clipboard: also put the text on the system clipboard.

        Returns:
            The text (name line, then x/y pairs; elements separated by 999.9 999.9).
        """
        if not self._elements:
            raise StateError("There is no airfoil to copy.")
        text = _io.format_text(self._elements, self._decimals)
        if to_clipboard:
            _clipboard.set_text(text)
            self._info("Coordinates copied to the clipboard.")
        return text

    @_command
    def paste_text(self, text: Optional[str] = None) -> "Session":
        """Load coordinates from text ("Paste (Text)").

        Args:
            text: coordinate text; default: read the system clipboard.
        """
        if text is None:
            text = _clipboard.get_text()
        try:
            els = _io.parse_text(text, "Pasted airfoil")
        except AirfoilIOError as e:
            raise AirfoilIOError(f"Clipboard does not contain airfoil coordinates: {e}") from e
        self._set_elements([Airfoil(e.x, e.y, e.name) for e in els], record=True, refit=True)
        return self._info(f"Pasted {len(els)} element(s) from the clipboard.")

    @_command
    def open_file(self, path) -> "Session":
        """Open a coordinate file (.txt, .dat, .cor, .csv, .xml) ("Open...").

        Raises:
            AirfoilIOError: the file does not exist or cannot be read.
        """
        path = os.fspath(path)
        base = os.path.basename(path)
        try:
            els = _io.read_file(path)
        except (OSError, ValueError) as e:
            raise AirfoilIOError(f"Could not open {base}: {e}") from e
        self._set_elements([Airfoil(e.x, e.y, e.name) for e in els], record=True, refit=True)
        return self._info(f"Opened {base}: {len(els)} element(s).")

    @_command
    def save_file(self, path, chord: float = 100.0, decimals: Optional[int] = None,
                  fmt: Optional[str] = None) -> "Session":
        """Save all elements ("Save...").

        Args:
            path: target file; the extension selects the format: ``.txt`` (JavaFoil),
                ``.dat`` (Selig, element 1), ``.xml``, ``.csv``, ``.dxf``, ``.igs``/``.iges``.
                Without an extension ``.txt`` (or `fmt`) is appended.
            chord: chord length in mm for .dxf / .igs (the GUI asks for it).
            decimals: decimal digits for text formats (default: :attr:`decimals`).
            fmt: force a format regardless of the extension (``"dat"``, ``"dxf"`` ...).

        Raises:
            AirfoilIOError: no airfoil, unsupported format or write failure.
        """
        if not self._elements:
            raise AirfoilIOError("There is no airfoil to save.")
        path = os.fspath(path)
        if not os.path.splitext(path)[1]:
            path += "." + (str(fmt).lstrip(".").lower() if fmt else "txt")
        d = self._decimals if decimals is None else V.number(decimals, "Decimal digits", 1, 15, integer=True)
        c = V.number(chord, "Chord length", 0.001, 1e6)
        ext = (("." + str(fmt).lstrip(".").lower()) if fmt else os.path.splitext(path)[1]).lower()
        base = os.path.basename(path)
        try:
            _io.save_file(path, self._elements, d, c, fmt)
        except (OSError, AirfoilIOError) as e:
            raise AirfoilIOError(f"Could not save {base}: {e}") from e
        extra = f" (chord {c:g} mm)" if ext in (".dxf", ".igs", ".iges") else ""
        if ext == ".dat" and len(self._elements) > 1:
            extra = (f" (element 1 of {len(self._elements)} only: a .dat file holds one contour;"
                     " use .txt, .xml or .csv to save all elements)")
        return self._info(f"Saved {base}{extra}.")

    @_command
    def print_airfoil(self, pdf_path=None, printer_name: Optional[str] = None) -> "Session":
        """Print the plot and the coordinate listing ("Print...").

        Args:
            pdf_path: write a PDF file instead of printing.
            printer_name: printer to use (default: the system's default printer).

        Requires PyQt5 (raises GuiUnavailableError otherwise).
        """
        from .gui.printing import print_session
        print_session(self, pdf_path=pdf_path, printer_name=printer_name)
        return self._info(f"Airfoil printed to {os.path.basename(os.fspath(pdf_path))}." if pdf_path
                          else "Airfoil sent to the printer.")

    @_command
    def compare(self, source) -> "Session":
        """Overlay another airfoil, drawn dashed ("Compare...").

        Args:
            source: a file path, an :class:`Airfoil`, or ``None`` / ``""`` to remove
                the comparison. For a file, its first element is used.

        The deviation is available as :attr:`comparison_deviation`.
        """
        if source is None or (isinstance(source, str) and source == ""):
            return self.clear_compare()
        if isinstance(source, Airfoil):
            other = source
        else:
            path = os.fspath(source)
            try:
                e = _io.read_file(path)[0]
            except (OSError, ValueError) as ex:
                raise AirfoilIOError(f"Could not open {os.path.basename(path)}: {ex}") from ex
            other = Airfoil(e.x, e.y, e.name)
        self._compare = other
        self._emit("compare", refit=True, reset_zoom=True)
        msg = f"Comparing with {other.name} (dashed)."
        if self._elements:
            msg += f" Largest distance between the contours: {self.comparison_deviation:.4f}% chord."
        return self._info(msg)

    def clear_compare(self) -> "Session":
        """Remove the comparison overlay."""
        self._compare = None
        self._emit("compare", refit=True)
        return self._info("Comparison removed.")

    # ============================================================ Modify card
    def _field(self, key, value):
        """Use / store a Modify field value (GUI: the text field next to the button)."""
        if value is None:
            return check(key, self._modify._values[key])
        v = check(key, value)
        self._modify.update(**{key: v})
        return v

    def _apply(self, description, func, rows):
        els = list(self._elements)
        for i in rows:
            els[i] = func(els[i])
        self._set_elements(els, record=True, refit=True, selection=rows)
        return self._info(f"{description} applied to element(s) {', '.join(str(r + 1) for r in rows)}.")

    @_command
    def rename(self, name: Optional[str] = None, elements: IndexSpec = None) -> "Session":
        """Rename the selected element(s) (Modify "Name:"). With several elements
        selected each gets ``"name (n)"``.

        Args:
            name: new name (default: the Name field).
            elements: indices to act on (default: the selection; they become selected).
        """
        name = self._modify.name if name is None else name
        name = V.text(name, "Name")
        rows = self._targets(elements, "Select an element first.")
        self._modify.update(name=name)
        els = list(self._elements)
        for i in rows:
            els[i] = els[i].renamed(name if len(rows) == 1 else f"{name} ({i + 1})")
        self._set_elements(els, record=True, refit=False, selection=rows)
        return self._info(f"Renamed element(s) to '{name}'.")

    @_command
    def repanel(self, num_points: Optional[int] = None, elements: IndexSpec = None) -> "Session":
        """Re-panel to `num_points` points (11..5001; negative = linear interpolation)."""
        n = self._field("num_points", num_points)
        rows = self._targets(elements)
        return self._apply(f"Re-panelling to {abs(n)} points", lambda e: e.repaneled(n), rows)

    @_command
    def set_thickness(self, thickness: Optional[float] = None, elements: IndexSpec = None) -> "Session":
        """Scale the thickness to t/c = `thickness` [%] (0.01..100), keeping the camber line."""
        t = self._field("thickness", thickness)
        rows = self._targets(elements)
        return self._apply(f"Thickness {t}%", lambda e: e.with_thickness(t), rows)

    @_command
    def set_camber(self, camber: Optional[float] = None, elements: IndexSpec = None) -> "Session":
        """Scale the camber line to f/c = `camber` [%] (-50..50), keeping the thickness."""
        f = self._field("camber", camber)
        rows = self._targets(elements)
        return self._apply(f"Camber {f}%", lambda e: e.with_camber(f), rows)

    @_command
    def scale(self, percent: Optional[float] = None, elements: IndexSpec = None) -> "Session":
        """Scale about the origin by `percent` (0.01..10000)."""
        s = self._field("scale", percent)
        rows = self._targets(elements)
        return self._apply(f"Scaling by {s}%", lambda e: e.scaled(s), rows)

    @_command
    def flap(self, chord: Optional[float] = None, deflection: Optional[float] = None,
             elements: IndexSpec = None) -> "Session":
        """Deflect a plain flap: `chord` [% c] (0.01..99.99), `deflection` [deg]
        (-90..90, positive = trailing edge down)."""
        c = self._field("flap_chord", chord)
        d = self._field("flap_deflection", deflection)
        rows = self._targets(elements)
        return self._apply(f"Flap {c}% / {d}\u00b0", lambda e: e.with_flap(c, d), rows)

    @_command
    def set_te_gap(self, gap: Optional[float] = None, elements: IndexSpec = None) -> "Session":
        """Open or close the trailing edge to `gap` [% c] (0..20)."""
        g = self._field("te_gap", gap)
        rows = self._targets(elements)
        return self._apply(f"Trailing edge gap {g}%", lambda e: e.with_te_gap(g), rows)

    @_command
    def set_pivot(self, x: Optional[float] = None, y: Optional[float] = None) -> "Session":
        """Set the pivot used by :meth:`rotate` and :meth:`flip_y` (in % of chord)."""
        kw = {}
        if x is not None:
            kw["pivot_x"] = check("pivot_x", x)
        if y is not None:
            kw["pivot_y"] = check("pivot_y", y)
        if kw:
            self._modify.update(**kw)
        return self

    @_command
    def rotate(self, angle: Optional[float] = None, pivot: Optional[Sequence[float]] = None,
               elements: IndexSpec = None) -> "Session":
        """Rotate by `angle` [deg] (-360..360, positive = trailing edge down) about the
        pivot (default: :attr:`pivot`; a given `pivot` = (x, y) [% c] is stored)."""
        a = self._field("rotate", angle)
        if pivot is not None:
            try:
                px, py = pivot
            except (TypeError, ValueError):
                raise ValidationError("Pivot must be an (x, y) pair in % of chord.") from None
            self.set_pivot(px, py)
        px = self._field("pivot_x", None)
        py = self._field("pivot_y", None)
        rows = self._targets(elements)
        return self._apply(f"Rotation {a}\u00b0 about ({px}%, {py}%)", lambda e: e.rotated(a, (px, py)), rows)

    @_command
    def translate_x(self, dx: Optional[float] = None, elements: IndexSpec = None) -> "Session":
        """Move by `dx` [% c] in x ("Translation x")."""
        d = self._field("translate_x", dx)
        rows = self._targets(elements)
        return self._apply(f"Translation x {d}%", lambda e: e.translated(d, 0.0), rows)

    @_command
    def translate_y(self, dy: Optional[float] = None, elements: IndexSpec = None) -> "Session":
        """Move by `dy` [% c] in y ("Translation y")."""
        d = self._field("translate_y", dy)
        rows = self._targets(elements)
        return self._apply(f"Translation y {d}%", lambda e: e.translated(0.0, d), rows)

    @_command
    def translate(self, dx: float = 0.0, dy: float = 0.0, elements: IndexSpec = None) -> "Session":
        """Move by (`dx`, `dy`) [% c] in one undoable step."""
        dx = self._field("translate_x", dx)
        dy = self._field("translate_y", dy)
        rows = self._targets(elements)
        return self._apply(f"Translation ({dx}%, {dy}%)", lambda e: e.translated(dx, dy), rows)

    @_command
    def flip_y(self, pivot_y: Optional[float] = None, elements: IndexSpec = None) -> "Session":
        """Mirror about the horizontal line through the pivot ("Flip y")."""
        if pivot_y is not None:
            self.set_pivot(y=pivot_y)
        py = self._field("pivot_y", None)
        rows = self._targets(elements)
        return self._apply(f"Flip about y = {py}%", lambda e: e.flipped(py), rows)

    @_command
    def smooth(self, factor: Optional[float] = None, elements: IndexSpec = None) -> "Session":
        """Smooth the y coordinates ("Smooth y"); `factor` -1..1 (positive: spline,
        0.1 is mild; negative: 3-point filter)."""
        f = self._field("smooth", factor)
        rows = self._targets(elements)
        return self._apply(f"Smoothing ({f})", lambda e: e.smoothed(f), rows)

    @_command
    def duplicate(self, elements: IndexSpec = None) -> "Session":
        """Append copies (named "... copy") of the selected elements and select them."""
        rows = self._targets(elements, "Select the element(s) to duplicate.")
        els = list(self._elements)
        new = []
        for i in rows:
            els.append(els[i].renamed(f"{els[i].name} copy"))
            new.append(len(els) - 1)
        self._set_elements(els, record=True, refit=True, selection=new)
        return self._info("Duplicated: move the copy so that it does not overlap the original.")

    @_command
    def delete(self, elements: IndexSpec = None) -> "Session":
        """Delete the selected elements (at least one element must remain)."""
        rows = self._targets(elements, "Select the element(s) to delete.")
        if len(rows) >= len(self._elements):
            raise StateError("At least one element must remain.")
        els = [e for i, e in enumerate(self._elements) if i not in rows]
        self._set_elements(els, record=True, refit=True, selection=[0])
        return self._info(f"Deleted element(s) {', '.join(str(r + 1) for r in rows)}.")

    # -- undo / history --
    @_command
    def undo(self) -> "Session":
        """Undo the last change (up to 100 steps)."""
        if not self._undo:
            raise StateError("Nothing to undo.")
        els = self._undo.pop()
        self._set_elements(els, record=False, refit=True)
        return self._info("Last change undone.")

    @_command
    def load_history(self, index: int) -> "Session":
        """Load an entry of :attr:`history` (undoable). Negative indices count from the end."""
        if isinstance(index, bool) or not isinstance(index, (int, np.integer)):
            raise ValidationError("History index must be an integer.")
        n = len(self._history)
        i = int(index) + n if index < 0 else int(index)
        if not 0 <= i < n:
            raise ValidationError(f"History index {index} does not exist (there are {n} entries).")
        name, els = self._history[i]
        if self._elements:
            self._undo.append(tuple(self._elements))
            del self._undo[:-self.MAX_UNDO]
        self._set_elements(els, record=False, refit=True, selection=[0])
        return self._info(f"Loaded {name} from the session history.")

    # -- report --
    def modify_report(self) -> str:
        """The Modify card's "Copy (Text)" report: per element x, y and curvature 1/r,
        then camber line and thickness distribution and the t/c, f/c summary."""
        if not self._elements:
            raise StateError("There is no airfoil to copy.")
        d = min(self._decimals, 10)
        out = []
        for i, e in enumerate(self._elements, 1):
            out.append(f"Element {i}: {e.name}")
            out.append("x\ty\t1/r")
            k = e.curvature()
            out += [f"{a:.{d}f}\t{b:.{d}f}\t{c:.{max(d - 2, 3)}f}" for a, b, c in zip(e.x, e.y, k)]
            out.append("")
            out.append("Camber line and thickness distribution")
            out.append("x\ty_camber\tt")
            try:
                xc, yc, th = e.thickness_distribution()
                out += [f"{a:.{d}f}\t{b:.{d}f}\t{c:.{d}f}" for a, b, c in zip(xc, yc, th)]
                p = e.properties()
                out.append(f"t/c = {p.thickness:.4f} % @ {p.thickness_loc:.3f} %   "
                           f"f/c = {p.camber:.4f} % @ {p.camber_loc:.3f} %")
            except PythonFoilError:
                pass
            out.append("")
        return "\n".join(out)

    @_command
    def copy_report(self, to_clipboard: bool = True) -> str:
        """:meth:`modify_report`, also put on the clipboard (Modify "Copy (Text)")."""
        text = self.modify_report()
        if to_clipboard:
            _clipboard.set_text(text)
            self._info("Coordinates with curvature, camber line and thickness copied to the clipboard.")
        return text

    # ================================================================ output
    def plot(self, ax=None, mode: str = "geometry", **kwargs):
        """Draw the session as the GUI plot does (see :func:`pythonfoil.plotting.plot`).

        Args:
            mode: ``"geometry"`` or ``"modify"`` (selection, pivot and read-out).
        Returns:
            The matplotlib Axes."""
        from .plotting import plot
        return plot(self, ax=ax, mode=mode, **kwargs)

    @_command
    def save_image(self, path, mode: str = "geometry", **kwargs) -> "Session":
        """Save a picture of the plot (.png, .svg, .pdf, ...); see
        :func:`pythonfoil.plotting.save_image` for options."""
        from .plotting import save_image
        save_image(self, path, mode=mode, **kwargs)
        return self._info(f"Plot saved to {os.path.basename(os.fspath(path))}.")

    # ========================================================= serialisation
    def to_dict(self) -> dict:
        """Snapshot of the session (elements, selection, forms, settings) as plain data."""
        return {
            "format": "pythonfoil-session", "version": 1,
            "elements": [e.to_dict() for e in self._elements],
            "selection": list(self._selection),
            "decimals": self._decimals,
            "generator": self._generator.to_dict(),
            "modify_settings": self._modify.to_dict(),
            "comparison": self._compare.to_dict() if self._compare is not None else None,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Session":
        """Restore a session from :meth:`to_dict` data (undo and history start empty)."""
        if not isinstance(d, dict) or d.get("format") != "pythonfoil-session":
            raise ValidationError("Not a pythonFoil session dictionary.")
        s = cls(create_default=False)
        s._generator._commit(GeneratorSettings.from_dict(d.get("generator", {}))._values)
        s._decimals = V.number(d.get("decimals", 8), "Decimal digits", 1, 15, integer=True)
        els = [Airfoil.from_dict(e) for e in d.get("elements", [])]
        if els:
            s._set_elements(els, record=True, refit=True, selection=d.get("selection"))
        s._modify._commit(ModifySettings.from_dict(d.get("modify_settings", {}))._values)
        if d.get("comparison"):
            s._compare = Airfoil.from_dict(d["comparison"])
        s._undo.clear()
        return s

    def save_state(self, path) -> "Session":
        """Write :meth:`to_dict` as JSON."""
        with open(os.fspath(path), "w", encoding="utf-8") as fh:
            json.dump(self.to_dict(), fh, indent=1)
        return self._info(f"Session saved to {os.path.basename(os.fspath(path))}.")

    @classmethod
    def load_state(cls, path) -> "Session":
        """Read a session written by :meth:`save_state`."""
        try:
            with open(os.fspath(path), "r", encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, json.JSONDecodeError) as e:
            raise AirfoilIOError(f"Could not read session file: {e}") from e
        return cls.from_dict(data)


__all__ = ["Session", "SessionEvent", "Message", "HistoryEntry", "EVENTS"]
