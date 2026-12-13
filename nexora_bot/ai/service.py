"""Сервис ИИ: повторы при временных сбоях, обрезка истории."""

from __future__ import annotations

import asyncio
import logging
import random
from typing import Awaitable, Callable, Optional, Sequence

from .base import AIError, AIProvider, ChatMessage

log = logging.getLogger("nexora.ai")


def trim_history(messages: Sequence[ChatMessage], max_messages: int, max_chars: int) -> list[ChatMessage]:
    """Оставляет последние сообщения в пределах лимитов; диалог всегда начинается с реплики пользователя."""
    tail = list(messages)[-max_messages:]
    total = sum(len(m.content) for m in tail)
    while len(tail) > 1 and total > max_chars:
        total -= len(tail.pop(0).content)
    while tail and tail[0].role != "user":
        tail.pop(0)
    return tail


class AIService:
    def __init__(
        self,
        provider: Optional[AIProvider],
        *,
        max_tokens: int = 2048,
        max_retries: int = 3,
        base_delay: float = 1.0,
        max_delay: float = 10.0,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ):
        self.provider = provider
        self.max_tokens = max_tokens
        self.max_retries = max(1, max_retries)
        self.base_delay = base_delay
        self.max_delay = max_delay
        self._sleep = sleep

    @property
    def configured(self) -> bool:
        return self.provider is not None

    @property
    def provider_name(self) -> str:
        return getattr(self.provider, "name", "none")

    async def complete(self, system: str, messages: Sequence[ChatMessage], *, temperature: float = 0.7) -> str:
        if self.provider is None:
            raise AIError("config", "ИИ-провайдер не настроен")
        last: Optional[AIError] = None
        for attempt in range(1, self.max_retries + 1):
            try:
                return await self.provider.generate(
                    system, messages, max_tokens=self.max_tokens, temperature=temperature
                )
            except AIError as exc:
                last = exc
                log.warning(
                    "AI attempt %s/%s failed: kind=%s retryable=%s (%s)",
                    attempt, self.max_retries, exc.kind, exc.retryable, str(exc)[:160],
                )
                if not exc.retryable or attempt == self.max_retries:
                    raise
                delay = exc.retry_after if exc.retry_after is not None else self.base_delay * (2 ** (attempt - 1))
                delay = min(delay, self.max_delay) + random.uniform(0, 0.25 * self.base_delay)
                await self._sleep(delay)
        raise last or AIError("unavailable", "ИИ недоступен", retryable=True)  # pragma: no cover

    async def close(self) -> None:
        if self.provider is not None:
            await self.provider.close()
