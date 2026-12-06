"""Общие фикстуры тестов: чистая база, как у бота после миграций.

Фикстуру раньше держал каждый тест-файл у себя (test_repo.py, test_seed.py) -
новые файлы её не видели и падали с "fixture 'session' not found".
Теперь session живёт здесь, один раз, и доступна всем тестам.

Спринт 4, US9: по умолчанию тесты идут на SQLite in-memory - быстро и без
сервера, как раньше. Если задан TEST_DATABASE_URL, та же гонка повторяется
на настоящем PostgreSQL (CI делает это на каждый PR, локально - если
поднят docker compose):

    TEST_DATABASE_URL=postgresql+asyncpg://eat:eat@127.0.0.1:5432/eat_test \
        python -m pytest -q

Наполнение зеркалит боевую базу: 11 таблиц из метаданных + справочники из
data-миграции 381dc27f78d7_seed_reference_data.py. Если PO сменит состав
диет - поправить константы здесь И в миграции.
"""

import os

import pytest

from db.engine import make_engine, make_session_factory
from db.models import Base, Category, Diet

# Зеркалит data-миграцию справочников 381dc27f78d7 (там 4 категории,
# включая "Перекус" - состав менять только вместе с миграцией)
CATEGORIES = ("Завтрак", "Обед", "Ужин", "Перекус")
DIETS = ("Вегетарианское", "Веганское", "Без глютена", "Кето")

# SQLite in-memory - дефолт (никакого сервера не нужно);
# TEST_DATABASE_URL переключает фикстуру на PostgreSQL.
TEST_URL = os.getenv("TEST_DATABASE_URL", "sqlite+aiosqlite://")


@pytest.fixture(scope="session")
async def engine():
    """Единственный движок (и пул соединений) на весь запуск pytest.

    Создаётся один раз и закрывается в самом конце прогона. Соединения
    привязаны к event loop, на котором создались, поэтому цикл тоже один
    на прогон - см. asyncio_default_test_loop_scope в pyproject.toml.
    """
    engine = make_engine(TEST_URL)
    try:
        yield engine
    finally:
        await engine.dispose()


@pytest.fixture
async def session(engine):
    """Свежая база на каждый тест: все таблицы + справочники, FK включены.

    Изоляция тестов - не новым движком, а пересозданием схемы: перед каждым
    тестом таблицы сносятся и поднимаются заново, так что прогон, оборвавшийся
    посреди теста, не оставит мусор следующему. На in-memory SQLite база
    живёт в единственном соединении пула и умирает вместе с движком в конце
    прогона; на PostgreSQL тестовая база общая, и её чистит drop_all.
    """
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    factory = make_session_factory(engine)
    async with factory() as session:
        session.add_all([Category(name=name) for name in CATEGORIES])
        session.add_all([Diet(name=name) for name in DIETS])
        await session.commit()
        yield session
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
