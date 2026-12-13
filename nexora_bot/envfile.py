"""Минимальная загрузка файла .env (без внешних зависимостей). Уже заданные переменные окружения не перезаписываются."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Union


def parse_env_text(text: str) -> dict[str, str]:
    values: dict[str, str] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export "):
            line = line[len("export "):].lstrip()
        key, _, value = line.partition("=")
        key, value = key.strip(), value.strip()
        if not key or not all(c.isalnum() or c == "_" for c in key):
            continue
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        elif value.startswith("#"):
            value = ""  # «KEY=   # комментарий» — значение пустое
        else:
            value = value.split(" #", 1)[0].rstrip()
        values[key] = value
    return values


def load_env_file(path: Union[str, Path] = ".env") -> int:
    """Читает .env, если файл есть. Возвращает число добавленных переменных."""
    file = Path(path)
    if not file.is_file():
        return 0
    added = 0
    for key, value in parse_env_text(file.read_text(encoding="utf-8")).items():
        if key not in os.environ:
            os.environ[key] = value
            added += 1
    return added
