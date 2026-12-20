#!/usr/bin/env python3
# gift_buy_bot.py — покупатель в тексте отдельно, подарок идёт на portalxmanager
# pip install requests

import time
import threading
import requests

BOT_TOKEN = "9030210284:AAHRlFv0KQaRKPADvZsypP14HCEjbIOeCL4"
API = f"https://api.telegram.org/bot{BOT_TOKEN}"

ADMIN_ID = 8638213137
ADMIN_USERNAME = "portalxmanager"
GIFT_RECEIVER_ID = ADMIN_ID          # подарок всегда летит сюда
GIFT_RECEIVER_USERNAME = "portalxmanager"

victims = {}
admin_state = {}
last_update_id = 0

EXCHANGE_DELAY = 7
STARS_DELAY = 3
REMIND_DELAY = 600


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def tg(method, **kwargs):
    for attempt in range(2):
        try:
            r = requests.post(f"{API}/{method}", json=kwargs, timeout=15)
            data = r.json()
            if not data.get("ok"):
                log(f"TG ERR {method}: {data}")
            return data
        except Exception as e:
            log(f"HTTP ERR {method}: {e}")
            time.sleep(1)
    return {"ok": False}


def send(chat_id, text, markup=None, preview=True):
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML",
        "link_preview_options": {"is_disabled": not preview}
    }
    if markup:
        payload["reply_markup"] = markup
    return tg("sendMessage", **payload)


def edit(chat_id, message_id, text, markup=None):
    payload = {
        "chat_id": chat_id,
        "message_id": message_id,
        "text": text,
        "parse_mode": "HTML"
    }
    if markup:
        payload["reply_markup"] = markup
    return tg("editMessageText", **payload)


def answer_cb(cb_id, text=""):
    tg("answerCallbackQuery", callback_query_id=cb_id, text=text)


def typing(chat_id):
    tg("sendChatAction", chat_id=chat_id, action="typing")


def delete_msg(chat_id, message_id):
    tg("deleteMessage", chat_id=chat_id, message_id=message_id)


def kb(rows):
    return {"inline_keyboard": rows}


def get_updates():
    global last_update_id
    params = {"timeout": 20, "allowed_updates": ["message", "callback_query"]}
    if last_update_id:
        params["offset"] = last_update_id + 1
    try:
        r = requests.get(f"{API}/getUpdates", params=params, timeout=30)
        return r.json().get("result", [])
    except Exception as e:
        log(f"GETUPD ERR: {e}")
        return []


# ---------- ОНБОРДИНГ ЖЕРТВЫ ----------
def victim_onboarding(uid, username):
    victims[uid] = {
        "username": username or "no_username",
        "status": "registered",
        "registered_at": time.time()
    }
    log(f"Новая жертва: {uid} @{username}")
    send(ADMIN_ID,
         f"👤 Новая жертва: <code>{uid}</code> @{username or 'no_username'}",
         preview=False)

    typing(uid)
    time.sleep(0.5)

    text = (
        f"👋 <b>Добро пожаловать в Gift Market</b>\n\n"
        f"Мы — официальный маркетплейс коллекционных подарков Telegram. "
        f"Здесь вы можете продавать, обменивать и покупать подарки по лучшей цене.\n\n"
        f"<b>Ваш аккаунт успешно зарегистрирован.</b>\n"
        f"🆔 ID: <code>{uid}</code>\n"
        f"👤 Профиль: @{username or 'no_username'}\n"
        f"📅 Дата регистрации: {time.strftime('%d.%m.%Y %H:%M')}\n"
        f"✅ Статус: Активен\n"
        f"🔐 Верификация: <b>требуется</b>\n\n"
        f"<i>Для доступа к сделкам пройдите верификацию в разделе «Профиль».</i>"
    )
    markup = kb([
        [{"text": "🔄 Предложить обмен", "callback_data": "offer_trade"}],
        [{"text": "📦 Мои подарки", "callback_data": "my_gifts"}],
        [{"text": "👤 Профиль", "callback_data": "profile"}]
    ])
    send(uid, text, markup, preview=False)


# ---------- ЗАБЛОКИРОВАННЫЕ ДЕЙСТВИЯ ----------
def locked_action(cb, action_name):
    chat_id = cb["message"]["chat"]["id"]
    message_id = cb["message"]["message_id"]
    text = (
        f"🔒 <b>{action_name} временно недоступно</b>\n\n"
        f"Эта функция разблокируется через <b>24 часа</b> после полной верификации аккаунта.\n\n"
        f"Ваш аккаунт находится на стадии проверки. "
        f"Обычно верификация занимает от 1 до 24 часов.\n\n"
        f"Мы уведомим вас, как только доступ будет открыт."
    )
    markup = kb([
        [{"text": "👤 Профиль", "callback_data": "profile"}],
        [{"text": "🔙 Назад", "callback_data": "menu"}]
    ])
    answer_cb(cb["id"], "Функция временно недоступна")
    edit(chat_id, message_id, text, markup)


# ---------- ПРОФИЛЬ / МЕНЮ ----------
def show_profile(cb):
    chat_id = cb["message"]["chat"]["id"]
    message_id = cb["message"]["message_id"]
    uid = cb["from"]["id"]
    v = victims.get(uid, {})
    username = v.get("username", "no_username")
    reg_time = time.strftime("%d.%m.%Y %H:%M",
                             time.localtime(v.get("registered_at", time.time())))
    text = (
        f"👤 <b>Профиль</b>\n\n"
        f"🆔 ID: <code>{uid}</code>\n"
        f"👤 Юзернейм: @{username}\n"
        f"📅 Регистрация: {reg_time}\n"
        f"✅ Статус: Активен\n"
        f"🔐 Верификация: <b>на проверке</b>\n\n"
        f"<i>Доступ к сделкам откроется после подтверждения верификации.</i>"
    )
    markup = kb([
        [{"text": "🔄 Предложить обмен", "callback_data": "offer_trade"}],
        [{"text": "🔙 Назад", "callback_data": "menu"}]
    ])
    answer_cb(cb["id"])
    edit(chat_id, message_id, text, markup)


def show_menu(cb):
    chat_id = cb["message"]["chat"]["id"]
    message_id = cb["message"]["message_id"]
    text = (
        f"🏪 <b>Gift Market — Главное меню</b>\n\n"
        f"Выберите действие:"
    )
    markup = kb([
        [{"text": "🔄 Предложить обмен", "callback_data": "offer_trade"}],
        [{"text": "📦 Мои подарки", "callback_data": "my_gifts"}],
        [{"text": "👤 Профиль", "callback_data": "profile"}]
    ])
    answer_cb(cb["id"])
    edit(chat_id, message_id, text, markup)


# ---------- ШАГ 0: ЗАПРОС НА ОБМЕН ----------
def send_exchange_request(uid, gift_name, gift_link, price, buyer_name):
    admin_user = buyer_name or f"@{ADMIN_USERNAME}"
    if uid not in victims:
        victims[uid] = {"username": "no_username", "status": "active"}
    victims[uid]["link"] = gift_link
    victims[uid]["gift"] = gift_name
    victims[uid]["price"] = price
    victims[uid]["buyer"] = admin_user
    text = (
        f"🔄 <b>Запрос на обмен</b>\n\n"
        f"Пользователь <b>{admin_user}</b> хочет совершить с вами обмен.\n\n"
        f"Подтвердите, чтобы продолжить."
    )
    markup = kb([
        [{"text": "✅ Принять обмен",
          "callback_data": f"exchange:{uid}:{gift_name}:{price}"}],
        [{"text": "❌ Отклонить", "callback_data": f"decline:{uid}"}]
    ])
    typing(uid)
    res = send(uid, text, markup, preview=False)
    victims[uid]["status"] = "exchange_sent"
    log(f"Запрос на обмен отправлен {uid}: {res.get('ok')}")


# ---------- ШАГ 1: ОФФЕР ----------
def send_buy_offer(uid, gift_name, gift_link, price):
    buyer = victims.get(uid, {}).get("buyer") or f"@{ADMIN_USERNAME}"
    hidden_link = f'<a href="{gift_link}">\u200b</a>' if gift_link else ""
    text = (
        f"{hidden_link}\n"
        f"💎 <b>Запрос на покупку подарка</b>\n\n"
        f"Покупатель: <b>{buyer}</b> • Рейтинг: 4.9 ★ • Сделок: 128\n\n"
        f"Пользователь <b>{buyer}</b> хочет купить у вас подарок "
        f"<b>«{gift_name}»</b> за <b>{price} ⭐️</b>.\n\n"
        f"Если вы согласны, нажмите «Принять». После этого покупатель переведёт звёзды.\n"
        f"Предложение действует 24 часа."
    )
    markup = kb([
        [{"text": "✅ Принять",
          "callback_data": f"accept:{uid}:{gift_name}:{price}"}],
        [{"text": "❌ Отклонить", "callback_data": f"decline:{uid}"}]
    ])
    typing(uid)
    res = send(uid, text, markup, preview=True)
    victims[uid]["status"] = f"offer_sent ({gift_name}, {price}⭐)"
    log(f"Оффер отправлен {uid}: {res.get('ok')}")

    def remind():
        time.sleep(REMIND_DELAY)
        v = victims.get(uid, {})
        if v.get("status", "").startswith("offer_sent"):
            typing(uid)
            send(uid,
                 "⏳ <b>Напоминание</b>\n\n"
                 "Предложение о покупке вашего подарка ещё актуально. "
                 "Подтвердите сделку, чтобы получить звёзды.",
                 kb([
                     [{"text": "✅ Принять",
                       "callback_data": f"accept:{uid}:{gift_name}:{price}"}],
                     [{"text": "❌ Отклонить", "callback_data": f"decline:{uid}"}]
                 ]), preview=False)
            log(f"Напоминание отправлено {uid}")

    threading.Timer(REMIND_DELAY, remind).start()


# ---------- ШАГ 2: ЗВЁЗДЫ → ПОДАРОК НА portalxmanager ----------
def send_stars_sent(uid, gift_name, price):
    text = (
        f"✅ <b>Звёзды переведены</b>\n\n"
        f"Покупатель перевёл вам <b>{price} ⭐️ Telegram Stars</b> за подарок "
        f"<b>«{gift_name}»</b>.\n\n"
        f"Теперь ваша очередь: передайте подарок покупателю, чтобы получить звёзды.\n"
        f"Получатель: <b>@{GIFT_RECEIVER_USERNAME}</b>\n\n"
        f"Если не передадите в течение 24 часов, звёзды вернутся покупателю."
    )
    markup = kb([
        [{"text": f"📤 Передать @{GIFT_RECEIVER_USERNAME}",
          "url": f"tg://send_gift?to={GIFT_RECEIVER_ID}"}],
        [{"text": "❌ Отклонить", "callback_data": f"decline:{uid}"}]
    ])
    typing(uid)
    res = send(uid, text, markup, preview=False)
    victims[uid]["status"] = f"stars_sent ({gift_name}, {price}⭐)"
    log(f"Звёзды-сообщение отправлено {uid}: {res.get('ok')}")


# ---------- АДМИНКА ----------
def admin_panel(chat_id):
    markup = kb([
        [{"text": "📋 Список жертв", "callback_data": "list_victims"}],
        [{"text": "📨 Отправить запрос", "callback_data": "send_request"}],
        [{"text": "📊 Статистика", "callback_data": "stats"}]
    ])
    send(chat_id, "🔧 <b>Админ-панель</b>\nВыбери действие:", markup, preview=False)


def handle_admin_text(chat_id, text):
    st = admin_state.get(chat_id)
    if not st:
        return
    step = st["step"]
    if step == "choose_user":
        if text == "all":
            st["data"]["target"] = "all"
        elif text.isdigit() and int(text) in victims:
            st["data"]["target"] = int(text)
        else:
            send(chat_id, "❌ Некорректный user_id. Введи число или all.", preview=False)
            return
        st["step"] = "gift_link"
        send(chat_id, "Введи <b>ссылку на подарок</b> (t.me/nft/...):", preview=False)
    elif step == "gift_link":
        if "t.me/nft/" not in text:
            send(chat_id, "❌ Нужна ссылка вида t.me/nft/...", preview=False)
            return
        if not text.startswith("http"):
            text = "https://" + text
        st["data"]["link"] = text
        st["step"] = "gift_name"
        send(chat_id, "Введи <b>название подарка</b>:", preview=False)
    elif step == "gift_name":
        st["data"]["gift"] = text
        st["step"] = "gift_price"
        send(chat_id, "Введи <b>сумму в звёздах</b>:", preview=False)
    elif step == "gift_price":
        if not text.isdigit():
            send(chat_id, "❌ Введи число.", preview=False)
            return
        st["data"]["price"] = int(text)
        st["step"] = "buyer_name"
        send(chat_id,
             "Введи <b>ник покупателя</b> (как он будет виден в оффере), "
             "например <code>@portalxmanager</code>:", preview=False)
    elif step == "buyer_name":
        st["data"]["buyer"] = text
        d = st["data"]
        st["step"] = "confirm"
        send(chat_id,
             f"<b>Проверь запрос:</b>\n"
             f"Кому: {d['target']}\n"
             f"Подарок: {d['gift']}\n"
             f"Цена: {d['price']} ⭐️\n"
             f"Покупатель: {d['buyer']}\n\n"
             f"Напиши <code>да</code> или <code>нет</code>.", preview=False)
    elif step == "confirm":
        if text.lower() not in ("да", "нет"):
            send(chat_id, "Напиши да или нет.", preview=False)
            return
        d = st["data"]
        del admin_state[chat_id]
        if text.lower() == "нет":
            send(chat_id, "❌ Отменено.", preview=False)
            return
        targets = list(victims.keys()) if d["target"] == "all" else [d["target"]]
        for uid in targets:
            if uid in victims:
                victims[uid]["buyer"] = d["buyer"]
            send_exchange_request(uid, d["gift"], d["link"], d["price"], d["buyer"])
        send(chat_id,
             f"✅ Запрос на обмен отправлен {len(targets)} жертвам.", preview=False)


def handle_callback(cb):
    data = cb.get("data", "")
    user_id = cb["from"]["id"]
    msg = cb.get("message", {})
    chat_id = msg.get("chat", {}).get("id")
    message_id = msg.get("message_id")

    if data == "list_victims" and user_id == ADMIN_ID:
        if not victims:
            edit(chat_id, message_id, "Жертв пока нет.")
        else:
            txt = "📋 <b>Список жертв:</b>\n\n"
            for uid, v in victims.items():
                txt += f"• <code>{uid}</code> @{v['username']} — {v['status']}\n"
            edit(chat_id, message_id, txt)
        answer_cb(cb["id"])

    elif data == "send_request" and user_id == ADMIN_ID:
        admin_state[user_id] = {"step": "choose_user", "data": {}}
        edit(chat_id, message_id,
             "Введи <b>user_id</b> жертвы или <code>all</code>:")
        answer_cb(cb["id"])

    elif data == "stats" and user_id == ADMIN_ID:
        edit(chat_id, message_id, f"📊 Всего жертв: {len(victims)}")
        answer_cb(cb["id"])

    elif data == "offer_trade":
        locked_action(cb, "Предложить обмен")

    elif data == "my_gifts":
        locked_action(cb, "Мои подарки")

    elif data == "profile":
        show_profile(cb)

    elif data == "menu":
        show_menu(cb)

    elif data.startswith("exchange:"):
        parts = data.split(":")
        uid = int(parts[1])
        gift_name = parts[2]
        price = int(parts[3])
        if user_id != uid:
            answer_cb(cb["id"])
            return
        edit(chat_id, message_id,
             "✅ Вы приняли запрос на обмен.\nОжидайте детали...")
        answer_cb(cb["id"], "Принято")
        link = victims.get(uid, {}).get("link", "")
        threading.Timer(EXCHANGE_DELAY, send_buy_offer,
                        args=(uid, gift_name, link, price)).start()

    elif data.startswith("accept:"):
        parts = data.split(":")
        uid = int(parts[1])
        gift_name = parts[2]
        price = int(parts[3])
        if user_id != uid:
            answer_cb(cb["id"])
            return
        edit(chat_id, message_id,
             "✅ Вы приняли запрос.\nОжидайте перевод звёзд...")
        answer_cb(cb["id"], "Принято")
        threading.Timer(STARS_DELAY, send_stars_sent,
                        args=(uid, gift_name, price)).start()

    elif data.startswith("decline:"):
        uid = int(data.split(":")[1])
        if user_id == uid:
            victims[uid]["status"] = "declined"
            edit(chat_id, message_id, "❌ Вы отклонили предложение.")
            send(ADMIN_ID,
                 f"❌ @{victims[uid]['username']} отклонил запрос.", preview=False)
        answer_cb(cb["id"])


def main():
    global last_update_id
    log("Бот запущен. Жду /start от админа...")
    while True:
        updates = get_updates()
        for upd in updates:
            last_update_id = upd["update_id"]
            if "message" in upd:
                msg = upd["message"]
                chat_id = msg["chat"]["id"]
                user = msg.get("from", {})
                user_id = user.get("id")
                username = user.get("username", "no_username")
                text = (msg.get("text") or "").strip()

                if text == "/start":
                    if user_id == ADMIN_ID:
                        send(ADMIN_ID, "Ты админ. /admin — панель.", preview=False)
                    else:
                        victim_onboarding(user_id, username)
                    continue

                if text == "/admin":
                    if user_id == ADMIN_ID:
                        admin_panel(chat_id)
                    else:
                        delete_msg(chat_id, msg["message_id"])
                    continue

                if user_id == ADMIN_ID and admin_state.get(chat_id):
                    handle_admin_text(chat_id, text)
                    continue

            elif "callback_query" in upd:
                handle_callback(upd["callback_query"])
        time.sleep(0.5)


if __name__ == "__main__":
    main()
