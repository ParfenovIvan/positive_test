from __future__ import annotations

import json
import time
from contextlib import contextmanager
from typing import Iterator

from psycopg import Connection, connect
from psycopg.errors import OperationalError
from psycopg.rows import dict_row

from .config import settings


def init_db() -> None:
    attempts = 10
    for attempt in range(1, attempts + 1):
        try:
            with get_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        """
                        create table if not exists coverage_reports (
                            id uuid primary key,
                            name text not null,
                            source_files jsonb not null,
                            report jsonb not null,
                            created_at timestamptz not null default now()
                        )
                        """
                    )
                conn.commit()
            return
        except OperationalError:
            if attempt == attempts:
                raise
            time.sleep(2)


@contextmanager
def get_connection() -> Iterator[Connection]:
    conn = connect(settings.database_url, row_factory=dict_row)
    try:
        yield conn
    finally:
        conn.close()


def save_report(report_id: str, name: str, source_files: list[str], report: dict) -> None:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                insert into coverage_reports (id, name, source_files, report)
                values (%s, %s, %s::jsonb, %s::jsonb)
                """,
                (report_id, name, json.dumps(source_files), json.dumps(report)),
            )
        conn.commit()


def list_reports() -> list[dict]:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                select id::text, name, source_files, report, created_at
                from coverage_reports
                order by created_at desc
                limit 20
                """
            )
            return list(cur.fetchall())


def get_report(report_id: str) -> dict | None:
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                select id::text, name, source_files, report, created_at
                from coverage_reports
                where id = %s::uuid
                """,
                (report_id,),
            )
            return cur.fetchone()
