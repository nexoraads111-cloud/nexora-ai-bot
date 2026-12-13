"""Драйверы базы данных: SQLite (по умолчанию) и PostgreSQL.

Весь SQL в репозитории написан с плейсхолдерами «?» и без RETURNING — драйверы
сами подстраивают его под диалект. Благодаря этому переход на PostgreSQL —
это только смена DATABASE_URL.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Optional, Sequence
from urllib.parse import unquote, urlparse


class Backend:
    dialect: str = ""

    async def connect(self) -> None:  # pragma: no cover - интерфейс
        raise NotImplementedError

    async def close(self) -> None:  # pragma: no cover
        raise NotImplementedError

    async def execute(self, sql: str, params: Sequence[Any] = ()) -> int:  # pragma: no cover
        raise NotImplementedError

    async def fetchone(self, sql: str, params: Sequence[Any] = ()) -> Optional[dict[str, Any]]:  # pragma: no cover
        raise NotImplementedError

    async def fetchall(self, sql: str, params: Sequence[Any] = ()) -> list[dict[str, Any]]:  # pragma: no cover
        raise NotImplementedError

    async def insert(self, sql: str, params: Sequence[Any] = ()) -> int:  # pragma: no cover
        """INSERT с автоинкрементным id. Возвращает новый id."""
        raise NotImplementedError


# ───────────────────────────── SQLite ─────────────────────────────


def sqlite_path_from_url(url: str) -> str:
    """sqlite:///data/x.db → data/x.db (относительный), sqlite:////abs/x.db → /abs/x.db, :memory: поддерживается."""
    if url in {"sqlite://", "sqlite:///:memory:", ":memory:"}:
        return ":memory:"
    if url.startswith("sqlite:///"):
        return unquote(url[len("sqlite:///"):])
    if url.startswith("sqlite://"):
        return unquote(url[len("sqlite://"):])
    return url  # просто путь к файлу


class SQLiteBackend(Backend):
    dialect = "sqlite"

    def __init__(self, url: str):
        self.path = sqlite_path_from_url(url)
        self._conn = None

    async def connect(self) -> None:
        import aiosqlite

        if self.path != ":memory:":
            Path(self.path).expanduser().resolve().parent.mkdir(parents=True, exist_ok=True)
        self._conn = await aiosqlite.connect(self.path)
        self._conn.row_factory = aiosqlite.Row
        await self._conn.execute("PRAGMA journal_mode=WAL")
        await self._conn.execute("PRAGMA foreign_keys=ON")
        await self._conn.execute("PRAGMA busy_timeout=5000")
        await self._conn.commit()

    async def close(self) -> None:
        if self._conn is not None:
            await self._conn.close()
            self._conn = None

    async def execute(self, sql: str, params: Sequence[Any] = ()) -> int:
        cur = await self._conn.execute(sql, tuple(params))
        await self._conn.commit()
        count = cur.rowcount
        await cur.close()
        return count

    async def fetchone(self, sql: str, params: Sequence[Any] = ()) -> Optional[dict[str, Any]]:
        cur = await self._conn.execute(sql, tuple(params))
        row = await cur.fetchone()
        await cur.close()
        return dict(row) if row is not None else None

    async def fetchall(self, sql: str, params: Sequence[Any] = ()) -> list[dict[str, Any]]:
        cur = await self._conn.execute(sql, tuple(params))
        rows = await cur.fetchall()
        await cur.close()
        return [dict(r) for r in rows]

    async def insert(self, sql: str, params: Sequence[Any] = ()) -> int:
        cur = await self._conn.execute(sql, tuple(params))
        await self._conn.commit()
        new_id = cur.lastrowid
        await cur.close()
        return int(new_id)


# ──────────────────────────── PostgreSQL ────────────────────────────

_QMARK = re.compile(r"\?")


def to_postgres_sql(sql: str) -> str:
    """«?» → $1, $2 … (строковых литералов с «?» в нашем SQL нет)."""
    counter = iter(range(1, 10_000))
    return _QMARK.sub(lambda _m: f"${next(counter)}", sql)


class PostgresBackend(Backend):
    """Драйвер PostgreSQL на asyncpg. Требует пакет asyncpg."""

    dialect = "postgres"

    def __init__(self, url: str):
        parsed = urlparse(url)
        if parsed.scheme not in {"postgres", "postgresql"}:
            raise ValueError("Ожидался URL postgresql://…")
        # asyncpg понимает оба варианта схемы, но приводим к postgresql://
        self.dsn = "postgresql://" + url.split("://", 1)[1]
        self._pool = None

    async def connect(self) -> None:
        import asyncpg  # импорт здесь, чтобы SQLite-установка не требовала asyncpg

        self._pool = await asyncpg.create_pool(self.dsn, min_size=1, max_size=5, command_timeout=30)

    async def close(self) -> None:
        if self._pool is not None:
            await self._pool.close()
            self._pool = None

    async def execute(self, sql: str, params: Sequence[Any] = ()) -> int:
        status = await self._pool.execute(to_postgres_sql(sql), *params)
        # «UPDATE 3» / «DELETE 0» / «INSERT 0 1»
        tail = str(status).rsplit(" ", 1)[-1]
        return int(tail) if tail.isdigit() else 0

    async def fetchone(self, sql: str, params: Sequence[Any] = ()) -> Optional[dict[str, Any]]:
        row = await self._pool.fetchrow(to_postgres_sql(sql), *params)
        return dict(row) if row is not None else None

    async def fetchall(self, sql: str, params: Sequence[Any] = ()) -> list[dict[str, Any]]:
        rows = await self._pool.fetch(to_postgres_sql(sql), *params)
        return [dict(r) for r in rows]

    async def insert(self, sql: str, params: Sequence[Any] = ()) -> int:
        row = await self._pool.fetchrow(to_postgres_sql(sql) + " RETURNING id", *params)
        return int(row["id"])


def make_backend(url: str) -> Backend:
    lowered = url.lower()
    if lowered.startswith(("postgres://", "postgresql://")):
        return PostgresBackend(url)
    return SQLiteBackend(url)

