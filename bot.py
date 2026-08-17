import os
import re
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler
import telebot
import yt_dlp

TOKEN = os.environ.get("BOT_TOKEN")
CHANNEL_USERNAME = '@musicfortheboss'
CHANNEL_URL = 'https://t.me/musicfortheboss'

bot = telebot.TeleBot(TOKEN)

# Фіктивний сервер для Render (запобігає перезапускам)
def run_dummy_server():
    port = int(os.environ.get("PORT", 10000))
    class SimpleHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"OK")
        def log_message(self, format, *args):
            return
    server = HTTPServer(('0.0.0.0', port), SimpleHandler)
    server.serve_forever()

threading.Thread(target=run_dummy_server, daemon=True).start()

# Збереження мови для кожного користувача (user_id -> 'ua' / 'en' / 'ru')
user_languages = {}

MESSAGES = {
    'ua': {
        'welcome': "👋 Привіт! Надішли мені посилання на TikTok, і я завантажу відео.\n\n🌐 Змінити мову: /lang",
        'sub_required': "⚠️ Для користування ботом підпишіться на канал!",
        'sub_btn': "📢 Підписатися на канал",
        'invalid_link': "❌ Некоректне посилання.",
        'downloading': "⏳ Завантажую відео, зачекайте...",
        'success': "✅ Відео успішно завантажено!",
        'error': "⚠️ Не вдалося завантажити відео. Перевірте, чи посилання відкрите.",
        'choose_lang': "🌐 Оберіть мову / Choose language / Выберите язык:",
        'lang_set': "✅ Мову змінено на українську!"
    },
    'en': {
        'welcome': "👋 Hello! Send me a TikTok link, and I will download the video.\n\n🌐 Change language: /lang",
        'sub_required': "⚠️ Please subscribe to our channel to use the bot!",
        'sub_btn': "📢 Subscribe to Channel",
        'invalid_link': "❌ Invalid link.",
        'downloading': "⏳ Downloading video, please wait...",
        'success': "✅ Video downloaded successfully!",
        'error': "⚠️ Failed to download video. Make sure the link is public.",
        'choose_lang': "🌐 Choose language:",
        'lang_set': "✅ Language changed to English!"
    },
    'ru': {
        'welcome': "👋 Привет! Отправь мне ссылку на TikTok, и я скачаю видео.\n\n🌐 Изменить язык: /lang",
        'sub_required': "⚠️ Для использования бота подпишитесь на канал!",
        'sub_btn': "📢 Подписаться на канал",
        'invalid_link': "❌ Некорректная ссылка.",
        'downloading': "⏳ Скачиваю видео, подождите...",
        'success': "✅ Видео успешно скачано!",
        'error': "⚠️ Не удалось скачать видео. Проверьте, открыта ли ссылка.",
        'choose_lang': "🌐 Выберите язык:",
        'lang_set': "✅ Язык изменен на русский!"
    }
}

def get_msg(user_id, key):
    lang = user_languages.get(user_id, 'ua')
    return MESSAGES.get(lang, MESSAGES['ua'])[key]

def get_lang_keyboard():
    markup = telebot.types.InlineKeyboardMarkup()
    markup.add(
        telebot.types.InlineKeyboardButton("🇬🇧 English", callback_data="set_lang_en"),
        telebot.types.InlineKeyboardButton("🇺🇦 Українська", callback_data="set_lang_ua"),
        telebot.types.InlineKeyboardButton("🇷🇺 Русский", callback_data="set_lang_ru")
    )
    return markup

def is_subscribed(user_id):
    try:
        member = bot.get_chat_member(chat_id=CHANNEL_USERNAME, user_id=user_id)
        return member.status in ['creator', 'administrator', 'member']
    except Exception as e:
        print(f"Sub check error: {e}")
        return False

def download_with_ytdlp(url, output_path):
    ydl_opts = {
        'format': 'b',
        'outtmpl': output_path,
        'quiet': True,
        'no_warnings': True,
        'user_agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/125.0.0.0 Safari/537.36'
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        ydl.download([url])

@bot.message_handler(commands=['start', 'help'])
def send_welcome(message):
    user_id = message.from_user.id
    if user_id not in user_languages:
        bot.send_message(message.chat.id, "🌐 Оберіть мову / Choose language / Выберите язык:", reply_markup=get_lang_keyboard())
    else:
        bot.reply_to(message, get_msg(user_id, 'welcome'))

@bot.message_handler(commands=['lang', 'language'])
def change_language(message):
    bot.send_message(message.chat.id, get_msg(message.from_user.id, 'choose_lang'), reply_markup=get_lang_keyboard())

@bot.callback_query_handler(func=lambda call: call.data.startswith('set_lang_'))
def set_language_callback(call):
    lang_code = call.data.split('_')[-1]
    user_id = call.from_user.id
    user_languages[user_id] = lang_code
    
    bot.answer_callback_query(call.id)
    bot.edit_message_text(
        get_msg(user_id, 'lang_set') + "\n\n" + get_msg(user_id, 'welcome'),
        chat_id=call.message.chat.id,
        message_id=call.message.message_id
    )

@bot.message_handler(func=lambda message: 'tiktok.com' in message.text)
def download_tiktok_video(message):
    user_id = message.from_user.id
    
    if not is_subscribed(user_id):
        markup = telebot.types.InlineKeyboardMarkup()
        markup.add(telebot.types.InlineKeyboardButton(get_msg(user_id, 'sub_btn'), url=CHANNEL_URL))
        bot.send_message(message.chat.id, get_msg(user_id, 'sub_required'), reply_markup=markup)
        return

    match = re.search(r'(https?://[^\s]+)', message.text)
    if not match:
        bot.reply_to(message, get_msg(user_id, 'invalid_link'))
        return
    
    url = match.group(0)
    status_msg = bot.send_message(message.chat.id, get_msg(user_id, 'downloading'))
    file_path = f"video_{message.message_id}.mp4"

    try:
        download_with_ytdlp(url, file_path)
        with open(file_path, 'rb') as video_file:
            bot.send_video(message.chat.id, video_file, caption=get_msg(user_id, 'success'))
        bot.delete_message(message.chat.id, status_msg.message_id)
    except Exception as e:
        print(f"Error: {e}")
        bot.edit_message_text(get_msg(user_id, 'error'), message.chat.id, status_msg.message_id)
    finally:
        if os.path.exists(file_path):
            os.remove(file_path)

if __name__ == '__main__':
    print("Bot is running with multi-language support!")
    bot.polling(none_stop=True)
