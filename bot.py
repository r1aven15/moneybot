import os
import json
import requests
import telebot
from telebot.types import LabeledPrice
from flask import Flask, request

# ========== КОНФИГУРАЦИЯ ==========
# Токен бота (можно взять из переменной окружения или вписать явно)
TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
HF_TOKEN = os.environ.get("HF_TOKEN")
CHANNEL_ID = os.environ.get("CHANNEL_ID", "@my_art_channel")

if not TOKEN or not HF_TOKEN:
    raise SystemExit("Set TELEGRAM_BOT_TOKEN and HF_TOKEN in environment")

bot = telebot.TeleBot(TOKEN)
app = Flask(__name__)

# Файл для хранения пользователей, получивших бесплатную картинку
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

# ========== ФУНКЦИИ БОТА (те же самые) ==========
def post_to_channel(photo_path, prompt, user_name=None):
    try:
        caption = f"🎨 Запрос: {prompt[:120]}\n#aiart"
        if user_name:
            caption += f"\nАвтор: {user_name}"
        with open(photo_path, "rb") as photo:
            bot.send_photo(CHANNEL_ID, photo, caption=caption)
    except Exception as e:
        print(f"Ошибка отправки в канал: {e}")

def generate_and_send(chat_id, prompt, user_name, is_free=False):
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
            # Отправляем пользователю
            bot.send_photo(chat_id, open(temp_path, "rb"))
            # Отправляем в канал
            post_to_channel(temp_path, prompt, user_name)
        else:
            bot.send_message(chat_id, "❌ Ошибка генерации. Попробуйте позже.")
    except Exception as e:
        bot.send_message(chat_id, f"⚠️ Ошибка: {str(e)[:100]}")

# ========== ОБРАБОТЧИКИ КОМАНД ==========
@bot.message_handler(commands=['start'])
def start(message):
    bot.send_message(
        message.chat.id,
        "Привет! Я рисую картинки по тексту.\n"
        "Первый раз — **бесплатно**! Напиши:\n"
        "/image кот в космосе\n\n"
        "За следующие картинки — 5 Telegram Stars 🌟\n\n"
        f"📢 Все работы публикуются в канале: {CHANNEL_ID}"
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
        generate_and_send(user_id, prompt, user_name)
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
    generate_and_send(message.chat.id, prompt, user_name)

# ========== ВЕБ-ХУК (FLASK) ==========
@app.route('/' + TOKEN, methods=['POST'])
def webhook():
    if request.headers.get('content-type') == 'application/json':
        json_string = request.get_data().decode('utf-8')
        update = telebot.types.Update.de_json(json_string)
        bot.process_new_updates([update])
        return 'OK', 200
    else:
        return 'Bad request', 400

@app.route('/')
def index():
    return 'Бот работает!', 200

# ========== ЗАПУСК ==========
if __name__ == '__main__':
    # Удаляем старый вебхук (на случай, если он был)
    bot.remove_webhook()
    # Устанавливаем новый вебхук. URL должен быть https://ВАШ_АДРЕС_RENDER/ТОКЕН
    # Адрес Render вы узнаете после деплоя (например, https://my-bot.onrender.com)
    # ПОКА ЧТО ОСТАВЬТЕ КАК ЕСТЬ, ПОТОМ ЗАМЕНИТЕ
    webhook_url = f"https://moneybot-ksz0.onrender.com"
    bot.set_webhook(url=webhook_url)
    # Запускаем Flask-сервер
    port = int(os.environ.get("PORT", 5000))
    app.run(host='0.0.0.0', port=port)
