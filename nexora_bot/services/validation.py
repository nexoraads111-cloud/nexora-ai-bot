"""Проверка и очистка пользовательского ввода."""

from __future__ import annotations

import re
from typing import Optional

_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f​-‏‪-‮⁠﻿]")
_MANY_NEWLINES = re.compile(r"\n{3,}")
_LINK = re.compile(
    r"(https?://|www\.|t\.me/|telegram\.me/|\b[a-z0-9-]{2,}\.(?:com|net|org|ru|ua|sk|cz|io|me|xyz|top|info|biz|shop|site|online|link|cc|tk)\b)",
    re.IGNORECASE,
)
_EMAIL = re.compile(r"^[A-Za-z0-9._%+\-]{1,64}@[A-Za-z0-9\-]{1,63}(?:\.[A-Za-z0-9\-]{1,63})*\.[A-Za-z]{2,24}$")
_PHONE = re.compile(r"^\+?\d{7,15}$")
_TG = re.compile(r"^@?([A-Za-z][A-Za-z0-9_]{4,31})$")
_TG_LINK = re.compile(r"^(?:https?://)?(?:t\.me|telegram\.me)/([A-Za-z][A-Za-z0-9_]{4,31})/?$", re.IGNORECASE)
_NAME = re.compile(r"^[^\W\d_][\w .,'’\-&]{1,59}$", re.UNICODE)


def clean_text(text: str, max_len: int) -> str:
    """Убирает управляющие символы, схлопывает пустые строки и обрезает до max_len."""
    text = _CONTROL.sub("", (text or "").replace("\r\n", "\n").replace("\r", "\n"))
    text = _MANY_NEWLINES.sub("\n\n", text).strip()
    return text[:max_len]


def count_links(text: str) -> int:
    return len(_LINK.findall(text or ""))


def valid_name(raw: str) -> Optional[str]:
    name = clean_text(raw, 80)
    name = re.sub(r"\s+", " ", name)
    if not (2 <= len(name) <= 60) or count_links(name) or not _NAME.match(name):
        return None
    if sum(ch.isalpha() for ch in name) < 2:
        return None
    return name


def normalize_contact(raw: str) -> Optional[str]:
    """Принимает email, телефон или Telegram (@name / t.me/name). Возвращает нормализованную строку или None."""
    value = clean_text(raw, 120).replace("\n", " ").strip()
    if not value:
        return None
    if _EMAIL.match(value):
        return value.lower()
    link = _TG_LINK.match(value)
    if link:
        return "@" + link.group(1)
    tg = _TG.match(value)
    if tg and not value[0].isdigit():
        return "@" + tg.group(1)
    phone = re.sub(r"[\s().\-]", "", value)
    if _PHONE.match(phone):
        return phone
    return None


def valid_details(raw: str, max_len: int = 1000) -> Optional[str]:
    text = clean_text(raw, max_len + 1)
    if len(text) > max_len or count_links(text) > 2:
        return None
    return text


def valid_ticket_text(raw: str, max_len: int = 2000) -> Optional[str]:
    text = clean_text(raw, max_len + 1)
    if not (5 <= len(text) <= max_len) or count_links(text) > 3:
        return None
    return text


def valid_message(raw: str, max_len: int = 2000) -> Optional[str]:
    """Короткое сообщение в переписке (ответ клиента/админа)."""
    text = clean_text(raw, max_len + 1)
    if not (1 <= len(text) <= max_len):
        return None
    return text


def valid_price(raw: str) -> Optional[int]:
    value = re.sub(r"[\s€]", "", clean_text(raw, 20))
    if not value.isdigit():
        return None
    number = int(value)
    return number if 0 <= number <= 1_000_000 else None


def valid_title(raw: str, max_len: int = 60) -> Optional[str]:
    text = re.sub(r"\s+", " ", clean_text(raw, max_len + 1))
    return text if 2 <= len(text) <= max_len else None


def slugify(title: str, taken: set[str]) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:24] or "service"
    slug, n = base, 2
    while slug in taken:
        slug = f"{base}-{n}"
        n += 1
    return slug
