"""Pydantic request and response schemas with strict typing and OpenAPI metadata."""

from datetime import date, datetime
import re
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    PrivateAttr,
    StrictBool,
    StrictInt,
    computed_field,
    field_validator,
    model_validator,
)

PriorityType = Literal["low", "medium", "high"]
StatusType = Literal["todo", "in_progress", "done"]
SortType = Literal["created_at", "due_date", "priority"]
HEX_COLOR_PATTERN = r"^#[0-9a-fA-F]{6}$"
HEX_COLOR_RE = re.compile(HEX_COLOR_PATTERN)
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
MAX_INT32_ID = 2_147_483_647


def _reject_nul(value: str, field_label: str) -> str:
    if "\x00" in value:
        raise ValueError(f"Поле «{field_label}» содержит недопустимый нулевой символ")
    return value


def _strip_non_empty(value: str, field_label: str) -> str:
    _reject_nul(value, field_label)
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"Поле «{field_label}» не может быть пустым")
    return cleaned


def _validate_strict_iso_date(v):
    """Reject numeric timestamps or booleans; accept only YYYY-MM-DD strings, date objects, or None."""
    if v is None:
        return None
    if isinstance(v, datetime) or isinstance(v, bool):
        raise ValueError("Срок выполнения должен быть датой в формате ГГГГ-ММ-ДД")
    if isinstance(v, date):
        return v
    if isinstance(v, str):
        cleaned = v.strip()
        if not ISO_DATE_RE.match(cleaned):
            raise ValueError("Срок выполнения должен быть датой в формате ГГГГ-ММ-ДД")
        return cleaned
    raise ValueError("Срок выполнения должен быть датой в формате ГГГГ-ММ-ДД")


class ErrorOut(BaseModel):
    detail: str = Field(
        description="Человекочитаемое описание ошибки",
        examples=["Задача не найдена"],
    )


class HealthOut(BaseModel):
    status: Literal["ok"] = Field(description="Общее состояние API", examples=["ok"])
    database: Literal["connected"] = Field(
        description="Состояние подключения к PostgreSQL",
        examples=["connected"],
    )
    version: str = Field(description="Версия API", examples=["1.2.1"])
    timestamp: datetime = Field(description="Текущее серверное время (UTC)")


class UserRegister(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: str = Field(
        min_length=3,
        max_length=50,
        description="Уникальное имя пользователя (от 3 до 50 символов)",
        examples=["alex_kovalev"],
    )
    email: EmailStr = Field(
        max_length=120,
        description="Уникальный адрес электронной почты",
        examples=["alex@example.com"],
    )
    password: str = Field(
        min_length=6,
        max_length=72,
        description="Пароль (от 6 символов, не из одних пробелов, не более 72 байт в UTF-8 для bcrypt)",
        examples=["TaskUser2026!"],
    )

    @field_validator("email", mode="before")
    @classmethod
    def strip_email_before(cls, v):
        if isinstance(v, str):
            _reject_nul(v, "Электронная почта")
            return v.strip()
        return v

    @field_validator("username")
    @classmethod
    def validate_username(cls, v: str) -> str:
        cleaned = _strip_non_empty(v, "Имя пользователя")
        if len(cleaned) < 3:
            raise ValueError("Имя пользователя должно содержать минимум 3 символа")
        return cleaned

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: EmailStr) -> str:
        cleaned = str(v).strip().lower()
        if len(cleaned) > 120:
            raise ValueError("Электронная почта не должна превышать 120 символов")
        return cleaned

    @field_validator("password")
    @classmethod
    def validate_password_bytes(cls, v: str) -> str:
        _reject_nul(v, "Пароль")
        if not v.strip():
            raise ValueError("Пароль не может состоять только из пробелов")
        if len(v.encode("utf-8")) > 72:
            raise ValueError("Пароль превышает допустимую длину (72 байта в UTF-8)")
        return v


class UserLogin(BaseModel):
    model_config = ConfigDict(extra="forbid")

    login: str = Field(
        min_length=1,
        max_length=120,
        description="Имя пользователя или email (без учёта регистра)",
        examples=["alex_kovalev"],
    )
    password: str = Field(
        min_length=1,
        max_length=1024,
        description="Пароль учётной записи",
        examples=["TaskUser2026!"],
    )

    @field_validator("login")
    @classmethod
    def normalize_login(cls, v: str) -> str:
        # Preserve original case so database lower() normalizes both sides identically (e.g. U+0130)
        return _strip_non_empty(v, "Логин или email")

    @field_validator("password")
    @classmethod
    def validate_login_password(cls, v: str) -> str:
        return _reject_nul(v, "Пароль")


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int = Field(description="Уникальный идентификатор пользователя", examples=[1])
    username: str = Field(description="Имя пользователя", examples=["alex_kovalev"])
    email: str = Field(description="Электронная почта", examples=["alex@example.com"])
    created_at: datetime = Field(description="Дата и время регистрации (UTC)")


class TokenOut(BaseModel):
    access_token: str = Field(description="Подписанный JWT-токен (HS256)")
    token_type: str = Field(default="bearer", description="Тип токена авторизации", examples=["bearer"])
    user: UserOut = Field(description="Данные авторизованного пользователя")


class CategoryCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(
        min_length=1,
        max_length=60,
        description="Название категории (уникально в рамках пользователя)",
        examples=["Практика"],
    )
    color: str = Field(
        default="#0b6a55",
        pattern=HEX_COLOR_PATTERN,
        description="HEX-цвет метки категории",
        examples=["#0b6a55"],
    )

    @field_validator("color", mode="before")
    @classmethod
    def strip_color_before(cls, v):
        return v.strip().lower() if isinstance(v, str) else v

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        return _strip_non_empty(v, "Название категории")

    @field_validator("color")
    @classmethod
    def validate_color(cls, v: str) -> str:
        if not HEX_COLOR_RE.match(v):
            raise ValueError("Цвет должен быть в HEX-формате, например #0b6a55")
        return v.lower()


def _make_non_nullable_optional_schema(field_names: tuple[str, ...]):
    """Expose optional update fields without advertising null in OpenAPI schema."""

    def _postprocess(schema: dict) -> None:
        props = schema.get("properties", {})
        for field_name in field_names:
            prop = props.get(field_name)
            if not isinstance(prop, dict):
                continue
            if prop.get("default") is None:
                prop.pop("default", None)
            any_of = prop.get("anyOf")
            if isinstance(any_of, list):
                non_null = [item for item in any_of if item != {"type": "null"}]
                if len(non_null) == 1:
                    prop.pop("anyOf", None)
                    for key, value in non_null[0].items():
                        prop.setdefault(key, value)
                elif len(non_null) > 1:
                    prop["anyOf"] = non_null

    return _postprocess


class CategoryUpdate(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra=_make_non_nullable_optional_schema(("name", "color")),
    )

    name: str | None = Field(
        default=None,
        min_length=1,
        max_length=60,
        description="Новое название категории",
        examples=["Учебная практика"],
    )
    color: str | None = Field(
        default=None,
        pattern=HEX_COLOR_PATTERN,
        description="Новый HEX-цвет метки",
        examples=["#7c3aed"],
    )

    @field_validator("color", mode="before")
    @classmethod
    def strip_color_before(cls, v):
        return v.strip().lower() if isinstance(v, str) else v

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str | None) -> str | None:
        return _strip_non_empty(v, "Название категории") if v is not None else None

    @field_validator("color")
    @classmethod
    def validate_color(cls, v: str | None) -> str | None:
        if v is None:
            return None
        if not HEX_COLOR_RE.match(v):
            raise ValueError("Цвет должен быть в HEX-формате, например #0b6a55")
        return v.lower()

    @model_validator(mode="after")
    def reject_explicit_nulls(self) -> "CategoryUpdate":
        if "name" in self.model_fields_set and self.name is None:
            raise ValueError("Поле «Название категории» не может быть null")
        if "color" in self.model_fields_set and self.color is None:
            raise ValueError("Поле «Цвет» не может быть null")
        return self


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int = Field(description="Идентификатор категории", examples=[1])
    name: str = Field(description="Название категории", examples=["Практика"])
    color: str = Field(description="HEX-цвет метки", examples=["#7c3aed"])
    created_at: datetime = Field(description="Дата создания (UTC)")


class SubtaskCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(
        min_length=1,
        max_length=200,
        description="Название шага (подзадачи)",
        examples=["Проверить резервное копирование pg_dump"],
    )

    @field_validator("title")
    @classmethod
    def validate_title(cls, v: str) -> str:
        return _strip_non_empty(v, "Название подзадачи")


class SubtaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int = Field(description="Идентификатор подзадачи", examples=[10])
    task_id: int = Field(description="Идентификатор родительской задачи", examples=[3])
    title: str = Field(description="Название подзадачи", examples=["Прогнать pytest"])
    is_completed: bool = Field(description="Флаг выполнения шага", examples=[False])
    created_at: datetime = Field(description="Дата создания (UTC)")


class TaskCreate(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra=_make_non_nullable_optional_schema(("is_completed",)),
    )

    title: str = Field(
        min_length=1,
        max_length=200,
        description="Название задачи",
        examples=["Подготовить демонстрацию Docker Compose"],
    )
    description: str | None = Field(
        default=None,
        max_length=2000,
        description="Подробное описание задачи (опционально)",
        examples=["Проверить healthcheck всех контейнеров и Swagger UI /docs"],
    )
    priority: PriorityType = Field(
        default="medium",
        description="Приоритет задачи: low, medium или high",
        examples=["high"],
    )
    status: StatusType = Field(
        default="todo",
        description="Статус выполнения: todo, in_progress или done",
        examples=["todo"],
    )
    is_completed: StrictBool | None = Field(
        default=None,
        description="Опциональный флаг выполнения (синхронизируется со status)",
    )
    category_id: StrictInt | None = Field(
        default=None,
        ge=1,
        le=MAX_INT32_ID,
        description="ID категории текущего пользователя (или null)",
        examples=[1],
    )
    due_date: date | None = Field(
        default=None,
        description="Срок выполнения в формате ГГГГ-ММ-ДД",
        examples=["2026-12-15"],
    )

    @field_validator("due_date", mode="before")
    @classmethod
    def validate_due_date_strict(cls, v):
        return _validate_strict_iso_date(v)

    @field_validator("title")
    @classmethod
    def validate_title(cls, v: str) -> str:
        return _strip_non_empty(v, "Название задачи")

    @field_validator("description")
    @classmethod
    def clean_description(cls, v: str | None) -> str | None:
        if v is None:
            return None
        _reject_nul(v, "Описание")
        cleaned = v.strip()
        return cleaned if cleaned else None

    @model_validator(mode="after")
    def sync_completion_fields(self) -> "TaskCreate":
        if "is_completed" in self.model_fields_set and self.is_completed is None:
            raise ValueError("Поле «Флаг выполнения» не может быть null")
        has_status = "status" in self.model_fields_set
        has_completed = "is_completed" in self.model_fields_set and self.is_completed is not None
        if has_status and has_completed and (self.status == "done") != self.is_completed:
            raise ValueError("Поля status и is_completed противоречат друг другу")
        if not has_status and has_completed:
            self.status = "done" if self.is_completed else "todo"
        return self


class TaskPut(TaskCreate):
    """Full replacement payload for PUT /api/tasks/{task_id} (requires title)."""

    pass


class TaskUpdate(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra=_make_non_nullable_optional_schema(
            ("title", "priority", "status", "is_completed")
        ),
    )

    title: str | None = Field(
        default=None,
        min_length=1,
        max_length=200,
        description="Новое название задачи",
        examples=["Обновить отчёт и презентацию"],
    )
    description: str | None = Field(
        default=None,
        max_length=2000,
        description="Новое описание (передайте null для очистки)",
    )
    priority: PriorityType | None = Field(
        default=None,
        description="Приоритет: low, medium или high",
    )
    status: StatusType | None = Field(
        default=None,
        description="Статус: todo, in_progress или done (синхронизируется с is_completed)",
    )
    is_completed: StrictBool | None = Field(
        default=None,
        description="Флаг выполнения (синхронизируется со status)",
    )
    category_id: StrictInt | None = Field(
        default=None,
        ge=1,
        le=MAX_INT32_ID,
        description="ID категории (передайте null для снятия категории)",
    )
    due_date: date | None = Field(
        default=None,
        description="Срок выполнения ГГГГ-ММ-ДД (передайте null для очистки)",
    )

    @field_validator("due_date", mode="before")
    @classmethod
    def validate_due_date_strict(cls, v):
        return _validate_strict_iso_date(v)

    @field_validator("title")
    @classmethod
    def validate_title(cls, v: str | None) -> str | None:
        return _strip_non_empty(v, "Название задачи") if v is not None else None

    @field_validator("description")
    @classmethod
    def clean_description(cls, v: str | None) -> str | None:
        if v is None:
            return None
        _reject_nul(v, "Описание")
        cleaned = v.strip()
        return cleaned if cleaned else None

    @model_validator(mode="after")
    def validate_update_consistency(self) -> "TaskUpdate":
        non_nullable = {
            "title": "Название задачи",
            "priority": "Приоритет",
            "status": "Статус",
            "is_completed": "Флаг выполнения",
        }
        for field_name, label in non_nullable.items():
            if field_name in self.model_fields_set and getattr(self, field_name) is None:
                raise ValueError(f"Поле «{label}» не может быть null")

        has_status = "status" in self.model_fields_set and self.status is not None
        has_completed = "is_completed" in self.model_fields_set and self.is_completed is not None
        if has_status and has_completed and (self.status == "done") != self.is_completed:
            raise ValueError("Поля status и is_completed противоречат друг другу")
        return self


class TaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    _reference_today: date | None = PrivateAttr(default=None)

    id: int = Field(description="Идентификатор задачи", examples=[1])
    user_id: int = Field(description="Идентификатор владельца задачи", examples=[1])
    category_id: int | None = Field(description="Идентификатор категории (или null)", examples=[1])
    title: str = Field(description="Название задачи")
    description: str | None = Field(description="Подробное описание")
    priority: PriorityType = Field(description="Приоритет задачи")
    status: StatusType = Field(description="Статус задачи")
    is_completed: bool = Field(description="Признак завершённости")
    due_date: date | None = Field(description="Срок выполнения")
    created_at: datetime = Field(description="Время создания (UTC)")
    updated_at: datetime = Field(description="Время последнего изменения (UTC)")
    category: CategoryOut | None = Field(default=None, description="Привязанная категория")
    subtasks: list[SubtaskOut] = Field(default_factory=list, description="Список подзадач")

    @computed_field(description="Истинно, если задача не выполнена и срок выполнения уже прошёл")
    @property
    def is_overdue(self) -> bool:
        if self.is_completed or self.due_date is None:
            return False
        ref_today = getattr(self, "_reference_today", None) or date.today()
        return self.due_date < ref_today


class TaskStatsOut(BaseModel):
    total: int = Field(description="Общее количество задач пользователя", examples=[6])
    active: int = Field(description="Активные (невыполненные) задачи", examples=[4])
    completed: int = Field(description="Выполненные задачи", examples=[2])
    overdue: int = Field(description="Просроченные невыполненные задачи", examples=[0])
    high_priority: int = Field(description="Задачи с высоким приоритетом", examples=[3])
    medium_priority: int = Field(description="Задачи со средним приоритетом", examples=[2])
    low_priority: int = Field(description="Задачи с низким приоритетом", examples=[1])
