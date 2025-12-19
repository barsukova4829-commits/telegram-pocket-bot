import os

# Токен бота (получите у @BotFather в Telegram)
# Создайте файл config.py и добавьте туда ваш токен:
# BOT_TOKEN = "ваш_токен_здесь"
BOT_TOKEN = os.getenv('BOT_TOKEN', '')
