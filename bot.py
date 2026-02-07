import asyncio
import logging
import sys
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from aiogram.types import WebAppInfo, MenuButtonWebApp

# ================= НАСТРОЙКИ =================
BOT_TOKEN = "8520966671:AAF46_psTO7baqx3f5kyuuK2N_j5sSH_nPY"
WEB_APP_URL = "https://provideocare.ru/memebot/"
# =============================================

# Настройка логов
logging.basicConfig(level=logging.INFO, stream=sys.stdout)

# Инициализация
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    # Создаем клавиатуру с кнопкой запуска
    kb = [
        [types.KeyboardButton(text="🎰 Крутить колесо мемов!", web_app=WebAppInfo(url=WEB_APP_URL))]
    ]
    keyboard = types.ReplyKeyboardMarkup(keyboard=kb, resize_keyboard=True)
    
    await message.answer(
        "Привет! Испытай удачу в колесе мемов!\n"
        "Жми кнопку ниже 👇",
        reply_markup=keyboard
    )
    
    # Также установим кнопку "Меню" (слева от ввода текста)
    await bot.set_chat_menu_button(
        chat_id=message.chat.id,
        menu_button=MenuButtonWebApp(text="Колесо", web_app=WebAppInfo(url=WEB_APP_URL))
    )

async def main():
    print("Бот запущен...")
    # Удаляем вебхук и запускаем поллинг
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)

if __name__ == "__main__":
    try:
        if sys.platform == 'win32':
            asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
        asyncio.run(main())
    except KeyboardInterrupt:
        print("Бот остановлен")