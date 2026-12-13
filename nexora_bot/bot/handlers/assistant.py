"""Модуль «Nexora Assistant»: услуги, цены, портфолио, о студии, вопросы к ИИ и заказ сайта."""

from __future__ import annotations

import logging
from datetime import timedelta
from typing import Union

from aiogram import Bot, F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from ...ai.format import escape
from ...ai.prompts import assistant_system_prompt
from ...db import now_iso
from ...i18n import t
from ...services.validation import normalize_contact, valid_details, valid_name
from .. import admin_ui
from .. import keyboards as kb
from ..callbacks import OrderCb, SvcCb
from ..context import AppContext
from ..states import AssistantQA, Order
from ..utils import respond
from .ai_chat import run_ai_turn

router = Router(name="assistant")
log = logging.getLogger("nexora.bot")

Event = Union[Message, CallbackQuery]


# ───────────── просмотр ─────────────
async def show_assistant(event: Event, state: FSMContext, ctx: AppContext, user: dict, lang: str) -> None:
    await respond(event, t(lang, "asst_intro", studio=escape(ctx.company.studio_name)), kb.assistant_kb(lang))


async def show_services(event: Event, state: FSMContext, ctx: AppContext, user: dict, lang: str) -> None:
    services = await ctx.services(lang)
    if not services:
        await respond(event, t(lang, "no_services"), kb.back_menu_kb(lang))
        return
    await respond(event, t(lang, "services_title"), kb.services_kb(lang, services, ctx.price_text))


@router.callback_query(SvcCb.filter(F.act == "view"))
async def on_service_view(call: CallbackQuery, callback_data: SvcCb, ctx: AppContext, lang: str) -> None:
    await call.answer()
    row = await ctx.repo.get_service(callback_data.id)
    if not row or not row["is_active"]:
        await respond(call, t(lang, "order_service_gone"), kb.back_menu_kb(lang))
        return
    svc = ctx.localize_service(row, lang)
    items = "".join(f"▫️ {escape(i)}\n" for i in svc["items"])
    text = t(
        lang, "service_card", title=escape(svc["title"]), text=escape(svc["text"]), items=items,
        price=ctx.price_text(lang, svc["price"], svc["currency"]),
    )
    await respond(call, text, kb.service_card_kb(lang, svc["id"]))


async def show_pricing(event: Event, state: FSMContext, ctx: AppContext, user: dict, lang: str) -> None:
    services = await ctx.services(lang)
    if not services:
        await respond(event, t(lang, "no_services"), kb.back_menu_kb(lang))
        return
    lines = "\n".join(
        f"▫️ <b>{escape(s['title'])}</b> — {ctx.price_text(lang, s['price'], s['currency'])}" for s in services
    )
    await respond(event, t(lang, "pricing", lines=lines), kb.pricing_kb(lang))


async def show_portfolio(event: Event, state: FSMContext, ctx: AppContext, user: dict, lang: str) -> None:
    if not ctx.company.portfolio:
        await respond(event, t(lang, "no_portfolio"), kb.back_menu_kb(lang))
        return
    lines = "\n\n".join(
        f"▫️ <b>{escape(p.name)}</b> — {escape(p.text(lang))}\n{escape(p.url)}" for p in ctx.company.portfolio
    )
    await respond(event, t(lang, "portfolio", lines=lines), kb.portfolio_kb(lang, ctx.company))


async def show_about(event: Event, state: FSMContext, ctx: AppContext, user: dict, lang: str) -> None:
    co = ctx.company
    text = t(
        lang, "about", studio=escape(co.studio_name), about=escape(co.about_text(lang)),
        highlights=" · ".join(escape(h) for h in co.highlights_for(lang)), location=escape(co.location_text(lang)),
    )
    await respond(event, text, kb.about_kb(lang, co))


async def show_contacts(event: Event, state: FSMContext, ctx: AppContext, user: dict, lang: str) -> None:
    co = ctx.company
    lines = []
    if co.email:
        lines.append(f"✉️ {escape(co.email)}")
    lines += [f"📱 {escape(p)}" for p in co.phones]
    if co.telegram_url:
        lines.append(f"💬 Telegram: {escape(co.telegram_url)}")
    lines.append(f"🌐 {escape(co.site_url)}")
    await respond(event, t(lang, "contacts", lines="\n".join(lines)), kb.contacts_kb(lang, co))


# ───────────── вопросы ассистенту ─────────────
async def start_ask(event: Event, state: FSMContext, ctx: AppContext, user: dict, lang: str) -> None:
    await state.set_state(AssistantQA.asking)
    await respond(event, t(lang, "ask_intro"), kb.ask_kb(lang))


@router.message(AssistantQA.asking, F.text)
async def on_question(message: Message, ctx: AppContext, user: dict, lang: str, is_admin: bool) -> None:
    services = await ctx.repo.list_services(active_only=True)
    system = assistant_system_prompt(ctx.company, services, lang)
    await run_ai_turn(
        message, ctx, user, lang, is_admin, kind="assistant", system=system, footer=kb.ask_kb(lang), history_size=10,
    )


# ───────────── оформление заказа ─────────────
async def start_order(
    event: Event, state: FSMContext, ctx: AppContext, user: dict, lang: str, service_id: str | None = None
) -> None:
    services = await ctx.services(lang)
    if not services:
        await state.clear()
        await respond(event, t(lang, "no_services"), kb.back_menu_kb(lang))
        return
    await state.clear()
    if service_id:
        chosen = next((s for s in services if s["id"] == service_id), None)
        if chosen is None:
            await respond(event, t(lang, "order_service_gone"), kb.back_menu_kb(lang))
            return
        await _ask_name(event, state, lang, chosen["id"])
        return
    await state.set_state(Order.service)
    await respond(event, t(lang, "order_pick"), kb.order_pick_kb(lang, services, ctx.price_text))


async def _ask_name(event: Event, state: FSMContext, lang: str, service_id: str) -> None:
    await state.update_data(service_id=service_id)
    await state.set_state(Order.name)
    await respond(event, t(lang, "order_name"), kb.order_cancel_kb(lang))


@router.callback_query(SvcCb.filter(F.act == "order"))
async def on_service_order(
    call: CallbackQuery, callback_data: SvcCb, state: FSMContext, ctx: AppContext, user: dict, lang: str
) -> None:
    await call.answer()
    await start_order(call, state, ctx, user, lang, callback_data.id)


@router.callback_query(OrderCb.filter(F.act == "pick"), Order.service)
async def on_order_pick(
    call: CallbackQuery, callback_data: OrderCb, state: FSMContext, ctx: AppContext, user: dict, lang: str
) -> None:
    await call.answer()
    row = await ctx.repo.get_service(callback_data.arg)
    if not row or not row["is_active"]:
        await respond(call, t(lang, "order_service_gone"), kb.back_menu_kb(lang))
        return
    await _ask_name(call, state, lang, row["id"])


@router.callback_query(OrderCb.filter(F.act == "cancel"))
async def on_order_cancel(call: CallbackQuery, state: FSMContext, lang: str, is_admin: bool) -> None:
    await call.answer()
    await state.clear()
    await respond(call, t(lang, "order_cancelled"), kb.back_menu_kb(lang))


@router.message(Order.name, F.text)
async def on_order_name(message: Message, state: FSMContext, user: dict, lang: str) -> None:
    name = valid_name(message.text)
    if name is None:
        await message.answer(t(lang, "order_bad_name"), reply_markup=kb.order_cancel_kb(lang))
        return
    await state.update_data(name=name)
    await state.set_state(Order.contact)
    await message.answer(t(lang, "order_contact"), reply_markup=kb.order_contact_kb(lang, user.get("username")))


async def _ask_details(event: Event, state: FSMContext, lang: str, contact: str) -> None:
    await state.update_data(contact=contact)
    await state.set_state(Order.details)
    await respond(event, t(lang, "order_details"), kb.order_details_kb(lang))


@router.message(Order.contact, F.text)
async def on_order_contact(message: Message, state: FSMContext, lang: str) -> None:
    contact = normalize_contact(message.text)
    if contact is None:
        await message.answer(t(lang, "order_bad_contact"), reply_markup=kb.order_cancel_kb(lang))
        return
    await _ask_details(message, state, lang, contact)


@router.callback_query(OrderCb.filter(F.act == "me"), Order.contact)
async def on_order_use_username(call: CallbackQuery, state: FSMContext, user: dict, lang: str) -> None:
    await call.answer()
    if not user.get("username"):
        return
    await _ask_details(call, state, lang, "@" + user["username"])


async def _show_summary(event: Event, state: FSMContext, ctx: AppContext, lang: str, details: str) -> None:
    await state.update_data(details=details)
    data = await state.get_data()
    row = await ctx.repo.get_service(data.get("service_id", ""))
    if not row:
        await state.clear()
        await respond(event, t(lang, "order_service_gone"), kb.back_menu_kb(lang))
        return
    await state.set_state(Order.confirm)
    svc = ctx.localize_service(row, lang)
    text = t(
        lang, "order_summary", service=escape(svc["title"]), name=escape(data["name"]),
        contact=escape(data["contact"]), details=escape(details) if details else t(lang, "no_details"),
    )
    await respond(event, text, kb.order_confirm_kb(lang))


@router.message(Order.details, F.text)
async def on_order_details(message: Message, state: FSMContext, ctx: AppContext, lang: str) -> None:
    details = valid_details(message.text)
    if details is None:
        await message.answer(t(lang, "order_bad_details"), reply_markup=kb.order_details_kb(lang))
        return
    await _show_summary(message, state, ctx, lang, details)


@router.callback_query(OrderCb.filter(F.act == "skip"), Order.details)
async def on_order_skip(call: CallbackQuery, state: FSMContext, ctx: AppContext, lang: str) -> None:
    await call.answer()
    await _show_summary(call, state, ctx, lang, "")


@router.message(StateFilter(Order.name, Order.contact, Order.details), ~F.text)
async def on_order_non_text(message: Message, lang: str) -> None:
    await message.answer(t(lang, "text_only"), reply_markup=kb.order_cancel_kb(lang))


@router.callback_query(OrderCb.filter(F.act == "send"), Order.confirm)
async def on_order_send(
    call: CallbackQuery, state: FSMContext, ctx: AppContext, user: dict, lang: str, bot: Bot
) -> None:
    await call.answer()
    data = await state.get_data()
    row = await ctx.repo.get_service(data.get("service_id", ""))
    uid = user["id"]
    await state.clear()
    if not row or not row["is_active"] or not data.get("name") or not data.get("contact"):
        await respond(call, t(lang, "order_service_gone"), kb.back_menu_kb(lang))
        return
    if await ctx.repo.count_user_leads_since(uid, now_iso(-timedelta(days=1))) >= ctx.settings.leads_per_day:
        await respond(call, t(lang, "order_limit"), kb.back_menu_kb(lang))
        return
    if await ctx.repo.has_duplicate_lead(uid, row["id"], data["contact"], now_iso(-timedelta(minutes=10))):
        await respond(call, t(lang, "order_duplicate"), kb.back_menu_kb(lang))
        return
    title_en = (row["i18n"].get("en") or next(iter(row["i18n"].values())))["title"]
    lead_id = await ctx.repo.create_lead(
        uid, row["id"], title_en, data["name"], data["contact"], data.get("details", ""), lang
    )
    await respond(call, t(lang, "order_done", id=lead_id, name=escape(data["name"])), kb.back_menu_kb(lang))
    lead = await ctx.repo.get_lead(lead_id)
    await ctx.notify_admins(bot, lambda admin_lang: admin_ui.lead_notice(admin_lang, lead, user))
