"""Общие типы для ИИ-провайдеров."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Protocol, Sequence


@dataclass(frozen=True)
class ChatMessage:
    role: str  # "user" | "assistant"
    content: str


class AIError(Exception):
    """Ошибка обращения к ИИ.

    kind:
      config       — ИИ не настроен / неверная модель или ключ (повторять бессмысленно)
      rate_limit   — исчерпан лимит провайдера (429)
      unavailable  — временный сбой провайдера (5xx, сеть, таймаут)
      blocked      — провайдер отказался отвечать (фильтры безопасности)
      bad_response — непонятный ответ провайдера
    """

    def __init__(self, kind: str, message: str = "", *, retryable: bool = False, retry_after: Optional[float] = None):
        super().__init__(message or kind)
        self.kind = kind
        self.retryable = retryable
        self.retry_after = retry_after


class AIProvider(Protocol):
    name: str

    async def generate(
        self, system: str, messages: Sequence[ChatMessage], *, max_tokens: int, temperature: float
    ) -> str: ...

    async def close(self) -> None: ...


def classify_http_error(status: int, body_snippet: str, retry_after: Optional[float]) -> AIError:
    """Единая раскладка HTTP-статусов провайдера по типам ошибок."""
    snippet = body_snippet[:200].replace("\n", " ")
    if status in (401, 403):
        return AIError("config", f"HTTP {status}: доступ запрещён (проверьте ключ API): {snippet}")
    if status == 404:
        return AIError("config", f"HTTP 404: модель или адрес не найдены: {snippet}")
    if status == 400:
        lowered = body_snippet.lower()
        if "api key" in lowered or "api_key" in lowered:
            return AIError("config", f"HTTP 400: ключ API отклонён: {snippet}")
        return AIError("bad_response", f"HTTP 400: {snippet}")
    if status == 408 or status == 429:
        return AIError("rate_limit", f"HTTP {status}", retryable=True, retry_after=retry_after)
    if status >= 500:
        return AIError("unavailable", f"HTTP {status}", retryable=True, retry_after=retry_after)
    return AIError("bad_response", f"HTTP {status}: {snippet}")


def parse_retry_after(value: Optional[str]) -> Optional[float]:
    if not value:
        return None
    try:
        return max(0.0, float(value))
    except ValueError:
        return None
