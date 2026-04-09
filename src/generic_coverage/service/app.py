from __future__ import annotations

import json
import tempfile
import uuid
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from ..merge import merge_cobertura_reports
from .config import settings
from .db import get_report, init_db, list_reports, save_report
from .samples import list_sample_reports, resolve_sample_paths

app = FastAPI(title="Generic Coverage Service", version="0.2.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.allowed_origin, "http://127.0.0.1:8080"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup() -> None:
    init_db()


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/samples")
def samples() -> dict[str, list[dict[str, str]]]:
    return {"items": list_sample_reports()}


@app.get("/api/reports")
def reports() -> dict[str, list[dict]]:
    items = []
    for row in list_reports():
        items.append(
            {
                "id": row["id"],
                "name": row["name"],
                "source_files": row["source_files"],
                "created_at": row["created_at"].isoformat(),
                "summary": row["report"].get("summary", {}),
            }
        )
    return {"items": items}


@app.get("/api/reports/{report_id}")
def report_details(report_id: str) -> dict:
    row = get_report(report_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Отчёт не найден")
    return {
        "id": row["id"],
        "name": row["name"],
        "source_files": row["source_files"],
        "created_at": row["created_at"].isoformat(),
        "report": row["report"],
    }


@app.post("/api/reports")
async def create_report(
    name: str = Form(...),
    sample_files: str = Form("[]"),
    files: list[UploadFile] | None = File(default=None),
    api_coverage_file: UploadFile | None = File(default=None),
    expertise_file: UploadFile | None = File(default=None),
    test_automation_file: UploadFile | None = File(default=None),
) -> dict:
    selected_sample_names = _parse_sample_names(sample_files)
    report_paths: list[Path] = []
    source_files: list[str] = []
    dimension_files: dict[str, Path] = {}

    try:
        report_paths.extend(resolve_sample_paths(selected_sample_names))
        source_files.extend(selected_sample_names)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error

    with tempfile.TemporaryDirectory() as temp_dir:
        temp_path = Path(temp_dir)
        for upload in files or []:
            filename = upload.filename or "coverage.xml"
            target = temp_path / filename
            target.write_bytes(await upload.read())
            report_paths.append(target)
            source_files.append(filename)

        for dimension_name, upload in [
            ("api_coverage", api_coverage_file),
            ("expertise", expertise_file),
            ("test_automation", test_automation_file),
        ]:
            if upload is None:
                continue
            filename = upload.filename or f"{dimension_name}.json"
            target = temp_path / filename
            target.write_bytes(await upload.read())
            dimension_files[dimension_name] = target
            source_files.append(filename)

        if not report_paths:
            raise HTTPException(status_code=400, detail="Нужно выбрать demo-файлы или загрузить хотя бы один Cobertura XML")

        payload = merge_cobertura_reports(report_paths, dimension_files=dimension_files or None)

    report_id = str(uuid.uuid4())
    save_report(report_id, name, source_files, payload)
    return {
        "id": report_id,
        "name": name,
        "source_files": source_files,
        "report": payload,
    }


def _parse_sample_names(raw_value: str) -> list[str]:
    try:
        parsed = json.loads(raw_value)
    except json.JSONDecodeError as error:
        raise HTTPException(status_code=400, detail="Некорректный список sample_files") from error
    if not isinstance(parsed, list) or not all(isinstance(item, str) for item in parsed):
        raise HTTPException(status_code=400, detail="sample_files должен быть JSON-массивом строк")
    return parsed
