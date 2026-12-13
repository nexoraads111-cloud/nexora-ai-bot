"""ИИ-чат и вопросы ассистенту: память диалога, режимы, лимиты, сбои провайдера, форматирование."""

import asyncio

from nexora_bot.ai import AIError
from nexora_bot.i18n import t

from .sim import ADMIN, Harness, scenario


def _all_text(msgs):
    return "\n".join(m.text for m in msgs)


async def _enter_ai(h: Harness, uid: int, lang: str = "en"):
    c = h.client(uid, lang)
    await c.say("/start")
    await c.say(t(lang, "menu_ai"))
    return c


@scenario()
async def test_ai_chat_answers_and_remembers_context(h: Harness):
    c = await _enter_ai(h, 4000)
    assert c.last.inline_buttons(), "в AI-чате есть режимы и кнопки «Новый диалог» / «История»"
    out = await c.say("What is Python?")
    assert "Echo: What is Python?" in out[-1].text
    assert h.session.actions and h.session.actions[-1][1] == "typing"
    out = await c.say("And Java?")
    system, messages = h.provider.calls[-1]
    assert [m.role for m in messages] == ["user", "assistant", "user"], "в запрос попала история диалога"
    assert messages[0].content == "What is Python?" and messages[-1].content == "And Java?"
    assert "English" in system, "язык ответа берётся из настроек пользователя"
    assert len(await h.ctx.repo.recent_ai_messages(1, 10)) == 4, "диалог сохранён в базе"


@scenario()
async def test_ai_replies_in_selected_language(h: Harness):
    for uid, lang, name in ((4001, "uk", "Ukrainian"), (4002, "ru", "Russian"), (4003, "sk", "Slovak")):
        c = await _enter_ai(h, uid, lang)
        await c.say("hello")
        assert name in h.provider.calls[-1][0]


@scenario()
async def test_ai_new_dialog_resets_history_and_history_can_be_resumed(h: Harness):
    c = await _enter_ai(h, 4010)
    await c.say("first topic")
    out = await c.click("New dialog")
    assert "New dialog started" in _all_text(out)
    await c.say("second topic")
    assert [m.content for m in h.provider.calls[-1][1]] == ["second topic"], "после «Новый диалог» память пуста"
    out = await c.click("History")
    labels = [b.text for b in out[0].inline_buttons() if b.callback_data and b.callback_data.startswith("ai:open")]
    assert len(labels) == 2 and any("first topic" in x for x in labels)
    first = [b for b in out[0].inline_buttons() if b.callback_data and "first topic" in b.text][0]
    out = await c.press(first.callback_data)
    assert "resumed" in _all_text(out)
    await c.say("continue the first one")
    contents = [m.content for m in h.provider.calls[-1][1]]
    assert contents[0] == "first topic" and contents[-1] == "continue the first one"


@scenario()
async def test_ai_modes_change_system_prompt(h: Harness):
    c = await _enter_ai(h, 4020)
    await c.click("Code")
    await c.say("write a loop")
    assert "programming" in h.provider.calls[-1][0].lower()
    await c.click("Ideas")
    await c.say("names for a cafe")
    assert "brainstorming" in h.provider.calls[-1][0].lower()


@scenario()
async def test_ai_markdown_converted_to_telegram_html_with_plain_fallback(h: Harness):
    c = await _enter_ai(h, 4030)
    h.provider.reply = "**Bold** and `code`\n\n```python\nprint(1)\n```"
    out = await c.say("format please")
    assert "<b>Bold</b>" in out[-1].text and "<code>code</code>" in out[-1].text and "<pre>" in out[-1].text
    # если Telegram отклонил разметку — ответ уходит обычным текстом, а не пропадает
    h.session.reject_html_with = "<b>"
    out = await c.say("again")
    assert out and "Bold" in out[-1].text and out[-1].parse_mode is None


@scenario()
async def test_ai_long_answer_is_split(h: Harness):
    c = await _enter_ai(h, 4040)
    h.provider.reply = ("Paragraph about something interesting. " * 30 + "\n\n") * 8
    out = await c.say("write a lot")
    assert len(out) >= 2 and all(len(m.text) <= 4096 for m in out)


@scenario()
async def test_ai_input_too_long_and_non_text(h: Harness):
    c = await _enter_ai(h, 4050)
    out = await c.say("x" * 4500)
    assert "too long" in out[0].text and not h.provider.calls
    out = await c.say_nontext()
    assert "text message" in out[0].text


@scenario(AI_RATE_PER_MINUTE="2")
async def test_ai_per_minute_limit(h: Harness):
    c = await _enter_ai(h, 4060)
    await c.say("one")
    await c.say("two")
    out = await c.say("three")
    assert "Too many requests" in out[0].text
    assert len(h.provider.calls) == 2


@scenario(AI_DAILY_LIMIT="3", AI_RATE_PER_MINUTE="100")
async def test_ai_daily_limit_and_admin_exempt(h: Harness):
    c = await _enter_ai(h, 4070)
    for i in range(3):
        await c.say(f"q{i}")
    out = await c.say("q4")
    assert "daily AI limit" in out[0].text and len(h.provider.calls) == 3
    a = await _enter_ai(h, ADMIN)
    for i in range(5):
        out = await a.say(f"admin q{i}")
        assert "Echo" in out[-1].text


@scenario(AI_RATE_PER_MINUTE="100")
async def test_ai_one_request_at_a_time_per_user(h: Harness):
    c = await _enter_ai(h, 4080)
    h.provider.delay = 0.3
    await asyncio.gather(c.say("first message"), c.say("second message"))
    texts = [m.text for m in c.messages()]
    assert sum("still answering" in x for x in texts) == 1, "второе сообщение получило «я ещё отвечаю»"
    assert sum(x.startswith("Echo:") for x in texts) == 1 and len(h.provider.calls) == 1
    await c.say("third message")  # после ответа бот снова принимает вопросы
    assert len(h.provider.calls) == 2


@scenario(AI_RATE_PER_MINUTE="100", AI_MAX_RETRIES="3")
async def test_ai_temporary_failures_are_retried_then_reported(h: Harness):
    c = await _enter_ai(h, 4090)
    h.provider.error = AIError("unavailable", "503", retryable=True)
    out = await c.say("hello")
    assert len(h.provider.calls) == 3, "три попытки"
    assert "temporarily unavailable" in _all_text(out)
    assert not await h.ctx.repo.recent_ai_messages(1, 10), "неудачный запрос не сохраняется и не тратит лимит"
    alerts = [m for m in h.session.sent if m.chat_id == ADMIN and "AI provider" in m.text or (m.chat_id == ADMIN and "ИИ" in m.text)]
    assert len(alerts) == 1, "администратор предупреждён один раз"
    await c.say("again")
    assert len([m for m in h.session.sent if m.chat_id == ADMIN]) == len(alerts), "повторные сбои не засыпают админа"
    h.provider.error = None  # провайдер восстановился
    out = await c.say("works now")
    assert "Echo: works now" in out[-1].text


@scenario(AI_RATE_PER_MINUTE="100")
async def test_ai_non_retryable_and_blocked(h: Harness):
    c = await _enter_ai(h, 4100)
    h.provider.error = AIError("blocked", "safety")
    out = await c.say("something")
    assert "can't help" in _all_text(out) and len(h.provider.calls) == 1
    h.provider.error = AIError("config", "bad api key", retryable=False)
    out = await c.say("something else")
    assert "temporarily unavailable" in _all_text(out) and len(h.provider.calls) == 2


@scenario(GEMINI_API_KEY="")
async def test_ai_not_configured_is_explained(h: Harness):
    c = h.client(4110, "en")
    await c.say("/start")
    out = await c.say(t("en", "menu_ai"))
    assert "isn't configured" in out[0].text
    await c.say(t("en", "menu_assistant"))
    await c.click("Ask a question")
    out = await c.say("how much is a landing?")
    assert "isn't configured" in _all_text(out)
    # остальные разделы работают без ИИ
    assert "€150" in (await c.say(t("en", "menu_pricing")))[0].text


@scenario(AI_RATE_PER_MINUTE="100")
async def test_assistant_question_uses_studio_facts_only(h: Harness):
    c = h.client(4120, "en")
    await c.say("/start")
    await c.say(t("en", "menu_assistant"))
    out = await c.click("Ask a question")
    assert "make things up" in out[0].text
    h.provider.reply = "A landing page starts from €150."
    out = await c.say("How much is a landing page?")
    assert "€150" in out[-1].text
    system = h.provider.calls[-1][0]
    for fact in ("€150", "€300", "€600", "€100", "stroplook.sk", "protile.cz", "sajtor.com"):
        assert fact in system, fact
    assert "NOT manage advertising" in system and "Never invent" in system
    assert any("Order a website" in b.text for b in out[-1].inline_buttons()), "из ответа можно сразу оформить заказ"


@scenario(AI_RATE_PER_MINUTE="100")
async def test_assistant_prompt_follows_admin_price_changes(h: Harness):
    await h.ctx.repo.set_service_price("landing", 175)
    c = h.client(4130, "en")
    await c.say("/start")
    await c.say(t("en", "menu_assistant"))
    await c.click("Ask a question")
    await c.say("price?")
    assert "€175" in h.provider.calls[-1][0] and "€150" not in h.provider.calls[-1][0]


@scenario(AI_RATE_PER_MINUTE="100")
async def test_clear_ai_history_from_settings(h: Harness):
    c = await _enter_ai(h, 4140)
    await c.say("remember this")
    assert await h.ctx.repo.recent_ai_messages(1, 10)
    await c.say(t("en", "menu_settings"))
    await c.click("Clear AI history")
    await c.click("Yes, delete")
    assert not await h.ctx.repo.recent_ai_messages(1, 10)
    assert await h.ctx.repo.get_user(4140), "профиль остаётся, удаляется только история ИИ"


@scenario(AI_RATE_PER_MINUTE="100")
async def test_menu_button_works_inside_ai_chat_mode(h: Harness):
    c = await _enter_ai(h, 4150)
    out = await c.say(t("en", "menu_pricing"))
    assert "€150" in out[0].text and not h.provider.calls, "кнопка меню не уходит в ИИ как обычный текст"
    out = await c.say("/help")
    assert "Help" in out[0].text and not h.provider.calls
