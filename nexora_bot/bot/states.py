"""Состояния диалогов (FSM)."""

from aiogram.fsm.state import State, StatesGroup


class Order(StatesGroup):
    service = State()
    name = State()
    contact = State()
    details = State()
    confirm = State()


class AssistantQA(StatesGroup):
    asking = State()


class AIChat(StatesGroup):
    active = State()


class SupportFlow(StatesGroup):
    text = State()     # описание нового обращения (data: category)
    reply = State()    # сообщение в существующее обращение (data: ticket_id)


class LeadReplyFlow(StatesGroup):
    text = State()     # data: lead_id


class AdminReply(StatesGroup):
    text = State()     # data: kind, id


class AdminSvc(StatesGroup):
    price = State()        # data: service_id
    title = State()        # data: service_id, lang
    text = State()         # data: service_id, lang
    new_title = State()
    new_price = State()    # data: title
    new_text = State()     # data: title, price
