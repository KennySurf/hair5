import asyncio
from typing import Dict, List, Optional
from telegram.ext import Application
import db.messages_func as db
import logging

logger = logging.getLogger(__name__)


class BufferManager:
    def __init__(self, application: Application, timeout: float = 60.0):
        """Инициализация менеджера буферов"""
        self.active_timers: Dict[int, asyncio.Task] = {}
        self.business_connections: Dict[int, str] = {}  # <-- Новое: храним business_connection_id
        self.application = application
        self.timeout = timeout
        self.lock = asyncio.Lock()

    async def initialize(self) -> None:
        """Восстанавливает буферы из БД при запуске бота"""
        try:
            buffered_users = await db.get_all_buffered_users()
            for user_id, business_connection_id, first_message_time in buffered_users:
                # Сохраняем в памяти
                self.business_connections[user_id] = business_connection_id
                elapsed_time = asyncio.get_event_loop().time() - first_message_time

                if elapsed_time >= self.timeout:
                    logger.info(f"⏰ Обрабатываем устаревший буфер для пользователя {user_id}")
                    await self._process_buffer(user_id)
                else:
                    remaining_time = self.timeout - elapsed_time
                    timer_task = asyncio.create_task(
                        self._timer_callback(user_id, remaining_time)
                    )
                    self.active_timers[user_id] = timer_task
                    logger.info(f"🔄 Восстановлен буфер для {user_id}, осталось {remaining_time:.1f} секунд")
        except Exception as e:
            logger.error(f"❌ Ошибка при инициализации буферов: {e}")

    async def add_message(self, user_id: int, content: str, business_connection_id: str,
                          username: Optional[str] = None) -> None:
        """Добавляет сообщение в буфер пользователя"""
        async with self.lock:
            try:
                await db.add_to_buffer(user_id, content, business_connection_id, username)
                logger.debug(f"➕ Добавлено сообщение в буфер {user_id}")

                # Сохраняем business_connection_id в памяти
                self.business_connections[user_id] = business_connection_id

                if user_id not in self.active_timers:
                    timer_task = asyncio.create_task(self._timer_callback(user_id))
                    self.active_timers[user_id] = timer_task
                    logger.info(f"📥 Создан новый буфер для пользователя {user_id} (таймаут {self.timeout} сек.)")
            except Exception as e:
                logger.error(f"❌ Ошибка при добавлении в буфер (user_id: {user_id}): {e}")

    async def _timer_callback(self, user_id: int, delay: Optional[float] = None) -> None:
        """Таймер для буфера"""
        if delay is None:
            delay = self.timeout

        try:
            await asyncio.sleep(delay)
            await self._process_buffer(user_id)
        except asyncio.CancelledError:
            logger.debug(f"⏱️ Таймер для {user_id} отменен")
        except Exception as e:
            logger.error(f"❌ Ошибка в таймере для {user_id}: {e}")

    async def _process_buffer(self, user_id: int) -> None:
        """Обрабатывает буфер пользователя"""
        async with self.lock:
            try:
                buffer_messages = await db.get_buffer_messages(user_id)

                if not buffer_messages:
                    logger.warning(f"⚠️ Буфер для {user_id} пустой")
                    self.active_timers.pop(user_id, None)
                    self.business_connections.pop(user_id, None)
                    return

                user_messages = [msg[1] for msg in buffer_messages]
                full_message = "\n\n".join(user_messages)

                logger.info(f"✅ Обработка буфера {user_id}: {len(user_messages)} сообщений")

                response_text = f"📨 Ваше сообщение получено:\n\n{full_message}"

                try:
                    # Отправляем через бизнес-аккаунт!
                    business_connection_id = self.business_connections.get(user_id)
                    if not business_connection_id:
                        logger.error(f"❌ Не найден business_connection_id для {user_id}")
                        return

                    await self.application.bot.send_message(
                        chat_id=user_id,
                        text=response_text,
                        business_connection_id=business_connection_id  # <-- Ключевой параметр!
                    )
                    logger.info(f"📤 Ответ отправлен пользователю {user_id} через бизнес-аккаунт")
                except Exception as e:
                    logger.error(f"❌ Ошибка отправки сообщения {user_id}: {e}")
                    response_text = ""

                await db.save_conversation(user_id, user_messages, response_text)
                await db.clear_buffer(user_id)
                self.active_timers.pop(user_id, None)
                self.business_connections.pop(user_id, None)

                logger.info(f"🗑️ Буфер для {user_id} очищен")
            except Exception as e:
                logger.error(f"❌ Ошибка при обработке буфера {user_id}: {e}")