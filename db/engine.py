"""Фабрики движка и сессий - единственная точка создания AsyncEngine.

SQLite не проверяет внешние ключи, пока на каждом соединении не включена
PRAGMA foreign_keys=ON. Без неё CASCADE/SET NULL/RESTRICT из схемы
молча не работают. На PostgreSQL огород не нужен - там FK всегда включены,
поэтому прагма вешается только для диалекта sqlite.

Вторая причина огорода: встроенный lower() в SQLite опускает регистр только
у ASCII - кириллица остаётся как есть, и поиск "овсян" не находил "Овсянка"
(repo.search_by_title). Поверх встроенной регистрируется Python-функция
lower() с полной Unicode-поддержкой. На PostgreSQL родной lower() уже
Unicode - переопределение не нужно.

Спринт 4, US9: DATABASE_URL теперь указывает на PostgreSQL
(postgresql+asyncpg://...). Для него пул настроен на долгоживущий процесс
бота: pool_pre_ping проверяет соединение перед выдачей из пула (после
ночного перезапуска базы/сети бот переподключится, а не упадёт на
устаревшем соединении), pool_recycle подменяет соединения старше 30 минут.
Для SQLite пул не настраивается вовсе: in-memory база живёт в единственном
соединении, и настройки пула на неё не действуют.
"""

from sqlalchemy import event
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)


def make_engine(url: str) -> AsyncEngine:
    # Пул - только для серверных СУБД. Проверка по префиксу, а не по
    # dialect.name: диалект узнаётся уже после создания движка, а URL
    # всегда начинается с имени СУБД (sqlite+aiosqlite, postgresql+asyncpg).
    engine_kwargs: dict = {}
    if not url.startswith("sqlite"):
        engine_kwargs = {
            "pool_pre_ping": True,  # проверка соединения перед выдачей из пула
            "pool_size": 5,
            "max_overflow": 5,
            "pool_recycle": 1800,  # снести соединение старше 30 минут
        }
    try:
        engine = create_async_engine(url, **engine_kwargs)
    except ModuleNotFoundError as exc:
        # Драйвер не установлен: без этого перехвата падает голым
        # ModuleNotFoundError без намёка, что ставить и зачем
        raise RuntimeError(
            f"Не установлен драйвер для {url!r}: {exc}. Для PostgreSQL: pip install asyncpg"
        ) from exc
    if engine.dialect.name == "sqlite":
        event.listens_for(engine.sync_engine, "connect")(_sqlite_on_connect)
    return engine


def _sqlite_on_connect(dbapi_conn, _connection_record) -> None:
    cursor = dbapi_conn.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()
    dbapi_conn.create_function("lower", 1, _unicode_lower)


def _unicode_lower(value):
    if value is None:
        return None
    return value.lower()


def make_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    # expire_on_commit=False: объекты можно читать после коммита -
    # хендлеры рендерят данные сразу после записи
    return async_sessionmaker(engine, expire_on_commit=False)
