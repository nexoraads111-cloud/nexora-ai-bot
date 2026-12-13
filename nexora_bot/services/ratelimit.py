"""Ограничение частоты: скользящее окно, защита от флуда, контроль одновременных запросов к ИИ."""

from __future__ import annotations

import time
from collections import defaultdict, deque
from typing import Callable, Deque, Hashable


class SlidingWindow:
    """Не более `limit` событий за `window` секунд на ключ."""

    def __init__(self, limit: int, window: float, clock: Callable[[], float] = time.monotonic):
        self.limit = limit
        self.window = window
        self._clock = clock
        self._events: dict[Hashable, Deque[float]] = defaultdict(deque)

    def hit(self, key: Hashable) -> tuple[bool, float]:
        """Регистрирует событие. Возвращает (разрешено, через сколько секунд можно повторить)."""
        now = self._clock()
        queue = self._events[key]
        while queue and now - queue[0] >= self.window:
            queue.popleft()
        if len(queue) >= self.limit:
            return False, max(0.1, self.window - (now - queue[0]))
        queue.append(now)
        return True, 0.0

    def peek(self, key: Hashable) -> int:
        now = self._clock()
        queue = self._events.get(key)
        if not queue:
            return 0
        return sum(1 for t in queue if now - t < self.window)

    def cleanup(self) -> None:
        now = self._clock()
        for key in [k for k, q in self._events.items() if not q or now - q[-1] >= self.window]:
            self._events.pop(key, None)


class FloodGuard:
    """Много событий подряд → временная «тишина» для пользователя."""

    def __init__(
        self, limit: int = 15, window: float = 10.0, mute_seconds: float = 30.0,
        clock: Callable[[], float] = time.monotonic,
    ):
        self._window = SlidingWindow(limit, window, clock)
        self._muted_until: dict[int, float] = {}
        self._warned: dict[int, float] = {}
        self.mute_seconds = mute_seconds
        self._clock = clock

    def check(self, user_id: int) -> str:
        """'ok' — пропустить; 'warn' — заблокировать и предупредить один раз; 'drop' — тихо игнорировать."""
        now = self._clock()
        until = self._muted_until.get(user_id, 0.0)
        if now < until:
            return "drop"
        allowed, _ = self._window.hit(user_id)
        if allowed:
            return "ok"
        self._muted_until[user_id] = now + self.mute_seconds
        last_warn = self._warned.get(user_id)
        if last_warn is None or now - last_warn >= self.mute_seconds:
            self._warned[user_id] = now
            return "warn"
        return "drop"

    def cleanup(self) -> None:
        now = self._clock()
        for store in (self._muted_until, self._warned):
            for key in [k for k, t in store.items() if now - t > 600]:
                store.pop(key, None)
        self._window.cleanup()


class AIGuard:
    """Лимит ИИ-запросов в минуту и «не более одного запроса одновременно» на человека."""

    def __init__(self, per_minute: int, clock: Callable[[], float] = time.monotonic):
        self._window = SlidingWindow(per_minute, 60.0, clock)
        self._inflight: set[int] = set()

    def acquire(self, user_id: int) -> tuple[bool, str, float]:
        """(ok, reason, retry_after). reason: '' | 'busy' | 'minute'."""
        if user_id in self._inflight:
            return False, "busy", 0.0
        allowed, retry = self._window.hit(user_id)
        if not allowed:
            return False, "minute", retry
        self._inflight.add(user_id)
        return True, "", 0.0

    def release(self, user_id: int) -> None:
        self._inflight.discard(user_id)
