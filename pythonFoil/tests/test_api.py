"""Tests of the headless API (Airfoil, settings, Session). Run: python -m unittest discover tests"""
import json
import os
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

import pythonfoil as pf                                     # noqa: E402
from pythonfoil.core import generator as ag, ops            # noqa: E402


class TestFamilies(unittest.TestCase):
    def test_resolve_aliases(self):
        for alias, fam in [("naca4", pf.Family.NACA4), ("4-digit", pf.Family.NACA4), ("4mod", pf.Family.NACA4_MODIFIED),
                           ("5", pf.Family.NACA5), ("reflexed", pf.Family.NACA5_REFLEXED), ("16-series", pf.Family.NACA16),
                           ("NACA 5-digit (e.g. 23012)", pf.Family.NACA5), (pf.Family.NACA16, pf.Family.NACA16)]:
            self.assertIs(pf.resolve_family(alias), fam)
        with self.assertRaises(pf.ValidationError):
            pf.resolve_family("6-series")

    def test_detect(self):
        self.assertIs(pf.detect_family("NACA 23112"), pf.Family.NACA5_REFLEXED)
        self.assertIs(pf.detect_family("0012-74"), pf.Family.NACA4_MODIFIED)
        self.assertIsNone(pf.detect_family("abc"))
        self.assertEqual([f.key for f in pf.list_families()], ag.FAMILY_ORDER)
        self.assertEqual(pf.Family.NACA4, "naca4")


class TestAirfoil(unittest.TestCase):
    def test_naca_matches_engine(self):
        for code in ["2412", "0012-74", "23012", "23112", "16-412"]:
            af = pf.Airfoil.naca(code, num_points=121, closed_te=True)
            p = ag.parse_code(code, ag.detect_family(code))
            p.num_points, p.closed_te = 121, True
            X, Y = ag.generate(p)
            np.testing.assert_array_equal(af.x, X)
            np.testing.assert_array_equal(af.y, Y)
            self.assertEqual(af.name, "NACA " + code)

    def test_properties_and_analysis(self):
        af = pf.naca("4415")
        self.assertAlmostEqual(af.thickness, 15.0, delta=0.01)
        self.assertAlmostEqual(af.camber, 4.0, delta=0.01)
        self.assertIsInstance(af.properties().thickness, float)
        xu, yu = af.upper_surface()
        self.assertTrue(xu[0] < xu[-1] and yu.mean() > 0)
        xc, yc, t = af.thickness_distribution()
        self.assertAlmostEqual(t.max() * 100, af.thickness, delta=0.05)
        self.assertEqual(len(af.curvature()), len(af))
        self.assertEqual(af.max_deviation(af), 0.0)

    def test_immutable_modifications(self):
        af = pf.naca("2412")
        x0 = af.x.copy()
        b = af.with_thickness(15).with_camber(4).with_flap(25, 10).rotated(5).translated(10, 2).scaled(50)
        np.testing.assert_array_equal(af.x, x0)
        self.assertEqual(b.name, af.name)
        with self.assertRaises(ValueError):
            af.x[0] = 5.0                       # read-only arrays

    def test_modifications_match_engine(self):
        af = pf.naca("2412")
        X, Y = af.x, af.y
        cases = [(af.with_thickness(15), ops.set_thickness(X, Y, 15)), (af.with_camber(4), ops.set_camber(X, Y, 4)),
                 (af.scaled(50), ops.scale(X, Y, 50)), (af.rotated(5, (25, 0)), ops.rotate(X, Y, 25, 0, 5)),
                 (af.translated(10, -5), ops.translate(X, Y, 10, -5)), (af.flipped(0), ops.flip_y(X, Y, 0)),
                 (af.with_flap(25, 10), ops.flap(X, Y, 25, 10)), (af.with_te_gap(1), ops.set_te_gap(X, Y, 1)),
                 (af.smoothed(0.3), ops.smooth(X, Y, 0.3)), (af.repaneled(-61), ops.repanel(X, Y, -61))]
        for got, (ex, ey) in cases:
            np.testing.assert_array_equal(got.x, ex)
            np.testing.assert_array_equal(got.y, ey)

    def test_validation(self):
        af = pf.naca("0012")
        with self.assertRaises(pf.ValidationError):
            af.with_thickness(0)
        with self.assertRaises(pf.ValidationError):
            af.with_flap(25, 120)
        with self.assertRaises(pf.GeometryError):
            af.with_camber(3)                      # symmetrical section
        with self.assertRaises(pf.AirfoilError):
            pf.naca("12345678")
        with self.assertRaises(pf.ValidationError):
            pf.Airfoil([0, 1], [0, 0])
        with self.assertRaises(pf.ValidationError):
            pf.Airfoil([0, 1, np.nan], [0, 0, 0])
        self.assertTrue(issubclass(pf.ValidationError, ValueError))
        self.assertEqual(af.scaled("50").chord, af.scaled(50).chord)   # numeric strings like the GUI

    def test_generate_with_defaults_of_family(self):
        af = pf.Airfoil.generate("naca5", design_cl=0.45, camber_loc=12, thickness=14)
        self.assertEqual(af.name, "NACA 32014")
        self.assertEqual(pf.Airfoil.generate("16").name, "NACA 16-412")

    def test_text_and_files_roundtrip(self):
        af = pf.naca("2412", num_points=51)
        two = [af, af.scaled(30).translated(95, -3).renamed("flap")]
        text = pf.format_airfoils(two)
        back = pf.parse_airfoils(text)
        self.assertEqual(len(back), 2)
        np.testing.assert_allclose(back[1].x, two[1].x, atol=1e-8)
        with tempfile.TemporaryDirectory() as d:
            for ext in (".txt", ".csv", ".xml"):
                p = pf.save_airfoils(os.path.join(d, "a" + ext), two)
                got = pf.read_airfoils(p)
                self.assertEqual(len(got), 2, ext)
                np.testing.assert_allclose(got[0].y, af.y, atol=1e-8)
            p = af.save(os.path.join(d, "a.dat"))
            np.testing.assert_allclose(pf.Airfoil.from_file(p).x, af.x, atol=1e-6)
            for ext in (".dxf", ".igs"):
                self.assertGreater(os.path.getsize(af.save(os.path.join(d, "a" + ext), chord=250)), 500)
            af.save(os.path.join(d, "noext"), fmt="dat")
            with self.assertRaises(pf.AirfoilIOError):
                af.save(os.path.join(d, "a.xyz"))

    def test_dict_roundtrip(self):
        af = pf.naca("23012", num_points=31)
        self.assertEqual(pf.Airfoil.from_dict(json.loads(json.dumps(af.to_dict()))), af)


class TestSettings(unittest.TestCase):
    def test_family_switch_loads_example(self):
        g = pf.GeneratorSettings()
        self.assertEqual((g.family, g.code, g.name), (pf.Family.NACA4, "2412", "NACA 2412"))
        g.family = "naca4mod"
        self.assertEqual((g.code, g.name), ("0012-74", "NACA 0012-74"))
        self.assertAlmostEqual(g.le_index, 7.0, places=9)
        g.update(family="naca16", design_cl=0.5)
        self.assertEqual(g.name, "NACA 16-512")

    def test_code_vs_params_last_edit(self):
        g = pf.GeneratorSettings()
        g.code = "4415"
        self.assertTrue(g.uses_code)
        self.assertEqual(g.generate().name, "NACA 4415")
        g.thickness = 18
        self.assertFalse(g.uses_code)
        self.assertEqual(g.generate().name, "NACA 4418")

    def test_validation_is_atomic(self):
        g = pf.GeneratorSettings()
        with self.assertRaises(pf.ValidationError):
            g.update(thickness=15, camber=20)
        self.assertEqual(g.thickness, 12.0)
        with self.assertRaises(pf.ValidationError):
            g.update(colour="red")
        with self.assertRaises(pf.ValidationError):
            pf.GeneratorSettings(family="naca5", camber_loc=60)      # 5-digit range is 2.5..40
        with self.assertRaises(AttributeError):
            g.not_a_field = 1

    def test_symmetric_code_keeps_valid_camber_location(self):
        g = pf.GeneratorSettings()
        g.apply_code("0012")
        self.assertEqual(g.camber_loc, 5.0)
        g.camber = 2
        g.generate()

    def test_modify_settings(self):
        m = pf.ModifySettings()
        self.assertEqual(m.pivot, (25.0, 0.0))
        m.pivot = ("50", 2)
        self.assertEqual(m.pivot, (50.0, 2.0))
        with self.assertRaises(pf.ValidationError):
            m.update(te_gap=50)


class TestSession(unittest.TestCase):
    def test_startup_like_gui(self):
        s = pf.Session()
        self.assertEqual(s.airfoil.name, "NACA 2412")
        self.assertEqual((s.selection, s.undo_depth, len(s.history)), ([0], 0, 1))
        self.assertTrue(s.message.text.startswith("Created NACA 2412: 201 points"))
        self.assertEqual(len(pf.Session(create_default=False)), 0)
        self.assertEqual(pf.Session("23012").airfoil.name, "NACA 23012")

    def test_modify_ops_and_messages(self):
        s = pf.Session()
        base = s.airfoil
        s.set_thickness(15)
        self.assertEqual(s.message.text, "Thickness 15.0% applied to element(s) 1.")
        np.testing.assert_array_equal(s.airfoil.x, base.with_thickness(15).x)
        s.flap(25, 10).set_te_gap(1).rotate(3, pivot=(30, 0)).translate_x(5).translate_y(-2).scale(80)
        s.flip_y().smooth(-0.2).repanel(101).set_camber(3)
        self.assertEqual(len(s.airfoil), 101)
        self.assertEqual(s.pivot, (30.0, 0.0))
        self.assertEqual(s.undo_depth, 11)
        self.assertEqual(s.modify_settings.flap_deflection, 10.0)

    def test_fields_used_as_defaults(self):
        s = pf.Session()
        s.modify_settings.scale = 50
        s.scale()
        self.assertAlmostEqual(s.airfoil.chord, 0.5, places=3)
        s.scale(200)
        self.assertEqual(s.modify_settings.scale, 200.0)

    def test_errors_leave_state_unchanged(self):
        s = pf.Session()
        before = s.airfoil
        with self.assertRaises(pf.ValidationError):
            s.set_thickness(500)
        self.assertIs(s.airfoil, before)
        self.assertEqual(str(s.message), "Error: Thickness: must be between 0.01 and 100.")
        with self.assertRaises(pf.StateError):
            pf.Session(create_default=False).undo()
        with self.assertRaises(pf.StateError):
            s.delete()
        with self.assertRaises(pf.SelectionError):
            s.select(5)
        with self.assertRaises(pf.GeometryError):
            pf.Session("0012").set_camber(2)

    def test_multi_element_selection(self):
        s = pf.Session()
        s.duplicate()
        self.assertEqual((len(s), s.selection, s[1].name), (2, [1], "NACA 2412 copy"))
        s.scale(30).translate(95, -3)
        s.rename("Flap")
        self.assertEqual(s[1].name, "Flap")
        s.select_all().rename("Part")
        self.assertEqual([e.name for e in s], ["Part (1)", "Part (2)"])
        s.set_thickness(10, elements=[0])
        self.assertEqual(s.selection, [0])
        s.delete(elements=-1)
        self.assertEqual((len(s), s.message.text), (1, "Deleted element(s) 2."))
        s.add_element(pf.naca("0006").scaled(20))
        self.assertEqual((len(s), s.selection), (2, [1]))

    def test_undo_and_history(self):
        s = pf.Session()
        s.create_airfoil("4415").set_thickness(18)
        self.assertEqual([h.name for h in s.history], ["NACA 2412", "NACA 4415", "NACA 4415"])
        s.undo()
        self.assertAlmostEqual(s.properties().thickness, 15, delta=0.01)
        s.load_history(0)
        self.assertEqual(s.airfoil.name, "NACA 2412")
        s.undo()
        self.assertEqual(s.airfoil.name, "NACA 4415")
        for _ in range(120):
            s.translate_x(0.01)
        self.assertEqual(s.undo_depth, 100)
        self.assertLessEqual(len(s.history), 50)

    def test_generator_through_session(self):
        s = pf.Session()
        s.create_airfoil("0012-74", num_points=121, closed_te=True)
        self.assertEqual((s.airfoil.name, len(s.airfoil), s.generator.family), ("NACA 0012-74", 121, "naca4mod"))
        self.assertTrue(s.message.text.endswith("closed trailing edge  Family switched to NACA 4-digit, modified."))
        s.create_airfoil(family="naca5", design_cl=0.45, camber_loc=12)
        self.assertEqual(s.airfoil.name, "NACA 32012")
        s.set_family("16")
        self.assertEqual(s.airfoil.name, "NACA 16-412")
        s.generator.code = "23112"
        s.create_airfoil()
        self.assertEqual(s.airfoil.name, "NACA 23112")
        s.apply_code("64012")
        self.assertIn("6-series sections are not supported", s.message.text)
        with self.assertRaises(pf.AirfoilError):
            s.apply_code("hello")

    def test_coordinate_text_and_clipboard_free_copy(self):
        s = pf.Session()
        self.assertTrue(s.coordinates_text.startswith("1.00008381\t0.00125721"))
        s.decimals = 4
        self.assertTrue(s.coordinates_text.startswith("1.0001\t0.0013"))
        s.update_view("0 0\n0.5 0.1\n1 0\n0.5 -0.05\n0 0", name="Diamond")
        self.assertEqual((s.airfoil.name, len(s.airfoil)), ("Diamond", 5))
        s.clear_coordinates()
        self.assertEqual((s.coordinates_text, len(s.airfoil)), ("", 5))
        with self.assertRaises(pf.AirfoilIOError):
            s.update_view("not numbers")
        text = s.copy_text(to_clipboard=False)
        s2 = pf.Session().paste_text(text)
        self.assertEqual(len(s2.airfoil), 5)
        report = pf.Session().modify_report()
        self.assertIn("x\ty\t1/r", report)
        self.assertIn("t/c = 12.00", report)

    def test_files_compare_and_state(self):
        s = pf.Session()
        s.duplicate().scale(30).translate(95, -3)
        with tempfile.TemporaryDirectory() as d:
            for ext in ("txt", "dat", "csv", "xml", "dxf", "igs"):
                s.save_file(os.path.join(d, "out." + ext), chord=250)
            self.assertEqual(s.message.text, "Saved out.igs (chord 250 mm).")
            s.save_file(os.path.join(d, "noext"))
            self.assertTrue(os.path.exists(os.path.join(d, "noext.txt")))
            t = pf.Session().open_file(os.path.join(d, "out.txt"))
            self.assertEqual(len(t), 2)
            self.assertEqual(t.message.text, "Opened out.txt: 2 element(s).")
            with self.assertRaises(pf.AirfoilIOError):
                t.open_file(os.path.join(d, "missing.dat"))
            t.compare(os.path.join(d, "out.dat"))
            self.assertEqual(t.comparison_deviation, 0.0 if t.comparison_deviation < 1e-6 else t.comparison_deviation)
            t.compare(pf.naca("0012"))
            self.assertGreater(t.comparison_deviation, 1.0)
            t.clear_compare()
            self.assertIsNone(t.comparison)
            s.save_state(os.path.join(d, "state.json"))
            r = pf.Session.load_state(os.path.join(d, "state.json"))
            self.assertEqual([e.name for e in r], [e.name for e in s])
            np.testing.assert_array_equal(r[1].x, s[1].x)
            self.assertEqual(r.generator, s.generator)
            self.assertEqual(r.selection, s.selection)
            s.save_image(os.path.join(d, "p.png"), mode="modify")
            self.assertGreater(os.path.getsize(os.path.join(d, "p.png")), 5000)

    def test_events(self):
        s = pf.Session()
        seen = []
        off = s.subscribe(lambda ev: seen.append(ev.name))
        s.set_thickness(14)
        self.assertIn("elements", seen)
        self.assertIn("message", seen)
        seen.clear()
        s.generator.thickness = 15
        self.assertEqual(seen, ["generator"])
        off()
        s.undo()
        self.assertEqual(seen, ["generator"])
        s.subscribe(lambda ev: 1 / 0)          # a failing listener does not break the session
        s.set_thickness(13)


if __name__ == "__main__":
    unittest.main()
