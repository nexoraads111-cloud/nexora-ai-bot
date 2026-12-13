"""Админ-панель. Доступна только ID из ADMIN_ID: проверка стоит на уровне роутера и на каждом событии."""

from __future__ import annotations

import logging
from math import ceil
from typing import Optional, Union

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.filters import BaseFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from ...ai.format import escape
from ...content import LANGS
from ...db import LEAD_STATUSES, TICKET_STATUSES
from ...i18n import language_label, t
from ...services.validation import (
    slugify, valid_details, valid_message, valid_price, valid_title,
)
from .. import admin_ui
from .. import keyboards as kb
from ..callbacks import AdmCb
from ..context import AppContext
from ..keyboards import btn
from ..states import AdminReply, AdminSvc
from ..utils import display_name, fmt_dt, respond, user_ref, say

router = Router(name="admin")
log = logging.getLogger("nexora.admin")

PAGE = 8
Event = Union[Message, CallbackQuery]


class IsAdmin(BaseFilter):
    """Пропускает только администраторов (ID из переменной окружения ADMIN_ID)."""

    async def __call__(self, event: Union[Message, CallbackQuery], ctx: AppContext) -> bool:
        user = event.from_user
        return user is not None and ctx.settings.is_admin(user.id)


router.message.filter(IsAdmin())
router.callback_query.filter(IsAdmin())


# ───────────── вспомогательное ─────────────
def _rows(*rows) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[list(r) for r in rows if r])


def home_btn(lang: str) -> InlineKeyboardButton:
    return btn(t(lang, "btn_menu"), AdmCb(sec="home"))


def pager(lang: str, sec: str, arg: str, page: int, total: int) -> list[InlineKeyboardButton]:
    pages = max(1, ceil(total / PAGE))
    row: list[InlineKeyboardButton] = []
    if page > 0:
        row.append(btn("◀️", AdmCb(sec=sec, act="ls", arg=arg, page=page - 1)))
    row.append(btn(t(lang, "adm_page", page=page + 1, pages=pages), AdmCb(sec="noop")))
    if page < pages - 1:
        row.append(btn("▶️", AdmCb(sec=sec, act="ls", arg=arg, page=page + 1)))
    return row


def clamp_page(page: int, total: int) -> int:
    return max(0, min(page, max(0, ceil(total / PAGE) - 1)))


async def deliver(bot: Bot, user_id: int, text: str, markup: Optional[InlineKeyboardMarkup] = None) -> bool:
    try:
        await bot.send_message(user_id, text, reply_markup=markup)
        return True
    except TelegramAPIError as exc:
        log.info("Не удалось доставить сообщение пользователю %s: %s", user_id, type(exc).__name__)
        return False


async def client_lang(ctx: AppContext, user_id: int) -> str:
    row = await ctx.repo.get_user(user_id)
    return row["language"] if row else "en"


# ───────────── главная панель ─────────────
async def show_panel(event: Event, state: FSMContext, ctx: AppContext, user: dict, lang: str) -> None:
    await state.clear()
    stats = await ctx.repo.stats()
    text = t(
        lang, "adm_panel", leads_new=stats["leads"].get("new", 0),
        tickets_open=stats["tickets"].get("open", 0) + stats["tickets"].get("in_progress", 0), users=stats["users"],
    )
    markup = _rows(
        [btn(t(lang, "adm_btn_stats"), AdmCb(sec="stats")), btn(t(lang, "adm_btn_users"), AdmCb(sec="usr"))],
        [btn(t(lang, "adm_btn_leads"), AdmCb(sec="ld")), btn(t(lang, "adm_btn_tickets"), AdmCb(sec="tk"))],
        [btn(t(lang, "adm_btn_services"), AdmCb(sec="sv")), btn(t(lang, "adm_btn_history"), AdmCb(sec="hs"))],
        [btn(t(lang, "adm_btn_refresh"), AdmCb(sec="home"))],
    )
    await respond(event, text, markup)


@router.callback_query(AdmCb.filter(F.sec == "home"))
async def on_home(call: CallbackQuery, state: FSMContext, ctx: AppContext, user: dict, lang: str) -> None:
    await call.answer()
    await show_panel(call, state, ctx, user, lang)


@router.callback_query(AdmCb.filter(F.sec == "noop"))
async def on_noop(call: CallbackQuery) -> None:
    await call.answer()


# ───────────── статистика ─────────────
@router.callback_query(AdmCb.filter(F.sec == "stats"))
async def on_stats(call: CallbackQuery, ctx: AppContext, lang: str) -> None:
    await call.answer()
    s = await ctx.repo.stats()
    leads = " · ".join(f"{admin_ui.lead_status_label(lang, st)} {s['leads'].get(st, 0)}" for st in LEAD_STATUSES)
    tickets = " · ".join(f"{admin_ui.ticket_status_label(lang, st)} {s['tickets'].get(st, 0)}" for st in TICKET_STATUSES)
    languages = ", ".join(f"{language_label(code)} {n}" for code, n in s["languages"].items()) or "—"
    text = t(
        lang, "adm_stats", users=s["users"], users_day=s["users_day"], users_week=s["users_week"],
        active_day=s["active_day"], banned=s["banned"], languages=languages, leads=leads, tickets=tickets,
        ai_day=s["ai_day"], ai_total=s["ai_total"],
    )
    await respond(call, text, _rows([btn(t(lang, "adm_btn_refresh"), AdmCb(sec="stats"))], [home_btn(lang)]))


# ───────────── пользователи ─────────────
@router.callback_query(AdmCb.filter((F.sec == "usr") & (F.act == "ls")))
async def on_users(call: CallbackQuery, callback_data: AdmCb, ctx: AppContext, lang: str) -> None:
    await call.answer()
    total = await ctx.repo.count_users()
    page = clamp_page(callback_data.page, total)
    rows = await ctx.repo.list_users(PAGE, page * PAGE)
    if not rows:
        await respond(call, t(lang, "adm_empty"), _rows([home_btn(lang)]))
        return
    buttons = []
    for r in rows:
        label = display_name(r)[:24] + (f" @{r['username']}" if r.get("username") else "")
        flag = "⛔ " if r["is_banned"] else ""
        buttons.append([btn(f"{flag}{label} · {r['id']}"[:60], AdmCb(sec="usr", act="view", id=r["id"]))])
    buttons.append(pager(lang, "usr", "", page, total))
    buttons.append([home_btn(lang)])
    title = t(lang, "adm_users_title", total=total, page=t(lang, "adm_page", page=page + 1, pages=max(1, ceil(total / PAGE))))
    await respond(call, title, InlineKeyboardMarkup(inline_keyboard=buttons))


async def _user_card(call: CallbackQuery, ctx: AppContext, lang: str, user_id: int) -> None:
    row = await ctx.repo.get_user(user_id)
    if row is None:
        await respond(call, t(lang, "adm_not_found"), _rows([btn(t(lang, "btn_back"), AdmCb(sec="usr")), home_btn(lang)]))
        return
    text = t(
        lang, "adm_user_card", id=row["id"], name=escape(display_name(row)),
        username="@" + escape(row["username"]) if row.get("username") else "—",
        language=language_label(row["language"]), since=fmt_dt(row["created_at"]), seen=fmt_dt(row["last_seen_at"]),
        state=t(lang, "adm_state_banned" if row["is_banned"] else "adm_state_ok"),
        leads=await ctx.repo.count_user_leads(row["id"]), tickets=await ctx.repo.count_user_tickets(row["id"]),
    )
    rows = []
    if not ctx.settings.is_admin(row["id"]):
        if row["is_banned"]:
            rows.append([btn(t(lang, "adm_btn_unban"), AdmCb(sec="usr", act="unban", id=row["id"]))])
        else:
            rows.append([btn(t(lang, "adm_btn_ban"), AdmCb(sec="usr", act="ban", id=row["id"]))])
    rows.append([btn(t(lang, "adm_user_activity"), AdmCb(sec="usr", act="hist", id=row["id"]))])
    rows.append([btn(t(lang, "btn_back"), AdmCb(sec="usr")), home_btn(lang)])
    await respond(call, text, _rows(*rows))


@router.callback_query(AdmCb.filter((F.sec == "usr") & (F.act == "view")))
async def on_user_view(call: CallbackQuery, callback_data: AdmCb, ctx: AppContext, lang: str) -> None:
    await call.answer()
    await _user_card(call, ctx, lang, callback_data.id)


@router.callback_query(AdmCb.filter((F.sec == "usr") & F.act.in_({"ban", "unban"})))
async def on_user_ban(call: CallbackQuery, callback_data: AdmCb, ctx: AppContext, lang: str) -> None:
    if ctx.settings.is_admin(callback_data.id):
        await call.answer(t(lang, "adm_denied"), show_alert=True)  # администратора заблокировать нельзя
        return
    await call.answer(t(lang, "adm_status_set"))
    if await ctx.repo.get_user(callback_data.id):
        await ctx.repo.set_banned(callback_data.id, callback_data.act == "ban")
    await _user_card(call, ctx, lang, callback_data.id)


@router.callback_query(AdmCb.filter((F.sec == "usr") & (F.act == "hist")))
async def on_user_history(call: CallbackQuery, callback_data: AdmCb, ctx: AppContext, lang: str) -> None:
    await call.answer()
    row = await ctx.repo.get_user(callback_data.id)
    leads = await ctx.repo.list_user_leads(callback_data.id, limit=6)
    tickets = await ctx.repo.list_user_tickets(callback_data.id, limit=6)
    buttons = [
        [btn(f"📝 #{x['id']} · {admin_ui.lead_status_label(lang, x['status'])} · {x['service_title']}"[:60],
             AdmCb(sec="ld", act="view", id=x["id"]))] for x in leads
    ] + [
        [btn(f"🎧 #{x['id']} · {admin_ui.ticket_status_label(lang, x['status'])} · {t(lang, 'cat_' + x['category'])}"[:60],
             AdmCb(sec="tk", act="view", id=x["id"]))] for x in tickets
    ]
    buttons.append([btn(t(lang, "btn_back"), AdmCb(sec="usr", act="view", id=callback_data.id)), home_btn(lang)])
    text = t(lang, "adm_user_history_title", user=user_ref(row, callback_data.id))
    if not leads and not tickets:
        text += "\n" + t(lang, "adm_empty")
    await respond(call, text, InlineKeyboardMarkup(inline_keyboard=buttons))


# ───────────── заявки ─────────────
def _filters(lang: str, sec: str, current: str, statuses, label_fn) -> list[list[InlineKeyboardButton]]:
    items = [("", t(lang, "adm_filter_all"))] + [(s, label_fn(lang, s)) for s in statuses]
    buttons = [btn(("• " if arg == current else "") + label, AdmCb(sec=sec, act="ls", arg=arg)) for arg, label in items]
    return [buttons[:3], buttons[3:]]


@router.callback_query(AdmCb.filter((F.sec == "ld") & (F.act == "ls")))
async def on_leads(call: CallbackQuery, callback_data: AdmCb, ctx: AppContext, lang: str) -> None:
    await call.answer()
    status = callback_data.arg if callback_data.arg in LEAD_STATUSES else ""
    total = await ctx.repo.count_leads(status or None)
    page = clamp_page(callback_data.page, total)
    rows = await ctx.repo.list_leads(status or None, PAGE, page * PAGE)
    buttons = _filters(lang, "ld", status, LEAD_STATUSES, admin_ui.lead_status_label)
    for r in rows:
        label = f"#{r['id']} · {admin_ui.lead_status_label(lang, r['status'])} · {r['service_title']} · {r['name']}"
        buttons.append([btn(label[:60], AdmCb(sec="ld", act="view", id=r["id"], page=page))])
    buttons.append(pager(lang, "ld", status, page, total))
    buttons.append([home_btn(lang)])
    title = t(
        lang, "adm_leads_title", filter=admin_ui.lead_status_label(lang, status) if status else t(lang, "adm_filter_all"),
        total=total, page=t(lang, "adm_page", page=page + 1, pages=max(1, ceil(total / PAGE))),
    )
    if not rows:
        title += "\n" + t(lang, "adm_empty")
    await respond(call, title, InlineKeyboardMarkup(inline_keyboard=buttons))


async def _lead_view(event: Event, ctx: AppContext, lang: str, lead_id: int, page: int = 0) -> None:
    lead = await ctx.repo.get_lead(lead_id)
    if lead is None:
        await respond(event, t(lang, "adm_not_found"), _rows([btn(t(lang, "btn_back"), AdmCb(sec="ld")), home_btn(lang)]))
        return
    owner = await ctx.repo.get_user(lead["user_id"])
    messages = await ctx.repo.list_lead_messages(lead_id, admin_ui.HISTORY_LIMIT)
    await respond(event, admin_ui.lead_card(lang, lead, owner, messages), admin_ui.lead_kb(lang, lead_id, lead["status"], page))


@router.callback_query(AdmCb.filter((F.sec == "ld") & (F.act == "view")))
async def on_lead_view(call: CallbackQuery, callback_data: AdmCb, state: FSMContext, ctx: AppContext, lang: str) -> None:
    await call.answer()
    await state.clear()
    await _lead_view(call, ctx, lang, callback_data.id, callback_data.page)


@router.callback_query(AdmCb.filter((F.sec == "ld") & (F.act == "st")))
async def on_lead_status(call: CallbackQuery, callback_data: AdmCb, ctx: AppContext, lang: str, bot: Bot) -> None:
    lead = await ctx.repo.get_lead(callback_data.id)
    if lead is None or callback_data.arg not in LEAD_STATUSES:
        await call.answer(t(lang, "adm_not_found"), show_alert=True)
        return
    changed = lead["status"] != callback_data.arg
    await ctx.repo.set_lead_status(lead["id"], callback_data.arg)
    await call.answer(t(lang, "adm_status_set"))
    if changed:
        client = await client_lang(ctx, lead["user_id"])
        await deliver(
            bot, lead["user_id"],
            t(client, "lead_status_changed", id=lead["id"], status=t(client, f"lead_{callback_data.arg}")),
        )
    await _lead_view(call, ctx, lang, lead["id"], callback_data.page)


# ───────────── обращения ─────────────
@router.callback_query(AdmCb.filter((F.sec == "tk") & (F.act == "ls")))
async def on_tickets(call: CallbackQuery, callback_data: AdmCb, ctx: AppContext, lang: str) -> None:
    await call.answer()
    status = callback_data.arg if callback_data.arg in TICKET_STATUSES else ""
    total = await ctx.repo.count_tickets(status or None)
    page = clamp_page(callback_data.page, total)
    rows = await ctx.repo.list_tickets(status or None, PAGE, page * PAGE)
    buttons = _filters(lang, "tk", status, TICKET_STATUSES, admin_ui.ticket_status_label)
    for r in rows:
        label = f"#{r['id']} · {admin_ui.ticket_status_label(lang, r['status'])} · {t(lang, 'cat_' + r['category'])}"
        buttons.append([btn(label[:60], AdmCb(sec="tk", act="view", id=r["id"], page=page))])
    buttons.append(pager(lang, "tk", status, page, total))
    buttons.append([home_btn(lang)])
    title = t(
        lang, "adm_tickets_title", filter=admin_ui.ticket_status_label(lang, status) if status else t(lang, "adm_filter_all"),
        total=total, page=t(lang, "adm_page", page=page + 1, pages=max(1, ceil(total / PAGE))),
    )
    if not rows:
        title += "\n" + t(lang, "adm_empty")
    await respond(call, title, InlineKeyboardMarkup(inline_keyboard=buttons))


async def _ticket_view(event: Event, ctx: AppContext, lang: str, ticket_id: int, page: int = 0) -> None:
    ticket = await ctx.repo.get_ticket(ticket_id)
    if ticket is None:
        await respond(event, t(lang, "adm_not_found"), _rows([btn(t(lang, "btn_back"), AdmCb(sec="tk")), home_btn(lang)]))
        return
    owner = await ctx.repo.get_user(ticket["user_id"])
    messages = await ctx.repo.list_ticket_messages(ticket_id, admin_ui.HISTORY_LIMIT)
    await respond(event, admin_ui.ticket_card(lang, ticket, owner, messages), admin_ui.ticket_kb(lang, ticket_id, ticket["status"], page))


@router.callback_query(AdmCb.filter((F.sec == "tk") & (F.act == "view")))
async def on_ticket_view(call: CallbackQuery, callback_data: AdmCb, state: FSMContext, ctx: AppContext, lang: str) -> None:
    await call.answer()
    await state.clear()
    await _ticket_view(call, ctx, lang, callback_data.id, callback_data.page)


@router.callback_query(AdmCb.filter((F.sec == "tk") & (F.act == "st")))
async def on_ticket_status(call: CallbackQuery, callback_data: AdmCb, ctx: AppContext, lang: str, bot: Bot) -> None:
    ticket = await ctx.repo.get_ticket(callback_data.id)
    if ticket is None or callback_data.arg not in TICKET_STATUSES:
        await call.answer(t(lang, "adm_not_found"), show_alert=True)
        return
    changed = ticket["status"] != callback_data.arg
    await ctx.repo.set_ticket_status(ticket["id"], callback_data.arg)
    await call.answer(t(lang, "adm_status_set"))
    if changed:
        client = await client_lang(ctx, ticket["user_id"])
        await deliver(
            bot, ticket["user_id"],
            t(client, "sup_status_changed", id=ticket["id"], status=t(client, f"status_{callback_data.arg}")),
            kb.ticket_view_kb(client, ticket["id"]),
        )
    await _ticket_view(call, ctx, lang, ticket["id"], callback_data.page)


# ───────────── ответ клиенту через бота ─────────────
@router.callback_query(AdmCb.filter(F.act == "rp"))
async def on_reply_start(call: CallbackQuery, callback_data: AdmCb, state: FSMContext, ctx: AppContext, lang: str) -> None:
    await call.answer()
    kind = "lead" if callback_data.sec == "ld" else "ticket" if callback_data.sec == "tk" else ""
    if not kind:
        return
    exists = await (ctx.repo.get_lead if kind == "lead" else ctx.repo.get_ticket)(callback_data.id)
    if exists is None:
        await respond(call, t(lang, "adm_not_found"), _rows([home_btn(lang)]))
        return
    await state.set_state(AdminReply.text)
    await state.update_data(kind=kind, ref_id=callback_data.id)
    prompt = t(lang, "adm_reply_prompt", kind=t(lang, f"adm_kind_{kind}"), id=callback_data.id)
    cancel = _rows([btn(t(lang, "btn_cancel"), AdmCb(sec=callback_data.sec, act="view", id=callback_data.id))])
    await say(call, prompt, reply_markup=cancel)


@router.message(AdminReply.text, F.text)
async def on_reply_text(message: Message, state: FSMContext, ctx: AppContext, lang: str, bot: Bot) -> None:
    text = valid_message(message.text, 3000)
    data = await state.get_data()
    kind, ref_id = data.get("kind"), int(data.get("ref_id", 0) or 0)
    if text is None:
        await message.answer(t(lang, "adm_invalid"))
        return
    await state.clear()
    if kind == "lead":
        item = await ctx.repo.get_lead(ref_id)
    elif kind == "ticket":
        item = await ctx.repo.get_ticket(ref_id)
    else:
        item = None
    if item is None:
        await message.answer(t(lang, "adm_not_found"), reply_markup=_rows([home_btn(lang)]))
        return
    client = await client_lang(ctx, item["user_id"])
    if kind == "lead":
        await ctx.repo.add_lead_message(ref_id, "admin", text)
        if item["status"] == "new":
            await ctx.repo.set_lead_status(ref_id, "in_progress")
        body = t(client, "lead_admin_reply", id=ref_id, text=escape(text))
        markup = kb.client_reply_kb(client, "lead", ref_id)
    else:
        await ctx.repo.add_ticket_message(ref_id, "admin", text)
        if item["status"] == "open":
            await ctx.repo.set_ticket_status(ref_id, "in_progress")
        body = t(client, "sup_admin_reply", id=ref_id, text=escape(text))
        markup = kb.client_reply_kb(client, "ticket", ref_id)
    delivered = await deliver(bot, item["user_id"], body, markup)
    await message.answer(t(lang, "adm_reply_sent" if delivered else "adm_reply_failed"))
    if kind == "lead":
        await _lead_view(message, ctx, lang, ref_id)
    else:
        await _ticket_view(message, ctx, lang, ref_id)


@router.message(AdminReply.text, ~F.text)
@router.message(AdminSvc.price, ~F.text)
@router.message(AdminSvc.title, ~F.text)
@router.message(AdminSvc.text, ~F.text)
@router.message(AdminSvc.new_title, ~F.text)
@router.message(AdminSvc.new_price, ~F.text)
@router.message(AdminSvc.new_text, ~F.text)
async def on_admin_non_text(message: Message, lang: str) -> None:
    await message.answer(t(lang, "adm_invalid"))


# ───────────── лента истории ─────────────
@router.callback_query(AdmCb.filter(F.sec == "hs"))
async def on_history(call: CallbackQuery, ctx: AppContext, lang: str) -> None:
    await call.answer()
    items = await ctx.repo.recent_activity(15)
    if not items:
        await respond(call, t(lang, "adm_history_title") + "\n" + t(lang, "adm_empty"), _rows([home_btn(lang)]))
        return
    buttons = []
    for it in items:
        if it["kind"] == "lead":
            label = f"📝 #{it['id']} · {admin_ui.lead_status_label(lang, it['status'])} · {it['title']} · {fmt_dt(it['created_at'])}"
            buttons.append([btn(label[:60], AdmCb(sec="ld", act="view", id=it["id"]))])
        else:
            label = f"🎧 #{it['id']} · {admin_ui.ticket_status_label(lang, it['status'])} · {t(lang, 'cat_' + it['title'])} · {fmt_dt(it['created_at'])}"
            buttons.append([btn(label[:60], AdmCb(sec="tk", act="view", id=it["id"]))])
    buttons.append([home_btn(lang)])
    await respond(call, t(lang, "adm_history_title"), InlineKeyboardMarkup(inline_keyboard=buttons))


# ───────────── услуги и цены ─────────────
async def _svc_list(event: Event, ctx: AppContext, lang: str) -> None:
    rows = await ctx.repo.list_services(active_only=False)
    buttons = []
    for r in rows:
        svc = ctx.localize_service(r, lang)
        mark = "" if r["is_active"] else "🙈 "
        label = f"{mark}{svc['title']} · {ctx.price_text(lang, svc['price'], svc['currency'])}"
        buttons.append([btn(label[:60], AdmCb(sec="sv", act="view", arg=r["id"]))])
    buttons.append([btn(t(lang, "adm_btn_add"), AdmCb(sec="sv", act="add"))])
    buttons.append([home_btn(lang)])
    await respond(event, t(lang, "adm_services_title"), InlineKeyboardMarkup(inline_keyboard=buttons))


async def _svc_card(event: Event, ctx: AppContext, lang: str, service_id: str) -> None:
    row = await ctx.repo.get_service(service_id)
    if row is None:
        await respond(event, t(lang, "adm_not_found"), _rows([btn(t(lang, "btn_back"), AdmCb(sec="sv")), home_btn(lang)]))
        return
    svc = ctx.localize_service(row, lang)
    text = t(
        lang, "adm_svc_card", title=escape(svc["title"]), id=escape(row["id"]),
        price=ctx.price_text(lang, svc["price"], svc["currency"]),
        active=t(lang, "adm_visible" if row["is_active"] else "adm_hidden"), text=escape(svc["text"]),
    )
    markup = _rows(
        [btn(t(lang, "adm_btn_price"), AdmCb(sec="sv", act="price", arg=service_id)),
         btn(t(lang, "adm_btn_hide" if row["is_active"] else "adm_btn_show"), AdmCb(sec="sv", act="tg", arg=service_id))],
        [btn(t(lang, "adm_btn_title"), AdmCb(sec="sv", act="tl", arg=service_id)),
         btn(t(lang, "adm_btn_text"), AdmCb(sec="sv", act="tx", arg=service_id))],
        [btn(t(lang, "btn_back"), AdmCb(sec="sv")), home_btn(lang)],
    )
    await respond(event, text, markup)


@router.callback_query(AdmCb.filter((F.sec == "sv") & (F.act == "ls")))
async def on_services(call: CallbackQuery, state: FSMContext, ctx: AppContext, lang: str) -> None:
    await call.answer()
    await state.clear()
    await _svc_list(call, ctx, lang)


@router.callback_query(AdmCb.filter((F.sec == "sv") & (F.act == "view")))
async def on_service_view(call: CallbackQuery, callback_data: AdmCb, state: FSMContext, ctx: AppContext, lang: str) -> None:
    await call.answer()
    await state.clear()
    await _svc_card(call, ctx, lang, callback_data.arg)


@router.callback_query(AdmCb.filter((F.sec == "sv") & (F.act == "tg")))
async def on_service_toggle(call: CallbackQuery, callback_data: AdmCb, ctx: AppContext, lang: str) -> None:
    row = await ctx.repo.get_service(callback_data.arg)
    if row is None:
        await call.answer(t(lang, "adm_not_found"), show_alert=True)
        return
    await ctx.repo.set_service_active(row["id"], not row["is_active"])
    await call.answer(t(lang, "adm_saved"))
    await _svc_card(call, ctx, lang, row["id"])


def _svc_cancel(lang: str, service_id: str = "") -> InlineKeyboardMarkup:
    back = AdmCb(sec="sv", act="view", arg=service_id) if service_id else AdmCb(sec="sv")
    return _rows([btn(t(lang, "btn_cancel"), back)])


@router.callback_query(AdmCb.filter((F.sec == "sv") & (F.act == "price")))
async def on_price_start(call: CallbackQuery, callback_data: AdmCb, state: FSMContext, ctx: AppContext, lang: str) -> None:
    await call.answer()
    if await ctx.repo.get_service(callback_data.arg) is None:
        await respond(call, t(lang, "adm_not_found"), _rows([home_btn(lang)]))
        return
    await state.set_state(AdminSvc.price)
    await state.update_data(service_id=callback_data.arg)
    await say(call, t(lang, "adm_ask_price"), reply_markup=_svc_cancel(lang, callback_data.arg))


@router.message(AdminSvc.price, F.text)
async def on_price_value(message: Message, state: FSMContext, ctx: AppContext, lang: str) -> None:
    price = valid_price(message.text)
    if price is None:
        await message.answer(t(lang, "adm_invalid"))
        return
    service_id = (await state.get_data()).get("service_id", "")
    await state.clear()
    if await ctx.repo.get_service(service_id) is None:
        await message.answer(t(lang, "adm_not_found"))
        return
    await ctx.repo.set_service_price(service_id, price)
    await message.answer(t(lang, "adm_saved"))
    await _svc_card(message, ctx, lang, service_id)


def _lang_pick(lang: str, act: str, service_id: str) -> InlineKeyboardMarkup:
    rows = [[btn(language_label(code), AdmCb(sec="sv", act=act, arg=service_id, id=i + 1))] for i, code in enumerate(LANGS)]
    rows.append([btn(t(lang, "btn_cancel"), AdmCb(sec="sv", act="view", arg=service_id))])
    return InlineKeyboardMarkup(inline_keyboard=rows)


@router.callback_query(AdmCb.filter((F.sec == "sv") & F.act.in_({"tl", "tx"})))
async def on_text_pick_lang(call: CallbackQuery, callback_data: AdmCb, ctx: AppContext, lang: str) -> None:
    await call.answer()
    if await ctx.repo.get_service(callback_data.arg) is None:
        await respond(call, t(lang, "adm_not_found"), _rows([home_btn(lang)]))
        return
    await respond(call, t(lang, "adm_pick_lang"), _lang_pick(lang, callback_data.act + "l", callback_data.arg))


@router.callback_query(AdmCb.filter((F.sec == "sv") & F.act.in_({"tll", "txl"})))
async def on_text_start(call: CallbackQuery, callback_data: AdmCb, state: FSMContext, ctx: AppContext, lang: str) -> None:
    await call.answer()
    index = callback_data.id - 1
    if not (0 <= index < len(LANGS)) or await ctx.repo.get_service(callback_data.arg) is None:
        return
    code = LANGS[index]
    is_title = callback_data.act == "tll"
    await state.set_state(AdminSvc.title if is_title else AdminSvc.text)
    await state.update_data(service_id=callback_data.arg, lang=code)
    prompt = t(lang, "adm_ask_title" if is_title else "adm_ask_text", language=language_label(code))
    await say(call, prompt, reply_markup=_svc_cancel(lang, callback_data.arg))


@router.message(AdminSvc.title, F.text)
async def on_title_value(message: Message, state: FSMContext, ctx: AppContext, lang: str) -> None:
    title = valid_title(message.text)
    if title is None:
        await message.answer(t(lang, "adm_invalid"))
        return
    data = await state.get_data()
    await state.clear()
    if not await ctx.repo.update_service_text(data.get("service_id", ""), data.get("lang", ""), title=title):
        await message.answer(t(lang, "adm_not_found"))
        return
    await message.answer(t(lang, "adm_saved"))
    await _svc_card(message, ctx, lang, data["service_id"])


@router.message(AdminSvc.text, F.text)
async def on_text_value(message: Message, state: FSMContext, ctx: AppContext, lang: str) -> None:
    text = valid_details(message.text, 600)
    if not text:
        await message.answer(t(lang, "adm_invalid"))
        return
    data = await state.get_data()
    await state.clear()
    if not await ctx.repo.update_service_text(data.get("service_id", ""), data.get("lang", ""), text=text):
        await message.answer(t(lang, "adm_not_found"))
        return
    await message.answer(t(lang, "adm_saved"))
    await _svc_card(message, ctx, lang, data["service_id"])


# добавление новой услуги: название → цена → описание
@router.callback_query(AdmCb.filter((F.sec == "sv") & (F.act == "add")))
async def on_add_start(call: CallbackQuery, state: FSMContext, lang: str) -> None:
    await call.answer()
    await state.set_state(AdminSvc.new_title)
    await say(call, t(lang, "adm_ask_new_title"), reply_markup=_svc_cancel(lang))


@router.message(AdminSvc.new_title, F.text)
async def on_new_title(message: Message, state: FSMContext, lang: str) -> None:
    title = valid_title(message.text)
    if title is None:
        await message.answer(t(lang, "adm_invalid"))
        return
    await state.update_data(title=title)
    await state.set_state(AdminSvc.new_price)
    await message.answer(t(lang, "adm_ask_new_price"), reply_markup=_svc_cancel(lang))


@router.message(AdminSvc.new_price, F.text)
async def on_new_price(message: Message, state: FSMContext, lang: str) -> None:
    price = valid_price(message.text)
    if price is None:
        await message.answer(t(lang, "adm_invalid"))
        return
    await state.update_data(price=price)
    await state.set_state(AdminSvc.new_text)
    await message.answer(t(lang, "adm_ask_new_text"), reply_markup=_svc_cancel(lang))


@router.message(AdminSvc.new_text, F.text)
async def on_new_text(message: Message, state: FSMContext, ctx: AppContext, lang: str) -> None:
    text = valid_details(message.text, 600)
    if not text:
        await message.answer(t(lang, "adm_invalid"))
        return
    data = await state.get_data()
    await state.clear()
    taken = {r["id"] for r in await ctx.repo.list_services(active_only=False)}
    service_id = slugify(data["title"], taken)
    await ctx.repo.create_service(service_id, int(data["price"]), data["title"], text)
    await message.answer(t(lang, "adm_saved"))
    await _svc_card(message, ctx, lang, service_id)
