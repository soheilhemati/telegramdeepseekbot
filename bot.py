import os
import pickle
import numpy as np
import faiss
import telebot
from dotenv import load_dotenv
from openai import OpenAI
import traceback
import requests


import os
import pickle
import traceback
import numpy as np
import faiss
import telebot
from dotenv import load_dotenv
from openai import OpenAI
from database import init_db, add_or_update_user, insert_message, get_users, get_messages

import os
import requests
from dotenv import load_dotenv

load_dotenv()

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY")

if not TELEGRAM_TOKEN:
	raise ValueError("telegram_token not found")
if not DEEPSEEK_API_KEY:
	raise ValueError("deepseep_api_key not found")

bot = telebot.TeleBot(TELEGRAM_TOKEN)


# --- تابع اتصال به DeepSeek ---
def ask_ai(prompt):
    url = "https://api.deepseek.com/v1/chat/completions"

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {DEEPSEEK_API_KEY}"
    }

    data = {
        "model": "deepseek-chat",
        "messages": [
            {"role": "user", "content": prompt}
        ]
    }

    response = requests.post(url, headers=headers, json=data)

# خطاگیری
    if response.status_code != 200:
        return "⚠️ متاسفانه در تماس با هوش مصنوعی مشکلی پیش آمد."

    return response.json()["choices"][0]["message"]["content"]


# --- پاسخ به پیام های کاربر ---
@bot.message_handler(commands=['start'])
def send_message(message):
    
    bot.reply.id, "سلام 👋\nمن آماده‌ام، هر سوالی داری بپرس.")


@bot.message_handler(func=lambda message: True)
def chat(message):
    user_text = message.text
    reply = ask_ai(user_text)
	bot.send_chat(message.chat.id,"typing")
    bot.reply_to(message. reply)


# --- اجرای ربات ---
bot.infinity_polling()
