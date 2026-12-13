"""Старт, главное меню, язык, профиль, настройки, помощь."""

from __future__ import annotations

import logging
from datetime import timedelta
from typing import Union

from aiogram import F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from ...ai.format import escape
from ...db import now_iso
from ...i18n import language_label, t, texts_for
from .. import keyboards as kb
from ..callbacks import LangCb, Nav, SetCb
from ..context import AppContext
from ..utils import display_name, fmt_date, respond, say

router = Router(name="start")
log = logging.getLogger("nexora.bot")

Event = Union[Message, CallbackQuery]

# Параметры глубоких ссылок: https://t.me/<бот>?start=order
START_TARGETS = {"order", "services", "pricing", "portfolio", "support", "ai", "about", "contacts", "ask"}


async def send_menu(event: Event, lang: str, is_admin: bool, text_key: str = "menu_hint") -> None:
    """Показывает главное меню (reply-клавиатура: её можно прикрепить только к новому сообщению)."""
    await say(event, t(lang, text_key), reply_markup=kb.main_menu(lang, is_admin))


async def go(target: str, event: Event, state: FSMContext, ctx: AppContext, user: dict, lang: str, is_admin: bool) -> None:
    """Единая точка навигации по разделам (используется кнопками меню и inline-кнопками)."""
    from . import ai_chat, assistant, support  # локальный импорт: избегаем циклов

    if target not in {"order", "ask", "ai"}:
        await state.clear()
    actions = {
        "assistant": assistant.show_assistant,
        "services": assistant.show_services,
        "pricing": assistant.show_pricing,
        "portfolio": assistant.show_portfolio,
        "about": assistant.show_about,
        "contacts": assistant.show_contacts,
        "ask": assistant.start_ask,
        "order": assistant.start_order,
        "ai": ai_chat.show_ai,
        "support": support.show_support,
    }
    if target == "menu":
        await state.clear()
        if isinstance(event, CallbackQuery) and isinstance(event.message, Message):
            try:
                await event.message.delete()
            except TelegramAPIError:
                pass
        await send_menu(event, lang, is_admin)
    elif target == "admin":
        if not is_admin:  # проверка прав — на каждом входе в админ-панель
            await say(event, t(lang, "adm_denied"))
            return
        from . import admin

        await admin.show_panel(event, state, ctx, user, lang)
    elif target == "profile":
        await show_profile(event, ctx, user, lang)
    elif target == "settings":
        await show_settings(event, lang)
    elif target == "lang":
        await show_language(event, lang)
    elif target in actions:
        await actions[target](event, state, ctx, user, lang)


# ───────────── команды ─────────────
@router.message(CommandStart())
async def cmd_start(
    message: Message, command: CommandObject, state: FSMContext, ctx: AppContext, user: dict, lang: str,
    is_admin: bool, is_new_user: bool,
) -> None:
    await state.clear()
    name = escape(display_name(user))
    key = "welcome" if is_new_user else "welcome_back"
    await message.answer(t(lang, key, name=name), reply_markup=kb.main_menu(lang, is_admin))
    if is_new_user and (message.from_user.language_code or "")[:2].lower() not in {"uk", "ru", "en", "sk"}:
        # Язык не удалось определить точно — сразу предлагаем выбрать
        await message.answer(t(lang, "lang_prompt"), reply_markup=kb.language_kb(lang))
    payload = (command.args or "").strip().lower()
    if payload in START_TARGETS:
        await go(payload, message, state, ctx, user, lang, is_admin)


@router.message(Command("menu"))
async def cmd_menu(message: Message, state: FSMContext, lang: str, is_admin: bool) -> None:
    await state.clear()
    await send_menu(message, lang, is_admin)


@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext, lang: str, is_admin: bool) -> None:
    await state.clear()
    await send_menu(message, lang, is_admin, "cancelled")


@router.message(Command("help"))
@router.message(F.text.in_(texts_for("menu_help")))
async def cmd_help(message: Message, state: FSMContext, lang: str) -> None:
    await state.clear()
    await message.answer(t(lang, "help"), reply_markup=kb.back_menu_kb(lang))


@router.message(Command("language"))
@router.message(F.text.in_(texts_for("menu_language")))
async def cmd_language(message: Message, state: FSMContext, lang: str) -> None:
    await state.clear()
    await show_language(message, lang)


@router.message(Command("profile"))
@router.message(F.text.in_(texts_for("menu_profile")))
async def cmd_profile(message: Message, state: FSMContext, ctx: AppContext, user: dict, lang: str) -> None:
    await state.clear()
    await show_profile(message, ctx, user, lang)


@router.message(F.text.in_(texts_for("menu_settings")))
async def menu_settings(message: Message, state: FSMContext, lang: str) -> None:
    await state.clear()
    await show_settings(message, lang)


# ───────────── разделы главного меню (reply-кнопки) ─────────────
def _menu_route(key: str, target: str) -> None:
    @router.message(F.text.in_(texts_for(key)))
    async def _handler(
        message: Message, state: FSMContext, ctx: AppContext, user: dict, lang: str, is_admin: bool
    ) -> None:
        await go(target, message, state, ctx, user, lang, is_admin)

    _handler.__name__ = f"menu_{target}"


for _key, _target in (
    ("menu_assistant", "assistant"),
    ("menu_ai", "ai"),
    ("menu_support", "support"),
    ("menu_portfolio", "portfolio"),
    ("menu_pricing", "pricing"),
    ("menu_about", "about"),
    ("menu_admin", "admin"),
):
    _menu_route(_key, _target)


@router.message(Command("admin"))
async def cmd_admin(message: Message, state: FSMContext, ctx: AppContext, user: dict, lang: str, is_admin: bool) -> None:
    await go("admin", message, state, ctx, user, lang, is_admin)


@router.message(Command("support"))
async def cmd_support(message: Message, state: FSMContext, ctx: AppContext, user: dict, lang: str, is_admin: bool) -> None:
    await go("support", message, state, ctx, user, lang, is_admin)


# ───────────── inline-навигация ─────────────
@router.callback_query(Nav.filter())
async def on_nav(
    call: CallbackQuery, callback_data: Nav, state: FSMContext, ctx: AppContext, user: dict, lang: str, is_admin: bool
) -> None:
    await call.answer()
    await go(callback_data.to, call, state, ctx, user, lang, is_admin)


# ───────────── язык ─────────────
async def show_language(event: Event, lang: str) -> None:
    await respond(event, t(lang, "lang_prompt"), kb.language_kb(lang))


@router.callback_query(LangCb.filter())
async def on_language(
    call: CallbackQuery, callback_data: LangCb, ctx: AppContext, user: dict, is_admin: bool
) -> None:
    from ...i18n import LANGS

    if callback_data.code not in LANGS:
        await call.answer()
        return
    await ctx.repo.set_language(user["id"], callback_data.code)
    new_lang = callback_data.code
    await call.answer()
    await respond(call, t(new_lang, "lang_changed", language=language_label(new_lang)), None)
    # Reply-клавиатура меняется только новым сообщением
    await say(call, t(new_lang, "menu_hint"), reply_markup=kb.main_menu(new_lang, is_admin))


# ───────────── профиль ─────────────
async def show_profile(event: Event, ctx: AppContext, user: dict, lang: str) -> None:
    uid = user["id"]
    day_ago = now_iso(-timedelta(days=1))
    text = t(
        lang, "profile",
        id=uid,
        name=escape(display_name(user)),
        username="@" + escape(user["username"]) if user.get("username") else "—",
        language=language_label(user["language"]),
        since=fmt_date(user["created_at"]),
        leads=await ctx.repo.count_user_leads(uid),
        tickets=await ctx.repo.count_user_tickets(uid),
        ai=await ctx.repo.count_ai_requests_since(uid, day_ago),
        ai_limit=ctx.settings.ai_daily_limit,
    )
    await respond(event, text, kb.back_menu_kb(lang))


# ───────────── настройки и удаление данных ─────────────
async def show_settings(event: Event, lang: str) -> None:
    await respond(event, t(lang, "settings"), kb.settings_kb(lang))


@router.callback_query(SetCb.filter())
async def on_settings(
    call: CallbackQuery, callback_data: SetCb, state: FSMContext, ctx: AppContext, user: dict, lang: str,
    is_admin: bool,
) -> None:
    await call.answer()
    act = callback_data.act
    if act == "clear":
        await respond(call, t(lang, "confirm_clear_ai"), kb.confirm_kb(lang, SetCb(act="clear_yes")))
    elif act == "clear_yes":
        await ctx.repo.delete_user_ai_history(user["id"])
        await state.clear()
        await respond(call, t(lang, "ai_history_cleared"), kb.back_menu_kb(lang))
    elif act == "del":
        await respond(call, t(lang, "confirm_delete_all"), kb.confirm_kb(lang, SetCb(act="del_yes")))
    elif act == "del_yes":
        await ctx.repo.delete_user_data(user["id"])
        await state.clear()
        await respond(call, t(lang, "data_deleted"), None)
