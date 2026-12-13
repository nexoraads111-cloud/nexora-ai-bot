"""Режим Telegram Business (совместимость со старой версией) и webhook-сервер."""

import asyncio
import json

from aiohttp.test_utils import TestClient, TestServer

from nexora_bot.ai import AIError
from nexora_bot.app import HEALTH_TEXT, create_web_app

from .sim import ADMIN, TOKEN, Harness, scenario

BUSINESS = dict(ALLOWED_CHAT_IDS="7001, 7002", AI_RATE_PER_MINUTE="100")


@scenario(**BUSINESS)
async def test_business_replies_in_allowed_chat_with_history(h: Harness):
    h.session.business_connection = {"owner_id": 5000}
    out = await h.business_message(7001, "Hello, how much is a website?")
    assert len(out) == 1 and out[0].chat_id == 7001 and out[0].business_connection_id == "bc1"
    assert out[0].text.startswith("Echo:") and out[0].parse_mode is None, "business-ответ — обычный текст, как раньше"
    system = h.provider.calls[0][0]
    assert "disclosed AI assistant" in system and "landing from EUR 150" in system and "store from EUR 600" in system
    await h.business_message(7001, "and a store?")
    assert [m.content for m in h.provider.calls[-1][1]] == ["Hello, how much is a website?", out[0].text, "and a store?"]


@scenario(**BUSINESS)
async def test_business_ignores_everything_it_should(h: Harness):
    # чат не из ALLOWED_CHAT_IDS
    assert await h.business_message(9999, "hi") == []
    # собственные сообщения владельца
    h.session.business_connection = {"owner_id": 7001}
    assert await h.business_message(7001, "I am the owner", from_id=7001) == []
    # связь выключена / нет права отвечать
    h.session.business_connection = {"owner_id": 5000, "is_enabled": False}
    assert await h.business_message(7001, "hi") == []
    h.session.business_connection = {"owner_id": 5000, "can_reply": False}
    assert await h.business_message(7001, "hi") == []
    # сообщения ботов
    h.session.business_connection = {"owner_id": 5000}
    assert await h.business_message(7001, "I am a bot", is_bot=True) == []
    assert not h.provider.calls


@scenario(**BUSINESS)
async def test_business_ai_failure_does_not_reply_and_warns_owner(h: Harness):
    h.provider.error = AIError("unavailable", "503", retryable=True)
    assert await h.business_message(7002, "hello") == []
    assert [m for m in h.session.sent if m.chat_id == ADMIN], "владелец получил предупреждение о сбое ИИ"
    h.provider.error = None
    assert len(await h.business_message(7002, "hello again")) == 1, "после восстановления бот снова отвечает"


@scenario(ALLOWED_CHAT_IDS="")
async def test_business_disabled_when_no_chats_allowed(h: Harness):
    assert await h.business_message(7001, "hi") == []


@scenario(**BUSINESS)
async def test_business_input_is_cut_to_4000_chars_like_before(h: Harness):
    await h.business_message(7001, "z" * 6000)
    assert len(h.provider.calls[-1][1][-1].content) == 4000


def _webhook(h: Harness):
    return create_web_app(h.settings, h.dp, h.bot)


@scenario(BOT_MODE="webhook", WEBHOOK_BASE_URL="https://bot.example.com", WEBHOOK_SECRET="s3cret_value_0123456789")
async def test_webhook_server_health_and_secret_check(h: Harness):
    async with TestClient(TestServer(_webhook(h))) as client:
        resp = await client.get("/")
        assert resp.status == 200 and await resp.text() == HEALTH_TEXT == "Nexora bot online"
        update = {"update_id": 1, "message": {
            "message_id": 1, "date": 1700000000, "chat": {"id": 8001, "type": "private"},
            "from": {"id": 8001, "is_bot": False, "first_name": "Web", "language_code": "en"},
            "text": "/start", "entities": [{"type": "bot_command", "offset": 0, "length": 6}]}}
        # без секрета и с неверным секретом — отказ, бот ничего не делает
        for headers in ({}, {"X-Telegram-Bot-Api-Secret-Token": "wrong"}):
            resp = await client.post(h.settings.webhook_path, json=update, headers=headers)
            assert resp.status in (401, 403)
        await asyncio.sleep(0.2)
        assert not [m for m in h.session.sent if m.chat_id == 8001]
        # с правильным секретом — обработка
        resp = await client.post(
            h.settings.webhook_path, json=update, headers={"X-Telegram-Bot-Api-Secret-Token": "s3cret_value_0123456789"})
        assert resp.status == 200
        for _ in range(50):
            if [m for m in h.session.sent if m.chat_id == 8001]:
                break
            await asyncio.sleep(0.05)
        assert [m for m in h.session.sent if m.chat_id == 8001], "апдейт с верным секретом обработан"


@scenario(BOT_MODE="webhook", WEBHOOK_BASE_URL="https://bot.example.com", WEBHOOK_SECRET="s3cret_value_0123456789")
async def test_webhook_rejects_garbage_body(h: Harness):
    async with TestClient(TestServer(_webhook(h))) as client:
        resp = await client.post(
            h.settings.webhook_path, data="not json", headers={"X-Telegram-Bot-Api-Secret-Token": "s3cret_value_0123456789"})
        assert resp.status == 400
        resp = await client.get("/nope")
        assert resp.status == 404
