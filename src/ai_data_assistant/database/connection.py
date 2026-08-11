from __future__ import annotations
import sqlite3
import time
from pathlib import Path
from typing import Any
from urllib.parse import quote
from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.engine import make_url
from sqlalchemy.engine import Engine
from ai_data_assistant.models import QueryResult
from ai_data_assistant.schema import ALLOWED_TABLES
from ai_data_assistant.sql import SQLValidator

class ReadOnlyDatabase:
    def __init__(self, database_url: str, max_rows=1000, timeout_seconds=15):
        self.database_url = database_url
        self.timeout_seconds = timeout_seconds
        driver = make_url(database_url).drivername.split("+", 1)[0]
        dialect = "mysql" if driver in {"mysql", "mariadb"} else "sqlite"
        self.validator = SQLValidator(max_rows=max_rows, dialect=dialect)
        if database_url.startswith("sqlite"):
            parsed_url = make_url(database_url)
            if not parsed_url.database or parsed_url.database == ":memory:":
                raise ValueError("La fuente analítica SQLite debe ser un archivo existente")
            database_path = Path(parsed_url.database).resolve()
            if not database_path.is_file():
                raise FileNotFoundError(f"No existe la base analítica SQLite: {database_path}")
            sqlite_uri = f"file:{quote(database_path.as_posix(), safe='/:')}?mode=ro"

            def _read_only_connection():
                return sqlite3.connect(sqlite_uri, uri=True, timeout=timeout_seconds)

            self.engine = create_engine("sqlite://", creator=_read_only_connection, pool_pre_ping=True)
        else:
            self.engine = create_engine(database_url, pool_pre_ping=True)
        if database_url.startswith("sqlite"):
            @event.listens_for(self.engine, "connect")
            def _sqlite_read_only(dbapi_connection, _):
                dbapi_connection.execute("PRAGMA query_only = ON")

            @event.listens_for(self.engine, "before_cursor_execute")
            def _sqlite_timeout(conn, cursor, statement, parameters, context, executemany):
                deadline = time.monotonic() + timeout_seconds
                conn.connection.driver_connection.set_progress_handler(
                    lambda: 1 if time.monotonic() > deadline else 0, 1000
                )

    def check_connectivity(self) -> bool:
        with self.engine.connect() as conn:
            return conn.execute(text("SELECT 1")).scalar_one() == 1

    def inspect_authorized_schema(self) -> dict[str, list[str]]:
        inspector = inspect(self.engine)
        return {table: [c["name"] for c in inspector.get_columns(table)]
                for table in sorted(set(inspector.get_table_names()) & set(ALLOWED_TABLES))}

    def execute(self, sql: str, parameters: dict[str, Any] | None = None) -> QueryResult:
        validated = self.validator.validate(sql)
        started = time.perf_counter()
        with self.engine.connect() as conn:
            if not self.database_url.startswith("sqlite"):
                conn.execute(text("SET TRANSACTION READ ONLY"))
            cursor = conn.execute(text(validated.sql), parameters or {})
            rows = [dict(row._mapping) for row in cursor.fetchall()]
            columns = list(cursor.keys())
        elapsed = (time.perf_counter() - started) * 1000
        if len(rows) > self.validator.max_rows:
            raise RuntimeError("La base devolvió más filas que el límite autorizado")
        return QueryResult(columns=columns, rows=rows, row_count=len(rows), execution_ms=round(elapsed, 2),
                           truncated=len(rows) == self.validator.max_rows)

    def close(self):
        self.engine.dispose()
