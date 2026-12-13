"""Юнит-тесты: конфигурация, проверка ввода, лимиты, форматирование, база данных, .env, логи."""

import asyncio
import logging
import re
from datetime import timedelta
from pathlib import Path

import pytest

from nexora_bot.ai.format import TG_LIMIT, escape, md_to_html, split_markdown, to_telegram_chunks
from nexora_bot.config import ConfigError, Settings, parse_id_list
from nexora_bot.content import load_company
from nexora_bot.db import Repository, now_iso
from nexora_bot.envfile import load_env_file, parse_env_text
from nexora_bot.logging_setup import RedactingFormatter
from nexora_bot.services import validation as v
from nexora_bot.services.ratelimit import AIGuard, FloodGuard, SlidingWindow

BASE = {"BOT_TOKEN": "123456789:" + "A" * 35}


# ───────────── конфигурация ─────────────
def test_config_minimal_and_defaults():
    s = Settings.from_env(BASE)
    assert s.mode == "polling" and s.ai_provider == "none" and not s.admin_ids
    assert s.database_url == "sqlite:///data/nexora.db" and s.gemini_model == "gemini-flash-latest"
    assert (s.ai_rate_per_minute, s.ai_daily_limit, s.leads_per_day, s.open_tickets_limit) == (6, 80, 3, 5)


@pytest.mark.parametrize("env, text", [
    ({}, "BOT_TOKEN"),
    ({"BOT_TOKEN": "nocolon"}, "BOT_TOKEN"),
    ({**BASE, "ADMIN_ID": "12ab"}, "ADMIN_ID"),
    ({**BASE, "BOT_MODE": "webhook"}, "WEBHOOK_BASE_URL"),
    ({**BASE, "BOT_MODE": "webhook", "WEBHOOK_BASE_URL": "https://x.io", "WEBHOOK_SECRET": "short"}, "WEBHOOK_SECRET"),
    ({**BASE, "BOT_MODE": "weird"}, "BOT_MODE"),
    ({**BASE, "AI_PROVIDER": "gemini"}, "GEMINI_API_KEY"),
    ({**BASE, "AI_PROVIDER": "openai"}, "AI_API_URL"),
    ({**BASE, "AI_API_URL": "http://insecure.example/x"}, "https"),
    ({**BASE, "AI_DAILY_LIMIT": "abc"}, "AI_DAILY_LIMIT"),
    ({**BASE, "PORT": "70000"}, "PORT"),
])
def test_config_rejects_bad_values_with_clear_message(env, text):
    with pytest.raises(ConfigError) as info:
        Settings.from_env(env)
    assert text in str(info.value)


def test_config_admins_modes_and_provider_selection():
    s = Settings.from_env({**BASE, "ADMIN_ID": "111, 222;333"})
    assert s.admin_ids == {111, 222, 333} and s.is_admin(222) and not s.is_admin(444) and not s.is_admin(None)
    assert Settings.from_env({**BASE, "RENDER_EXTERNAL_URL": "https://nexora.onrender.com/",
                              "WEBHOOK_SECRET": "x" * 20}).mode == "webhook"
    assert Settings.from_env({**BASE, "GEMINI_API_KEY": "g" * 12}).ai_provider == "gemini"
    legacy = {"AI_API_URL": "https://api.example.com/v1/chat/completions", "AI_API_KEY": "k" * 10, "AI_MODEL": "m"}
    s = Settings.from_env({**BASE, **legacy})
    assert s.ai_provider == "openai" and s.legacy_ai_configured
    s = Settings.from_env({**BASE, **legacy, "GEMINI_API_KEY": "g" * 12})
    assert s.ai_provider == "gemini" and s.legacy_ai_configured, "Gemini — основной, старые переменные нужны для Business"
    assert parse_id_list("1, x, 2", strict=False, name="X") == {1, 2}


def test_webhook_secret_is_made_telegram_safe_for_render_base64_values():
    ok = Settings.from_env({**BASE, "WEBHOOK_SECRET": "abc_DEF-0123456789xyz"})
    assert ok.webhook_secret_token == "abc_DEF-0123456789xyz"
    b64 = "Zm9vYmFyKy9iYXo9Zm9vYmFyKy9iYXo9="  # как у Render generateValue: есть «+», «/», «=»
    s = Settings.from_env({**BASE, "WEBHOOK_SECRET": b64})
    assert re.fullmatch(r"[A-Za-z0-9_-]{64}", s.webhook_secret_token), "Telegram принимает только такие символы"
    assert s.webhook_secret_token == Settings.from_env({**BASE, "WEBHOOK_SECRET": b64}).webhook_secret_token


def test_config_summary_never_contains_secrets():
    s = Settings.from_env({**BASE, "GEMINI_API_KEY": "SUPERSECRETKEY123", "WEBHOOK_SECRET": "WEBHOOKSECRET123456"})
    text = s.summary()
    for secret in ("SUPERSECRETKEY123", "WEBHOOKSECRET123456", BASE["BOT_TOKEN"]):
        assert secret not in text and secret not in repr(s.summary())


# ───────────── .env и логи ─────────────
def test_env_example_is_usable_as_is():
    """Копия .env.example + токен и ADMIN_ID должна давать рабочие настройки (polling, без ИИ-ключей)."""
    example = parse_env_text((Path(__file__).resolve().parent.parent / ".env.example").read_text(encoding="utf-8"))
    assert example["BOT_TOKEN"] == "" and example["GEMINI_API_KEY"] == "" and example["WEBHOOK_BASE_URL"] == ""
    s = Settings.from_env({**example, "BOT_TOKEN": BASE["BOT_TOKEN"], "ADMIN_ID": "111"})
    assert s.mode == "polling" and s.ai_provider == "none" and s.database_url == "sqlite:///data/nexora.db"
    assert 111 in s.admin_ids and not s.allowed_chat_ids


def test_env_file_parser(tmp_path: Path, monkeypatch):
    text = "# comment\nA=1\nexport B='two words'\nC=\"x#y\"\nD=val # trailing\nbad line\n=novalue\nE=\n"
    assert parse_env_text(text) == {"A": "1", "B": "two words", "C": "x#y", "D": "val", "E": ""}
    f = tmp_path / ".env"
    f.write_text("NEXORA_T1=from_file\nNEXORA_T2=from_file\n", encoding="utf-8")
    monkeypatch.setenv("NEXORA_T2", "from_env")
    monkeypatch.delenv("NEXORA_T1", raising=False)
    assert load_env_file(f) == 1
    import os

    assert os.environ["NEXORA_T1"] == "from_file" and os.environ["NEXORA_T2"] == "from_env", "реальное окружение приоритетнее файла"
    monkeypatch.delenv("NEXORA_T1", raising=False)
    assert load_env_file(tmp_path / "missing.env") == 0


def test_log_formatter_hides_tokens_and_keys():
    fmt = RedactingFormatter("%(message)s", secrets=["my-webhook-secret-value"])
    rec = logging.LogRecord("x", logging.ERROR, __file__, 1, "token %s key %s url %s secret my-webhook-secret-value Bearer abcdefghijklmnop", (
        "123456789:" + "A" * 35, "AIza" + "B" * 35, "https://api.telegram.org/bot123456789:" + "C" * 35 + "/getMe"), None)
    out = fmt.format(rec)
    assert "A" * 35 not in out and "B" * 35 not in out and "C" * 35 not in out
    assert "my-webhook-secret-value" not in out and "abcdefghijklmnop" not in out


# ───────────── проверка ввода ─────────────
def test_validation_names_contacts_details():
    assert v.valid_name("  Ivan   Petrov ") == "Ivan Petrov"
    assert v.valid_name("Іван Петренко") == "Іван Петренко"
    for bad in ("I", "12345", "<b>x</b>", "http://spam.io", "a" * 61, ""):
        assert v.valid_name(bad) is None, bad
    assert v.normalize_contact("Ivan@Example.com") in {"ivan@example.com", "Ivan@Example.com"}
    assert v.normalize_contact("+38 (099) 522-85-60") == "+380995228560"
    assert v.normalize_contact("@my_nickname") == "@my_nickname"
    assert v.normalize_contact("https://t.me/my_nickname") == "@my_nickname"
    for bad in ("abc", "12", "a@b", "javascript:alert(1)", "@a", "+1", "x" * 200):
        assert v.normalize_contact(bad) is None, bad
    assert v.valid_details("ok") == "ok" and v.valid_details("x" * 1001) is None
    assert v.valid_details("http://a.io http://b.io http://c.io") is None
    assert v.valid_ticket_text("hey") is None and v.valid_ticket_text("a real description") == "a real description"
    assert v.valid_message("x" * 2001) is None and v.valid_message("   ") is None
    assert "\x00" not in v.clean_text("a\x00b\x07c", 10)


def test_validation_prices_titles_slugs():
    assert v.valid_price("199") == 199 and v.valid_price("1 200 €") == 1200 and v.valid_price("0") == 0
    for bad in ("-5", "1e3", "abc", "1000001", "12.5", ""):
        assert v.valid_price(bad) is None, bad
    assert v.valid_title("  SEO   setup ") == "SEO setup" and v.valid_title("x") is None
    assert v.slugify("SEO setup", set()) == "seo-setup"
    assert v.slugify("SEO setup", {"seo-setup"}) == "seo-setup-2"
    assert v.slugify("Магазин", set()) == "service"


# ───────────── ограничения частоты ─────────────
def test_sliding_window_and_guards_with_fake_clock():
    now = [0.0]
    clock = lambda: now[0]  # noqa: E731
    w = SlidingWindow(2, 10, clock)
    assert w.hit("a")[0] and w.hit("a")[0]
    ok, retry = w.hit("a")
    assert not ok and 0 < retry <= 10
    assert w.hit("b")[0], "ключи независимы"
    now[0] = 10.5
    assert w.hit("a")[0], "окно сдвинулось"

    now[0] = 0.0
    guard = AIGuard(2, clock)
    assert guard.acquire(1) == (True, "", 0.0)
    assert guard.acquire(1)[1] == "busy"
    guard.release(1)
    assert guard.acquire(1)[0]
    guard.release(1)
    ok, reason, retry = guard.acquire(1)
    assert not ok and reason == "minute" and retry > 0
    guard.release(1)

    flood = FloodGuard(limit=3, window=10, mute_seconds=30, clock=clock)
    assert [flood.check(7) for _ in range(3)] == ["ok"] * 3
    assert flood.check(7) == "warn" and flood.check(7) == "drop"
    now[0] = 31.0
    assert flood.check(7) == "ok", "после паузы снова можно"


# ───────────── форматирование ответов ИИ ─────────────
def test_markdown_to_html_is_safe():
    assert md_to_html("**b** `c`") == "<b>b</b> <code>c</code>"
    out = md_to_html("<script>alert(1)</script> & **x**")
    assert "<script>" not in out and "&lt;script&gt;" in out and "&amp;" in out
    code = md_to_html("```python\nif a < b:\n    print('x')\n```")
    assert "<pre>" in code and "&lt;" in code
    assert escape("<&>") == "&lt;&amp;&gt;"


def test_split_markdown_respects_limit_and_keeps_text():
    text = "\n\n".join(f"Paragraph number {i} " + "word " * 60 for i in range(40))
    parts = split_markdown(text, 1000)
    assert all(len(p) <= 1000 for p in parts) and len(parts) > 3
    assert "".join(re.sub(r"\s+", "", p) for p in parts) == re.sub(r"\s+", "", text)
    assert split_markdown("short", 1000) == ["short"]
    assert split_markdown("x" * 5000, 1000) and all(len(p) <= 1000 for p in split_markdown("x" * 5000, 1000))
    for html, plain in to_telegram_chunks("**bold** " + "text " * 2000):
        assert plain and len(plain) <= TG_LIMIT


# ───────────── база данных ─────────────
def test_repository_end_to_end_in_memory():
    async def main():
        repo = await Repository.open("sqlite:///:memory:")
        try:
            company = load_company(None) if False else None
            user, created = await repo.upsert_user(1, "nick", "Name", "uk")
            assert created and user["language"] == "uk"
            user, created = await repo.upsert_user(1, "newnick", "Name2", "ru")
            assert not created and user["username"] == "newnick" and user["language"] == "uk", "язык не затирается"
            await repo.set_language(1, "sk")
            assert (await repo.get_user(1))["language"] == "sk"
            with pytest.raises(ValueError):
                await repo.set_language(1, "xx")

            lead = await repo.create_lead(1, "landing", "Landing", "N", "n@example.com", "d", "sk")
            assert await repo.set_lead_status(lead, "done") and not await repo.set_lead_status(lead, "bogus")
            assert not await repo.set_lead_status(999, "done")
            await repo.add_lead_message(lead, "admin", "hi")
            assert (await repo.list_lead_messages(lead))[0]["text"] == "hi"
            assert await repo.has_duplicate_lead(1, "landing", "n@example.com", now_iso(-timedelta(minutes=5)))
            assert not await repo.has_duplicate_lead(1, "store", "n@example.com", now_iso(-timedelta(minutes=5)))
            assert await repo.count_user_leads_since(1, now_iso(-timedelta(days=1))) == 1

            t1 = await repo.create_ticket(1, "tech", "first")
            await repo.add_ticket_message(t1, "admin", "answer")
            assert [m["sender"] for m in await repo.list_ticket_messages(t1)] == ["user", "admin"]
            assert await repo.count_user_active_tickets(1) == 1
            await repo.set_ticket_status(t1, "resolved")
            assert await repo.count_user_active_tickets(1) == 0

            conv = await repo.create_conversation(1, "chat")
            await repo.add_ai_message(conv["id"], "user", "q")
            await repo.add_ai_message(conv["id"], "assistant", "a")
            conv2 = await repo.create_conversation(1, "chat")
            assert (await repo.active_conversation(1, "chat"))["id"] == conv2["id"]
            assert await repo.activate_conversation(2, conv["id"]) is None, "чужой диалог открыть нельзя"
            assert (await repo.activate_conversation(1, conv["id"]))["id"] == conv["id"]
            assert await repo.count_ai_requests_since(1, now_iso(-timedelta(days=1))) == 1
            assert len(await repo.list_conversations(1)) == 1, "пустые диалоги в истории не показываются"

            stats = await repo.stats()
            assert stats["users"] == 1 and stats["leads"]["done"] == 1 and stats["tickets"]["resolved"] == 1
            assert stats["ai_total"] == 1
            feed = await repo.recent_activity(5)
            assert {i["kind"] for i in feed} == {"lead", "ticket"}

            # хранение: старые сообщения ИИ удаляются, остальное остаётся
            await repo.db.execute("UPDATE ai_messages SET created_at = ?", (now_iso(-timedelta(days=40)),))
            assert await repo.purge_ai_older_than(30) == 2
            assert await repo.get_lead(lead) is not None

            await repo.delete_user_data(1)
            assert await repo.get_user(1) is None and await repo.count_leads() == 0 and await repo.count_tickets() == 0
            assert not await repo.list_conversations(1)
        finally:
            await repo.close()

    asyncio.run(main())


def test_repository_services_seed_and_edit(tmp_path: Path):
    async def main():
        company = load_company(Path("nexora_bot/content/company.json"))
        db_file = tmp_path / "nexora.db"
        repo = await Repository.open(f"sqlite:///{db_file}")
        assert await repo.seed_services(company.services_seed) == 4
        assert await repo.seed_services(company.services_seed) == 0, "повторный запуск не затирает изменения админа"
        await repo.set_service_price("landing", 222)
        await repo.close()
        repo = await Repository.open(f"sqlite:///{db_file}")  # перезапуск: данные сохраняются
        try:
            assert await repo.seed_services(company.services_seed) == 0
            assert (await repo.get_service("landing"))["price_from"] == 222
            prices = {s["id"]: s["price_from"] for s in await repo.list_services()}
            assert prices == {"landing": 222, "business": 300, "store": 600, "redesign": 100}
            await repo.set_service_active("store", False)
            assert "store" not in {s["id"] for s in await repo.list_services()}
            assert "store" in {s["id"] for s in await repo.list_services(active_only=False)}
            assert await repo.update_service_text("landing", "sk", title="Vstupná stránka", text="Popis")
            assert not await repo.update_service_text("landing", "xx", title="x")
            assert not await repo.update_service_text("nope", "sk", title="x")
        finally:
            await repo.close()

    asyncio.run(main())


def test_company_content_is_complete_and_consistent():
    company = load_company(Path("nexora_bot/content/company.json"))
    assert company.site_url == "https://sajtor.com" and len(company.portfolio) == 5
    assert {s["id"] for s in company.services_seed} == {"landing", "business", "store", "redesign"}
    for service in company.services_seed:
        assert set(service["i18n"]) == {"uk", "ru", "en", "sk"}, service["id"]
    for item in company.portfolio:
        assert item.url.startswith("https://")
        for lang in ("uk", "ru", "en", "sk"):
            assert item.text(lang), (item.name, lang)
    assert company.email and company.phones
