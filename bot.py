from telegram import Update, ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes, ConversationHandler
import logging
import os
import aiohttp
import asyncio
from bs4 import BeautifulSoup
import re

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Состояния разговора
MAIN_MENU, CAR_INFO, SERVICE_TYPE, LOCATION, PHONE_NUMBER, NAME = range(6)

# URL формы CRM
CRM_FORM_URL = "https://ya7auto.ru/crm/form/iframe/1/"
CRM_SUBMIT_URL = "https://ya7auto.ru/crm/form/"

class UserSession:
    def __init__(self):
        self.car_info = None
        self.service_type = None
        self.location = None
        self.phone_number = None
        self.name = None

# Создаем словарь для хранения сессий пользователей
user_sessions = {}

# Токен бота
TOKEN = os.getenv('TELEGRAM_BOT_TOKEN', '8293060979:AAFJ4vK93ctszVyrBZfgVQkv4NyOCxHykVE')

def get_user_session(user_id):
    """Безопасное получение сессии пользователя"""
    if user_id not in user_sessions:
        user_sessions[user_id] = UserSession()
    return user_sessions[user_id]

async def submit_crm_form(session_data, user):
    """Отправка данных в CRM форму"""
    try:
        async with aiohttp.ClientSession() as http_session:
            # Сначала получаем форму для получения CSRF токена
            async with http_session.get(CRM_FORM_URL) as response:
                html = await response.text()
                soup = BeautifulSoup(html, 'html.parser')
                
                # Ищем CSRF токен
                csrf_token = None
                meta_tag = soup.find('meta', {'name': 'csrf-token'})
                if meta_tag:
                    csrf_token = meta_tag.get('content')
                
                # Ищем форму и её поля
                form = soup.find('form')
                if not form:
                    logger.error("Форма не найдена на странице")
                    return False
                
                # Подготавливаем данные для отправки
                form_data = {
                    'crm_form_id': '1',
                    'name': session_data.name or f"{user.first_name} {user.last_name or ''}",
                    'phone': session_data.phone_number,
                    'email': f"telegram_{user.id}@example.com",  # заглушка для email
                    'comment': f"Заявка из Telegram бота\n"
                             f"Клиент: {user.first_name} (@{user.username or 'нет'})\n"
                             f"Авто: {session_data.car_info}\n"
                             f"Услуга: {session_data.service_type}\n"
                             f"Филиал: {session_data.location}"
                }
                
                # Добавляем CSRF токен если найден
                if csrf_token:
                    form_data['_csrf'] = csrf_token
                
                # Отправляем POST запрос
                headers = {
                    'User-Agent': 'TelegramBot/1.0',
                    'Referer': CRM_FORM_URL,
                    'Content-Type': 'application/x-www-form-urlencoded',
                    'X-Requested-With': 'XMLHttpRequest'
                }
                
                async with http_session.post(CRM_SUBMIT_URL, data=form_data, headers=headers) as submit_response:
                    result = await submit_response.text()
                    logger.info(f"CRM ответ: {result}")
                    
                    # Проверяем успешность отправки
                    if submit_response.status == 200:
                        if 'success' in result.lower() or 'успешно' in result.lower():
                            return True
                        else:
                            # Пробуем парсить JSON ответ
                            try:
                                import json
                                data = json.loads(result)
                                if data.get('status') == 'success':
                                    return True
                            except:
                                pass
                    
                    return False
                    
    except Exception as e:
        logger.error(f"Ошибка отправки в CRM: {e}")
        return False

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user = update.effective_user
    
    # Инициализируем сессию пользователя
    session = get_user_session(user_id)
    
    welcome_text = (
        f"Добрый день, {user.first_name}!\n\n"
        "Напишите ваш вопрос или выберете нужный пункт меню\n\n"
        "Будем рады помочь вам с установкой и подбором оборудования на ваш авто!\n"
        "• У нас большой выбор оборудования\n"
        "• Мы являемся официальным партнером Pandora и StarLine\n"
        "• На все работы мы даем гарантию\n\n"
        "📍 <b>Наши контакты:</b>\n\n"
        "⏰ <b>Без выходных</b>\n"
        "09:00 - 19:00\n\n"
        "📍ул. Фадеева, 51А (Недалеко от тц Парк Хаус)\n"
        "<a href='tel:+79272679070'>+7 (927) 267-90-70</a>\n\n"
        "📍Московское ш., 16 км, 1А (Рядом с тц Интермебель)\n"
        "<a href='tel:+79371809633'>+7 (937) 180-96-33</a>"
    )
    
    keyboard = [
        [KeyboardButton("📍 Наши контакты")],
        [KeyboardButton("📝 Записаться на установку")]
    ]
    
    reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
    
    await update.message.reply_text(
        welcome_text, 
        reply_markup=reply_markup,
        parse_mode='HTML',
        disable_web_page_preview=True
    )
    return MAIN_MENU

async def handle_main_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    text = update.message.text
    
    if text == "📍 Наши контакты":
        contacts_text = (
            "📍 <b>Наши контакты:</b>\n\n"
            "⏰ <b>Без выходных</b>\n"
            "09:00 - 19:00\n\n"
            "📍ул. Фадеева, 51А (Недалеко от тц Парк Хаус)\n"
            "<a href='tel:+79272679070'>+7 (927) 267-90-70</a>\n\n"
            "📍Московское ш., 16 км, 1А (Рядом с тц Интермебель)\n"
            "<a href='tel:+79371809633'>+7 (937) 180-96-33</a>\n\n"
            "Выберите действие:"
        )
        
        keyboard = [
            [KeyboardButton("📝 Записаться на установку")],
            [KeyboardButton("⬅️ Назад в меню")]
        ]
        
        reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
        
        await update.message.reply_text(
            contacts_text,
            reply_markup=reply_markup,
            parse_mode='HTML',
            disable_web_page_preview=True
        )
        return MAIN_MENU
        
    elif text == "📝 Записаться на установку":
        await update.message.reply_text(
            "👤 <b>Для начала давайте познакомимся!</b>\n\n"
            "Пожалуйста, введите ваше имя:",
            parse_mode='HTML',
            reply_markup=ReplyKeyboardRemove()
        )
        return NAME
        
    elif text == "⬅️ Назад в меню":
        return await start(update, context)
        
    else:
        await update.message.reply_text(
            "Спасибо за ваше сообщение! Мы ответим вам в ближайшее время.\n"
            "Также вы можете записаться на установку через меню ниже:"
        )
        return await start(update, context)

async def handle_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    name = update.message.text
    
    # Сохраняем имя
    session = get_user_session(user_id)
    session.name = name
    
    await update.message.reply_text(
        "🚗 <b>Отлично!</b>\n\n"
        "Теперь введите марку, модель и год вашего автомобиля:\n"
        "<i>Например: Toyota Camry 2018</i>",
        parse_mode='HTML'
    )
    return CAR_INFO

async def handle_car_info(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    car_info = update.message.text
    
    # Сохраняем информацию об авто
    session = get_user_session(user_id)
    session.car_info = car_info
    
    keyboard = [
        ["Установка сигнализации", "Установка андроид-магнитолы"],
        ["Тонировка авто", "Установка автозвука"],
        ["Плановое ТО и Ремонт", "Антигравийная защита"],
        ["Ремонт брелка", "Установка камеры заднего вида"],
        ["Установка Парктроников", "⬅️ Назад"]
    ]
    
    reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
    
    await update.message.reply_text(
        "🔧 <b>Какая услуга вас интересует?</b>",
        reply_markup=reply_markup,
        parse_mode='HTML'
    )
    return SERVICE_TYPE

async def handle_service_type(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    service_type = update.message.text
    
    if service_type == "⬅️ Назад":
        await update.message.reply_text(
            "Пожалуйста, введите ваше имя:",
            reply_markup=ReplyKeyboardRemove()
        )
        return NAME
    
    # Сохраняем тип услуги
    session = get_user_session(user_id)
    session.service_type = service_type
    
    keyboard = [
        ["📍ул. Фадеева, 51А", "📍Московское ш., 16 км, 1А"],
        ["⬅️ Назад"]
    ]
    
    reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
    
    await update.message.reply_text(
        "🏢 <b>Выберите филиал:</b>",
        reply_markup=reply_markup,
        parse_mode='HTML'
    )
    return LOCATION

async def handle_location(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    location = update.message.text
    
    if location == "⬅️ Назад":
        keyboard = [
            ["Установка сигнализации", "Установка андроид-магнитолы"],
            ["Тонировка авто", "Установка автозвука"],
            ["Плановое ТО и Ремонт", "Антигравийная защита"],
            ["Ремонт брелка", "Установка камеры заднего вида"],
            ["Установка Парктроников", "⬅️ Назад"]
        ]
        
        reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
        
        await update.message.reply_text(
            "🔧 <b>Какая услуга вас интересует?</b>",
            reply_markup=reply_markup,
            parse_mode='HTML'
        )
        return SERVICE_TYPE
    
    # Сохраняем локацию
    session = get_user_session(user_id)
    session.location = location
    
    await update.message.reply_text(
        "📱 <b>Пожалуйста, введите ваш номер телефона для связи:</b>\n"
        "<i>Например: +7 927 123-45-67 или 89271234567</i>",
        parse_mode='HTML',
        reply_markup=ReplyKeyboardRemove()
    )
    return PHONE_NUMBER

async def handle_phone_number(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    phone_number = update.message.text
    user = update.effective_user
    
    # Сохраняем номер телефона
    session = get_user_session(user_id)
    session.phone_number = phone_number
    
    # Отправляем заявку в CRM
    crm_sent = await submit_crm_form(session, user)
    
    # Формируем сообщение для пользователя
    user_text = (
        f"{user.first_name}, спасибо вам за заявку! Мы свяжемся с вами в ближайшее время ✅\n\n"
        f"<b>Ваша заявка:</b>\n"
        f"👤 Имя: {session.name}\n"
        f"📱 Телефон: {phone_number}\n"
        f"🚗 Авто: {session.car_info}\n"
        f"🔧 Услуга: {session.service_type}\n"
        f"🏢 Филиал: {session.location}"
    )
    
    if not crm_sent:
        user_text += "\n\n⚠️ <i>При отправке заявки возникла техническая ошибка. Пожалуйста, позвоните нам напрямую.</i>"
    else:
        user_text += "\n\n✅ <i>Заявка успешно отправлена в нашу систему!</i>"
    
    await update.message.reply_text(
        user_text,
        parse_mode='HTML',
        reply_markup=ReplyKeyboardRemove()
    )
    
    # Очищаем сессию
    if user_id in user_sessions:
        user_sessions.pop(user_id)
    
    # Возвращаем в главное меню
    return await start(update, context)

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id in user_sessions:
        user_sessions.pop(user_id)
    
    await update.message.reply_text(
        "Диалог прерван. Для начала нового диалога введите /start",
        reply_markup=ReplyKeyboardRemove()
    )
    return ConversationHandler.END

async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик ошибок"""
    logger.error(f"Exception while handling an update: {context.error}", exc_info=context.error)
    
    if update and update.effective_message:
        try:
            await update.effective_message.reply_text(
                "⚠️ Произошла ошибка. Пожалуйста, начните заново с команды /start"
            )
        except Exception as e:
            logger.error(f"Failed to send error message: {e}")

def main():
    try:
        application = Application.builder().token(TOKEN).build()
        
        # Добавляем обработчик ошибок
        application.add_error_handler(error_handler)
        
        conv_handler = ConversationHandler(
            entry_points=[CommandHandler('start', start)],
            states={
                MAIN_MENU: [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_main_menu)],
                NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_name)],
                CAR_INFO: [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_car_info)],
                SERVICE_TYPE: [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_service_type)],
                LOCATION: [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_location)],
                PHONE_NUMBER: [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_phone_number)],
            },
            fallbacks=[CommandHandler('cancel', cancel)],
            per_message=False
        )
        
        application.add_handler(conv_handler)
        
        logger.info("Бот запущен...")
        application.run_polling()
        
    except Exception as e:
        logger.error(f"Failed to start bot: {e}", exc_info=True)

if __name__ == '__main__':
    main()