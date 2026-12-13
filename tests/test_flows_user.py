"""Сценарии клиента: старт и язык, меню, заказ сайта, портфолио/цены, поддержка, настройки."""

from nexora_bot.i18n import t, texts_for

from .sim import ADMIN, Harness, scenario


def _all_text(msgs):
    return "\n".join(m.text for m in msgs)


@scenario()
async def test_start_detects_language(h: Harness):
    for uid, code, expected in ((1001, "uk", "Привіт"), (1002, "ru", "Привет"), (1003, "en", "Hi"),
                                (1004, "sk", "Ahoj"), (1005, "be", "Привет")):
        out = await h.client(uid, code).say("/start")
        assert expected in _all_text(out), (code, _all_text(out))
        assert out[0].reply_buttons(), "после /start должно появиться главное меню"
    # язык не поддерживается → английский и сразу предложение выбрать язык
    out = await h.client(1006, "de").say("/start")
    assert len(out) == 2 and out[1].inline_buttons(), "ожидалось приглашение выбрать язык"
    assert (await h.ctx.repo.get_user(1001))["language"] == "uk"
    assert (await h.ctx.repo.get_user(1006))["language"] == "en"


@scenario()
async def test_menu_has_all_required_buttons_in_all_languages(h: Harness):
    for lang in ("uk", "ru", "en", "sk"):
        out = await h.client(1100 + len(lang) + ord(lang[0]), lang).say("/start")
        labels = out[0].reply_buttons()
        for key in ("menu_assistant", "menu_ai", "menu_support", "menu_portfolio", "menu_pricing", "menu_about",
                    "menu_profile", "menu_settings", "menu_language", "menu_help"):
            assert t(lang, key) in labels, (lang, key)
        assert t(lang, "menu_admin") not in labels, "обычный пользователь не должен видеть кнопку админа"


@scenario()
async def test_every_menu_button_answers_in_every_language(h: Harness):
    for lang in ("uk", "ru", "en", "sk"):
        c = h.client(1200 + ord(lang[0]), lang)
        await c.say("/start")
        for key in ("menu_assistant", "menu_ai", "menu_support", "menu_portfolio", "menu_pricing", "menu_about",
                    "menu_profile", "menu_settings", "menu_language", "menu_help"):
            out = await c.say(t(lang, key))
            assert out, (lang, key, "кнопка меню ничего не ответила")
            assert "⚠️" not in out[0].text[:3], (lang, key)


@scenario()
async def test_commands(h: Harness):
    c = h.client(1300, "en")
    for command in ("/start", "/help", "/language", "/profile", "/support", "/menu", "/cancel"):
        assert await c.say(command), command


@scenario()
async def test_prices_come_from_database_and_match_site(h: Harness):
    c = h.client(1301, "en")
    out = await c.say(t("en", "menu_pricing"))
    text = out[0].text
    for price in ("€150", "€300", "€600", "€100"):
        assert price in text, price
    assert "advertis" not in text.lower(), "студия делает сайты, а не ведёт рекламу"


@scenario()
async def test_portfolio_lists_real_projects_with_links(h: Harness):
    c = h.client(1302, "en")
    out = await c.say(t("en", "menu_portfolio"))
    for site in ("stroplook.sk", "ukstav.sk", "dospreton-stav.cz", "diurdstav.sk", "protile.cz"):
        assert site in out[0].text, site
    urls = [b.url for b in out[0].inline_buttons() if b.url]
    assert len(urls) == 5 and all(u.startswith("https://") for u in urls)


@scenario()
async def test_order_flow_creates_lead_and_notifies_admin(h: Harness):
    c = h.client(1400, "en", "buyer", "Ivan")
    await c.say("/start")
    await c.say(t("en", "menu_assistant"))
    await c.click("Order a website")
    await c.click("Landing")
    assert "name" in c.last.text.lower()
    await c.say("Ivan Petrov")
    out = await c.say("ivan@example.com")
    assert "Step 4 of 4" in out[0].text
    out = await c.say("Need a landing page for my bakery")
    assert "Check your request" in out[0].text and "Landing" in out[0].text
    out = await c.click("Send request")
    assert "Request #1 sent" in _all_text(out)

    lead = await h.ctx.repo.get_lead(1)
    assert (lead["name"], lead["contact"], lead["status"], lead["user_id"]) == ("Ivan Petrov", "ivan@example.com", "new", 1400)
    assert "bakery" in lead["details"]

    admin_msgs = [s for s in h.session.sent if s.chat_id == ADMIN]
    assert admin_msgs, "администратор должен получить уведомление"
    notice = admin_msgs[-1]
    assert "1" in notice.text and "Ivan Petrov" in notice.text and "ivan@example.com" in notice.text
    assert any(b.callback_data for b in notice.inline_buttons()), "в уведомлении должны быть кнопки управления"


@scenario()
async def test_order_validation(h: Harness):
    c = h.client(1401, "en", "v")
    await c.say("/start")
    await c.say(t("en", "menu_assistant"))
    await c.click("Order a website")
    await c.click("Landing")
    assert "real name" in (await c.say("x"))[0].text
    assert "real name" in (await c.say("http://spam.example"))[0].text
    assert "Step 3" in (await c.say("Anna"))[0].text
    assert "recognise" in (await c.say("not a contact"))[0].text
    assert "Step 4" in (await c.say("+421 950 761 194"))[0].text
    assert "too long" in (await c.say("a" * 1500))[0].text
    assert "too long or has too many links" in (await c.say("see http://a.com http://b.com http://c.com"))[0].text
    out = await c.click("Skip")
    assert "Check your request" in out[0].text
    assert "—" in out[0].text  # пустое описание показывается как прочерк
    await c.click("Cancel")
    assert await h.ctx.repo.count_leads() == 0, "отменённая заявка не должна сохраняться"


@scenario()
async def test_order_use_telegram_username_button(h: Harness):
    c = h.client(1402, "en", "my_nick")
    await c.say("/start")
    await c.say(t("en", "menu_assistant"))
    await c.click("Order a website")
    await c.click("Redesign")
    await c.say("Olga")
    out = await c.click("@my_nick")
    assert "Step 4" in out[0].text


@scenario(LEADS_PER_DAY="2")
async def test_lead_duplicates_and_daily_limit(h: Harness):
    c = h.client(1403, "en", "d")

    async def order(contact: str) -> str:
        await c.say(t("en", "menu_assistant"))
        await c.click("Order a website")
        await c.click("Landing")
        await c.say("Maria")
        await c.say(contact)
        await c.click("Skip")
        return _all_text(await c.click("Send request"))

    assert "sent" in await order("maria@example.com")
    assert "already been sent" in await order("maria@example.com"), "повтор в течение 10 минут не создаёт вторую заявку"
    assert "sent" in await order("maria2@example.com")
    assert "daily limit" in await order("maria3@example.com")
    assert await h.ctx.repo.count_leads() == 2


@scenario()
async def test_user_cannot_see_admin_panel(h: Harness):
    c = h.client(1500, "en")
    await c.say("/start")
    out = await c.say("/admin")
    assert "Access denied" in out[0].text
    out = await c.say(t("ru", "menu_admin"))
    assert "Access denied" in _all_text(out) or not _all_text(out)
    # прямая подделка callback-данных админ-кнопок
    await h.client(1501, "en").say("/start")
    await h.ctx.repo.create_lead(1501, "landing", "Landing", "X", "x@example.com", "", "en")
    out = await c.press("ad:ld:st:1:done:0")
    assert h.session.alerts[-1]["text"] == "⛔ Access denied."
    assert (await h.ctx.repo.get_lead(1))["status"] == "new"
    await c.press("ad:usr:ban:1501::0")
    assert not (await h.ctx.repo.get_user(1501))["is_banned"]
    await c.press("ad:sv:price:0:landing:0")
    assert (await h.ctx.repo.get_service("landing"))["price_from"] == 150


@scenario()
async def test_support_ticket_flow_and_limit(h: Harness):
    c = h.client(1600, "en", "sup")
    await c.say("/start")
    await c.say(t("en", "menu_support"))
    await c.click("New ticket")
    await c.click("Technical issue")
    assert "Describe" in c.last.text
    assert "5–2000" in (await c.say("hey"))[0].text
    out = await c.say("My site shows an error 500 on the contact page")
    assert "Ticket #1 created" in out[0].text and "Open" in out[0].text
    tk = await h.ctx.repo.get_ticket(1)
    assert (tk["status"], tk["category"], tk["user_id"]) == ("open", "tech", 1600)
    notice = [s for s in h.session.sent if s.chat_id == ADMIN][-1]
    assert "error 500" in notice.text and "Техническая" in notice.text  # админ без /start — язык по умолчанию ru

    out = await c.click("My tickets")
    assert any("#1" in b.text for b in out[0].inline_buttons())
    out = await c.click("#1")
    assert "error 500" in out[0].text and "You" in out[0].text

    # лимит нерешённых обращений (по умолчанию 5)
    for i in range(4):
        await h.ctx.repo.create_ticket(1600, "other", f"text number {i}")
    await c.say(t("en", "menu_support"))
    out = await c.click("New ticket")
    assert "unresolved" in _all_text(out)


@scenario()
async def test_user_cannot_open_foreign_ticket(h: Harness):
    await h.client(1601, "en").say("/start")
    tid = await h.ctx.repo.create_ticket(1601, "site", "private problem text")
    other = h.client(1602, "en")
    await other.say("/start")
    out = await other.press(f"su:view:{tid}")
    assert "private" not in _all_text(out), "чужое обращение не должно открываться"
    out = await other.press(f"su:reply:{tid}")
    assert "private" not in _all_text(out)


@scenario()
async def test_profile_shows_counts_and_no_foreign_data(h: Harness):
    c = h.client(1700, "en", "prof", "Pavel")
    await c.say("/start")
    await h.ctx.repo.create_lead(1700, "landing", "Landing", "Pavel", "p@example.com", "", "en")
    await h.ctx.repo.create_lead(1701, "landing", "Landing", "Other", "o@example.com", "", "en")
    out = await c.say("/profile")
    assert "1700" in out[0].text and "Pavel" in out[0].text and "@prof" in out[0].text
    assert "Requests: <b>1</b>" in out[0].text
    assert "o@example.com" not in out[0].text


@scenario()
async def test_language_change_updates_menu_and_texts(h: Harness):
    c = h.client(1800, "en")
    await c.say("/start")
    out = await c.say("/language")
    assert len(out[0].inline_buttons()) == 4
    out = await c.click("Slovenčina")
    assert any("Hlavné" in m.text or "Ponuka" in m.text or m.reply_buttons() for m in out)
    assert (await h.ctx.repo.get_user(1800))["language"] == "sk"
    new_menu = [m for m in out if m.reply_buttons()][-1].reply_buttons()
    assert t("sk", "menu_pricing") in new_menu
    # старые английские кнопки больше не показываются, но и не ломают бота
    out = await c.say(t("sk", "menu_pricing"))
    assert "od" in out[0].text.lower() or "Cen" in out[0].text


@scenario()
async def test_delete_all_my_data(h: Harness):
    c = h.client(1900, "en", "gone")
    await c.say("/start")
    await h.ctx.repo.create_lead(1900, "landing", "Landing", "G", "g@example.com", "", "en")
    await h.ctx.repo.create_ticket(1900, "site", "ticket text here")
    await c.say(t("en", "menu_settings"))
    await c.click("Delete all my data")
    assert "Delete all your data" in c.last.text
    await c.click("Yes, delete")
    assert await h.ctx.repo.get_user(1900) is None
    assert await h.ctx.repo.count_leads() == 0 and await h.ctx.repo.count_tickets() == 0
    out = await c.say("/start")  # пользователь может вернуться и начать заново
    assert "Hi" in _all_text(out)


@scenario()
async def test_unknown_input_returns_menu_and_nontext_is_handled(h: Harness):
    c = h.client(2000, "en")
    await c.say("/start")
    out = await c.say("some random text")
    assert out and out[0].reply_buttons()
    out = await c.say_nontext()
    assert out
    await c.press("totally:unknown:callback")  # устаревшая кнопка не ломает бота
    assert h.session.alerts


@scenario()
async def test_banned_user_is_blocked(h: Harness):
    c = h.client(2100, "en")
    await c.say("/start")
    await h.ctx.repo.set_banned(2100, True)
    out = await c.say(t("en", "menu_pricing"))
    assert "restricted" in out[0].text
    out = await c.say("/start")
    assert "restricted" in out[0].text


@scenario()
async def test_groups_are_ignored(h: Harness):
    c = h.client(2200, "en")
    c.chat = {"id": -100500, "type": "supergroup", "title": "Some group"}
    out = await c.say("/start")
    assert out == []


@scenario()
async def test_flood_protection_warns_once_and_admin_is_exempt(h: Harness):
    from nexora_bot.services.ratelimit import FloodGuard

    h.ctx.flood = FloodGuard(limit=5, window=10, mute_seconds=30)
    c = h.client(2300, "en")
    replies = 0
    for _ in range(12):
        replies += len(await c.say("/help"))
    assert replies < 12, "после лимита бот должен замолчать"
    assert any("Too many actions" in m.text for m in c.messages()), "пользователь предупреждён"
    assert sum("Too many actions" in m.text for m in c.messages()) == 1, "предупреждение — один раз"
    a = h.client(ADMIN, "ru")
    total = sum([len(await a.say("/help")) for _ in range(12)])
    assert total == 12
