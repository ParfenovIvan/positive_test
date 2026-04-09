from __future__ import annotations

import json
import unittest
from pathlib import Path

from generic_coverage.merge import merge_cobertura_reports


class MergeCoberturaReportsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.fixture_a = Path("tests/fixture_report_a.xml")
        self.fixture_b = Path("tests/fixture_report_b.xml")
        self.api_dimension = Path("tests/api_coverage.json")

    def test_merge_unions_overlapping_lines_and_branch_conditions(self) -> None:
        payload = merge_cobertura_reports([self.fixture_a, self.fixture_b])

        self.assertEqual(payload["summary"]["metrics"]["line_coverage"], {
            "covered": 3,
            "total": 3,
            "rate": 1.0,
        })
        self.assertEqual(payload["summary"]["metrics"]["branch_coverage"], {
            "covered": 2,
            "total": 2,
            "rate": 1.0,
        })
        self.assertEqual(payload["summary"]["metrics"]["class_coverage"], {
            "covered": 1,
            "total": 1,
            "rate": 1.0,
        })
        self.assertEqual(payload["summary"]["metrics"]["method_coverage"], {
            "covered": 3,
            "total": 3,
            "rate": 1.0,
        })

        [module_payload] = payload["files"]
        self.assertEqual(module_payload["path"], "src/module.py")
        self.assertEqual(module_payload["metrics"]["line_coverage"]["rate"], 1.0)
        self.assertEqual(module_payload["metrics"]["class_coverage"]["rate"], 1.0)
        self.assertEqual(module_payload["metrics"]["method_coverage"]["rate"], 1.0)
        self.assertEqual(len(module_payload["classes"]), 1)
        self.assertEqual(len(module_payload["methods"]), 3)
        branch_line = next(line for line in module_payload["lines"] if line["line"] == 11)
        self.assertEqual(branch_line["hits"], 3)
        self.assertEqual(branch_line["branches"]["covered"], 2)
        self.assertEqual(branch_line["branches"]["total"], 2)

        suites = payload["suite_comparison"]["suites"]
        self.assertEqual(len(suites), 2)
        self.assertEqual(suites[0]["summary"]["metrics"]["line_coverage"]["covered"], 1)
        self.assertEqual(suites[1]["summary"]["metrics"]["line_coverage"]["covered"], 2)
        self.assertEqual(suites[0]["contribution"]["exclusive_lines"], 1)
        self.assertEqual(suites[1]["contribution"]["exclusive_lines"], 2)

        [pair] = payload["suite_comparison"]["pairs"]
        self.assertEqual(pair["shared_lines"], 0)
        self.assertEqual(pair["left_only_lines"], 1)
        self.assertEqual(pair["right_only_lines"], 2)

    def test_extra_dimensions_are_embedded_in_summary_and_file_payloads(self) -> None:
        payload = merge_cobertura_reports(
            [self.fixture_a, self.fixture_b],
            dimension_files={"api_coverage": self.api_dimension},
        )

        self.assertEqual(payload["summary"]["metrics"]["api_coverage"]["rate"], 0.8)
        self.assertEqual(payload["files"][0]["metrics"]["api_coverage"]["rate"], 0.75)

    def test_cli_shape_can_be_serialized_to_disk(self) -> None:
        payload = merge_cobertura_reports([self.fixture_a])
        output = Path("tests/_tmp_report.json")
        output.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        self.assertTrue(output.exists())
        restored = json.loads(output.read_text(encoding="utf-8"))
        self.assertEqual(restored["kind"], "generic_coverage")


if __name__ == "__main__":
    unittest.main()
