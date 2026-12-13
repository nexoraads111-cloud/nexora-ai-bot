"""Slovenčina."""

NAME = "Slovenčina"
FLAG = "🇸🇰"

S = {
    "welcome": (
        "🟣 <b>NEXORA AI</b>\n<i>Váš prémiový asistent webového štúdia</i>\n━━━━━━━━━━━━━━━━\n"
        "Ahoj, <b>{name}</b>! Tri nástroje v jednom botovi:\n\n"
        "🌐 <b>Asistent Nexora</b> — služby, ceny, portfólio a objednávka webu\n"
        "🤖 <b>AI chat</b> — odpovede, texty, nápady a pomoc s kódom\n"
        "🎧 <b>Podpora</b> — napíšte nám a sledujte svoje požiadavky\n\n"
        "Vyberte sekciu v menu nižšie 👇"
    ),
    "welcome_back": "🟣 <b>NEXORA AI</b>\nRadi vás opäť vidíme, <b>{name}</b>!\nVyberte sekciu nižšie 👇",
    "menu_hint": "Vyberte sekciu v menu nižšie 👇",
    "menu_assistant": "🌐 Asistent Nexora",
    "menu_ai": "🤖 AI chat",
    "menu_support": "🎧 Podpora",
    "menu_portfolio": "📁 Portfólio",
    "menu_pricing": "💰 Ceny",
    "menu_about": "ℹ️ O Nexora",
    "menu_profile": "👤 Profil",
    "menu_settings": "⚙️ Nastavenia",
    "menu_language": "🌍 Jazyk",
    "menu_help": "❓ Pomoc",
    "menu_admin": "🔐 Admin",
    "btn_menu": "🏠 Menu",
    "btn_back": "⬅️ Späť",
    "btn_cancel": "✖️ Zrušiť",
    "btn_skip": "⏭ Preskočiť",
    "cancelled": "Zrušené. Ste späť v hlavnom menu.",
    "help": (
        "❓ <b>Pomoc</b>\n━━━━━━━━━━━━━━━━\n"
        "🌐 <b>Asistent Nexora</b> — služby, ceny, portfólio, objednávka webu\n"
        "🤖 <b>AI chat</b> — inteligentný pomocník s pamäťou dialógu\n"
        "🎧 <b>Podpora</b> — vytvorte požiadavku a odpoveď dostanete tu\n\n"
        "<b>Príkazy</b>\n"
        "/start — hlavné menu\n"
        "/help — táto pomoc\n"
        "/language — zmeniť jazyk\n"
        "/profile — môj profil\n"
        "/support — podpora\n"
        "/cancel — zrušiť aktuálnu akciu"
    ),
    "lang_prompt": "🌍 <b>Jazyk</b>\nVyberte jazyk rozhrania a odpovedí AI:",
    "lang_changed": "✅ Jazyk zmenený: {language}",
    "profile": (
        "👤 <b>Môj profil</b>\n━━━━━━━━━━━━━━━━\n"
        "ID: <code>{id}</code>\nMeno: {name}\nPrezývka: {username}\nJazyk: {language}\nV bote od: {since}\n\n"
        "📝 Dopyty: <b>{leads}</b>\n🎧 Požiadavky: <b>{tickets}</b>\n🤖 Správy AI (24 h): <b>{ai}</b> / {ai_limit}"
    ),
    "settings": "⚙️ <b>Nastavenia</b>\n━━━━━━━━━━━━━━━━\nSpráva jazyka a vašich údajov.",
    "set_language": "🌍 Jazyk",
    "set_clear_ai": "🧹 Vymazať históriu AI",
    "set_delete_all": "🗑 Vymazať všetky moje údaje",
    "confirm_clear_ai": "Vymazať celú históriu vašich dialógov s AI? Nedá sa to vrátiť späť.",
    "ai_history_cleared": "✅ História dialógov s AI bola vymazaná.",
    "confirm_delete_all": (
        "⚠️ <b>Vymazať všetky vaše údaje?</b>\nProfil, dopyty, požiadavky a história AI sa natrvalo odstránia."
    ),
    "btn_yes_delete": "✅ Áno, vymazať",
    "data_deleted": "✅ Vaše údaje boli vymazané. Pošlite /start a začnite odznova.",
    "about": "ℹ️ <b>O {studio}</b>\n━━━━━━━━━━━━━━━━\n{about}\n\n✦ {highlights}\n\n📍 {location}",
    "contacts": "📞 <b>Kontakty</b>\n━━━━━━━━━━━━━━━━\n{lines}",
    "btn_site": "🌐 Web",
    "btn_telegram": "💬 Telegram",
    "error_generic": "⚠️ Niečo sa pokazilo. Skúste to znova o chvíľu.",
    "flood_warning": "⏳ Príliš veľa akcií naraz. Počkajte {seconds} s.",
    "banned": "⛔ Prístup k tomuto botovi je obmedzený.",
    "text_only": "Pošlite, prosím, textovú správu.",
    "too_long": "Správa je príliš dlhá (maximum {max} znakov).",
    "price_from": "od {price}",
    "asst_intro": (
        "🌐 <b>Asistent Nexora</b>\n━━━━━━━━━━━━━━━━\n"
        "Som virtuálny manažér {studio}. Ukážem služby a ceny, predstavím naše práce, "
        "odpoviem na otázky a prijmem objednávku webu.\n\nČo vás zaujíma?"
    ),
    "btn_services": "🛠 Služby",
    "btn_order": "📝 Objednať web",
    "btn_ask": "💬 Položiť otázku",
    "btn_portfolio": "📁 Portfólio",
    "btn_pricing": "💰 Ceny",
    "btn_contacts": "📞 Kontakty",
    "btn_about": "ℹ️ O nás",
    "services_title": "🛠 <b>Služby</b>\n━━━━━━━━━━━━━━━━\nVyberte službu a zobrazia sa podrobnosti:",
    "service_card": "🛠 <b>{title}</b>\n━━━━━━━━━━━━━━━━\n{text}\n\n{items}\n💶 <b>{price}</b>",
    "btn_order_this": "📝 Objednať",
    "no_services": "Momentálne nie sú dostupné žiadne služby.",
    "pricing": "💰 <b>Ceny</b>\n━━━━━━━━━━━━━━━━\n{lines}\n\n<i>Ide o ceny „od“. Ak chcete prebrať svoju úlohu, zanechajte dopyt alebo položte otázku.</i>",
    "portfolio": "📁 <b>Portfólio</b>\n━━━━━━━━━━━━━━━━\nSkutočné projekty so živými webmi:\n\n{lines}",
    "no_portfolio": "Portfólio je zatiaľ prázdne.",
    "ask_intro": (
        "💬 <b>Položte otázku</b>\n━━━━━━━━━━━━━━━━\n"
        "Napíšte otázku o našich službách, cenách alebo postupe práce. "
        "Ak chcete urobiť objednávku, stlačte tlačidlo nižšie.\n\n<i>Nič si nevymýšľam: ak niečo neviem, poviem to.</i>"
    ),
    "order_pick": "📝 <b>Objednávka webu</b>\n━━━━━━━━━━━━━━━━\nKrok 1 zo 4 — vyberte službu:",
    "order_name": "Krok 2 zo 4 — ako sa voláte? Napíšte svoje <b>meno</b>.",
    "order_contact": "Krok 3 zo 4 — váš <b>kontakt</b>: e-mail, telefón alebo Telegram (@username).",
    "btn_use_username": "✅ Použiť {username}",
    "order_details": "Krok 4 zo 4 — stručne opíšte projekt (nepovinné, do 1000 znakov).",
    "order_summary": (
        "📋 <b>Skontrolujte dopyt</b>\n━━━━━━━━━━━━━━━━\n"
        "Služba: <b>{service}</b>\nMeno: {name}\nKontakt: {contact}\nPodrobnosti: {details}"
    ),
    "btn_submit": "✅ Odoslať dopyt",
    "order_done": (
        "✅ <b>Dopyt #{id} odoslaný</b>\n━━━━━━━━━━━━━━━━\n"
        "Ďakujeme, {name}! Tím bol informovaný a ozve sa vám na zadaných kontaktoch."
    ),
    "order_bad_name": "Zadajte skutočné meno (2–60 znakov, bez odkazov).",
    "order_bad_contact": "Kontakt sa nepodarilo rozpoznať. Pošlite e-mail, telefónne číslo (s predvoľbou krajiny) alebo Telegram @username.",
    "order_bad_details": "Popis je príliš dlhý alebo obsahuje veľa odkazov (do 1000 znakov, do 2 odkazov). Skráťte ho, prosím.",
    "order_limit": "Dosiahli ste denný limit dopytov. Skúste neskôr alebo použite sekciu kontaktov.",
    "order_duplicate": "Tento dopyt už bol odoslaný. Ak chcete niečo doplniť, napíšte do sekcie „Podpora“.",
    "order_cancelled": "Objednávka zrušená.",
    "order_service_gone": "Táto služba už nie je dostupná. Vyberte inú.",
    "no_details": "—",
    "ai_intro": (
        "🤖 <b>AI chat</b>\n━━━━━━━━━━━━━━━━\n"
        "Pýtajte sa na čokoľvek: odpovede, pomoc s textami, nápady a kód. Pamätám si kontext aktuálneho dialógu.\n\n"
        "Vyberte zameranie alebo jednoducho napíšte správu:"
    ),
    "mode_general": "💬 Všeobecný",
    "mode_text": "✍️ Texty",
    "mode_ideas": "💡 Nápady",
    "mode_code": "💻 Kód",
    "ai_mode_set": "Režim: <b>{mode}</b>. Napíšte správu.",
    "btn_ai_new": "🆕 Nový dialóg",
    "btn_ai_history": "📜 História",
    "ai_new": "🆕 Nový dialóg sa začal. Napíšte správu.",
    "ai_history_title": "📜 <b>História dialógov</b>\n━━━━━━━━━━━━━━━━\nVyberte dialóg, v ktorom chcete pokračovať:",
    "ai_history_empty": "Zatiaľ nemáte žiadne uložené dialógy.",
    "ai_resumed": "▶️ Dialóg obnovený. Pokračujte v písaní.",
    "ai_limit_minute": "⏳ Príliš veľa požiadaviek. Skúste to o {seconds} s.",
    "ai_limit_daily": "📊 Dosiahli ste denný limit AI ({limit} správ za 24 hodín). Skúste neskôr.",
    "ai_busy": "⏳ Ešte odpovedám na vašu predchádzajúcu správu.",
    "ai_error": "⚠️ Služba AI je dočasne nedostupná. Skúste to o minútu.",
    "ai_blocked": "🚫 S touto požiadavkou nemôžem pomôcť. Skúste ju preformulovať.",
    "ai_not_configured": "🤖 Modul AI ešte nie je nastavený. Obráťte sa na administrátora.",
    "sup_intro": (
        "🎧 <b>Podpora</b>\n━━━━━━━━━━━━━━━━\n"
        "Máte problém alebo otázku k projektu? Vytvorte požiadavku — odpoveď príde priamo sem."
    ),
    "btn_sup_new": "➕ Nová požiadavka",
    "btn_sup_my": "📋 Moje požiadavky",
    "sup_pick_category": "➕ <b>Nová požiadavka</b>\nVyberte kategóriu:",
    "cat_site": "🌐 Môj web",
    "cat_order": "🧾 Objednávka a platba",
    "cat_tech": "🛠 Technický problém",
    "cat_coop": "🤝 Spolupráca",
    "cat_other": "💬 Iné",
    "sup_describe": "Opíšte problém alebo otázku jednou správou (5–2000 znakov).",
    "sup_bad_text": "Napíšte, prosím, trochu podrobnejšie: 5–2000 znakov, najviac 3 odkazy.",
    "sup_created": "✅ <b>Požiadavka #{id} vytvorená</b>\nStav: {status}\nOdpoveď príde sem, do bota.",
    "sup_limit": "Už máte {n} nevyriešených požiadaviek. Počkajte na odpovede alebo pridajte správu do existujúcej požiadavky.",
    "sup_list_title": "📋 <b>Moje požiadavky</b>\n━━━━━━━━━━━━━━━━\nVyberte požiadavku:",
    "sup_list_empty": "Zatiaľ nemáte žiadne požiadavky.",
    "sup_ticket": "🎫 <b>Požiadavka #{id}</b> — {status}\nKategória: {category}\n━━━━━━━━━━━━━━━━\n{history}",
    "who_you": "👤 Vy",
    "who_support": "🛡 Podpora",
    "btn_sup_reply": "✉️ Pridať správu",
    "sup_reply_prompt": "Napíšte správu k požiadavke #{id}:",
    "sup_reply_sent": "✅ Správa bola pridaná k požiadavke #{id}.",
    "sup_admin_reply": "💬 <b>Odpoveď na požiadavku #{id}</b>\n━━━━━━━━━━━━━━━━\n{text}",
    "sup_status_changed": "ℹ️ Požiadavka #{id}: stav sa zmenil na <b>{status}</b>.",
    "sup_not_found": "Požiadavka sa nenašla.",
    "status_open": "🟡 Otvorená",
    "status_in_progress": "🔵 V riešení",
    "status_resolved": "🟢 Vyriešená",
    "lead_admin_reply": "💬 <b>Správa k vášmu dopytu #{id}</b>\n━━━━━━━━━━━━━━━━\n{text}",
    "btn_lead_reply": "✉️ Odpovedať",
    "lead_reply_prompt": "Napíšte odpoveď k dopytu #{id}:",
    "lead_reply_sent": "✅ Správa bola odoslaná.",
    "lead_status_changed": "ℹ️ Dopyt #{id}: stav — <b>{status}</b>.",
    "lead_new": "🆕 Nový",
    "lead_in_progress": "🔵 V riešení",
    "lead_done": "🟢 Hotovo",
    "lead_cancelled": "⚪️ Zrušený",
    "adm_denied": "⛔ Prístup zamietnutý.",
    "adm_panel": (
        "🔐 <b>Panel administrátora</b>\n━━━━━━━━━━━━━━━━\n"
        "Nové dopyty: <b>{leads_new}</b>\nNevyriešené požiadavky: <b>{tickets_open}</b>\nPoužívatelia: <b>{users}</b>"
    ),
    "adm_btn_stats": "📊 Štatistika",
    "adm_btn_users": "👥 Používatelia",
    "adm_btn_leads": "📝 Dopyty",
    "adm_btn_tickets": "🎧 Požiadavky",
    "adm_btn_services": "🛠 Služby a ceny",
    "adm_btn_history": "📜 História",
    "adm_btn_refresh": "🔄 Obnoviť",
    "adm_stats": (
        "📊 <b>Štatistika</b>\n━━━━━━━━━━━━━━━━\n"
        "👥 Používatelia: <b>{users}</b> (+{users_day} za 24 h, +{users_week} za 7 dní)\n"
        "🟢 Aktívni za 24 h: <b>{active_day}</b>   ⛔ Zablokovaní: <b>{banned}</b>\n"
        "🌍 Jazyky: {languages}\n\n"
        "📝 Dopyty — {leads}\n🎧 Požiadavky — {tickets}\n"
        "🤖 Správy AI: <b>{ai_day}</b> za 24 h, <b>{ai_total}</b> celkom"
    ),
    "adm_empty": "Zatiaľ prázdne.",
    "adm_not_found": "Nenájdené.",
    "adm_page": "strana {page}/{pages}",
    "adm_users_title": "👥 <b>Používatelia</b> — {total}, {page}",
    "adm_user_card": (
        "👤 <b>Používateľ</b>\n━━━━━━━━━━━━━━━━\nID: <code>{id}</code>\nMeno: {name}\nPrezývka: {username}\n"
        "Jazyk: {language}\nPripojil sa: {since}\nPosledná návšteva: {seen}\nStav: {state}\n\n"
        "📝 Dopyty: {leads}   🎧 Požiadavky: {tickets}"
    ),
    "adm_state_ok": "aktívny",
    "adm_state_banned": "⛔ zablokovaný",
    "adm_btn_ban": "⛔ Zablokovať",
    "adm_btn_unban": "✅ Odblokovať",
    "adm_user_activity": "📜 Jeho história",
    "adm_filter_all": "Všetky",
    "adm_leads_title": "📝 <b>Dopyty</b> — {filter}: {total}, {page}",
    "adm_lead_card": (
        "📝 <b>Dopyt #{id}</b> — {status}\n━━━━━━━━━━━━━━━━\nSlužba: {service}\nMeno: {name}\n"
        "Kontakt: {contact}\nPodrobnosti: {details}\nPoužívateľ: {user}\nVytvorený: {created}\n\n{history}"
    ),
    "adm_tickets_title": "🎧 <b>Požiadavky</b> — {filter}: {total}, {page}",
    "adm_ticket_card": (
        "🎫 <b>Požiadavka #{id}</b> — {status}\n━━━━━━━━━━━━━━━━\nKategória: {category}\nPoužívateľ: {user}\n"
        "Vytvorená: {created}\n\n{history}"
    ),
    "adm_who_client": "👤 Klient",
    "adm_who_admin": "🛡 Admin",
    "adm_btn_reply": "✉️ Odpovedať",
    "adm_reply_prompt": "✉️ Napíšte odpoveď ({kind} #{id}). Bot ju odošle klientovi:",
    "adm_kind_lead": "dopyt",
    "adm_kind_ticket": "požiadavka",
    "adm_reply_sent": "✅ Odoslané klientovi.",
    "adm_reply_failed": "⚠️ Doručenie sa nepodarilo (používateľ mohol bota zablokovať). Správa je uložená v histórii.",
    "adm_status_set": "✅ Stav aktualizovaný.",
    "adm_services_title": "🛠 <b>Služby a ceny</b>\n━━━━━━━━━━━━━━━━\nVyberte službu na úpravu:",
    "adm_svc_card": "🛠 <b>{title}</b> (<code>{id}</code>)\nCena: <b>{price}</b>\nViditeľnosť: {active}\n\n{text}",
    "adm_visible": "👁 zobrazená",
    "adm_hidden": "🙈 skrytá",
    "adm_btn_price": "💶 Cena",
    "adm_btn_hide": "🙈 Skryť",
    "adm_btn_show": "👁 Zobraziť",
    "adm_btn_title": "✏️ Názov",
    "adm_btn_text": "✏️ Popis",
    "adm_btn_add": "➕ Pridať službu",
    "adm_pick_lang": "Vyberte jazyk na úpravu:",
    "adm_ask_price": "Zadajte novú cenu „od“ v eurách (celé číslo, napr. 150):",
    "adm_ask_title": "Zadajte nový názov ({language}):",
    "adm_ask_text": "Zadajte nový popis ({language}):",
    "adm_ask_new_title": "➕ Zadajte názov novej služby:",
    "adm_ask_new_price": "Zadajte cenu „od“ v eurách (celé číslo):",
    "adm_ask_new_text": "Zadajte krátky popis služby:",
    "adm_saved": "✅ Uložené.",
    "adm_invalid": "⚠️ Neplatná hodnota. Skúste znova alebo stlačte „Zrušiť“.",
    "adm_history_title": "📜 <b>Posledná aktivita</b>\n━━━━━━━━━━━━━━━━",
    "adm_user_history_title": "📜 <b>História používateľa {user}</b>\n━━━━━━━━━━━━━━━━",
    "adm_notify_lead": (
        "🆕 <b>Nový dopyt #{id}</b>\n━━━━━━━━━━━━━━━━\nSlužba: {service}\nMeno: {name}\nKontakt: {contact}\n"
        "Podrobnosti: {details}\nPoužívateľ: {user}"
    ),
    "adm_notify_ticket": "🎫 <b>Nová požiadavka #{id}</b>\n━━━━━━━━━━━━━━━━\nKategória: {category}\nPoužívateľ: {user}\n\n{text}",
    "adm_notify_msg_ticket": "💬 <b>Nová správa v požiadavke #{id}</b>\nOd: {user}\n\n{text}",
    "adm_notify_msg_lead": "💬 <b>Nová správa k dopytu #{id}</b>\nOd: {user}\n\n{text}",
    "adm_ai_alert": "⚠️ Problém s poskytovateľom AI: {error}",
}
