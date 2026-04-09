# Generic Coverage Service

Локальный сервис для загрузки и объединения Cobertura XML-отчётов с простым дашбордом и сохранением результатов в Postgres.

## Что есть в первой итерации

- backend на FastAPI;
- frontend на статическом HTML/CSS/JS;
- база Postgres для хранения собранных отчётов;
- запуск через `docker compose up`;
- доступ только с `localhost`;
- интерфейс на русском языке;
- сценарии загрузки:
  - выбрать demo Cobertura XML из `samples/`;
  - загрузить свои XML-файлы;
  - загрузить через UI дополнительные dimensions:
    - `api_coverage.json`
    - `expertise.json`
    - `test_automation.json`
- простой dashboard:
  - summary metrics;
  - список сохранённых отчётов;
  - визуализация покрытия;
  - таблица файлов с line/branch/class/method coverage.

## Архитектура

- `backend`
  - API для списка demo-файлов, создания отчётов, получения истории и деталей отчёта;
  - использует уже существующий merge-движок `generic_coverage`.
- `frontend`
  - форма выбора/загрузки XML и dimension JSON;
  - экран истории отчётов;
  - экран summary dashboard.
- `db`
  - Postgres хранит итоговый `GenericCoverage` JSON и метаданные отчёта.

## Запуск

```powershell
docker compose up --build
```

После запуска:

- frontend: `http://localhost:8080`
- backend API: `http://localhost:8000`

В `docker-compose.yml` порты привязаны к `127.0.0.1`, поэтому сервис доступен только локально.

## Основные API

- `GET /api/health`
- `GET /api/samples`
- `GET /api/reports`
- `GET /api/reports/{id}`
- `POST /api/reports`

`POST /api/reports` принимает multipart form data:

- `name` — название отчёта
- `sample_files` — JSON-массив имён demo XML
- `files` — список загружаемых Cobertura XML
- `api_coverage_file` — optional JSON для покрытия API
- `expertise_file` — optional JSON для экспертизы
- `test_automation_file` — optional JSON для автоматизированности тестов

## Структура проекта

- `src/generic_coverage/` — merge-ядро Cobertura -> GenericCoverage
- `src/generic_coverage/service/` — backend-сервис
- `frontend/` — русский web-интерфейс
- `samples/` — demo XML и demo payloads
- `docker-compose.yml` — локальный запуск трёх контейнеров
- `Dockerfile.backend` — контейнер backend
- `Dockerfile.frontend` — контейнер frontend

## Важные файлы backend

- `src/generic_coverage/service/app.py` — FastAPI endpoints
- `src/generic_coverage/service/db.py` — работа с Postgres
- `src/generic_coverage/service/samples.py` — demo XML из `samples/`
- `src/generic_coverage/service/config.py` — настройки окружения

## Важные файлы frontend

- `frontend/index.html`
- `frontend/styles.css`
- `frontend/app.js`

## Тесты

Существующие unit-тесты merge-ядра:

```powershell
$env:PYTHONPATH='src'
python -m unittest discover -s tests -v
```

## Ограничения первой итерации

- frontend без авторизации и ролей;
- frontend intentionally простой, без роутинга и сборщика;
- backend сохраняет итоговый JSON целиком, без нормализации по отдельным таблицам.
