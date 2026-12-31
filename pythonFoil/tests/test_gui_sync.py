"""GUI <-> API synchronisation tests (offscreen; skipped without PyQt5)."""
import os
import sys
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

import pythonfoil as pf  # noqa: E402

try:
    import PyQt5  # noqa: F401
    from pythonfoil.gui import GuiApp
except ImportError:      # pragma: no cover
    GuiApp = None


@unittest.skipIf(GuiApp is None, "PyQt5 not installed")
class TestGuiSync(unittest.TestCase):
    def setUp(self):
        self.app = GuiApp(show=False)
        self.w, self.s = self.app.window, self.app.session
        self.g, self.m = self.w.geometry_tab, self.w.modify_tab

    def tearDown(self):
        self.app.close()

    def items(self):
        lst = self.m.element_list
        return [lst.item(i).text() for i in range(lst.count())]

    def test_api_changes_show_in_gui(self):
        s = self.s
        s.create_airfoil("23112")
        self.assertEqual(self.g.family_combo.currentData(), "naca5r")
        self.assertEqual(self.g.name_input.text(), "NACA 23112")
        self.assertEqual(self.g.airfoil_code_input.text(), "23112")
        self.assertEqual(self.w.canvas.title, "NACA 23112")
        s.duplicate().translate(90, 0)
        self.assertEqual(self.items(), ["Element 1: NACA 23112", "Element 2: NACA 23112 copy"])
        self.assertEqual(self.m.selected_indices(), [1])
        self.assertEqual(self.m.trans_x_field.text(), "90")
        s.set_pivot(50, 2)
        self.assertEqual((self.m.pivot_x_field.text(), self.m.pivot_y_field.text()), ("50", "2"))
        self.assertEqual(self.w.canvas.pivot, (0.5, 0.02))
        s.decimals = 3
        self.assertEqual(self.g.decimal_spin.value(), 3)
        self.assertEqual(self.g.coords_text.toPlainText(), s.coordinates_text)
        s.generator.update(family="naca16", design_cl=0.5)
        self.assertEqual(self.g.family_combo.currentData(), "naca16")
        self.assertEqual(self.g.cl_spin.value(), 0.5)
        self.assertFalse(self.g.camber_loc_spin.isEnabled())
        s.compare(pf.naca("0012"))
        self.assertEqual(self.w.canvas.compare.name, "NACA 0012")
        self.assertEqual(self.w.history_combo.count(), len(s.history))
        with self.assertRaises(pf.ValidationError):
            s.scale(-1)
        self.assertTrue(self.w.status.text().startswith("Error: Scale:"))

    def test_gui_actions_reach_session(self):
        s, g, m, w = self.s, self.g, self.m, self.w
        g.family_combo.setCurrentIndex(2)
        self.assertEqual(s.airfoil.name, "NACA 23012")
        g.thickness_spin.setValue(15.0)
        self.assertEqual(s.generator.thickness, 15.0)
        g.create_btn.click()
        self.assertEqual(s.airfoil.name, "NACA 23015")
        g.airfoil_code_input.setText("4415")
        g.airfoil_code_input.textEdited.emit("4415")
        g.create_btn.click()
        self.assertEqual((s.airfoil.name, s.generator.family), ("NACA 4415", "naca4"))
        m.duplicate_btn.click()
        m.element_list.item(0).setSelected(True)
        self.assertEqual(s.selection, [0, 1])
        m.scale_field.setText("50")
        m.btn_scale_by.click()
        self.assertEqual(s.message.text, "Scaling by 50.0% applied to element(s) 1, 2.")
        m.thickness_field.setText("abc")
        getattr(m, "btn_thickness_t/c").click()
        self.assertEqual(w.status.text(), "Error: Thickness: 'abc' is not a number.")
        w.undo_btn.click()
        self.assertEqual(s.message.text, "Last change undone.")
        g.coords_text.setPlainText("0 0\n0.5 0.08\n1 0\n0.5 -0.04\n0 0")
        self.assertEqual(s.coordinates_text, g.coords_text.toPlainText())
        w.update_view_btn.click()
        self.assertEqual(len(s.airfoil), 5)
        w.history_combo.activated.emit(0)
        self.assertEqual(s.airfoil.name, "NACA 2412")

    def test_files_print_and_view(self):
        with tempfile.TemporaryDirectory() as d:
            self.w.save_file(os.path.join(d, "a.dxf"), chord=120)
            self.assertEqual(self.s.message.text, "Saved a.dxf (chord 120 mm).")
            self.w.open_file(os.path.join(d, "a.dxf"))           # unsupported for reading
            self.assertTrue(self.s.message.is_error)
            self.s.print_airfoil(pdf_path=os.path.join(d, "p.pdf"))
            self.assertGreater(os.path.getsize(os.path.join(d, "p.pdf")), 1000)
            self.app.show_tab("modify").zoom(2.0)
            self.assertAlmostEqual(self.app.zoom_level, 2.0)
            self.app.reset_zoom()
            self.assertEqual(self.app.zoom_level, 1.0)
            self.app.save_plot(os.path.join(d, "plot.png"))
            self.assertTrue(os.path.exists(os.path.join(d, "plot.png")))

    def test_window_on_existing_session(self):
        s = pf.Session("0012-74").duplicate()
        app = GuiApp(s, show=False)
        try:
            self.assertEqual(app.window.modify_tab.element_list.count(), 2)
            self.assertEqual(app.window.geometry_tab.family_combo.currentData(), "naca4mod")
        finally:
            app.close()


if __name__ == "__main__":
    unittest.main()
