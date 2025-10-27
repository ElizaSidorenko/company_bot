import asyncio
import logging
import json
import os
from datetime import datetime
from aiogram import Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.filters import Command, CommandStart
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton

# ====== CONFIG ======
BOT_TOKEN = os.getenv("BOT_TOKEN", "PUT_YOUR_TELEGRAM_BOT_TOKEN_HERE")
ADMIN_IDS = {int(x) for x in os.getenv("ADMIN_IDS", "0").split(",") if x.strip().isdigit()}
CONTENT_PATH = os.getenv("CONTENT_PATH", "content.json")
LOG_PATH = os.getenv("LOG_PATH", "events.log")

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
dp = Dispatcher()
bot = Bot(BOT_TOKEN, default=DefaultBotProperties(parse_mode="HTML"))

# ====== CONTENT LOADER ======
def load_content():
    with open(CONTENT_PATH, "r", encoding="utf-8") as f:
        return json.load(f)

CONTENT = load_content()

def write_log(event: str, payload: dict):
    with open(LOG_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps({"ts": datetime.utcnow().isoformat(), "event": event, "payload": payload}, ensure_ascii=False) + "\n")

def main_menu_kb():
    buttons = []
    for sec in CONTENT.get("sections", []):
        buttons.append([InlineKeyboardButton(text=sec["title"], callback_data=f"sec:{sec['id']}")])
    buttons.append([InlineKeyboardButton(text="🔎 Поиск", callback_data="search_hint")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)

def section_kb(section_id: str):
    sec = next((s for s in CONTENT["sections"] if s["id"] == section_id), None)
    rows = []
    if not sec: 
        return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="⬅️ Назад", callback_data="home")]])
    for idx, item in enumerate(sec.get("items", [])):
        rows.append([InlineKeyboardButton(text=f"{idx+1}. {item['q']}", callback_data=f"item:{section_id}:{idx}")])
    rows.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="home")])
    return InlineKeyboardMarkup(inline_keyboard=rows)

@dp.message(CommandStart())
async def on_start(message: Message):
    await message.answer(
        "👋 Привет! Добро пожаловать в команду!\n\n"
        "Этот бот поможет тебе пройти <i>Welcome Training</i> — короткое знакомство с компанией, твоей ролью и основными правилами работы.\n\n"
        "⏱ Обучение займёт не больше 10–15 минут, а в конце тебя ждёт чек-лист «что делать в первый день».",
        reply_markup=main_menu_kb()
    )
    write_log("start", {"user_id": message.from_user.id})

@dp.message(Command("help"))
async def on_help(message: Message):
    await message.answer("Команды:\n/start — меню\n/search &lt;запрос&gt; — найти по базе\n/admin — админ-панель")

@dp.message(Command("admin"))
async def on_admin(message: Message):
    if message.from_user.id not in ADMIN_IDS:
        return await message.answer("Недостаточно прав.")
    await message.answer(
        "Админ-команды:\n/reload — перечитать контент\n/broadcast <текст> — рассылка",
    )

@dp.message(Command("reload"))
async def on_reload(message: Message):
    if message.from_user.id not in ADMIN_IDS:
        return await message.answer("Недостаточно прав.")
    global CONTENT
    CONTENT = load_content()
    await message.answer("Контент перезагружен ✅")
    write_log("reload", {"user_id": message.from_user.id})

@dp.message(Command("broadcast"))
async def on_broadcast(message: Message):
    if message.from_user.id not in ADMIN_IDS:
        return await message.answer("Недостаточно прав.")
    txt = message.text.partition(" ")[2].strip()
    if not txt:
        return await message.answer("Использование: /broadcast текст")
    # В демо не реализуем список чатов; используйте свою БД/лог
    await message.answer("Демо: разослал бы сообщение всем подписчикам.")

@dp.callback_query(F.data == "home")
async def on_home(cb: CallbackQuery):
    await cb.message.edit_text(
        "Главное меню:", reply_markup=main_menu_kb()
    )

@dp.callback_query(F.data == "search_hint")
async def on_search_hint(cb: CallbackQuery):
    await cb.answer()
    await cb.message.answer("Напиши: /search ваш_запрос\nНапример: /search отпуск")

@dp.callback_query(F.data.startswith("sec:"))
async def on_section(cb: CallbackQuery):
    _, sec_id = cb.data.split(":", 1)
    sec = next((s for s in CONTENT["sections"] if s["id"] == sec_id), None)
    if not sec:
        return await cb.answer("Раздел не найден", show_alert=True)
    await cb.message.edit_text(f"Раздел: <b>{sec['title']}</b>", reply_markup=section_kb(sec_id))

@dp.callback_query(F.data.startswith("item:"))
async def on_item(cb: CallbackQuery):
    _, sec_id, idx = cb.data.split(":")
    sec = next((s for s in CONTENT["sections"] if s["id"] == sec_id), None)
    if not sec:
        return await cb.answer("Раздел не найден", show_alert=True)
    idx = int(idx)
    items = sec.get("items", [])
    if idx < 0 or idx >= len(items):
        return await cb.answer("Пункт не найден", show_alert=True)
    item = items[idx]
    await cb.message.edit_text(
        f"<b>{item['q']}</b>\n\n{item['a']}",
        reply_markup=section_kb(sec_id)
    )
    write_log("open_item", {"user_id": cb.from_user.id, "section": sec_id, "index": idx})

@dp.message(Command("search"))
async def on_search(message: Message):
    query = message.text.partition(" ")[2].strip().lower()
    if not query:
        return await message.answer("Использование: /search ваш_запрос")
    results = []
    for sec in CONTENT.get("sections", []):
        for item in sec.get("items", []):
            hay = (item["q"] + " " + item["a"]).lower()
            if query in hay:
                results.append((sec["title"], item["q"], item["a"]))
    if not results:
        return await message.answer("Ничего не найдено. Уточните запрос.")
    # Пагинация не делаем — выводим первые 8
    text_parts = []
    for i, (st, q, a) in enumerate(results[:8], start=1):
        text_parts.append(f"{i}) <b>{q}</b>\n{a}\n<i>{st}</i>\n")
    await message.answer("\n".join(text_parts))
    write_log("search", {"user_id": message.from_user.id, "query": query, "count": len(results)})

async def main():
    assert BOT_TOKEN and BOT_TOKEN != "PUT_YOUR_TELEGRAM_BOT_TOKEN_HERE", "Установите BOT_TOKEN в переменных окружения"
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
