"""Редактируемое содержимое: данные студии (company.json)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

LANGS = ("uk", "ru", "en", "sk")
SUPPORT_CATEGORIES = ("site", "order", "tech", "coop", "other")


@dataclass(frozen=True)
class PortfolioItem:
    id: str
    name: str
    url: str
    texts: dict[str, str]

    def text(self, lang: str) -> str:
        return self.texts.get(lang) or self.texts.get("en") or ""


@dataclass(frozen=True)
class Company:
    bot_name: str
    studio_name: str
    site_url: str
    email: str
    phones: tuple[str, ...]
    telegram_url: str
    instagram_url: str
    location: dict[str, str]
    about: dict[str, str]
    highlights: dict[str, tuple[str, ...]]
    business_prompt_template: str
    support_categories: tuple[str, ...]
    services_seed: tuple[dict[str, Any], ...]
    portfolio: tuple[PortfolioItem, ...]

    def about_text(self, lang: str) -> str:
        raw = self.about.get(lang) or self.about.get("en") or ""
        return raw.replace("{studio}", self.studio_name)

    def location_text(self, lang: str) -> str:
        return self.location.get(lang) or self.location.get("en") or ""

    def highlights_for(self, lang: str) -> tuple[str, ...]:
        return self.highlights.get(lang) or self.highlights.get("en") or ()


def _require(data: dict, key: str, kind: type) -> Any:
    value = data.get(key)
    if not isinstance(value, kind):
        raise ValueError(f"company.json: поле «{key}» отсутствует или имеет неверный тип")
    return value


def load_company(path: Path) -> Company:
    with open(path, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    contacts = _require(data, "contacts", dict)
    services = _require(data, "services", list)
    portfolio = _require(data, "portfolio", list)
    seen: set[str] = set()
    for svc in services:
        sid = svc.get("id")
        if not sid or sid in seen:
            raise ValueError("company.json: у каждой услуги должен быть уникальный id")
        seen.add(sid)
        if not isinstance(svc.get("price_from"), int) or svc["price_from"] < 0:
            raise ValueError(f"company.json: услуга {sid}: price_from должно быть целым числом ≥ 0")
        for lang in LANGS:
            tr = svc.get("i18n", {}).get(lang)
            if not tr or not tr.get("title"):
                raise ValueError(f"company.json: услуга {sid}: нет перевода «{lang}»")
    categories = tuple(data.get("support_categories", ["other"]))
    for cat in categories:
        if cat not in SUPPORT_CATEGORIES:
            raise ValueError(f"company.json: неизвестная категория поддержки «{cat}» (допустимо: {', '.join(SUPPORT_CATEGORIES)})")
    items = []
    for p in portfolio:
        if not str(p.get("url", "")).startswith("https://"):
            raise ValueError(f"company.json: проект {p.get('name')}: url должен начинаться с https://")
        items.append(PortfolioItem(id=p["id"], name=p["name"], url=p["url"], texts=dict(p.get("i18n", {}))))
    return Company(
        bot_name=_require(data, "bot_name", str),
        studio_name=_require(data, "studio_name", str),
        site_url=_require(data, "site_url", str).rstrip("/"),
        email=str(contacts.get("email", "")),
        phones=tuple(contacts.get("phones", [])),
        telegram_url=str(contacts.get("telegram", "")),
        instagram_url=str(contacts.get("instagram", "")),
        location=dict(data.get("location", {})),
        about=dict(_require(data, "about", dict)),
        highlights={k: tuple(v) for k, v in dict(data.get("highlights", {})).items()},
        business_prompt_template=_require(data, "business_prompt_template", str),
        support_categories=categories,
        services_seed=tuple(services),
        portfolio=tuple(items),
    )
