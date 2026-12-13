"""Данные inline-кнопок (CallbackData). Значения не должны содержать «:»."""

from __future__ import annotations

from aiogram.filters.callback_data import CallbackData


class Nav(CallbackData, prefix="nav"):
    to: str  # menu | assistant | services | pricing | portfolio | about | contacts | ask | order | ai | support | settings | lang | profile


class LangCb(CallbackData, prefix="lg"):
    code: str


class SvcCb(CallbackData, prefix="sv"):
    act: str  # view | order
    id: str


class OrderCb(CallbackData, prefix="od"):
    act: str  # pick | me | skip | send | cancel
    arg: str = ""


class AiCb(CallbackData, prefix="ai"):
    act: str  # new | hist | mode | open
    arg: str = ""


class SupCb(CallbackData, prefix="su"):
    act: str  # new | my | cat | view | reply
    arg: str = ""


class LeadCb(CallbackData, prefix="ld"):
    act: str  # reply
    id: int


class SetCb(CallbackData, prefix="st"):
    act: str  # clear | clear_yes | del | del_yes


class AdmCb(CallbackData, prefix="ad"):
    sec: str  # home | stats | usr | ld | tk | sv | hs
    act: str = "ls"
    id: int = 0
    arg: str = ""
    page: int = 0
