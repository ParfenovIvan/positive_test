from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Sequence

from .merge import merge_cobertura_reports


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="generic-coverage",
        description="Merge Cobertura XML reports into a generic coverage payload.",
    )
    parser.add_argument("reports", nargs="+", help="Input Cobertura XML reports.")
    parser.add_argument("-o", "--output", required=True, help="Output JSON file path.")
    parser.add_argument(
        "--dimension",
        action="append",
        default=[],
        metavar="NAME=PATH",
        help="Attach an extra metric dimension from a JSON payload.",
    )
    parser.add_argument(
        "--indent",
        type=int,
        default=2,
        help="Pretty-print indentation for the output JSON.",
    )
    return parser


def parse_dimensions(values: Sequence[str]) -> dict[str, Path]:
    parsed: dict[str, Path] = {}
    for value in values:
        if "=" not in value:
            raise SystemExit(f"Invalid --dimension value: {value!r}. Expected NAME=PATH.")
        name, raw_path = value.split("=", 1)
        parsed[name] = Path(raw_path)
    return parsed


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    payload = merge_cobertura_reports(
        args.reports,
        dimension_files=parse_dimensions(args.dimension),
    )

    output_path = Path(args.output)
    output_path.write_text(json.dumps(payload, indent=args.indent, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
