"""Точка входа: python main.py"""

from __future__ import annotations

import asyncio
import sys

from .app import run
from .config import ConfigError, Settings
from .envfile import load_env_file
from .logging_setup import setup_logging


def cli() -> int:
    load_env_file(".env")
    try:
        settings = Settings.from_env()
    except ConfigError as exc:
        print(f"Ошибка конфигурации: {exc}", file=sys.stderr)
        print("Скопируйте .env.example в .env и заполните значения (см. README.md).", file=sys.stderr)
        return 2
    setup_logging(
        settings.log_level,
        secrets=[settings.bot_token, settings.webhook_secret, settings.webhook_secret_token, settings.gemini_api_key, settings.ai_api_key],
    )
    try:
        asyncio.run(run(settings))
    except KeyboardInterrupt:
        pass
    return 0
