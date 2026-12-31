"""Command-line interface tests."""
import contextlib
import io
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

import pythonfoil as pf          # noqa: E402
from pythonfoil.cli import main  # noqa: E402


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(list(argv))
    return code, out.getvalue(), err.getvalue()


class TestCli(unittest.TestCase):
    def test_create_info_modify_convert(self):
        code, out, _ = run("create", "2412", "-n", "21")
        self.assertEqual(code, 0)
        self.assertEqual(out.splitlines()[0], "NACA 2412")
        self.assertEqual(len(out.splitlines()), 22)
        code, out, _ = run("info", "4415")
        self.assertIn("t/c = 15.00", out)
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "two.txt")
            code, out, _ = run("modify", "2412", "thickness=15", "duplicate", "scale=30", "translate=95,-3", "-o", f)
            self.assertEqual(code, 0)
            self.assertEqual(len(pf.read_airfoils(f)), 2)
            code, _, _ = run("convert", f, os.path.join(d, "two.igs"), "--points", "81")
            self.assertEqual(code, 0)
            code, _, _ = run("plot", f, "-o", os.path.join(d, "p.png"))
            self.assertTrue(os.path.exists(os.path.join(d, "p.png")))

    def test_errors_exit_nonzero(self):
        code, _, err = run("create", "9999")
        self.assertEqual(code, 1)
        self.assertIn("error:", err)
        code, _, err = run("modify", "2412", "wiggle=3", "-o", "x.txt")
        self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()
