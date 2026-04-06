import telebot
from telebot.types import LabeledPrice
import requests
import json
import os

# ===== ВСТАВЬТЕ СВОИ НОВЫЕ ТОКЕНЫ =====
TOKEN = "НОВЫЙ_ТОКЕН_BOTFATHER"
HF_TOKEN = "НОВЫЙ_ТОКЕН_HF"
CHANNEL_ID = "@my_art_channel"   # или числовой ID канала
# =====================================

bot = telebot.TeleBot(TOKEN)

FREE_USERS_FILE = "free_users.json"

def load_free_users():
    if os.path.exists(FREE_USERS_FILE):
        with open(FREE_USERS_FILE, "r") as f:
            return set(json.load(f))
    return set()

def save_free_users(users_set):
    with open(FREE_USERS_FILE, "w") as f:
        json.dump(list(users_set), f)

free_users = load_free_users()

def post_to_channel(photo_path, prompt, user_name=None):
    try:
        caption = f"🎨 Запрос: {prompt[:120]}\n#aiart"
        if user_name:
            caption += f"\nАвтор: {user_name}"
        with open(photo_path, "rb") as photo:
            bot.send_photo(CHANNEL_ID, photo, caption=caption)
    except Exception as e:
        print(f"Ошибка отправки в канал: {e}")

@bot.message_handler(commands=['start'])
def start(message):
    bot.send_message(
        message.chat.id,
        "Привет! Я рисую картинки по тексту.\n"
        "Первый раз — **бесплатно**! Просто напиши:\n"
        "/image кот в космосе\n\n"
        "За следующие картинки — 5 Telegram Stars 🌟\n\n"
        "📢 Все сгенерированные картинки публикуются в канале: " + CHANNEL_ID
    )

@bot.message_handler(commands=['image'])
def handle_image(message):
    prompt = message.text[7:].strip()
    if not prompt:
        bot.reply_to(message, "Напиши запрос после /image, например:\n/image закат над океаном")
        return

    user_id = message.chat.id
    user_name = message.from_user.username or message.from_user.first_name

    if user_id not in free_users:
        bot.reply_to(message, "🎁 Бесплатная картинка! Генерирую...")
        free_users.add(user_id)
        save_free_users(free_users)
        generate_and_send(message, prompt, user_name)
    else:
        bot.send_invoice(
            message.chat.id,
            title="🎨 Картинка от нейросети",
            description=f"Запрос: {prompt[:80]}",
            invoice_payload=f"img_{prompt[:50]}",
            provider_token="",
            currency="XTR",
            prices=[LabeledPrice("Генерация", 5)]
        )

@bot.pre_checkout_query_handler(func=lambda query: True)
def pre_checkout(query):
    bot.answer_pre_checkout_query(query.id, ok=True)

@bot.message_handler(content_types=['successful_payment'])
def after_payment(message):
    payload = message.successful_payment.invoice_payload
    prompt = payload[4:] if payload.startswith("img_") else payload
    user_name = message.from_user.username or message.from_user.first_name
    bot.reply_to(message, "✅ Оплата получена! Генерирую...")
    generate_and_send(message, prompt, user_name)

def generate_and_send(message, prompt, user_name):
    try:
        response = requests.post(
            "https://api-inference.huggingface.co/models/black-forest-labs/FLUX.1-dev",
            headers={"Authorization": f"Bearer {HF_TOKEN}"},
            json={"inputs": prompt},
            timeout=30
        )
        if response.status_code == 200:
            temp_path = "temp_img.png"
            with open(temp_path, "wb") as f:
                f.write(response.content)
            bot.send_photo(message.chat.id, open(temp_path, "rb"))
            post_to_channel(temp_path, prompt, user_name)
        else:
            bot.send_message(message.chat.id, "❌ Ошибка генерации. Попробуй позже.")
    except Exception as e:
        bot.send_message(message.chat.id, f"⚠️ Ошибка: {str(e)[:100]}")

print("Бот запущен с авторепостом в канал...")
bot.infinity_polling()