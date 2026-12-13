"""English."""

NAME = "English"
FLAG = "🇬🇧"

S = {
    # ── общее ──
    "welcome": (
        "🟣 <b>NEXORA AI</b>\n<i>Your premium web-studio assistant</i>\n━━━━━━━━━━━━━━━━\n"
        "Hi, <b>{name}</b>! Three tools in one bot:\n\n"
        "🌐 <b>Nexora Assistant</b> — services, prices, portfolio and website orders\n"
        "🤖 <b>AI Chat</b> — answers, texts, ideas and coding help\n"
        "🎧 <b>Customer Support</b> — contact us and track your requests\n\n"
        "Choose a section in the menu below 👇"
    ),
    "welcome_back": "🟣 <b>NEXORA AI</b>\nGood to see you again, <b>{name}</b>!\nChoose a section below 👇",
    "menu_hint": "Choose a section in the menu below 👇",
    "menu_assistant": "🌐 Nexora Assistant",
    "menu_ai": "🤖 AI Chat",
    "menu_support": "🎧 Customer Support",
    "menu_portfolio": "📁 Portfolio",
    "menu_pricing": "💰 Pricing",
    "menu_about": "ℹ️ About Nexora",
    "menu_profile": "👤 My Profile",
    "menu_settings": "⚙️ Settings",
    "menu_language": "🌍 Language",
    "menu_help": "❓ Help",
    "menu_admin": "🔐 Admin",
    "btn_menu": "🏠 Menu",
    "btn_back": "⬅️ Back",
    "btn_cancel": "✖️ Cancel",
    "btn_skip": "⏭ Skip",
    "cancelled": "Cancelled. You're back in the main menu.",
    "help": (
        "❓ <b>Help</b>\n━━━━━━━━━━━━━━━━\n"
        "🌐 <b>Nexora Assistant</b> — services, prices, portfolio, website order\n"
        "🤖 <b>AI Chat</b> — a smart assistant with dialog memory\n"
        "🎧 <b>Customer Support</b> — create a ticket and get a reply here\n\n"
        "<b>Commands</b>\n"
        "/start — main menu\n"
        "/help — this help\n"
        "/language — change language\n"
        "/profile — my profile\n"
        "/support — customer support\n"
        "/cancel — cancel the current action"
    ),
    "lang_prompt": "🌍 <b>Language</b>\nChoose the language of the interface and AI replies:",
    "lang_changed": "✅ Language changed: {language}",
    "profile": (
        "👤 <b>My profile</b>\n━━━━━━━━━━━━━━━━\n"
        "ID: <code>{id}</code>\nName: {name}\nUsername: {username}\nLanguage: {language}\nMember since: {since}\n\n"
        "📝 Requests: <b>{leads}</b>\n🎧 Tickets: <b>{tickets}</b>\n🤖 AI messages (24 h): <b>{ai}</b> / {ai_limit}"
    ),
    "settings": "⚙️ <b>Settings</b>\n━━━━━━━━━━━━━━━━\nManage the language and your data.",
    "set_language": "🌍 Language",
    "set_clear_ai": "🧹 Clear AI history",
    "set_delete_all": "🗑 Delete all my data",
    "confirm_clear_ai": "Delete all your AI chat history? This can't be undone.",
    "ai_history_cleared": "✅ Your AI chat history has been deleted.",
    "confirm_delete_all": (
        "⚠️ <b>Delete all your data?</b>\nYour profile, requests, tickets and AI history will be removed permanently."
    ),
    "btn_yes_delete": "✅ Yes, delete",
    "data_deleted": "✅ Your data has been deleted. Send /start to begin again.",
    "about": "ℹ️ <b>About {studio}</b>\n━━━━━━━━━━━━━━━━\n{about}\n\n✦ {highlights}\n\n📍 {location}",
    "contacts": "📞 <b>Contacts</b>\n━━━━━━━━━━━━━━━━\n{lines}",
    "btn_site": "🌐 Website",
    "btn_telegram": "💬 Telegram",
    "error_generic": "⚠️ Something went wrong. Please try again in a moment.",
    "flood_warning": "⏳ Too many actions at once. Please wait {seconds} seconds.",
    "banned": "⛔ Access to this bot is restricted.",
    "text_only": "Please send a text message.",
    "too_long": "The message is too long (maximum {max} characters).",
    "price_from": "from {price}",
    # ── ассистент студии ──
    "asst_intro": (
        "🌐 <b>Nexora Assistant</b>\n━━━━━━━━━━━━━━━━\n"
        "I'm the virtual manager of {studio}. I can show our services and prices, share our work, "
        "answer your questions and take a website order.\n\nWhat would you like to do?"
    ),
    "btn_services": "🛠 Services",
    "btn_order": "📝 Order a website",
    "btn_ask": "💬 Ask a question",
    "btn_portfolio": "📁 Portfolio",
    "btn_pricing": "💰 Pricing",
    "btn_contacts": "📞 Contacts",
    "btn_about": "ℹ️ About",
    "services_title": "🛠 <b>Services</b>\n━━━━━━━━━━━━━━━━\nChoose a service to see the details:",
    "service_card": "🛠 <b>{title}</b>\n━━━━━━━━━━━━━━━━\n{text}\n\n{items}\n💶 <b>{price}</b>",
    "btn_order_this": "📝 Order this",
    "no_services": "No services are available right now.",
    "pricing": "💰 <b>Pricing</b>\n━━━━━━━━━━━━━━━━\n{lines}\n\n<i>These are starting prices. To discuss your task, send a request or ask a question.</i>",
    "portfolio": "📁 <b>Portfolio</b>\n━━━━━━━━━━━━━━━━\nReal projects with live websites:\n\n{lines}",
    "no_portfolio": "The portfolio is empty for now.",
    "ask_intro": (
        "💬 <b>Ask a question</b>\n━━━━━━━━━━━━━━━━\n"
        "Write your question about our services, prices or process. "
        "To place an order, tap the button below.\n\n<i>I won't make things up: if I don't know, I'll say so.</i>"
    ),
    "order_pick": "📝 <b>Website order</b>\n━━━━━━━━━━━━━━━━\nStep 1 of 4 — choose a service:",
    "order_name": "Step 2 of 4 — what is your <b>name</b>?",
    "order_contact": "Step 3 of 4 — your <b>contact</b>: email, phone number or Telegram (@username).",
    "btn_use_username": "✅ Use {username}",
    "order_details": "Step 4 of 4 — briefly describe your project (optional, up to 1000 characters).",
    "order_summary": (
        "📋 <b>Check your request</b>\n━━━━━━━━━━━━━━━━\n"
        "Service: <b>{service}</b>\nName: {name}\nContact: {contact}\nDetails: {details}"
    ),
    "btn_submit": "✅ Send request",
    "order_done": (
        "✅ <b>Request #{id} sent</b>\n━━━━━━━━━━━━━━━━\n"
        "Thank you, {name}! The team has been notified and will contact you using the details you provided."
    ),
    "order_bad_name": "Please enter a real name (2–60 characters, no links).",
    "order_bad_contact": "I couldn't recognise the contact. Send an email, a phone number (with country code) or a Telegram @username.",
    "order_bad_details": "The description is too long or has too many links (up to 1000 characters, up to 2 links). Please shorten it.",
    "order_limit": "You've reached the daily limit of requests. Please try again later or use the contacts section.",
    "order_duplicate": "This request has already been sent. You can write to us in Customer Support if you want to add something.",
    "order_cancelled": "Order cancelled.",
    "order_service_gone": "This service is no longer available. Please choose another one.",
    "no_details": "—",
    # ── ИИ-чат ──
    "ai_intro": (
        "🤖 <b>AI Chat</b>\n━━━━━━━━━━━━━━━━\n"
        "Ask me anything: answers, writing help, ideas and code. I remember the context of the current dialog.\n\n"
        "Pick a focus or just write your message:"
    ),
    "mode_general": "💬 General",
    "mode_text": "✍️ Texts",
    "mode_ideas": "💡 Ideas",
    "mode_code": "💻 Code",
    "ai_mode_set": "Mode: <b>{mode}</b>. Write your message.",
    "btn_ai_new": "🆕 New dialog",
    "btn_ai_history": "📜 History",
    "ai_new": "🆕 New dialog started. Write your message.",
    "ai_history_title": "📜 <b>Dialog history</b>\n━━━━━━━━━━━━━━━━\nTap a dialog to continue it:",
    "ai_history_empty": "You have no saved dialogs yet.",
    "ai_resumed": "▶️ Dialog resumed. Continue writing.",
    "ai_limit_minute": "⏳ Too many requests. Please try again in {seconds} s.",
    "ai_limit_daily": "📊 You've reached the daily AI limit ({limit} messages per 24 hours). Please try again later.",
    "ai_busy": "⏳ I'm still answering your previous message.",
    "ai_error": "⚠️ The AI service is temporarily unavailable. Please try again in a minute.",
    "ai_blocked": "🚫 I can't help with this request. Try rephrasing it.",
    "ai_not_configured": "🤖 The AI module isn't configured yet. Please contact the administrator.",
    # ── поддержка ──
    "sup_intro": (
        "🎧 <b>Customer Support</b>\n━━━━━━━━━━━━━━━━\n"
        "Have a problem or a question about your project? Create a ticket — the reply will come right here."
    ),
    "btn_sup_new": "➕ New ticket",
    "btn_sup_my": "📋 My tickets",
    "sup_pick_category": "➕ <b>New ticket</b>\nChoose a category:",
    "cat_site": "🌐 My website",
    "cat_order": "🧾 Order & payment",
    "cat_tech": "🛠 Technical issue",
    "cat_coop": "🤝 Cooperation",
    "cat_other": "💬 Other",
    "sup_describe": "Describe the problem or question in one message (5–2000 characters).",
    "sup_bad_text": "Please write a bit more: 5–2000 characters, up to 3 links.",
    "sup_created": "✅ <b>Ticket #{id} created</b>\nStatus: {status}\nThe reply will come here in the bot.",
    "sup_limit": "You already have {n} unresolved tickets. Please wait for replies or add a message to an existing ticket.",
    "sup_list_title": "📋 <b>My tickets</b>\n━━━━━━━━━━━━━━━━\nChoose a ticket:",
    "sup_list_empty": "You have no tickets yet.",
    "sup_ticket": "🎫 <b>Ticket #{id}</b> — {status}\nCategory: {category}\n━━━━━━━━━━━━━━━━\n{history}",
    "who_you": "👤 You",
    "who_support": "🛡 Support",
    "btn_sup_reply": "✉️ Add a message",
    "sup_reply_prompt": "Write your message for ticket #{id}:",
    "sup_reply_sent": "✅ Your message was added to ticket #{id}.",
    "sup_admin_reply": "💬 <b>Reply to ticket #{id}</b>\n━━━━━━━━━━━━━━━━\n{text}",
    "sup_status_changed": "ℹ️ Ticket #{id}: status changed to <b>{status}</b>.",
    "sup_not_found": "Ticket not found.",
    "status_open": "🟡 Open",
    "status_in_progress": "🔵 In progress",
    "status_resolved": "🟢 Resolved",
    # ── ответы по заявкам ──
    "lead_admin_reply": "💬 <b>Message about your request #{id}</b>\n━━━━━━━━━━━━━━━━\n{text}",
    "btn_lead_reply": "✉️ Reply",
    "lead_reply_prompt": "Write your reply about request #{id}:",
    "lead_reply_sent": "✅ Your message was sent.",
    "lead_status_changed": "ℹ️ Request #{id}: status — <b>{status}</b>.",
    "lead_new": "🆕 New",
    "lead_in_progress": "🔵 In progress",
    "lead_done": "🟢 Done",
    "lead_cancelled": "⚪️ Cancelled",
    # ── админ-панель ──
    "adm_denied": "⛔ Access denied.",
    "adm_panel": (
        "🔐 <b>Admin panel</b>\n━━━━━━━━━━━━━━━━\n"
        "New requests: <b>{leads_new}</b>\nUnresolved tickets: <b>{tickets_open}</b>\nUsers: <b>{users}</b>"
    ),
    "adm_btn_stats": "📊 Statistics",
    "adm_btn_users": "👥 Users",
    "adm_btn_leads": "📝 Requests",
    "adm_btn_tickets": "🎧 Tickets",
    "adm_btn_services": "🛠 Services & prices",
    "adm_btn_history": "📜 History",
    "adm_btn_refresh": "🔄 Refresh",
    "adm_stats": (
        "📊 <b>Statistics</b>\n━━━━━━━━━━━━━━━━\n"
        "👥 Users: <b>{users}</b> (+{users_day} in 24 h, +{users_week} in 7 days)\n"
        "🟢 Active in 24 h: <b>{active_day}</b>   ⛔ Banned: <b>{banned}</b>\n"
        "🌍 Languages: {languages}\n\n"
        "📝 Requests — {leads}\n🎧 Tickets — {tickets}\n"
        "🤖 AI messages: <b>{ai_day}</b> in 24 h, <b>{ai_total}</b> total"
    ),
    "adm_empty": "Nothing here yet.",
    "adm_not_found": "Not found.",
    "adm_page": "page {page}/{pages}",
    "adm_users_title": "👥 <b>Users</b> — {total}, {page}",
    "adm_user_card": (
        "👤 <b>User</b>\n━━━━━━━━━━━━━━━━\nID: <code>{id}</code>\nName: {name}\nUsername: {username}\n"
        "Language: {language}\nJoined: {since}\nLast seen: {seen}\nStatus: {state}\n\n"
        "📝 Requests: {leads}   🎧 Tickets: {tickets}"
    ),
    "adm_state_ok": "active",
    "adm_state_banned": "⛔ banned",
    "adm_btn_ban": "⛔ Ban",
    "adm_btn_unban": "✅ Unban",
    "adm_user_activity": "📜 Their history",
    "adm_filter_all": "All",
    "adm_leads_title": "📝 <b>Requests</b> — {filter}: {total}, {page}",
    "adm_lead_card": (
        "📝 <b>Request #{id}</b> — {status}\n━━━━━━━━━━━━━━━━\nService: {service}\nName: {name}\n"
        "Contact: {contact}\nDetails: {details}\nUser: {user}\nCreated: {created}\n\n{history}"
    ),
    "adm_tickets_title": "🎧 <b>Tickets</b> — {filter}: {total}, {page}",
    "adm_ticket_card": (
        "🎫 <b>Ticket #{id}</b> — {status}\n━━━━━━━━━━━━━━━━\nCategory: {category}\nUser: {user}\n"
        "Created: {created}\n\n{history}"
    ),
    "adm_who_client": "👤 Client",
    "adm_who_admin": "🛡 Admin",
    "adm_btn_reply": "✉️ Reply",
    "adm_reply_prompt": "✉️ Write your reply for {kind} #{id}. The bot will send it to the client:",
    "adm_kind_lead": "request",
    "adm_kind_ticket": "ticket",
    "adm_reply_sent": "✅ Sent to the client.",
    "adm_reply_failed": "⚠️ Could not deliver (the user may have blocked the bot). The message is saved in the history.",
    "adm_status_set": "✅ Status updated.",
    "adm_services_title": "🛠 <b>Services & prices</b>\n━━━━━━━━━━━━━━━━\nChoose a service to edit:",
    "adm_svc_card": "🛠 <b>{title}</b> (<code>{id}</code>)\nPrice: <b>{price}</b>\nVisibility: {active}\n\n{text}",
    "adm_visible": "👁 visible",
    "adm_hidden": "🙈 hidden",
    "adm_btn_price": "💶 Price",
    "adm_btn_hide": "🙈 Hide",
    "adm_btn_show": "👁 Show",
    "adm_btn_title": "✏️ Title",
    "adm_btn_text": "✏️ Description",
    "adm_btn_add": "➕ Add service",
    "adm_pick_lang": "Choose the language to edit:",
    "adm_ask_price": "Enter the new starting price in euros (a whole number, e.g. 150):",
    "adm_ask_title": "Enter the new title ({language}):",
    "adm_ask_text": "Enter the new description ({language}):",
    "adm_ask_new_title": "➕ Enter the title of the new service:",
    "adm_ask_new_price": "Enter the starting price in euros (a whole number):",
    "adm_ask_new_text": "Enter a short description of the service:",
    "adm_saved": "✅ Saved.",
    "adm_invalid": "⚠️ Invalid value. Try again or tap Cancel.",
    "adm_history_title": "📜 <b>Recent activity</b>\n━━━━━━━━━━━━━━━━",
    "adm_user_history_title": "📜 <b>History of user {user}</b>\n━━━━━━━━━━━━━━━━",
    "adm_notify_lead": (
        "🆕 <b>New request #{id}</b>\n━━━━━━━━━━━━━━━━\nService: {service}\nName: {name}\nContact: {contact}\n"
        "Details: {details}\nUser: {user}"
    ),
    "adm_notify_ticket": "🎫 <b>New ticket #{id}</b>\n━━━━━━━━━━━━━━━━\nCategory: {category}\nUser: {user}\n\n{text}",
    "adm_notify_msg_ticket": "💬 <b>New message in ticket #{id}</b>\nFrom: {user}\n\n{text}",
    "adm_notify_msg_lead": "💬 <b>New message about request #{id}</b>\nFrom: {user}\n\n{text}",
    "adm_ai_alert": "⚠️ The AI provider is failing: {error}",
}
