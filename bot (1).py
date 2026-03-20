import logging
import sqlite3
import asyncio
from datetime import datetime, timedelta
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.client.default import DefaultBotProperties
from aiogram.utils.markdown import hbold, hlink
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, LabeledPrice, PreCheckoutQuery

# --- КОНФИГУРАЦИЯ ---
API_TOKEN = '8643008402:AAHbzKWMIYHROVONQI42eQrgnF6v4Rxg8es'
ADMIN_ID = 5127534911
COMMON_WAREHOUSE = -1003837122752
PHOTO_FILE_ID = "AgACAgIAAxkBAANLaa6jufBvMfYWVEGUibyD5op0FaoAAucUaxsWQXlJ0BENlgEmoFABAAMCAAN5AAM6BA"

logging.basicConfig(level=logging.INFO)
bot = Bot(token=API_TOKEN, default=DefaultBotProperties(parse_mode="HTML"))
dp = Dispatcher()


# --- БАЗА ДАННЫХ ---
def init_dbs():
    conn = sqlite3.connect('config.db');
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS users 
        (user_id INTEGER PRIMARY KEY, username TEXT, sub_type TEXT DEFAULT 'none', reg_date TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS ignored 
        (owner_id INTEGER, target_id INTEGER, PRIMARY KEY(owner_id, target_id))''')
    c.execute("INSERT OR IGNORE INTO settings VALUES ('trial_active', '0')")
    conn.commit();
    conn.close()

    conn = sqlite3.connect('spy_bot.db');
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS messages 
        (id INTEGER PRIMARY KEY, owner_id INTEGER, chat_id INTEGER, 
         from_user_id INTEGER, from_user_name TEXT, from_user_tag TEXT, 
         text TEXT, arch_id INTEGER, date TEXT)''')
    conn.commit();
    conn.close()


def register_owner(user_id, username):
    conn = sqlite3.connect('config.db');
    c = conn.cursor()
    clean_name = username.replace("@", "") if username else None
    c.execute("SELECT reg_date FROM users WHERE user_id = ?", (user_id,))
    if not c.fetchone():
        c.execute("INSERT INTO users (user_id, username, sub_type, reg_date) VALUES (?, ?, 'none', ?)",
                  (user_id, clean_name, datetime.now().isoformat()))
    else:
        c.execute("UPDATE users SET username = ? WHERE user_id = ?", (clean_name, user_id))
    conn.commit();
    conn.close()


def is_ignored(owner_id, target_id):
    conn = sqlite3.connect('config.db');
    c = conn.cursor()
    c.execute("SELECT 1 FROM ignored WHERE owner_id = ? AND target_id = ?", (owner_id, target_id))
    res = c.fetchone();
    conn.close()
    return True if res else False


def get_id_by_username(username):
    clean_name = username.replace("@", "")
    conn = sqlite3.connect('config.db');
    c = conn.cursor()
    c.execute("SELECT user_id FROM users WHERE username = ?", (clean_name,))
    res = c.fetchone();
    conn.close()
    return res[0] if res else None


def check_access(user_id):
    if user_id == ADMIN_ID: return True
    conn = sqlite3.connect('config.db');
    c = conn.cursor()
    c.execute("SELECT sub_type, reg_date FROM users WHERE user_id = ?", (user_id,))
    data = c.fetchone()
    if not data: conn.close(); return False
    sub_type, reg_date = data
    if sub_type in ['paid', 'free']: conn.close(); return True
    c.execute("SELECT value FROM settings WHERE key = 'trial_active'")
    if int(c.fetchone()[0]) == 0: conn.close(); return True
    conn.close()
    if reg_date:
        if datetime.now() - datetime.fromisoformat(reg_date) < timedelta(days=10): return True
    return False


def get_msg(msg_id):
    conn = sqlite3.connect('spy_bot.db');
    c = conn.cursor()
    c.execute("SELECT owner_id, from_user_id, from_user_name, from_user_tag, text, arch_id FROM messages WHERE id = ?",
              (msg_id,))
    res = c.fetchone();
    conn.close()
    return res if res else (None, None, None, None, None, None)


# --- КНОПКИ ---
def get_paywall_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🎁 Получить бесплатно", callback_data="pay_free")],
        [InlineKeyboardButton(text="💳 Картой 150₽", callback_data="pay_card")],
        [InlineKeyboardButton(text="⭐ Звездами 100", callback_data="pay_stars")]
    ])


# --- ОБРАБОТЧИКИ ---

@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    welcome = (
        "Добро пожаловать!\n"
        "🕵️‍♂️ Этот бот создан, чтобы помогать вам в переписке.\n\n"
        "Возможности бота:\n"
        "• Моментально пришлёт уведомление, если ваш собеседник изменит или удалит сообщение/фото/документ/кружок/видео/голосовое 🔔\n"
        "• Умеет скачивать файлы с блюром, такие как: фото/видео/кружки 🔞\n"
        "• Если собеседник удалит чат, то вам придет копия этого чата в документе 📁\n\n"
        "Как подключить бота — смотрите на картинке 👆\n\n"
        "Техподдержка:\n"
        "По вопросам обращаться к @ku1turnyy"
    )
    await message.answer_photo(photo=PHOTO_FILE_ID, caption=welcome)


@dp.message(Command("help"))
async def cmd_help(message: types.Message):
    help_text = (
        "📖 <b>Список доступных команд:</b>\n"
        "(Нажмите на команду, чтобы скопировать)\n\n"
        "<code>/start</code> — Инструкция и оплата\n"
        "<code>/ignore</code> @username — Добавить в игнор\n"
        "<code>/unignore</code> @username — Убрать из игнора\n"
        "<code>/ignored</code> — Ваш список игнора\n"
    )
    if message.from_user.id == ADMIN_ID:
        help_text += (
            "\n👑 <b>Админ-команды:</b>\n"
            "<code>/stats</code> — Статистика\n"
            "<code>/trial</code> — Переключить триал\n"
            "<code>/broadcast</code> текст — Рассылка\n"
            "<code>/send_trial</code> @user1 @user2 — Уведомление об окончании триала указанным пользователям\n"
            "<code>/give_sub</code> @username paid — Выдать подписку\n"
            "<code>/send</code> @username текст — Написать от бота\n"
            "<code>/pay_test</code> — Тест окна оплаты\n"
        )
    await message.answer(help_text)


@dp.message(Command("send"))
async def cmd_send(message: types.Message):
    if message.from_user.id != ADMIN_ID: return
    try:
        parts = message.text.split(maxsplit=2)
        target = parts[1];
        text_to_send = parts[2]
        user_id = int(target) if target.isdigit() else get_id_by_username(target)
        if not user_id: return await message.answer("❌ Пользователь не найден.")
        await bot.send_message(user_id, text_to_send)
        await message.answer(f"✅ Сообщение отправлено пользователю {target}")
    except:
        await message.answer("Формат: /send @username Текст или /send ID Текст")


@dp.message(Command("trial"))
async def cmd_trial(message: types.Message):
    if message.from_user.id != ADMIN_ID: return
    conn = sqlite3.connect('config.db');
    c = conn.cursor()
    c.execute("SELECT value FROM settings WHERE key = 'trial_active'")
    current = int(c.fetchone()[0])
    new_val = "1" if current == 0 else "0"
    c.execute("UPDATE settings SET value = ? WHERE key = 'trial_active'", (new_val,))
    conn.commit();
    conn.close()
    state = "ВКЛЮЧЕН (ограничение 10 дней)" if new_val == "1" else "ВЫКЛЮЧЕН (доступ всем)"
    await message.answer(f"⚙️ Режим Trial: {state}")


@dp.message(Command("pay_test"))
async def cmd_pay_test(message: types.Message):
    if message.from_user.id == ADMIN_ID:
        await message.answer(
            "⏳ Срок пробного периода истек\n\nВаш 10-дневный ознакомительный период окончен.\nЧтобы бот продолжил присылать вам уведомления об удаленных и измененных сообщениях, необходимо активировать единоразовую подписку <i>навсегда</i> или получить ее бесплатно .",
            reply_markup=get_paywall_keyboard())


@dp.message(Command("send_trial"))
async def cmd_send_trial(message: types.Message):
    if message.from_user.id != ADMIN_ID: return
    
    parts = message.text.split()[1:]
    if not parts:
        return await message.answer("Формат: /send_trial @user1 @user2 1234567")

    trial_msg = "⏳ <b>Срок пробного периода истек</b>\n\nВаш 10-дневный ознакомительный период окончен.\nЧтобы бот продолжил присылать вам уведомления об удаленных и измененных сообщениях, необходимо активировать единоразовую подписку <i>навсегда</i> или получить ее бесплатно."
    
    success_count = 0
    not_found = []

    conn = sqlite3.connect('config.db')
    c = conn.cursor()
    # Сдвигаем дату так, чтобы 10 дней гарантированно прошли
    expired_date = (datetime.now() - timedelta(days=11)).isoformat()

    for target in parts:
        user_id = int(target) if target.isdigit() else get_id_by_username(target)
        if not user_id:
            not_found.append(target)
            continue
            
        try:
            await bot.send_message(user_id, trial_msg, reply_markup=get_paywall_keyboard())
            # Принудительно отключаем триал в базе данных
            c.execute("UPDATE users SET reg_date = ? WHERE user_id = ?", (expired_date, user_id))
            success_count += 1
            await asyncio.sleep(0.05)
        except Exception:
            not_found.append(target)

    conn.commit()
    conn.close()

    report = f"✅ Уведомление об окончании триала отправлено: {success_count} пользователям."
    if not_found:
        report += f"\n❌ Не удалось отправить (не найдены или заблокировали бота): {', '.join(not_found)}"
        
    await message.answer(report)


@dp.message(Command("ignore"))
async def cmd_ignore(message: types.Message):
    try:
        target = message.text.split()[1]
        target_id = int(target) if target.isdigit() else get_id_by_username(target)
        if not target_id: return await message.answer("❌ Пользователь не найден.")
        conn = sqlite3.connect('config.db');
        c = conn.cursor()
        c.execute("INSERT OR IGNORE INTO ignored VALUES (?, ?)", (message.from_user.id, target_id))
        conn.commit();
        conn.close()
        await message.answer(f"✅ Пользователь {target} добавлен в игнор-лист.")
    except:
        await message.answer("Формат: /ignore @username")


@dp.message(Command("unignore"))
async def cmd_unignore(message: types.Message):
    try:
        target = message.text.split()[1]
        target_id = int(target) if target.isdigit() else get_id_by_username(target)
        conn = sqlite3.connect('config.db');
        c = conn.cursor()
        c.execute("DELETE FROM ignored WHERE owner_id = ? AND target_id = ?", (message.from_user.id, target_id))
        conn.commit();
        conn.close()
        await message.answer(f"✅ Пользователь {target} удален из игнор-листа.")
    except:
        await message.answer("Формат: /unignore @username")


@dp.message(Command("ignored"))
async def cmd_ignored_list(message: types.Message):
    conn = sqlite3.connect('config.db');
    c = conn.cursor()
    c.execute("SELECT target_id FROM ignored WHERE owner_id = ?", (message.from_user.id,))
    res = f = c.fetchall();
    conn.close()
    if not res: return await message.answer("Ваш список игнора пуст.")
    text = "🚫 <b>Ваш список игнора:</b>\n\n" + "\n".join([f"• <code>{r[0]}</code>" for r in res])
    await message.answer(text)


@dp.message(Command("stats"))
async def cmd_stats(message: types.Message):
    if message.from_user.id != ADMIN_ID: return
    conn_c = sqlite3.connect('config.db');
    c_c = conn_c.cursor()
    c_c.execute(
        "SELECT COUNT(*), COUNT(CASE WHEN sub_type='paid' THEN 1 END), COUNT(CASE WHEN sub_type='free' THEN 1 END), COUNT(CASE WHEN sub_type='none' THEN 1 END) FROM users")
    total_u, paid_u, free_u, none_u = c_c.fetchone()
    c_c.execute("SELECT username, sub_type, user_id, reg_date FROM users")
    users_list = c_c.fetchall()
    conn_s = sqlite3.connect('spy_bot.db');
    c_s = conn_s.cursor()
    c_s.execute("SELECT COUNT(*) FROM messages")
    total_m = c_s.fetchone()[0]
    conn_c.close();
    conn_s.close()

    text = (
        f"📊 <b>Статистика бота:</b>\nВсего пользователей: {total_u}\nОплаченных: {paid_u}\nБесплатных: {free_u}\nБез подписки: {none_u}\nВсего скопировано сообщений: {total_m}\n\n👤 <b>Список:</b>\n")

    now = datetime.now()
    for name, stype, uid, rdate in users_list:
        new_tag = ""
        if rdate:
            try:
                reg_dt = datetime.fromisoformat(rdate)
                if now - reg_dt < timedelta(days=1):
                    new_tag = " (New)"
            except:
                pass

        icon = "💰" if stype == 'paid' else "🎁" if stype == 'free' else "⏳"
        text += f"{icon} @{name or uid} — {stype}{new_tag}\n"
    await message.answer(text)


@dp.message(Command("broadcast"))
async def cmd_broadcast(message: types.Message):
    if message.from_user.id != ADMIN_ID: return
    msg_text = message.text.replace("/broadcast", "").strip()
    if not msg_text: return await message.answer("Введите текст рассылки.")
    conn = sqlite3.connect('config.db');
    c = conn.cursor()
    c.execute("SELECT user_id FROM users")
    users = c.fetchall();
    conn.close()
    count = 0
    for (uid,) in users:
        try:
            await bot.send_message(uid, msg_text);
            count += 1;
            await asyncio.sleep(0.05)
        except:
            pass
    await message.answer(f"📢 Рассылка завершена. Получили: {count} чел.")


@dp.message(Command("give_sub"))
async def cmd_give_sub(message: types.Message):
    if message.from_user.id != ADMIN_ID: return
    try:
        _, target, stype = message.text.split()
        user_id = int(target) if target.isdigit() else get_id_by_username(target)
        if not user_id: return await message.answer("❌ Пользователь не найден.")

        conn = sqlite3.connect('config.db');
        c = conn.cursor()
        c.execute("UPDATE users SET sub_type = ? WHERE user_id = ?", (stype.lower(), user_id))
        conn.commit();
        conn.close()

        await message.answer(f"✅ Пользователю {user_id} выдана подписка: {stype.upper()}")

        try:
            msg = "⭐️ <b>Поздравляем!</b>\nВам активирована подписка DeemLock навсегда. Теперь все функции бота доступны вам без ограничений."
            await bot.send_message(user_id, msg)
        except:
            pass

    except:
        await message.answer("Формат: /give_sub @username paid")


# --- ОПЛАТА И БЕСПЛАТНО ---
@dp.callback_query(F.data == "pay_free")
async def cb_pay_free(call: types.CallbackQuery):
    text = (
        "🎁 <b>Как получить подписку бесплатно:</b>\n\n"
        "1. Пригласите 2-х друзей, которые подключат бота.\n"
        "2. После подключения напишите их юзеры @ku1turnyy.\n\n"
        "<i>После проверки вам будет предоставлена бесплатная подписка навсегда.</i>"
    )
    await call.message.answer(text)


@dp.callback_query(F.data == "pay_card")
async def cb_pay_card(call: types.CallbackQuery):
    link = hlink("Переведите 150 руб (кликабельно)", "https://www.tinkoff.ru/rm/r_dWuZhAQjKX.MkJDOikPMI/5xUMi7037")
    text = f"💳 <b>Оплата по карте:</b>\n\n{link}\n\nЧек отправьте @ku1turnyy для подтверждения.\n\n<i>После проверки вам будет предоставлена подписка навсегда.</i>"
    await call.message.answer(text, disable_web_page_preview=True)


@dp.callback_query(F.data == "pay_stars")
async def cb_pay_stars(call: types.CallbackQuery):
    await bot.send_invoice(chat_id=call.from_user.id, title="Подписка навсегда",
                           description="После оплаты вам будет предоставлена подписка навсегда.", payload="lifetime",
                           provider_token="", currency="XTR", prices=[LabeledPrice(label="Оплата", amount=100)])


@dp.pre_checkout_query()
async def pre_checkout_handler(pre_checkout: PreCheckoutQuery):
    await pre_checkout.answer(ok=True)


@dp.message(F.successful_payment)
async def success_pay(message: types.Message):
    conn = sqlite3.connect('config.db');
    c = conn.cursor()
    c.execute("UPDATE users SET sub_type = 'paid' WHERE user_id = ?", (message.from_user.id,))
    conn.commit();
    conn.close()
    await message.answer("⭐️ Оплата прошла успешно! Подписка активирована.")


# --- БИЗНЕС ЛОГИКА ---
@dp.business_connection()
async def handle_conn(connection: types.BusinessConnection):
    if connection.is_enabled:
        register_owner(connection.user.id, connection.user.username)


@dp.business_message()
async def handle_new(message: types.Message):
    try:
        conn_info = await bot.get_business_connection(message.business_connection_id)
        owner_id = conn_info.user.id
        register_owner(owner_id, conn_info.user.username)
        if is_ignored(owner_id, message.from_user.id): return

        from_name = message.from_user.full_name
        from_tag = f"(@{message.from_user.username})" if message.from_user.username else ""

        if message.from_user.id == owner_id:
            dest = f"@{message.chat.username}" if message.chat.username else (message.chat.full_name or "собеседнику")
        else:
            dest = f"@{conn_info.user.username}" if conn_info.user.username else conn_info.user.full_name

        log_header = f"{from_name} {from_tag}{dest}"

        arch_id = None
        # Проверка на текст/подпись, если нет - значит медиа
        msg_text = message.text or message.caption or ""

        if not message.text:
            copy = await message.send_copy(chat_id=COMMON_WAREHOUSE)
            arch_id = copy.message_id
            await bot.send_message(COMMON_WAREHOUSE, f"{log_header}", reply_to_message_id=arch_id)
        else:
            await bot.send_message(COMMON_WAREHOUSE, f"{log_header}\n{msg_text}")

        conn = sqlite3.connect('spy_bot.db');
        c = conn.cursor()
        c.execute("INSERT OR REPLACE INTO messages VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                  (message.message_id, owner_id, message.chat.id, message.from_user.id, from_name, from_tag,
                   msg_text if msg_text else "[Медиа]", arch_id, datetime.now().isoformat()))
        conn.commit();
        conn.close()
    except:
        pass


@dp.edited_business_message()
async def handle_edit(edited_msg: types.Message):
    owner_id, from_user_id, from_name, from_tag, old_text, _ = get_msg(edited_msg.message_id)
    if owner_id and from_user_id != owner_id and check_access(owner_id):
        if is_ignored(owner_id, from_user_id): return
        new_text = edited_msg.text or edited_msg.caption or "[Медиа]"
        report = (f"👤 {hbold(from_name)} {from_tag} изменил(а) сообщение:\n\n"
                  f"<b>Было:</b>\n<blockquote>{old_text}</blockquote>\n"
                  f"<b>Стало:</b>\n<blockquote>{new_text}</blockquote>")
        try:
            await bot.send_message(owner_id, report)
        except:
            pass


@dp.deleted_business_messages()
async def handle_delete(event: types.BusinessMessagesDeleted):
    await asyncio.sleep(0.5)
    for msg_id in event.message_ids:
        owner_id, from_user_id, from_name, from_tag, text, arch_id = get_msg(msg_id)
        if owner_id and from_user_id != owner_id and check_access(owner_id):
            if is_ignored(owner_id, from_user_id): continue
            try:
                user_info = f"👤 {hbold(from_name)} {from_tag} удалил(а) сообщение:"
                if arch_id:
                    # Если есть медиа, всегда отправляем подпись, даже если text был "[Медиа]"
                    caption_text = f"{user_info}"
                    if text and text != "[Медиа]":
                        caption_text += f"\n\n<blockquote>{text}</blockquote>"

                    await bot.copy_message(chat_id=owner_id, from_chat_id=COMMON_WAREHOUSE, message_id=arch_id,
                                           caption=caption_text)
                elif text:
                    await bot.send_message(owner_id, f"{user_info}\n\n<blockquote>{text}</blockquote>")
            except:
                pass


async def main():
    init_dbs()
    await dp.start_polling(bot)


if __name__ == "__main__":
    import sys

    if sys.platform == 'win32': asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(main())