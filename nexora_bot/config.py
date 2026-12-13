"""Настройки бота. Все секреты берутся только из переменных окружения (.env)."""

from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Optional

PACKAGE_DIR = Path(__file__).resolve().parent
DEFAULT_COMPANY_FILE = PACKAGE_DIR / "content" / "company.json"


class ConfigError(RuntimeError):
    """Неверная или отсутствующая настройка."""


def _clean(value: Optional[str]) -> str:
    return (value or "").strip()


def _int(env: Mapping[str, str], name: str, default: int, lo: int, hi: int) -> int:
    raw = _clean(env.get(name))
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise ConfigError(f"{name} должно быть целым числом") from exc
    if not lo <= value <= hi:
        raise ConfigError(f"{name} должно быть в диапазоне {lo}..{hi}")
    return value


def _bool(env: Mapping[str, str], name: str, default: bool) -> bool:
    raw = _clean(env.get(name)).lower()
    if not raw:
        return default
    return raw in {"1", "true", "yes", "on", "да"}


def parse_id_list(raw: str, *, strict: bool, name: str) -> frozenset[int]:
    """«123, 456» -> {123, 456}. strict=True — мусор вызывает ошибку (ADMIN_ID)."""
    result: set[int] = set()
    for part in (raw or "").replace(";", ",").replace(" ", ",").split(","):
        part = part.strip()
        if not part:
            continue
        try:
            result.add(int(part))
        except ValueError:
            if strict:
                raise ConfigError(f"{name}: «{part}» не является числом") from None
    return frozenset(result)


@dataclass(frozen=True)
class Settings:
    # Telegram
    bot_token: str
    admin_ids: frozenset[int]
    webhook_secret: str
    mode: str  # "webhook" | "polling"
    webhook_base_url: str
    webhook_path: str
    auto_set_webhook: bool
    host: str
    port: int
    # База данных
    database_url: str
    # ИИ
    ai_provider: str  # "gemini" | "openai" | "none"
    gemini_api_key: str
    gemini_model: str
    gemini_api_base: str
    ai_api_url: str
    ai_api_key: str
    ai_model: str
    ai_max_retries: int
    ai_connect_timeout: int
    ai_read_timeout: int
    ai_max_output_tokens: int
    ai_rate_per_minute: int
    ai_daily_limit: int
    history_messages: int
    history_chars: int
    history_retention_days: int
    # Ограничения ввода и антиспам
    max_input_chars: int
    leads_per_day: int
    open_tickets_limit: int
    # Бизнес-режим (совместимость со старой версией)
    allowed_chat_ids: frozenset[int]
    # Прочее
    log_level: str
    company_file: Path

    # ── производные свойства ──
    @property
    def ai_configured(self) -> bool:
        return self.ai_provider != "none"

    @property
    def legacy_ai_configured(self) -> bool:
        return bool(self.ai_api_url and self.ai_api_key and self.ai_model)

    @property
    def webhook_secret_token(self) -> str:
        """Секрет в виде, допустимом для Telegram (только A-Z a-z 0-9 _ -, до 256 символов).

        Render при generateValue создаёт base64-значение с символами «+», «/», «=» — Telegram такой секрет не принимает.
        В этом случае вместо него используется SHA-256 от значения (оба конца — бот и setWebhook — берут одно и то же).
        """
        raw = self.webhook_secret
        if raw and len(raw) <= 256 and all(c.isascii() and (c.isalnum() or c in "_-") for c in raw):
            return raw
        return hashlib.sha256(raw.encode("utf-8")).hexdigest() if raw else ""

    def is_admin(self, user_id: Optional[int]) -> bool:
        return user_id is not None and user_id in self.admin_ids

    def summary(self) -> str:
        """Безопасная сводка для лога (без секретов)."""
        return (
            f"mode={self.mode} ai={self.ai_provider} db={self.database_url.split('://', 1)[0]} "
            f"admins={len(self.admin_ids)} business_chats={len(self.allowed_chat_ids)} "
            f"webhook={'yes' if self.mode == 'webhook' else 'no'}"
        )

    # ── загрузка ──
    @classmethod
    def from_env(cls, env: Optional[Mapping[str, str]] = None) -> "Settings":
        env = os.environ if env is None else env

        bot_token = _clean(env.get("BOT_TOKEN"))
        if not bot_token or ":" not in bot_token:
            raise ConfigError("BOT_TOKEN не задан или имеет неверный формат (ожидается 123456:ABC…)")

        admin_ids = parse_id_list(_clean(env.get("ADMIN_ID")), strict=True, name="ADMIN_ID")

        base_url = _clean(env.get("WEBHOOK_BASE_URL")) or _clean(env.get("RENDER_EXTERNAL_URL"))
        base_url = base_url.rstrip("/")
        mode_raw = (_clean(env.get("BOT_MODE")) or "auto").lower()
        if mode_raw not in {"auto", "webhook", "polling"}:
            raise ConfigError("BOT_MODE должен быть auto, webhook или polling")
        mode = mode_raw
        if mode == "auto":
            mode = "webhook" if base_url else "polling"
        webhook_secret = _clean(env.get("WEBHOOK_SECRET"))
        if mode == "webhook":
            if not base_url:
                raise ConfigError("Для режима webhook нужен WEBHOOK_BASE_URL (или RENDER_EXTERNAL_URL)")
            if len(webhook_secret) < 16:
                raise ConfigError("WEBHOOK_SECRET обязателен в режиме webhook (минимум 16 символов)")
        webhook_path = _clean(env.get("WEBHOOK_PATH")) or "/webhook"
        if not webhook_path.startswith("/"):
            webhook_path = "/" + webhook_path

        gemini_key = _clean(env.get("GEMINI_API_KEY"))
        ai_url, ai_key, ai_model = (
            _clean(env.get("AI_API_URL")),
            _clean(env.get("AI_API_KEY")),
            _clean(env.get("AI_MODEL")),
        )
        provider_raw = (_clean(env.get("AI_PROVIDER")) or "auto").lower()
        if provider_raw not in {"auto", "gemini", "openai", "none"}:
            raise ConfigError("AI_PROVIDER должен быть auto, gemini, openai или none")
        legacy_ok = bool(ai_url and ai_key and ai_model)
        if provider_raw == "auto":
            provider = "gemini" if gemini_key else ("openai" if legacy_ok else "none")
        else:
            provider = provider_raw
        if provider == "gemini" and not gemini_key:
            raise ConfigError("AI_PROVIDER=gemini, но GEMINI_API_KEY не задан")
        if provider == "openai" and not legacy_ok:
            raise ConfigError("AI_PROVIDER=openai требует AI_API_URL, AI_API_KEY и AI_MODEL")
        if ai_url and not ai_url.startswith("https://") and not ai_url.startswith("http://127.0.0.1") \
                and not ai_url.startswith("http://localhost"):
            raise ConfigError("AI_API_URL должен начинаться с https://")

        company_file = Path(_clean(env.get("COMPANY_FILE")) or DEFAULT_COMPANY_FILE)

        return cls(
            bot_token=bot_token,
            admin_ids=admin_ids,
            webhook_secret=webhook_secret,
            mode=mode,
            webhook_base_url=base_url,
            webhook_path=webhook_path,
            auto_set_webhook=_bool(env, "AUTO_SET_WEBHOOK", True),
            host=_clean(env.get("HOST")) or "0.0.0.0",
            port=_int(env, "PORT", 8080, 1, 65535),
            database_url=_clean(env.get("DATABASE_URL")) or "sqlite:///data/nexora.db",
            ai_provider=provider,
            gemini_api_key=gemini_key,
            gemini_model=_clean(env.get("GEMINI_MODEL")) or "gemini-flash-latest",
            gemini_api_base=(_clean(env.get("GEMINI_API_BASE")) or "https://generativelanguage.googleapis.com/v1beta").rstrip("/"),
            ai_api_url=ai_url,
            ai_api_key=ai_key,
            ai_model=ai_model,
            ai_max_retries=_int(env, "AI_MAX_RETRIES", 3, 1, 6),
            ai_connect_timeout=_int(env, "AI_CONNECT_TIMEOUT", 5, 1, 60),
            ai_read_timeout=_int(env, "AI_READ_TIMEOUT", 45, 5, 180),
            ai_max_output_tokens=_int(env, "AI_MAX_OUTPUT_TOKENS", 2048, 64, 8192),
            ai_rate_per_minute=_int(env, "AI_RATE_PER_MINUTE", 6, 1, 120),
            ai_daily_limit=_int(env, "AI_DAILY_LIMIT", 80, 1, 5000),
            history_messages=_int(env, "AI_HISTORY_MESSAGES", 20, 2, 100),
            history_chars=_int(env, "AI_HISTORY_CHARS", 12000, 1000, 100000),
            history_retention_days=_int(env, "HISTORY_RETENTION_DAYS", 30, 1, 3650),
            max_input_chars=_int(env, "MAX_INPUT_CHARS", 4000, 100, 4096),
            leads_per_day=_int(env, "LEADS_PER_DAY", 3, 1, 50),
            open_tickets_limit=_int(env, "OPEN_TICKETS_LIMIT", 5, 1, 50),
            allowed_chat_ids=parse_id_list(_clean(env.get("ALLOWED_CHAT_IDS")), strict=False, name="ALLOWED_CHAT_IDS"),
            log_level=(_clean(env.get("LOG_LEVEL")) or "INFO").upper(),
            company_file=company_file,
        )
