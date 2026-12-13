"""Сборка приложения: контекст, диспетчер, webhook/polling, меню команд, фоновая очистка, корректная остановка."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import signal
from typing import Optional

from aiohttp import web
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramAPIError, TelegramUnauthorizedError
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import BotCommand, BotCommandScopeChat
from aiogram.webhook.aiohttp_server import SimpleRequestHandler

from .ai import AIService, build_provider
from .bot.context import AppContext, TTLHistory
from .bot.handlers import admin, ai_chat, assistant, business, fallback, start, support
from .bot.middlewares import FloodMiddleware, UserMiddleware
from .config import Settings
from .content import load_company
from .db import Repository
from .services.ratelimit import AIGuard, FloodGuard

log = logging.getLogger("nexora.app")

HEALTH_TEXT = "Nexora bot online"  # тот же ответ, что был у прежней версии (проверка здоровья Render)

COMMANDS = {
    "en": [("start", "Main menu"), ("help", "Help"), ("language", "Change language"), ("profile", "My profile"),
           ("support", "Customer support")],
    "uk": [("start", "Головне меню"), ("help", "Допомога"), ("language", "Змінити мову"), ("profile", "Мій профіль"),
           ("support", "Підтримка")],
    "ru": [("start", "Главное меню"), ("help", "Помощь"), ("language", "Сменить язык"), ("profile", "Мой профиль"),
           ("support", "Поддержка")],
    "sk": [("start", "Hlavné menu"), ("help", "Pomoc"), ("language", "Zmeniť jazyk"), ("profile", "Môj profil"),
           ("support", "Zákaznícka podpora")],
}
ADMIN_COMMAND = {"en": "Admin panel", "uk": "Адмін-панель", "ru": "Админ-панель", "sk": "Administrácia"}


# ───────────── сборка ─────────────
async def create_context(settings: Settings) -> AppContext:
    company = load_company(settings.company_file)
    repo = await Repository.open(settings.database_url)
    added = await repo.seed_services(company.services_seed)
    if added:
        log.info("Услуги и цены загружены из %s (%s шт.). Дальше их можно менять в админ-панели.", settings.company_file, added)

    def service(provider) -> AIService:
        return AIService(provider, max_tokens=settings.ai_max_output_tokens, max_retries=settings.ai_max_retries)

    ai = service(build_provider(settings))
    # Режим Telegram Business по-прежнему может работать через прежние AI_API_URL/AI_API_KEY/AI_MODEL
    business_ai = service(build_provider(settings, force="openai")) if settings.legacy_ai_configured else ai
    return AppContext(
        settings=settings, repo=repo, ai=ai, business_ai=business_ai, company=company,
        ai_guard=AIGuard(settings.ai_rate_per_minute), flood=FloodGuard(), business_history=TTLHistory(),
    )


def build_dispatcher(ctx: AppContext) -> Dispatcher:
    dp = Dispatcher(storage=MemoryStorage(), ctx=ctx)
    for observer in (dp.message, dp.callback_query):
        observer.outer_middleware(FloodMiddleware(ctx))
        observer.outer_middleware(UserMiddleware(ctx))
    # Порядок важен: сначала меню/команды (работают в любом состоянии), затем разделы, в конце запасной обработчик
    for router in (
        start.router, admin.router, assistant.router, ai_chat.router, support.router, business.router,
        fallback.router,
    ):
        dp.include_router(router)
    dp.errors.register(fallback.on_error)
    return dp


def create_bot(settings: Settings) -> Bot:
    return Bot(token=settings.bot_token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))


class SafeRequestHandler(SimpleRequestHandler):
    """Как SimpleRequestHandler, но тело, которое не является корректным апдейтом, даёт 400, а не ошибку сервера."""

    async def handle(self, request: web.Request) -> web.Response:
        try:
            return await super().handle(request)
        except ValueError:  # JSONDecodeError и pydantic.ValidationError — наследники ValueError
            log.warning("Webhook: получено тело, не похожее на апдейт Telegram — отклонено (400)")
            return web.Response(status=400, text="bad request")


def create_web_app(settings: Settings, dp: Dispatcher, bot: Bot) -> web.Application:
    app = web.Application()

    async def health(_: web.Request) -> web.Response:
        return web.Response(text=HEALTH_TEXT)

    app.router.add_get("/", health)
    SafeRequestHandler(dispatcher=dp, bot=bot, secret_token=settings.webhook_secret_token).register(
        app, path=settings.webhook_path
    )
    return app


async def setup_commands(bot: Bot, settings: Settings) -> None:
    """Меню команд (кнопка «/» в Telegram) на каждом языке; у администратора добавляется /admin."""
    try:
        await bot.set_my_commands([BotCommand(command=c, description=d) for c, d in COMMANDS["en"]])
        for code, items in COMMANDS.items():
            await bot.set_my_commands(
                [BotCommand(command=c, description=d) for c, d in items], language_code=code
            )
        for admin_id in settings.admin_ids:
            items = COMMANDS["ru"] + [("admin", ADMIN_COMMAND["ru"])]
            await bot.set_my_commands(
                [BotCommand(command=c, description=d) for c, d in items], scope=BotCommandScopeChat(chat_id=admin_id)
            )
    except TelegramAPIError as exc:
        # Не критично: чат администратора может ещё не существовать (он не нажимал /start)
        log.warning("Не удалось обновить меню команд: %s", exc)


async def maintenance_loop(ctx: AppContext, interval: float = 3600.0) -> None:
    """Раз в час: чистим старую историю ИИ (срок хранения) и временные счётчики в памяти."""
    while True:
        await asyncio.sleep(interval)
        try:
            removed = await ctx.repo.purge_ai_older_than(ctx.settings.history_retention_days)
            if removed:
                log.info("Удалено старых сообщений ИИ-диалогов: %s", removed)
            ctx.flood.cleanup()
            ctx.business_history.cleanup()
        except Exception:  # фоновая задача не должна падать
            log.exception("Ошибка фоновой очистки")


# ───────────── запуск ─────────────
async def _wait_for_stop() -> None:
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        with contextlib.suppress(NotImplementedError):  # Windows
            loop.add_signal_handler(sig, stop.set)
    await stop.wait()


async def run(settings: Settings, stop_event: Optional[asyncio.Event] = None) -> None:
    ctx = await create_context(settings)
    bot = create_bot(settings)
    dp = build_dispatcher(ctx)
    maintenance = asyncio.create_task(maintenance_loop(ctx))
    runner: Optional[web.AppRunner] = None
    try:
        try:
            me = await bot.get_me()
        except TelegramUnauthorizedError:
            log.error("Telegram отклонил BOT_TOKEN. Проверьте токен в @BotFather.")
            raise SystemExit(1) from None
        log.info("Бот @%s запущен. %s", me.username, settings.summary())
        if not settings.admin_ids:
            log.warning("ADMIN_ID не задан: админ-панель и уведомления о заявках недоступны.")
        if not ctx.ai.configured:
            log.warning("ИИ не настроен (GEMINI_API_KEY): разделы AI Chat и вопросы ассистенту будут отвечать, что модуль не настроен.")
        await setup_commands(bot, settings)
        used_updates = dp.resolve_used_update_types()

        if settings.mode == "webhook":
            if settings.auto_set_webhook:
                url = settings.webhook_base_url.rstrip("/") + settings.webhook_path
                await bot.set_webhook(url, secret_token=settings.webhook_secret_token, allowed_updates=used_updates)
                log.info("Webhook установлен: %s", url)
            runner = web.AppRunner(create_web_app(settings, dp, bot))
            await runner.setup()
            await web.TCPSite(runner, settings.host, settings.port).start()
            log.info("HTTP-сервер слушает %s:%s", settings.host, settings.port)
            await (stop_event.wait() if stop_event else _wait_for_stop())
        else:
            await bot.delete_webhook(drop_pending_updates=False)
            polling = asyncio.create_task(dp.start_polling(bot, allowed_updates=used_updates, handle_signals=False))
            stopper = asyncio.create_task(stop_event.wait() if stop_event else _wait_for_stop())
            await asyncio.wait({polling, stopper}, return_when=asyncio.FIRST_COMPLETED)
            if not polling.done():
                await dp.stop_polling()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await polling
            stopper.cancel()
    finally:
        log.info("Остановка…")
        maintenance.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await maintenance
        if runner is not None:
            await runner.cleanup()
        await ctx.ai.close()
        if ctx.business_ai is not ctx.ai:
            await ctx.business_ai.close()
        await ctx.repo.close()
        await bot.session.close()
