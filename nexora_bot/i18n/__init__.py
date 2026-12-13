"""Переводы интерфейса: украинский, русский, английский, словацкий."""

from __future__ import annotations

import string
from typing import Any, Optional

from . import en, ru, sk, uk

LANGS = ("uk", "ru", "en", "sk")
DEFAULT_LANG = "en"
_MODULES = {"uk": uk, "ru": ru, "en": en, "sk": sk}


def strings(lang: str) -> dict[str, str]:
    return _MODULES.get(lang, en).S


def t(lang: str, key: str, **kwargs: Any) -> str:
    """Возвращает строку на языке lang (с запасным английским) и подставляет значения."""
    text = strings(lang).get(key)
    if text is None:
        text = en.S[key]
    return text.format(**kwargs) if kwargs else text


def texts_for(key: str) -> frozenset[str]:
    """Все варианты строки на всех языках — для распознавания нажатий кнопок меню."""
    return frozenset(_MODULES[lang].S[key] for lang in LANGS)


def language_label(lang: str) -> str:
    module = _MODULES.get(lang, en)
    return f"{module.FLAG} {module.NAME}"


def language_name(lang: str) -> str:
    return _MODULES.get(lang, en).NAME


# Названия языков для системных подсказок ИИ (на английском)
AI_LANGUAGE_NAMES = {"uk": "Ukrainian", "ru": "Russian", "en": "English", "sk": "Slovak"}


def detect_language(language_code: Optional[str]) -> str:
    """Telegram language_code («uk», «ru», «sk», «en-US», …) → один из поддерживаемых языков."""
    code = (language_code or "").lower().replace("_", "-")
    primary = code.split("-", 1)[0]
    if primary in {"uk", "ru", "sk", "en"}:
        return primary
    if primary == "be":  # белорусский ближе к русскому интерфейсу
        return "ru"
    if primary == "cs":  # чешский ближе к словацкому
        return "sk"
    return DEFAULT_LANG


def placeholders(text: str) -> set[str]:
    return {name for _, name, _, _ in string.Formatter().parse(text) if name}
