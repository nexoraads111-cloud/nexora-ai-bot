"""Проверка переводов: одинаковые ключи и плейсхолдеры во всех языках, корректный HTML."""
from __future__ import annotations

import re
import sys
from html.parser import HTMLParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from nexora_bot.i18n import LANGS, placeholders, strings  # noqa: E402

ALLOWED_TAGS = {"b", "i", "code", "pre", "a", "u", "s"}


class _Checker(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.stack: list[str] = []
        self.errors: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag not in ALLOWED_TAGS:
            self.errors.append(f"тег <{tag}> не поддерживается Telegram")
        self.stack.append(tag)

    def handle_endtag(self, tag):
        if not self.stack or self.stack[-1] != tag:
            self.errors.append(f"неверная вложенность </{tag}>")
        else:
            self.stack.pop()


def check() -> list[str]:
    problems: list[str] = []
    base = strings("en")
    for lang in LANGS:
        table = strings(lang)
        missing = sorted(set(base) - set(table))
        extra = sorted(set(table) - set(base))
        if missing:
            problems.append(f"[{lang}] нет ключей: {', '.join(missing)}")
        if extra:
            problems.append(f"[{lang}] лишние ключи: {', '.join(extra)}")
        for key, text in table.items():
            if key in base and placeholders(text) != placeholders(base[key]):
                problems.append(f"[{lang}] {key}: плейсхолдеры {sorted(placeholders(text))} != {sorted(placeholders(base[key]))}")
            if not text.strip():
                problems.append(f"[{lang}] {key}: пустая строка")
            # Подставляем заглушки и проверяем HTML
            filled = re.sub(r"\{[a-z_]+\}", "x", text)
            checker = _Checker()
            checker.feed(filled)
            if checker.stack:
                checker.errors.append("не закрыты теги: " + ", ".join(checker.stack))
            for err in checker.errors:
                problems.append(f"[{lang}] {key}: {err}")
        # Названия кнопок меню должны быть различимы между собой
        menu = [table[k] for k in table if k.startswith("menu_")]
        if len(menu) != len(set(menu)):
            problems.append(f"[{lang}] есть одинаковые подписи в меню")
    return problems


if __name__ == "__main__":
    issues = check()
    if issues:
        print("\n".join(issues))
        sys.exit(1)
    count = len(strings("en"))
    print(f"OK: {count} ключей × {len(LANGS)} языка, плейсхолдеры и HTML в порядке")
