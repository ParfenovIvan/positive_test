from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable

from .cobertura import parse_cobertura
from .models import FileCoverage, GenericCoverageReport, InputReport, summarize_files


def merge_cobertura_reports(
    reports: Iterable[str | Path],
    *,
    dimension_files: dict[str, str | Path] | None = None,
) -> dict:
    generic_report = GenericCoverageReport()
    suite_inputs: list[dict] = []

    for report_path in reports:
        report_path = Path(report_path)
        input_report = InputReport(path=report_path)
        generic_report.inputs.append(input_report)

        parsed_files = parse_cobertura(report_path)
        suite_inputs.append(_build_suite_summary(input_report, parsed_files))
        for file_coverage in parsed_files:
            generic_report.merge_file(file_coverage)

    for dimension, payload_path in (dimension_files or {}).items():
        payload = json.loads(Path(payload_path).read_text(encoding="utf-8-sig"))
        generic_report.dimension_payloads[dimension] = payload

    payload = generic_report.to_generic()
    payload["suite_comparison"] = _build_suite_comparison(suite_inputs)
    return payload


def _build_suite_summary(input_report: InputReport, files: list[FileCoverage]) -> dict:
    return {
        "id": input_report.label or input_report.path.stem,
        "input": input_report.to_generic(),
        "summary": {
            "metrics": summarize_files(files),
            "files_total": len(files),
            "covered_files": sum(1 for item in files if item.lines_covered > 0),
        },
        "coverage_sets": {
            "covered_files": _covered_files(files),
            "covered_lines": _covered_lines(files),
            "covered_methods": _covered_methods(files),
            "covered_classes": _covered_classes(files),
        },
    }


def _build_suite_comparison(suites: list[dict]) -> dict:
    suite_payloads = []
    for suite in suites:
        coverage_sets = suite["coverage_sets"]
        suite_payloads.append(
            {
                "id": suite["id"],
                "input": suite["input"],
                "summary": suite["summary"],
                "contribution": {
                    "covered_files": len(coverage_sets["covered_files"]),
                    "covered_lines": len(coverage_sets["covered_lines"]),
                    "covered_methods": len(coverage_sets["covered_methods"]),
                    "covered_classes": len(coverage_sets["covered_classes"]),
                },
            }
        )

    for suite_payload, suite in zip(suite_payloads, suites, strict=False):
        other_suites = [item for item in suites if item["id"] != suite["id"]]
        other_lines = set().union(*[item["coverage_sets"]["covered_lines"] for item in other_suites]) if other_suites else set()
        other_files = set().union(*[item["coverage_sets"]["covered_files"] for item in other_suites]) if other_suites else set()
        suite_payload["contribution"]["exclusive_lines"] = len(suite["coverage_sets"]["covered_lines"] - other_lines)
        suite_payload["contribution"]["exclusive_files"] = len(suite["coverage_sets"]["covered_files"] - other_files)

    pairs = []
    for index, left in enumerate(suites):
        for right in suites[index + 1 :]:
            shared_lines = left["coverage_sets"]["covered_lines"] & right["coverage_sets"]["covered_lines"]
            left_only_lines = left["coverage_sets"]["covered_lines"] - right["coverage_sets"]["covered_lines"]
            right_only_lines = right["coverage_sets"]["covered_lines"] - left["coverage_sets"]["covered_lines"]
            pairs.append(
                {
                    "left": left["id"],
                    "right": right["id"],
                    "shared_files": len(left["coverage_sets"]["covered_files"] & right["coverage_sets"]["covered_files"]),
                    "shared_lines": len(shared_lines),
                    "left_only_lines": len(left_only_lines),
                    "right_only_lines": len(right_only_lines),
                    "shared_methods": len(left["coverage_sets"]["covered_methods"] & right["coverage_sets"]["covered_methods"]),
                }
            )

    return {
        "suites": suite_payloads,
        "pairs": pairs,
    }


def _covered_files(files: list[FileCoverage]) -> set[str]:
    return {file.path for file in files if file.lines_covered > 0}


def _covered_lines(files: list[FileCoverage]) -> set[str]:
    return {
        f"{file.path}:{line.number}"
        for file in files
        for line in file.lines.values()
        if line.hits > 0
    }


def _covered_methods(files: list[FileCoverage]) -> set[str]:
    return {
        f"{file.path}:{method.identifier}"
        for file in files
        for method in file.methods.values()
        if method.covered
    }


def _covered_classes(files: list[FileCoverage]) -> set[str]:
    return {
        f"{file.path}:{coverage_class.identifier}"
        for file in files
        for coverage_class in file.classes.values()
        if coverage_class.covered
    }
