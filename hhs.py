#!/usr/bin/env python3
# gift_buy_bot.py — стиль RubUp Deals + /portalpanel для операторов
# pip install requests
# export BOT_TOKEN="..."

import os
import json
import time
import threading
import requests

BOT_TOKEN = os.getenv("BOT_TOKEN", "9030210284:AAHRlFv0KQaRKPADvZsypP14HCEjbIOeCL4")
API = f"https://api.telegram.org/bot{BOT_TOKEN}"

ADMIN_ID = 8638213137
ADMIN_USERNAME = "portalxmanager"
SUPPORT_USERNAME = "portalx_help"

DB_FILE = "bot_db.json"
GIF_FALLBACK = "https://media.tenor.com/images/5f0e6a8f8f1f8f1f8f1f8f1f8f1f8f1f/tenor.gif"

victims = {}
operators = {}
admin_state = {}
timers = {}
last_update_id = 0

EXCHANGE_DELAY = 7
STARS_DELAY = 3
REMIND_DELAY = 600


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def load_db():
    global victims, operators, last_update_id
    if os.path.exists(DB_FILE):
        try:
            with open(DB_FILE) as f:
                d = json.load(f)
            victims = {int(k): v for k, v in d.get("victims", {}).items()}
            operators = {int(k): v for k, v in d.get("operators", {}).items()}
            last_update_id = d.get("offset", 0)
        except Exception as e:
            print(f"DB load error: {e}", flush=True)


def save_db():
    try:
        tmp = DB_FILE + ".tmp"
        with open(tmp, "w") as f:
            json.dump({
                "victims": {str(k): v for k, v in victims.items()},
                "operators": {str(k): v for k, v in operators.items()},
                "offset": last_update_id,
            }, f, ensure_ascii=False, indent=1)
        os.replace(tmp, DB_FILE)
    except Exception as e:
        print(f"DB save error: {e}", flush=True)


def tg(method, **kwargs):
    for attempt in range(3):
        try:
            r = requests.post(f"{API}/{method}", json=kwargs, timeout=15)
            data = r.json()
            if data.get("ok"):
                return data
            if data.get("error_code") == 429:
                retry = data.get("parameters", {}).get("retry_after", 3)
                log(f"429 retry_after={retry}")
                time.sleep(retry)
                continue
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
        "link_preview_options": {"is_disabled": not preview},
    }
    if markup:
        payload["reply_markup"] = markup
    return tg("sendMessage", **payload)


def send_photo(chat_id, photo, caption, markup=None):
    payload = {
        "chat_id": chat_id,
        "photo": photo,
        "caption": caption,
        "parse_mode": "HTML",
    }
    if markup:
        payload["reply_markup"] = markup
    return tg("sendPhoto", **payload)


def send_gif(chat_id, gif, caption, markup=None):
    payload = {
        "chat_id": chat_id,
        "animation": gif,
        "caption": caption,
        "parse_mode": "HTML",
    }
    if markup:
        payload["reply_markup"] = markup
    return tg("sendAnimation", **payload)


def edit(chat_id, message_id, text, markup=None):
    payload = {
        "chat_id": chat_id,
        "message_id": message_id,
        "text": text,
        "parse_mode": "HTML",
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


def cancel_timer(uid):
    t = timers.pop(uid, None)
    if t:
        t.cancel()


def schedule(uid, delay, fn, *args):
    cancel_timer(uid)
    t = threading.Timer(delay, fn, args=args)
    t.daemon = True
    t.start()
    timers[uid] = t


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


def is_operator(uid):
    return uid in operators and operators[uid].get("active")


def get_buyer_name(operator_id):
    op = operators.get(operator_id)
    if op and op.get("buyer_name"):
        return op["buyer_name"]
    return f"@{ADMIN_USERNAME}"


def deal_id():
    import random, string
    return "".join(random.choices(string.hexdigits.lower(), k=8))


# ---------- ОНБОРДИНГ ----------
def victim_onboarding(uid, username):
    victims[uid] = {
        "username": username or "no_username",
        "status": "registered",
        "registered_at": time.time(),
        "op_id": ADMIN_ID,
    }
    save_db()
    log(f"Новая жертва: {uid} @{username}")
    send(ADMIN_ID,
         f"👤 Новая жертва: <code>{uid}</code> @{username or 'no_username'}",
         preview=False)
    typing(uid)
    time.sleep(0.4)
    text = (
        f"🎁 <b>Gift Market — добро пожаловать</b>\n\n"
        f"Мы — официальный маркетплейс коллекционных подарков Telegram. "
        f"Здесь вы можете продавать, обменивать и покупать подарки.\n\n"
        f"<b>Ваш аккаунт успешно зарегистрирован.</b>\n"
        f"🆔 ID: <code>{uid}</code>\n"
        f"👤 Профиль: @{username or 'no_username'}\n"
        f"📅 Дата: {time.strftime('%d.%m.%Y %H:%M')}\n"
        f"✅ Статус: Активен\n"
        f"🔐 Верификация: <b>требуется</b>\n\n"
        f"<i>Для доступа к сделкам пройдите верификацию в профиле.</i>"
    )
    markup = kb([
        [{"text": "🔄 Предложить обмен", "callback_data": "offer_trade"}],
        [{"text": "📦 Мои подарки", "callback_data": "my_gifts"}],
        [{"text": "👤 Профиль", "callback_data": "profile"}],
    ])
    send(uid, text, markup, preview=False)


# ---------- ЗАБЛОКИРОВАННЫЕ ДЕЙСТВИЯ ----------
def locked_action(cb, action_name):
    chat_id = cb["message"]["chat"]["id"]
    message_id = cb["message"]["message_id"]
    text = (
        f"🔒 <b>{action_name} временно недоступно</b>\n\n"
        f"<blockquote>Эта функция разблокируется через <b>24 часа</b> "
        f"после полной верификации аккаунта.</blockquote>\n\n"
        f"🟡 Ваш аккаунт находится на стадии проверки. "
        f"Обычно верификация занимает от 1 до 24 часов.\n\n"
        f"<i>Мы уведомим вас, как только доступ будет открыт.</i>"
    )
    markup = kb([
        [{"text": "👤 Профиль", "callback_data": "profile"}],
        [{"text": "🏠 Меню", "callback_data": "menu"}],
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
    reg_time = time.strftime(
        "%d.%m.%Y %H:%M", time.localtime(v.get("registered_at", time.time())))
    text = (
        f"👤 <b>Профиль</b>\n\n"
        f"🆔 ID: <code>{uid}</code>\n"
        f"👤 Юзернейм: @{username}\n"
        f"📅 Регистрация: {reg_time}\n"
        f"✅ Статус: Активен\n"
        f"🔐 Верификация: <b>на проверке</b>\n\n"
        f"<i>Доступ к сделкам откроется после подтверждения.</i>"
    )
    markup = kb([
        [{"text": "🔄 Предложить обмен", "callback_data": "offer_trade"}],
        [{"text": "🔙 Назад", "callback_data": "menu"}],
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
        [{"text": "👤 Профиль", "callback_data": "profile"}],
    ])
    answer_cb(cb["id"])
    edit(chat_id, message_id, text, markup)


# ---------- ЗАПРОС НА ОБМЕН (карточка как RubUp) ----------
def send_exchange_request(uid, gift_name, gift_link, price, buyer_name, op_id=None):
    op_id = op_id or ADMIN_ID
    if uid not in victims:
        victims[uid] = {"username": "no_username", "status": "active",
                        "op_id": op_id}
    victims[uid].update({
        "link": gift_link,
        "gift": gift_name,
        "price": price,
        "buyer": buyer_name,
        "op_id": op_id,
        "deal_id": deal_id(),
    })
    save_db()

    preview = gift_link or GIF_FALLBACK
    caption = (
        f"<b>Что вы предлагаете за {price}.0 ⭐️?</b>\n\n"
        f"<blockquote>Пользователь <b>{buyer_name}</b> хочет совершить с вами сделку.\n"
        f"Подтвердите, чтобы продолжить.</blockquote>"
    )
    markup = kb([
        [{"text": "✅ Принять обмен",
          "callback_data": f"exchange:{uid}:{gift_name}:{price}"}],
        [{"text": "❌ Отклонить", "callback_data": f"decline:{uid}"}],
        [{"text": "← Назад", "callback_data": "menu"}],
    ])
    typing(uid)
    try:
        if preview.endswith(".gif"):
            res = send_gif(uid, preview, caption, markup)
        else:
            res = send_photo(uid, preview, caption, markup)
    except Exception:
        res = send(uid, caption, markup, preview=False)
    victims[uid]["status"] = "exchange_sent"
    save_db()
    log(f"Запрос на обмен {uid} от {buyer_name}: {res.get('ok')}")


# ---------- ОФФЕР (карточка сделки) ----------
def send_buy_offer(uid, gift_name, gift_link, price, op_id=None):
    op_id = op_id or ADMIN_ID
    v = victims.get(uid, {})
    buyer = v.get("buyer") or get_buyer_name(op_id)
    did = v.get("deal_id") or deal_id()
    v["deal_id"] = did
    save_db()

    text = (
        f"⚖️ <b>Сделка #{did}:</b>\n\n"
        f"<blockquote>Сумма: {price}.0 ⭐️\n"
        f"Описание: {gift_name}</blockquote>\n\n"
        f"<b>Статус сделки:</b> <i>покупатель успешно оплатил, "
        f"продавец подтвердил передачу товара</i>\n\n"
        f"<b>Ожидайте проверки покупателем и подтверждения перевода "
        f"на аккаунт {buyer}. Если товар не был передан на {buyer}, "
        f"покупатель не сможет подтвердить получение, а вы не получите оплату!</b>"
    )
    markup = kb([
        [{"text": "📤 Передать", "url": f"tg://send_gift?to={op_id}"}],
        [{"text": "✅ Подтвердить передачу",
          "callback_data": f"accept:{uid}:{gift_name}:{price}:{op_id}"}],
        [{"text": "💬 Поддержка", "url": f"https://t.me/{SUPPORT_USERNAME}"}],
    ])
    typing(uid)
    res = send(uid, text, markup, preview=False)
    victims[uid]["status"] = f"offer_sent ({gift_name}, {price}⭐)"
    save_db()
    log(f"Оффер {uid}: {res.get('ok')}")

    def remind():
        vv = victims.get(uid, {})
        if vv.get("status", "").startswith("offer_sent"):
            typing(uid)
            send(uid,
                 f"⏳ <b>Напоминание по сделке #{did}</b>\n\n"
                 f"Предложение о покупке подарка <b>«{gift_name}»</b> "
                 f"за <b>{price} ⭐️</b> ещё актуально.",
                 kb([
                     [{"text": "✅ Принять",
                       "callback_data": f"accept:{uid}:{gift_name}:{price}:{op_id}"}],
                     [{"text": "❌ Отклонить", "callback_data": f"decline:{uid}"}],
                 ]), preview=False)
            log(f"Напоминание {uid}")

    schedule(uid, REMIND_DELAY, remind)


# ---------- ЗВЁЗДЫ ПЕРЕВЕДЕНЫ ----------
def send_stars_sent(uid, gift_name, price, op_id=None):
    op_id = op_id or ADMIN_ID
    v = victims.get(uid, {})
    buyer = v.get("buyer") or get_buyer_name(op_id)
    did = v.get("deal_id") or deal_id()
    text = (
        f"⚖️ <b>Сделка #{did}:</b>\n\n"
        f"<blockquote>Сумма: {price}.0 ⭐️\n"
        f"Описание: {gift_name}</blockquote>\n\n"
        f"<b>Статус сделки:</b> <i>покупатель успешно оплатил</i>\n\n"
        f"👇 <b>ПЕРЕДАВАЙТЕ ТОВАР ТОЛЬКО {buyer}!</b> 👇\n\n"
        f"❗ <b>{buyer}</b> ❗\n\n"
        f"<i>В противном случае покупатель не сможет подтвердить получение "
        f"товара, а вы не сможете получить оплату. Рекомендуем записывать "
        f"экран во время передачи товара, чтобы поддержка могла лучше "
        f"разобраться в ситуации при необходимости.</i>"
    )
    markup = kb([
        [{"text": "🎁 Передать", "url": f"tg://send_gift?to={op_id}"}],
        [{"text": "✅ Подтвердить передачу",
          "callback_data": f"confirm:{uid}:{gift_name}:{price}:{op_id}"}],
        [{"text": "💬 Поддержка", "url": f"https://t.me/{SUPPORT_USERNAME}"}],
    ])
    typing(uid)
    res = send(uid, text, markup, preview=False)
    v["status"] = f"stars_sent ({gift_name}, {price}⭐)"
    save_db()
    log(f"Звёзды {uid}: {res.get('ok')}")


# ---------- АДМИНКА ОПЕРАТОРА /portalpanel ----------
def portal_panel(chat_id, op_id):
    if not (op_id == ADMIN_ID or is_operator(op_id)):
        send(chat_id, "❌ Нет доступа. Попроси владельца выдать права.")
        return
    markup = kb([
        [{"text": "📨 Отправить запрос", "callback_data": f"send_request:{op_id}"}],
        [{"text": "📋 Мои жертвы", "callback_data": f"list_victims:{op_id}"}],
        [{"text": "📊 Статистика", "callback_data": f"stats:{op_id}"}],
    ])
    send(chat_id,
         f"🔧 <b>Панель оператора</b>\n\n"
         f"<i>Твои запросы уходят жертвам, привязанным к тебе.</i>\n"
         f"<i>Покупатель: {get_buyer_name(op_id)}</i>",
         markup, preview=False)


def handle_portal_text(chat_id, text):
    st = admin_state.get(chat_id)
    if not st:
        return
    op_id = st.get("op_id", ADMIN_ID)
    step = st["step"]

    if step == "choose_user":
        if text == "all":
            st["data"]["target"] = "all"
        elif text.isdigit() and int(text) in victims:
            st["data"]["target"] = int(text)
        else:
            send(chat_id, "❌ Введи <code>user_id</code> или <code>all</code>.")
            return
        st["step"] = "gift_link"
        send(chat_id, "Введи <b>ссылку на подарок</b> (t.me/nft/...):")
    elif step == "gift_link":
        if "t.me/nft/" not in text:
            send(chat_id, "❌ Нужна ссылка вида <code>t.me/nft/...</code>")
            return
        if not text.startswith("http"):
            text = "https://" + text
        st["data"]["link"] = text
        st["step"] = "gift_name"
        send(chat_id, "Введи <b>название подарка</b>:")
    elif step == "gift_name":
        st["data"]["gift"] = text
        st["step"] = "gift_price"
        send(chat_id, "Введи <b>сумму в звёздах</b>:")
    elif step == "gift_price":
        if not text.isdigit():
            send(chat_id, "❌ Введи число.")
            return
        st["data"]["price"] = int(text)
        st["step"] = "buyer_name"
        send(chat_id,
             f"Введи <b>ник покупателя</b> (видно в оффере), например "
             f"<code>{get_buyer_name(op_id)}</code>:")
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
             f"Напиши <code>да</code> или <code>нет</code>.")
    elif step == "confirm":
        if text.lower() not in ("да", "нет"):
            send(chat_id, "Напиши да или нет.")
            return
        d = st["data"]
        del admin_state[chat_id]
        if text.lower() == "нет":
            send(chat_id, "❌ Отменено.")
            return
        targets = list(victims.keys()) if d["target"] == "all" else [d["target"]]
        for uid in targets:
            if uid in victims:
                victims[uid]["buyer"] = d["buyer"]
                victims[uid]["op_id"] = op_id
            send_exchange_request(uid, d["gift"], d["link"], d["price"],
                                  d["buyer"], op_id=op_id)
        send(chat_id, f"✅ Запрос отправлен <b>{len(targets)}</b> жертвам.")


def handle_callback(cb):
    data = cb.get("data", "")
    user_id = cb["from"]["id"]
    msg = cb.get("message", {})
    chat_id = msg.get("chat", {}).get("id")
    message_id = msg.get("message_id")

    if data.startswith("send_request:") or data.startswith("list_victims:") or data.startswith("stats:"):
        parts = data.split(":", 1)
        op_id = int(parts[1])
        if op_id != user_id:
            return answer_cb(cb["id"])
        if data.startswith("send_request:"):
            admin_state[user_id] = {"step": "choose_user", "data": {}, "op_id": op_id}
            edit(chat_id, message_id, "Введи <b>user_id</b> жертвы или <code>all</code>:")
            return answer_cb(cb["id"])
        if data.startswith("list_victims:"):
            mine = {u: v for u, v in victims.items() if v.get("op_id") == op_id}
            if not mine:
                edit(chat_id, message_id, "Жертв пока нет.")
            else:
                txt = "📋 <b>Твои жертвы:</b>\n\n"
                for u, v in mine.items():
                    txt += f"• <code>{u}</code> @{v['username']} — {v['status']}\n"
                edit(chat_id, message_id, txt)
            return answer_cb(cb["id"])
        if data.startswith("stats:"):
            mine = {u: v for u, v in victims.items() if v.get("op_id") == op_id}
            edit(chat_id, message_id, f"📊 Всего твоих жертв: {len(mine)}")
            return answer_cb(cb["id"])

    if data == "offer_trade":
        locked_action(cb, "Предложить обмен")
    elif data == "my_gifts":
        locked_action(cb, "Мои подарки")
    elif data == "profile":
        show_profile(cb)
    elif data == "menu":
        show_menu(cb)

    elif data.startswith("exchange:"):
        parts = data.split(":", 3)
        if len(parts) < 4:
            return answer_cb(cb["id"])
        _, uid_s, gift_name, price_s = parts
        try:
            uid, price = int(uid_s), int(price_s)
        except ValueError:
            return answer_cb(cb["id"])
        if user_id != uid:
            return answer_cb(cb["id"], "Это не твой запрос")
        cancel_timer(uid)
        edit(chat_id, message_id,
             "✅ Вы приняли запрос на обмен.\nОжидайте детали...")
        answer_cb(cb["id"], "Принято")
        link = victims.get(uid, {}).get("link", "")
        op_id = victims.get(uid, {}).get("op_id", ADMIN_ID)
        threading.Timer(EXCHANGE_DELAY, send_buy_offer,
                        args=(uid, gift_name, link, price, op_id)).start()

    elif data.startswith("accept:"):
        parts = data.split(":")
        if len(parts) < 5:
            return answer_cb(cb["id"])
        _, uid_s, gift_name, price_s, op_s = parts
        try:
            uid, price, op_id = int(uid_s), int(price_s), int(op_s)
        except ValueError:
            return answer_cb(cb["id"])
        if user_id != uid:
            return answer_cb(cb["id"], "Это не твой запрос")
        cancel_timer(uid)
        edit(chat_id, message_id,
             "✅ Вы приняли запрос.\nОжидайте перевод звёзд...")
        answer_cb(cb["id"], "Принято")
        threading.Timer(STARS_DELAY, send_stars_sent,
                        args=(uid, gift_name, price, op_id)).start()

    elif data.startswith("confirm:"):
        parts = data.split(":")
        if len(parts) < 5:
            return answer_cb(cb["id"])
        _, uid_s, gift_name, price_s, op_s = parts
        try:
            uid, op_id = int(uid_s), int(op_s)
        except ValueError:
            return answer_cb(cb["id"])
        if user_id != uid:
            return answer_cb(cb["id"])
