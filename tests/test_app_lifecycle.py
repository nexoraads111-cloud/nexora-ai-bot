"""Запуск приложения целиком (app.run): polling и webhook, меню команд, корректная остановка."""

import asyncio
import socket
import time

import aiohttp
from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.methods import DeleteWebhook, SetMyCommands, SetWebhook

from nexora_bot import app as app_module
from nexora_bot.app import COMMANDS, maintenance_loop, run

from .sim import ADMIN, TOKEN, FakeSession, Harness, make_settings, scenario

START_UPDATE = {"update_id": 1, "message": {
    "message_id": 1, "date": int(time.time()), "chat": {"id": 8100, "type": "private"},
    "from": {"id": 8100, "is_bot": False, "first_name": "Life", "language_code": "sk"},
    "text": "/start", "entities": [{"type": "bot_command", "offset": 0, "length": 6}]}}


def _bot(session: FakeSession) -> Bot:
    return Bot(token=TOKEN, session=session, default=DefaultBotProperties(parse_mode=ParseMode.HTML))


def _reset_routers() -> None:
    from tests.sim import _detach_routers

    _detach_routers()


def test_run_polling_answers_updates_and_stops_cleanly(monkeypatch):
    async def main():
        _reset_routers()
        session = FakeSession()
        bot = _bot(session)
        monkeypatch.setattr(app_module, "create_bot", lambda settings: bot)
        stop = asyncio.Event()
        task = asyncio.create_task(run(make_settings(), stop))
        session.pending_updates.append(START_UPDATE)
        for _ in range(100):
            if any(s.chat_id == 8100 for s in session.sent):
                break
            await asyncio.sleep(0.05)
        stop.set()
        await asyncio.wait_for(task, 10)
        assert any(s.chat_id == 8100 and "Ahoj" in s.text for s in session.sent), "бот ответил по-словацки"
        assert any(isinstance(m, DeleteWebhook) for m in session.methods), "в polling-режиме webhook снимается"
        commands = [m for m in session.methods if isinstance(m, SetMyCommands)]
        assert len(commands) >= 5, "меню команд задано для языков по умолчанию и каждого языка"
        admin_scope = [m for m in commands if m.scope is not None]
        assert admin_scope and any(c.command == "admin" for c in admin_scope[0].commands), "у администратора есть /admin"
        assert not any(c.command == "admin" for m in commands if m.scope is None for c in m.commands)

    asyncio.run(main())


def test_run_webhook_sets_webhook_serves_health_and_checks_secret(monkeypatch):
    async def main():
        _reset_routers()
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        session = FakeSession()
        bot = _bot(session)
        monkeypatch.setattr(app_module, "create_bot", lambda settings: bot)
        # секрет «как у Render»: base64 с запрещёнными для Telegram символами
        settings = make_settings(
            BOT_MODE="webhook", WEBHOOK_BASE_URL="https://bot.example.com/", WEBHOOK_SECRET="Zm9v+YmFy/KyBiYXo9Zm9vYmFyKy9iYXo=",
            PORT=str(port), HOST="127.0.0.1",
        )
        stop = asyncio.Event()
        task = asyncio.create_task(run(settings, stop))
        try:
            async with aiohttp.ClientSession() as http:
                for _ in range(100):
                    try:
                        async with http.get(f"http://127.0.0.1:{port}/") as resp:
                            assert resp.status == 200 and await resp.text() == "Nexora bot online"
                            break
                    except aiohttp.ClientConnectionError:
                        await asyncio.sleep(0.05)
                else:
                    raise AssertionError("HTTP-сервер не поднялся")
                hook = [m for m in session.methods if isinstance(m, SetWebhook)][0]
                assert hook.url == "https://bot.example.com/webhook"
                assert hook.secret_token == settings.webhook_secret_token and hook.secret_token != settings.webhook_secret
                for needed in ("message", "callback_query", "business_message"):
                    assert needed in hook.allowed_updates, needed
                url = f"http://127.0.0.1:{port}/webhook"
                async with http.post(url, json=START_UPDATE) as resp:
                    assert resp.status in (401, 403), "без секрета апдейт не принимается"
                async with http.post(url, json=START_UPDATE, headers={"X-Telegram-Bot-Api-Secret-Token": hook.secret_token}) as resp:
                    assert resp.status == 200
                for _ in range(100):
                    if any(s.chat_id == 8100 for s in session.sent):
                        break
                    await asyncio.sleep(0.05)
                assert any(s.chat_id == 8100 for s in session.sent)
        finally:
            stop.set()
            await asyncio.wait_for(task, 10)

    asyncio.run(main())


def test_command_descriptions_exist_for_all_languages():
    assert set(COMMANDS) == {"en", "uk", "ru", "sk"}
    for items in COMMANDS.values():
        assert [c for c, _ in items] == ["start", "help", "language", "profile", "support"]
        assert all(0 < len(d) <= 256 for _, d in items)


@scenario()
async def test_maintenance_purges_old_ai_history(h: Harness):
    from datetime import timedelta

    from nexora_bot.db import now_iso

    await h.client(8200, "en").say("/start")
    conv = await h.ctx.repo.create_conversation(8200, "chat")
    await h.ctx.repo.add_ai_message(conv["id"], "user", "old question")
    await h.ctx.repo.db.execute("UPDATE ai_messages SET created_at = ?", (now_iso(-timedelta(days=60)),))
    task = asyncio.create_task(maintenance_loop(h.ctx, interval=0.01))
    await asyncio.sleep(0.2)
    task.cancel()
    assert not await h.ctx.repo.recent_ai_messages(conv["id"], 5)


@scenario()
async def test_start_deep_links_open_sections(h: Harness):
    for payload, expected in (("order", "Website order"), ("pricing", "Pricing"), ("portfolio", "Portfolio"),
                              ("support", "Customer Support"), ("ai", "AI Chat"), ("about", "About Nexora")):
        c = h.client(8300 + len(payload), "en")
        out = await c.say(f"/start {payload}")
        assert any(expected in m.text for m in out), (payload, [m.text[:40] for m in out])
    out = await h.client(8399, "en").say("/start <script>")
    assert out, "неизвестный параметр не ломает старт"
