from __future__ import annotations

import uvicorn

from .app import app
from .config import settings


def main() -> int:
    uvicorn.run(app, host=settings.host, port=settings.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
