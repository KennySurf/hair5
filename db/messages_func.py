import aiosqlite
import asyncio
from typing import List, Optional, Tuple
from dotenv import load_dotenv
from os import getenv

load_dotenv()

DB_NAME = getenv('DB_NAME', 'business_bot.db')


async def ensure_user_exists(user_id: int, username: Optional[str] = None) -> None:
    """Создает пользователя если не существует, обновляет last_activity"""
    try:
        current_time = asyncio.get_event_loop().time()
        async with aiosqlite.connect(DB_NAME) as db:
            await db.execute(
                """INSERT OR REPLACE INTO users 
                   (user_id, username, first_seen, last_activity) 
                   VALUES (?, 
                           COALESCE((SELECT username FROM users WHERE user_id = ?), ?),
                           COALESCE((SELECT first_seen FROM users WHERE user_id = ?), ?),
                           ?)""",
                (user_id, user_id, username, user_id, current_time, current_time)
            )
            await db.commit()
    except Exception as e:
        print(f'❌ Ошибка при создании/обновлении пользователя {user_id}: {e}')
        raise


async def add_to_buffer(user_id: int, content: str, business_connection_id: str,
                        username: Optional[str] = None) -> None:
    """Добавляет сообщение в буфер (с business_connection_id)"""
    try:
        current_time = asyncio.get_event_loop().time()
        async with aiosqlite.connect(DB_NAME) as db:
            await ensure_user_exists(user_id, username)

            # Добавляем сообщение в buffer_messages
            await db.execute(
                "INSERT INTO buffer_messages (user_id, content, timestamp) VALUES (?, ?, ?)",
                (user_id, content, current_time)
            )

            # Добавляем метаданные с business_connection_id
            await db.execute(
                "INSERT OR IGNORE INTO buffer_metadata (user_id, business_connection_id, first_message_time) VALUES (?, ?, ?)",
                (user_id, business_connection_id, current_time)
            )

            await db.commit()
    except Exception as e:
        print(f'❌ Ошибка при добавлении в буфер (user_id: {user_id}): {e}')
        raise


async def get_buffer_messages(user_id: int) -> List[Tuple[int, str, float]]:
    """Получает все сообщения из буфера для пользователя"""
    try:
        async with aiosqlite.connect(DB_NAME) as db:
            cursor = await db.execute(
                "SELECT id, content, timestamp FROM buffer_messages WHERE user_id = ? ORDER BY timestamp",
                (user_id,)
            )
            return await cursor.fetchall()
    except Exception as e:
        print(f'❌ Ошибка при получении буфера (user_id: {user_id}): {e}')
        return []


async def get_all_buffered_users() -> List[Tuple[int, str, float]]:
    """Получает всех пользователей с активными буферами (с business_connection_id)"""
    try:
        async with aiosqlite.connect(DB_NAME) as db:
            cursor = await db.execute(
                "SELECT user_id, business_connection_id, first_message_time FROM buffer_metadata"
            )
            return await cursor.fetchall()
    except Exception as e:
        print(f'❌ Ошибка при получении списка буферов: {e}')
        return []


async def get_business_connection_id(user_id: int) -> Optional[str]:
    """Получает business_connection_id для пользователя"""
    try:
        async with aiosqlite.connect(DB_NAME) as db:
            cursor = await db.execute(
                "SELECT business_connection_id FROM buffer_metadata WHERE user_id = ?",
                (user_id,)
            )
            row = await cursor.fetchone()
            return row[0] if row else None
    except Exception as e:
        print(f'❌ Ошибка при получении business_connection_id (user_id: {user_id}): {e}')
        return None


async def clear_buffer(user_id: int) -> List[str]:
    """Очищает буфер и возвращает список сообщений"""
    try:
        async with aiosqlite.connect(DB_NAME) as db:
            messages = await get_buffer_messages(user_id)
            content_list = [msg[1] for msg in messages]

            await db.execute("DELETE FROM buffer_messages WHERE user_id = ?", (user_id,))
            await db.execute("DELETE FROM buffer_metadata WHERE user_id = ?", (user_id,))
            await db.commit()

            return content_list
    except Exception as e:
        print(f'❌ Ошибка при очистке буфера (user_id: {user_id}): {e}')
        return []


async def save_conversation(user_id: int, user_messages: List[str], assistant_response: str) -> None:
    """Сохраняет обработанную историю в таблицу messages"""
    try:
        current_time = asyncio.get_event_loop().time()
        async with aiosqlite.connect(DB_NAME) as db:
            for msg in user_messages:
                await db.execute(
                    "INSERT INTO messages (user_id, role, content, timestamp) VALUES (?, 'user', ?, ?)",
                    (user_id, msg, current_time)
                )

            await db.execute(
                "INSERT INTO messages (user_id, role, content, timestamp) VALUES (?, 'assistant', ?, ?)",
                (user_id, assistant_response, current_time)
            )

            await db.commit()
    except Exception as e:
        print(f'❌ Ошибка при сохранении истории (user_id: {user_id}): {e}')
        raise