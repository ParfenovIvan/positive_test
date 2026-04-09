from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(slots=True)
class Settings:
    database_url: str = os.getenv(
        "DATABASE_URL",
        "postgresql://coverage:coverage@db:5432/coverage",
    )
    sample_dir: str = os.getenv("SAMPLE_DIR", "/app/samples")
    host: str = os.getenv("APP_HOST", "0.0.0.0")
    port: int = int(os.getenv("APP_PORT", "8000"))
    allowed_origin: str = os.getenv("ALLOWED_ORIGIN", "http://localhost:8080")


settings = Settings()
