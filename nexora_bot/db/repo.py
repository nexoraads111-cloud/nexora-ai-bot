"""Репозиторий: все операции с данными. SQL общий для SQLite и PostgreSQL."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Any, Iterable, Optional

from ..content import LANGS
from .backends import Backend, make_backend
from .schema import migrations

LEAD_STATUSES = ("new", "in_progress", "done", "cancelled")
TICKET_STATUSES = ("open", "in_progress", "resolved")


def now_iso(delta: Optional[timedelta] = None) -> str:
    moment = datetime.now(timezone.utc)
    if delta:
        moment += delta
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


class Repository:
    def __init__(self, backend: Backend):
        self.db = backend

    # ─────────────── жизненный цикл ───────────────
    @classmethod
    async def open(cls, database_url: str) -> "Repository":
        repo = cls(make_backend(database_url))
        await repo.db.connect()
        await repo.migrate()
        return repo

    async def close(self) -> None:
        await self.db.close()

    async def migrate(self) -> None:
        await self.db.execute("CREATE TABLE IF NOT EXISTS schema_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        row = await self.db.fetchone("SELECT value FROM schema_meta WHERE key = ?", ("version",))
        current = int(row["value"]) if row else 0
        steps = migrations(self.db.dialect)
        for index in range(current, len(steps)):
            for statement in steps[index]:
                await self.db.execute(statement)
            await self.db.execute(
                "INSERT INTO schema_meta(key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                ("version", str(index + 1)),
            )

    # ─────────────── пользователи ───────────────
    async def get_user(self, user_id: int) -> Optional[dict[str, Any]]:
        return await self.db.fetchone("SELECT * FROM users WHERE id = ?", (user_id,))

    async def upsert_user(
        self, user_id: int, username: Optional[str], first_name: Optional[str], language: str
    ) -> tuple[dict[str, Any], bool]:
        """Создаёт пользователя (с автоопределённым языком) или обновляет имя/время визита."""
        existing = await self.get_user(user_id)
        now = now_iso()
        username = (username or "")[:64] or None
        first_name = (first_name or "")[:64] or None
        if existing is None:
            await self.db.execute(
                "INSERT INTO users(id, username, first_name, language, is_banned, created_at, last_seen_at) "
                "VALUES (?, ?, ?, ?, 0, ?, ?)",
                (user_id, username, first_name, language, now, now),
            )
            return await self.get_user(user_id), True  # type: ignore[return-value]
        await self.db.execute(
            "UPDATE users SET username = ?, first_name = ?, last_seen_at = ? WHERE id = ?",
            (username, first_name, now, user_id),
        )
        existing.update(username=username, first_name=first_name, last_seen_at=now)
        return existing, False

    async def set_language(self, user_id: int, language: str) -> None:
        if language not in LANGS:
            raise ValueError("unknown language")
        await self.db.execute("UPDATE users SET language = ? WHERE id = ?", (language, user_id))

    async def set_banned(self, user_id: int, banned: bool) -> None:
        await self.db.execute("UPDATE users SET is_banned = ? WHERE id = ?", (1 if banned else 0, user_id))

    async def list_users(self, limit: int, offset: int = 0) -> list[dict[str, Any]]:
        return await self.db.fetchall(
            "SELECT * FROM users ORDER BY created_at DESC, id DESC LIMIT ? OFFSET ?", (limit, offset)
        )

    async def count_users(self) -> int:
        return await self._count("SELECT COUNT(*) AS n FROM users")

    async def _count(self, sql: str, params: Iterable[Any] = ()) -> int:
        row = await self.db.fetchone(sql, tuple(params))
        return int(row["n"]) if row else 0

    # ─────────────── услуги и цены ───────────────
    async def seed_services(self, items: Iterable[dict[str, Any]]) -> int:
        """Заполняет таблицу услуг из company.json, только если она пуста (дальше источник правды — база)."""
        if await self._count("SELECT COUNT(*) AS n FROM services") > 0:
            return 0
        added = 0
        for item in items:
            await self.db.execute(
                "INSERT INTO services(id, sort_order, price_from, currency, is_active, legacy_label, i18n, updated_at) "
                "VALUES (?, ?, ?, ?, 1, ?, ?, ?)",
                (
                    item["id"], int(item.get("sort", 100)), int(item["price_from"]), item.get("currency", "EUR"),
                    item.get("legacy_label", ""), json.dumps(item["i18n"], ensure_ascii=False), now_iso(),
                ),
            )
            added += 1
        return added

    @staticmethod
    def _service(row: dict[str, Any]) -> dict[str, Any]:
        row = dict(row)
        row["i18n"] = json.loads(row["i18n"])
        row["is_active"] = bool(row["is_active"])
        return row

    async def list_services(self, active_only: bool = True) -> list[dict[str, Any]]:
        sql = "SELECT * FROM services"
        if active_only:
            sql += " WHERE is_active = 1"
        sql += " ORDER BY sort_order, id"
        return [self._service(r) for r in await self.db.fetchall(sql)]

    async def get_service(self, service_id: str) -> Optional[dict[str, Any]]:
        row = await self.db.fetchone("SELECT * FROM services WHERE id = ?", (service_id,))
        return self._service(row) if row else None

    async def set_service_price(self, service_id: str, price: int) -> None:
        await self.db.execute(
            "UPDATE services SET price_from = ?, updated_at = ? WHERE id = ?", (price, now_iso(), service_id)
        )

    async def set_service_active(self, service_id: str, active: bool) -> None:
        await self.db.execute(
            "UPDATE services SET is_active = ?, updated_at = ? WHERE id = ?",
            (1 if active else 0, now_iso(), service_id),
        )

    async def update_service_text(
        self, service_id: str, lang: str, *, title: Optional[str] = None, text: Optional[str] = None
    ) -> bool:
        service = await self.get_service(service_id)
        if not service or lang not in LANGS:
            return False
        block = service["i18n"].setdefault(lang, {"title": "", "text": "", "items": []})
        if title is not None:
            block["title"] = title
        if text is not None:
            block["text"] = text
        await self.db.execute(
            "UPDATE services SET i18n = ?, updated_at = ? WHERE id = ?",
            (json.dumps(service["i18n"], ensure_ascii=False), now_iso(), service_id),
        )
        return True

    async def create_service(self, service_id: str, price: int, title: str, text: str) -> None:
        i18n = {lang: {"title": title, "text": text, "items": []} for lang in LANGS}
        sort = await self._count("SELECT COALESCE(MAX(sort_order), 0) + 10 AS n FROM services")
        await self.db.execute(
            "INSERT INTO services(id, sort_order, price_from, currency, is_active, legacy_label, i18n, updated_at) "
            "VALUES (?, ?, ?, 'EUR', 1, ?, ?, ?)",
            (service_id, sort, price, title.lower()[:40], json.dumps(i18n, ensure_ascii=False), now_iso()),
        )

    # ─────────────── заявки (лиды) ───────────────
    async def create_lead(
        self, user_id: int, service_id: Optional[str], service_title: str, name: str, contact: str,
        details: str, language: str,
    ) -> int:
        now = now_iso()
        return await self.db.insert(
            "INSERT INTO leads(user_id, service_id, service_title, name, contact, details, language, status, "
            "created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, 'new', ?, ?)",
            (user_id, service_id, service_title, name, contact, details, language, now, now),
        )

    async def get_lead(self, lead_id: int) -> Optional[dict[str, Any]]:
        return await self.db.fetchone("SELECT * FROM leads WHERE id = ?", (lead_id,))

    async def list_leads(self, status: Optional[str], limit: int, offset: int = 0) -> list[dict[str, Any]]:
        if status:
            return await self.db.fetchall(
                "SELECT * FROM leads WHERE status = ? ORDER BY id DESC LIMIT ? OFFSET ?", (status, limit, offset)
            )
        return await self.db.fetchall("SELECT * FROM leads ORDER BY id DESC LIMIT ? OFFSET ?", (limit, offset))

    async def count_leads(self, status: Optional[str] = None) -> int:
        if status:
            return await self._count("SELECT COUNT(*) AS n FROM leads WHERE status = ?", (status,))
        return await self._count("SELECT COUNT(*) AS n FROM leads")

    async def set_lead_status(self, lead_id: int, status: str) -> bool:
        if status not in LEAD_STATUSES:
            return False
        changed = await self.db.execute(
            "UPDATE leads SET status = ?, updated_at = ? WHERE id = ?", (status, now_iso(), lead_id)
        )
        return changed > 0

    async def add_lead_message(self, lead_id: int, sender: str, text: str) -> int:
        await self.db.execute("UPDATE leads SET updated_at = ? WHERE id = ?", (now_iso(), lead_id))
        return await self.db.insert(
            "INSERT INTO lead_messages(lead_id, sender, text, created_at) VALUES (?, ?, ?, ?)",
            (lead_id, sender, text, now_iso()),
        )

    async def list_lead_messages(self, lead_id: int, limit: int = 10) -> list[dict[str, Any]]:
        rows = await self.db.fetchall(
            "SELECT * FROM lead_messages WHERE lead_id = ? ORDER BY id DESC LIMIT ?", (lead_id, limit)
        )
        return list(reversed(rows))

    async def count_user_leads_since(self, user_id: int, since_iso: str) -> int:
        return await self._count(
            "SELECT COUNT(*) AS n FROM leads WHERE user_id = ? AND created_at >= ?", (user_id, since_iso)
        )

    async def count_user_leads(self, user_id: int) -> int:
        return await self._count("SELECT COUNT(*) AS n FROM leads WHERE user_id = ?", (user_id,))

    async def has_duplicate_lead(self, user_id: int, service_id: Optional[str], contact: str, since_iso: str) -> bool:
        n = await self._count(
            "SELECT COUNT(*) AS n FROM leads WHERE user_id = ? AND contact = ? AND created_at >= ? "
            "AND COALESCE(service_id, '') = ?",
            (user_id, contact, since_iso, service_id or ""),
        )
        return n > 0

    async def list_user_leads(self, user_id: int, limit: int = 10) -> list[dict[str, Any]]:
        return await self.db.fetchall(
            "SELECT * FROM leads WHERE user_id = ? ORDER BY id DESC LIMIT ?", (user_id, limit)
        )

    # ─────────────── обращения в поддержку ───────────────
    async def create_ticket(self, user_id: int, category: str, text: str) -> int:
        now = now_iso()
        ticket_id = await self.db.insert(
            "INSERT INTO tickets(user_id, category, status, created_at, updated_at) VALUES (?, ?, 'open', ?, ?)",
            (user_id, category, now, now),
        )
        await self.db.insert(
            "INSERT INTO ticket_messages(ticket_id, sender, text, created_at) VALUES (?, 'user', ?, ?)",
            (ticket_id, text, now),
        )
        return ticket_id

    async def get_ticket(self, ticket_id: int) -> Optional[dict[str, Any]]:
        return await self.db.fetchone("SELECT * FROM tickets WHERE id = ?", (ticket_id,))

    async def list_tickets(self, status: Optional[str], limit: int, offset: int = 0) -> list[dict[str, Any]]:
        if status:
            return await self.db.fetchall(
                "SELECT * FROM tickets WHERE status = ? ORDER BY id DESC LIMIT ? OFFSET ?", (status, limit, offset)
            )
        return await self.db.fetchall("SELECT * FROM tickets ORDER BY id DESC LIMIT ? OFFSET ?", (limit, offset))

    async def count_tickets(self, status: Optional[str] = None) -> int:
        if status:
            return await self._count("SELECT COUNT(*) AS n FROM tickets WHERE status = ?", (status,))
        return await self._count("SELECT COUNT(*) AS n FROM tickets")

    async def list_user_tickets(self, user_id: int, limit: int = 10, offset: int = 0) -> list[dict[str, Any]]:
        return await self.db.fetchall(
            "SELECT * FROM tickets WHERE user_id = ? ORDER BY id DESC LIMIT ? OFFSET ?", (user_id, limit, offset)
        )

    async def count_user_tickets(self, user_id: int) -> int:
        return await self._count("SELECT COUNT(*) AS n FROM tickets WHERE user_id = ?", (user_id,))

    async def count_user_active_tickets(self, user_id: int) -> int:
        return await self._count(
            "SELECT COUNT(*) AS n FROM tickets WHERE user_id = ? AND status <> 'resolved'", (user_id,)
        )

    async def set_ticket_status(self, ticket_id: int, status: str) -> bool:
        if status not in TICKET_STATUSES:
            return False
        changed = await self.db.execute(
            "UPDATE tickets SET status = ?, updated_at = ? WHERE id = ?", (status, now_iso(), ticket_id)
        )
        return changed > 0

    async def add_ticket_message(self, ticket_id: int, sender: str, text: str) -> int:
        await self.db.execute("UPDATE tickets SET updated_at = ? WHERE id = ?", (now_iso(), ticket_id))
        return await self.db.insert(
            "INSERT INTO ticket_messages(ticket_id, sender, text, created_at) VALUES (?, ?, ?, ?)",
            (ticket_id, sender, text, now_iso()),
        )

    async def list_ticket_messages(self, ticket_id: int, limit: int = 10) -> list[dict[str, Any]]:
        rows = await self.db.fetchall(
            "SELECT * FROM ticket_messages WHERE ticket_id = ? ORDER BY id DESC LIMIT ?", (ticket_id, limit)
        )
        return list(reversed(rows))

    # ─────────────── диалоги с ИИ ───────────────
    async def active_conversation(self, user_id: int, kind: str) -> Optional[dict[str, Any]]:
        return await self.db.fetchone(
            "SELECT * FROM ai_conversations WHERE user_id = ? AND kind = ? AND is_active = 1 ORDER BY id DESC LIMIT 1",
            (user_id, kind),
        )

    async def create_conversation(self, user_id: int, kind: str, mode: str = "general") -> dict[str, Any]:
        await self.db.execute(
            "UPDATE ai_conversations SET is_active = 0 WHERE user_id = ? AND kind = ?", (user_id, kind)
        )
        now = now_iso()
        conv_id = await self.db.insert(
            "INSERT INTO ai_conversations(user_id, kind, mode, is_active, created_at, updated_at) "
            "VALUES (?, ?, ?, 1, ?, ?)",
            (user_id, kind, mode, now, now),
        )
        return await self.get_conversation(conv_id)  # type: ignore[return-value]

    async def get_or_create_conversation(self, user_id: int, kind: str, mode: str = "general") -> dict[str, Any]:
        return await self.active_conversation(user_id, kind) or await self.create_conversation(user_id, kind, mode)

    async def get_conversation(self, conv_id: int) -> Optional[dict[str, Any]]:
        return await self.db.fetchone("SELECT * FROM ai_conversations WHERE id = ?", (conv_id,))

    async def set_conversation_mode(self, conv_id: int, mode: str) -> None:
        await self.db.execute("UPDATE ai_conversations SET mode = ? WHERE id = ?", (mode, conv_id))

    async def activate_conversation(self, user_id: int, conv_id: int) -> Optional[dict[str, Any]]:
        conv = await self.get_conversation(conv_id)
        if not conv or conv["user_id"] != user_id:
            return None
        await self.db.execute(
            "UPDATE ai_conversations SET is_active = 0 WHERE user_id = ? AND kind = ?", (user_id, conv["kind"])
        )
        await self.db.execute("UPDATE ai_conversations SET is_active = 1 WHERE id = ?", (conv_id,))
        return await self.get_conversation(conv_id)

    async def add_ai_message(self, conv_id: int, role: str, content: str) -> None:
        now = now_iso()
        await self.db.insert(
            "INSERT INTO ai_messages(conversation_id, role, content, created_at) VALUES (?, ?, ?, ?)",
            (conv_id, role, content, now),
        )
        await self.db.execute("UPDATE ai_conversations SET updated_at = ? WHERE id = ?", (now, conv_id))

    async def recent_ai_messages(self, conv_id: int, limit: int) -> list[dict[str, Any]]:
        rows = await self.db.fetchall(
            "SELECT role, content, created_at FROM ai_messages WHERE conversation_id = ? ORDER BY id DESC LIMIT ?",
            (conv_id, limit),
        )
        return list(reversed(rows))

    async def list_conversations(self, user_id: int, kind: str = "chat", limit: int = 8) -> list[dict[str, Any]]:
        convs = await self.db.fetchall(
            "SELECT c.*, (SELECT COUNT(*) FROM ai_messages m WHERE m.conversation_id = c.id) AS messages "
            "FROM ai_conversations c WHERE c.user_id = ? AND c.kind = ? ORDER BY c.id DESC LIMIT ?",
            (user_id, kind, limit),
        )
        result = []
        for conv in convs:
            if not conv["messages"]:
                continue
            first = await self.db.fetchone(
                "SELECT content FROM ai_messages WHERE conversation_id = ? AND role = 'user' ORDER BY id LIMIT 1",
                (conv["id"],),
            )
            conv["preview"] = (first or {}).get("content", "")
            result.append(conv)
        return result

    async def count_ai_requests_since(self, user_id: int, since_iso: str) -> int:
        return await self._count(
            "SELECT COUNT(*) AS n FROM ai_messages m JOIN ai_conversations c ON c.id = m.conversation_id "
            "WHERE c.user_id = ? AND m.role = 'user' AND m.created_at >= ?",
            (user_id, since_iso),
        )

    async def delete_user_ai_history(self, user_id: int) -> None:
        await self.db.execute(
            "DELETE FROM ai_messages WHERE conversation_id IN (SELECT id FROM ai_conversations WHERE user_id = ?)",
            (user_id,),
        )
        await self.db.execute("DELETE FROM ai_conversations WHERE user_id = ?", (user_id,))

    async def purge_ai_older_than(self, days: int) -> int:
        cutoff = now_iso(-timedelta(days=days))
        removed = await self.db.execute("DELETE FROM ai_messages WHERE created_at < ?", (cutoff,))
        await self.db.execute(
            "DELETE FROM ai_conversations WHERE id NOT IN (SELECT DISTINCT conversation_id FROM ai_messages) "
            "AND updated_at < ?",
            (cutoff,),
        )
        return removed

    # ─────────────── удаление данных пользователя ───────────────
    async def delete_user_data(self, user_id: int) -> None:
        await self.delete_user_ai_history(user_id)
        await self.db.execute(
            "DELETE FROM ticket_messages WHERE ticket_id IN (SELECT id FROM tickets WHERE user_id = ?)", (user_id,)
        )
        await self.db.execute("DELETE FROM tickets WHERE user_id = ?", (user_id,))
        await self.db.execute(
            "DELETE FROM lead_messages WHERE lead_id IN (SELECT id FROM leads WHERE user_id = ?)", (user_id,)
        )
        await self.db.execute("DELETE FROM leads WHERE user_id = ?", (user_id,))
        await self.db.execute("DELETE FROM users WHERE id = ?", (user_id,))

    # ─────────────── статистика и история ───────────────
    async def stats(self) -> dict[str, Any]:
        day_ago = now_iso(-timedelta(days=1))
        week_ago = now_iso(-timedelta(days=7))
        by_lang = await self.db.fetchall("SELECT language, COUNT(*) AS n FROM users GROUP BY language ORDER BY n DESC")
        lead_counts = {s: await self.count_leads(s) for s in LEAD_STATUSES}
        ticket_counts = {s: await self.count_tickets(s) for s in TICKET_STATUSES}
        return {
            "users": await self.count_users(),
            "users_day": await self._count("SELECT COUNT(*) AS n FROM users WHERE created_at >= ?", (day_ago,)),
            "users_week": await self._count("SELECT COUNT(*) AS n FROM users WHERE created_at >= ?", (week_ago,)),
            "active_day": await self._count("SELECT COUNT(*) AS n FROM users WHERE last_seen_at >= ?", (day_ago,)),
            "banned": await self._count("SELECT COUNT(*) AS n FROM users WHERE is_banned = 1"),
            "languages": {r["language"]: r["n"] for r in by_lang},
            "leads": lead_counts,
            "tickets": ticket_counts,
            "ai_day": await self._count(
                "SELECT COUNT(*) AS n FROM ai_messages WHERE role = 'user' AND created_at >= ?", (day_ago,)
            ),
            "ai_total": await self._count("SELECT COUNT(*) AS n FROM ai_messages WHERE role = 'user'"),
        }

    async def recent_activity(self, limit: int = 15) -> list[dict[str, Any]]:
        """Лента последних заявок и обращений (новые сверху)."""
        leads = await self.db.fetchall(
            "SELECT id, user_id, status, created_at, service_title AS title FROM leads ORDER BY id DESC LIMIT ?",
            (limit,),
        )
        tickets = await self.db.fetchall(
            "SELECT id, user_id, status, created_at, category AS title FROM tickets ORDER BY id DESC LIMIT ?",
            (limit,),
        )
        items = [dict(r, kind="lead") for r in leads] + [dict(r, kind="ticket") for r in tickets]
        items.sort(key=lambda r: (r["created_at"], r["id"]), reverse=True)
        return items[:limit]
