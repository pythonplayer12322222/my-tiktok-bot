import os
import re
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler
import telebot
import requests

TOKEN = '8821231676:AAHyd2HuBHLYj_6JBB5Xq3e9eSNXCiOE920'
CHANNEL_USERNAME = '@musicfortheboss'
CHANNEL_URL = 'https://t.me/musicfortheboss'

bot = telebot.TeleBot(TOKEN)
session = requests.Session()
session.trust_env = False

# 1. Заглушка порту для Render (прибирає помилку "No open ports detected")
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

def clean_tiktok_url(text):
    match = re.search(r'(https?://[^\s]+)', text)
    return match.group(0).split('?')[0] if match else None

# 2. Потрійне джерело завантаження (якщо один API заблоковано, спрацює наступний)
def get_video_bytes(clean_url):
    headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/125.0.0.0 Safari/537.36'}
    
    # Спроба 1: TikWM
    try:
        res = session.post('https://www.tikwm.com/api/', data={'url': clean_url, 'hd': 1}, headers=headers, timeout=8).json()
        if res.get('code') == 0:
            v_url = res['data']['play']
            if not v_url.startswith('http'): v_url = 'https://www.tikwm.com' + v_url
            return session.get(v_url, headers=headers, timeout=15).content, res['data'].get('title', 'TikTok Video')
    except Exception as e:
        print(f"TikWM failed: {e}")

    # Спроба 2: Tiklydown
    try:
        res = session.get(f"https://api.tiklydown.eu.org/api/download?url={clean_url}", headers=headers, timeout=8).json()
        if 'video' in res and 'noWatermark' in res['video']:
            return session.get(res['video']['noWatermark'], headers=headers, timeout=15).content, res.get('title', 'TikTok Video')
    except Exception as e:
        print(f"Tiklydown failed: {e}")

    # Спроба 3: Cobalt API
    try:
        c_headers = {'Accept': 'application/json', 'Content-Type': 'application/json'}
        res = session.post('https://api.cobalt.tools/api/json', json={'url': clean_url}, headers=c_headers, timeout=8).json()
        if 'url' in res:
            return session.get(res['url'], headers=headers, timeout=15).content, 'TikTok Video'
    except Exception as e:
        print(f"Cobalt failed: {e}")

    return None, None

@bot.message_handler(commands=['start', 'help'])
def send_welcome(message):
    bot.reply_to(message, "👋 Hello! Send me a TikTok link, and I will download the video for you.")

@bot.message_handler(func=lambda message: 'tiktok.com' in message.text)
def download_tiktok_video(message):
    if not is_subscribed(message.from_user.id):
        markup = telebot.types.InlineKeyboardMarkup()
        markup.add(telebot.types.InlineKeyboardButton("📢 Subscribe to Channel", url=CHANNEL_URL))
        bot.send_message(message.chat.id, "⚠️ To use this bot, you must subscribe to our channel first!", reply_markup=markup)
        return

    clean_url = clean_tiktok_url(message.text)
    if not clean_url:
        bot.reply_to(message, "❌ Invalid TikTok link.")
        return

    status_msg = bot.send_message(message.chat.id, "⏳ Downloading video, please wait...")
    video_bytes, title = get_video_bytes(clean_url)

    if video_bytes:
        try:
            bot.send_video(message.chat.id, video_bytes, caption=f"✅ Downloaded!\n\n📝 {title}")
            bot.delete_message(message.chat.id, status_msg.message_id)
            return
        except Exception as e:
            print(f"Upload error: {e}")

    bot.edit_message_text("⚠️ Could not download video. Make sure the link is valid and public.", message.chat.id, status_msg.message_id)

if __name__ == '__main__':
    print("Bot is running!")
    bot.polling(none_stop=True)
