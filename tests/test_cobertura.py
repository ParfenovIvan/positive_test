from __future__ import annotations

import unittest
from pathlib import Path

from generic_coverage.cobertura import parse_cobertura


class ParseCoberturaTests(unittest.TestCase):
    def test_parses_lines_from_class_nodes(self) -> None:
        files = parse_cobertura(Path("tests/fixture_report_a.xml"))
        self.assertEqual(len(files), 1)
        self.assertEqual(files[0].path, "src/module.py")
        self.assertEqual(files[0].lines_total, 2)
        self.assertEqual(files[0].branches_total, 2)
        self.assertEqual(files[0].classes_total, 1)
        self.assertEqual(files[0].methods_total, 2)


if __name__ == "__main__":
    unittest.main()
