import os
import logging
import asyncio
import aiohttp
from aiohttp import web, FormData
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.types import WebAppInfo, ReplyKeyboardMarkup, KeyboardButton
from aiogram.fsm.storage.memory import MemoryStorage
from dotenv import load_dotenv

# Загрузка конфигов
load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")
API_KEY = os.getenv("NANOBANANA_API_KEY")
WEB_APP_URL = os.getenv("WEB_APP_URL")
MEME_BASE_URL = os.getenv("MEME_BASE_URL")
SERVER_BASE_URL = os.getenv("SERVER_BASE_URL")
PORT = 8080

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Инициализация
bot = Bot(token=BOT_TOKEN)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)

tasks_db = {}
user_photos_db = {}

# --- ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ---

def get_prompt():
    """Читает промпт из файла prompt.txt"""
    try:
        with open("prompt.txt", "r", encoding="utf-8") as f:
            return f.read().strip()
    except FileNotFoundError:
        logger.error("prompt.txt not found! Using default.")
        return "Merge these images into a funny meme."

async def upload_to_catbox(file_bytes: bytes, extension: str) -> str:
    url = "https://catbox.moe/user/api.php"
    data = FormData()
    data.add_field('reqtype', 'fileupload')
    data.add_field('fileToUpload', file_bytes, filename=f'image.{extension}')
    
    async with aiohttp.ClientSession() as session:
        async with session.post(url, data=data) as response:
            if response.status == 200:
                return await response.text()
            else:
                raise Exception(f"Catbox upload failed: {response.status}")

# --- AIOGRAM HANDLERS ---

@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    await message.answer("Привет! 📸\n1. Отправь мне фото.\n2. Крути колесо.")

@dp.message(F.photo)
async def handle_photo(message: types.Message):
    photo = message.photo[-1]
    processing_msg = await message.answer("⏳ Сохраняю фото...")
    
    try:
        file_info = await bot.get_file(photo.file_id)
        extension = file_info.file_path.split('.')[-1]
        file_io = await bot.download_file(file_info.file_path)
        file_bytes = file_io.read()

        public_url = await upload_to_catbox(file_bytes, extension)
        user_photos_db[message.chat.id] = public_url
        logger.info(f"User {message.chat.id} photo: {public_url}")

        await processing_msg.delete()
        kb = ReplyKeyboardMarkup(
            keyboard=[[KeyboardButton(text="🎰 Крутить колесо!", web_app=WebAppInfo(url=WEB_APP_URL))]],
            resize_keyboard=True
        )
        await message.answer("Фото готово! Жми кнопку ниже 👇", reply_markup=kb)
    except Exception as e:
        logger.error(f"Upload error: {e}")
        await processing_msg.edit_text("❌ Ошибка загрузки. Попробуйте снова.")

@dp.message(F.web_app_data)
async def handle_web_app_data(message: types.Message):
    chat_id = message.chat.id
    meme_filename = message.web_app_data.data 
    
    if chat_id not in user_photos_db:
        await message.answer("Фото не найдено. Отправьте фото заново! /start")
        return

    user_img_url = user_photos_db[chat_id]
    meme_img_url = f"{MEME_BASE_URL}{meme_filename}"
    webhook_url = f"{SERVER_BASE_URL}/api/webhook"

    await message.answer(f"🚀 Мем выбран! Генерирую...", reply_markup=types.ReplyKeyboardRemove())

    # Читаем промпт из файла
    prompt_text = get_prompt()

    async with aiohttp.ClientSession() as session:
        payload = {
            "prompt": prompt_text,
            "type": "IMAGETOIAMGE",
            "numImages": 1,
            "imageUrls": [user_img_url, meme_img_url],
            "callBackUrl": webhook_url,
            "image_size": "1:1"
        }
        headers = {"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"}

        try:
            api_url = "https://api.nanobananaapi.ai/api/v1/nanobanana/generate"
            async with session.post(api_url, json=payload, headers=headers) as resp:
                result = await resp.json()
                if result.get("code") == 200:
                    task_id = result["data"]["taskId"]
                    tasks_db[task_id] = chat_id
                    logger.info(f"Task created: {task_id}")
                else:
                    logger.error(f"API Error: {result}")
                    await message.answer(f"Ошибка API: {result.get('msg')}")
        except Exception as e:
            logger.error(f"Request failed: {e}")
            await message.answer("Сбой сети.")

# --- WEBHOOK ---

async def nanobanana_webhook(request):
    try:
        data = await request.json()
        task_id = data.get("data", {}).get("taskId")
        code = data.get("code")
        
        if task_id in tasks_db:
            chat_id = tasks_db.pop(task_id)
            if code == 200:
                result_url = data["data"]["info"]["resultImageUrl"]
                await bot.send_photo(chat_id, photo=result_url, caption="Готово! 🔥\n/start - еще раз")
            else:
                msg = data.get("msg", "Error")
                await bot.send_message(chat_id, f"Ошибка: {msg}")
        return web.json_response({"status": "received"})
    except Exception:
        return web.Response(status=500)

async def on_startup(app):
    asyncio.create_task(dp.start_polling(bot))

def main():
    app = web.Application()
    app.router.add_post('/api/webhook', nanobanana_webhook)
    app.on_startup.append(on_startup)
    web.run_app(app, host='0.0.0.0', port=PORT)

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass