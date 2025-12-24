import asyncio
import sqlite3

from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove,
    URLInputFile, InlineKeyboardMarkup, InlineKeyboardButton
)

# --- НАСТРОЙКИ ---
API_TOKEN = '8595168630:AAFcL909IJ_orEg6mOEU6Amj_5vOqtQvivg'

# Твой ID + можно добавить других админов
ADMIN_IDS = [5281745328]

bot = Bot(token=API_TOKEN)
dp = Dispatcher()

# ЗАМЕНИ НА СВОИ ССЫЛКИ НА КАРТИНКИ!
PROFILE_PHOTO_URL = 'https://i.imgur.com/ПРОФИЛЬ.jpg'
ADMIN_PHOTO_URL = 'https://i.imgur.com/АНКЕТА.jpg'

# --- База данных ---
conn = sqlite3.connect('bot.db', check_same_thread=False)
cursor = conn.cursor()

cursor.execute('''
    CREATE TABLE IF NOT EXISTS blocked_users (
        user_id INTEGER PRIMARY KEY,
        username TEXT,
        block_reason TEXT
    )
''')
cursor.execute('''
    CREATE TABLE IF NOT EXISTS test_attempts (
        user_id INTEGER PRIMARY KEY,
        errors_count INTEGER DEFAULT 0
    )
''')
conn.commit()

# --- Состояния ---
class TestForm(StatesGroup):
    waiting_answer = State()

class ClanForm(StatesGroup):
    name = State()
    age = State()
    about = State()

class ContactForm(StatesGroup):
    message = State()

# --- Клавиатуры ---
main_menu = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="📖 Правила клана"), KeyboardButton(text="👤 Мой профиль")],
        [KeyboardButton(text="📝 Подать заявку"), KeyboardButton(text="✉️ Связь с админами")]
    ],
    resize_keyboard=True
)

# Клавиатуры для теста
def get_test_keyboard(question: int):
    keyboards = {
        1: ReplyKeyboardMarkup(
            keyboard=[
                [KeyboardButton(text="Любить тюленей ❤️")],
                [KeyboardButton(text="Бить тюленей")],
                [KeyboardButton(text="Игнорировать тюленей")]
            ],
            resize_keyboard=True,
            one_time_keyboard=True
        ),
        2: ReplyKeyboardMarkup(
            keyboard=[
                [KeyboardButton(text="Не любить касаток")],
                [KeyboardButton(text="Любить касаток")],
                [KeyboardButton(text="Кормить касаток тюленями")]
            ],
            resize_keyboard=True,
            one_time_keyboard=True
        ),
        3: ReplyKeyboardMarkup(
            keyboard=[
                [KeyboardButton(text="Быть добрым")],
                [KeyboardButton(text="Быть злым")],
                [KeyboardButton(text="Быть хитрым")]
            ],
            resize_keyboard=True,
            one_time_keyboard=True
        )
    }
    return keyboards[question]

# Админ-панель
admin_panel_kb = InlineKeyboardMarkup(
    inline_keyboard=[
        [InlineKeyboardButton(text="🚫 Список заблокированных", callback_data="show_blocked")]
    ]
)

# --- Обработчики ---
@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    if message.chat.type != 'private':
        return

    user_id = message.from_user.id
    cursor.execute("SELECT 1 FROM blocked_users WHERE user_id = ?", (user_id,))
    if cursor.fetchone():
        await message.answer("Вы заблокированы в боте и не можете им пользоваться.")
        return

    await message.answer(
        f"Привет, {message.from_user.first_name}! 🐧\n"
        "Добро пожаловать в бот клана «Альянс»!\n"
        "Мы любим тюленей и ненавидим касаток ❤️",
        reply_markup=main_menu
    )

@dp.message(F.text == "📖 Правила клана")
async def rules(message: types.Message):
    await message.answer(
        "<b>Правила клана Альянс</b>\n\n"
        "1. Любить тюленей ❤️\n"
        "2. Не любить касаток ❌\n"
        "3. Быть добрым и уважать всех 😊",
        parse_mode="HTML"
    )

@dp.message(F.text == "👤 Мой профиль")
async def profile(message: types.Message):
    if message.chat.type != 'private':
        return
    caption = "<b>Твой профиль</b>\nСтатус: Участник клана Альянс 🐳"
    await bot.send_photo(message.chat.id, URLInputFile(PROFILE_PHOTO_URL), caption=caption, parse_mode="HTML")

@dp.message(F.text == "📝 Подать заявку")
async def apply_start(message: types.Message, state: FSMContext):
    if message.chat.type != 'private':
        return

    user_id = message.from_user.id
    cursor.execute("SELECT errors_count FROM test_attempts WHERE user_id = ?", (user_id,))
    row = cursor.fetchone()
    if row and row[0] >= 3:
        await message.answer("Вы исчерпали 3 попытки теста. Доступ к заявкам заблокирован.")
        return

    await state.update_data(question=1, errors=0)
    await message.answer(
        "❓ <b>Тест перед заявкой (1/3)</b>\n\nКакое должно быть отношение к тюленям?",
        reply_markup=get_test_keyboard(1)
    )
    await state.set_state(TestForm.waiting_answer)

async def process_test(message: types.Message, state: FSMContext):
    data = await state.get_data()
    question = data.get("question", 1)
    errors = data.get("errors", 0)

    correct = {
        1: "Любить тюленей ❤️",
        2: "Не любить касаток",
        3: "Быть добрым"
    }

    if message.text == correct[question]:
        question += 1
        if question > 3:
            # Тест пройден
            cursor.execute("DELETE FROM test_attempts WHERE user_id = ?", (message.from_user.id,))
            conn.commit()
            await message.answer("✅ Тест пройден успешно!\n\nКак вас зовут?", reply_markup=ReplyKeyboardRemove())
            await state.set_state(ClanForm.name)
            return

        await state.update_data(question=question)
        text = "Как относиться к касаткам?" if question == 2 else "Какое главное качество в клане?"
        await message.answer(f"✅ Правильно!\n\nВопрос {question}/3:\n{text}", reply_markup=get_test_keyboard(question))
    else:
        errors += 1
        await state.update_data(errors=errors)
        cursor.execute("INSERT OR REPLACE INTO test_attempts (user_id, errors_count) VALUES (?, ?)",
                       (message.from_user.id, errors))
        conn.commit()

        if errors >= 3:
            cursor.execute("INSERT OR REPLACE INTO blocked_users (user_id, username, block_reason) VALUES (?, ?, ?)",
                           (message.from_user.id, message.from_user.username or 'N/A', '3 ошибки в тесте'))
            conn.commit()
            await state.clear()
            await message.answer("❌ 3 ошибки — вы заблокированы от подачи заявок.", reply_markup=main_menu)
        else:
            await message.answer(f"❌ Неправильно! Ошибок: {errors}/3\nПовторите вопрос:", reply_markup=get_test_keyboard(question))

@dp.message(TestForm.waiting_answer)
async def test_handler(message: types.Message, state: FSMContext):
    await process_test(message, state)

# --- Анкета ---
@dp.message(ClanForm.name)
async def apply_name(message: types.Message, state: FSMContext):
    await state.update_data(name=message.text)
    await message.answer("Сколько вам лет?")

@dp.message(ClanForm.age)
async def apply_age(message: types.Message, state: FSMContext):
    await state.update_data(age=message.text)
    await message.answer("Расскажите немного о себе и своих интересах:")

@dp.message(ClanForm.about)
async def apply_about(message: types.Message, state: FSMContext):
    data = await state.get_data()
    caption = (
        f"<b>⚡️ НОВАЯ ЗАЯВКА В КЛАН</b>\n\n"
        f"Имя: {data['name']}\n"
        f"Возраст: {data['age']}\n"
        f"О себе: {message.text}\n"
        f"Пользователь: @{message.from_user.username or 'нет'} (ID: {message.from_user.id})"
    )
    for admin_id in ADMIN_IDS:
        await bot.send_photo(admin_id, URLInputFile(ADMIN_PHOTO_URL), caption=caption, parse_mode="HTML")

    await message.answer("✅ Заявка успешно отправлена лидерам клана! Ожидайте ответа.", reply_markup=main_menu)
    await state.clear()

# --- Связь с админами ---
@dp.message(F.text == "✉️ Связь с админами")
async def contact_start(message: types.Message, state: FSMContext):
    if message.chat.type != 'private':
        return
    await message.answer("Напишите сообщение для администрации:", reply_markup=ReplyKeyboardRemove())
    await state.set_state(ContactForm.message)

@dp.message(ContactForm.message)
async def contact_send(message: types.Message, state: FSMContext):
    text = (
        f"<b>📩 Сообщение от пользователя</b>\n\n"
        f"От: @{message.from_user.username or message.from_user.full_name}\n"
        f"ID: {message.from_user.id}\n\n"
        f"{message.text}"
    )
    for admin_id in ADMIN_IDS:
        await bot.send_message(admin_id, text, parse_mode="HTML")
    await message.answer("✅ Сообщение отправлено.", reply_markup=main_menu)
    await state.clear()

# --- АДМИН-ПАНЕЛЬ ---
@dp.message(Command("admin"))
async def admin_panel(message: types.Message):
    if message.from_user.id not in ADMIN_IDS:
        await message.answer("Доступ запрещён.")
        return
    await message.answer("🔑 <b>Админ-панель</b>", reply_markup=admin_panel_kb, parse_mode="HTML")

@dp.callback_query(F.data == "show_blocked")
async def show_blocked_list(callback: types.CallbackQuery):
    if callback.from_user.id not in ADMIN_IDS:
        await callback.answer("Доступ запрещён", show_alert=True)
        return

    cursor.execute("SELECT user_id, username, block_reason FROM blocked_users")
    users = cursor.fetchall()

    if not users:
        await callback.message.edit_text("📭 Список заблокированных пуст.", reply_markup=None)
        await callback.answer()
        return

    kb = InlineKeyboardMarkup(inline_keyboard=[])
    text = "<b>🚫 Заблокированные пользователи:</b>\n\n"

    for user_id, username, reason in users:
        username = username or "нет username"
        text += f"• ID: <code>{user_id}</code> | @{username}\n  Причина: {reason}\n\n"
        kb.inline_keyboard.append([
            InlineKeyboardButton(text=f"Разблокировать {user_id}", callback_data=f"unblock_{user_id}")
        ])

    await callback.message.edit_text(text, reply_markup=kb, parse_mode="HTML")
    await callback.answer()

@dp.callback_query(F.data.startswith("unblock_"))
async def unblock_handler(callback: types.CallbackQuery):
    if callback.from_user.id not in ADMIN_IDS:
        await callback.answer("Доступ запрещён", show_alert=True)
        return

    user_id = int(callback.data.split("_")[1])
    cursor.execute("DELETE FROM blocked_users WHERE user_id = ?", (user_id,))
    cursor.execute("DELETE FROM test_attempts WHERE user_id = ?", (user_id,))
    conn.commit()

    await callback.answer(f"Пользователь {user_id} разблокирован!", show_alert=True)
    # Обновляем список
    await show_blocked_list(callback)

# --- Запуск бота ---
async def main():
    print("Бот клана Альянс запущен! 🐧")
    await dp.start_polling(bot)

if __name__ == '__main__':
    asyncio.run(main())