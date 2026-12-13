"""ИИ-провайдеры против локального поддельного HTTP-сервера: формат запросов, повторы, раскладка ошибок."""

import asyncio
import json

import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer

from nexora_bot.ai import AIError, AIService, ChatMessage, trim_history
from nexora_bot.ai.providers import GeminiProvider, OpenAICompatProvider


class FakeApi:
    """Сценарий: список ответов (status, body, headers) по очереди; запросы записываются."""

    def __init__(self):
        self.script: list[tuple[int, object, dict]] = []
        self.requests: list[dict] = []

    async def handle(self, request: web.Request) -> web.Response:
        body = await request.json()
        self.requests.append({"path": request.path, "headers": dict(request.headers), "body": body})
        status, payload, headers = self.script.pop(0) if self.script else (200, {}, {})
        if isinstance(payload, (dict, list)):
            return web.json_response(payload, status=status, headers=headers)
        return web.Response(text=str(payload), status=status, headers=headers)


def _gemini_ok(text: str) -> dict:
    return {"candidates": [{"content": {"parts": [{"text": text}]}, "finishReason": "STOP"}]}


def serve(coro_factory):
    async def main():
        api = FakeApi()
        app = web.Application()
        app.router.add_post("/{tail:.*}", api.handle)
        server = TestServer(app)
        await server.start_server()
        try:
            await coro_factory(api, f"http://127.0.0.1:{server.port}")
        finally:
            await server.close()

    asyncio.run(main())


def test_gemini_request_format_and_key_in_header_not_url():
    async def scenario(api: FakeApi, base: str):
        api.script = [(200, _gemini_ok("Hi there"), {})]
        provider = GeminiProvider("SECRET-KEY-123456", "gemini-test-model", base + "/v1beta", 5, 10)
        answer = await provider.generate(
            "System rules", [ChatMessage("user", "Hello"), ChatMessage("assistant", "Hey"), ChatMessage("user", "More")],
            max_tokens=256, temperature=0.5,
        )
        await provider.close()
        assert answer == "Hi there"
        req = api.requests[0]
        assert req["path"] == "/v1beta/models/gemini-test-model:generateContent"
        assert req["headers"]["x-goog-api-key"] == "SECRET-KEY-123456"
        assert "SECRET-KEY" not in req["path"], "ключ не должен попадать в адрес (и в логи)"
        body = req["body"]
        assert body["systemInstruction"]["parts"][0]["text"] == "System rules"
        assert [c["role"] for c in body["contents"]] == ["user", "model", "user"]
        assert body["generationConfig"] == {"maxOutputTokens": 256, "temperature": 0.5}

    serve(scenario)


def test_gemini_error_mapping():
    async def scenario(api: FakeApi, base: str):
        provider = GeminiProvider("k" * 10, "m", base, 5, 10)
        cases = [
            ((429, {"error": "quota"}, {"Retry-After": "7"}), "rate_limit", True),
            ((503, "overloaded", {}), "unavailable", True),
            ((500, "oops", {}), "unavailable", True),
            ((400, '{"error":{"message":"API key not valid. Please pass a valid API key."}}', {}), "config", False),
            ((403, "forbidden", {}), "config", False),
            ((404, "model not found", {}), "config", False),
            ((200, {"promptFeedback": {"blockReason": "SAFETY"}}, {}), "blocked", False),
            ((200, {"candidates": [{"finishReason": "SAFETY"}]}, {}), "blocked", False),
            ((200, {"candidates": [{"content": {"parts": []}, "finishReason": "STOP"}]}, {}), "bad_response", True),
            ((200, "not json at all", {}), "bad_response", True),
        ]
        for response, kind, retryable in cases:
            api.script = [response]
            with pytest.raises(AIError) as info:
                await provider.generate("s", [ChatMessage("user", "q")], max_tokens=10, temperature=0.1)
            assert (info.value.kind, info.value.retryable) == (kind, retryable), (response, info.value)
        api.script = [(429, {}, {"Retry-After": "7"})]
        with pytest.raises(AIError) as info:
            await provider.generate("s", [ChatMessage("user", "q")], max_tokens=10, temperature=0.1)
        assert info.value.retry_after == 7.0
        await provider.close()

    serve(scenario)


def test_gemini_thought_parts_are_not_shown_to_user():
    async def scenario(api: FakeApi, base: str):
        api.script = [(200, {"candidates": [{"content": {"parts": [
            {"text": "internal reasoning", "thought": True}, {"text": "Final answer"}]}}]}, {})]
        provider = GeminiProvider("k" * 10, "m", base, 5, 10)
        assert await provider.generate("s", [ChatMessage("user", "q")], max_tokens=10, temperature=0.1) == "Final answer"
        await provider.close()

    serve(scenario)


def test_openai_compatible_payload_matches_legacy_bot():
    async def scenario(api: FakeApi, base: str):
        api.script = [(200, {"choices": [{"message": {"content": " Answer "}}]}, {})]
        provider = OpenAICompatProvider(base + "/v1/chat/completions", "tok-123456", "legacy-model", 5, 10)
        answer = await provider.generate("prompt", [ChatMessage("user", "hi")], max_tokens=100, temperature=0.3)
        await provider.close()
        assert answer == "Answer"
        req = api.requests[0]
        assert req["headers"]["Authorization"] == "Bearer tok-123456"
        assert req["body"] == {"model": "legacy-model", "messages": [
            {"role": "system", "content": "prompt"}, {"role": "user", "content": "hi"}]}, "ровно как в прежней версии"

    serve(scenario)


def test_openai_compatible_bad_structure_is_bad_response():
    async def scenario(api: FakeApi, base: str):
        api.script = [(200, {"unexpected": True}, {})]
        provider = OpenAICompatProvider(base + "/x", "t" * 10, "m", 5, 10)
        with pytest.raises(AIError) as info:
            await provider.generate("p", [ChatMessage("user", "hi")], max_tokens=1, temperature=0)
        assert info.value.kind == "bad_response"
        await provider.close()

    serve(scenario)


def test_network_failure_and_timeout_are_temporary():
    async def main():
        provider = GeminiProvider("k" * 10, "m", "http://127.0.0.1:9", 1, 1)  # порт закрыт
        with pytest.raises(AIError) as info:
            await provider.generate("s", [ChatMessage("user", "q")], max_tokens=1, temperature=0)
        assert info.value.kind == "unavailable" and info.value.retryable
        await provider.close()

    asyncio.run(main())


def test_service_retries_temporary_errors_with_backoff_and_succeeds():
    async def main():
        sleeps: list[float] = []

        async def fake_sleep(delay: float) -> None:
            sleeps.append(delay)

        attempts = {"n": 0}

        class Flaky:
            name = "flaky"

            async def generate(self, system, messages, *, max_tokens, temperature):
                attempts["n"] += 1
                if attempts["n"] < 3:
                    raise AIError("unavailable", "503", retryable=True)
                return "finally"

            async def close(self):
                pass

        service = AIService(Flaky(), max_retries=3, base_delay=1.0, max_delay=10.0, sleep=fake_sleep)
        assert await service.complete("s", [ChatMessage("user", "q")]) == "finally"
        assert attempts["n"] == 3 and len(sleeps) == 2
        assert 1.0 <= sleeps[0] < 1.5 and 2.0 <= sleeps[1] < 2.5, "экспоненциальная задержка 1 → 2 секунды"

        attempts["n"] = -100
        with pytest.raises(AIError):
            await service.complete("s", [ChatMessage("user", "q")])
        assert attempts["n"] == -97, "после исчерпания попыток ошибка пробрасывается"

    asyncio.run(main())


def test_service_does_not_retry_permanent_errors_and_respects_retry_after():
    async def main():
        sleeps: list[float] = []

        async def fake_sleep(delay: float) -> None:
            sleeps.append(delay)

        calls = {"n": 0}

        class Broken:
            name = "broken"

            def __init__(self, error):
                self.error = error

            async def generate(self, system, messages, *, max_tokens, temperature):
                calls["n"] += 1
                raise self.error

            async def close(self):
                pass

        service = AIService(Broken(AIError("config", "bad key")), max_retries=3, sleep=fake_sleep)
        with pytest.raises(AIError):
            await service.complete("s", [ChatMessage("user", "q")])
        assert calls["n"] == 1 and not sleeps

        calls["n"] = 0
        service = AIService(Broken(AIError("rate_limit", "429", retryable=True, retry_after=4.0)), max_retries=2, base_delay=1, sleep=fake_sleep)
        with pytest.raises(AIError):
            await service.complete("s", [ChatMessage("user", "q")])
        assert calls["n"] == 2 and 4.0 <= sleeps[0] < 4.5

        with pytest.raises(AIError) as info:
            await AIService(None).complete("s", [ChatMessage("user", "q")])
        assert info.value.kind == "config"

    asyncio.run(main())


def test_trim_history():
    msgs = [ChatMessage("user" if i % 2 == 0 else "assistant", f"m{i}" * 10) for i in range(30)]
    trimmed = trim_history(msgs, 10, 100000)
    assert len(trimmed) <= 10 and trimmed[0].role == "user"
    small = trim_history(msgs, 30, 120)
    assert sum(len(m.content) for m in small) <= 240 and small[0].role == "user" and small[-1] == msgs[-1]
