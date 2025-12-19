import logging
import os
from pathlib import Path
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes
from semantic_search import search_formulas
from data import PHYSICS_DATA

# Получаем токен из переменной окружения
BOT_TOKEN = os.getenv('BOT_TOKEN')
if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN не установлен! Установите переменную окружения BOT_TOKEN на Render.")

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Путь к папке с материалами
MATERIALS_DIR = Path("материалы")

# Создаем структуру данных для материалов
MATERIALS_DATA = {}
if MATERIALS_DIR.exists():
    for file_path in sorted(MATERIALS_DIR.glob("*.pdf")):
        # Извлекаем название из имени файла (убираем расширение и номер)
        file_name = file_path.stem
        # Убираем номер в начале, если есть (например, "1. Теория" -> "Теория")
        if file_name and file_name[0].isdigit():
            parts = file_name.split(".", 1)
            if len(parts) > 1:
                file_name = parts[1].strip()
        
        # Если название уже есть, добавляем номер для уникальности
        original_name = file_name
        counter = 1
        while file_name in MATERIALS_DATA:
            file_name = f"{original_name} ({counter})"
            counter += 1
        
        MATERIALS_DATA[file_name] = str(file_path)

# Объединяем все разделы
ALL_SECTIONS = {**PHYSICS_DATA}
# if MATERIALS_DATA:
#     ALL_SECTIONS["Материалы"] = MATERIALS_DATA

# Создаем маппинги для коротких идентификаторов
SECTION_IDS = {idx: name for idx, name in enumerate(ALL_SECTIONS.keys())}
SECTION_NAMES = {name: idx for idx, name in enumerate(ALL_SECTIONS.keys())}

# Создаем маппинги для подразделов
SUBSECTION_IDS = {}
SUBSECTION_NAMES = {}
MATERIAL_IDS = {}  # Для материалов (файлов)
for section_name, subsections in ALL_SECTIONS.items():
    section_idx = SECTION_NAMES[section_name]
    if section_name == "Материалы":
        # Для материалов сохраняем пути к файлам
        for sub_idx, (sub_name, file_path) in enumerate(subsections.items()):
            key = f"{section_idx}_{sub_idx}"
            MATERIAL_IDS[key] = file_path
            SUBSECTION_IDS[key] = (section_name, sub_name)
    else:
        # Для обычных разделов
        for sub_idx, sub_name in enumerate(subsections.keys()):
            key = f"{section_idx}_{sub_idx}"
            SUBSECTION_IDS[key] = (section_name, sub_name)
            SUBSECTION_NAMES[(section_name, sub_name)] = key

# Логирование для отладки
logger.info(f"Созданы маппинги разделов: {SECTION_IDS}")
logger.info(f"Созданы маппинги подразделов: {SUBSECTION_IDS}")
# Выводим все ключи для проверки
for key, (sec, sub) in SUBSECTION_IDS.items():
    logger.info(f"  {key} -> {sec} / {sub}")


def get_main_menu():
    """Создает главное меню с разделами"""
    keyboard = []
    for idx, section in enumerate(ALL_SECTIONS.keys()):
        # Используем короткий ID вместо полного названия
        keyboard.append([InlineKeyboardButton(section, callback_data=f"s{idx}")])
    return InlineKeyboardMarkup(keyboard)


def get_section_menu(section_name):
    """Создает меню подразделов для выбранного раздела"""
    keyboard = []
    section_idx = SECTION_NAMES[section_name]
    for sub_idx, subsection in enumerate(ALL_SECTIONS[section_name].keys()):
        # Используем короткий ID: s{section_idx}_s{sub_idx}
        keyboard.append([InlineKeyboardButton(subsection, callback_data=f"s{section_idx}_s{sub_idx}")])
    # Кнопка "Назад"
    keyboard.append([InlineKeyboardButton("◀️ Назад к разделам", callback_data="back")])
    return InlineKeyboardMarkup(keyboard)


def get_subsection_content(section_name, subsection_name):
    """Возвращает содержимое подраздела (теория и формулы)"""
    if section_name not in PHYSICS_DATA:
        # Это не обычный раздел (возможно, материалы)
        return "", None
    
    content = PHYSICS_DATA[section_name][subsection_name]
    text = f"📖 **{subsection_name}**\n\n"
    text += content["теория"] + "\n\n"
    text += content["формулы"]
    
    # Кнопки навигации
    section_idx = SECTION_NAMES[section_name]
    keyboard = [
        [InlineKeyboardButton("◀️ Назад к подразделам", callback_data=f"s{section_idx}")],
        [InlineKeyboardButton("🏠 Главное меню", callback_data="back")]
    ]
    return text, InlineKeyboardMarkup(keyboard)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /start"""
    welcome_text = """
👋 **Добро пожаловать в бота-помощника по физике!**

Выберите раздел, который вас интересует:
    """
    await update.message.reply_text(
        welcome_text,
        reply_markup=get_main_menu(),
        parse_mode='Markdown'
    )


async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик нажатий на кнопки"""
    query = update.callback_query
    await query.answer()
    
    data = query.data
    
    if data == "back":
        # Возврат в главное меню
        welcome_text = """
👋 **Главное меню**

Выберите раздел, который вас интересует:
        """
        await query.edit_message_text(
            welcome_text,
            reply_markup=get_main_menu(),
            parse_mode='Markdown'
        )
    
    elif data.startswith("s") and "_s" in data:
        # Показать содержимое подраздела: формат s{section_idx}_s{sub_idx}
        try:
            parts = data[1:].split("_s")
            section_idx = int(parts[0])
            sub_idx = int(parts[1])
            key = f"{section_idx}_{sub_idx}"
            logger.info(f"Обработка подраздела: data={data}, key={key}, SUBSECTION_IDS keys={list(SUBSECTION_IDS.keys())}")
            if key not in SUBSECTION_IDS:
                logger.error(f"Ключ {key} не найден в SUBSECTION_IDS")
                await query.answer("Ошибка: подраздел не найден.", show_alert=True)
                return
            section_name, subsection_name = SUBSECTION_IDS[key]
            
            # Проверяем, это материал (PDF файл) или обычный раздел
            if section_name == "Материалы" and key in MATERIAL_IDS:
                # Отправляем PDF файл
                file_path = MATERIAL_IDS[key]
                if os.path.exists(file_path):
                    await query.answer("Отправляю материал...")
                    with open(file_path, 'rb') as file:
                        await query.message.reply_document(
                            document=file,
                            filename=os.path.basename(file_path),
                            caption=f"📄 **{subsection_name}**"
                        )
                    # Обновляем сообщение с кнопками навигации
                    section_idx = SECTION_NAMES[section_name]
                    keyboard = [
                        [InlineKeyboardButton("◀️ Назад к подразделам", callback_data=f"s{section_idx}")],
                        [InlineKeyboardButton("🏠 Главное меню", callback_data="back")]
                    ]
                    await query.edit_message_text(
                        f"📄 **{subsection_name}**\n\nМатериал отправлен!",
                        reply_markup=InlineKeyboardMarkup(keyboard),
                        parse_mode='Markdown'
                    )
                else:
                    await query.answer("Файл не найден.", show_alert=True)
            else:
                # Обычный раздел с текстом
                text, keyboard = get_subsection_content(section_name, subsection_name)
                
                # Проверка длины сообщения (лимит Telegram - 4096 символов)
                if len(text) > 4096:
                    # Разбиваем на части
                    part1 = text[:4090] + "\n\n..."
                    await query.edit_message_text(
                        part1,
                        reply_markup=keyboard,
                        parse_mode='Markdown'
                    )
                else:
                    try:
                        await query.edit_message_text(
                            text,
                            reply_markup=keyboard,
                            parse_mode='Markdown'
                        )
                    except Exception as e:
                        logger.error(f"Ошибка при отправке сообщения: {e}")
                        # Пробуем без Markdown
                        await query.edit_message_text(
                            text.replace('**', '').replace('*', ''),
                            reply_markup=keyboard
                        )
        except (ValueError, KeyError, IndexError) as e:
            logger.error(f"Ошибка обработки callback_data: {data}, ошибка: {e}")
            logger.error(f"SUBSECTION_IDS: {SUBSECTION_IDS}")
            await query.answer(f"Ошибка: {str(e)}. Попробуйте снова.", show_alert=True)
    
    elif data.startswith("s"):
        # Показать подразделы выбранного раздела: формат s{idx}
        try:
            section_idx = int(data[1:])
            section_name = SECTION_IDS[section_idx]
            menu_text = f"📚 **{section_name}**\n\nВыберите подраздел:"
            await query.edit_message_text(
                menu_text,
                reply_markup=get_section_menu(section_name),
                parse_mode='Markdown'
            )
        except (ValueError, KeyError):
            logger.error(f"Ошибка обработки callback_data: {data}")
            await query.answer("Ошибка. Попробуйте снова.", show_alert=True)


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /help"""
    help_text = """
📚 **Помощь по использованию бота**

Этот бот поможет вам изучить физику!

**Доступные команды:**
/start - Начать работу с ботом
/help - Показать эту справку

**Как пользоваться:**
1. Нажмите /start для начала работы
2. Выберите раздел физики (например, "Кинематика")
3. Выберите интересующий вас подраздел
4. Изучите теорию и формулы

**🔍 Поиск формул:**
Просто напишите, что ищете! Бот найдёт нужную формулу даже с опечатками.
Примеры: "скорость при падении", "закон ньютона", "формула теплоты"

**Доступные разделы:**
• Кинематика
• Тепловые явления
• Динамика
• Материалы (PDF файлы)

Приятного обучения! 🎓
    """
    await update.message.reply_text(help_text, parse_mode='Markdown')


async def search_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик текстовых сообщений - семантический поиск"""
    query = update.message.text.strip()
    
    if len(query) < 2:
        return
    
    results = search_formulas(query, top_k=5)
    
    if not results:
        await update.message.reply_text(
            "🔍 Ничего не найдено. Попробуйте другой запрос.",
            parse_mode='Markdown'
        )
        return
    
    # Создаём кнопки с результатами поиска
    keyboard = []
    for section, subsection, score in results:
        section_idx = SECTION_NAMES[section]
        sub_idx = list(ALL_SECTIONS[section].keys()).index(subsection)
        callback_data = f"s{section_idx}_s{sub_idx}"
        keyboard.append([InlineKeyboardButton(
            f"📖 {subsection} ({section})",
            callback_data=callback_data
        )])
    
    keyboard.append([InlineKeyboardButton("🏠 Главное меню", callback_data="back")])
    
    await update.message.reply_text(
        f"🔍 **Результаты поиска по запросу:** \"{query}\"\n\nВыберите раздел:",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode='Markdown'
    )


def main():
    """Основная функция запуска бота"""
    # Создаем приложение
    application = Application.builder().token(BOT_TOKEN).build()
    
    # Регистрируем обработчики
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CallbackQueryHandler(button_handler))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, search_handler))
    
    # Запускаем бота
    logger.info("Бот запущен!")
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == '__main__':
    main()

