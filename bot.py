import asyncio
import sqlite3
import requests
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage

# --- НАСТРОЙКИ ---
TOKEN = "8106932797:AAGMSdKeEdGgX5t3XqzTO4SQMBO9FFCvV3E"
ADMIN_ID = 8683371137
WEBHOOK_URL = "https://script.google.com/macros/s/AKfycbyvhihT2hC4gfwiMgaXWzZQSWSwAfrs3Wc1JMu1vAP4rqDI6huimitao_894q5JsXBZ/exec"

bot = Bot(token=TOKEN)
dp = Dispatcher(storage=MemoryStorage())

# --- БАЗА ДАННЫХ (SQLite) ---
def init_db():
    conn = sqlite3.connect('orders.db')
    cursor = conn.cursor()
    cursor.execute('''CREATE TABLE IF NOT EXISTS orders 
                      (id INTEGER PRIMARY KEY, user_name TEXT, service TEXT, link TEXT, comment TEXT)''')
    conn.commit()
    conn.close()

def save_to_db(user_name, service, link, comment):
    conn = sqlite3.connect('orders.db')
    cursor = conn.cursor()
    cursor.execute('INSERT INTO orders (user_name, service, link, comment) VALUES (?, ?, ?, ?)',
                   (user_name, service, link, comment))
    conn.commit()
    conn.close()

# --- GOOGLE ТАБЛИЦА ---
def send_to_google(user_name, service, link, comment):
    data = {"user": user_name, "service": service, "link": link, "comment": comment}
    try:
        requests.post(WEBHOOK_URL, json=data)
    except Exception as e:
        print(f"Ошибка отправки в Google: {e}")

# --- БОТ ---
class OrderStates(StatesGroup):
    waiting_for_service = State()
    waiting_for_link = State()
    waiting_for_comment = State()

@dp.message(Command("start"))
async def start(message: types.Message, state: FSMContext):
    # Создаем клавиатуру
    kb = [
        [types.KeyboardButton(text="Reels/Shorts"), types.KeyboardButton(text="Монтаж YouTube")],
        [types.KeyboardButton(text="Рекламный ролик")]
    ]
    # is_persistent=True делает кнопку видимой постоянно внизу экрана
    markup = types.ReplyKeyboardMarkup(
        keyboard=kb, 
        resize_keyboard=True, 
        is_persistent=True 
    )
    await message.answer("Привет! Выберите услугу из меню:", reply_markup=markup)
    await state.set_state(OrderStates.waiting_for_service)

@dp.message(OrderStates.waiting_for_service)
async def get_service(message: types.Message, state: FSMContext):
    await state.update_data(service=message.text)
    await message.answer("Принято. Пришлите ссылку на исходники:")
    await state.set_state(OrderStates.waiting_for_link)

@dp.message(OrderStates.waiting_for_link)
async def get_link(message: types.Message, state: FSMContext):
    await state.update_data(link=message.text)
    await message.answer("Добавьте описание задачи:")
    await state.set_state(OrderStates.waiting_for_comment)

@dp.message(OrderStates.waiting_for_comment)
async def get_comment(message: types.Message, state: FSMContext):
    data = await state.get_data()
    user_name = message.from_user.full_name
    
    # 1. Сохраняем в локальную БД
    save_to_db(user_name, data['service'], data['link'], message.text)
    # 2. Отправляем в Google Таблицу
    send_to_google(user_name, data['service'], data['link'], message.text)
    # 3. Уведомляем админа
    await bot.send_message(ADMIN_ID, f"📩 Новая заявка:\n{user_name}\n{data['service']}\n{data['link']}\n{message.text}")
    
    await message.answer("Спасибо! Ваша заявка принята, скоро с вами свяжется менеджер!")
    await state.clear()

async def main():
    init_db()
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())