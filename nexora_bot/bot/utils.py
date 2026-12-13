"""Вспомогательные функции обработчиков."""

from __future__ import annotations

import html as _html
import logging
import re
from datetime import datetime
from typing import Any, Optional, Union
from zoneinfo import ZoneInfo

from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message, ReplyKeyboardMarkup

from ..ai.format import TG_LIMIT, escape, to_telegram_chunks

log = logging.getLogger("nexora.bot")

_TZ: Optional[ZoneInfo]
try:
    _TZ = ZoneInfo("Europe/Bratislava")
except Exception:  # pragma: no cover - нет базы часовых поясов
    _TZ = None


def fmt_dt(iso: Optional[str]) -> str:
    """'2026-12-13T00:19:00Z' → '2026-12-13 01:19' (время Европа/Братислава)."""
    if not iso:
        return "—"
    try:
        moment = datetime.strptime(iso, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=ZoneInfo("UTC"))
    except ValueError:
        return iso
    if _TZ is not None:
        moment = moment.astimezone(_TZ)
    return moment.strftime("%Y-%m-%d %H:%M")


def fmt_date(iso: Optional[str]) -> str:
    return fmt_dt(iso)[:10]


def display_name(row: dict[str, Any]) -> str:
    return (row.get("first_name") or "").strip() or (row.get("username") or "").strip() or str(row["id"])


def user_ref(row: Optional[dict[str, Any]], user_id: Optional[int] = None) -> str:
    """Ссылка на пользователя для администратора: имя (кликабельно), @ник, ID."""
    if row is None:
        return f"<code>{user_id}</code>"
    parts = f'<a href="tg://user?id={row["id"]}">{escape(display_name(row))}</a>'
    if row.get("username"):
        parts += f" (@{escape(row['username'])})"
    return f"{parts} · <code>{row['id']}</code>"


_TAG = re.compile(r"<[^>]+>")


def fit_html(text: str, limit: int = TG_LIMIT) -> str:
    """Если текст длиннее лимита Telegram — убирает разметку и аккуратно обрезает (чтобы не порвать теги)."""
    if len(text) <= limit:
        return text
    cut = _html.unescape(_TAG.sub("", text))[:limit]
    while len(escape(cut)) > limit - 2:
        cut = cut[: int(len(cut) * 0.8)]
    return escape(cut.rstrip()) + "…"


async def say(
    event: Union[Message, CallbackQuery], text: str,
    reply_markup: Optional[Union[InlineKeyboardMarkup, ReplyKeyboardMarkup]] = None,
) -> Message:
    """Отправляет НОВОЕ сообщение в чат события (для кнопок — даже если исходное сообщение уже недоступно)."""
    if isinstance(event, CallbackQuery):
        if event.message is not None:
            return await event.message.answer(text, reply_markup=reply_markup)
        return await event.bot.send_message(event.from_user.id, text, reply_markup=reply_markup)
    return await event.answer(text, reply_markup=reply_markup)


async def respond(
    event: Union[Message, CallbackQuery], text: str, markup: Optional[InlineKeyboardMarkup] = None
) -> Optional[Message]:
    """Для кнопок редактирует сообщение, для текста отправляет новое."""
    text = fit_html(text)
    if isinstance(event, CallbackQuery):
        message = event.message if isinstance(event.message, Message) else None
        if message is None:
            return await event.bot.send_message(event.from_user.id, text, reply_markup=markup)
        try:
            result = await message.edit_text(text, reply_markup=markup)
            return result if isinstance(result, Message) else message
        except TelegramBadRequest as exc:
            if "message is not modified" in str(exc):
                return message
            # Сообщение нельзя изменить (например, оно с фото или слишком старое) — отправляем новое
            return await message.answer(text, reply_markup=markup)
    return await event.answer(text, reply_markup=markup)


async def send_ai_answer(
    message: Message, answer: str, last_markup: Optional[InlineKeyboardMarkup] = None
) -> None:
    """Отправляет ответ ИИ: Markdown → HTML; при ошибке разметки — обычным текстом; длинное делит на части."""
    chunks = to_telegram_chunks(answer) or [(escape("…"), "…")]
    for index, (html_text, plain) in enumerate(chunks):
        markup = last_markup if index == len(chunks) - 1 else None
        if len(html_text) <= TG_LIMIT:
            try:
                await message.answer(html_text, parse_mode=ParseMode.HTML, reply_markup=markup)
                continue
            except TelegramBadRequest as exc:
                log.info("HTML-разметка ответа ИИ отклонена Telegram (%s), отправляю обычным текстом", exc)
        await message.answer(plain[:TG_LIMIT], parse_mode=None, reply_markup=markup)
