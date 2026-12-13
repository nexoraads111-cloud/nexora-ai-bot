"""Модуль «AI Chat»: диалог с ИИ с памятью, режимы, новый диалог, история."""

from __future__ import annotations

import logging
from datetime import timedelta
from typing import Optional, Union

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message
from aiogram.utils.chat_action import ChatActionSender

from ...ai import AIError, ChatMessage
from ...ai.prompts import chat_system_prompt
from ...ai.service import trim_history
from ...db import now_iso
from ...i18n import t
from .. import keyboards as kb
from ..callbacks import AiCb
from ..context import AppContext
from ..states import AIChat
from ..utils import fmt_date, respond, send_ai_answer, say

router = Router(name="ai_chat")
log = logging.getLogger("nexora.bot")

Event = Union[Message, CallbackQuery]


async def run_ai_turn(
    message: Message,
    ctx: AppContext,
    user: dict,
    lang: str,
    is_admin: bool,
    *,
    kind: str,
    system: str,
    footer: Optional[InlineKeyboardMarkup] = None,
    history_size: Optional[int] = None,
) -> None:
    """Один ход диалога: проверки лимитов → запрос к ИИ → сохранение → ответ. Ошибки превращаются в понятные сообщения."""
    text = (message.text or "").strip()
    if not text:
        await message.answer(t(lang, "text_only"))
        return
    if len(text) > ctx.settings.max_input_chars:
        await message.answer(t(lang, "too_long", max=ctx.settings.max_input_chars))
        return
    if not ctx.ai.configured:
        await message.answer(t(lang, "ai_not_configured"), reply_markup=kb.back_menu_kb(lang))
        return

    uid = user["id"]
    guarded = not is_admin  # администратор лимитами не ограничивается
    if guarded:
        used = await ctx.repo.count_ai_requests_since(uid, now_iso(-timedelta(days=1)))
        if used >= ctx.settings.ai_daily_limit:
            await message.answer(t(lang, "ai_limit_daily", limit=ctx.settings.ai_daily_limit))
            return
        ok, reason, retry = ctx.ai_guard.acquire(uid)
        if not ok:
            if reason == "busy":
                await message.answer(t(lang, "ai_busy"))
            else:
                await message.answer(t(lang, "ai_limit_minute", seconds=max(1, int(retry + 0.999))))
            return

    try:
        conv = await ctx.repo.get_or_create_conversation(uid, kind)
        size = history_size or ctx.settings.history_messages
        rows = await ctx.repo.recent_ai_messages(conv["id"], size)
        history = [ChatMessage(r["role"], r["content"]) for r in rows]
        history.append(ChatMessage("user", text))
        history = trim_history(history, ctx.settings.history_messages, ctx.settings.history_chars)
        try:
            async with ChatActionSender.typing(bot=message.bot, chat_id=message.chat.id):
                answer = await ctx.ai.complete(system, history)
        except AIError as exc:
            await _report_ai_error(message, ctx, lang, exc)
            return
        answer = answer.strip()
        await ctx.repo.add_ai_message(conv["id"], "user", text)
        await ctx.repo.add_ai_message(conv["id"], "assistant", answer)
        await send_ai_answer(message, answer, footer)
    finally:
        if guarded:
            ctx.ai_guard.release(uid)


async def _report_ai_error(message: Message, ctx: AppContext, lang: str, exc: AIError) -> None:
    log.warning("AI request failed: kind=%s %s", exc.kind, str(exc)[:200])
    if exc.kind == "blocked":
        await message.answer(t(lang, "ai_blocked"))
        return
    if exc.kind == "config" and not ctx.ai.configured:
        await message.answer(t(lang, "ai_not_configured"), reply_markup=kb.back_menu_kb(lang))
        return
    await message.answer(t(lang, "ai_error"), reply_markup=kb.back_menu_kb(lang))
    if exc.kind in {"config", "unavailable", "bad_response"}:
        await ctx.alert_ai_problem(message.bot, f"{exc.kind}: {exc}")


# ───────────── вход в раздел ─────────────
async def show_ai(event: Event, state: FSMContext, ctx: AppContext, user: dict, lang: str) -> None:
    if not ctx.ai.configured:
        await state.clear()
        await respond(event, t(lang, "ai_not_configured"), kb.back_menu_kb(lang))
        return
    await state.set_state(AIChat.active)
    await respond(event, t(lang, "ai_intro"), kb.ai_kb(lang))


@router.message(AIChat.active, F.text)
async def on_ai_message(message: Message, ctx: AppContext, user: dict, lang: str, is_admin: bool) -> None:
    conv = await ctx.repo.get_or_create_conversation(user["id"], "chat")
    system = chat_system_prompt(ctx.company, lang, conv["mode"])
    await run_ai_turn(
        message, ctx, user, lang, is_admin, kind="chat", system=system, footer=kb.ai_footer_kb(lang),
    )


@router.message(AIChat.active, ~F.text)
async def on_ai_non_text(message: Message, lang: str) -> None:
    await message.answer(t(lang, "text_only"))


# ───────────── кнопки: режимы, новый диалог, история ─────────────
@router.callback_query(AiCb.filter(F.act == "mode"))
async def on_mode(call: CallbackQuery, callback_data: AiCb, state: FSMContext, ctx: AppContext, user: dict, lang: str) -> None:
    await call.answer()
    if callback_data.arg not in kb.AI_MODES or not ctx.ai.configured:
        return
    conv = await ctx.repo.get_or_create_conversation(user["id"], "chat")
    await ctx.repo.set_conversation_mode(conv["id"], callback_data.arg)
    await state.set_state(AIChat.active)
    await say(call, 
        t(lang, "ai_mode_set", mode=t(lang, f"mode_{callback_data.arg}")), reply_markup=kb.ai_footer_kb(lang)
    )


@router.callback_query(AiCb.filter(F.act == "new"))
async def on_new(call: CallbackQuery, state: FSMContext, ctx: AppContext, user: dict, lang: str) -> None:
    await call.answer()
    await ctx.repo.create_conversation(user["id"], "chat")
    await state.set_state(AIChat.active)
    await say(call, t(lang, "ai_new"), reply_markup=kb.ai_kb(lang))


@router.callback_query(AiCb.filter(F.act == "hist"))
async def on_history(call: CallbackQuery, ctx: AppContext, user: dict, lang: str) -> None:
    await call.answer()
    convs = await ctx.repo.list_conversations(user["id"], "chat", limit=8)
    if not convs:
        await say(call, t(lang, "ai_history_empty"), reply_markup=kb.ai_footer_kb(lang))
        return
    labels = []
    for conv in convs:
        preview = " ".join((conv.get("preview") or "…").split())
        preview = preview if len(preview) <= 34 else preview[:33] + "…"
        mark = "▶ " if conv["is_active"] else ""
        labels.append((conv["id"], f"{mark}{fmt_date(conv['updated_at'])} · {preview}"))
    await say(call, t(lang, "ai_history_title"), reply_markup=kb.ai_history_kb(lang, labels))


@router.callback_query(AiCb.filter(F.act == "open"))
async def on_open(call: CallbackQuery, callback_data: AiCb, state: FSMContext, ctx: AppContext, user: dict, lang: str) -> None:
    await call.answer()
    try:
        conv_id = int(callback_data.arg)
    except ValueError:
        return
    conv = await ctx.repo.activate_conversation(user["id"], conv_id)
    if conv is None:
        await say(call, t(lang, "ai_history_empty"), reply_markup=kb.ai_footer_kb(lang))
        return
    await state.set_state(AIChat.active)
    await say(call, t(lang, "ai_resumed"), reply_markup=kb.ai_footer_kb(lang))
