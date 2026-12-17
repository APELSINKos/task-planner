"""FastAPI application entry point and REST API endpoints."""

from contextlib import asynccontextmanager
from datetime import date, datetime, timezone
import logging

from fastapi import Depends, FastAPI, HTTPException, Path, Query, Response, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import and_, case, func, or_, select, text, update
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session, joinedload, selectinload

from app.auth import create_access_token, get_current_user, hash_password, verify_password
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
    TaskStatsOut,
    TaskUpdate,
    TokenOut,
    UserLogin,
    UserOut,
    UserRegister,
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
        "description": "Регистрация (создаёт 3 стартовые категории), вход по логину или email и профиль текущего пользователя по Bearer JWT (HS256).",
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

ERR_401 = {401: {"model": ErrorOut, "description": "Отсутствует, повреждён или истёк Bearer JWT-токен"}}
ERR_401_LOGIN = {401: {"model": ErrorOut, "description": "Неверный логин или пароль"}}
ERR_404 = {404: {"model": ErrorOut, "description": "Ресурс не найден или принадлежит другому пользователю"}}
ERR_409 = {409: {"model": ErrorOut, "description": "Конфликт уникальности (дубликат логина, email или категории)"}}
ERR_503 = {503: {"model": ErrorOut, "description": "База данных временно недоступна"}}

logger = logging.getLogger(__name__)

DEFAULT_JWT_SECRETS = {
    "dev-secret-change-in-production-32bytes",
    "change_me_jwt_secret_key_at_least_32_chars",
}


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if settings.jwt_secret in DEFAULT_JWT_SECRETS:
        if settings.environment.strip().lower() == "production":
            raise RuntimeError(
                "Default JWT_SECRET is forbidden when ENVIRONMENT=production; set a unique JWT_SECRET."
            )
        logger.warning(
            "Using default development JWT_SECRET; set a strong unique JWT_SECRET in production."
        )
    Base.metadata.create_all(bind=engine)
    yield
    engine.dispose()


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    summary="Клиент-серверный планировщик задач с JWT-аутентификацией и PostgreSQL 16",
    description=(
        "REST API для веб-приложения «Планировщик задач»: регистрация и вход по Bearer JWT (HS256), "
        "персональные цветовые категории, задачи с приоритетами и сроками, подзадачи, "
        "поиск/фильтрация/сортировка/пагинация и сводная статистика.\n\n"
        "Для проверки защищённых маршрутов в Swagger UI выполните `POST /api/auth/register` или "
        "`POST /api/auth/login`, скопируйте `access_token` и нажмите **Authorize** в правом верхнем углу."
    ),
    openapi_tags=OPENAPI_TAGS,
    license_info={"name": "MIT", "url": "https://opensource.org/licenses/MIT"},
    swagger_ui_parameters={
        "persistAuthorization": True,
        "displayRequestDuration": True,
        "docExpansion": "list",
    },
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials="*" not in settings.cors_origin_list,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(_request, exc: RequestValidationError):
    """Return validation details without echoing raw user input (such as passwords)."""
    sanitized = [
        {
            "type": err.get("type", "value_error"),
            "loc": list(err.get("loc", ())),
            "msg": err.get("msg", "Ошибка валидации"),
        }
        for err in exc.errors()
    ]
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={"detail": sanitized},
    )


def _get_user_category_or_404(db: Session, user_id: int, category_id: int) -> Category:
    category = db.execute(
        select(Category).where(Category.id == category_id, Category.user_id == user_id)
    ).scalar_one_or_none()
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


def _apply_category_update(db: Session, user_id: int, category_id: int, payload: CategoryUpdate) -> Category:
    category = _get_user_category_or_404(db, user_id, category_id)

    if payload.name is not None:
        duplicate_category = db.execute(
            select(Category.id).where(
                Category.user_id == user_id,
                Category.id != category_id,
                func.lower(Category.name) == payload.name.lower(),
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
    db.refresh(category)
    return category


def _apply_task_update(db: Session, user_id: int, task_id: int, payload: TaskUpdate) -> Task:
    stmt = select(Task).where(Task.id == task_id, Task.user_id == user_id)
    if db.bind is not None and db.bind.dialect.name != "sqlite":
        stmt = stmt.with_for_update()
    task = db.execute(stmt).scalar_one_or_none()
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Задача не найдена")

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
    responses=ERR_409,
)
def register(payload: UserRegister, db: Session = Depends(get_db)):
    """Создаёт учётную запись с bcrypt-хешем пароля, 3 стартовые категории и возвращает JWT-токен."""
    email_key = payload.email.lower()
    username_key = payload.username.lower()

    duplicate = (
        db.execute(
            select(User.id).where(
                or_(
                    func.lower(User.email).in_([email_key, username_key]),
                    func.lower(User.username).in_([username_key, email_key]),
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

    user = User(
        username=payload.username,
        email=payload.email,
        password_hash=hash_password(payload.password),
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
    responses=ERR_401_LOGIN,
)
def login(payload: UserLogin, db: Session = Depends(get_db)):
    """Проверяет пароль (bcrypt) по логину или email без учёта регистра (включая кириллицу) и выдаёт JWT."""
    candidates = (
        db.execute(
            select(User).where(
                or_(
                    func.lower(User.email) == payload.login,
                    func.lower(User.username) == payload.login,
                )
            )
        )
        .scalars()
        .all()
    )

    user = next(
        (candidate for candidate in candidates if verify_password(payload.password, candidate.password_hash)),
        None,
    )

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Неверный логин или пароль",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = create_access_token(user.id)
    return TokenOut(access_token=token, user=UserOut.model_validate(user))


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
    responses={**ERR_401, **ERR_409},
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
            func.lower(Category.name) == payload.name.lower(),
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
    summary="Обновление категории (PUT)",
    responses={**ERR_401, **ERR_404, **ERR_409},
)
def update_category(
    payload: CategoryUpdate,
    category_id: int = Path(ge=1, le=MAX_INT32_ID, description="ID категории текущего пользователя"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Переименовывает категорию и/или меняет её HEX-цвет."""
    return _apply_category_update(db, current_user.id, category_id, payload)


@app.patch(
    "/api/categories/{category_id}",
    response_model=CategoryOut,
    tags=["Категории"],
    summary="Частичное обновление категории (PATCH)",
    responses={**ERR_401, **ERR_404, **ERR_409},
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
    category = _get_user_category_or_404(db, current_user.id, category_id)
    db.delete(category)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.get(
    "/api/tasks/stats",
    response_model=TaskStatsOut,
    tags=["Задачи"],
    summary="Сводная статистика по задачам",
    responses=ERR_401,
)
def get_task_stats(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Рассчитывает счётчики задач (всего, в работе, выполнено, просрочено, приоритеты) одним SQL-запросом."""
    today = date.today()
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
                            Task.due_date < today,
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
    search: str | None = Query(
        default=None,
        max_length=100,
        description="Поиск по подстроке в названии и описании (спецсимволы `%` и `_` экранируются)",
    ),
    sort: SortType = Query(
        default="created_at",
        description="Сортировка внутри активных/выполненных: `created_at`, `due_date` или `priority`",
    ),
    limit: int | None = Query(
        default=None,
        ge=1,
        le=200,
        description="Опциональный лимит записей (1–200) для постраничной загрузки",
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
    stmt = (
        select(Task)
        .options(joinedload(Task.category), selectinload(Task.subtasks))
        .where(Task.user_id == current_user.id)
    )

    if completed is not None:
        stmt = stmt.where(Task.is_completed == completed)
    if overdue is not None:
        today = date.today()
        overdue_cond = and_(
            Task.is_completed.is_(False),
            Task.due_date.is_not(None),
            Task.due_date < today,
        )
        stmt = stmt.where(overdue_cond if overdue else ~overdue_cond)
    if status_filter is not None:
        stmt = stmt.where(Task.status == status_filter)
    if priority is not None:
        stmt = stmt.where(Task.priority == priority)
    if category_id is not None:
        stmt = stmt.where(Task.category_id == category_id)
    if search:
        if "\x00" in search:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Поисковый запрос содержит недопустимый нулевой символ",
            )
        term = search.strip()
        if term:
            escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            pattern = f"%{escaped}%"
            stmt = stmt.where(
                or_(
                    Task.title.ilike(pattern, escape="\\"),
                    Task.description.ilike(pattern, escape="\\"),
                )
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
    if limit is not None:
        stmt = stmt.limit(limit)

    return list(db.execute(stmt).scalars().all())


@app.get(
    "/api/tasks/{task_id}",
    response_model=TaskOut,
    tags=["Задачи"],
    summary="Детальная карточка задачи",
    responses={**ERR_401, **ERR_404},
)
def get_task(
    task_id: int = Path(ge=1, le=MAX_INT32_ID, description="ID задачи текущего пользователя"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Возвращает полную карточку задачи с категорией и списком подзадач."""
    return _get_user_task_or_404(db, current_user.id, task_id)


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
    summary="Обновление задачи (PUT)",
    responses={**ERR_401, **ERR_404},
)
def update_task(
    payload: TaskUpdate,
    task_id: int = Path(ge=1, le=MAX_INT32_ID, description="ID задачи текущего пользователя"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Обновляет поля задачи, синхронизируя `status` и `is_completed`."""
    return _apply_task_update(db, current_user.id, task_id, payload)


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
    return _apply_task_update(db, current_user.id, task_id, payload)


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
    task = _get_user_task_or_404(db, current_user.id, task_id)
    db.delete(task)
    db.commit()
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
    task = _get_user_task_or_404(db, current_user.id, task_id)
    subtask = Subtask(task_id=task.id, title=payload.title)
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
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
