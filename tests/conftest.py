"""Общие настройки тестов: корень проекта в sys.path, без внешней сети и без реальных ключей."""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Тесты не должны подхватывать реальные секреты из окружения разработчика
for _name in ("BOT_TOKEN", "ADMIN_ID", "GEMINI_API_KEY", "AI_API_URL", "AI_API_KEY", "AI_MODEL", "DATABASE_URL",
              "WEBHOOK_SECRET", "WEBHOOK_BASE_URL", "RENDER_EXTERNAL_URL", "ALLOWED_CHAT_IDS", "BOT_MODE"):
    os.environ.pop(_name, None)
