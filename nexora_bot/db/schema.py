"""Схема базы данных и миграции (общая для SQLite и PostgreSQL)."""

from __future__ import annotations

SCHEMA_VERSION = 1


def migrations(dialect: str) -> list[list[str]]:
    """Список миграций: индекс 0 — версия 1 и т.д. Каждая миграция — список SQL-операторов."""
    pk = "INTEGER PRIMARY KEY AUTOINCREMENT" if dialect == "sqlite" else "BIGSERIAL PRIMARY KEY"
    v1 = [
        """CREATE TABLE IF NOT EXISTS users (
            id BIGINT PRIMARY KEY,
            username TEXT,
            first_name TEXT,
            language TEXT NOT NULL,
            is_banned INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            last_seen_at TEXT NOT NULL
        )""",
        """CREATE TABLE IF NOT EXISTS services (
            id TEXT PRIMARY KEY,
            sort_order INTEGER NOT NULL DEFAULT 100,
            price_from INTEGER NOT NULL,
            currency TEXT NOT NULL DEFAULT 'EUR',
            is_active INTEGER NOT NULL DEFAULT 1,
            legacy_label TEXT NOT NULL DEFAULT '',
            i18n TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )""",
        f"""CREATE TABLE IF NOT EXISTS leads (
            id {pk},
            user_id BIGINT NOT NULL,
            service_id TEXT,
            service_title TEXT NOT NULL,
            name TEXT NOT NULL,
            contact TEXT NOT NULL,
            details TEXT NOT NULL DEFAULT '',
            language TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'new',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )""",
        f"""CREATE TABLE IF NOT EXISTS lead_messages (
            id {pk},
            lead_id BIGINT NOT NULL,
            sender TEXT NOT NULL,
            text TEXT NOT NULL,
            created_at TEXT NOT NULL
        )""",
        f"""CREATE TABLE IF NOT EXISTS tickets (
            id {pk},
            user_id BIGINT NOT NULL,
            category TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'open',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )""",
        f"""CREATE TABLE IF NOT EXISTS ticket_messages (
            id {pk},
            ticket_id BIGINT NOT NULL,
            sender TEXT NOT NULL,
            text TEXT NOT NULL,
            created_at TEXT NOT NULL
        )""",
        f"""CREATE TABLE IF NOT EXISTS ai_conversations (
            id {pk},
            user_id BIGINT NOT NULL,
            kind TEXT NOT NULL,
            mode TEXT NOT NULL DEFAULT 'general',
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )""",
        f"""CREATE TABLE IF NOT EXISTS ai_messages (
            id {pk},
            conversation_id BIGINT NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            created_at TEXT NOT NULL
        )""",
        "CREATE INDEX IF NOT EXISTS idx_leads_status ON leads(status, id)",
        "CREATE INDEX IF NOT EXISTS idx_leads_user ON leads(user_id, created_at)",
        "CREATE INDEX IF NOT EXISTS idx_lead_messages_lead ON lead_messages(lead_id, id)",
        "CREATE INDEX IF NOT EXISTS idx_tickets_status ON tickets(status, id)",
        "CREATE INDEX IF NOT EXISTS idx_tickets_user ON tickets(user_id, id)",
        "CREATE INDEX IF NOT EXISTS idx_ticket_messages_ticket ON ticket_messages(ticket_id, id)",
        "CREATE INDEX IF NOT EXISTS idx_ai_conv_user ON ai_conversations(user_id, kind, is_active)",
        "CREATE INDEX IF NOT EXISTS idx_ai_msg_conv ON ai_messages(conversation_id, id)",
        "CREATE INDEX IF NOT EXISTS idx_ai_msg_created ON ai_messages(created_at)",
    ]
    return [v1]
