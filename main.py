import asyncio
import logging
import os
import sqlite3
from aiohttp import web
from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import CommandStart, Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove

# ==================== BOT SOZLAMALARI ====================
BOT_TOKEN = "8994949816:AAGMh95Rv1W6QkGmXq6BYnV_7IRMSaXuM_U"

# Logging sozlamalari (server konsolida xatolar va jarayonni ko'rib turish uchun)
logging.basicConfig(level=logging.INFO)

# Bot va Dispatcher initsializatsiyasi
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())

# ==================== MA'LUMOTLAR BAZASI (SQLITE) ====================
DB_NAME = "magnus_bot.db"

def init_db():
    """Ma'lumotlar bazasi va jadvallarni yaratish"""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    # Foydalanuvchilar jadvali
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            full_name TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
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

def add_user(user_id: int, username: str, full_name: str):
    """Yangi foydalanuvchini bazaga qo'shish"""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute(
        "INSERT OR IGNORE INTO users (user_id, username, full_name) VALUES (?, ?, ?)",
        (user_id, username, full_name)
    )
    conn.commit()
    conn.close()

def get_all_users():
    """Barcha foydalanuvchilarning Telegram ID larini olish"""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT user_id FROM users")
    users = [row[0] for row in cursor.fetchall()]
    conn.close()
    return users

def get_admins():
    """Bazadan barcha adminlar ID larini olish"""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT value FROM settings WHERE key='admin_ids'")
    row = cursor.fetchone()
    conn.close()
    if row and row[0]:
        return [int(x) for x in row[0].split(",") if x.isdigit()]
    return []

def add_admin(user_id: int):
    """Yangi adminni bazaga saqlash"""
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

# ==================== FSM (HOLATLAR) ====================
class UserStates(StatesGroup):
    waiting_for_application = State()  # Ariza kutilayotgan holat

class AdminStates(StatesGroup):
    waiting_for_broadcast_message = State()  # Xabar tarqatish kutilayotgan holat

# ==================== MENYU VA TUGMALAR ====================
def main_menu_keyboard():
    """Asosiy menyu tugmalari"""
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📝 Ariza topshirish")],
            [KeyboardButton(text="ℹ️ Ma'lumot"), KeyboardButton(text="📞 Aloqa")]
        ],
        resize_keyboard=True
    )

def admin_menu_keyboard():
    """Admin panel menyusi"""
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📢 Xabar yuborish")],
            [KeyboardButton(text="📊 Statistika")],
            [KeyboardButton(text="🚪 Admin paneldan chiqish")]
        ],
        resize_keyboard=True
    )

def cancel_keyboard():
    """Amalni bekor qilish tugmasi"""
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="❌ Bekor qilish")]],
        resize_keyboard=True
    )

# ==================== FOYDALANUVCHI HANDLERLARI ====================
@dp.message(CommandStart())
async def cmd_start(message: types.Message, state: FSMContext):
    """/start komandasi kelganda"""
    await state.clear()
    add_user(message.from_user.id, message.from_user.username, message.from_user.full_name)
    await message.answer(
        f"Assalomu alaykum, **{message.from_user.first_name}**!\n\n"
        "Botimizga xush kelibsiz. Kerakli bo'limni tanlang:",
        reply_markup=main_menu_keyboard(),
        parse_mode="Markdown"
    )

@dp.message(Command("admin"))
async def cmd_admin(message: types.Message, state: FSMContext):
    """/admin komandasi kelganda foydalanuvchini admin sifatida saqlash va panelni ochish"""
    await state.clear()
    add_admin(message.from_user.id)
    await message.answer("Siz Admin paneldasiz! Kerakli bo'limni tanlang:", reply_markup=admin_menu_keyboard())

@dp.message(F.text == "ℹ️ Ma'lumot")
async def info_handler(message: types.Message):
    """Ma'lumot bo'limi"""
    await message.answer(
        "ℹ️ **Bot haqida ma'lumot:**\n\n"
        "Ushbu bot orqali siz o'z ariza va murojaatlaringizni loyiha ma'muriyatiga osongina yuborishingiz mumkin.",
        parse_mode="Markdown"
    )

@dp.message(F.text == "📞 Aloqa")
async def contact_handler(message: types.Message):
    """Aloqa bo'limi"""
    await message.answer(
        "📞 **Aloqa bo'limi:**\n\n"
        "Murojaat va takliflar uchun administratorimizga yozishingiz yoki bot orqali ariza qoldirishingiz mumkin.",
        parse_mode="Markdown"
    )

# ==================== ARIZA TOPSHIRISH JARAYONI ====================
@dp.message(F.text == "📝 Ariza topshirish")
async def start_application(message: types.Message, state: FSMContext):
    """Ariza topshirish tugmasi bosilganda"""
    await state.set_state(UserStates.waiting_for_application)
    await message.answer(
        "Iltimos, arizangiz yoki murojaatingizni matn yoki rasm ko'rinishida yuboring:\n"
        "(Amalni bekor qilish uchun pastdagi tugmani bosing)",
        reply_markup=cancel_keyboard()
    )

@dp.message(F.text == "❌ Bekor qilish")
async def cancel_handler(message: types.Message, state: FSMContext):
    """Jarayonni bekor qilish"""
    current_state = await state.get_state()
    if current_state is None:
        return

    await state.clear()
    if message.from_user.id in get_admins():
        await message.answer("Amal bekor qilindi.", reply_markup=admin_menu_keyboard())
    else:
        await message.answer("Amal bekor qilindi.", reply_markup=main_menu_keyboard())

@dp.message(UserStates.waiting_for_application)
async def process_application(message: types.Message, state: FSMContext):
    """Foydalanuvchi yuborgan arizani qabul qilish va adminga yetkazish"""
    admins = get_admins()
    
    # Ariza yuborgan foydalanuvchi haqida ma'lumot
    user_username = f"@{message.from_user.username}" if message.from_user.username else "Mavjud emas"
    user_info = (
        f"📩 **YANGI ARIZA!**\n\n"
        f"👤 **Yuboruvchi:** {message.from_user.full_name}\n"
        f"🌐 **Username:** {user_username}\n"
        f"🆔 **ID:** `{message.from_user.id}`\n"
        f"-----------------------------------\n"
    )

    sent_to_admin = False

    # Arizani barcha saqlangan adminlarga yuborish
    for admin_id in admins:
        try:
            if message.photo:
                caption_text = user_info + f"📝 **Matn:** {message.caption if message.caption else 'Yo\'q'}"
                await bot.send_photo(
                    chat_id=admin_id,
                    photo=message.photo[-1].file_id,
                    caption=caption_text,
                    parse_mode="Markdown"
                )
            elif message.text:
                full_text = user_info + f"📝 **Matn:** {message.text}"
                await bot.send_message(
                    chat_id=admin_id,
                    text=full_text,
                    parse_mode="Markdown"
                )
            sent_to_admin = True
        except Exception as e:
            logging.error(f"Admin {admin_id} ga ariza yuborishda xato: {e}")

    await state.clear()
    
    if sent_to_admin:
        await message.answer(
            "✅ **Arizangiz muvaffaqiyatli adminga yetkazildi!**\nTez orada siz bilan bog'lanishadi.",
            reply_markup=main_menu_keyboard(),
            parse_mode="Markdown"
        )
    else:
        await message.answer(
            "✅ **Arizangiz qabul qilindi!** (Hozircha adminlar ro'yxatdan o'tmagan)",
            reply_markup=main_menu_keyboard(),
            parse_mode="Markdown"
        )

# ==================== ADMIN PANEL HANDLERLARI ====================
@dp.message(F.text == "📊 Statistika")
async def stats_handler(message: types.Message):
    """Foydalanuvchilar statistikasini ko'rish"""
    if message.from_user.id in get_admins():
        users = get_all_users()
        await message.answer(
            f"📊 **BOT STATISTIKASI:**\n\n"
            f"👥 Jami foydalanuvchilar soni: **{len(users)}** ta",
            parse_mode="Markdown"
        )

@dp.message(F.text == "📢 Xabar yuborish")
async def start_broadcast(message: types.Message, state: FSMContext):
    """Barcha foydalanuvchilarga xabar yuborishni boshlash"""
    if message.from_user.id in get_admins():
        await state.set_state(AdminStates.waiting_for_broadcast_message)
        await message.answer(
            "Foydalanuvchilarga yubormoqchi bo'lgan xabaringizni yuboring (Matn yoki Rasm):\n"
            "(Bekor qilish uchun pastdagi tugmani bosing)",
            reply_markup=cancel_keyboard()
        )

@dp.message(AdminStates.waiting_for_broadcast_message)
async def process_broadcast(message: types.Message, state: FSMContext):
    """Xabarni barcha foydalanuvchilarga tarqatish"""
    if message.text == "❌ Bekor qilish":
        await state.clear()
        await message.answer("Xabar yuborish bekor qilindi.", reply_markup=admin_menu_keyboard())
        return

    users = get_all_users()
    success_count = 0
    fail_count = 0

    await message.answer("⏳ Xabar yuborilmoqda, kuting...")

    for uid in users:
        try:
            if message.photo:
                await bot.send_photo(
                    chat_id=uid,
                    photo=message.photo[-1].file_id,
                    caption=message.caption
                )
            elif message.text:
                await bot.send_message(
                    chat_id=uid,
                    text=message.text
                )
            success_count += 1
            await asyncio.sleep(0.05)  # Telegram API limitiga tushib qolmaslik uchun
        except Exception:
            fail_count += 1

    await state.clear()
    await message.answer(
        f"📢 **Xabar tarqatish yakunlandi!**\n\n"
        f"✅ Yetib bordi: **{success_count}** ta\n"
        f"❌ Muvaffaqiyatsiz (bloklaganlar): **{fail_count}** ta",
        reply_markup=admin_menu_keyboard(),
        parse_mode="Markdown"
    )

@dp.message(F.text == "🚪 Admin paneldan chiqish")
async def logout_admin(message: types.Message, state: FSMContext):
    """Admin paneldan chiqish"""
    await state.clear()
    await message.answer("Siz Admin paneldan chiqdingiz.", reply_markup=main_menu_keyboard())

# ==================== RENDER UCHUN DUMMY WEB SERVER ====================
async def handle_ping(request):
    """Render.com o'chib qolmasligi uchun salomatlik tekshiruvi (Health Check)"""
    return web.Response(text="Bot is running smoothly on Render!")

async def start_web_server():
    """Aiohttp veb-serverini ishga tushirish (Render talabi bo'yicha)"""
    app = web.Application()
    app.router.add_get("/", handle_ping)
    runner = web.AppRunner(app)
    await runner.setup()
    
    # Render avtomatik ajratadigan PORT ni olish
    port = int(os.environ.get("PORT", 10000))
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()
    logging.info(f"Dummy Web Server running on port {port}")

# ==================== MAIN (ISHLASH QISMI) ====================
async def main():
    # 1. Bazani ishga tushirish
    init_db()
    
    # 2. Render talab qiladigan Veb-serverni ishga tushirish
    await start_web_server()
    
    try:
        # 3. Eski webhooklarni tozalash va pollingni boshlash
        await bot.delete_webhook(drop_pending_updates=True)
        logging.info("Bot polling rejimi ishga tushdi...")
        await dp.start_polling(bot)
    finally:
        # 4. Sessiyani xavfsiz yopish
        await bot.session.close()

if __name__ == "__main__":
    asyncio.run(main())
