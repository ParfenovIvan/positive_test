from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass(slots=True)
class BranchCondition:
    identifier: str
    covered: bool
    raw_coverage: str | None = None


@dataclass(slots=True)
class LineCoverage:
    number: int
    hits: int = 0
    branch_total: int = 0
    branch_covered: int = 0
    branch_conditions: dict[str, BranchCondition] = field(default_factory=dict)

    def merge(self, other: "LineCoverage") -> None:
        self.hits = max(self.hits, other.hits)
        self.branch_total = max(self.branch_total, other.branch_total)

        for condition_id, condition in other.branch_conditions.items():
            existing = self.branch_conditions.get(condition_id)
            if existing is None:
                self.branch_conditions[condition_id] = condition
            else:
                existing.covered = existing.covered or condition.covered
                existing.raw_coverage = existing.raw_coverage or condition.raw_coverage

        covered_from_conditions = sum(1 for condition in self.branch_conditions.values() if condition.covered)
        self.branch_covered = max(self.branch_covered, other.branch_covered, covered_from_conditions)
        self.branch_covered = min(self.branch_covered, self.branch_total)


@dataclass(slots=True)
class NamedCoverage:
    identifier: str
    covered: bool = False

    def merge(self, other: "NamedCoverage") -> None:
        self.covered = self.covered or other.covered


@dataclass(slots=True)
class FileCoverage:
    path: str
    lines: dict[int, LineCoverage] = field(default_factory=dict)
    classes: dict[str, NamedCoverage] = field(default_factory=dict)
    methods: dict[str, NamedCoverage] = field(default_factory=dict)

    def merge(self, other: "FileCoverage") -> None:
        for line_number, other_line in other.lines.items():
            line = self.lines.get(line_number)
            if line is None:
                self.lines[line_number] = other_line
            else:
                line.merge(other_line)

        for identifier, other_class in other.classes.items():
            current = self.classes.get(identifier)
            if current is None:
                self.classes[identifier] = other_class
            else:
                current.merge(other_class)

        for identifier, other_method in other.methods.items():
            current = self.methods.get(identifier)
            if current is None:
                self.methods[identifier] = other_method
            else:
                current.merge(other_method)

    @property
    def lines_total(self) -> int:
        return len(self.lines)

    @property
    def lines_covered(self) -> int:
        return sum(1 for line in self.lines.values() if line.hits > 0)

    @property
    def branches_total(self) -> int:
        return sum(line.branch_total for line in self.lines.values())

    @property
    def branches_covered(self) -> int:
        return sum(min(line.branch_covered, line.branch_total) for line in self.lines.values())

    @property
    def classes_total(self) -> int:
        return len(self.classes)

    @property
    def classes_covered(self) -> int:
        return sum(1 for item in self.classes.values() if item.covered)

    @property
    def methods_total(self) -> int:
        return len(self.methods)

    @property
    def methods_covered(self) -> int:
        return sum(1 for item in self.methods.values() if item.covered)

    def to_generic(self, extra_metrics: dict[str, Any] | None = None) -> dict[str, Any]:
        metrics = {
            "line_coverage": {
                "covered": self.lines_covered,
                "total": self.lines_total,
                "rate": _rate(self.lines_covered, self.lines_total),
            },
            "branch_coverage": {
                "covered": self.branches_covered,
                "total": self.branches_total,
                "rate": _rate(self.branches_covered, self.branches_total),
            },
            "class_coverage": {
                "covered": self.classes_covered,
                "total": self.classes_total,
                "rate": _rate(self.classes_covered, self.classes_total),
            },
            "method_coverage": {
                "covered": self.methods_covered,
                "total": self.methods_total,
                "rate": _rate(self.methods_covered, self.methods_total),
            },
        }
        if extra_metrics:
            metrics.update(extra_metrics)

        return {
            "path": self.path,
            "metrics": metrics,
            "classes": [
                {"id": item.identifier, "covered": item.covered}
                for item in sorted(self.classes.values(), key=lambda item: item.identifier)
            ],
            "methods": [
                {"id": item.identifier, "covered": item.covered}
                for item in sorted(self.methods.values(), key=lambda item: item.identifier)
            ],
            "lines": [
                {
                    "line": line.number,
                    "hits": line.hits,
                    "covered": line.hits > 0,
                    "branches": {
                        "covered": line.branch_covered,
                        "total": line.branch_total,
                        "rate": _rate(line.branch_covered, line.branch_total),
                        "conditions": [
                            {
                                "id": condition.identifier,
                                "covered": condition.covered,
                                "coverage": condition.raw_coverage,
                            }
                            for condition in sorted(line.branch_conditions.values(), key=lambda item: item.identifier)
                        ],
                    }
                    if line.branch_total
                    else None,
                }
                for line in sorted(self.lines.values(), key=lambda item: item.number)
            ],
        }


@dataclass(slots=True)
class InputReport:
    path: Path
    format: str = "cobertura"
    label: str | None = None

    def to_generic(self) -> dict[str, str]:
        return {
            "path": str(self.path),
            "format": self.format,
            "label": self.label or self.path.stem,
        }


@dataclass(slots=True)
class GenericCoverageReport:
    files: dict[str, FileCoverage] = field(default_factory=dict)
    inputs: list[InputReport] = field(default_factory=list)
    dimension_payloads: dict[str, dict[str, Any]] = field(default_factory=dict)

    def merge_file(self, coverage: FileCoverage) -> None:
        current = self.files.get(coverage.path)
        if current is None:
            self.files[coverage.path] = coverage
        else:
            current.merge(coverage)

    def summary_metrics(self) -> dict[str, Any]:
        line_total = sum(file.lines_total for file in self.files.values())
        line_covered = sum(file.lines_covered for file in self.files.values())
        branch_total = sum(file.branches_total for file in self.files.values())
        branch_covered = sum(file.branches_covered for file in self.files.values())
        class_total = sum(file.classes_total for file in self.files.values())
        class_covered = sum(file.classes_covered for file in self.files.values())
        method_total = sum(file.methods_total for file in self.files.values())
        method_covered = sum(file.methods_covered for file in self.files.values())
        summary = {
            "line_coverage": {
                "covered": line_covered,
                "total": line_total,
                "rate": _rate(line_covered, line_total),
            },
            "branch_coverage": {
                "covered": branch_covered,
                "total": branch_total,
                "rate": _rate(branch_covered, branch_total),
            },
            "class_coverage": {
                "covered": class_covered,
                "total": class_total,
                "rate": _rate(class_covered, class_total),
            },
            "method_coverage": {
                "covered": method_covered,
                "total": method_total,
                "rate": _rate(method_covered, method_total),
            },
        }
        for dimension, payload in self.dimension_payloads.items():
            if "summary" in payload:
                summary[dimension] = payload["summary"]
        return summary

    def to_generic(self) -> dict[str, Any]:
        files_payload: list[dict[str, Any]] = []
        for path in sorted(self.files):
            extra_metrics = {
                dimension: payload.get("files", {}).get(path)
                for dimension, payload in self.dimension_payloads.items()
                if path in payload.get("files", {})
            }
            files_payload.append(self.files[path].to_generic(extra_metrics=extra_metrics or None))

        return {
            "schema_version": "1.0",
            "kind": "generic_coverage",
            "inputs": [item.to_generic() for item in self.inputs],
            "summary": {"metrics": self.summary_metrics()},
            "files": files_payload,
        }


def summarize_files(files: list[FileCoverage]) -> dict[str, Any]:
    line_total = sum(file.lines_total for file in files)
    line_covered = sum(file.lines_covered for file in files)
    branch_total = sum(file.branches_total for file in files)
    branch_covered = sum(file.branches_covered for file in files)
    class_total = sum(file.classes_total for file in files)
    class_covered = sum(file.classes_covered for file in files)
    method_total = sum(file.methods_total for file in files)
    method_covered = sum(file.methods_covered for file in files)
    return {
        "line_coverage": {
            "covered": line_covered,
            "total": line_total,
            "rate": _rate(line_covered, line_total),
        },
        "branch_coverage": {
            "covered": branch_covered,
            "total": branch_total,
            "rate": _rate(branch_covered, branch_total),
        },
        "class_coverage": {
            "covered": class_covered,
            "total": class_total,
            "rate": _rate(class_covered, class_total),
        },
        "method_coverage": {
            "covered": method_covered,
            "total": method_total,
            "rate": _rate(method_covered, method_total),
        },
    }


def _rate(covered: int, total: int) -> float | None:
    if total == 0:
        return None
    return round(covered / total, 6)
