"""Модуль «Customer Support»: обращения (тикеты), статусы, переписка с администратором."""

from __future__ import annotations

import logging
from typing import Any, Sequence, Union

from aiogram import Bot, F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from ...ai.format import escape
from ...i18n import t
from ...services.validation import valid_message, valid_ticket_text
from .. import admin_ui
from .. import keyboards as kb
from ..callbacks import LeadCb, SupCb
from ..context import AppContext
from ..states import LeadReplyFlow, SupportFlow
from ..utils import fmt_dt, respond, user_ref, say

router = Router(name="support")
log = logging.getLogger("nexora.bot")

Event = Union[Message, CallbackQuery]


def client_history(lang: str, rows: Sequence[dict[str, Any]]) -> str:
    lines = []
    for r in rows:
        who = t(lang, "who_you" if r["sender"] == "user" else "who_support")
        text = r["text"] if len(r["text"]) <= 350 else r["text"][:350] + "…"
        lines.append(f"{who} · {fmt_dt(r['created_at'])}\n{escape(text)}")
    return "\n\n".join(lines)


async def show_support(event: Event, state: FSMContext, ctx: AppContext, user: dict, lang: str) -> None:
    await respond(event, t(lang, "sup_intro"), kb.support_kb(lang))


# ───────────── создание обращения ─────────────
@router.callback_query(SupCb.filter(F.act == "new"))
async def on_new(call: CallbackQuery, state: FSMContext, ctx: AppContext, user: dict, lang: str) -> None:
    await call.answer()
    await state.clear()
    active = await ctx.repo.count_user_active_tickets(user["id"])
    if active >= ctx.settings.open_tickets_limit:
        await respond(call, t(lang, "sup_limit", n=active), kb.support_kb(lang))
        return
    await respond(call, t(lang, "sup_pick_category"), kb.support_cat_kb(lang, ctx.company.support_categories))


@router.callback_query(SupCb.filter(F.act == "cat"))
async def on_category(call: CallbackQuery, callback_data: SupCb, state: FSMContext, ctx: AppContext, lang: str) -> None:
    await call.answer()
    if callback_data.arg not in ctx.company.support_categories:
        return
    await state.set_state(SupportFlow.text)
    await state.update_data(category=callback_data.arg)
    await respond(call, t(lang, "sup_describe"), kb.support_cancel_kb(lang))


@router.message(SupportFlow.text, F.text)
async def on_ticket_text(message: Message, state: FSMContext, ctx: AppContext, user: dict, lang: str, bot: Bot) -> None:
    text = valid_ticket_text(message.text)
    if text is None:
        await message.answer(t(lang, "sup_bad_text"), reply_markup=kb.support_cancel_kb(lang))
        return
    data = await state.get_data()
    category = data.get("category")
    if category not in ctx.company.support_categories:
        await state.clear()
        await message.answer(t(lang, "sup_pick_category"), reply_markup=kb.support_cat_kb(lang, ctx.company.support_categories))
        return
    active = await ctx.repo.count_user_active_tickets(user["id"])
    if active >= ctx.settings.open_tickets_limit:
        await state.clear()
        await message.answer(t(lang, "sup_limit", n=active), reply_markup=kb.support_kb(lang))
        return
    await state.clear()
    ticket_id = await ctx.repo.create_ticket(user["id"], category, text)
    await message.answer(
        t(lang, "sup_created", id=ticket_id, status=t(lang, "status_open")), reply_markup=kb.support_kb(lang)
    )
    ticket = await ctx.repo.get_ticket(ticket_id)
    await ctx.notify_admins(bot, lambda admin_lang: admin_ui.ticket_notice(admin_lang, ticket, text, user))


# ───────────── мои обращения ─────────────
@router.callback_query(SupCb.filter(F.act == "my"))
async def on_my(call: CallbackQuery, state: FSMContext, ctx: AppContext, user: dict, lang: str) -> None:
    await call.answer()
    await state.clear()
    tickets = await ctx.repo.list_user_tickets(user["id"], limit=10)
    if not tickets:
        await respond(call, t(lang, "sup_list_empty"), kb.support_kb(lang))
        return
    await respond(call, t(lang, "sup_list_title"), kb.tickets_kb(lang, tickets))


async def _own_ticket(ctx: AppContext, user: dict, raw_id: str):
    try:
        ticket = await ctx.repo.get_ticket(int(raw_id))
    except ValueError:
        return None
    if ticket is None or ticket["user_id"] != user["id"]:
        return None  # чужие обращения не показываем
    return ticket


@router.callback_query(SupCb.filter(F.act == "view"))
async def on_view(call: CallbackQuery, callback_data: SupCb, state: FSMContext, ctx: AppContext, user: dict, lang: str) -> None:
    await call.answer()
    await state.clear()
    ticket = await _own_ticket(ctx, user, callback_data.arg)
    if ticket is None:
        await respond(call, t(lang, "sup_not_found"), kb.support_kb(lang))
        return
    rows = await ctx.repo.list_ticket_messages(ticket["id"], limit=6)
    text = t(
        lang, "sup_ticket", id=ticket["id"], status=t(lang, f"status_{ticket['status']}"),
        category=t(lang, f"cat_{ticket['category']}"), history=client_history(lang, rows),
    )
    await respond(call, text, kb.ticket_view_kb(lang, ticket["id"]))


# ───────────── сообщение клиента в существующее обращение ─────────────
@router.callback_query(SupCb.filter(F.act == "reply"))
async def on_reply_start(call: CallbackQuery, callback_data: SupCb, state: FSMContext, ctx: AppContext, user: dict, lang: str) -> None:
    await call.answer()
    ticket = await _own_ticket(ctx, user, callback_data.arg)
    if ticket is None:
        await respond(call, t(lang, "sup_not_found"), kb.support_kb(lang))
        return
    await state.set_state(SupportFlow.reply)
    await state.update_data(ticket_id=ticket["id"])
    await say(call, 
        t(lang, "sup_reply_prompt", id=ticket["id"]), reply_markup=kb.support_cancel_kb(lang)
    )


@router.message(SupportFlow.reply, F.text)
async def on_reply_text(message: Message, state: FSMContext, ctx: AppContext, user: dict, lang: str, bot: Bot) -> None:
    text = valid_message(message.text)
    if text is None:
        await message.answer(t(lang, "sup_bad_text"), reply_markup=kb.support_cancel_kb(lang))
        return
    data = await state.get_data()
    ticket = await _own_ticket(ctx, user, str(data.get("ticket_id", "")))
    await state.clear()
    if ticket is None:
        await message.answer(t(lang, "sup_not_found"), reply_markup=kb.support_kb(lang))
        return
    await ctx.repo.add_ticket_message(ticket["id"], "user", text)
    if ticket["status"] == "resolved":
        await ctx.repo.set_ticket_status(ticket["id"], "open")  # новое сообщение переоткрывает обращение
        ticket = await ctx.repo.get_ticket(ticket["id"])
    await message.answer(t(lang, "sup_reply_sent", id=ticket["id"]), reply_markup=kb.ticket_view_kb(lang, ticket["id"]))

    def build(admin_lang: str):
        body = t(admin_lang, "adm_notify_msg_ticket", id=ticket["id"], user=user_ref(user), text=escape(text[:1200]))
        return body, admin_ui.ticket_kb(admin_lang, ticket["id"], ticket["status"])

    await ctx.notify_admins(bot, build)


@router.message(SupportFlow.text, ~F.text)
@router.message(SupportFlow.reply, ~F.text)
@router.message(LeadReplyFlow.text, ~F.text)
async def on_support_non_text(message: Message, lang: str) -> None:
    await message.answer(t(lang, "text_only"), reply_markup=kb.support_cancel_kb(lang))


# ───────────── ответ клиента по заявке ─────────────
@router.callback_query(LeadCb.filter(F.act == "reply"))
async def on_lead_reply_start(call: CallbackQuery, callback_data: LeadCb, state: FSMContext, ctx: AppContext, user: dict, lang: str) -> None:
    await call.answer()
    lead = await ctx.repo.get_lead(callback_data.id)
    if lead is None or lead["user_id"] != user["id"]:
        await respond(call, t(lang, "sup_not_found"), kb.back_menu_kb(lang))
        return
    await state.set_state(LeadReplyFlow.text)
    await state.update_data(lead_id=lead["id"])
    await say(call, t(lang, "lead_reply_prompt", id=lead["id"]), reply_markup=kb.support_cancel_kb(lang))


@router.message(LeadReplyFlow.text, F.text)
async def on_lead_reply_text(message: Message, state: FSMContext, ctx: AppContext, user: dict, lang: str, bot: Bot) -> None:
    text = valid_message(message.text)
    if text is None:
        await message.answer(t(lang, "sup_bad_text"), reply_markup=kb.support_cancel_kb(lang))
        return
    data = await state.get_data()
    lead = await ctx.repo.get_lead(int(data.get("lead_id", 0) or 0))
    await state.clear()
    if lead is None or lead["user_id"] != user["id"]:
        await message.answer(t(lang, "sup_not_found"), reply_markup=kb.back_menu_kb(lang))
        return
    await ctx.repo.add_lead_message(lead["id"], "user", text)
    await message.answer(t(lang, "lead_reply_sent"), reply_markup=kb.back_menu_kb(lang))

    def build(admin_lang: str):
        body = t(admin_lang, "adm_notify_msg_lead", id=lead["id"], user=user_ref(user), text=escape(text[:1200]))
        return body, admin_ui.lead_kb(admin_lang, lead["id"], lead["status"])

    await ctx.notify_admins(bot, build)
