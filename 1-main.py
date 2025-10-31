import asyncio
import os
import random
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
import aiosqlite
from dotenv import load_dotenv

load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

DB_NAME = "users.db"


# --- Инициализация базы данных ---
async def init_db():
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tg_id INTEGER UNIQUE,
            name TEXT,
            age INTEGER,
            bio TEXT
        )
        """)
        await db.execute("""
        CREATE TABLE IF NOT EXISTS likes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            from_id INTEGER,
            to_id INTEGER,
            liked BOOLEAN
        )
        """)
        await db.commit()


# --- Команда /start ---
@dp.message(Command("start"))
async def start(message: types.Message):
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute("SELECT * FROM users WHERE tg_id = ?", (message.from_user.id,))
        user = await cur.fetchone()
        if not user:
            await message.answer("Привет! Давай создадим твою анкету.\n\nКак тебя зовут?")
            await db.execute("INSERT INTO users (tg_id) VALUES (?)", (message.from_user.id,))
            await db.commit()
        else:
            await message.answer("С возвращением! Хочешь посмотреть анкеты? Напиши /search")


# --- Шаг 1: ввод имени ---
@dp.message(F.text & ~F.text.startswith("/"))
async def register_name(message: types.Message):
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute("SELECT name, age FROM users WHERE tg_id = ?", (message.from_user.id,))
        user = await cur.fetchone()

        if user and user[0] is None:
            await db.execute("UPDATE users SET name = ? WHERE tg_id = ?", (message.text, message.from_user.id))
            await db.commit()
            await message.answer("Отлично! Теперь напиши свой возраст:")
        elif user and user[1] is None:
            if not message.text.isdigit():
                await message.answer("Возраст должен быть числом. Попробуй ещё раз.")
                return
            await db.execute("UPDATE users SET age = ? WHERE tg_id = ?", (int(message.text), message.from_user.id))
            await db.commit()
            await message.answer("Напиши немного о себе (био):")
        else:
            cur = await db.execute("SELECT name, age, bio FROM users WHERE tg_id = ?", (message.from_user.id,))
            check = await cur.fetchone()
            if check and check[2] is None:
                await db.execute("UPDATE users SET bio = ? WHERE tg_id = ?", (message.text, message.from_user.id))
                await db.commit()
                await message.answer("Отлично! Анкета создана ✅\nТеперь можешь искать других — напиши /search")
            else:
                await message.answer("Для поиска анкет напиши /search")


# --- Команда /search ---
@dp.message(Command("search"))
async def search_profiles(message: types.Message):
    async with aiosqlite.connect(DB_NAME) as db:
        cur = await db.execute("SELECT tg_id FROM users WHERE tg_id != ?", (message.from_user.id,))
        candidates = await cur.fetchall()

        if not candidates:
            await message.answer("Пока нет других пользователей 😢")
            return

        target_id = random.choice(candidates)[0]
        cur = await db.execute("SELECT name, age, bio FROM users WHERE tg_id = ?", (target_id,))
        profile = await cur.fetchone()

        if not profile:
            await message.answer("Ошибка при загрузке анкеты.")
            return

        kb = InlineKeyboardMarkup(inline_keyboard=[
            [
                InlineKeyboardButton(text="❤️ Лайк", callback_data=f"like_{target_id}"),
                InlineKeyboardButton(text="💔 Дизлайк", callback_data=f"dislike_{target_id}")
            ]])

        await message.answer(
            f"Имя: {profile[0]}\nВозраст: {profile[1]}\nО себе: {profile[2]}",
            reply_markup=kb
        )


# --- Обработка лайков / дизлайков ---
@dp.callback_query(F.data.startswith("like_"))
async def like_user(callback: types.CallbackQuery):
    to_id = int(callback.data.split("_")[1])
    from_id = callback.from_user.id

    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("INSERT INTO likes (from_id, to_id, liked) VALUES (?, ?, ?)", (from_id, to_id, True))
        await db.commit()

    await callback.message.answer("❤️ Ты поставил(а) лайк! Напиши /search, чтобы продолжить.")


@dp.callback_query(F.data.startswith("dislike_"))
async def dislike_user(callback: types.CallbackQuery):
    to_id = int(callback.data.split("_")[1])
    from_id = callback.from_user.id

    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("INSERT INTO likes (from_id, to_id, liked) VALUES (?, ?, ?)", (from_id, to_id, False))
        await db.commit()

    await callback.message.answer("💔 Ты поставил(а) дизлайк. Напиши /search, чтобы продолжить.")


# --- Запуск ---
async def main():
    await init_db()
    await dp.start_polling(bot)


if name == "__main__":
    asyncio.run(main())
