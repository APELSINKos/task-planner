<div align="center">

<img src="frontend/icons/favicon.svg" alt="Планировщик задач" width="64" height="64">

# Планировщик задач

**Клиент-серверное веб-приложение для управления учебными и личными задачами**

<p>
  <a href="https://apelsinkos.github.io/task-planner/"><strong>Онлайн-демо (GitHub Pages)</strong></a>
  &nbsp;·&nbsp;
  <a href="https://apelsinkos.github.io/task-planner/about/">О разработчике</a>
  &nbsp;·&nbsp;
  <a href="https://apelsinkos.github.io/task-planner/api-docs/">Документация API</a>
  &nbsp;·&nbsp;
  <a href="https://apelsinkos.github.io/task-planner/api-docs/swagger.html">Swagger UI</a>
  &nbsp;·&nbsp;
  <a href="#запуск-в-docker">Запуск в Docker</a>
</p>

<p>
  <a href="https://github.com/APELSINKos/task-planner/actions/workflows/ci.yml">
    <img src="https://github.com/APELSINKos/task-planner/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI">
  </a>
  <img src="https://img.shields.io/badge/Python-3.12-3776ab?style=flat-square&logo=python&logoColor=white" alt="Python 3.12">
  <img src="https://img.shields.io/badge/FastAPI-0.115-0b6a55?style=flat-square&logo=fastapi&logoColor=white" alt="FastAPI">
  <img src="https://img.shields.io/badge/PostgreSQL-16-336791?style=flat-square&logo=postgresql&logoColor=white" alt="PostgreSQL 16">
  <img src="https://img.shields.io/badge/Docker-Compose-2496ed?style=flat-square&logo=docker&logoColor=white" alt="Docker Compose">
  <img src="https://img.shields.io/badge/version-1.2.1-0b6a55?style=flat-square" alt="Version 1.2.1">
  <img src="https://img.shields.io/badge/license-MIT-4b5a55?style=flat-square" alt="MIT License">
</p>

</div>

<br>

<p align="center">
  <img src="assets/hero-showcase.png" alt="Интерфейс планировщика задач на компьютере и смартфоне" width="100%">
</p>

---

## О проекте

Веб-приложение для планирования учебных и личных задач: категории с цветами, приоритеты, сроки выполнения с контролем просрочки, подзадачи, поиск, фильтрация, сортировка и сводная статистика.

Проект работает в двух независимых режимах:
- **Серверная версия (Docker Compose):** Nginx 1.27, FastAPI и PostgreSQL 16 с аутентификацией Bearer JWT (HS256), хешированием паролей `bcrypt` и полной изоляцией записей между пользователями.
- **Автономная витрина (GitHub Pages):** статический клиент (`docs/`) с локальным хранилищем браузера для быстрого ознакомления без установки Docker, страницей [«О разработчике»](https://apelsinkos.github.io/task-planner/about/) и [справочником REST API](https://apelsinkos.github.io/task-planner/api-docs/).

---

## Как проверить проект (сценарий для Code Review)

1. **Быстрая проверка в браузере (без установки):**
   - Откройте [онлайн-демо](https://apelsinkos.github.io/task-planner/), проверьте светлую и тёмную тему, интерактивный пример на стартовой странице и кнопку «Открыть демо-планировщик».
   - В рабочей области протестируйте поиск (`/`), очистку поиска (`×` или `Esc`), фильтры по статусу и приоритету, сортировку, создание задачи (`N`), добавление и удаление категорий, открытие карточки задачи с подзадачами.
   - Откройте [страницу о разработчике](https://apelsinkos.github.io/task-planner/about/) и [документацию API](https://apelsinkos.github.io/task-planner/api-docs/) (таблица маршрутов, `openapi.json` и интерактивный Swagger UI).
2. **Локальный запуск полного стека в Docker:**
   - Выполните `docker compose up --build -d` (работает сразу без создания `.env` и с копией `.env.example`).
   - Откройте `http://localhost:8080`, зарегистрируйте аккаунт, создайте категорию и задачу с подзадачами, перезагрузите страницу и проверьте сохранение в PostgreSQL.
   - Проверьте живой Swagger UI по адресу `http://localhost:8080/docs` и состояние БД на `http://localhost:8080/api/health`.
3. **Запуск автотестов:**
   - Прогоните `pytest` на SQLite и PostgreSQL 16 (команды приведены в разделе [«Тестирование»](#тестирование)).

---

## Ключевые возможности

<table>
  <tr>
    <td width="50%" valign="top">
      <h3>Планирование и структура</h3>
      <ul>
        <li>Полный CRUD задач и пользовательских цветовых категорий; для подзадач поддерживаются добавление, переключение выполнения и удаление.</li>
        <li>Поиск по заголовку и описанию (клавиша <code>/</code>, кнопка очистки <code>×</code> и <code>Esc</code>), фильтры по статусу, приоритету, просрочке и категории, сортировка по дате создания, сроку и приоритету.</li>
        <li>Счётчики задач (всего, активные, выполненные, просроченные) и общий прогресс выполнения в шапке рабочей области, а также счётчик найденных задач.</li>
        <li>Удаление категории сохраняет все связанные задачи (<code>ON DELETE SET NULL</code>); удаление задачи каскадно удаляет подзадачи (<code>ON DELETE CASCADE</code>).</li>
      </ul>
    </td>
    <td width="50%" valign="top">
      <h3>Интерфейс и адаптивность</h3>
      <ul>
        <li>Светлая и тёмная темы с синхронизацией между вкладками и подстраницами и плавным переходом через View Transitions API (при выключенном <code>prefers-reduced-motion</code>).</li>
        <li>Трёхэтапный скролл-сценарий на стартовой странице с кнопкой переключения этапов, интерактивная песочница с двухшаговой подсказкой и фоновое созвездие частиц на <code>&lt;canvas&gt;</code>.</li>
        <li>Плавные FLIP-переходы карточек списка задач при переключении статуса, сортировке и удалении.</li>
        <li>Мобильный интерфейс с горизонтальной лентой категорий и раскрывающейся шторкой управления.</li>
      </ul>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <h3>Доступность и PWA</h3>
      <ul>
        <li>Клавиатурная навигация: <code>/</code> (поиск), <code>N</code> (новая задача, EN/RU), <code>Space</code> (чекбоксы), <code>Tab</code> / <code>Shift+Tab</code> и <code>Escape</code> в модальных окнах с возвратом фокуса.</li>
        <li>Проверенный контраст основных текстов и кнопок планировщика ≥ 5.5:1 в обеих темах, зоны нажатия ≥ 44×44 px у ключевых элементов планировщика, поддержка <code>prefers-reduced-motion: reduce</code>.</li>
        <li>Переключатель видимости пароля в формах входа и регистрации, диалог подтверждения удаления с фокусом по умолчанию на «Отмена».</li>
        <li>PWA-манифест и Service Worker для кэширования статической оболочки без кэширования приватных ответов API.</li>
      </ul>
    </td>
    <td width="50%" valign="top">
      <h3>Бэкенд, безопасность и DevOps</h3>
      <ul>
        <li>21 операция REST API на 14 маршрутах (FastAPI + SQLAlchemy 2 + Pydantic v2 + Alembic), спецификация OpenAPI 3.1.</li>
        <li>Аутентификация Bearer JWT (HS256) с серверным отзывом токенов (<code>POST /api/auth/logout</code>), хеширование <code>bcrypt</code> (cost 12) с выравниванием времени входа, rate limiting (<code>429</code>), строгий CSP без inline-скриптов, защита от IDOR и NUL-символов.</li>
        <li>Контейнеризация через Docker Compose (PostgreSQL 16 + непривилегированный FastAPI с 2 воркерами + непривилегированный Nginx 1.27), привязка к <code>127.0.0.1</code>, лимиты ресурсов и проверки <code>healthcheck</code>.</li>
        <li>Скрипты резервного копирования и восстановления <code>pg_dump</code> / <code>psql</code> (Bash и PowerShell) и автоматический CI в GitHub Actions.</li>
      </ul>
    </td>
  </tr>
</table>

---

## Обзор интерфейса

### Стартовая страница (светлая и тёмная темы)

<table>
  <tr>
    <td width="50%"><img src="assets/landing-light.png" alt="Стартовая страница — светлая тема" width="100%"></td>
    <td width="50%"><img src="assets/landing-dark.png" alt="Стартовая страница — тёмная тема" width="100%"></td>
  </tr>
</table>

### Рабочая область

<table>
  <tr>
    <td width="50%"><img src="assets/workspace-light.png" alt="Рабочая область — светлая тема" width="100%"></td>
    <td width="50%"><img src="assets/workspace-dark.png" alt="Рабочая область — тёмная тема" width="100%"></td>
  </tr>
</table>

### Скролл-сценарий и интерактивный пример

<p align="center">
  <img src="assets/motion-showcase.png" alt="Скролл-сценарий и интерактивная песочница" width="100%">
</p>

### Мобильная адаптация и документация REST API

<table>
  <tr>
    <td width="55%"><img src="assets/mobile-showcase.png" alt="Мобильная версия интерфейса" width="100%"></td>
    <td width="45%"><img src="assets/swagger-api.png" alt="Swagger UI OpenAPI 3.1" width="100%"></td>
  </tr>
</table>

---

## Архитектура и база данных

### Схема развёртывания Docker Compose

```mermaid
flowchart LR
    U["Браузер пользователя"] -->|"HTTP :8080 (127.0.0.1)"| N["Nginx 1.27<br/>Статика + /api/ + /docs"]
    N -->|"/api/*, /docs, /openapi.json"| B["FastAPI (Python 3.12)<br/>REST API + JWT + SQLAlchemy 2"]
    B -->|"TCP :5432 (app-net)"| D[("PostgreSQL 16<br/>Том pgdata")]
    S["scripts/backup_db.* / restore_db.ps1"] -.->|"pg_dump / psql"| D
```

Порты PostgreSQL (`5432`) и FastAPI (`8000`) закрыты от внешней сети и доступны только внутри мостовой сети `app-net`. Во внешнюю среду (на `127.0.0.1:8080`) открыт только контейнер Nginx.

### ER-диаграмма базы данных

Схема управляется миграциями Alembic и включает 4 предметные таблицы (`users`, `categories`, `tasks`, `subtasks` — по принципам 3НФ с контролируемой денормализацией `tasks.is_completed`, синхронизированного со `status` через `CHECK`) и служебную таблицу отзыва JWT (`revoked_tokens`), с внешними ключами и функциональными индексами `lower()`:

```mermaid
erDiagram
    users ||--o{ categories : "владеет"
    users ||--o{ tasks : "создаёт"
    categories |o..o{ tasks : "классифицирует (SET NULL)"
    tasks ||--o{ subtasks : "содержит (CASCADE)"

    users {
        int id PK
        varchar(50) username UK
        varchar(120) email UK
        varchar(255) password_hash
        timestamptz created_at
    }

    categories {
        int id PK
        int user_id FK "ON DELETE CASCADE"
        varchar(60) name "UNIQUE(user_id, name)"
        varchar(7) color "#RRGGBB"
        timestamptz created_at
    }

    tasks {
        int id PK
        int user_id FK "ON DELETE CASCADE"
        int category_id FK "NULL, ON DELETE SET NULL"
        varchar(200) title
        text description
        varchar(16) priority "low | medium | high"
        varchar(16) status "todo | in_progress | done"
        boolean is_completed "синхронизировано со status"
        date due_date
        timestamptz created_at
        timestamptz updated_at
    }

    subtasks {
        int id PK
        int task_id FK "ON DELETE CASCADE"
        varchar(200) title
        boolean is_completed
        timestamptz created_at
    }

    revoked_tokens {
        varchar(64) jti PK
        timestamptz expires_at
    }
```

---

## Стек технологий

| Слой | Технологии |
|---|---|
| **Backend** | Python 3.12, FastAPI 0.115, Uvicorn, SQLAlchemy 2.0, Alembic, Pydantic v2, PyJWT, bcrypt, psycopg 3 |
| **База данных** | PostgreSQL 16 Alpine (production/Docker), SQLite (быстрые модульные тесты) |
| **Frontend** | HTML5 (семантика, WAI-ARIA), CSS3 (БЭМ, Grid/Flexbox, переменные тем), ES6+ Fetch API, Service Worker (PWA), без сторонних JS-фреймворков в планировщике |
| **Инфраструктура** | Docker Compose, Nginx 1.27, GitHub Actions CI, GitHub Pages, `pg_dump` / `psql` |
| **Тестирование** | `pytest`, `httpx` (`TestClient`), прогон на SQLite и PostgreSQL 16 + smoke-тест Docker Compose |

---

## Структура репозитория

```text
task-planner/
├── backend/
│   ├── app/
│   │   ├── main.py             # 21 операция REST API, OpenAPI 3.1, валидация, rate limiting и Swagger SRI
│   │   ├── models.py           # ORM-модели SQLAlchemy 2 (User, Category, Task, Subtask, RevokedToken)
│   │   ├── migrations.py       # Автоматическое применение миграций Alembic при старте
│   │   ├── schemas.py          # Строгие Pydantic v2 схемы (extra="forbid", StrictInt/StrictBool)
│   │   ├── auth.py             # bcrypt (cost 12) + Bearer JWT (HS256, jti, серверный отзыв)
│   │   ├── database.py         # Движок SQLAlchemy и сессии БД
│   │   └── config.py           # Настройки окружения и безопасная сборка URL БД
│   ├── alembic/                # Версионированные миграции схемы PostgreSQL
│   ├── tests/test_api.py       # Интеграционные и граничные автотесты pytest
│   ├── Dockerfile              # python:3.12-slim, непривилегированный appuser, 2 воркера, healthcheck
│   ├── .dockerignore           # Исключение локальных кэшей и .env из контекста сборки
│   └── requirements.txt
├── frontend/                   # Клиент для Docker + Nginx
│   ├── index.html              # Стартовая страница и рабочая область
│   ├── about/index.html        # Страница о разработчике (/about/)
│   ├── api-docs/               # Обзор REST API, openapi.json и статический Swagger UI
│   ├── css/styles.css          # Стили светлой и тёмной тем, mobile-first, БЭМ
│   ├── js/theme.js             # Единая синхронизация тем и View Transitions
│   ├── js/api.js               # REST-клиент Fetch API (JWT, PATCH, timeout, no-store)
│   ├── js/motion.js            # Скролл-сценарий, созвездие частиц и песочница
│   ├── js/app.js               # Контроллер рабочей области, FLIP-переходы, модальные окна
│   ├── js/about.js             # Внешний скрипт страницы /about/ (строгий CSP)
│   ├── js/api-docs.js          # Внешний скрипт каталога /api-docs/ (строгий CSP)
│   ├── js/swagger-page.js      # Внешний скрипт /api-docs/swagger.html (строгий CSP)
│   ├── sw.js                   # Service Worker (PWA)
│   ├── manifest.webmanifest    # PWA-манифест
│   ├── icons/ & images/        # Иконки PWA, OG-превью и растровые фоны WebP
│   ├── nginx.conf              # Обратный прокси, строгий CSP, rate limiting и =404
│   └── Dockerfile              # nginxinc/nginx-unprivileged:1.27-alpine + healthcheck
├── docs/                       # Публикация на GitHub Pages (с локальным адаптером docs/js/api.js)
├── scripts/
│   ├── backup_db.sh            # Резервное копирование PostgreSQL (Linux/macOS/Git Bash)
│   ├── backup_db.ps1           # Потоковое резервное копирование PostgreSQL (PowerShell)
│   └── restore_db.ps1          # Восстановление PostgreSQL из SQL-дампа (PowerShell)
├── assets/                     # Актуальные скриншоты для README
├── docker-compose.yml          # Оркестрация db + backend + frontend
├── .env.example                # Шаблон переменных окружения
└── .github/workflows/ci.yml    # CI: SQLite + PostgreSQL 16 + Docker smoke + сверка статики
```

---

## Запуск в Docker

Требуется установленный **Docker Desktop** (или Docker Engine + Compose v2).

```bash
git clone https://github.com/APELSINKos/task-planner.git
cd task-planner
docker compose up --build -d
```

При необходимости настройки параметров скопируйте `.env.example` в `.env` (пароль по умолчанию в `.env.example` совпадает с настройками `docker-compose.yml`, а URL подключения собирается программно через `SQLAlchemy URL.create`, поэтому спецсимволы в пароле обрабатываются корректно). Перед развёртыванием вне `localhost` задайте уникальные `JWT_SECRET` (длиной от 32 символов) и `POSTGRES_PASSWORD`, а также установите `ENVIRONMENT=production` (в production-режиме сервер проверяет оба секрета при старте и отключает публичные `/docs` и `/openapi.json`).

Проверка готовности контейнеров:

```bash
docker compose ps
curl http://localhost:8080/api/health
```

После запуска доступны:
- **Веб-приложение:** `http://localhost:8080`
- **О разработчике:** `http://localhost:8080/about/`
- **Справочник API:** `http://localhost:8080/api-docs/`
- **Живой Swagger UI:** `http://localhost:8080/docs`
- **Схема OpenAPI 3.1:** `http://localhost:8080/openapi.json`

### Резервное копирование и восстановление PostgreSQL

```bash
# Linux / macOS / Git Bash
./scripts/backup_db.sh

# Windows PowerShell
.\scripts\backup_db.ps1
.\scripts\restore_db.ps1 -DumpPath .\backups\<имя_дампа>.sql
```

Для смены пароля БД на уже существующем томе `pgdata` выполните `ALTER USER` внутри контейнера `db`, после чего обновите значение `POSTGRES_PASSWORD` в `.env` и перезапустите контейнеры (`docker compose up -d`).

---

## Основные маршруты REST API

Полное описание схем запросов и кодов ответов доступно в [статической документации](https://apelsinkos.github.io/task-planner/api-docs/), [Swagger UI](https://apelsinkos.github.io/task-planner/api-docs/swagger.html) и на `http://localhost:8080/docs`. Защищённые маршруты требуют заголовок `Authorization: Bearer <JWT>`.

| Группа | Метод и путь | Назначение |
|---|---|---|
| **Система** | `GET /api/health` | Проверка подключения к БД (`SELECT 1`), версии (`1.2.1`) и UTC-времени |
| **Аутентификация** | `POST /api/auth/register` | Регистрация (`bcrypt`), создание 3 стартовых категорий и выдача JWT |
| | `POST /api/auth/login` | Вход по логину или email без учёта регистра на стороне БД (`lower()`) и выдача JWT |
| | `POST /api/auth/logout` | Серверный отзыв текущего JWT-токена (таблица `revoked_tokens`, HTTP 204) |
| | `GET /api/auth/me` | Профиль текущего авторизованного пользователя |
| **Категории** | `GET /api/categories` | Список категорий текущего пользователя |
| | `POST /api/categories` | Создание категории (`name`, HEX-цвет `#RRGGBB`) |
| | `PUT / PATCH /api/categories/{category_id}` | Полное (`PUT`) или частичное (`PATCH`) обновление названия и цвета категории |
| | `DELETE /api/categories/{category_id}` | Удаление категории (`tasks.category_id → NULL`) |
| **Задачи** | `GET /api/tasks/stats` | Сводная статистика (`total`, `active`, `completed`, `overdue`, приоритеты; опционально `today`) |
| | `GET /api/tasks` | Список задач (`completed`, `overdue`, `status`, `priority`, `category_id`, `search`, `sort`, `today`, `limit`, `offset`, заголовок `X-Total-Count`) |
| | `POST /api/tasks` | Создание новой задачи |
| | `GET /api/tasks/{task_id}` | Детальная карточка задачи с категорией и подзадачами |
| | `PUT / PATCH /api/tasks/{task_id}` | Полное (`PUT`) или частичное (`PATCH`) обновление полей задачи с синхронизацией `status` и `is_completed` |
| | `PATCH /api/tasks/{task_id}/toggle` | Атомарное переключение выполнения (`done` ↔ `todo`) |
| | `DELETE /api/tasks/{task_id}` | Удаление задачи и всех её подзадач (`ON DELETE CASCADE`) |
| **Подзадачи** | `POST /api/tasks/{task_id}/subtasks` | Добавление подзадачи к задаче |
| | `PATCH /api/subtasks/{subtask_id}/toggle` | Атомарное переключение статуса подзадачи |
| | `DELETE /api/subtasks/{subtask_id}` | Удаление подзадачи |

---

## Тестирование

В репозитории автоматизированы два уровня проверок (запускаются в [GitHub Actions CI](.github/workflows/ci.yml)):

1. **Интеграционные и граничные тесты `pytest` (SQLite и PostgreSQL 16):** регистрация, вход с кириллицей, проверка JWT (просроченные, без `exp`, невалидный `sub`), CRUD категорий/задач/подзадач, каскадное удаление и `SET NULL`, изоляция данных между пользователями (IDOR → 404), экранирование `%` и `_` в поиске, отклонение NUL-символов (422), санитизация паролей в ошибках валидации, лимит `bcrypt` (72 байта UTF-8), проверка контракта OpenAPI 3.1.
2. **Проверки сборки и синхронности статики:** валидация `docker-compose.yml`, побайтовая сверка 21 общего статического файла между `frontend/` и `docs/`, живой smoke-тест Docker Compose (`/api/health`, `/about/`, `/api-docs/`, строгий `Content-Security-Policy`, возврат `404` для несуществующих маршрутов, совпадение `/openapi.json` и `/api-docs/openapi.json`, резервное копирование `pg_dump`).

Запуск тестов внутри работающего Docker-стека:

```bash
# 1. Быстрый прогон на SQLite (в памяти)
docker compose exec backend pytest -v

# 2. Полный прогон на отдельной временной базе PostgreSQL 16
docker compose exec -T db psql -U taskuser -d postgres -c "CREATE DATABASE taskplanner_test;"
docker compose exec -e ALLOW_TEST_DB_RESET=1 -e TEST_DATABASE_URL=postgresql+psycopg://taskuser:taskpass_change_me@db:5432/taskplanner_test backend pytest -v
docker compose exec -T db psql -U taskuser -d postgres -c "DROP DATABASE IF EXISTS taskplanner_test;"
```

*(Если в локальном `.env` задан собственный `POSTGRES_PASSWORD`, подставьте его в `TEST_DATABASE_URL`.)*

---

## Этапы разработки

| Версия | Основные изменения |
|---|---|
| [`v0.1.0`](https://github.com/APELSINKos/task-planner/tree/v0.1.0) | Схема БД PostgreSQL 16 (4 таблицы), FastAPI REST API, JWT + bcrypt, базовый набор автотестов `pytest` и OpenAPI |
| [`v0.2.0`](https://github.com/APELSINKos/task-planner/tree/v0.2.0) | Семантическая вёрстка HTML5/CSS3/БЭМ, Fetch API, PWA-манифест, Service Worker и автономное демо на GitHub Pages |
| [`v0.3.0`](https://github.com/APELSINKos/task-planner/tree/v0.3.0) | Сборка Docker Compose (PostgreSQL 16 + FastAPI + Nginx), скрипты `pg_dump`, обработка сетевых сбоев и GitHub Actions CI |
| [`v1.0.0`](https://github.com/APELSINKos/task-planner/tree/v1.0.0) | Светлая и тёмная темы, скролл-сценарий, интерактивный пример, локальные профили в демо, проверки доступности и мобильная адаптация |
| [`v1.1.0`](https://github.com/APELSINKos/task-planner/tree/v1.1.0) | Страница `/about/`, статический раздел `/api-docs/` + Swagger UI, фоновое созвездие частиц, редактирование категорий, `PATCH`-маршруты и `restore_db.ps1` |
| [`v1.1.1`](https://github.com/APELSINKos/task-planner/tree/v1.1.1) | Центрирование длинного скролл-сценария, локальные подсветки карточек, исправление навигации подстраниц и переноса URL в Swagger UI |
| [`v1.2.0`](https://github.com/APELSINKos/task-planner/tree/v1.2.0) | Усиление безопасности и конкурентности бэкенда (санитизация 422, защита от NUL-байтов, `URL.create`, `127.0.0.1`), защита от асинхронных гонок на клиенте, единая синхронизация тем, FLIP-переходы списка, индикатор демо-режима и счётчик поиска |
| [`v1.2.1`](https://github.com/APELSINKos/task-planner/tree/v1.2.1) | Устранение гонки `DELETE`/`PUT` категорий (`SELECT ... FOR UPDATE`), миграции Alembic и чистка индексов/CHECK-ограничений БД, серверный `POST /api/auth/logout`, rate limiting и выравнивание времени входа, строгий CSP без inline-скриптов, непривилегированный Nginx, строгая валидация Pydantic, параметр `today` и исправления адаптивной вёрстки (topbar, Swagger UI 375px, прокрутка сайдбара) |

Полная история изменений ведётся в [CHANGELOG.md](CHANGELOG.md). Проект распространяется под лицензией [MIT](LICENSE).
