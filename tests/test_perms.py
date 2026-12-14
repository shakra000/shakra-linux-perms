"""Tests for perms.py. Run with: python3 tests/test_perms.py"""

import io
import json
import os
import stat
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import perms  # noqa: E402


class SymbolicTests(unittest.TestCase):
    def test_common_modes(self):
        self.assertEqual(perms.symbolic(0o755), "-rwxr-xr-x")
        self.assertEqual(perms.symbolic(0o644), "-rw-r--r--")
        self.assertEqual(perms.symbolic(0o600), "-rw-------")
        self.assertEqual(perms.symbolic(0o777, is_dir=True), "drwxrwxrwx")

    def test_special_bits(self):
        self.assertEqual(perms.symbolic(0o4755), "-rwsr-xr-x")
        self.assertEqual(perms.symbolic(0o2755), "-rwxr-sr-x")
        self.assertEqual(perms.symbolic(0o1777, is_dir=True), "drwxrwxrwt")
        # setuid without execute shows a capital S
        self.assertEqual(perms.symbolic(0o4644), "-rwSr--r--")

    def test_octal_is_four_digits(self):
        self.assertEqual(perms.octal(0o755), "0755")
        self.assertEqual(perms.octal(0o644), "0644")


class RightsTests(unittest.TestCase):
    def test_each_class_is_separate(self):
        mode = 0o750
        self.assertEqual(perms.rights(mode, 0), "read, write, execute")
        self.assertEqual(perms.rights(mode, 1), "read, execute")
        self.assertEqual(perms.rights(mode, 2), "nothing")


class RiskTests(unittest.TestCase):
    def test_world_writable_file(self):
        found = perms.risks(0o666)
        self.assertTrue(any("world-writable" in line for line in found))

    def test_world_writable_folder_without_sticky(self):
        found = perms.risks(0o777, is_dir=True)
        self.assertTrue(any("world-writable folder" in line for line in found))

    def test_world_writable_folder_with_sticky(self):
        found = perms.risks(0o1777, is_dir=True)
        self.assertTrue(any("sticky bit" in line for line in found))
        self.assertFalse(any("world-writable folder" in line for line in found))

    def test_setuid(self):
        found = perms.risks(0o4755)
        self.assertTrue(any("setuid" in line for line in found))

    def test_normal_modes_have_no_warnings(self):
        self.assertEqual(perms.risks(0o644), [])
        self.assertEqual(perms.risks(0o755), [])
        self.assertEqual(perms.risks(0o600), [])


class ParseTests(unittest.TestCase):
    def test_round_trip(self):
        for mode in (0o644, 0o755, 0o600, 0o777, 0o4755, 0o1777, 0o640):
            text = perms.symbolic(mode, is_dir=bool(mode & stat.S_ISVTX))
            self.assertEqual(perms.parse_symbolic(text), mode, text)

    def test_accepts_nine_or_ten_characters(self):
        self.assertEqual(perms.parse_symbolic("rwxr-xr-x"), 0o755)
        self.assertEqual(perms.parse_symbolic("drwxr-xr-x"), 0o755)

    def test_rejects_junk(self):
        for text in ("rwx", "zxxxxxxx", "rwxr-xr-x-", "rrrrrrrrr"):
            with self.assertRaises(ValueError):
                perms.parse_symbolic(text)


class CommandTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def make(self, name, mode):
        path = self.root / name
        path.write_text("x")
        os.chmod(path, mode)
        return path

    def run_main(self, argv):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = perms.main(argv)
        return code, buffer.getvalue()

    def test_json_lists_modes(self):
        self.make("open.txt", 0o666)
        self.make("private.txt", 0o600)
        code, output = self.run_main(["--json", str(self.root)])
        self.assertEqual(code, 0)
        rows = json.loads(output)
        by_name = {Path(row["path"]).name: row for row in rows}
        self.assertEqual(by_name["open.txt"]["octal"], "0666")
        self.assertEqual(by_name["private.txt"]["octal"], "0600")
        self.assertTrue(by_name["open.txt"]["risks"])
        self.assertFalse(by_name["private.txt"]["risks"])

    def test_risky_filter_keeps_only_warnings(self):
        self.make("open.txt", 0o666)
        self.make("private.txt", 0o600)
        code, output = self.run_main(["--risky", "--json", str(self.root)])
        rows = json.loads(output)
        names = [Path(row["path"]).name for row in rows]
        self.assertEqual(names, ["open.txt"])

    def test_table_has_a_summary_line(self):
        self.make("open.txt", 0o666)
        code, output = self.run_main([str(self.root)])
        self.assertIn("entries", output)
        self.assertIn("open.txt", output)

    def test_explain_mode(self):
        code, output = self.run_main(["--explain", "755"])
        self.assertEqual(code, 0)
        self.assertIn("0755", output)
        self.assertIn("owner  rwx", output)

    def test_bad_explain_mode(self):
        code, _ = self.run_main(["--explain", "not-a-mode"])
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
