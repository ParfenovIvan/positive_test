from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from pathlib import Path

from .models import BranchCondition, FileCoverage, LineCoverage, NamedCoverage

_CONDITION_RE = re.compile(r"\((?P<covered>\d+)\/(?P<total>\d+)\)")


def parse_cobertura(path: str | Path) -> list[FileCoverage]:
    xml_path = Path(path)
    root = ET.parse(xml_path).getroot()
    result: dict[str, FileCoverage] = {}

    for class_node in root.findall(".//class"):
        filename = class_node.attrib.get("filename")
        if not filename:
            continue

        file_coverage = result.setdefault(filename, FileCoverage(path=filename))
        class_identifier = class_node.attrib.get("name") or filename
        class_covered = _node_is_covered(class_node)
        existing_class = file_coverage.classes.get(class_identifier)
        parsed_class = NamedCoverage(identifier=class_identifier, covered=class_covered)
        if existing_class is None:
            file_coverage.classes[class_identifier] = parsed_class
        else:
            existing_class.merge(parsed_class)

        for method_node in class_node.findall("./methods/method"):
            method_identifier = _method_identifier(class_identifier, method_node)
            method_covered = _node_is_covered(method_node)
            existing_method = file_coverage.methods.get(method_identifier)
            parsed_method = NamedCoverage(identifier=method_identifier, covered=method_covered)
            if existing_method is None:
                file_coverage.methods[method_identifier] = parsed_method
            else:
                existing_method.merge(parsed_method)

        for line_node in class_node.findall("./lines/line"):
            parsed_line = _parse_line(line_node)
            existing = file_coverage.lines.get(parsed_line.number)
            if existing is None:
                file_coverage.lines[parsed_line.number] = parsed_line
            else:
                existing.merge(parsed_line)

    return list(result.values())


def _parse_line(line_node: ET.Element) -> LineCoverage:
    number = int(line_node.attrib["number"])
    hits = int(line_node.attrib.get("hits", "0"))
    branch_total = 0
    branch_covered = 0
    conditions: dict[str, BranchCondition] = {}

    if line_node.attrib.get("branch") == "true":
        branch_covered, branch_total = _parse_condition_coverage(line_node.attrib.get("condition-coverage"))
        for index, condition_node in enumerate(line_node.findall("./conditions/condition")):
            identifier = condition_node.attrib.get("number") or str(index)
            coverage_text = condition_node.attrib.get("coverage")
            condition_hits_covered, condition_hits_total = _parse_percent_condition(coverage_text)
            covered = condition_hits_total == 0 and condition_hits_covered > 0 or condition_hits_covered > 0
            conditions[identifier] = BranchCondition(
                identifier=identifier,
                covered=covered,
                raw_coverage=coverage_text,
            )

        if conditions:
            branch_total = max(branch_total, len(conditions))
            branch_covered = max(branch_covered, sum(1 for item in conditions.values() if item.covered))

    return LineCoverage(
        number=number,
        hits=hits,
        branch_total=branch_total,
        branch_covered=branch_covered,
        branch_conditions=conditions,
    )


def _parse_condition_coverage(value: str | None) -> tuple[int, int]:
    if not value:
        return 0, 0
    match = _CONDITION_RE.search(value)
    if not match:
        return 0, 0
    return int(match.group("covered")), int(match.group("total"))


def _parse_percent_condition(value: str | None) -> tuple[int, int]:
    if not value:
        return 0, 0
    value = value.strip()
    if value.endswith("%"):
        return (1, 1) if value != "0%" else (0, 1)
    covered, total = _parse_condition_coverage(value)
    if total:
        return covered, total
    return 0, 0


def _node_is_covered(node: ET.Element) -> bool:
    line_rate = node.attrib.get("line-rate")
    if line_rate is not None:
        try:
            return float(line_rate) > 0
        except ValueError:
            pass

    for line_node in node.findall("./lines/line"):
        if int(line_node.attrib.get("hits", "0")) > 0:
            return True
    return False


def _method_identifier(class_identifier: str, method_node: ET.Element) -> str:
    method_name = method_node.attrib.get("name") or "unknown"
    signature = method_node.attrib.get("signature") or ""
    return f"{class_identifier}::{method_name}{signature}"
