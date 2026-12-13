"""Режим Telegram Business: ответы клиентам в личных чатах владельца (логика прежней версии бота).

Совместимость с прежним поведением: отвечаем только на текстовые сообщения людей в чатах из ALLOWED_CHAT_IDS,
только если связь включена и у бота есть право отвечать, и никогда — на собственные сообщения владельца.
"""

from __future__ import annotations

import logging

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.types import Message

from ...ai import AIError, ChatMessage
from ...ai.prompts import business_system_prompt
from ..context import AppContext

router = Router(name="business")
log = logging.getLogger("nexora.business")

MAX_TEXT = 4000


@router.business_message(F.text)
async def on_business_message(message: Message, bot: Bot, ctx: AppContext) -> None:
    connection_id = message.business_connection_id
    sender = message.from_user
    if not connection_id or not message.text or sender is None:
        return
    if sender.is_bot or message.sender_business_bot is not None:
        return
    chat_id = message.chat.id
    if chat_id not in ctx.settings.allowed_chat_ids:
        return
    try:
        connection = await bot.get_business_connection(connection_id)
    except TelegramAPIError as exc:
        log.warning("getBusinessConnection failed: %s", type(exc).__name__)
        return
    rights = getattr(connection, "rights", None)
    can_reply = bool(getattr(rights, "can_reply", False)) if rights is not None else False
    if not connection.is_enabled or not can_reply or sender.id == connection.user.id:
        return
    if not ctx.business_ai.configured:
        log.warning("Business-сообщение получено, но ИИ не настроен (нужны GEMINI_API_KEY или AI_API_URL/KEY/MODEL)")
        return
    ok, reason, _ = ctx.business_guard.acquire(chat_id)
    if not ok:
        log.info("Business-чат %s: слишком много запросов (%s)", chat_id, reason)
        return
    try:
        key = (connection_id, chat_id)
        previous = ctx.business_history.get(key)
        current = ChatMessage("user", message.text[:MAX_TEXT])
        services = await ctx.repo.list_services(active_only=True)
        system = business_system_prompt(ctx.company, services)
        try:
            answer = await ctx.business_ai.complete(system, previous + [current])
        except AIError as exc:
            # Прежняя версия отвечала 503, чтобы Telegram повторил доставку. aiogram всегда подтверждает апдейт,
            # поэтому здесь: запись в лог + предупреждение владельцу (не чаще раза в час), клиенту ничего не отправляется.
            log.warning("Business AI failed: kind=%s %s", exc.kind, str(exc)[:200])
            await ctx.alert_ai_problem(bot, f"business: {exc.kind}: {exc}")
            return
        answer = answer.strip()[:MAX_TEXT]
        if not answer:
            return
        await bot.send_message(
            chat_id=chat_id, text=answer, business_connection_id=connection_id, parse_mode=None
        )
        ctx.business_history.put(key, previous + [current, ChatMessage("assistant", answer)])
    except TelegramAPIError as exc:
        log.warning("Не удалось отправить business-ответ: %s", type(exc).__name__)
    finally:
        ctx.business_guard.release(chat_id)
