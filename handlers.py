from telegram import Update
from telegram.ext import ContextTypes
import logging

logger = logging.getLogger(__name__)

buffer_manager = None


async def business_message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обрабатывает бизнес-сообщения от пользователей"""
    message = update.business_message

    if not message or not message.text:
        logger.debug("Получено пустое сообщение")
        return

    user_id = message.from_user.id
    message_text = message.text
    username = message.from_user.username
    business_connection_id = message.business_connection_id  # <-- Получаем из Telegram!

    if message_text.startswith('/'):
        logger.debug(f"Игнорируем команду от пользователя {user_id}")
        return

    try:
        # Передаем business_connection_id в менеджер
        await buffer_manager.add_message(user_id, message_text, business_connection_id, username)
        logger.info(f"Сообщение от {user_id} (@{username}) добавлено в буфер")
    except Exception as e:
        logger.error(f"❌ Ошибка при добавлении в буфер (user_id: {user_id}): {e}")


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обрабатывает команду /start"""
    message = update.business_message
    user_id = message.from_user.id

    try:
        await message.reply_text(
            "👋 Привет! Я бизнес-бот.\n\n"
            "Все ваши сообщения объединяются в течение минуты и обрабатываются вместе.\n"
            "Отправьте мне что-нибудь, чтобы проверить!"
        )
        logger.info(f"Отправлен ответ на /start пользователю {user_id}")
    except Exception as e:
        logger.error(f"❌ Ошибка при отправке ответа на /start (user_id: {user_id}): {e}")