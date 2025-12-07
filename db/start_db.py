from dotenv import load_dotenv
from os import getenv
import sqlite3

load_dotenv()

DB_NAME = getenv('DB_NAME', 'business_bot.db')


def init_db():
    """Синхронная инициализация БД с поддержкой миграций"""
    try:
        with sqlite3.connect(DB_NAME) as db:
            # 1. Таблица пользователей
            db.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    user_id INTEGER PRIMARY KEY,
                    username TEXT,
                    first_seen REAL NOT NULL,
                    last_activity REAL NOT NULL
                )
            """)

            # 2. История сообщений (user/assistant)
            db.execute("""
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    role TEXT NOT NULL CHECK(role IN ('user', 'assistant')),
                    content TEXT NOT NULL,
                    timestamp REAL NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(user_id)
                )
            """)

            # 3. Буферные сообщения
            db.execute("""
                CREATE TABLE IF NOT EXISTS buffer_messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    content TEXT NOT NULL,
                    timestamp REAL NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(user_id)
                )
            """)

            # 4. Метаданные буфера (с business_connection_id)
            db.execute("""
                CREATE TABLE IF NOT EXISTS buffer_metadata (
                    user_id INTEGER PRIMARY KEY,
                    business_connection_id TEXT NOT NULL,
                    first_message_time REAL NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(user_id)
                )
            """)

            # Проверяем, нужна ли миграция (для старых таблиц без business_connection_id)
            cursor = db.execute("PRAGMA table_info(buffer_metadata)")
            columns = [row[1] for row in cursor.fetchall()]

            if 'business_connection_id' not in columns:
                print("⚠️ Обнаружена старая версия таблицы buffer_metadata, выполняем миграцию...")
                # Создаем временную таблицу
                db.execute("""
                    CREATE TABLE buffer_metadata_new (
                        user_id INTEGER PRIMARY KEY,
                        business_connection_id TEXT NOT NULL,
                        first_message_time REAL NOT NULL,
                        FOREIGN KEY (user_id) REFERENCES users(user_id)
                    )
                """)
                # Копируем данные (с пустым business_connection_id для старых)
                db.execute("""
                    INSERT INTO buffer_metadata_new (user_id, business_connection_id, first_message_time)
                    SELECT user_id, '', first_message_time FROM buffer_metadata
                """)
                # Удаляем старую таблицу
                db.execute("DROP TABLE buffer_metadata")
                # Переименовываем новую
                db.execute("ALTER TABLE buffer_metadata_new RENAME TO buffer_metadata")
                print("✅ Миграция завершена")

            db.commit()
            print(f"✅ База данных '{DB_NAME}' успешно инициализирована")
    except Exception as e:
        print(f'❌ Ошибка при инициализации БД: {e}')
        raise