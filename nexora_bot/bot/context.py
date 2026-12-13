"""Общий контекст приложения: настройки, база, ИИ, лимиты, уведомления администратору."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiogram.types import InlineKeyboardMarkup

from ..ai import AIService, ChatMessage
from ..ai.prompts import format_price
from ..config import Settings
from ..content import Company
from ..db import Repository
from ..i18n import t
from ..services.ratelimit import AIGuard, FloodGuard

log = logging.getLogger("nexora.bot")

ADMIN_FALLBACK_LANG = "ru"


class TTLHistory:
    """Память диалогов для режима Telegram Business: как в прежней версии — 24 часа, последние 20 реплик."""

    def __init__(self, ttl: float = 86400.0, max_messages: int = 20, clock: Callable[[], float] = time.monotonic):
        self.ttl = ttl
        self.max_messages = max_messages
        self._clock = clock
        self._data: dict[tuple, tuple[float, list[ChatMessage]]] = {}

    def get(self, key: tuple) -> list[ChatMessage]:
        stamp, messages = self._data.get(key, (0.0, []))
        if self._clock() - stamp >= self.ttl:
            return []
        return list(messages)

    def put(self, key: tuple, messages: list[ChatMessage]) -> None:
        self._data[key] = (self._clock(), messages[-self.max_messages:])

    def cleanup(self) -> None:
        now = self._clock()
        for key in [k for k, (stamp, _) in self._data.items() if now - stamp >= self.ttl]:
            self._data.pop(key, None)


@dataclass
class AppContext:
    settings: Settings
    repo: Repository
    ai: AIService
    business_ai: AIService
    company: Company
    ai_guard: AIGuard
    flood: FloodGuard
    business_history: TTLHistory = field(default_factory=TTLHistory)
    business_guard: AIGuard = field(default_factory=lambda: AIGuard(10))
    _last_ai_alert: float = 0.0

    # ── услуги в нужном языке ──
    @staticmethod
    def localize_service(row: dict[str, Any], lang: str) -> dict[str, Any]:
        block = row["i18n"].get(lang) or row["i18n"].get("en") or next(iter(row["i18n"].values()))
        return {
            "id": row["id"],
            "title": block.get("title", row["id"]),
            "text": block.get("text", ""),
            "items": list(block.get("items") or []),
            "price": row["price_from"],
            "currency": row["currency"],
            "active": row["is_active"],
        }

    async def services(self, lang: str, *, active_only: bool = True) -> list[dict[str, Any]]:
        return [self.localize_service(r, lang) for r in await self.repo.list_services(active_only)]

    @staticmethod
    def price_text(lang: str, price: int, currency: str) -> str:
        return t(lang, "price_from", price=format_price(price, currency))

    # ── уведомления администратору ──
    async def admin_lang(self, admin_id: int) -> str:
        row = await self.repo.get_user(admin_id)
        return row["language"] if row else ADMIN_FALLBACK_LANG

    async def notify_admins(
        self, bot: Bot, builder: Callable[[str], tuple[str, Optional[InlineKeyboardMarkup]]]
    ) -> int:
        """Отправляет сообщение каждому администратору на его языке. builder(lang) -> (текст, клавиатура)."""
        delivered = 0
        for admin_id in sorted(self.settings.admin_ids):
            lang = await self.admin_lang(admin_id)
            text, markup = builder(lang)
            try:
                await bot.send_message(admin_id, text, reply_markup=markup)
                delivered += 1
            except TelegramAPIError as exc:
                # Чаще всего администратор ещё не нажимал /start у бота: Telegram не даёт писать первым.
                log.warning("Не удалось уведомить администратора %s: %s", admin_id, type(exc).__name__)
        if not self.settings.admin_ids:
            log.warning("ADMIN_ID не задан — уведомление о новой заявке/обращении некому отправить")
        return delivered

    async def alert_ai_problem(self, bot: Bot, error: str) -> None:
        """Предупреждение админу о проблемах с ИИ-провайдером (не чаще раза в час)."""
        now = time.monotonic()
        if self._last_ai_alert and now - self._last_ai_alert < 3600:
            return
        self._last_ai_alert = now
        await self.notify_admins(bot, lambda lang: (t(lang, "adm_ai_alert", error=error[:300]), None))
