"""Многоязычность и «проводка»: все тексты есть на 4 языках, все вызовы t() корректны, у каждой кнопки есть обработчик."""

import ast
import asyncio
import inspect
import re
from pathlib import Path

from nexora_bot.bot import callbacks, keyboards
from nexora_bot.bot.handlers import admin, ai_chat, assistant, business, fallback, start, support
from nexora_bot.content import SUPPORT_CATEGORIES
from nexora_bot.db import LEAD_STATUSES, TICKET_STATUSES
from nexora_bot.i18n import LANGS, detect_language, placeholders, t, texts_for
from nexora_bot.i18n import en, ru, sk, uk

ROOT = Path(__file__).resolve().parent.parent


def test_all_languages_have_identical_keys_and_placeholders():
    base = en.S
    assert len(base) >= 180
    for module in (uk, ru, sk):
        assert set(module.S) == set(base), (module.__name__, set(base) ^ set(module.S))
        for key, text in module.S.items():
            assert placeholders(text) == placeholders(base[key]), (module.__name__, key)
            assert text.strip(), (module.__name__, key)


def test_translations_are_really_translated():
    # защита от «забыли перевести»: тексты не должны совпадать с английскими (кроме коротких технических)
    def has_words(text: str) -> bool:  # шаблон из одних подстановок и значков (например, service_card) переводить нечего
        return bool(re.search(r"[^\W\d_]{3,}", re.sub(r"\{[^}]*\}|<[^>]+>", "", text)))

    for module in (uk, ru, sk):
        same = [k for k, v in module.S.items() if v == en.S[k] and len(v) > 25 and has_words(v)]
        assert not same, (module.__name__, same)
    assert re.search("[іїє]", " ".join(uk.S.values())) and re.search("[ыэё]", " ".join(ru.S.values()))
    assert re.search("[ľščťžýáíéô]", " ".join(sk.S.values()))


def test_language_detection():
    assert [detect_language(c) for c in ("uk", "ru", "en", "sk", "cs", "be", "de", None, "uk-UA", "en-US")] == [
        "uk", "ru", "en", "sk", "sk", "ru", "en", "en", "uk", "en"]


DYNAMIC_PREFIXES = {
    "cat_": SUPPORT_CATEGORIES, "mode_": keyboards.AI_MODES, "status_": TICKET_STATUSES, "lead_": LEAD_STATUSES,
    "adm_kind_": ("lead", "ticket"),
}


def test_every_t_call_in_code_uses_existing_keys_and_exact_placeholders():
    checked = 0
    for path in (ROOT / "nexora_bot").rglob("*.py"):
        if "i18n" in path.parts:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "t"):
                continue
            if len(node.args) < 2:
                continue
            key_node = node.args[1]
            kwargs = {k.arg for k in node.keywords if k.arg}
            has_star = any(k.arg is None for k in node.keywords)
            where = f"{path.name}:{node.lineno}"
            if isinstance(key_node, ast.Constant) and isinstance(key_node.value, str):
                keys = [key_node.value]
            elif isinstance(key_node, ast.JoinedStr) and isinstance(key_node.values[0], ast.Constant):
                prefix = key_node.values[0].value
                assert prefix in DYNAMIC_PREFIXES, f"{where}: неизвестный динамический ключ {prefix}"
                keys = [prefix + v for v in DYNAMIC_PREFIXES[prefix]]
            elif isinstance(key_node, ast.IfExp):
                keys = [n.value for n in (key_node.body, key_node.orelse) if isinstance(n, ast.Constant)]
            else:
                continue  # переменная — проверяется в рантайме тестами сценариев
            for key in keys:
                assert key in en.S, f"{where}: нет ключа {key}"
                if not has_star:
                    assert kwargs == set(placeholders(en.S[key])), f"{where}: «{key}» ждёт {placeholders(en.S[key])}, передано {kwargs}"
                checked += 1
    assert checked > 150, checked


def test_menu_texts_are_unique_per_language_and_routes_exist():
    for key in keyboards.MENU_KEYS:
        labels = [t(lang, key) for lang in LANGS]
        assert set(texts_for(key)) == set(labels)  # одинаковая подпись на двух языках допустима: обработчик один
    for lang in LANGS:
        labels = [t(lang, key) for key in keyboards.MENU_KEYS + ("menu_admin",)]
        assert len(set(labels)) == len(labels), f"кнопки меню на языке {lang} должны отличаться друг от друга"


def test_every_callback_prefix_has_a_registered_handler():
    """Каждый тип inline-кнопок, который создаёт бот, обрабатывается (иначе нажатие «зависнет»)."""
    handled = set()
    for module in (start, admin, assistant, ai_chat, support, fallback):
        for handler in module.router.callback_query.handlers:
            for flt in handler.filters:
                cls = getattr(getattr(flt, "callback", None), "__self__", None)
                data_cls = getattr(flt.callback, "callback_data", None) if hasattr(flt, "callback") else None
                if data_cls is not None:
                    handled.add(data_cls.__prefix__)
    classes = [c for _, c in inspect.getmembers(callbacks, inspect.isclass)
               if issubclass(c, callbacks.CallbackData) and c is not callbacks.CallbackData]
    assert {c.__prefix__ for c in classes} <= handled, {c.__prefix__ for c in classes} - handled


def test_callback_data_fits_telegram_limit_in_worst_case():
    worst = [
        callbacks.AdmCb(sec="usr", act="unban", id=999_999_999_999, arg="", page=999),
        callbacks.AdmCb(sec="sv", act="txl", id=4, arg="a" * 24, page=0),
        callbacks.SvcCb(act="order", id="a" * 24), callbacks.OrderCb(act="pick", arg="a" * 24),
        callbacks.AiCb(act="open", arg="9" * 12), callbacks.SupCb(act="view", arg="9" * 12),
    ]
    for item in worst:
        assert len(item.pack().encode()) <= 64, item.pack()


def test_main_and_handler_modules_import_cleanly():
    import importlib

    for name in ("main",):
        importlib.import_module(name)
    for module in (business, fallback):
        assert module.router
