"""Мини-симулятор Telegram для тестов: поддельная сессия aiogram + «клиенты», которые пишут и нажимают кнопки.

Ничего не уходит в сеть: все вызовы Bot API записываются и получают правдоподобные ответы.
"""

from __future__ import annotations

import asyncio
import functools
import inspect
import itertools
import logging
import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional

from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.base import BaseSession
from aiogram.enums import ParseMode
from aiogram.methods import (
    AnswerCallbackQuery, DeleteMessage, EditMessageText, GetBusinessConnection, GetMe, GetUpdates, SendChatAction,
    SendMessage,
)
from aiogram.types import Chat, InlineKeyboardMarkup, Message, ReplyKeyboardMarkup, Update, User

from nexora_bot.ai import AIError, AIService, ChatMessage
from nexora_bot.app import build_dispatcher, create_context
from nexora_bot.config import Settings
from nexora_bot.services.ratelimit import FloodGuard

TOKEN = "123456789:" + "A" * 35
ADMIN = 111


@dataclass
class Sent:
    chat_id: int
    message_id: int
    text: str
    markup: Any = None
    edited: bool = False
    parse_mode: Any = None
    business_connection_id: Optional[str] = None

    def inline_buttons(self) -> list:
        if isinstance(self.markup, InlineKeyboardMarkup):
            return [b for row in self.markup.inline_keyboard for b in row]
        return []

    def reply_buttons(self) -> list[str]:
        if isinstance(self.markup, ReplyKeyboardMarkup):
            return [b.text for row in self.markup.keyboard for b in row]
        return []


class FakeSession(BaseSession):
    """Подменяет сетевой слой aiogram."""

    def __init__(self) -> None:
        super().__init__()
        self.methods: list[Any] = []
        self.sent: list[Sent] = []          # все отправленные и изменённые сообщения по порядку
        self.alerts: list[dict] = []        # ответы на нажатия кнопок
        self.actions: list[tuple[int, str]] = []
        self.deleted: list[tuple[int, int]] = []
        self.fail_send_to: set[int] = set()  # чаты, куда отправка завершается ошибкой «бот заблокирован»
        self.reject_html_with: Optional[str] = None  # если HTML-текст содержит эту подстроку — Telegram «не может разобрать разметку»
        self.business_connection: Optional[dict] = None
        self.pending_updates: list[dict] = []  # «входящие» апдейты для режима polling
        self._ids = itertools.count(1000)

    async def close(self) -> None:  # pragma: no cover
        pass

    async def stream_content(self, *args: Any, **kwargs: Any):  # pragma: no cover
        if False:
            yield b""

    def _message(self, chat_id: int, text: str, message_id: int, markup: Any) -> Message:
        inline = markup if isinstance(markup, InlineKeyboardMarkup) else None
        return Message(
            message_id=message_id, date=datetime.now(), chat=Chat(id=chat_id, type="private" if chat_id > 0 else "group"),
            text=text, reply_markup=inline,
        )

    async def make_request(self, bot: Bot, method: Any, timeout: Optional[int] = None) -> Any:
        self.methods.append(method)
        if isinstance(method, SendMessage):
            if method.chat_id in self.fail_send_to:
                from aiogram.exceptions import TelegramForbiddenError

                raise TelegramForbiddenError(method=method, message="Forbidden: bot was blocked by the user")
            parse_mode = method.parse_mode
            from aiogram.client.default import Default

            is_html = isinstance(parse_mode, Default) or str(parse_mode).upper().endswith("HTML")
            if self.reject_html_with and is_html and self.reject_html_with in method.text:
                from aiogram.exceptions import TelegramBadRequest

                raise TelegramBadRequest(method=method, message="Bad Request: can't parse entities")
            mid = next(self._ids)
            self.sent.append(Sent(
                int(method.chat_id), mid, method.text, method.reply_markup, False, parse_mode,
                getattr(method, "business_connection_id", None),
            ))
            return self._message(int(method.chat_id), method.text, mid, method.reply_markup)
        if isinstance(method, EditMessageText):
            self.sent.append(Sent(int(method.chat_id), method.message_id, method.text, method.reply_markup, True, method.parse_mode))
            return self._message(int(method.chat_id), method.text, method.message_id, method.reply_markup)
        if isinstance(method, AnswerCallbackQuery):
            self.alerts.append({"text": method.text, "show_alert": method.show_alert, "id": method.callback_query_id})
            return True
        if isinstance(method, SendChatAction):
            self.actions.append((int(method.chat_id), str(method.action)))
            return True
        if isinstance(method, DeleteMessage):
            self.deleted.append((int(method.chat_id), method.message_id))
            return True
        if isinstance(method, GetUpdates):
            if self.pending_updates:
                batch, self.pending_updates = self.pending_updates, []
                return [Update.model_validate(raw, context={"bot": bot}) for raw in batch]
            await asyncio.sleep(0.05)
            return []
        if isinstance(method, GetMe):
            return User(id=999, is_bot=True, first_name="Nexora AI", username="nexora_ai_bot")
        if isinstance(method, GetBusinessConnection):
            data = self.business_connection or {}
            from aiogram.types import BusinessConnection

            return BusinessConnection.model_validate({
                "id": method.business_connection_id,
                "user": {"id": data.get("owner_id", 5000), "is_bot": False, "first_name": "Owner"},
                "user_chat_id": data.get("owner_id", 5000),
                "date": int(time.time()),
                "is_enabled": data.get("is_enabled", True),
                "rights": {"can_reply": data.get("can_reply", True)},
            })
        return True


class StubProvider:
    """Поддельный ИИ-провайдер: отвечает «Echo: …» или падает по сценарию."""

    name = "stub"

    def __init__(self) -> None:
        self.calls: list[tuple[str, list[ChatMessage]]] = []
        self.reply = "Echo: {last}"
        self.error: Optional[AIError] = None
        self.delay = 0.0

    async def generate(self, system: str, messages, *, max_tokens: int, temperature: float) -> str:
        self.calls.append((system, list(messages)))
        await asyncio.sleep(0.01)  # имитация сетевой задержки
        if self.delay:
            await asyncio.sleep(self.delay)
        if self.error is not None:
            raise self.error
        return self.reply.format(last=messages[-1].content)

    async def close(self) -> None:
        pass


def make_settings(**overrides: str) -> Settings:
    env = {
        "BOT_TOKEN": TOKEN, "ADMIN_ID": str(ADMIN), "BOT_MODE": "polling", "DATABASE_URL": "sqlite:///:memory:",
        "GEMINI_API_KEY": "test-key-not-real", "LOG_LEVEL": "WARNING",
    }
    env.update(overrides)
    return Settings.from_env(env)


class Client:
    """Пользователь Telegram: пишет сообщения и нажимает кнопки."""

    def __init__(self, harness: "Harness", uid: int, language_code: Optional[str], username: Optional[str], name: str):
        self.h, self.uid = harness, uid
        self.user = {"id": uid, "is_bot": False, "first_name": name, "language_code": language_code}
        if username:
            self.user["username"] = username
        self.chat = {"id": uid, "type": "private", "first_name": name}

    # — вспомогательные —
    def _since(self, mark: int) -> list[Sent]:
        return [s for s in self.h.session.sent[mark:] if s.chat_id == self.uid]

    def messages(self) -> list[Sent]:
        return [s for s in self.h.session.sent if s.chat_id == self.uid]

    @property
    def last(self) -> Sent:
        return self.messages()[-1]

    def latest_state(self) -> dict[int, Sent]:
        """Текущее содержимое сообщений в чате (с учётом правок)."""
        state: dict[int, Sent] = {}
        for s in self.messages():
            old = state.get(s.message_id)
            if old is not None and s.edited and s.markup is None and old.markup is not None and False:
                pass
            state[s.message_id] = s
        return state

    def deleted_ids(self) -> set[int]:
        return {mid for cid, mid in self.h.session.deleted if cid == self.uid}

    def visible_inline(self) -> list[tuple[Sent, Any]]:
        out = []
        deleted = self.deleted_ids()
        for s in self.latest_state().values():
            if s.message_id in deleted:
                continue
            out += [(s, b) for b in s.inline_buttons()]
        return out

    async def _feed(self, **update: Any) -> list[Sent]:
        mark = len(self.h.session.sent)
        self.h.update_id += 1
        await self.h.dp.feed_raw_update(self.h.bot, {"update_id": self.h.update_id, **update})
        return self._since(mark)

    # — действия —
    async def say(self, text: str) -> list[Sent]:
        message: dict[str, Any] = {
            "message_id": next(self.h.user_msg_ids), "date": int(time.time()), "chat": self.chat,
            "from": self.user, "text": text,
        }
        if text.startswith("/"):
            message["entities"] = [{"type": "bot_command", "offset": 0, "length": len(text.split()[0])}]
        return await self._feed(message=message)

    async def say_nontext(self) -> list[Sent]:
        message = {
            "message_id": next(self.h.user_msg_ids), "date": int(time.time()), "chat": self.chat, "from": self.user,
            "sticker": {"file_id": "x", "file_unique_id": "y", "type": "regular", "width": 1, "height": 1,
                        "is_animated": False, "is_video": False},
        }
        return await self._feed(message=message)

    async def press(self, data: str, message: Optional[Sent] = None) -> list[Sent]:
        if message is None:
            holder = [s for s, b in self.visible_inline() if b.callback_data == data]
            message = holder[-1] if holder else self.last
        cq = {
            "id": str(next(self.h.user_msg_ids)), "from": self.user, "chat_instance": "ci", "data": data,
            "message": {"message_id": message.message_id, "date": int(time.time()), "chat": self.chat, "text": message.text or "x"},
        }
        return await self._feed(callback_query=cq)

    def find_button(self, text_part: str):
        for s, b in reversed(self.visible_inline()):
            if text_part in b.text:
                return s, b
        raise AssertionError(f"кнопка «{text_part}» не найдена. Есть: {[b.text for _, b in self.visible_inline()]}")

    async def click(self, text_part: str) -> list[Sent]:
        s, b = self.find_button(text_part)
        assert b.callback_data, f"у кнопки «{b.text}» нет callback_data (это ссылка?)"
        return await self.press(b.callback_data, s)

    def texts(self, sent: list[Sent]) -> str:
        return "\n".join(s.text for s in sent)


def _detach_routers() -> None:
    """Роутеры aiogram — объекты уровня модуля; в тестах создаётся много диспетчеров подряд, поэтому отвязываем."""
    from nexora_bot.bot.handlers import admin, ai_chat, assistant, business, fallback, start, support

    for module in (start, admin, assistant, ai_chat, support, business, fallback):
        module.router._parent_router = None


@dataclass
class Harness:
    settings: Settings
    provider: StubProvider = field(default_factory=StubProvider)
    update_id: int = 0

    async def __aenter__(self) -> "Harness":
        self.session = FakeSession()
        self.bot = Bot(token=TOKEN, session=self.session, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
        self.ctx = await create_context(self.settings)
        if self.settings.ai_configured:
            self.ctx.ai = AIService(self.provider, max_retries=3, base_delay=0.0, max_delay=0.0)
            self.ctx.business_ai = self.ctx.ai
        self.ctx.flood = FloodGuard(limit=1_000_000)  # тесты «кликают» быстрее человека; защита от флуда проверяется отдельно
        _detach_routers()
        try:
            self.dp = build_dispatcher(self.ctx)
        except BaseException:
            await self.ctx.repo.close()  # иначе поток aiosqlite не даст процессу завершиться
            raise
        self.user_msg_ids = itertools.count(1)
        self.clients: dict[int, Client] = {}
        return self

    async def __aexit__(self, *exc: Any) -> None:
        await self.ctx.repo.close()

    def client(self, uid: int, language_code: Optional[str] = "en", username: Optional[str] = None, name: str = "Test") -> Client:
        if uid not in self.clients:
            self.clients[uid] = Client(self, uid, language_code, username or f"user{uid}", name)
        return self.clients[uid]

    async def business_message(self, chat_id: int, text: str, *, connection: str = "bc1", from_id: Optional[int] = None,
                               is_bot: bool = False) -> list[Sent]:
        mark = len(self.session.sent)
        self.update_id += 1
        sender = from_id if from_id is not None else chat_id
        await self.dp.feed_raw_update(self.bot, {
            "update_id": self.update_id,
            "business_message": {
                "message_id": next(self.user_msg_ids), "date": int(time.time()),
                "chat": {"id": chat_id, "type": "private", "first_name": "Customer"},
                "from": {"id": sender, "is_bot": is_bot, "first_name": "Customer"},
                "business_connection_id": connection, "text": text,
            },
        })
        return [s for s in self.session.sent[mark:] if s.business_connection_id]


def run(coro):
    return asyncio.run(coro)


class _ErrorCatcher(logging.Handler):
    def __init__(self) -> None:
        super().__init__(logging.ERROR)
        self.records: list[logging.LogRecord] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.records.append(record)


def scenario(allow_errors: bool = False, **env: str):
    """Превращает async-тест `async def test_x(h: Harness)` в обычный pytest-тест.

    Проверяет, что за время сценария в лог не попало ни одной ошибки (необработанные исключения обработчиков).
    """

    def decorator(fn):
        @functools.wraps(fn)
        def wrapper() -> None:
            catcher = _ErrorCatcher()
            root = logging.getLogger()
            root.addHandler(catcher)

            async def main() -> None:
                async with Harness(make_settings(**env)) as h:
                    await fn(h)

            try:
                asyncio.run(main())
            finally:
                root.removeHandler(catcher)
            if not allow_errors:
                assert not catcher.records, "в логе есть ошибки: " + "; ".join(r.getMessage() for r in catcher.records)

        wrapper.__signature__ = inspect.Signature()  # type: ignore[attr-defined]
        return wrapper

    return decorator
