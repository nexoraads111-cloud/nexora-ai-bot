"""Провайдеры ИИ: Gemini (REST) и любой OpenAI-совместимый API (как в прежней версии бота)."""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, Optional, Sequence

import aiohttp

from ..config import Settings
from .base import AIError, ChatMessage, classify_http_error, parse_retry_after

log = logging.getLogger("nexora.ai")


class _HttpProvider:
    name = "http"

    def __init__(self, connect_timeout: int, read_timeout: int):
        self._timeout = aiohttp.ClientTimeout(total=connect_timeout + read_timeout, connect=connect_timeout)
        self._session: Optional[aiohttp.ClientSession] = None

    async def _http(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(timeout=self._timeout)
        return self._session

    async def close(self) -> None:
        if self._session is not None and not self._session.closed:
            await self._session.close()

    async def _post_json(self, url: str, payload: dict, headers: dict) -> dict:
        session = await self._http()
        try:
            async with session.post(url, json=payload, headers=headers) as resp:
                raw = await resp.text()
                if resp.status != 200:
                    raise classify_http_error(resp.status, raw, parse_retry_after(resp.headers.get("Retry-After")))
        except asyncio.TimeoutError:
            raise AIError("unavailable", "таймаут запроса к ИИ", retryable=True) from None
        except aiohttp.ClientError as exc:
            raise AIError("unavailable", f"сетевая ошибка: {type(exc).__name__}", retryable=True) from None
        try:
            return json.loads(raw)
        except ValueError:
            raise AIError("bad_response", "провайдер вернул не JSON", retryable=True) from None


def _merge_same_role(messages: Sequence[ChatMessage]) -> list[ChatMessage]:
    """Склеивает подряд идущие реплики одной роли (Gemini требует чередования)."""
    merged: list[ChatMessage] = []
    for msg in messages:
        if not msg.content.strip():
            continue
        if merged and merged[-1].role == msg.role:
            merged[-1] = ChatMessage(msg.role, merged[-1].content + "\n\n" + msg.content)
        else:
            merged.append(msg)
    # Первая реплика должна быть от пользователя
    while merged and merged[0].role != "user":
        merged.pop(0)
    return merged


class GeminiProvider(_HttpProvider):
    name = "gemini"

    def __init__(self, api_key: str, model: str, base_url: str, connect_timeout: int, read_timeout: int):
        super().__init__(connect_timeout, read_timeout)
        self._key = api_key
        self._model = model
        self._base = base_url.rstrip("/")

    async def generate(
        self, system: str, messages: Sequence[ChatMessage], *, max_tokens: int, temperature: float
    ) -> str:
        contents = [
            {"role": "user" if m.role == "user" else "model", "parts": [{"text": m.content}]}
            for m in _merge_same_role(messages)
        ]
        if not contents:
            raise AIError("bad_response", "пустой запрос")
        payload: dict[str, Any] = {
            "contents": contents,
            "generationConfig": {"maxOutputTokens": max_tokens, "temperature": temperature},
        }
        if system:
            payload["systemInstruction"] = {"parts": [{"text": system}]}
        url = f"{self._base}/models/{self._model}:generateContent"
        # Ключ передаётся заголовком, а не в адресе — так он не попадёт в логи.
        data = await self._post_json(url, payload, {"x-goog-api-key": self._key, "Content-Type": "application/json"})
        return self._extract(data)

    @staticmethod
    def _extract(data: dict) -> str:
        feedback = data.get("promptFeedback") or {}
        candidates = data.get("candidates") or []
        if not candidates:
            if feedback.get("blockReason"):
                raise AIError("blocked", f"запрос заблокирован: {feedback['blockReason']}")
            raise AIError("bad_response", "ответ без вариантов", retryable=True)
        cand = candidates[0]
        parts = ((cand.get("content") or {}).get("parts")) or []
        text = "".join(p.get("text", "") for p in parts if isinstance(p, dict) and not p.get("thought")).strip()
        finish = cand.get("finishReason", "")
        if not text:
            if finish in {"SAFETY", "PROHIBITED_CONTENT", "BLOCKLIST", "SPII", "RECITATION", "IMAGE_SAFETY"}:
                raise AIError("blocked", f"ответ заблокирован: {finish}")
            raise AIError("bad_response", f"пустой ответ (finishReason={finish or '?'})", retryable=True)
        return text


class OpenAICompatProvider(_HttpProvider):
    """Формат Chat Completions: POST {url} с Bearer-ключом (как в исходной версии main.py)."""

    name = "openai"

    def __init__(self, url: str, api_key: str, model: str, connect_timeout: int, read_timeout: int):
        super().__init__(connect_timeout, read_timeout)
        self._url = url
        self._key = api_key
        self._model = model

    async def generate(
        self, system: str, messages: Sequence[ChatMessage], *, max_tokens: int, temperature: float
    ) -> str:
        msgs: list[dict[str, str]] = []
        if system:
            msgs.append({"role": "system", "content": system})
        msgs += [{"role": m.role, "content": m.content} for m in messages if m.content.strip()]
        # Как в прежней версии бота: только model + messages. Параметры max_tokens/temperature не шлём —
        # часть OpenAI-совместимых моделей их отклоняет, а прежняя схема заведомо работала.
        payload = {"model": self._model, "messages": msgs}
        data = await self._post_json(self._url, payload, {"Authorization": "Bearer " + self._key})
        try:
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError):
            raise AIError("bad_response", "неожиданная структура ответа", retryable=True) from None
        if isinstance(content, list):  # некоторые API возвращают части
            content = "".join(p.get("text", "") for p in content if isinstance(p, dict))
        content = (content or "").strip()
        if not content:
            raise AIError("bad_response", "пустой ответ", retryable=True)
        return content


def build_provider(settings: Settings, *, force: Optional[str] = None):
    """Создаёт провайдера по настройкам. Заменить провайдера = поменять AI_PROVIDER."""
    kind = force or settings.ai_provider
    if kind == "gemini":
        return GeminiProvider(
            settings.gemini_api_key, settings.gemini_model, settings.gemini_api_base,
            settings.ai_connect_timeout, settings.ai_read_timeout,
        )
    if kind == "openai":
        return OpenAICompatProvider(
            settings.ai_api_url, settings.ai_api_key, settings.ai_model,
            settings.ai_connect_timeout, settings.ai_read_timeout,
        )
    return None
