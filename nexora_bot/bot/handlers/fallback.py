"""Запасные обработчики: устаревшие кнопки, неизвестный ввод, чужие админ-кнопки, глобальный обработчик ошибок."""

from __future__ import annotations

import logging

from aiogram import Bot, Router
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest, TelegramForbiddenError
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, ErrorEvent, Message

from ...i18n import t
from .. import keyboards as kb
from ..callbacks import AdmCb
from ..context import AppContext
from ..utils import say

router = Router(name="fallback")
log = logging.getLogger("nexora.bot")


@router.callback_query(AdmCb.filter())
async def deny_admin_callback(call: CallbackQuery, lang: str) -> None:
    """Сюда попадают нажатия админ-кнопок от не-администраторов (роутер админа их не пропустил)."""
    await call.answer(t(lang, "adm_denied"), show_alert=True)


@router.callback_query()
async def stale_callback(call: CallbackQuery, state: FSMContext, lang: str, is_admin: bool) -> None:
    """Кнопка устарела (например, после перезапуска бота потерялось состояние диалога) — возвращаем в меню."""
    await call.answer()
    await state.clear()
    await say(call, t(lang, "menu_hint"), reply_markup=kb.main_menu(lang, is_admin))


@router.message()
async def unknown_message(message: Message, state: FSMContext, lang: str, is_admin: bool) -> None:
    await state.clear()
    await message.answer(t(lang, "menu_hint"), reply_markup=kb.main_menu(lang, is_admin))


QUIET_BAD_REQUEST = ("query is too old", "query ID is invalid", "message to edit not found", "message can't be edited")


async def on_error(event: ErrorEvent, ctx: AppContext, bot: Bot) -> bool:
    """Логирует исключение и вежливо сообщает пользователю; бот продолжает работать."""
    exc = event.exception
    if isinstance(exc, TelegramForbiddenError):
        log.info("Пользователь заблокировал бота или чат недоступен: %s", exc)
        return True
    if isinstance(exc, TelegramBadRequest) and any(s in str(exc) for s in QUIET_BAD_REQUEST):
        log.info("Устаревшее действие в Telegram: %s", exc)
        return True
    log.error("Необработанная ошибка при обработке обновления", exc_info=exc)
    update = event.update
    chat_id = None
    if update.message is not None:
        chat_id = update.message.chat.id
    elif update.callback_query is not None and update.callback_query.message is not None:
        chat_id = update.callback_query.message.chat.id
    if update.callback_query is not None:
        try:
            await update.callback_query.answer()
        except TelegramAPIError:
            pass
    if chat_id is not None and chat_id > 0:  # только личные чаты
        lang = "en"
        try:
            row = await ctx.repo.get_user(chat_id)
            if row:
                lang = row["language"]
        except Exception:  # база тоже могла отказать — остаёмся на языке по умолчанию
            pass
        try:
            await bot.send_message(chat_id, t(lang, "error_generic"))
        except TelegramAPIError:
            pass
    return True
