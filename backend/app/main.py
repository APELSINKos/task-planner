"""FastAPI application entry point and REST API endpoints."""

from collections import deque
from contextlib import asynccontextmanager
from datetime import date, datetime, timezone
import ipaddress
import logging
import threading
import time
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Path, Query, Request, Response, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import AfterValidator, BeforeValidator
from sqlalchemy import and_, case, func, or_, select, text, update
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session, joinedload, selectinload
from sqlalchemy.orm.exc import StaleDataError

from app.auth import (
    DUMMY_PASSWORD_HASH,
    create_access_token,
    get_current_auth,
    get_current_user,
    hash_password,
    revoke_token_payload,
    verify_password,
)
from app.config import settings
from app.database import Base, engine, get_db
from app.models import Category, Subtask, Task, User, utc_now
from app.schemas import (
    MAX_INT32_ID,
    CategoryCreate,
    CategoryOut,
    CategoryUpdate,
    ErrorOut,
    HealthOut,
    PriorityType,
    SortType,
    StatusType,
    SubtaskCreate,
    SubtaskOut,
    TaskCreate,
    TaskOut,
    TaskPut,
    TaskStatsOut,
    TaskUpdate,
    TokenOut,
    UserLogin,
    UserOut,
    UserRegister,
    _validate_strict_iso_date,
)

DEFAULT_CATEGORIES = [
    ("Учёба", "#2563eb"),
    ("Работа", "#0b6a55"),
    ("Личное", "#b45309"),
]

OPENAPI_TAGS = [
    {
        "name": "Система",
        "description": "Проверка работоспособности API, версии сервиса и подключения к PostgreSQL.",
    },
    {
        "name": "Аутентификация",
        "description": "Регистрация (создаёт 3 стартовые категории), вход по логину или email, выход с отзывом JWT и профиль пользователя по Bearer JWT (HS256).",
    },
    {
        "name": "Категории",
        "description": "Полный CRUD цветовых категорий пользователя (при удалении у задач срабатывает ON DELETE SET NULL).",
    },
    {
        "name": "Задачи",
        "description": "Полный CRUD задач, быстрое переключение выполнения, поиск, фильтрация (включая overdue), пагинация, сортировка и SQL-статистика.",
    },
    {
        "name": "Подзадачи",
        "description": "Декомпозиция задач на шаги (при удалении задачи срабатывает ON DELETE CASCADE).",
    },
]

ERR_401 = {401: {"model": ErrorOut, "description": "Отсутствует, повреждён, отозван или истёк Bearer JWT-токен"}}
ERR_401_LOGIN = {401: {"model": ErrorOut, "description": "Неверный логин или пароль"}}
ERR_404 = {404: {"model": ErrorOut, "description": "Ресурс не найден или принадлежит другому пользователю"}}
ERR_409_USER = {409: {"model": ErrorOut, "description": "Пользователь с таким именем или email уже существует"}}
ERR_409_CATEGORY = {409: {"model": ErrorOut, "description": "Категория с таким названием уже существует"}}
ERR_429 = {429: {"model": ErrorOut, "description": "Слишком много попыток — повторите позже"}}
ERR_503 = {503: {"model": ErrorOut, "description": "База данных временно недоступна"}}

logger = logging.getLogger(__name__)

DEFAULT_JWT_SECRETS = {
    "dev-secret-change-in-production-32bytes",
    "change_me_jwt_secret_key_at_least_32_chars",
}
DEFAULT_POSTGRES_PASSWORDS = {
    "taskpass_change_me",
    "change_me_strong_password",
}

SWAGGER_UI_VERSION = "5.36.0"
SWAGGER_CSS_SRI = "sha384-z/AtSaOHGn5MJ5auAHXUypohywlIWLBZo1jeGmhdpVIbCnFhxAH92cwdV41oyINc"
SWAGGER_JS_SRI = "sha384-fUpRgC19yPykTqzdrUbdAg8NTiu16NEKf9U12J+IJWCg8/1mEI8f2+PEIz60Wyd+"

_rate_limit_lock = threading.Lock()
_auth_attempts: dict[str, deque[float]] = {}


def _reset_rate_limiter() -> None:
    with _rate_limit_lock:
        _auth_attempts.clear()


_TRUSTED_PROXY_NETWORKS = (
    ipaddress.ip_network("127.0.0.0/8"),
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
    ipaddress.ip_network("::1/128"),
    ipaddress.ip_network("fc00::/7"),
)


def _is_trusted_proxy_ip(host: str | None) -> bool:
    if not host:
        return False
    try:
        addr = ipaddress.ip_address(host)
        return any(addr in net for net in _TRUSTED_PROXY_NETWORKS)
    except ValueError:
        return False


def _resolve_rate_limit_key(request: Request) -> str:
    peer_ip = request.client.host if request.client else None
    if _is_trusted_proxy_ip(peer_ip):
        forwarded = (request.headers.get("x-real-ip") or "").strip()
        if forwarded:
            return forwarded[:64]
    return (peer_ip or "unknown")[:64]


def _check_auth_rate_limit(request: Request) -> None:
    limit = settings.auth_rate_limit_per_minute
    if limit <= 0:
        return
    client_ip = _resolve_rate_limit_key(request)
    now = time.monotonic()
    window = 60.0
    with _rate_limit_lock:
        if len(_auth_attempts) >= 4096 and client_ip not in _auth_attempts:
            stale = [k for k, q in _auth_attempts.items() if not q or now - q[-1] >= window]
            for k in stale:
                del _auth_attempts[k]
            if len(_auth_attempts) >= 4096:
                oldest_key = min(_auth_attempts, key=lambda k: _auth_attempts[k][-1])
                del _auth_attempts[oldest_key]
        bucket = _auth_attempts.setdefault(client_ip, deque())
        while bucket and now - bucket[0] >= window:
            bucket.popleft()
        if len(bucket) >= limit:
            retry_after = max(1, int(window - (now - bucket[0])) + 1)
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Слишком много попыток входа или регистрации. Повторите чуть позже.",
                headers={"Retry-After": str(retry_after)},
            )
        bucket.append(now)


StrictDateQuery = Annotated[
    date | None,
    Query(
        description="Опциональная локальная дата клиента (ГГГГ-ММ-ДД) для точного расчёта просрочки",
    ),
    BeforeValidator(_validate_strict_iso_date),
]


def _validate_search_query(value: str | None) -> str | None:
    if value is not None and "\x00" in value:
        raise ValueError("Поисковый запрос содержит недопустимый нулевой символ")
    return value


SearchQueryType = Annotated[
    str | None,
    Query(
        max_length=100,
        description="Поиск по подстроке в названии и описании (спецсимволы `%` и `_` экранируются)",
    ),
    AfterValidator(_validate_search_query),
]


def _localize_validation_message(err: dict) -> str:
    msg = str(err.get("msg", "Ошибка валидации"))
    if msg.startswith("Value error, "):
        return msg[len("Value error, "):]
    err_type = str(err.get("type", ""))
    lower = msg.lower()
    if "not a valid email address" in lower or err_type == "value_error" and "email" in lower:
        return "Укажите корректный адрес электронной почты"
    if err_type == "extra_forbidden":
        return "Передано неподдерживаемое поле запроса"
    if err_type == "missing":
        return "Не указано обязательное поле"
    if err_type in {"int_type", "int_parsing"}:
        return "Ожидается целое число"
    if err_type in {"bool_type", "bool_parsing"}:
        return "Ожидается логическое значение (true или false)"
    if err_type in {"date_type", "date_parsing", "date_from_datetime_parsing"}:
        return "Укажите корректную дату в формате ГГГГ-ММ-ДД"
    if err_type == "string_too_short":
        return "Значение слишком короткое"
    if err_type == "string_too_long":
        return "Значение превышает допустимую длину"
    if err_type == "string_type":
        return "Ожидается текстовая строка"
    if err_type == "string_pattern_mismatch":
        return "Значение не соответствует требуемому формату"
    if err_type == "literal_error":
        return "Передано недопустимое значение поля"
    if err_type in {"greater_than_equal", "less_than_equal"}:
        return "Значение выходит за допустимый диапазон"
    return msg


def _serialize_task(task: Task, ref_today: date | None = None) -> TaskOut:
    out = TaskOut.model_validate(task)
    if ref_today is not None:
        out._reference_today = ref_today
    return out


def _validate_production_config() -> None:
    jwt_trimmed = settings.jwt_secret.strip()
    if not settings.is_production:
        if jwt_trimmed in DEFAULT_JWT_SECRETS:
            logger.warning(
                "Using default development JWT_SECRET; set a strong unique JWT_SECRET in production."
            )
        return
    if len(jwt_trimmed) < 32 or jwt_trimmed in DEFAULT_JWT_SECRETS:
        raise RuntimeError(
            "Default JWT_SECRET is forbidden when ENVIRONMENT=production; set a unique JWT_SECRET."
        )
    db_url = settings.resolved_database_url
    parsed_db_url = make_url(db_url) if isinstance(db_url, str) else db_url
    pg_password = (parsed_db_url.password or "").strip()
    if parsed_db_url.drivername.startswith("postgresql") and (
        not pg_password or pg_password in DEFAULT_POSTGRES_PASSWORDS
    ):
        raise RuntimeError(
            "Default POSTGRES_PASSWORD is forbidden when ENVIRONMENT=production; set a unique POSTGRES_PASSWORD."
        )


@asynccontextmanager
async def lifespan(_app: FastAPI):
    _validate_production_config()
    if engine.dialect.name == "sqlite":
        Base.metadata.create_all(bind=engine)
    yield
    engine.dispose()


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    summary="Клиент-серверный планировщик задач с JWT-аутентификацией и PostgreSQL 16",
    description=(
        "REST API для веб-приложения «Планировщик задач»: регистрация, вход и выход по Bearer JWT (HS256), "
        "персональные цветовые категории, задачи с приоритетами и сроками, подзадачи, "
        "поиск/фильтрация/сортировка/пагинация и сводная статистика.\n\n"
        "Для проверки защищённых маршрутов в Swagger UI выполните `POST /api/auth/register` или "
        "`POST /api/auth/login`, скопируйте `access_token` и нажмите **Authorize** в правом верхнем углу."
    ),
    openapi_tags=OPENAPI_TAGS,
    license_info={"name": "MIT", "url": "https://opensource.org/licenses/MIT"},
    docs_url=None,
    redoc_url=None,
    openapi_url=None if settings.is_production else "/openapi.json",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials="*" not in settings.cors_origin_list,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
    expose_headers=["X-Total-Count", "Retry-After"],
)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(_request, exc: RequestValidationError):
    """Return localized validation details without echoing raw user input (such as passwords)."""
    sanitized = [
        {
            "type": err.get("type", "value_error"),
            "loc": list(err.get("loc", ())),
            "msg": _localize_validation_message(err),
        }
        for err in exc.errors()
    ]
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={"detail": sanitized},
    )


if not settings.is_production:

    @app.get("/docs", include_in_schema=False)
    def custom_swagger_ui():
        html = f"""<!DOCTYPE html>
<html lang="ru">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{settings.app_name} — Swagger UI</title>
  <link rel="icon" href="/icons/favicon.svg" type="image/svg+xml">
  <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/swagger-ui-dist@{SWAGGER_UI_VERSION}/swagger-ui.css" integrity="{SWAGGER_CSS_SRI}" crossorigin="anonymous">
</head>
<body>
  <div id="swagger-ui"></div>
  <script src="https://cdn.jsdelivr.net/npm/swagger-ui-dist@{SWAGGER_UI_VERSION}/swagger-ui-bundle.js" integrity="{SWAGGER_JS_SRI}" crossorigin="anonymous"></script>
  <script src="/docs/init.js"></script>
</body>
</html>"""
        return HTMLResponse(content=html)

    @app.get("/docs/init.js", include_in_schema=False)
    def custom_swagger_init():
        js = (
            'window.SwaggerUIBundle({'
            'url: "/openapi.json",'
            'dom_id: "#swagger-ui",'
            'persistAuthorization: true,'
            'displayRequestDuration: true,'
            'docExpansion: "list",'
            'validatorUrl: null'
            '});\n'
        )
        return Response(content=js, media_type="application/javascript; charset=utf-8")


def _get_user_category_or_404(db: Session, user_id: int, category_id: int, for_update: bool = False) -> Category:
    stmt = select(Category).where(Category.id == category_id, Category.user_id == user_id)
    if for_update and db.bind is not None and db.bind.dialect.name != "sqlite":
        stmt = stmt.with_for_update()
    category = db.execute(stmt).scalar_one_or_none()
    if category is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Категория не найдена")
    return category


def _get_user_task_or_404(db: Session, user_id: int, task_id: int) -> Task:
    stmt = (
        select(Task)
        .options(joinedload(Task.category), selectinload(Task.subtasks))
        .where(Task.id == task_id, Task.user_id == user_id)
    )
    task = db.execute(stmt).scalar_one_or_none()
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Задача не найдена")
    return task


def _get_user_subtask_or_404(db: Session, user_id: int, subtask_id: int) -> Subtask:
    stmt = (
        select(Subtask)
        .join(Task, Subtask.task_id == Task.id)
        .where(Subtask.id == subtask_id, Task.user_id == user_id)
    )
    subtask = db.execute(stmt).scalar_one_or_none()
    if subtask is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Подзадача не найдена")
    return subtask


def _validate_user_category(db: Session, user_id: int, category_id: int | None) -> None:
    if category_id is None:
        return
    exists = db.execute(
        select(Category.id).where(Category.id == category_id, Category.user_id == user_id)
    ).scalar_one_or_none()
    if exists is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Указанная категория не найдена",
        )


def _apply_category_update(
    db: Session,
    user_id: int,
    category_id: int,
    payload: CategoryCreate | CategoryUpdate,
) -> Category:
    category = _get_user_category_or_404(db, user_id, category_id, for_update=True)

    if payload.name is not None:
        duplicate_category = db.execute(
            select(Category.id).where(
                Category.user_id == user_id,
                Category.id != category_id,
                func.lower(Category.name) == func.lower(payload.name),
            )
        ).first()
        if duplicate_category is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Категория с таким названием уже существует",
            )
        category.name = payload.name

    if payload.color is not None:
        category.color = payload.color

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Категория с таким названием уже существует",
        )
    except StaleDataError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Категория не найдена")
    db.refresh(category)
    return category


def _apply_task_update(
    db: Session,
    user_id: int,
    task_id: int,
    payload: TaskPut | TaskUpdate,
    full_replace: bool = False,
) -> Task:
    stmt = select(Task).where(Task.id == task_id, Task.user_id == user_id)
    if db.bind is not None and db.bind.dialect.name != "sqlite":
        stmt = stmt.with_for_update()
    task = db.execute(stmt).scalar_one_or_none()
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Задача не найдена")

    if full_replace:
        _validate_user_category(db, user_id, payload.category_id)
        task.title = payload.title
        task.description = payload.description
        task.category_id = payload.category_id
        task.priority = payload.priority
        task.due_date = payload.due_date
        task.status = payload.status
        task.is_completed = payload.status == "done"
    else:
        fields = payload.model_fields_set
        if "category_id" in fields:
            _validate_user_category(db, user_id, payload.category_id)
            task.category_id = payload.category_id
        if "title" in fields and payload.title is not None:
            task.title = payload.title
        if "description" in fields:
            task.description = payload.description
        if "priority" in fields and payload.priority is not None:
            task.priority = payload.priority
        if "due_date" in fields:
            task.due_date = payload.due_date

        has_status = "status" in fields and payload.status is not None
        has_completed = "is_completed" in fields and payload.is_completed is not None
        if has_status:
            task.status = payload.status
            task.is_completed = payload.status == "done"
        elif has_completed:
            task.is_completed = payload.is_completed
            task.status = "done" if payload.is_completed else ("todo" if task.status == "done" else task.status)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Указанная категория не найдена",
        )
    except StaleDataError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Задача не найдена")
    return _get_user_task_or_404(db, user_id, task.id)


@app.get(
    "/api/health",
    response_model=HealthOut,
    tags=["Система"],
    summary="Проверка состояния API и БД",
    responses=ERR_503,
)
def healthcheck(db: Session = Depends(get_db)):
    """Выполняет тестовый запрос `SELECT 1` к базе данных и возвращает версию сервиса и UTC-время."""
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="База данных недоступна",
        )
    return HealthOut(
        status="ok",
        database="connected",
        version=settings.app_version,
        timestamp=datetime.now(timezone.utc),
    )


@app.post(
    "/api/auth/register",
    response_model=TokenOut,
    status_code=status.HTTP_201_CREATED,
    tags=["Аутентификация"],
    summary="Регистрация пользователя и выдача JWT",
    responses={**ERR_409_USER, **ERR_429},
)
def register(payload: UserRegister, request: Request, db: Session = Depends(get_db)):
    """Создаёт учётную запись с bcrypt-хешем пароля, 3 стартовые категории и возвращает JWT-токен."""
    _check_auth_rate_limit(request)

    duplicate = (
        db.execute(
            select(User.id).where(
                or_(
                    func.lower(User.email) == func.lower(payload.email),
                    func.lower(User.email) == func.lower(payload.username),
                    func.lower(User.username) == func.lower(payload.username),
                    func.lower(User.username) == func.lower(payload.email),
                )
            )
        ).first()
        is not None
    )

    if duplicate:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Пользователь с таким именем или email уже существует",
        )

    # End read transaction before CPU-heavy bcrypt hashing so DB connection is not held idle in transaction
    db.rollback()
    password_hash = hash_password(payload.password)

    user = User(
        username=payload.username,
        email=payload.email,
        password_hash=password_hash,
    )
    try:
        db.add(user)
        db.flush()

        for cat_name, cat_color in DEFAULT_CATEGORIES:
            db.add(Category(user_id=user.id, name=cat_name, color=cat_color))

        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Пользователь с таким именем или email уже существует",
        )
    db.refresh(user)

    token = create_access_token(user.id)
    return TokenOut(access_token=token, user=UserOut.model_validate(user))


@app.post(
    "/api/auth/login",
    response_model=TokenOut,
    tags=["Аутентификация"],
    summary="Вход по логину или email",
    responses={**ERR_401_LOGIN, **ERR_429},
)
def login(payload: UserLogin, request: Request, db: Session = Depends(get_db)):
    """Проверяет пароль (bcrypt) по логину или email без учёта регистра на стороне БД и выдаёт JWT."""
    _check_auth_rate_limit(request)

    candidates = [
        (row.id, row.password_hash)
        for row in db.execute(
            select(User.id, User.password_hash).where(
                or_(
                    func.lower(User.email) == func.lower(payload.login),
                    func.lower(User.username) == func.lower(payload.login),
                )
            )
        ).all()
    ]
    # Release read transaction before CPU-bound bcrypt verification
    db.rollback()

    if not candidates:
        # Equalize response timing with bcrypt verification to avoid username enumeration
        verify_password(payload.password, DUMMY_PASSWORD_HASH)
        matched_user_id = None
    else:
        matched_user_id = next(
            (uid for uid, pwd_hash in candidates if verify_password(payload.password, pwd_hash)),
            None,
        )

    user = db.get(User, matched_user_id) if matched_user_id is not None else None

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Неверный логин или пароль",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = create_access_token(user.id)
    return TokenOut(access_token=token, user=UserOut.model_validate(user))


@app.post(
    "/api/auth/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["Аутентификация"],
    summary="Выход и отзыв текущего JWT-токена",
    responses=ERR_401,
)
def logout(
    auth: tuple[User, dict] = Depends(get_current_auth),
    db: Session = Depends(get_db),
):
    """Заносит `jti` текущего Bearer JWT-токена в список отозванных токенов на сервере."""
    _user, payload = auth
    revoke_token_payload(db, payload)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.get(
    "/api/auth/me",
    response_model=UserOut,
    tags=["Аутентификация"],
    summary="Профиль текущего пользователя",
    responses=ERR_401,
)
def get_me(current_user: User = Depends(get_current_user)):
    """Возвращает публичный профиль пользователя, соответствующего переданному Bearer JWT."""
    return current_user


@app.get(
    "/api/categories",
    response_model=list[CategoryOut],
    tags=["Категории"],
    summary="Список категорий пользователя",
    responses=ERR_401,
)
def list_categories(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Возвращает все категории текущего пользователя, отсортированные по алфавиту."""
    stmt = (
        select(Category)
        .where(Category.user_id == current_user.id)
        .order_by(Category.name.asc(), Category.id.asc())
    )
    return list(db.execute(stmt).scalars().all())


@app.post(
    "/api/categories",
    response_model=CategoryOut,
    status_code=status.HTTP_201_CREATED,
    tags=["Категории"],
    summary="Создание новой категории",
    responses={**ERR_401, **ERR_409_CATEGORY},
)
def create_category(
    payload: CategoryCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Создаёт новую цветовую категорию (имена уникальны без учёта регистра в рамках пользователя)."""
    duplicate_category = db.execute(
        select(Category.id).where(
            Category.user_id == current_user.id,
            func.lower(Category.name) == func.lower(payload.name),
        )
    ).first()
    if duplicate_category is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Категория с таким названием уже существует",
        )

    category = Category(user_id=current_user.id, name=payload.name, color=payload.color)
    db.add(category)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Категория с таким названием уже существует",
        )
    db.refresh(category)
    return category


@app.put(
    "/api/categories/{category_id}",
    response_model=CategoryOut,
    tags=["Категории"],
    summary="Полное обновление категории (PUT)",
    responses={**ERR_401, **ERR_404, **ERR_409_CATEGORY},
)
def update_category(
    payload: CategoryCreate,
    category_id: int = Path(ge=1, le=MAX_INT32_ID, description="ID категории текущего пользователя"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Полностью обновляет название и HEX-цвет категории текущего пользователя."""
    return _apply_category_update(db, current_user.id, category_id, payload)


@app.patch(
    "/api/categories/{category_id}",
    response_model=CategoryOut,
    tags=["Категории"],
    summary="Частичное обновление категории (PATCH)",
    responses={**ERR_401, **ERR_404, **ERR_409_CATEGORY},
)
def patch_category(
    payload: CategoryUpdate,
    category_id: int = Path(ge=1, le=MAX_INT32_ID, description="ID категории текущего пользователя"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Частично обновляет название и/или цвет категории текущего пользователя."""
    return _apply_category_update(db, current_user.id, category_id, payload)


@app.delete(
    "/api/categories/{category_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["Категории"],
    summary="Удаление категории",
    responses={**ERR_401, **ERR_404},
)
def delete_category(
    category_id: int = Path(ge=1, le=MAX_INT32_ID, description="ID категории текущего пользователя"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Удаляет категорию. Связанные задачи сохраняются с `category_id = null` (`ON DELETE SET NULL`)."""
    category = _get_user_category_or_404(db, current_user.id, category_id, for_update=True)
    db.delete(category)
    try:
        db.commit()
    except StaleDataError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Категория не найдена")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.get(
    "/api/tasks/stats",
    response_model=TaskStatsOut,
    tags=["Задачи"],
    summary="Сводная статистика по задачам",
    responses=ERR_401,
)
def get_task_stats(
    today: StrictDateQuery = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Рассчитывает счётчики задач (всего, активные, выполненные, просроченные, приоритеты) одним SQL-запросом."""
    ref_today = today or date.today()
    stmt = select(
        func.count(Task.id).label("total"),
        func.coalesce(func.sum(case((Task.is_completed.is_(True), 1), else_=0)), 0).label("completed"),
        func.coalesce(
            func.sum(
                case(
                    (
                        and_(
                            Task.is_completed.is_(False),
                            Task.due_date.is_not(None),
                            Task.due_date < ref_today,
                        ),
                        1,
                    ),
                    else_=0,
                )
            ),
            0,
        ).label("overdue"),
        func.coalesce(func.sum(case((Task.priority == "high", 1), else_=0)), 0).label("high_priority"),
        func.coalesce(func.sum(case((Task.priority == "medium", 1), else_=0)), 0).label("medium_priority"),
        func.coalesce(func.sum(case((Task.priority == "low", 1), else_=0)), 0).label("low_priority"),
    ).where(Task.user_id == current_user.id)

    row = db.execute(stmt).one()
    total = int(row.total)
    completed = int(row.completed)
    return TaskStatsOut(
        total=total,
        active=total - completed,
        completed=completed,
        overdue=int(row.overdue),
        high_priority=int(row.high_priority),
        medium_priority=int(row.medium_priority),
        low_priority=int(row.low_priority),
    )


@app.get(
    "/api/tasks",
    response_model=list[TaskOut],
    tags=["Задачи"],
    summary="Список задач с фильтрами, сортировкой и пагинацией",
    responses=ERR_401,
)
def list_tasks(
    response: Response,
    completed: bool | None = Query(
        default=None,
        description="Фильтр по завершённости (`false` — активные, `true` — выполненные)",
    ),
    overdue: bool | None = Query(
        default=None,
        description="Фильтр по просрочке (`true` — только просроченные невыполненные задачи)",
    ),
    status_filter: StatusType | None = Query(
        default=None,
        alias="status",
        description="Фильтр по статусу: `todo`, `in_progress` или `done`",
    ),
    priority: PriorityType | None = Query(
        default=None,
        description="Фильтр по приоритету: `low`, `medium` или `high`",
    ),
    category_id: int | None = Query(
        default=None,
        ge=1,
        le=MAX_INT32_ID,
        description="Фильтр по ID категории пользователя",
    ),
    search: SearchQueryType = None,
    sort: SortType = Query(
        default="created_at",
        description="Сортировка внутри активных/выполненных: `created_at`, `due_date` или `priority`",
    ),
    today: StrictDateQuery = None,
    limit: int = Query(
        default=100,
        ge=1,
        le=200,
        description="Лимит записей на страницу (по умолчанию 100, максимум 200)",
    ),
    offset: int = Query(
        default=0,
        ge=0,
        le=MAX_INT32_ID,
        description="Смещение выборки при пагинации",
    ),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Возвращает задачи текущего пользователя с привязанной категорией и подзадачами."""
    ref_today = today or date.today()
    conditions = [Task.user_id == current_user.id]

    if completed is not None:
        conditions.append(Task.is_completed == completed)
    if overdue is not None:
        overdue_cond = and_(
            Task.is_completed.is_(False),
            Task.due_date.is_not(None),
            Task.due_date < ref_today,
        )
        conditions.append(overdue_cond if overdue else ~overdue_cond)
    if status_filter is not None:
        conditions.append(Task.status == status_filter)
    if priority is not None:
        conditions.append(Task.priority == priority)
    if category_id is not None:
        conditions.append(Task.category_id == category_id)
    if search:
        term = search.strip()
        if term:
            escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            pattern = f"%{escaped}%"
            conditions.append(
                or_(
                    Task.title.ilike(pattern, escape="\\"),
                    Task.description.ilike(pattern, escape="\\"),
                )
            )

    total_count = int(db.execute(select(func.count(Task.id)).where(*conditions)).scalar_one())
    response.headers["X-Total-Count"] = str(total_count)

    stmt = (
        select(Task)
        .options(joinedload(Task.category), selectinload(Task.subtasks))
        .where(*conditions)
    )

    if sort == "due_date":
        stmt = stmt.order_by(
            Task.is_completed.asc(),
            Task.due_date.asc().nullslast(),
            Task.created_at.desc(),
            Task.id.desc(),
        )
    elif sort == "priority":
        priority_rank = case(
            (Task.priority == "high", 1),
            (Task.priority == "medium", 2),
            else_=3,
        )
        stmt = stmt.order_by(
            Task.is_completed.asc(),
            priority_rank.asc(),
            Task.created_at.desc(),
            Task.id.desc(),
        )
    else:
        stmt = stmt.order_by(Task.is_completed.asc(), Task.created_at.desc(), Task.id.desc())

    if offset:
        stmt = stmt.offset(offset)
    stmt = stmt.limit(limit)

    tasks = list(db.execute(stmt).scalars().all())
    return [_serialize_task(task, ref_today) for task in tasks]


@app.get(
    "/api/tasks/{task_id}",
    response_model=TaskOut,
    tags=["Задачи"],
    summary="Детальная карточка задачи",
    responses={**ERR_401, **ERR_404},
)
def get_task(
    task_id: int = Path(ge=1, le=MAX_INT32_ID, description="ID задачи текущего пользователя"),
    today: StrictDateQuery = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Возвращает полную карточку задачи с категорией и списком подзадач."""
    return _serialize_task(_get_user_task_or_404(db, current_user.id, task_id), today)


@app.post(
    "/api/tasks",
    response_model=TaskOut,
    status_code=status.HTTP_201_CREATED,
    tags=["Задачи"],
    summary="Создание новой задачи",
    responses={**ERR_401, **ERR_404},
)
def create_task(
    payload: TaskCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Создаёт задачу, проверяя принадлежность указанной категории текущему пользователю."""
    _validate_user_category(db, current_user.id, payload.category_id)
    is_completed = payload.status == "done"

    task = Task(
        user_id=current_user.id,
        category_id=payload.category_id,
        title=payload.title,
        description=payload.description,
        priority=payload.priority,
        status=payload.status,
        is_completed=is_completed,
        due_date=payload.due_date,
    )
    db.add(task)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Указанная категория не найдена",
        )
    return _get_user_task_or_404(db, current_user.id, task.id)


@app.put(
    "/api/tasks/{task_id}",
    response_model=TaskOut,
    tags=["Задачи"],
    summary="Полное обновление задачи (PUT)",
    responses={**ERR_401, **ERR_404},
)
def update_task(
    payload: TaskPut,
    task_id: int = Path(ge=1, le=MAX_INT32_ID, description="ID задачи текущего пользователя"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Полностью заменяет поля задачи, синхронизируя `status` и `is_completed`."""
    return _apply_task_update(db, current_user.id, task_id, payload, full_replace=True)


@app.patch(
    "/api/tasks/{task_id}",
    response_model=TaskOut,
    tags=["Задачи"],
    summary="Частичное обновление задачи (PATCH)",
    responses={**ERR_401, **ERR_404},
)
def patch_task(
    payload: TaskUpdate,
    task_id: int = Path(ge=1, le=MAX_INT32_ID, description="ID задачи текущего пользователя"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Частично обновляет переданные поля задачи текущего пользователя."""
    return _apply_task_update(db, current_user.id, task_id, payload, full_replace=False)


@app.patch(
    "/api/tasks/{task_id}/toggle",
    response_model=TaskOut,
    tags=["Задачи"],
    summary="Переключение статуса выполнения задачи",
    responses={**ERR_401, **ERR_404},
)
def toggle_task(
    task_id: int = Path(ge=1, le=MAX_INT32_ID, description="ID задачи текущего пользователя"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Атомарно переключает `is_completed` и синхронизирует `status` (`done` ↔ `todo`)."""
    stmt = (
        update(Task)
        .where(Task.id == task_id, Task.user_id == current_user.id)
        .values(
            is_completed=~Task.is_completed,
            status=case((Task.is_completed.is_(True), "todo"), else_="done"),
            updated_at=utc_now(),
        )
    )
    res = db.execute(stmt)
    if res.rowcount == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Задача не найдена")
    db.commit()
    return _get_user_task_or_404(db, current_user.id, task_id)


@app.delete(
    "/api/tasks/{task_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["Задачи"],
    summary="Удаление задачи и её подзадач",
    responses={**ERR_401, **ERR_404},
)
def delete_task(
    task_id: int = Path(ge=1, le=MAX_INT32_ID, description="ID задачи текущего пользователя"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Удаляет задачу и все её подзадачи (`ON DELETE CASCADE`)."""
    stmt = select(Task).where(Task.id == task_id, Task.user_id == current_user.id)
    if db.bind is not None and db.bind.dialect.name != "sqlite":
        stmt = stmt.with_for_update()
    task = db.execute(stmt).scalar_one_or_none()
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Задача не найдена")
    db.delete(task)
    try:
        db.commit()
    except StaleDataError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Задача не найдена")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.post(
    "/api/tasks/{task_id}/subtasks",
    response_model=SubtaskOut,
    status_code=status.HTTP_201_CREATED,
    tags=["Подзадачи"],
    summary="Добавление подзадачи к задаче",
    responses={**ERR_401, **ERR_404},
)
def create_subtask(
    payload: SubtaskCreate,
    task_id: int = Path(ge=1, le=MAX_INT32_ID, description="ID родительской задачи"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Добавляет новый шаг (подзадачу) в выбранную задачу текущего пользователя."""
    owned_task_id = db.execute(
        select(Task.id).where(Task.id == task_id, Task.user_id == current_user.id)
    ).scalar_one_or_none()
    if owned_task_id is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Задача не найдена")
    subtask = Subtask(task_id=owned_task_id, title=payload.title)
    db.add(subtask)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Задача не найдена",
        )
    db.refresh(subtask)
    return subtask


@app.patch(
    "/api/subtasks/{subtask_id}/toggle",
    response_model=SubtaskOut,
    tags=["Подзадачи"],
    summary="Переключение выполнения подзадачи",
    responses={**ERR_401, **ERR_404},
)
def toggle_subtask(
    subtask_id: int = Path(ge=1, le=MAX_INT32_ID, description="ID подзадачи"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Атомарно переключает признак выполнения подзадачи текущего пользователя."""
    owned_task_ids = select(Task.id).where(Task.user_id == current_user.id)
    stmt = (
        update(Subtask)
        .where(Subtask.id == subtask_id, Subtask.task_id.in_(owned_task_ids))
        .values(is_completed=~Subtask.is_completed)
    )
    res = db.execute(stmt)
    if res.rowcount == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Подзадача не найдена")
    db.commit()
    return _get_user_subtask_or_404(db, current_user.id, subtask_id)


@app.delete(
    "/api/subtasks/{subtask_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["Подзадачи"],
    summary="Удаление подзадачи",
    responses={**ERR_401, **ERR_404},
)
def delete_subtask(
    subtask_id: int = Path(ge=1, le=MAX_INT32_ID, description="ID подзадачи"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Удаляет подзадачу текущего пользователя."""
    subtask = _get_user_subtask_or_404(db, current_user.id, subtask_id)
    db.delete(subtask)
    try:
        db.commit()
    except StaleDataError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Подзадача не найдена")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
