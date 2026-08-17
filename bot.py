import os
import re
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler
import telebot
import yt_dlp

TOKEN = os.environ.get("8821231676:AAF_G_kj3ZtoVoapqAoBzcUbp7oBqd_IuiI")
CHANNEL_USERNAME = '@musicfortheboss'
CHANNEL_URL = 'https://t.me/musicfortheboss'

bot = telebot.TeleBot(TOKEN)

# 1. Фіктивний сервер для Render (запобігає перезапускам)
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
    bot.reply_to(message, "👋 Привіт! Надішли мені посилання на TikTok, і я завантажу відео.")

@bot.message_handler(func=lambda message: 'tiktok.com' in message.text)
def download_tiktok_video(message):
    if not is_subscribed(message.from_user.id):
        markup = telebot.types.InlineKeyboardMarkup()
        markup.add(telebot.types.InlineKeyboardButton("📢 Підписатися на канал", url=CHANNEL_URL))
        bot.send_message(message.chat.id, "⚠️ Для користування ботом підпишіться на канал!", reply_markup=markup)
        return

    match = re.search(r'(https?://[^\s]+)', message.text)
    if not match:
        bot.reply_to(message, "❌ Некоректне посилання.")
        return
    
    url = match.group(0)
    status_msg = bot.send_message(message.chat.id, "⏳ Завантажую відео, зачекайте...")
    file_path = f"video_{message.message_id}.mp4"

    try:
        download_with_ytdlp(url, file_path)
        with open(file_path, 'rb') as video_file:
            bot.send_video(message.chat.id, video_file, caption="✅ Відео успішно завантажено!")
        bot.delete_message(message.chat.id, status_msg.message_id)
    except Exception as e:
        print(f"Error: {e}")
        bot.edit_message_text("⚠️ Не вдалося завантажити відео. Перевірте, чи посилання відкрите.", message.chat.id, status_msg.message_id)
    finally:
        if os.path.exists(file_path):
            os.remove(file_path)

if __name__ == '__main__':
    print("Bot is running with yt-dlp!")
    bot.polling(none_stop=True)
