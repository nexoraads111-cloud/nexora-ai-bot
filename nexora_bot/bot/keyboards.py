"""Клавиатуры: главное меню (reply) и inline-кнопки модулей."""

from __future__ import annotations

from typing import Any, Optional, Sequence

from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup

from ..content import Company
from ..i18n import LANGS, language_label, t
from .callbacks import AiCb, LangCb, LeadCb, Nav, OrderCb, SetCb, SupCb, SvcCb


def btn(text: str, data: CallbackData) -> InlineKeyboardButton:
    return InlineKeyboardButton(text=text, callback_data=data.pack())


def url_btn(text: str, url: str) -> InlineKeyboardButton:
    return InlineKeyboardButton(text=text, url=url)


def _rows(*rows: Sequence[InlineKeyboardButton]) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[list(r) for r in rows if r])


def menu_btn(lang: str) -> InlineKeyboardButton:
    return btn(t(lang, "btn_menu"), Nav(to="menu"))


# ───────────── главное меню ─────────────
MENU_KEYS = (
    "menu_assistant", "menu_ai", "menu_support", "menu_portfolio", "menu_pricing", "menu_about",
    "menu_profile", "menu_settings", "menu_language", "menu_help",
)


def main_menu(lang: str, is_admin: bool = False) -> ReplyKeyboardMarkup:
    def b(key: str) -> KeyboardButton:
        return KeyboardButton(text=t(lang, key))

    rows = [
        [b("menu_assistant"), b("menu_ai")],
        [b("menu_support"), b("menu_portfolio")],
        [b("menu_pricing"), b("menu_about")],
        [b("menu_profile"), b("menu_settings")],
        [b("menu_language"), b("menu_help")],
    ]
    if is_admin:
        rows.append([b("menu_admin")])
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True, is_persistent=True)


# ───────────── язык / профиль / настройки ─────────────
def language_kb(current: Optional[str] = None) -> InlineKeyboardMarkup:
    rows = []
    for code in LANGS:
        label = language_label(code) + (" ✓" if code == current else "")
        rows.append([btn(label, LangCb(code=code))])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def settings_kb(lang: str) -> InlineKeyboardMarkup:
    return _rows(
        [btn(t(lang, "set_language"), Nav(to="lang"))],
        [btn(t(lang, "set_clear_ai"), SetCb(act="clear"))],
        [btn(t(lang, "set_delete_all"), SetCb(act="del"))],
        [menu_btn(lang)],
    )


def confirm_kb(lang: str, yes: CallbackData, no_to: str = "settings") -> InlineKeyboardMarkup:
    return _rows([btn(t(lang, "btn_yes_delete"), yes), btn(t(lang, "btn_cancel"), Nav(to=no_to))])


def back_menu_kb(lang: str) -> InlineKeyboardMarkup:
    return _rows([menu_btn(lang)])


# ───────────── ассистент студии ─────────────
def assistant_kb(lang: str) -> InlineKeyboardMarkup:
    return _rows(
        [btn(t(lang, "btn_services"), Nav(to="services")), btn(t(lang, "btn_pricing"), Nav(to="pricing"))],
        [btn(t(lang, "btn_portfolio"), Nav(to="portfolio")), btn(t(lang, "btn_order"), Nav(to="order"))],
        [btn(t(lang, "btn_ask"), Nav(to="ask")), btn(t(lang, "btn_contacts"), Nav(to="contacts"))],
        [btn(t(lang, "btn_about"), Nav(to="about")), menu_btn(lang)],
    )


def services_kb(lang: str, services: Sequence[dict[str, Any]], price_fn) -> InlineKeyboardMarkup:
    rows = [
        [btn(f"{s['title']} · {price_fn(lang, s['price'], s['currency'])}", SvcCb(act="view", id=s["id"]))]
        for s in services
    ]
    rows.append([btn(t(lang, "btn_back"), Nav(to="assistant")), menu_btn(lang)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def service_card_kb(lang: str, service_id: str) -> InlineKeyboardMarkup:
    return _rows(
        [btn(t(lang, "btn_order_this"), SvcCb(act="order", id=service_id))],
        [btn(t(lang, "btn_back"), Nav(to="services")), menu_btn(lang)],
    )


def pricing_kb(lang: str) -> InlineKeyboardMarkup:
    return _rows(
        [btn(t(lang, "btn_order"), Nav(to="order")), btn(t(lang, "btn_ask"), Nav(to="ask"))],
        [btn(t(lang, "btn_services"), Nav(to="services")), menu_btn(lang)],
    )


def portfolio_kb(lang: str, company: Company) -> InlineKeyboardMarkup:
    rows = []
    pair: list[InlineKeyboardButton] = []
    for item in company.portfolio:
        pair.append(url_btn(f"🔗 {item.name}", item.url))
        if len(pair) == 2:
            rows.append(pair)
            pair = []
    if pair:
        rows.append(pair)
    rows.append([btn(t(lang, "btn_order"), Nav(to="order")), menu_btn(lang)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def contacts_kb(lang: str, company: Company) -> InlineKeyboardMarkup:
    first = [url_btn(t(lang, "btn_site"), company.site_url)]
    if company.telegram_url:
        first.append(url_btn(t(lang, "btn_telegram"), company.telegram_url))
    return _rows(first, [btn(t(lang, "btn_order"), Nav(to="order")), menu_btn(lang)])


def about_kb(lang: str, company: Company) -> InlineKeyboardMarkup:
    return _rows(
        [btn(t(lang, "btn_contacts"), Nav(to="contacts")), url_btn(t(lang, "btn_site"), company.site_url)],
        [btn(t(lang, "btn_order"), Nav(to="order")), menu_btn(lang)],
    )


def ask_kb(lang: str) -> InlineKeyboardMarkup:
    return _rows([btn(t(lang, "btn_order"), Nav(to="order")), menu_btn(lang)])


# ───────────── заказ ─────────────
def order_pick_kb(lang: str, services: Sequence[dict[str, Any]], price_fn) -> InlineKeyboardMarkup:
    rows = [
        [btn(f"{s['title']} · {price_fn(lang, s['price'], s['currency'])}", OrderCb(act="pick", arg=s["id"]))]
        for s in services
    ]
    rows.append([btn(t(lang, "btn_cancel"), OrderCb(act="cancel"))])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def order_cancel_kb(lang: str) -> InlineKeyboardMarkup:
    return _rows([btn(t(lang, "btn_cancel"), OrderCb(act="cancel"))])


def order_contact_kb(lang: str, username: Optional[str]) -> InlineKeyboardMarkup:
    rows = []
    if username:
        rows.append([btn(t(lang, "btn_use_username", username="@" + username), OrderCb(act="me"))])
    rows.append([btn(t(lang, "btn_cancel"), OrderCb(act="cancel"))])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def order_details_kb(lang: str) -> InlineKeyboardMarkup:
    return _rows(
        [btn(t(lang, "btn_skip"), OrderCb(act="skip")), btn(t(lang, "btn_cancel"), OrderCb(act="cancel"))]
    )


def order_confirm_kb(lang: str) -> InlineKeyboardMarkup:
    return _rows(
        [btn(t(lang, "btn_submit"), OrderCb(act="send"))],
        [btn(t(lang, "btn_cancel"), OrderCb(act="cancel"))],
    )


# ───────────── ИИ-чат ─────────────
AI_MODES = ("general", "text", "ideas", "code")


def ai_kb(lang: str) -> InlineKeyboardMarkup:
    modes = [btn(t(lang, f"mode_{m}"), AiCb(act="mode", arg=m)) for m in AI_MODES]
    return _rows(
        modes[:2], modes[2:],
        [btn(t(lang, "btn_ai_new"), AiCb(act="new")), btn(t(lang, "btn_ai_history"), AiCb(act="hist"))],
        [menu_btn(lang)],
    )


def ai_footer_kb(lang: str) -> InlineKeyboardMarkup:
    return _rows([btn(t(lang, "btn_ai_new"), AiCb(act="new")), btn(t(lang, "btn_ai_history"), AiCb(act="hist"))])


def ai_history_kb(lang: str, labels: Sequence[tuple[int, str]]) -> InlineKeyboardMarkup:
    rows = [[btn(label, AiCb(act="open", arg=str(conv_id)))] for conv_id, label in labels]
    rows.append([btn(t(lang, "btn_back"), Nav(to="ai")), menu_btn(lang)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


# ───────────── поддержка ─────────────
def support_kb(lang: str) -> InlineKeyboardMarkup:
    return _rows(
        [btn(t(lang, "btn_sup_new"), SupCb(act="new")), btn(t(lang, "btn_sup_my"), SupCb(act="my"))],
        [menu_btn(lang)],
    )


def support_cat_kb(lang: str, categories: Sequence[str]) -> InlineKeyboardMarkup:
    rows = [[btn(t(lang, f"cat_{c}"), SupCb(act="cat", arg=c))] for c in categories]
    rows.append([btn(t(lang, "btn_back"), Nav(to="support"))])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def support_cancel_kb(lang: str) -> InlineKeyboardMarkup:
    return _rows([btn(t(lang, "btn_cancel"), Nav(to="support"))])


def tickets_kb(lang: str, tickets: Sequence[dict[str, Any]]) -> InlineKeyboardMarkup:
    rows = [
        [btn(f"#{tk['id']} · {t(lang, 'status_' + tk['status'])} · {t(lang, 'cat_' + tk['category'])}",
             SupCb(act="view", arg=str(tk["id"])))]
        for tk in tickets
    ]
    rows.append([btn(t(lang, "btn_back"), Nav(to="support")), menu_btn(lang)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def ticket_view_kb(lang: str, ticket_id: int) -> InlineKeyboardMarkup:
    return _rows(
        [btn(t(lang, "btn_sup_reply"), SupCb(act="reply", arg=str(ticket_id)))],
        [btn(t(lang, "btn_back"), SupCb(act="my")), menu_btn(lang)],
    )


def client_reply_kb(lang: str, kind: str, ref_id: int) -> InlineKeyboardMarkup:
    """Кнопка «Ответить» под сообщением администратора."""
    if kind == "ticket":
        return _rows([btn(t(lang, "btn_sup_reply"), SupCb(act="reply", arg=str(ref_id)))])
    return _rows([btn(t(lang, "btn_lead_reply"), LeadCb(act="reply", id=ref_id))])
