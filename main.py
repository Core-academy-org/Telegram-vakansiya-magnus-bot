import asyncio
import logging
import sqlite3
from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import CommandStart, Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton

# ==================== SOZLAMALAR ====================
BOT_TOKEN = "8994949816:AAGMh95Rv1W6QkGmXq6BYnV_7IRMSaXuM_U"

# Logging
logging.basicConfig(level=logging.INFO)

# Bot va Dispatcher
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())

# ==================== MA'LUMOTLAR BAZASI ====================
DB_NAME = "magnus_bot.db"

def init_db():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    # Foydalanuvchilar jadvali
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            full_name TEXT
        )
    """)
    # Sozlamalar jadvali (Admin ID larini saqlash uchun)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT
        )
    """)
    conn.commit()
    conn.close()

def add_user(user_id, username, full_name):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute(
        "INSERT OR IGNORE INTO users (user_id, username, full_name) VALUES (?, ?, ?)",
        (user_id, username, full_name)
    )
    conn.commit()
    conn.close()

def get_all_users():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT user_id FROM users")
    users = [row[0] for row in cursor.fetchall()]
    conn.close()
    return users

def get_admins():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT value FROM settings WHERE key='admin_ids'")
    row = cursor.fetchone()
    conn.close()
    if row and row[0]:
        return [int(x) for x in row[0].split(",") if x.isdigit()]
    return []

def add_admin(user_id):
    admins = get_admins()
    if user_id not in admins:
        admins.append(user_id)
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        cursor.execute(
            "INSERT OR REPLACE INTO settings (key, value) VALUES ('admin_ids', ?)",
            (",".join(map(str, admins)),)
        )
        conn.commit()
        conn.close()

# ==================== FSM HOLATLARI ====================
class UserStates(StatesGroup):
    waiting_for_application = State()

class AdminStates(StatesGroup):
    waiting_for_broadcast_message = State()

# ==================== TUGMALAR (KEYBOARDS) ====================
def main_menu_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📝 Ariza topshirish")],
            [KeyboardButton(text="ℹ️ Ma'lumot"), KeyboardButton(text="📞 Aloqa")]
        ],
        resize_keyboard=True
    )

def admin_menu_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📢 Xabar yuborish")],
            [KeyboardButton(text="📊 Statistika")],
            [KeyboardButton(text="🚪 Admin paneldan chiqish")]
        ],
        resize_keyboard=True
    )

def cancel_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="❌ Bekor qilish")]],
        resize_keyboard=True
    )

# ==================== HANDLERLAR ====================
@dp.message(CommandStart())
async def cmd_start(message: types.Message):
    add_user(message.from_user.id, message.from_user.username, message.from_user.full_name)
    await message.answer(
        f"Assalomu alaykum, {message.from_user.first_name}! Botimizga xush kelibsiz.\n"
        "Quyidagi menyulardan birini tanlang:",
        reply_markup=main_menu_keyboard()
    )

@dp.message(Command("admin"))
async def cmd_admin(message: types.Message):
    # Birinchi marta /admin bosgan foydalanuvchi avtomatik admin sifatida saqlanadi
    add_admin(message.from_user.id)
    await message.answer("Siz Admin paneldasiz!", reply_markup=admin_menu_keyboard())

@dp.message(F.text == "ℹ️ Ma'lumot")
async def info_handler(message: types.Message):
    await message.answer("Ushbu bot orqali arizalaringizni yuborishingiz va xizmatlarimizdan foydalanishingiz mumkin.")

@dp.message(F.text == "📞 Aloqa")
async def contact_handler(message: types.Message):
    await message.answer("Biz bilan bog'lanish uchun: @admin")

# --- ARIZA TOPSHIRISH BO'LIMI ---
@dp.message(F.text == "📝 Ariza topshirish")
async def start_application(message: types.Message, state: FSMContext):
    await state.set_state(UserStates.waiting_for_application)
    await message.answer(
        "Iltimos, arizangiz yoki murojaatingizni batafsil matn yoki rasm ko'rinishida yuboring:",
        reply_markup=cancel_keyboard()
    )

@dp.message(F.text == "❌ Bekor qilish")
async def cancel_handler(message: types.Message, state: FSMContext):
    await state.clear()
    await message.answer("Amal bekor qilindi.", reply_markup=main_menu_keyboard())

@dp.message(UserStates.waiting_for_application)
async def process_application(message: types.Message, state: FSMContext):
    admins = get_admins()
    user_info = f"👤 **Yangi ariza!**\n\n" \
                f"**Ism:** {message.from_user.full_name}\n" \
                f"**Username:** @{message.from_user.username if message.from_user.username else 'Yo\'q'}\n" \
                f"**ID:** `{message.from_user.id}`\n\n"

    sent_to_admin = False
    for admin_id in admins:
        try:
            if message.photo:
                caption = user_info + f"**Matn:** {message.caption if message.caption else ''}"
                await bot.send_photo(admin_id, message.photo[-1].file_id, caption=caption, parse_mode="Markdown")
            elif message.text:
                full_text = user_info + f"**Matn:** {message.text}"
                await bot.send_message(admin_id, full_text, parse_mode="Markdown")
            sent_to_admin = True
        except Exception:
            pass

    await state.clear()
    if sent_to_admin:
        await message.answer("✅ Arizangiz adminga yetkazildi! Tez orada siz bilan bog'lanishadi.", reply_markup=main_menu_keyboard())
    else:
        await message.answer("✅ Arizangiz qabul qilindi!", reply_markup=main_menu_keyboard())

# --- ADMIN PANEL BO'LIMI ---
@dp.message(F.text == "📊 Statistika")
async def stats_handler(message: types.Message):
    if message.from_user.id in get_admins():
        users = get_all_users()
        await message.answer(f"📊 Jami foydalanuvchilar soni: {len(users)} ta")

@dp.message(F.text == "📢 Xabar yuborish")
async def start_broadcast(message: types.Message, state: FSMContext):
    if message.from_user.id in get_admins():
        await state.set_state(AdminStates.waiting_for_broadcast_message)
        await message.answer(
            "Foydalanuvchilarga yubormoqchi bo'lgan xabaringizni matn yoki rasm ko'rinishida yuboring:",
            reply_markup=cancel_keyboard()
        )

@dp.message(AdminStates.waiting_for_broadcast_message)
async def process_broadcast(message: types.Message, state: FSMContext):
    if message.text == "❌ Bekor qilish":
        await state.clear()
        await message.answer("Xabar yuborish bekor qilindi.", reply_markup=admin_menu_keyboard())
        return

    users = get_all_users()
    count = 0
    for uid in users:
        try:
            if message.photo:
                await bot.send_photo(uid, message.photo[-1].file_id, caption=message.caption)
            elif message.text:
                await bot.send_message(uid, message.text)
            count += 1
            await asyncio.sleep(0.05)
        except Exception:
            pass

    await state.clear()
    await message.answer(f"✅ Xabar {count} ta foydalanuvchiga yuborildi!", reply_markup=admin_menu_keyboard())

@dp.message(F.text == "🚪 Admin paneldan chiqish")
async def logout_admin(message: types.Message, state: FSMContext):
    await state.clear()
    await message.answer("Siz admin paneldan chiqdingiz.", reply_markup=main_menu_keyboard())

# ==================== MAIN ====================
async def main():
    init_db()
    try:
        await bot.delete_webhook(drop_pending_updates=True)
        await dp.start_polling(bot)
    finally:
        await bot.session.close()

if __name__ == "__main__":
    asyncio.run(main())
