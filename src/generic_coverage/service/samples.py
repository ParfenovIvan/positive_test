from __future__ import annotations

from pathlib import Path

from .config import settings


def list_sample_reports() -> list[dict[str, str]]:
    sample_dir = Path(settings.sample_dir)
    if not sample_dir.exists():
        return []

    payload: list[dict[str, str]] = []
    for file_path in sorted(sample_dir.glob("*.xml")):
        payload.append(
            {
                "name": file_path.name,
                "path": str(file_path),
            }
        )
    return payload


def resolve_sample_paths(selected_names: list[str]) -> list[Path]:
    available = {item["name"]: Path(item["path"]) for item in list_sample_reports()}
    resolved: list[Path] = []
    for name in selected_names:
        path = available.get(name)
        if path is None:
            raise ValueError(f"Неизвестный demo-файл: {name}")
        resolved.append(path)
    return resolved
