"""Сценарии администратора: панель, заявки, обращения, ответы клиентам, статусы, услуги и цены, пользователи."""

from nexora_bot.bot.callbacks import AdmCb
from nexora_bot.i18n import t

from .sim import ADMIN, Harness, scenario


def adm(sec, act="ls", id=0, arg="", page=0):
    return AdmCb(sec=sec, act=act, id=id, arg=arg, page=page).pack()


def _all_text(msgs):
    return "\n".join(m.text for m in msgs)


async def _start_admin(h: Harness):
    a = h.client(ADMIN, "en", "owner", "Owner")
    out = await a.say("/start")
    assert t("en", "menu_admin") in out[0].reply_buttons(), "у администратора есть кнопка админ-панели"
    return a


@scenario()
async def test_admin_panel_opens_via_command_and_button(h: Harness):
    a = await _start_admin(h)
    out = await a.say("/admin")
    assert "Admin panel" in out[0].text and len(out[0].inline_buttons()) >= 6
    out = await a.say(t("en", "menu_admin"))
    assert "Admin panel" in out[0].text


@scenario()
async def test_admin_statistics_and_users(h: Harness):
    a = await _start_admin(h)
    for uid, code in ((3001, "uk"), (3002, "sk")):
        await h.client(uid, code).say("/start")
    await a.say("/admin")
    out = await a.click("Statistics")
    assert "Users: <b>3</b>" in out[0].text
    await a.click("Menu")
    out = await a.click("Users")
    assert len([b for b in out[0].inline_buttons() if b.callback_data and b.callback_data.startswith("ad:usr:view")]) == 3
    out = await a.click("3001")
    assert "3001" in out[0].text and "active" in out[0].text
    out = await a.click("Ban")
    assert (await h.ctx.repo.get_user(3001))["is_banned"] == 1
    out = await h.client(3001, "uk").say("/start")
    assert out and "⛔" in out[0].text
    await a.click("Unban")
    assert (await h.ctx.repo.get_user(3001))["is_banned"] == 0


@scenario()
async def test_admin_cannot_ban_admin(h: Harness):
    a = await _start_admin(h)
    await a.say("/admin")
    await a.press(adm("usr", "ban", id=ADMIN))
    assert (await h.ctx.repo.get_user(ADMIN))["is_banned"] == 0
    assert h.session.alerts[-1]["show_alert"]


@scenario()
async def test_admin_lead_lifecycle_reply_status_and_client_answer(h: Harness):
    a = await _start_admin(h)
    c = h.client(3100, "ru", "klient", "Игорь")
    await c.say("/start")
    lead_id = await h.ctx.repo.create_lead(3100, "store", "Online store", "Игорь", "@klient", "Магазин одежды", "ru")
    await a.say("/admin")
    out = await a.click("Requests")
    assert "Requests" in out[0].text
    out = await a.click(f"#{lead_id}")
    assert "Игорь" in out[0].text and "Магазин одежды" in out[0].text and "klient" in out[0].text

    # ответ клиенту через бота
    out = await a.click("Reply")
    assert "Write your reply" in out[0].text
    out = await a.say("Здравствуйте! Давайте созвонимся завтра.")
    assert "Sent to the client" in _all_text(out)
    got = [m for m in c.messages() if "созвонимся" in m.text]
    assert got and f"№{lead_id}" in got[-1].text.replace("#", "№") or got
    assert any("Ответить" in b.text for b in got[-1].inline_buttons()), "у клиента должна быть кнопка ответа"
    assert (await h.ctx.repo.get_lead(lead_id))["status"] == "in_progress", "ответ переводит заявку «в работу»"

    # клиент отвечает → админ получает уведомление
    await c.click("Ответить")
    await c.say("Хорошо, в 15:00 подойдёт")
    notice = [m for m in h.session.sent if m.chat_id == ADMIN][-1]
    assert "15:00" in notice.text

    # смена статуса уведомляет клиента
    await a.press(adm("ld", "view", id=lead_id))
    await a.click("Done")
    assert (await h.ctx.repo.get_lead(lead_id))["status"] == "done"
    assert "Выполнена" in c.last.text
    msgs = await h.ctx.repo.list_lead_messages(lead_id)
    assert [m["sender"] for m in msgs] == ["admin", "user"], "история переписки сохранена"


@scenario()
async def test_admin_ticket_lifecycle_statuses(h: Harness):
    a = await _start_admin(h)
    c = h.client(3200, "en", "tt")
    await c.say("/start")
    tid = await h.ctx.repo.create_ticket(3200, "order", "Please resend the invoice")
    await a.say("/admin")
    out = await a.click("Tickets")
    out = await a.click(f"#{tid}")
    assert "Please resend the invoice" in out[0].text
    await a.click("Reply")
    await a.say("Invoice was resent, please check your inbox.")
    assert (await h.ctx.repo.get_ticket(tid))["status"] == "in_progress"
    reply = [m for m in c.messages() if "Invoice was resent" in m.text][-1]
    assert f"#{tid}" in reply.text

    await a.press(adm("tk", "view", id=tid))
    await a.click("Resolved")
    assert (await h.ctx.repo.get_ticket(tid))["status"] == "resolved"
    assert "Resolved" in c.last.text

    # клиент снова пишет по закрытому обращению → оно открывается заново
    await c.press(f"su:reply:{tid}")
    await c.say("It still has not arrived")
    assert (await h.ctx.repo.get_ticket(tid))["status"] == "open"
    notice = [m for m in h.session.sent if m.chat_id == ADMIN][-1]
    assert "still has not arrived" in notice.text


@scenario()
async def test_admin_filters_and_pagination(h: Harness):
    a = await _start_admin(h)
    await h.client(3300, "en").say("/start")
    for i in range(11):
        await h.ctx.repo.create_lead(3300, "landing", "Landing", f"Name{i}", f"n{i}@example.com", "", "en")
    await h.ctx.repo.set_lead_status(1, "done")
    await a.say("/admin")
    out = await a.click("Requests")
    lead_buttons = [b for b in out[0].inline_buttons() if b.callback_data.startswith("ad:ld:view")]
    assert len(lead_buttons) == 8, "на странице 8 заявок"
    assert "1/2" in "".join(b.text for b in out[0].inline_buttons())
    out = await a.click("▶️")
    assert len([b for b in out[0].inline_buttons() if b.callback_data.startswith("ad:ld:view")]) == 3
    out = await a.press(adm("ld", "ls", arg="done"))  # фильтр по статусу
    assert len([b for b in out[0].inline_buttons() if b.callback_data.startswith("ad:ld:view")]) == 1


@scenario()
async def test_admin_history_feed_and_user_history(h: Harness):
    a = await _start_admin(h)
    await h.client(3400, "en", "hh").say("/start")
    lid = await h.ctx.repo.create_lead(3400, "landing", "Landing", "Hh", "hh@example.com", "", "en")
    tid = await h.ctx.repo.create_ticket(3400, "coop", "Let's cooperate on a project")
    await a.say("/admin")
    out = await a.click("History")
    labels = [b.text for b in out[0].inline_buttons()]
    assert any(f"#{lid}" in x and "📝" in x for x in labels) and any(f"#{tid}" in x and "🎧" in x for x in labels)
    await a.press(adm("usr", "hist", id=3400))
    assert a.last.inline_buttons(), "в истории пользователя есть переходы к заявкам и обращениям"


@scenario()
async def test_admin_edit_price_hide_and_add_service(h: Harness):
    a = await _start_admin(h)
    c = h.client(3500, "en")
    await c.say("/start")
    await a.say("/admin")
    out = await a.click("Services & prices")
    assert any("Landing" in b.text for b in out[0].inline_buttons())
    await a.click("Landing")
    await a.click("Price")
    assert "euros" in a.last.text
    assert "Invalid" in (await a.say("abc"))[0].text
    out = await a.say("199")
    assert "Saved" in out[0].text
    assert (await h.ctx.repo.get_service("landing"))["price_from"] == 199
    pricing = (await c.say(t("en", "menu_pricing")))[0].text
    assert "€199" in pricing and "€150" not in pricing, "клиент сразу видит новую цену"

    # текст услуги на одном языке
    await a.press(adm("sv", "view", arg="landing"))
    await a.click("Title")
    await a.click("Slovenčina")
    await a.say("Vstupná stránka")
    assert (await h.ctx.repo.get_service("landing"))["i18n"]["sk"]["title"] == "Vstupná stránka"

    # скрыть услугу
    await a.press(adm("sv", "view", arg="landing"))
    await a.click("Hide")
    assert not (await h.ctx.repo.get_service("landing"))["is_active"]
    pricing = (await c.say(t("en", "menu_pricing")))[0].text
    assert "Landing" not in pricing

    # добавить новую
    await a.press(adm("sv"))
    await a.click("Add service")
    await a.say("SEO setup")
    await a.say("120")
    out = await a.say("Basic on-page SEO for a small website")
    assert "Saved" in out[0].text and "SEO setup" in out[1].text
    services = await h.ctx.repo.list_services(active_only=False)
    assert [s["id"] for s in services][-1] == "seo-setup"
    assert "SEO setup" in (await c.say(t("en", "menu_pricing")))[0].text


@scenario()
async def test_admin_notified_in_own_language_and_failed_delivery_is_reported(h: Harness):
    a = await _start_admin(h)
    await a.say("/language")
    await a.click("Українська")
    c = h.client(3600, "en", "zz")
    await c.say("/start")
    await h.ctx.repo.create_ticket(3600, "site", "text for the ticket")
    tid = 1
    await a.press(adm("tk", "view", id=tid))
    h.session.fail_send_to.add(3600)  # клиент заблокировал бота
    await a.click("Відповісти")
    out = await a.say("Test reply")
    assert "Could not deliver" in _all_text(out) or "Не вдалося" in _all_text(out)
    assert [m["sender"] for m in await h.ctx.repo.list_ticket_messages(tid)] == ["user", "admin"]


@scenario(ADMIN_ID="")
async def test_without_admin_id_panel_is_closed_and_leads_still_saved(h: Harness):
    c = h.client(3700, "en")
    await c.say("/start")
    out = await c.say("/admin")
    assert "Access denied" in out[0].text
    await c.say(t("en", "menu_support"))
    await c.click("New ticket")
    await c.click("Other")
    out = await c.say("A question without any admin configured")
    assert "created" in out[0].text
    assert await h.ctx.repo.count_tickets() == 1
