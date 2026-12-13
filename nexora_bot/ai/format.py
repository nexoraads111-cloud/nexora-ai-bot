"""Преобразование ответа ИИ (Markdown) в безопасный HTML Telegram и деление на части."""

from __future__ import annotations

import html
import re

TG_LIMIT = 4096
SAFE_CHUNK = 3500  # запас на теги разметки

_FENCE = re.compile(r"^```([\w+#.-]*)\s*$")
_LINK = re.compile(r"\[([^\]\n]{1,200})\]\((https?://[^\s)<>\"']{1,500})\)")
_BOLD = re.compile(r"\*\*(?=\S)(.+?)(?<=\S)\*\*")
_INLINE_CODE = re.compile(r"`([^`\n]{1,300})`")
_HEADING = re.compile(r"^\s{0,3}#{1,6}\s+(.+?)\s*#*\s*$")
_BULLET = re.compile(r"^(\s*)[*\-+]\s+(.*)$")


def escape(text: object) -> str:
    """Экранирование пользовательского/внешнего текста для HTML-режима Telegram."""
    return html.escape(str(text), quote=False)


def split_markdown(text: str, limit: int = SAFE_CHUNK) -> list[str]:
    """Делит текст на части ≤ limit, не разрывая блоки кода (разрыв внутри блока закрывает и заново открывает ```)."""
    text = text.strip()
    if len(text) <= limit:
        return [text] if text else []
    chunks: list[str] = []
    current: list[str] = []
    size = 0
    fence_lang: str | None = None  # не None, когда мы внутри блока кода

    def flush(close_fence: bool) -> None:
        nonlocal current, size
        body = "\n".join(current).strip("\n")
        if close_fence:
            body += "\n```"
        if body.strip():
            chunks.append(body)
        current, size = [], 0

    for raw_line in text.split("\n"):
        line = raw_line
        while len(line) > limit:  # одна очень длинная строка
            head, line = line[:limit], line[limit:]
            if size + len(head) + 1 > limit:
                flush(fence_lang is not None)
                if fence_lang is not None:
                    current.append(f"```{fence_lang}")
            current.append(head)
            size += len(head) + 1
        if size + len(line) + 1 > limit and current:
            flush(fence_lang is not None)
            if fence_lang is not None:
                current.append(f"```{fence_lang}")
                size = len(fence_lang) + 4
        fence = _FENCE.match(line.strip())
        if fence:
            fence_lang = None if fence_lang is not None else fence.group(1)
        current.append(line)
        size += len(line) + 1
    flush(False)
    return chunks


def md_to_html(text: str) -> str:
    """Минимальный безопасный конвертер Markdown → HTML Telegram.

    Поддержка: ``` блоки кода, `код`, **жирный**, # заголовки, списки, [ссылки](https://…).
    Всё остальное экранируется, поэтому разметка не может сломать сообщение.
    """
    out: list[str] = []
    lines = text.replace("\r\n", "\n").split("\n")
    i = 0
    while i < len(lines):
        line = lines[i]
        fence = _FENCE.match(line.strip())
        if fence:
            lang = fence.group(1)
            code: list[str] = []
            i += 1
            while i < len(lines) and not _FENCE.match(lines[i].strip()):
                code.append(lines[i])
                i += 1
            i += 1  # закрывающий ```
            body = escape("\n".join(code))
            if lang and re.fullmatch(r"[\w+#.-]{1,20}", lang):
                out.append(f'<pre><code class="language-{lang}">{body}</code></pre>')
            else:
                out.append(f"<pre>{body}</pre>")
            continue
        out.append(_inline(line))
        i += 1
    return "\n".join(out).strip()


def _inline(line: str) -> str:
    heading = _HEADING.match(line)
    if heading:
        return "<b>" + _inline_spans(heading.group(1)) + "</b>"
    bullet = _BULLET.match(line)
    if bullet:
        return bullet.group(1) + "• " + _inline_spans(bullet.group(2))
    return _inline_spans(line)


def _inline_spans(text: str) -> str:
    # 1) вынимаем инлайн-код, чтобы внутри него ничего не форматировалось
    codes: list[str] = []

    def stash(match: re.Match) -> str:
        codes.append(f"<code>{escape(match.group(1))}</code>")
        return f"\x00{len(codes) - 1}\x00"

    work = _INLINE_CODE.sub(stash, text)
    # 2) экранируем остальное, затем размечаем
    work = escape(work)
    work = _LINK.sub(lambda m: f'<a href="{html.escape(html.unescape(m.group(2)), quote=True)}">{m.group(1)}</a>', work)
    work = _BOLD.sub(r"<b>\1</b>", work)
    return re.sub(r"\x00(\d+)\x00", lambda m: codes[int(m.group(1))], work)


def to_telegram_chunks(text: str) -> list[tuple[str, str]]:
    """[(html, plain)]: HTML-версия и запасной обычный текст для каждой части."""
    result = []
    for chunk in split_markdown(text):
        # HTML может оказаться длиннее лимита из-за экранирования — тогда отправитель использует plain.
        result.append((md_to_html(chunk), chunk))
    return result
