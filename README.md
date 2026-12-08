# 🍳 Eat! — Telegram-бот с рецептами

Учебный проект команды **«Бронированные вафельные стаканчики»**

Бот помогает быстро найти блюдо под свои цели: фильтрует рецепты по категории
(завтрак / обед / ужин), диетическим предпочтениям и диапазону калорийности,
показывает БЖУ и пошаговые инструкции. Рецепты можно сохранять в избранное,
оценивать и предлагать свои — после модерации они попадают в общий каталог.

## Возможности

- Каталог рецептов с фильтрами: категория, диета, диапазон калорийности
- Поиск по названию
- Карточка рецепта: БЖУ, калории, время приготовления, пошаговая инструкция
- Избранное
- Отзывы и оценки 1–5
- Предложение собственных рецептов
- Модерация предложенных рецептов (панель администратора внутри бота)

## Стек

| Слой | Технология |
|---|---|
| Бот | Python 3.12+, aiogram 3 |
| БД | PostgreSQL 16 (SQLAlchemy 2.0 async, Alembic); SQLite — для запуска без Docker |
| Конфигурация | pydantic-settings, .env |
| Качество | ruff, pytest + pytest-asyncio, GitHub Actions (SQLite + PostgreSQL) |

## Запуск

> Спринт 4: боевая база — PostgreSQL 16 из `docker-compose.yml`.
> Нужен [Docker](https://docs.docker.com/get-docker/). Без него — вариант
> на SQLite в конце раздела.

~~~bash
git clone https://github.com/KoTiKo43/eat-bot.git
cd eat-bot

py -3.12 -m venv .venv        # Linux: python3.12 -m venv .venv
.venv\Scripts\Activate.ps1    # Linux: source .venv/bin/activate

pip install -r requirements-dev.txt

docker compose up -d          # PostgreSQL 16: база eat на localhost:5432
docker compose ps             # ждать, пока db станет healthy (10-20 секунд
                              # после первого старта, база инициализируется)

cp .env.example .env          # вписать BOT_TOKEN от @BotFather;
                              # DATABASE_URL уже смотрит в базу из compose

alembic upgrade head          # таблицы + справочники категорий и диет
python -m db.seed             # три демо-рецепта
python -m bot                 # запуск бота (то же самое: python bot/main.py)
~~~

Полный перезалив демо-данных (сносит всё и пересоздаёт):

~~~bash
alembic downgrade base && alembic upgrade head && python -m db.seed
~~~

**Без Docker:** в `.env` закомментировать строку с `postgresql+asyncpg`
и раскомментировать `sqlite+aiosqlite` — миграции и сид создадут файл
`eat.db` в папке проекта.

## Как менять схему

Схема живёт в `db/models.py`, в базу попадает через миграции Alembic —
create_all в рантайме нет, только миграции:

~~~bash
# 1. правим db/models.py, затем:
alembic revision --autogenerate -m "что поменяли"
# 2. читаем сгенерированный файл в db/alembic/versions/ (автогенератор
#    не всеведущ, особо - про данные в справочниках)
# 3. применяем и проверяем:
alembic upgrade head
python -m pytest -q
~~~

Откат последней миграции — `alembic downgrade -1`, всей истории —
`alembic downgrade base`.

## Тесты

~~~bash
# Быстро, без сервера: SQLite in-memory
python -m pytest -q
~~~

Та же гонка на PostgreSQL — так делает CI на каждый PR, так же стоит
проверять локально правки схемы. Движок и пул соединений создаются один
раз на весь прогон: одно TCP-соединение к базе вместо по одному на каждый
тест, гонка быстрее и мягче для Docker.

~~~bash
# база поднята и healthy: docker compose up -d && docker compose ps
# тестовая база создаётся один раз:
docker compose exec db psql -U eat -c "CREATE DATABASE eat_test"

TEST_DATABASE_URL=postgresql+asyncpg://eat:eat@127.0.0.1:5432/eat_test \
  python -m pytest -q
~~~

Windows (PowerShell) вместо префикса `ПЕРЕМЕННАЯ=…`:

~~~powershell
docker compose exec db psql -U eat -c "CREATE DATABASE eat_test"   # один раз

$env:TEST_DATABASE_URL = "postgresql+asyncpg://eat:eat@127.0.0.1:5432/eat_test"
python -m pytest -q
~~~

Переменная живёт до закрытия терминала: проверили PostgreSQL — уберите её
(`Remove-Item Env:TEST_DATABASE_URL`), иначе и обычный запуск будет
ходить в базу из Docker. Подключение идёт по `127.0.0.1`, а не по
`localhost`: так исключается IPv6-петля `::1`, с которой порт-прокси
Docker на Windows иногда сбоит.

Порт 5432 занят другим PostgreSQL — например, нативным (служба Windows
`postgresql-x64-17` слушает тот же порт, и соединения достаются ему, а не
контейнеру). Симптом — тесты падают на подключении с
`connection was closed in the middle of operation`. Решение — другой
хост-порт для compose: `POSTGRES_PORT` в `.env` (docker compose сам читает
этот файл), оба URL указывают на тот же порт:

~~~dotenv
POSTGRES_PORT=5433
DATABASE_URL=postgresql+asyncpg://eat:eat@localhost:5433/eat
~~~

~~~bash
docker compose up -d     # пересоздать контейнер с новым портом
TEST_DATABASE_URL=postgresql+asyncpg://eat:eat@127.0.0.1:5433/eat_test \
  python -m pytest -q
~~~

## Структура проекта

~~~text
bot/                # хендлеры, клавиатуры, состояния FSM
db/                 # модели SQLAlchemy, миграции Alembic, сид-скрипт
tests/              # 61 тест pytest
docker-compose.yml  # локальный PostgreSQL 16
.github/            # CI: ruff + pytest (SQLite) + pytest (PostgreSQL)
~~~

## Как вносить изменения

1. Ветка от `master`: `git checkout -b feature/<имя>`.
2. Перед пушем: `ruff check .`, `ruff format --check .`, `python -m pytest -q`.
3. PR в `master`, один approval от товарища по команде, зелёный CI.
4. Мерж кнопкой **Create a merge commit** (не squash): история спринтов
   остаётся видна в графе коммитов.

## Команда

| Участник | Роль |
|---|---|
| Степанова Анастасия | Product Owner |
| Макаров Ярослав | Scrum Master |
| Курмакаев Ильхам | Developer |
| Акимов Никита | Developer / Database Admin |
