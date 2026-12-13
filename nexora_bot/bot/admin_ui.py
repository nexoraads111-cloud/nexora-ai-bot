"""Тексты и клавиатуры карточек для администратора (общие для уведомлений и панели)."""

from __future__ import annotations

from typing import Any, Optional, Sequence

from aiogram.types import InlineKeyboardMarkup

from ..ai.format import escape
from ..db import LEAD_STATUSES, TICKET_STATUSES
from ..i18n import t
from .callbacks import AdmCb
from .keyboards import _rows, btn
from .utils import fmt_dt, user_ref

HISTORY_LIMIT = 6
MSG_PREVIEW = 350  # 8 сообщений × 350 знаков укладываются в лимит Telegram (4096)
NOTICE_PREVIEW = 1200


def history_text(lang: str, rows: Sequence[dict[str, Any]]) -> str:
    """Переписка: «👤 Клиент: …» / «🛡 Админ: …» (последние сообщения)."""
    lines = []
    for r in rows:
        who = t(lang, "adm_who_client" if r["sender"] == "user" else "adm_who_admin")
        text = r["text"] if len(r["text"]) <= MSG_PREVIEW else r["text"][:MSG_PREVIEW] + "…"
        lines.append(f"{who} · {fmt_dt(r['created_at'])}\n{escape(text)}")
    return "\n\n".join(lines)


def lead_status_label(lang: str, status: str) -> str:
    return t(lang, f"lead_{status}")


def ticket_status_label(lang: str, status: str) -> str:
    return t(lang, f"status_{status}")


def lead_notice(lang: str, lead: dict[str, Any], user_row: Optional[dict[str, Any]]) -> tuple[str, InlineKeyboardMarkup]:
    text = t(
        lang, "adm_notify_lead",
        id=lead["id"], service=escape(lead["service_title"]), name=escape(lead["name"]),
        contact=escape(lead["contact"]), details=escape(lead["details"] or t(lang, "no_details")),
        user=user_ref(user_row, lead["user_id"]),
    )
    return text, lead_kb(lang, lead["id"], lead["status"])


def ticket_notice(lang: str, ticket: dict[str, Any], first_text: str, user_row: Optional[dict[str, Any]]) -> tuple[str, InlineKeyboardMarkup]:
    text = t(
        lang, "adm_notify_ticket",
        id=ticket["id"], category=t(lang, "cat_" + ticket["category"]), user=user_ref(user_row, ticket["user_id"]),
        text=escape(first_text[:NOTICE_PREVIEW]),
    )
    return text, ticket_kb(lang, ticket["id"], ticket["status"])


def lead_kb(lang: str, lead_id: int, status: str, back_page: int = 0) -> InlineKeyboardMarkup:
    status_row = [
        btn(("• " if s == status else "") + lead_status_label(lang, s), AdmCb(sec="ld", act="st", id=lead_id, arg=s))
        for s in LEAD_STATUSES
    ]
    return _rows(
        status_row[:2], status_row[2:],
        [btn(t(lang, "adm_btn_reply"), AdmCb(sec="ld", act="rp", id=lead_id))],
        [btn(t(lang, "btn_back"), AdmCb(sec="ld", act="ls", page=back_page)), btn(t(lang, "btn_menu"), AdmCb(sec="home"))],
    )


def ticket_kb(lang: str, ticket_id: int, status: str, back_page: int = 0) -> InlineKeyboardMarkup:
    status_row = [
        btn(("• " if s == status else "") + ticket_status_label(lang, s), AdmCb(sec="tk", act="st", id=ticket_id, arg=s))
        for s in TICKET_STATUSES
    ]
    return _rows(
        status_row,
        [btn(t(lang, "adm_btn_reply"), AdmCb(sec="tk", act="rp", id=ticket_id))],
        [btn(t(lang, "btn_back"), AdmCb(sec="tk", act="ls", page=back_page)), btn(t(lang, "btn_menu"), AdmCb(sec="home"))],
    )


def lead_card(lang: str, lead: dict[str, Any], user_row: Optional[dict[str, Any]], messages: Sequence[dict[str, Any]]) -> str:
    return t(
        lang, "adm_lead_card",
        id=lead["id"], status=lead_status_label(lang, lead["status"]), service=escape(lead["service_title"]),
        name=escape(lead["name"]), contact=escape(lead["contact"]),
        details=escape(lead["details"] or t(lang, "no_details")), user=user_ref(user_row, lead["user_id"]),
        created=fmt_dt(lead["created_at"]), history=history_text(lang, messages),
    ).rstrip()


def ticket_card(lang: str, ticket: dict[str, Any], user_row: Optional[dict[str, Any]], messages: Sequence[dict[str, Any]]) -> str:
    return t(
        lang, "adm_ticket_card",
        id=ticket["id"], status=ticket_status_label(lang, ticket["status"]),
        category=t(lang, "cat_" + ticket["category"]), user=user_ref(user_row, ticket["user_id"]),
        created=fmt_dt(ticket["created_at"]), history=history_text(lang, messages),
    ).rstrip()
