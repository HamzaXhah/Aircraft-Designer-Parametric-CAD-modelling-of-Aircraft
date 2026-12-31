"""pythonFoil main window: JavaFoil-style Geometry and Modify cards.

The window is a *view* of a :class:`pythonfoil.Session`: every button and field
calls the session API, and the widgets update themselves from session events.
Anything done to ``window.session`` from Python therefore appears in the window,
and anything done in the window is visible to Python code.
"""
import os
import sys

import numpy as np
from PyQt5.QtCore import Qt, QLocale
from PyQt5.QtGui import QImage, QKeySequence
from PyQt5.QtPrintSupport import QPrintDialog, QPrinter
from PyQt5.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QComboBox, QDoubleSpinBox,
                             QFileDialog, QFormLayout, QGridLayout, QHBoxLayout, QInputDialog, QLabel,
                             QLineEdit, QListWidget, QMainWindow, QPlainTextEdit, QPushButton, QShortcut,
                             QSizePolicy, QSpinBox, QSplitter, QStackedWidget, QTabWidget, QVBoxLayout,
                             QWidget)
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure

from .. import plotting
from ..airfoil import MODIFY_LIMITS, check, max_deviation  # noqa: F401  (max_deviation: compatibility)
from ..core import generator as ag
from ..core.fileio import SAVE_FORMATS as _SAVE_EXTENSIONS
from ..errors import PythonFoilError
from ..families import Family
from ..session import Session
from ..settings import LE_RADIUS_MAX
from .printing import mono_font as _mono_font, print_session

C_LOCALE = QLocale(QLocale.C)
C_LOCALE.setNumberOptions(QLocale.OmitGroupSeparator)
BG = "#E8D4A2"
PLOT_BG = plotting.PLOT_BG
HEADER = "background-color: #C4A87F; padding: 5px; font-weight: bold;"


def mono_font():
    return _mono_font(9)


def fmt_value(v):
    """Text for a numeric field: whole numbers without decimals, others shortest exact."""
    if isinstance(v, (int, np.integer)):
        return str(int(v))
    v = float(v)
    return str(int(v)) if v == int(v) and abs(v) < 1e15 else repr(v)


# ---------------------------------------------------------------------------
# Plot
# ---------------------------------------------------------------------------
class AirfoilCanvas(FigureCanvas):
    ZOOM_STEP = 1.15
    ZOOM_MIN, ZOOM_MAX = 0.2, 2000.0     # relative to the "fit" view

    def __init__(self, parent=None):
        self.fig = Figure(figsize=(10, 4), dpi=100, facecolor=PLOT_BG)
        self.ax = self.fig.add_subplot(111)
        super().__init__(self.fig)
        self.setParent(parent)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumHeight(200)
        self.elements = []
        self.selected = set()
        self.mode = "geometry"
        self.pivot = None
        self.compare = None
        self.title = ""
        self.zoom_level = 1.0
        self._fit_bounds = (-0.05, 1.05, -0.2, 0.2)
        self._center = (0.5, 0.0)
        self._xrange = 1.1
        self._draw_empty()

    # -- drawing --
    def _draw_empty(self):
        self.ax.clear()
        plotting.style_axes(self.ax)
        self.draw_idle()

    def set_data(self, elements, title="", selected=None, mode="geometry", pivot=None, refit=True):
        self.elements = list(elements)
        self.title = title
        self.selected = set(selected or [])
        self.mode = mode
        self.pivot = pivot
        if refit:
            self._compute_fit_bounds()
            self.reset_zoom(redraw=False)
        self.redraw()

    def set_compare(self, element):
        self.compare = element
        self._compute_fit_bounds()
        self.redraw()

    def _compute_fit_bounds(self):
        xs = [e.x for e in self.elements]
        ys = [e.y for e in self.elements]
        if self.compare is not None:
            xs.append(self.compare.x)
            ys.append(self.compare.y)
        if not xs:
            self._fit_bounds = (-0.05, 1.05, -0.2, 0.2)
            return
        x = np.concatenate(xs)
        y = np.concatenate(ys)
        w = max(x.max() - x.min(), 1e-6)
        h = max(y.max() - y.min(), 1e-6)
        pad = 0.05 * max(w, h)
        self._fit_bounds = (x.min() - pad, x.max() + pad, y.min() - pad, y.max() + pad)

    def redraw(self):
        plotting.draw(self.ax, self.elements, self.title, self.selected, self.mode, self.pivot, self.compare)
        self._tight()
        self._apply_view()
        self.draw_idle()

    def _tight(self):
        try:
            self.fig.tight_layout(pad=0.6)
        except Exception:
            pass

    # -- view / zoom --
    def _axes_ratio(self):
        bb = self.ax.get_window_extent()
        return max(bb.height, 1.0) / max(bb.width, 1.0)

    def _apply_view(self):
        ratio = self._axes_ratio()
        cx, cy = self._center
        xr = self._xrange
        yr = xr * ratio
        self.ax.set_xlim(cx - xr / 2, cx + xr / 2)
        self.ax.set_ylim(cy - yr / 2, cy + yr / 2)

    def _fit_xrange(self):
        x0, x1, y0, y1 = self._fit_bounds
        return max(x1 - x0, (y1 - y0) / self._axes_ratio())

    def reset_zoom(self, redraw=True):
        x0, x1, y0, y1 = self._fit_bounds
        self._center = (0.5 * (x0 + x1), 0.5 * (y0 + y1))
        self._xrange = self._fit_xrange()
        self.zoom_level = 1.0
        if redraw:
            self._apply_view()
            self.draw_idle()

    def zoom(self, factor, anchor=None):
        """Zoom by `factor` (>1 zooms in) keeping the data point `anchor` fixed on screen."""
        if not self.elements:
            return
        new_level = min(max(self.zoom_level * factor, self.ZOOM_MIN), self.ZOOM_MAX)
        factor = new_level / self.zoom_level
        if factor == 1.0:
            return
        cx, cy = self._center
        if anchor is not None:
            ax_, ay_ = anchor
            cx = ax_ - (ax_ - cx) / factor
            cy = ay_ - (ay_ - cy) / factor
        self._center = (cx, cy)
        self._xrange /= factor
        self.zoom_level = new_level
        self._apply_view()
        self.draw_idle()

    def zoom_in(self):
        self.zoom(self.ZOOM_STEP)

    def zoom_out(self):
        self.zoom(1.0 / self.ZOOM_STEP)

    def set_view(self, center, xrange):
        """Show `xrange` chord units of x centred on `center` = (x, y)."""
        self._center = (float(center[0]), float(center[1]))
        self._xrange = float(xrange)
        self.zoom_level = self._fit_xrange() / self._xrange
        self._apply_view()
        self.draw_idle()

    def mouseDoubleClickEvent(self, event):
        self.reset_zoom()
        super().mouseDoubleClickEvent(event)

    def wheelEvent(self, event):
        if not self.elements:
            return
        steps = event.angleDelta().y() / 120.0
        if steps == 0:
            return
        try:
            pos = event.position()
        except AttributeError:          # Qt < 5.14
            pos = event.posF()
        dx, dy = self.mouseEventCoords(pos)
        anchor = tuple(self.ax.transData.inverted().transform((dx, dy)))
        self.zoom(self.ZOOM_STEP ** steps, anchor)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._tight()
        if self.zoom_level == 1.0:
            self._xrange = self._fit_xrange()
        self._apply_view()
        self.draw_idle()

    def render_image(self, width_px=1600, height_px=700):
        """Render the current plot (current zoom) to a QImage (used for printing)."""
        import io as _io
        buf = _io.BytesIO()
        old = self.fig.get_size_inches()
        self.fig.set_size_inches(width_px / 100.0, height_px / 100.0)
        self._apply_view()
        self.fig.savefig(buf, format="png", dpi=100, facecolor="white")
        self.fig.set_size_inches(*old)
        self._apply_view()
        self.draw_idle()
        img = QImage()
        img.loadFromData(buf.getvalue(), "PNG")
        return img


# ---------------------------------------------------------------------------
# Geometry card
# ---------------------------------------------------------------------------
def _dspin(lo, hi, value, decimals=2, step=1.0):
    s = QDoubleSpinBox()
    s.setLocale(C_LOCALE)
    s.setDecimals(decimals)
    s.setRange(lo, hi)          # range first, then the value
    s.setSingleStep(step)
    s.setValue(value)
    s.setKeyboardTracking(False)
    return s


CARD_MAX_WIDTH = 1100     # px; the card stays this wide and centred when the window is maximised
FIELD_WIDTH = 170         # px; numeric input fields


class CardPage(QWidget):
    """Tab page that shows its content as a compact card centred in the page (JavaFoil style)."""

    def set_card(self, card, max_width=CARD_MAX_WIDTH):
        card.setMaximumWidth(max_width)
        card.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.addStretch(1)
        row.addWidget(card, 1000)      # card takes the space first, up to max_width
        row.addStretch(1)
        col = QVBoxLayout(self)
        col.setContentsMargins(6, 6, 6, 6)
        col.addStretch(1)
        col.addLayout(row)
        col.addStretch(1)


class GeometryTab(CardPage):
    def __init__(self, main):
        super().__init__(main)
        self.main = main
        self._syncing = False
        self.init_ui()

    @property
    def session(self):
        return self.main.session

    def init_ui(self):
        card = QWidget()
        layout = QHBoxLayout(card)
        layout.setContentsMargins(0, 0, 0, 0)

        # ---- left: coordinates ----
        left = QVBoxLayout()
        h = QLabel("Airfoil Geometry")
        h.setStyleSheet(HEADER)
        left.addWidget(h)
        left.addWidget(QLabel("Name:"))
        self.name_input = QLineEdit("NACA 2412")
        self.name_input.setToolTip("Name of the airfoil (element 1). Press Enter to apply.")
        self.name_input.returnPressed.connect(self.apply_name)
        left.addWidget(self.name_input)
        coords_label = QLabel("Coordinates:")
        coords_label.setToolTip("x  y pairs ordered trailing edge - upper surface - leading edge - lower surface - trailing edge")
        left.addWidget(coords_label)
        self.coords_text = QPlainTextEdit()
        self.coords_text.setFont(mono_font())
        self.coords_text.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.coords_text.setTabStopDistance(self.coords_text.fontMetrics().horizontalAdvance("0" * 12))
        self.coords_text.setMinimumWidth(self.coords_text.fontMetrics().horizontalAdvance("0" * 26) + 30)
        self.coords_text.setToolTip("Edit or paste coordinates, then press 'Update View'.\n"
                                    "Separate elements of multi-element airfoils by a line '999.9 999.9'.")
        self.coords_text.textChanged.connect(self._push_coords_text)
        left.addWidget(self.coords_text, 1)
        row = QHBoxLayout()
        self.clear_btn = QPushButton("Clear")
        self.clear_btn.clicked.connect(self.clear_coordinates)
        row.addWidget(self.clear_btn)
        row.addWidget(QLabel("decimal digits:"))
        self.decimal_spin = QSpinBox()
        self.decimal_spin.setRange(1, 15)
        self.decimal_spin.setValue(8)
        self.decimal_spin.valueChanged.connect(self._push_decimals)
        row.addWidget(self.decimal_spin)
        left.addLayout(row)
        lw = QWidget()
        lw.setLayout(left)
        lw.setMaximumWidth(380)

        # ---- right: generator ----
        right = QVBoxLayout()
        h = QLabel("Create an Airfoil")
        h.setStyleSheet(HEADER)
        right.addWidget(h)
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignRight)
        self.family_combo = QComboBox()
        for f in ag.FAMILY_ORDER:
            self.family_combo.addItem(ag.FAMILY_LABELS[f], f)
        self.family_combo.currentIndexChanged.connect(self.on_family_changed)
        form.addRow("Family:", self.family_combo)

        self.airfoil_code_input = QLineEdit("2412")
        self.airfoil_code_input.setToolTip("NACA designation, e.g. 2412, 0012-74, 23012, 23112, 16-412.\n"
                                           "Press Enter to set all parameters from the code.")
        self.airfoil_code_input.textEdited.connect(self._push_code)
        self.airfoil_code_input.returnPressed.connect(self.apply_code)
        form.addRow("Airfoil Code:", self.airfoil_code_input)

        self.num_points_spin = QSpinBox()
        self.num_points_spin.setLocale(C_LOCALE)
        self.num_points_spin.setRange(ag.N_MIN, ag.N_MAX)
        self.num_points_spin.setValue(201)
        self.num_points_spin.setKeyboardTracking(False)
        self.num_points_spin.setToolTip("Total number of contour points (made odd: one leading-edge point).")
        form.addRow("Number of Points: [-]", self.num_points_spin)

        self.thickness_spin = _dspin(ag.T_MIN, ag.T_MAX, 12.0, 3, 0.5)
        form.addRow("Thickness t/c: [%]", self.thickness_spin)
        self.thickness_loc_spin = _dspin(10.0, 90.0, 30.0, 2, 5.0)
        self.thickness_loc_label = QLabel("Thickness Location x/c: [%]")
        form.addRow(self.thickness_loc_label, self.thickness_loc_spin)
        self.camber_spin = _dspin(0.0, ag.F_MAX, 2.0, 3, 0.5)
        self.camber_label = QLabel("Camber f/c: [%]")
        form.addRow(self.camber_label, self.camber_spin)
        self.cl_spin = _dspin(ag.CL_MIN, ag.CL_MAX, 0.3, 3, 0.15)
        self.cl_label = QLabel("Design Lift Coefficient Cl: [-]")
        form.addRow(self.cl_label, self.cl_spin)
        self.camber_loc_spin = _dspin(5.0, 95.0, 40.0, 2, 5.0)
        self.camber_loc_label = QLabel("Camber Location x/c: [%]")
        form.addRow(self.camber_loc_label, self.camber_loc_spin)
        self.le_radius_spin = _dspin(0.0, LE_RADIUS_MAX, 1.5867, 4, 0.1)
        self.le_radius_label = QLabel("Leading Edge Radius r/c: [%]")
        self.le_info = QLabel("")
        le_row = QHBoxLayout()
        le_row.addWidget(self.le_radius_spin)
        le_row.addWidget(self.le_info)
        le_row.addStretch(1)
        form.addRow(self.le_radius_label, le_row)

        self.closed_te_check = QCheckBox("Modify NACA section to have closed trailing edge")
        form.addRow("", self.closed_te_check)
        self.description_label = QLabel("")
        self.description_label.setWordWrap(True)
        form.addRow("", self.description_label)
        right.addLayout(form)
        right.addStretch(1)
        self.create_btn = QPushButton("Create Airfoil")
        self.create_btn.setStyleSheet("background-color: #C4A87F; padding: 6px; font-weight: bold;")
        self.create_btn.clicked.connect(self.create_airfoil)
        right.addWidget(self.create_btn)

        # spin box -> generator field
        self._spins = [(self.num_points_spin, "num_points"), (self.thickness_spin, "thickness"),
                       (self.thickness_loc_spin, "thickness_loc"), (self.camber_spin, "camber"),
                       (self.cl_spin, "design_cl"), (self.camber_loc_spin, "camber_loc"),
                       (self.le_radius_spin, "le_radius")]
        for s, key in self._spins:
            s.valueChanged.connect(lambda value, key=key: self._push_param(key, value))
            s.lineEdit().returnPressed.connect(self.create_airfoil)
            s.setFixedWidth(FIELD_WIDTH)
        self.closed_te_check.toggled.connect(lambda on: self._push_param("closed_te", on))

        rw = QWidget()
        rw.setLayout(right)
        layout.addWidget(lw)
        layout.addWidget(rw, 1)
        self.set_card(card)

    # -- widget -> session --
    def _push_param(self, key, value):
        if not self._syncing:
            self.main.run(self.session.generator.update, **{key: value})

    def _push_code(self, text):
        if not self._syncing:
            self.main.run(self.session.generator.update, code=text)

    def _push_coords_text(self):
        if not self._syncing:
            self.main.run(self.session.set_coordinates_text, self.coords_text.toPlainText())

    def _push_decimals(self, value):
        if not self._syncing:
            self.main.run(self.session.set_decimals, value)

    def _push_form(self):
        """Commit spin boxes that still differ from the session (e.g. Enter pressed
        before the value was committed) without changing what was edited last."""
        g = self.session.generator
        changes = {}
        for s, key in self._spins:
            if not s.isEnabled():
                continue
            cur = getattr(g, key)
            shown = round(cur, s.decimals()) if isinstance(s, QDoubleSpinBox) else cur
            if s.value() != shown:
                changes[key] = s.value()
        if self.closed_te_check.isChecked() != g.closed_te:
            changes["closed_te"] = self.closed_te_check.isChecked()
        if changes:
            last = g._last_edit
            g.update(**changes)
            g._last_edit = last

    # -- session -> widgets --
    def sync_from_session(self):
        g = self.session.generator
        fam = g.family
        self._syncing = True
        try:
            idx = ag.FAMILY_ORDER.index(fam.value)
            if idx != self.family_combo.currentIndex():
                self.family_combo.setCurrentIndex(idx)
            four = fam in (Family.NACA4, Family.NACA4_MODIFIED)
            five = fam in (Family.NACA5, Family.NACA5_REFLEXED)
            self.camber_spin.setEnabled(four)
            self.camber_label.setEnabled(four)
            self.cl_spin.setEnabled(not four)
            self.cl_label.setEnabled(not four)
            self.thickness_loc_spin.setEnabled(fam == Family.NACA4_MODIFIED)
            self.thickness_loc_label.setEnabled(fam == Family.NACA4_MODIFIED)
            self.le_radius_spin.setEnabled(fam == Family.NACA4_MODIFIED)
            self.le_radius_label.setEnabled(fam == Family.NACA4_MODIFIED)
            self.camber_loc_spin.setEnabled(fam != Family.NACA16)
            self.camber_loc_label.setEnabled(fam != Family.NACA16)
            self.camber_loc_spin.setRange(2.5, 40.0) if five else self.camber_loc_spin.setRange(5.0, 95.0)
            for s, key in self._spins:
                s.setValue(getattr(g, key))
            self.closed_te_check.setChecked(g.closed_te)
            if self.airfoil_code_input.text() != g.code:
                self.airfoil_code_input.setText(g.code)
            self.description_label.setText(fam.description)
            self.le_info.setText(f"I = {g.le_index:.2f}")
            self.le_info.setToolTip("Leading-edge radius index; the plain 4-digit radius 1.1019 (t/c)\u00b2 is I = 6.")
        finally:
            self._syncing = False

    def sync_name(self):
        if self.session.elements:
            self.name_input.setText(self.session.elements[0].name)

    def sync_coords(self):
        text = self.session.coordinates_text
        if self.coords_text.toPlainText() != text:
            self._syncing = True
            try:
                self.coords_text.setPlainText(text)
            finally:
                self._syncing = False

    def sync_decimals(self):
        self._syncing = True
        try:
            self.decimal_spin.setValue(self.session.decimals)
        finally:
            self._syncing = False

    # -- compatibility helpers --
    def family(self):
        return self.session.generator.family.value

    def params(self):
        return self.session.generator.to_params()

    def set_params(self, p):
        g = self.session.generator
        g._commit(g._load(dict(g._values), p))

    # -- actions --
    def on_family_changed(self, *_):
        if not self._syncing:
            self.main.run(self.session.set_family, self.family_combo.currentData(), create=True)

    def apply_code(self):
        return self.main.run(self.session.apply_code, self.airfoil_code_input.text())

    def create_airfoil(self):
        def go():
            self._push_form()
            self.session.create_airfoil()
        return self.main.run(go)

    def apply_name(self):
        return self.main.run(self.session.set_name, self.name_input.text())

    def clear_coordinates(self):
        return self.main.run(self.session.clear_coordinates)


# ---------------------------------------------------------------------------
# Modify card
# ---------------------------------------------------------------------------
class ModifyTab(CardPage):
    def __init__(self, main):
        super().__init__(main)
        self.main = main
        self._syncing = False
        self.init_ui()

    @property
    def session(self):
        return self.main.session

    def _field(self, text, tip=""):
        f = QLineEdit(text)
        f.setMaximumWidth(110)
        if tip:
            f.setToolTip(tip)
        return f

    def init_ui(self):
        card = QWidget()
        outer = QVBoxLayout(card)
        outer.setContentsMargins(0, 0, 0, 0)
        h = QLabel("Modify Airfoil")
        h.setStyleSheet(HEADER)
        outer.addWidget(h)
        grid = QGridLayout()
        grid.setHorizontalSpacing(8)

        def row(r, col, label, field, unit, action):
            if action is None:
                lab = QLabel(label)
                lab.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
                grid.addWidget(lab, r, col)
            else:
                b = QPushButton(label)
                b.clicked.connect(action)
                grid.addWidget(b, r, col)
                field.returnPressed.connect(action)
                setattr(self, "btn_" + label.split(":")[0].strip().lower().replace(" ", "_").replace("\u03b4", "").strip("_"), b)
            grid.addWidget(field, r, col + 1)
            grid.addWidget(QLabel(unit), r, col + 2)

        self.name_field = self._field("NACA 2412")
        self.name_field.setMaximumWidth(220)
        self.num_points_field = self._field("201", "Positive: cubic spline, negative: linear interpolation")
        self.thickness_field = self._field("12")
        self.camber_field = self._field("2")
        self.scale_field = self._field("100")
        self.flap_chord_field = self._field("25")
        self.flap_deflection_field = self._field("10", "Positive deflection = trailing edge down")
        self.te_gap_field = self._field("0.5")
        self.pivot_x_field = self._field("25")
        self.pivot_y_field = self._field("0")
        self.rotate_field = self._field("0", "Positive angle = trailing edge down (about the pivot)")
        self.trans_x_field = self._field("0")
        self.trans_y_field = self._field("0")
        self.smooth_field = self._field("0.1", "Positive: smoothing spline (0.1 is mild), negative: 3-point filter")

        row(0, 0, "Name:", self.name_field, "", self.apply_name)
        row(1, 0, "Number of Points:", self.num_points_field, "[-]", self.apply_points)
        row(2, 0, "Thickness t/c:", self.thickness_field, "[%]", self.apply_thickness)
        row(3, 0, "Camber f/c:", self.camber_field, "[%]", self.apply_camber)
        row(4, 0, "Scale by:", self.scale_field, "[%]", self.apply_scale)
        row(5, 0, "Flap Chord x/c:", self.flap_chord_field, "[%]", None)
        row(6, 0, "Flap Deflection \u03b4:", self.flap_deflection_field, "[\u00b0]", self.apply_flap)
        self.flap_chord_field.returnPressed.connect(self.apply_flap)
        row(0, 3, "Trailing Edge Gap:", self.te_gap_field, "[%]", self.apply_te_gap)
        row(1, 3, "Pivot x:", self.pivot_x_field, "[%]", None)
        row(2, 3, "Pivot y:", self.pivot_y_field, "[%]", None)
        row(3, 3, "Rotate:", self.rotate_field, "[\u00b0]", self.apply_rotate)
        row(4, 3, "Translation x:", self.trans_x_field, "[%]", self.apply_trans_x)
        row(5, 3, "Translation y:", self.trans_y_field, "[%]", self.apply_trans_y)

        btns = QHBoxLayout()
        self.duplicate_btn = QPushButton("Duplicate")
        self.delete_btn = QPushButton("Delete")
        self.flip_y_btn = QPushButton("Flip y")
        self.smooth_y_btn = QPushButton("Smooth y")
        self.duplicate_btn.clicked.connect(self.duplicate)
        self.delete_btn.clicked.connect(self.delete)
        self.flip_y_btn.clicked.connect(self.flip)
        self.smooth_y_btn.clicked.connect(self.smooth)
        self.smooth_field.returnPressed.connect(self.smooth)
        for b in (self.duplicate_btn, self.delete_btn, self.flip_y_btn, self.smooth_y_btn):
            btns.addWidget(b)
        btns.addWidget(self.smooth_field)
        grid.addLayout(btns, 6, 3, 1, 3)

        el = QVBoxLayout()
        el.addWidget(QLabel("Element:"))
        self.element_list = QListWidget()
        self.element_list.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.element_list.setMaximumWidth(220)
        self.element_list.itemSelectionChanged.connect(self.on_selection_changed)
        el.addWidget(self.element_list)
        grid.addLayout(el, 0, 6, 7, 1)
        grid.setColumnStretch(7, 1)
        outer.addLayout(grid)
        note = QLabel("Press a button or Enter in a field to apply it to the selected element(s). "
                      "Thickness and camber keep the other property unchanged.")
        note.setWordWrap(True)
        outer.addWidget(note)
        self.set_card(card)

        # field -> ModifySettings key
        self.fields = {"name": self.name_field, "num_points": self.num_points_field,
                       "thickness": self.thickness_field, "camber": self.camber_field,
                       "scale": self.scale_field, "flap_chord": self.flap_chord_field,
                       "flap_deflection": self.flap_deflection_field, "te_gap": self.te_gap_field,
                       "pivot_x": self.pivot_x_field, "pivot_y": self.pivot_y_field,
                       "rotate": self.rotate_field, "translate_x": self.trans_x_field,
                       "translate_y": self.trans_y_field, "smooth": self.smooth_field}
        for key, f in self.fields.items():
            f.editingFinished.connect(lambda key=key: self._push_field(key))

    # -- widget -> session --
    def _push_field(self, key):
        """Store a field that holds a valid value (invalid text is reported only
        when its button is pressed, as before)."""
        if self._syncing:
            return
        text = self.fields[key].text()
        try:
            value = text if key == "name" else check(key, text)
        except PythonFoilError:
            return
        if self.session.modify_settings.to_dict()[key] != value:
            self.main.run(self.session.modify_settings.update, **{key: value})

    # -- session -> widgets --
    def sync_fields(self):
        values = self.session.modify_settings.to_dict()
        self._syncing = True
        try:
            for key, f in self.fields.items():
                v = values[key]
                if key == "name":
                    if f.text() != v:
                        f.setText(v)
                    continue
                try:
                    same = check(key, f.text()) == v
                except PythonFoilError:
                    same = False
                if not same:
                    f.setText(fmt_value(v))
        finally:
            self._syncing = False

    def refresh(self, elements=None, keep_selection=None):
        """Rebuild the element list from the session."""
        elements = self.session.elements if elements is None else elements
        self.element_list.blockSignals(True)
        try:
            self.element_list.clear()
            for i, e in enumerate(elements):
                self.element_list.addItem(f"Element {i + 1}: {e.name}")
        finally:
            self.element_list.blockSignals(False)
        self.sync_selection()

    def sync_selection(self):
        self.element_list.blockSignals(True)
        try:
            sel = set(self.session.selection)
            for i in range(self.element_list.count()):
                self.element_list.item(i).setSelected(i in sel)
        finally:
            self.element_list.blockSignals(False)

    def update_fields(self, elements=None):
        self.sync_fields()

    def selected_indices(self):
        return sorted(self.element_list.row(i) for i in self.element_list.selectedItems())

    def pivot(self):
        px, py = self.session.pivot
        return px / 100.0, py / 100.0

    def on_selection_changed(self):
        self.main.run(self.session.select, self.selected_indices())

    # -- actions (the session validates the field text) --
    def apply_name(self):
        return self.main.run(self.session.rename, self.name_field.text())

    def apply_points(self):
        return self.main.run(self.session.repanel, self.num_points_field.text())

    def apply_thickness(self):
        return self.main.run(self.session.set_thickness, self.thickness_field.text())

    def apply_camber(self):
        return self.main.run(self.session.set_camber, self.camber_field.text())

    def apply_scale(self):
        return self.main.run(self.session.scale, self.scale_field.text())

    def apply_flap(self):
        return self.main.run(self.session.flap, self.flap_chord_field.text(), self.flap_deflection_field.text())

    def apply_te_gap(self):
        return self.main.run(self.session.set_te_gap, self.te_gap_field.text())

    def apply_rotate(self):
        return self.main.run(self.session.rotate, self.rotate_field.text(),
                             pivot=(self.pivot_x_field.text(), self.pivot_y_field.text()))

    def apply_trans_x(self):
        return self.main.run(self.session.translate_x, self.trans_x_field.text())

    def apply_trans_y(self):
        return self.main.run(self.session.translate_y, self.trans_y_field.text())

    def flip(self):
        return self.main.run(self.session.flip_y, self.pivot_y_field.text())

    def smooth(self):
        return self.main.run(self.session.smooth, self.smooth_field.text())

    def duplicate(self):
        return self.main.run(self.session.duplicate)

    def delete(self):
        return self.main.run(self.session.delete)


# ---------------------------------------------------------------------------
# Main window
# ---------------------------------------------------------------------------
class MainWindow(QMainWindow):
    MAX_UNDO = Session.MAX_UNDO

    def __init__(self, session=None):
        super().__init__()
        self.setWindowTitle("pythonFoil - Airfoil Geometry Tool")
        self.session = session if session is not None else Session()

        central = QWidget()
        self.setCentralWidget(central)
        vbox = QVBoxLayout(central)
        vbox.setContentsMargins(6, 6, 6, 6)

        self.tabs = QTabWidget()
        self.geometry_tab = GeometryTab(self)
        self.modify_tab = ModifyTab(self)
        self.tabs.addTab(self.geometry_tab, "Geometry")
        self.tabs.addTab(self.modify_tab, "Modify")
        self.tabs.currentChanged.connect(self.on_tab_changed)

        self.canvas = AirfoilCanvas(central)
        plot_box = QWidget()
        pv = QVBoxLayout(plot_box)
        pv.setContentsMargins(0, 0, 0, 0)
        hint = QLabel("Mouse wheel zooms at the cursor; double-click the plot to fit.")
        pv.addWidget(hint)
        pv.addWidget(self.canvas, 1)

        splitter = QSplitter(Qt.Vertical)
        splitter.addWidget(self.tabs)
        splitter.addWidget(plot_box)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setChildrenCollapsible(False)
        vbox.addWidget(splitter, 1)
        self.splitter = splitter

        # bottom button rows (one per card, like JavaFoil)
        self.button_stack = QStackedWidget()
        geo_row = QWidget()
        g = QHBoxLayout(geo_row)
        g.setContentsMargins(0, 0, 0, 0)
        self.update_view_btn = QPushButton("Update View")
        self.copy_text_btn = QPushButton("Copy (Text)")
        self.paste_text_btn = QPushButton("Paste (Text)")
        self.open_btn = QPushButton("Open...")
        self.save_btn = QPushButton("Save...")
        self.save_dat_btn = QPushButton("Save .dat...")
        self.save_dat_btn.setToolTip("Save element 1 as Selig coordinates (.dat), the format XFOIL and most airfoil tools read.")
        self.print_btn = QPushButton("Print...")
        self.compare_btn = QPushButton("Compare...")
        self.update_view_btn.clicked.connect(self.update_view)
        self.copy_text_btn.clicked.connect(self.copy_text)
        self.paste_text_btn.clicked.connect(self.paste_text)
        self.open_btn.clicked.connect(lambda: self.open_file())
        self.save_btn.clicked.connect(lambda: self.save_file())
        self.save_dat_btn.clicked.connect(lambda: self.save_file(fmt="dat"))
        self.print_btn.clicked.connect(lambda: self.print_airfoil())
        self.compare_btn.clicked.connect(lambda: self.compare_file())
        for b in (self.update_view_btn, self.copy_text_btn, self.paste_text_btn, self.open_btn,
                  self.save_btn, self.save_dat_btn, self.print_btn, self.compare_btn):
            g.addWidget(b)
        g.addStretch(1)
        mod_row = QWidget()
        m = QHBoxLayout(mod_row)
        m.setContentsMargins(0, 0, 0, 0)
        self.undo_btn = QPushButton("Undo")
        self.undo_btn.clicked.connect(self.undo)
        self.history_combo = QComboBox()
        self.history_combo.setMinimumWidth(220)
        self.history_combo.setToolTip("Airfoils created or opened in this session; pick one to load it.")
        self.history_combo.activated.connect(self.load_history)
        self.modify_copy_btn = QPushButton("Copy (Text)")
        self.modify_copy_btn.clicked.connect(self.copy_modify_text)
        m.addWidget(self.undo_btn)
        m.addWidget(self.history_combo)
        m.addWidget(self.modify_copy_btn)
        m.addStretch(1)
        self.button_stack.addWidget(geo_row)
        self.button_stack.addWidget(mod_row)
        vbox.addWidget(self.button_stack)
        # keep the original attribute names for the Modify card's bottom row
        self.modify_tab.undo_btn = self.undo_btn
        self.modify_tab.airfoil_dropdown = self.history_combo
        self.modify_tab.copy_text_btn = self.modify_copy_btn

        self.status = QLabel("")
        self.status.setWordWrap(True)
        vbox.addWidget(self.status)
        QShortcut(QKeySequence.Undo, self, activated=self.undo)

        self.setStyleSheet(f"""
            QMainWindow, QWidget {{ background-color: {BG}; }}
            QLineEdit, QPlainTextEdit, QComboBox, QSpinBox, QDoubleSpinBox, QListWidget {{
                background-color: white; border: 1px solid gray; padding: 2px; }}
            QLineEdit:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled {{ background-color: #EEE6D2; color: #888; }}
            QPushButton {{ background-color: #D4C4A8; border: 1px solid gray; padding: 4px 8px; font-weight: bold; }}
            QPushButton:hover {{ background-color: #E8D4A2; }}
            QLabel {{ color: #333333; }}
            QLabel:disabled {{ color: #999999; }}
            QTabWidget::tab-bar {{ alignment: center; }}
        """)

        # show the session's current state, then follow its changes
        self._unsubscribe = self.session.subscribe(self._on_session_event)
        self.sync_all(refit=True)
        self._fit_to_screen()
        top = max(self.geometry_tab.sizeHint().height(), self.modify_tab.sizeHint().height()) + 40
        self.splitter.setSizes([top, max(300, self.height() - top - 120)])

    # -- window --
    def _fit_to_screen(self):
        scr = QApplication.primaryScreen()
        if scr is None:
            self.resize(1400, 950)
            return
        av = scr.availableGeometry()
        w = min(1500, int(av.width() * 0.92))
        h = min(1050, int(av.height() * 0.92))
        self.resize(w, h)
        self.move(av.x() + (av.width() - w) // 2, av.y() + (av.height() - h) // 2)

    def closeEvent(self, event):
        self._unsubscribe()
        super().closeEvent(event)

    # -- session binding --
    def run(self, func, *args, **kwargs):
        """Call a session method from a widget; errors are already shown in the
        status line by the session. Returns True on success."""
        try:
            func(*args, **kwargs)
            return True
        except PythonFoilError:
            return False
        except Exception as e:      # never let an unexpected error close the window
            self.show_error(f"Unexpected error: {e}")
            return False

    def sync_all(self, refit=False):
        self.geometry_tab.sync_from_session()
        self.geometry_tab.sync_decimals()
        self.geometry_tab.sync_name()
        self.geometry_tab.sync_coords()
        self.modify_tab.refresh()
        self.modify_tab.sync_fields()
        self._sync_history()
        self.canvas.compare = self.session.comparison
        self._show_message()
        self._replot(refit)

    def _on_session_event(self, ev):
        name = ev.name
        if name == "elements":
            self.modify_tab.refresh()
            self.geometry_tab.sync_name()
            self.geometry_tab.sync_coords()
            self._replot(ev.refit)
        elif name == "selection":
            self.modify_tab.sync_selection()
            self._replot(False)
        elif name == "generator":
            self.geometry_tab.sync_from_session()
        elif name == "modify_settings":
            self.modify_tab.sync_fields()
            if self.canvas.pivot != self.modify_tab.pivot():
                self._replot(False)
        elif name == "coordinates_text":
            self.geometry_tab.sync_coords()
        elif name == "decimals":
            self.geometry_tab.sync_decimals()
        elif name == "compare":
            self.canvas.set_compare(self.session.comparison)
            if ev.reset_zoom:
                self.canvas.reset_zoom()
        elif name == "history":
            self._sync_history()
        elif name == "message":
            self._show_message()

    def _show_message(self):
        msg = self.session.message
        if msg.is_error:
            self.status.setStyleSheet("color: #B00020; font-weight: bold;")
        else:
            self.status.setStyleSheet("color: #204020;")
        self.status.setText(str(msg))

    def _sync_history(self):
        hist = self.session.history
        self.history_combo.blockSignals(True)
        try:
            self.history_combo.clear()
            for h in hist:
                self.history_combo.addItem(h.name)
            self.history_combo.setCurrentIndex(len(hist) - 1)
        finally:
            self.history_combo.blockSignals(False)

    # -- compatibility accessors --
    @property
    def elements(self):
        return list(self.session.elements)

    def elements_copy(self):
        return [e.copy() for e in self.session.elements]

    @property
    def undo_stack(self):
        return list(self.session._undo)

    @property
    def history(self):
        return [(h.name, list(h.elements)) for h in self.session.history]

    def set_elements(self, elements, record=True, refit=True, selection=None):
        from ..airfoil import Airfoil
        els = [e if isinstance(e, Airfoil) else Airfoil(e.x, e.y, e.name) for e in elements]
        self.session._set_elements(els, record=record, refit=refit, selection=selection)

    def refresh_coordinates(self):
        self.geometry_tab.sync_coords()

    def _replot(self, refit):
        modify = self.tabs.currentIndex() == 1
        els = self.session.elements
        self.canvas.set_data(els, plotting.session_title(els), selected=self.session.selection,
                             mode="modify" if modify else "geometry",
                             pivot=self.modify_tab.pivot(), refit=refit)

    def refresh_plot_keep_view(self):
        self._replot(refit=False)

    def on_tab_changed(self, index):
        self.button_stack.setCurrentIndex(index)
        if index == 1:
            self.modify_tab.sync_fields()
        self._replot(refit=False)

    def show_error(self, msg):
        self.session._set_message(msg, "error")
        return False

    def show_info(self, msg):
        self.session._set_message(msg, "info")
        return True

    # -- Geometry card buttons --
    def update_view(self):
        """Take the coordinates from the text field (like JavaFoil) and redraw."""
        return self.run(self.session.update_view, self.geometry_tab.coords_text.toPlainText(),
                        self.geometry_tab.name_input.text())

    def copy_text(self):
        return self.run(self.session.copy_text)

    def paste_text(self):
        return self.run(self.session.paste_text, QApplication.clipboard().text())

    def open_file(self, path=None):
        if path is None:
            path, _ = QFileDialog.getOpenFileName(self, "Open airfoil", "",
                                                  "Airfoil files (*.txt *.dat *.xml *.csv);;All files (*)")
            if not path:
                return False
        return self.run(self.session.open_file, path)

    SAVE_FILTERS = ("JavaFoil text (*.txt);;Selig coordinates (*.dat);;JavaFoil XML (*.xml);;CSV (*.csv);;"
                    "DXF drawing (*.dxf);;IGES curve (*.igs *.iges)")

    DAT_FILTER = "Selig coordinates (*.dat)"

    def save_file(self, path=None, chord=None, fmt=None):
        """Save the airfoil. `fmt="dat"` is the "Save .dat..." button: the dialog offers
        only .dat and the file always gets the .dat extension."""
        if not self.session.elements:
            return self.show_error("There is no airfoil to save.")
        if fmt is not None:
            fmt = str(fmt).lower().lstrip(".")
        if path is None:
            path, flt = QFileDialog.getSaveFileName(
                self, "Save airfoil as .dat" if fmt == "dat" else "Save airfoil",
                self.session.elements[0].name.replace(" ", "_"),
                self.DAT_FILTER if fmt == "dat" else self.SAVE_FILTERS)
            if not path:
                return False
            ext = os.path.splitext(path)[1].lower()
            if fmt is None and ext not in _SAVE_EXTENSIONS:
                # no extension, or a dot inside the airfoil name ("t=12.5"): use the chosen type
                path += "." + flt.split("*.")[1].split(")")[0].split(" ")[0]
        if fmt is not None and os.path.splitext(path)[1].lower() != "." + fmt:
            path += "." + fmt
        ext = os.path.splitext(path)[1].lower()
        if ext in (".dxf", ".igs", ".iges") and chord is None:
            chord, ok = QInputDialog.getDouble(self, "Chord length",
                                               "Chord length for the CAD file [mm]:", 100.0, 0.001, 1e6, 3)
            if not ok:
                return False
        return self.run(self.session.save_file, path, chord=chord or 100.0)

    def print_airfoil(self, printer=None):
        if not self.session.elements:
            return self.show_error("There is no airfoil to print.")
        if printer is None:
            printer = QPrinter(QPrinter.HighResolution)
            dlg = QPrintDialog(printer, self)
            if dlg.exec_() != QPrintDialog.Accepted:
                return False

        def go():
            print_session(self.session, printer=printer, image=self.canvas.render_image())
            self.session._info("Airfoil sent to the printer.")
        return self.run(go)

    def compare_file(self, path=None):
        if path is None:
            path, _ = QFileDialog.getOpenFileName(self, "Compare with airfoil (Cancel removes the comparison)", "",
                                                  "Airfoil files (*.txt *.dat *.xml *.csv);;All files (*)")
            if not path:
                if self.session.comparison is not None:
                    return self.run(self.session.clear_compare)
                return False
        return self.run(self.session.compare, path)

    # -- Modify card buttons --
    def undo(self):
        return self.run(self.session.undo)

    def load_history(self, index):
        if 0 <= index < len(self.session.history):
            self.run(self.session.load_history, index)

    def copy_modify_text(self):
        return self.run(self.session.copy_report)


def main(argv=None):
    from . import main as _gui_main
    return _gui_main(argv)


if __name__ == '__main__':
    main()
