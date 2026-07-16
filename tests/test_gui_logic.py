import os
import tempfile
import unittest
from types import SimpleNamespace

from config_diff import gui_logic as gl


class TestClassifyType(unittest.TestCase):
    def test_json(self):
        self.assertEqual(gl.classify_type("a.json"), "json")

    def test_cli_variants(self):
        for ext in ("a.txt", "a.cfg", "a.conf", "a.cli"):
            self.assertEqual(gl.classify_type(ext), "cli")

    def test_unknown(self):
        self.assertEqual(gl.classify_type("a.xml"), "unknown")

    def test_case_insensitive(self):
        self.assertEqual(gl.classify_type("A.JSON"), "json")


class TestDeriveOutPrefix(unittest.TestCase):
    def test_strips_xlsx(self):
        self.assertEqual(gl.derive_out_prefix("bao_cao.xlsx"), "bao_cao")

    def test_strips_html_case_insensitive(self):
        self.assertEqual(gl.derive_out_prefix("bao_cao.HTML"), "bao_cao")

    def test_keeps_plain(self):
        self.assertEqual(gl.derive_out_prefix("bao_cao"), "bao_cao")


class TestValidateInputs(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.a = os.path.join(self.tmp, "a.txt")
        self.b = os.path.join(self.tmp, "b.txt")
        self.j = os.path.join(self.tmp, "c.json")
        for p in (self.a, self.b, self.j):
            with open(p, "w") as f:
                f.write("x")

    def test_ok(self):
        self.assertIsNone(gl.validate_inputs(self.a, self.b, "out"))

    def test_missing_selection(self):
        self.assertIsNotNone(gl.validate_inputs("", self.b, "out"))

    def test_missing_file(self):
        self.assertIsNotNone(gl.validate_inputs(self.a + "x", self.b, "out"))

    def test_mixed_types(self):
        msg = gl.validate_inputs(self.a, self.j, "out")
        self.assertIsNotNone(msg)
        self.assertIn("cùng loại", msg)

    def test_empty_out(self):
        self.assertIsNotNone(gl.validate_inputs(self.a, self.b, "   "))


class TestSummarizeCounts(unittest.TestCase):
    def test_counts(self):
        changes = [
            SimpleNamespace(kind="ADDED"),
            SimpleNamespace(kind="ADDED"),
            SimpleNamespace(kind="REMOVED"),
            SimpleNamespace(kind="CHANGED"),
        ]
        self.assertEqual(
            gl.summarize_counts(changes),
            {"ADDED": 2, "REMOVED": 1, "CHANGED": 1},
        )

    def test_empty(self):
        self.assertEqual(
            gl.summarize_counts([]),
            {"ADDED": 0, "REMOVED": 0, "CHANGED": 0},
        )


class TestReportToOpen(unittest.TestCase):
    def test_excel_only(self):
        self.assertEqual(gl.report_to_open("out", "excel"), "out.xlsx")

    def test_html_only(self):
        self.assertEqual(gl.report_to_open("out", "html"), "out.html")

    def test_both_prefers_html(self):
        self.assertEqual(gl.report_to_open("out", None), "out.html")


if __name__ == "__main__":
    unittest.main()
