import asyncio
import requests
from bs4 import BeautifulSoup
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
import logging
from ollama import AsyncClient
import re


TOKEN = ""

bot = Bot(token=TOKEN)
dp = Dispatcher()
client = AsyncClient()

analysis_prompt = """
🔍 **ПОЛНЫЙ ПСИХОЛИНГВИСТИЧЕСКИЙ АНАЛИЗ - ЗАПРЕЩЕНО ОБРЫВАТЬСЯ!**

Ты — ведущий эксперт-криминальный психолог. Проведи максимально детальный анализ ВСЕХ постов.

**СИСТЕМНЫЕ ТРЕБОВАНИЯ:**
1. 🚫 ЗАПРЕЩЕНО обрываться на полуслове
2. ✅ Минимум 1000 слов анализа
3. ✅ Каждый пост анализируется ОТДЕЛЬНО
4. ✅ Обязательные сводные выводы
5. ✅ Конец отчета должен быть явно обозначен

---

### 🧠 ДЕТАЛЬНЫЙ АНАЛИЗ КАЖДОГО ПОСТА:

**ПОСТ 1:**
[Здесь подробный анализ первого поста: лингвистика, психология, эмоции, стиль]

**ПОСТ 2:**
[Здесь подробный анализ второго поста: лингвистика, психология, эмоции, стиль]

**ПОСТ 3:**
[Здесь подробный анализ третьего поста: лингвистика, психология, эмоции, стиль]

[И так для ВСЕХ постов...]

---

### 🎯 СВОДНЫЙ ПСИХОЛОГИЧЕСКИЙ ПОРТРЕТ:

**Лингвистические особенности:**
- [Выводы по стилю, лексикону, риторике]

**Психологические черты:**
- [Черты личности, эмоциональные паттерны, возможные расстройства]

**Идеологическая позиция:**
- [Политические взгляды, ценности, мировоззрение]

**Нейроотличия (аутизм/СДВГ):**
- [Признаки нейроотличий, если есть]

---

### ⚠️ ЗАКЛЮЧЕНИЕ И РЕКОМЕНДАЦИИ:

[Итоговые выводы и рекомендации по взаимодействию]

🔚 **ОТЧЕТ ЗАВЕРШЕН** 🔚

✨ БОНУС: Добавь провокационные инсайты и неочевидные связи!
Важно: Анализ должен быть непредвзятым, основанным исключительно на предоставленном тексте. Избегай голословных утверждений, используй формулировки "в тексте прослеживается...", "вероятно...", "можно предположить...".
Также НЕ используй текстовую разметку по типу решеток или звездочек для выделения текста, слешей или вертикальныйх палок. Они затрудняют возможность чтения текста, поэтому ограничься лишь текстом.
Анализируй каждый пост отдельно, а затем синтезируй общую картину.
"""

logging.basicConfig(
    filename='main.log', 
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

@dp.message(Command("start"))
async def start(message: types.Message):
    await message.answer("Привет! Отправь мне @username канала для анализа")

@dp.message(lambda message: message.text.startswith('@'))
async def rec_channel(message: types.Message):
    try:
        channel = message.text[1:].strip()
        logging.info(f"Parsing for channel {channel}")
        await message.answer("🔍 Парсим канал. Пожалуйста, подождите...")

        post_texts = await get_last_posts(channel) 
        logging.info(f"Found {len(post_texts)} posts")

        if not post_texts:
            await message.answer("❌ Не удалось спарсить посты.")
            return
        
        await message.answer("🤖 Анализируем контент...")
        result = await analyse_posts(post_texts)
        logging.info("Posts analysed")

        telegram_result = convert_to_telegram_format(result)
        
        if len(telegram_result) > 4000:
            for i in range(0, len(telegram_result), 4000):
                await message.answer(telegram_result[i:i+4000], parse_mode="Markdown")
                await asyncio.sleep(1)
        else:
            await message.answer(telegram_result, parse_mode="Markdown")

    except Exception as e:
        logging.error(f"Error in rec_channel: {e}")
        await message.answer("❌ Произошла ошибка. Пожалуйста, попробуйте ещё раз.")

async def get_last_posts(channel, n=15):
    try:
        logging.info(f"Fetching posts for: {channel}")
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        }
        
        response = requests.get(
            f"https://t.me/s/{channel}",
            headers=headers,
            timeout=15
        )
        response.raise_for_status()

        soup = BeautifulSoup(response.text, "html.parser")
        posts = soup.find_all("div", class_="tgme_widget_message_text")

        post_texts = []
        for post in posts[:n]:
            text = post.get_text().strip()
            if text:
                post_texts.append(text)

        logging.info(f"Found {len(post_texts)} non-empty posts")
        return post_texts
        
    except Exception as e:
        logging.error(f"Error in get_last_posts: {e}")
        return []

async def analyse_posts(post_texts):
    try:
        logging.info("Analysing posts")
        
        formatted_posts = format_posts_for_analysis(post_texts)
        
        response = await client.chat(
            model="qwen3:8b",
            messages=[{
                "role": "user",
                "content": f"{analysis_prompt}\n\n{formatted_posts}"
            }],
            options={
    'temperature': 0.7,
    'num_predict': 6240,
    'top_k': 60,
    'top_p': 0.8,
    'num_ctx': 8192,
    'repeat_penalty': 1.2,
}
        )
        
        result = extract_response_content(response)
        result = ensure_complete_response(result)
        
        return result

    except Exception as e:
        logging.error(f"Error in analyse_posts: {e}")
        return f"❌ Ошибка при анализе: {str(e)}"

def format_posts_for_analysis(post_texts):
    """Форматирует посты для AI анализа"""
    analysis_text = "📊 ДАННЫЕ ДЛЯ АНАЛИЗА:\n"
    analysis_text += f"Всего постов: {len(post_texts)}\n"
    analysis_text += "═" * 50 + "\n\n"
    
    for i, post in enumerate(post_texts, 1):
        analysis_text += f"🎯 ПОСТ #{i}\n"
        analysis_text += f"📏 Длина: {len(post)} символов\n"
        analysis_text += "─" * 30 + "\n"
        analysis_text += f"{post}\n"
        analysis_text += "─" * 30 + "\n\n"
    
    return analysis_text

def extract_response_content(response):
    """Извлекает контент из ответа"""
    if hasattr(response, 'message') and hasattr(response.message, 'content'):
        return response.message.content
    elif isinstance(response, dict) and 'message' in response and 'content' in response['message']:
        return response['message']['content']
    else:
        return str(response)

def ensure_complete_response(text):
    """Проверяет что ответ не обрывается"""
    if not text.strip():
        return "Анализ не удался. Попробуйте снова."
    
    if not text.strip().endswith(('.', '!', '?')):
        text += ".\n\n[Анализ завершен]"
    
    return text

def convert_to_telegram_format(text):
    """Конвертирует разметку для Telegram"""
    text = re.sub(r'<.*?>', '', text)
    text = re.sub(r'[\*\_\`]', '', text)
    return text

async def main():
    logging.info("Bot started")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
