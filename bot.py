#!/usr/bin/env python3
import asyncio
import logging
import os
from dotenv import load_dotenv
from telegram.ext import Application, MessageHandler, filters, CommandHandler
from db.start_db import init_db
import db.messages_func as db
from buffer.buffer_manager import BufferManager
import handlers

logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)

logger = logging.getLogger(__name__)


def main() -> None:
    """Основная функция запуска бота"""
    load_dotenv()

    # Загрузка конфигурации
    USER_BOT_TOKEN = os.getenv("USER_BOT_TOKEN", "YOUR_USER_BOT_TOKEN_HERE")
    DB_NAME = os.getenv("DB_NAME", "business_bot.db")
    BUFFER_TIMEOUT = float(os.getenv("BUFFER_TIMEOUT", "60.0"))

    # Валидация
    if USER_BOT_TOKEN == "YOUR_USER_BOT_TOKEN_HERE":
        logger.error("❌ Необходимо установить USER_BOT_TOKEN в файле .env")
        return

    if BUFFER_TIMEOUT <= 0:
        logger.error(f"❌ BUFFER_TIMEOUT должен быть положительным числом, получено: {BUFFER_TIMEOUT}")
        return

    logger.info(f"⚙️  Конфигурация: DB_NAME='{DB_NAME}', BUFFER_TIMEOUT={BUFFER_TIMEOUT} сек.")

    # Синхронная инициализация БД
    logger.info("📦 Инициализация базы данных...")
    try:
        init_db()
        logger.info("✅ База данных инициализирована успешно")
    except Exception as e:
        logger.error(f"❌ Ошибка при инициализации БД: {e}")
        return

    # Асинхронная часть
    async def run_bot():
        logger.info("🤖 Создание Telegram Application...")
        application = Application.builder().token(USER_BOT_TOKEN).build()

        logger.info("🧠 Создание BufferManager...")
        buffer_manager = BufferManager(application, timeout=BUFFER_TIMEOUT)

        logger.info("🔄 Восстановление буферов из БД...")
        await buffer_manager.initialize()

        handlers.buffer_manager = buffer_manager

        application.add_handler(MessageHandler(
            filters.UpdateType.BUSINESS_MESSAGE & filters.TEXT,
            handlers.business_message_handler
        ))

        application.add_handler(CommandHandler("start", handlers.start_command))

        logger.info("✅ Бот запущен и ожидает сообщений...")
        logger.info("Нажмите Ctrl+C для остановки")

        await application.initialize()
        await application.start()
        await application.updater.start_polling()

        stop_event = asyncio.Event()
        await stop_event.wait()

        await application.updater.stop()
        await application.stop()

    try:
        asyncio.run(run_bot())
    except KeyboardInterrupt:
        logger.info("🛑 Бот остановлен пользователем")
    except Exception as e:
        logger.error(f"❌ Критическая ошибка: {e}")


if __name__ == "__main__":
    main()