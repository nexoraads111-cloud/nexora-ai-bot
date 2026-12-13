"""«Краулер»: нажимает ВСЕ кнопки (меню и inline) у клиента на 4 языках и у администратора.

Проверяет: ни одна кнопка не роняет бота (нет ошибок в логе), каждая получает ответ (нет «вечных часиков»),
все callback-данные укладываются в лимит Telegram, ссылки корректны.
"""

from nexora_bot.i18n import LANGS, t

from .sim import ADMIN, Client, Harness, scenario

DESTRUCTIVE = {"st:del_yes", "st:clear_yes"}  # проверяются отдельными тестами
MAX_PRESSES = 1500


async def crawl(h: Harness, c: Client) -> int:
    pressed: set[tuple[str, str]] = set()
    urls: set[str] = set()
    while len(pressed) < MAX_PRESSES:
        for _, button in c.visible_inline():
            if button.url:
                urls.add(button.url)
        todo = [(s, b) for s, b in c.visible_inline()
                if b.callback_data and b.callback_data not in DESTRUCTIVE and (b.callback_data, s.text) not in pressed]
        if not todo:
            break
        sent, button = todo[0]
        pressed.add((button.callback_data, sent.text))
        assert len(button.callback_data.encode()) <= 64, button.callback_data
        answers_before = len(h.session.alerts)
        await c.press(button.callback_data, sent)
        assert len(h.session.alerts) > answers_before, f"кнопка «{button.text}» ({button.callback_data}) не получила ответа"
    assert len(pressed) < MAX_PRESSES, "краулер зациклился"
    assert all(u.startswith(("https://", "tg://")) for u in urls), urls
    return len(pressed)


async def seed(h: Harness) -> None:
    """Данные для админских списков, чтобы они были не пустыми."""
    other = h.client(9001, "uk", "seed_user", "Seed")
    await other.say("/start")
    for i in range(10):
        await h.ctx.repo.create_lead(9001, "landing", "Landing", f"Lead {i}", f"l{i}@example.com", "details", "uk")
    await h.ctx.repo.create_ticket(9001, "tech", "Seeded ticket text")
    await h.ctx.repo.add_ticket_message(1, "admin", "Seeded admin answer")
    await h.ctx.repo.add_lead_message(1, "user", "Seeded client note")


@scenario()
async def test_crawl_every_button_as_user_in_every_language(h: Harness):
    total = 0
    for index, lang in enumerate(LANGS):
        c = h.client(8000 + index, lang, f"crawler_{lang}")
        out = await c.say("/start")
        for label in out[0].reply_buttons():
            replies = await c.say(label)
            assert replies, f"{lang}: кнопка меню «{label}» ничего не ответила"
            total += await crawl(h, c)
        await c.say("/cancel")
    assert total > 100, total


@scenario()
async def test_crawl_every_button_as_admin(h: Harness):
    await seed(h)
    a = h.client(ADMIN, "ru", "boss", "Boss")
    out = await a.say("/start")
    labels = out[0].reply_buttons()
    assert t("ru", "menu_admin") in labels
    await a.say(t("ru", "menu_admin"))
    total = await crawl(h, a)
    assert total > 60, total
    # админ пользуется и обычными разделами
    for label in labels:
        assert await a.say(label), label
        await crawl(h, a)
