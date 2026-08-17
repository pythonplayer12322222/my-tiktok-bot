import re
import telebot
import requests
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton

TOKEN = '8821231676:AAHWW9Dn2ndQO-McMvQ0CB9-1_tmJ1VR2fw'
CHANNEL_USERNAME = '@musicfortheboss'
CHANNEL_URL = 'https://t.me/musicfortheboss'

bot = telebot.TeleBot(TOKEN)

# Ігноруємо системні проксі та VPN комп'ютера
session = requests.Session()
session.trust_env = False

def is_subscribed(user_id):
    try:
        member = bot.get_chat_member(chat_id=CHANNEL_USERNAME, user_id=user_id)
        return member.status in ['creator', 'administrator', 'member']
    except Exception as e:
        print(f"Subscription check error: {e}")
        return False

def clean_tiktok_url(text):
    match = re.search(r'(https?://[^\s]+)', text)
    if not match:
        return None
    return match.group(0).split('?')[0]

def get_video_data(clean_url):
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36'
    }

    # 1. Спроба через TikWM без системного проксі
    try:
        data = {'url': clean_url, 'hd': 1}
        res = session.post('https://www.tikwm.com/api/', data=data, headers=headers, timeout=10).json()
        if res.get('code') == 0:
            link = res['data']['play']
            if not link.startswith('http'):
                link = 'https://www.tikwm.com' + link
            return link, res['data'].get('title', 'TikTok Video')
    except Exception as e:
        print(f"TikWM error: {e}")

    # 2. Спроба через Tiklydown
    try:
        api_url = f"https://api.tiklydown.eu.org/api/download?url={clean_url}"
        res = session.get(api_url, headers=headers, timeout=10).json()
        if 'video' in res and 'noWatermark' in res['video']:
            return res['video']['noWatermark'], res.get('title', 'TikTok Video')
    except Exception as e:
        print(f"Tiklydown error: {e}")

    return None, None

@bot.message_handler(commands=['start', 'help'])
def send_welcome(message):
    bot.reply_to(message, "👋 Hello! Send me a TikTok link, and I will download the video for you.")

@bot.message_handler(func=lambda message: 'tiktok.com' in message.text)
def download_tiktok_video(message):
    user_id = message.from_user.id

    if not is_subscribed(user_id):
        markup = InlineKeyboardMarkup()
        markup.add(InlineKeyboardButton("📢 Subscribe to Channel", url=CHANNEL_URL))
        bot.send_message(message.chat.id, "⚠️ To use this bot, you must subscribe to our channel first!", reply_markup=markup)
        return

    clean_url = clean_tiktok_url(message.text)
    if not clean_url:
        bot.reply_to(message, "❌ Invalid TikTok link.")
        return

    status_msg = bot.send_message(message.chat.id, "⏳ Downloading video, please wait...")

    video_url, title = get_video_data(clean_url)

    if video_url:
        try:
            headers = {'User-Agent': 'Mozilla/5.0'}
            video_bytes = session.get(video_url, headers=headers, timeout=30).content
            
            bot.send_video(
                chat_id=message.chat.id, 
                video=video_bytes, 
                caption=f"✅ Downloaded!\n\n📝 {title}"
            )
            bot.delete_message(message.chat.id, status_msg.message_id)
            return
        except Exception as e:
            print(f"Error sending video file: {e}")

    bot.edit_message_text("⚠️ Could not download video. Make sure the link is valid and public.", message.chat.id, status_msg.message_id)

if __name__ == '__main__':
    print("Bot is running!")
    bot.polling(none_stop=True)