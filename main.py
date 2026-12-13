"""NEXORA AI — Telegram-бот (3 в 1). Запуск: python main.py

Прежняя версия (Flask + gunicorn, только режим Telegram Business) заменена пакетом nexora_bot;
режим Business сохранён (nexora_bot/bot/handlers/business.py). Подробности — в README.md.
"""

import sys

from nexora_bot.main import cli

if __name__ == "__main__":
    sys.exit(cli())
