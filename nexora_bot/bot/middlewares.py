"""Middleware: защита от флуда, загрузка пользователя, язык, блокировки."""

from __future__ import annotations

import logging
from typing import Any, Awaitable, Callable, Union

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject

from ..i18n import detect_language, t
from .context import AppContext

log = logging.getLogger("nexora.bot")

Event = Union[Message, CallbackQuery]


def _chat_type(event: Event) -> str:
    if isinstance(event, Message):
        return event.chat.type
    return event.message.chat.type if event.message is not None else "private"


class FloodMiddleware(BaseMiddleware):
    """Много событий подряд → предупреждение и временная тишина."""

    def __init__(self, ctx: AppContext):
        self.ctx = ctx

    async def __call__(self, handler: Callable[[TelegramObject, dict], Awaitable[Any]], event: Event, data: dict) -> Any:
        user = event.from_user
        if user is None or _chat_type(event) != "private" or self.ctx.settings.is_admin(user.id):
            return await handler(event, data)
        verdict = self.ctx.flood.check(user.id)
        if verdict == "ok":
            return await handler(event, data)
        if verdict == "warn":
            lang = detect_language(user.language_code)
            seconds = int(self.ctx.flood.mute_seconds)
            row = await self.ctx.repo.get_user(user.id)
            if row:
                lang = row["language"]
            text = t(lang, "flood_warning", seconds=seconds)
            if isinstance(event, CallbackQuery):
                await event.answer(text, show_alert=True)
            else:
                await event.answer(text)
        elif isinstance(event, CallbackQuery):
            await event.answer()  # убрать «часики» на кнопке
        return None


class UserMiddleware(BaseMiddleware):
    """Создаёт/обновляет пользователя и кладёт в data: user, lang, is_admin, is_new_user."""

    def __init__(self, ctx: AppContext):
        self.ctx = ctx

    async def __call__(self, handler: Callable[[TelegramObject, dict], Awaitable[Any]], event: Event, data: dict) -> Any:
        tg_user = event.from_user
        if tg_user is None or tg_user.is_bot or _chat_type(event) != "private":
            return None  # бот работает только в личных чатах с людьми
        detected = detect_language(tg_user.language_code)
        row, created = await self.ctx.repo.upsert_user(tg_user.id, tg_user.username, tg_user.first_name, detected)
        is_admin = self.ctx.settings.is_admin(tg_user.id)
        lang = row["language"]
        if row["is_banned"] and not is_admin:
            text = t(lang, "banned")
            if isinstance(event, CallbackQuery):
                await event.answer(text, show_alert=True)
            else:
                await event.answer(text)
            return None
        data.update(user=row, lang=lang, is_admin=is_admin, is_new_user=created, ctx=self.ctx)
        return await handler(event, data)
