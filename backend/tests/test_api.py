"""Automated API tests for Task Planner backend."""

from datetime import date, datetime, timedelta, timezone
import os

from fastapi.testclient import TestClient
import jwt
import pytest
from sqlalchemy import create_engine, event, select
from sqlalchemy.engine import make_url
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.auth import hash_password
from app.config import Settings, settings
from app.database import Base, configure_sqlite_connection, get_db
import app.main as app_main
from app.main import app
from app.models import Subtask, User
import app.schemas as app_schemas


@pytest.fixture()
def client(monkeypatch: pytest.MonkeyPatch):
    test_db_url = os.getenv("TEST_DATABASE_URL")
    parsed_url = make_url(test_db_url) if test_db_url else None
    is_memory_sqlite = (
        parsed_url is None
        or (parsed_url.drivername.startswith("sqlite") and (parsed_url.database or "") in ("", ":memory:"))
    )
    if test_db_url and not is_memory_sqlite:
        raw_db = parsed_url.database or ""
        db_leaf = os.path.basename(raw_db).lower()
        is_explicit_test_db = (
            db_leaf in {"taskplanner_test", "test_taskplanner"}
            or db_leaf.endswith("_test")
            or db_leaf.startswith("test_")
        )
        if os.getenv("ALLOW_TEST_DB_RESET") != "1" or not is_explicit_test_db:
            raise RuntimeError(
                f"Refusing to run destructive test fixture against database {raw_db!r}. "
                "Use an explicit *_test/test_* database name and set ALLOW_TEST_DB_RESET=1."
            )
        engine = create_engine(test_db_url, pool_pre_ping=True)
        if parsed_url.drivername.startswith("sqlite"):
            event.listen(engine, "connect", configure_sqlite_connection)
    else:
        engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        event.listen(engine, "connect", configure_sqlite_connection)

    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    monkeypatch.setattr(app_main, "engine", engine)
    app_main._reset_rate_limiter()
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    app_main._reset_rate_limiter()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def _pin_today(monkeypatch: pytest.MonkeyPatch, fixed_today: date) -> date:
    class _FixedDate(date):
        @classmethod
        def today(cls) -> date:
            return fixed_today

    monkeypatch.setattr(app_schemas, "date", _FixedDate)
    monkeypatch.setattr(app_main, "date", _FixedDate)
    return fixed_today


def _register_and_headers(client: TestClient, username: str, email: str, password: str = "secret123") -> dict[str, str]:
    resp = client.post(
        "/api/auth/register",
        json={"username": username, "email": email, "password": password},
    )
    assert resp.status_code == 201, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_healthcheck(client: TestClient):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["database"] == "connected"
    assert Settings.model_fields["app_version"].default == "1.2.1"
    assert body["version"] == settings.app_version
    assert datetime.fromisoformat(body["timestamp"].replace("Z", "+00:00"))

    # Simulate DB failure -> 503 Service Unavailable
    class _BrokenSession:
        def execute(self, *_args, **_kwargs):
            raise OperationalError("SELECT 1", {}, Exception("down"))

    prev = app.dependency_overrides[get_db]
    try:
        app.dependency_overrides[get_db] = lambda: (yield _BrokenSession())
        err = client.get("/api/health")
        assert err.status_code == 503
        assert err.json()["detail"] == "База данных недоступна"
    finally:
        app.dependency_overrides[get_db] = prev


def test_register_login_and_me(client: TestClient):
    reg = client.post(
        "/api/auth/register",
        json={"username": "alex_dev", "email": "  Alex@Example.com  ", "password": "password123"},
    )
    assert reg.status_code == 201
    data = reg.json()
    assert data["token_type"] == "bearer"
    assert data["user"]["email"] == "alex@example.com"
    assert "password_hash" not in data["user"]

    # Duplicate email or username must fail with 409
    dup = client.post(
        "/api/auth/register",
        json={"username": "other_user", "email": "alex@example.com", "password": "password123"},
    )
    assert dup.status_code == 409

    # Register second user and confirm dual-account username+email conflict returns 409 (never 500)
    reg2 = client.post(
        "/api/auth/register",
        json={"username": "second_dev", "email": "second@example.com", "password": "password123"},
    )
    assert reg2.status_code == 201
    dual_dup = client.post(
        "/api/auth/register",
        json={"username": "alex_dev", "email": "second@example.com", "password": "password123"},
    )
    assert dual_dup.status_code == 409

    # Cross-field collision (new user's email matches existing username) must return 409
    reg_at = client.post(
        "/api/auth/register",
        json={"username": "alice@example.com", "email": "real_alice@example.com", "password": "password123"},
    )
    assert reg_at.status_code == 201
    cross_dup = client.post(
        "/api/auth/register",
        json={"username": "bob_dev", "email": "alice@example.com", "password": "password456"},
    )
    assert cross_dup.status_code == 409

    # Mixed-case Cyrillic username registers and logs in cleanly on both SQLite and PostgreSQL
    reg_cyr = client.post(
        "/api/auth/register",
        json={"username": "ИванПетров", "email": "ivan@example.com", "password": "password123"},
    )
    assert reg_cyr.status_code == 201
    assert (
        client.post(
            "/api/auth/login",
            json={"login": "иванпетров", "password": "password123"},
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/api/auth/register",
            json={"username": "иванпетров", "email": "ivan2@example.com", "password": "password123"},
        ).status_code
        == 409
    )

    # Even if legacy DB rows share username/email across accounts, login must never 500
    with sessionmaker(bind=app_main.engine)() as db:
        db.add(User(username="legacy_bob", email="alice@example.com", password_hash=hash_password("legacyPass99")))
        db.commit()
    legacy_login = client.post("/api/auth/login", json={"login": "alice@example.com", "password": "legacyPass99"})
    assert legacy_login.status_code == 200
    assert legacy_login.json()["user"]["username"] == "legacy_bob"
    legacy_bad = client.post("/api/auth/login", json={"login": "alice@example.com", "password": "wrongPassword"})
    assert legacy_bad.status_code == 401
    assert legacy_bad.headers.get("www-authenticate") == "Bearer"

    # Email exceeding 120 chars must be rejected with 422
    long_email = f"{'a' * 60}@{'b' * 55}.example.com"
    assert len(long_email) > 120
    too_long_email = client.post(
        "/api/auth/register",
        json={"username": "long_mail_user", "email": long_email, "password": "password123"},
    )
    assert too_long_email.status_code == 422

    # Login by username and email both work
    login_by_email = client.post("/api/auth/login", json={"login": "alex@example.com", "password": "password123"})
    assert login_by_email.status_code == 200
    token = login_by_email.json()["access_token"]

    login_by_user = client.post("/api/auth/login", json={"login": "ALEX_DEV", "password": "password123"})
    assert login_by_user.status_code == 200

    # Wrong password -> 401 with WWW-Authenticate: Bearer
    bad_login = client.post("/api/auth/login", json={"login": "alex_dev", "password": "wrong"})
    assert bad_login.status_code == 401
    assert bad_login.headers.get("www-authenticate") == "Bearer"

    # /me requires valid token with sub and exp
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer invalid.token.here"}).status_code == 401

    no_exp = jwt.encode({"sub": "1"}, settings.jwt_secret, algorithm=settings.jwt_algorithm)
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {no_exp}"}).status_code == 401

    bool_sub = jwt.encode(
        {"sub": True, "exp": int((datetime.now(timezone.utc) + timedelta(minutes=10)).timestamp())},
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {bool_sub}"}).status_code == 401

    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["username"] == "alex_dev"


def test_categories_crud_and_defaults(client: TestClient):
    headers = _register_and_headers(client, "cat_user", "cat@example.com")

    # Registration creates 3 default categories
    cats = client.get("/api/categories", headers=headers)
    assert cats.status_code == 200
    assert len(cats.json()) == 3

    created = client.post(
        "/api/categories",
        headers=headers,
        json={"name": "Практика", "color": "#7c3aed"},
    )
    assert created.status_code == 201
    cat_id = created.json()["id"]

    # Duplicate name for same user -> 409
    dup = client.post(
        "/api/categories",
        headers=headers,
        json={"name": "практика", "color": "#111111"},
    )
    assert dup.status_code == 409

    # Invalid hex color -> 422
    bad_color = client.post(
        "/api/categories",
        headers=headers,
        json={"name": "Спорт", "color": "red"},
    )
    assert bad_color.status_code == 422

    # Update category via PUT and PATCH
    upd = client.put(
        f"/api/categories/{cat_id}",
        headers=headers,
        json={"name": "Учебная практика", "color": "#059669"},
    )
    assert upd.status_code == 200
    assert upd.json()["name"] == "Учебная практика"
    assert upd.json()["color"] == "#059669"

    patched = client.patch(
        f"/api/categories/{cat_id}",
        headers=headers,
        json={"color": "#0b6a55"},
    )
    assert patched.status_code == 200
    assert patched.json()["name"] == "Учебная практика"
    assert patched.json()["color"] == "#0b6a55"

    # Explicit null for non-nullable name/color -> 422
    assert client.patch(f"/api/categories/{cat_id}", headers=headers, json={"name": None}).status_code == 422
    assert client.patch(f"/api/categories/{cat_id}", headers=headers, json={"color": None}).status_code == 422

    # Delete category keeps attached task with category_id=None without bumping updated_at
    task_resp = client.post(
        "/api/tasks",
        headers=headers,
        json={"title": "Сдать отчёт", "category_id": cat_id},
    )
    assert task_resp.status_code == 201
    task_id = task_resp.json()["id"]
    updated_at_before = task_resp.json()["updated_at"]

    del_resp = client.delete(f"/api/categories/{cat_id}", headers=headers)
    assert del_resp.status_code == 204

    task_after = client.get(f"/api/tasks/{task_id}", headers=headers)
    assert task_after.status_code == 200
    assert task_after.json()["category_id"] is None
    assert task_after.json()["updated_at"] == updated_at_before


def test_tasks_crud_toggle_filters_and_stats(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    headers = _register_and_headers(client, "task_user", "tasks@example.com")
    cats = client.get("/api/categories", headers=headers).json()
    cat_id = cats[0]["id"]

    fixed_today = _pin_today(monkeypatch, date(2026, 11, 26))
    yesterday = (fixed_today - timedelta(days=1)).isoformat()
    tomorrow = (fixed_today + timedelta(days=1)).isoformat()

    t1 = client.post(
        "/api/tasks",
        headers=headers,
        json={
            "title": "Спроектировать схему БД",
            "description": "Подготовить ER-диаграмму для PostgreSQL",
            "priority": "high",
            "category_id": cat_id,
            "due_date": yesterday,
        },
    )
    assert t1.status_code == 201
    t1_data = t1.json()
    assert t1_data["is_completed"] is False
    assert t1_data["is_overdue"] is True

    t2 = client.post(
        "/api/tasks",
        headers=headers,
        json={
            "title": "Настроить Docker Compose",
            "priority": "medium",
            "status": "in_progress",
            "due_date": tomorrow,
        },
    )
    assert t2.status_code == 201
    t2_id = t2.json()["id"]

    # Toggle completion syncs status <-> is_completed atomically
    toggled = client.patch(f"/api/tasks/{t1_data['id']}/toggle", headers=headers)
    assert toggled.status_code == 200
    assert toggled.json()["is_completed"] is True
    assert toggled.json()["status"] == "done"
    assert toggled.json()["is_overdue"] is False

    # Untoggle
    untoggled = client.patch(f"/api/tasks/{t1_data['id']}/toggle", headers=headers)
    assert untoggled.status_code == 200
    assert untoggled.json()["is_completed"] is False
    assert untoggled.json()["status"] == "todo"

    # Update task via PUT and PATCH
    updated = client.put(
        f"/api/tasks/{t2_id}",
        headers=headers,
        json={"title": "Настроить Docker Compose и Nginx", "priority": "low", "status": "done"},
    )
    assert updated.status_code == 200
    assert updated.json()["is_completed"] is True
    assert updated.json()["priority"] == "low"

    patched = client.patch(
        f"/api/tasks/{t2_id}",
        headers=headers,
        json={"description": "Проверить healthcheck"},
    )
    assert patched.status_code == 200
    assert patched.json()["title"] == "Настроить Docker Compose и Nginx"
    assert patched.json()["description"] == "Проверить healthcheck"

    # Filter & overdue & search & sort & pagination
    only_active = client.get("/api/tasks?completed=false", headers=headers)
    assert len(only_active.json()) == 1
    assert only_active.json()[0]["id"] == t1_data["id"]

    only_overdue = client.get("/api/tasks?overdue=true", headers=headers)
    assert only_overdue.status_code == 200
    assert [t["id"] for t in only_overdue.json()] == [t1_data["id"]]

    not_overdue = client.get("/api/tasks?overdue=false", headers=headers)
    assert not_overdue.status_code == 200
    assert [t["id"] for t in not_overdue.json()] == [t2_id]

    searched = client.get("/api/tasks?search=Docker", headers=headers)
    assert len(searched.json()) == 1
    assert searched.json()[0]["id"] == t2_id

    # Stats
    stats = client.get("/api/tasks/stats", headers=headers)
    assert stats.status_code == 200
    assert stats.json() == {
        "total": 2,
        "active": 1,
        "completed": 1,
        "overdue": 1,
        "high_priority": 1,
        "medium_priority": 0,
        "low_priority": 1,
    }

    # Verify sort order and pagination with multiple subtasks (selectinload prevents row multiplication)
    client.post(f"/api/tasks/{t1_data['id']}/subtasks", headers=headers, json={"title": "Шаг 1"})
    client.post(f"/api/tasks/{t1_data['id']}/subtasks", headers=headers, json={"title": "Шаг 2"})

    two_days_ago = (fixed_today - timedelta(days=2)).isoformat()
    t3_id = client.post(
        "/api/tasks",
        headers=headers,
        json={"title": "Низкий приоритет, ранний срок", "priority": "low", "due_date": two_days_ago},
    ).json()["id"]
    t4_id = client.post(
        "/api/tasks",
        headers=headers,
        json={"title": "Средний приоритет, без срока", "priority": "medium", "due_date": None},
    ).json()["id"]

    by_priority = client.get("/api/tasks?sort=priority", headers=headers)
    assert by_priority.status_code == 200
    assert [t["id"] for t in by_priority.json()] == [t1_data["id"], t4_id, t3_id, t2_id]

    page_slice = client.get("/api/tasks?sort=priority&limit=2&offset=1", headers=headers)
    assert page_slice.status_code == 200
    assert [t["id"] for t in page_slice.json()] == [t4_id, t3_id]

    by_due = client.get("/api/tasks?sort=due_date", headers=headers)
    assert by_due.status_code == 200
    assert [t["id"] for t in by_due.json()] == [t3_id, t1_data["id"], t4_id, t2_id]

    # Delete task
    assert client.delete(f"/api/tasks/{t2_id}", headers=headers).status_code == 204
    assert client.get(f"/api/tasks/{t2_id}", headers=headers).status_code == 404


def test_subtasks_and_cascade_delete(client: TestClient):
    headers = _register_and_headers(client, "sub_user", "sub@example.com")
    task_id = client.post("/api/tasks", headers=headers, json={"title": "Подготовить защиту"}).json()["id"]

    sub = client.post(f"/api/tasks/{task_id}/subtasks", headers=headers, json={"title": "Сделать презентацию"})
    assert sub.status_code == 201
    sub_id = sub.json()["id"]
    assert sub.json()["is_completed"] is False

    toggled = client.patch(f"/api/subtasks/{sub_id}/toggle", headers=headers)
    assert toggled.status_code == 200
    assert toggled.json()["is_completed"] is True

    task_detail = client.get(f"/api/tasks/{task_id}", headers=headers).json()
    assert len(task_detail["subtasks"]) == 1
    assert task_detail["subtasks"][0]["is_completed"] is True

    # Delete subtask directly
    assert client.delete(f"/api/subtasks/{sub_id}", headers=headers).status_code == 204
    assert client.get(f"/api/tasks/{task_id}", headers=headers).json()["subtasks"] == []

    # Deleting parent task cascades to all child subtasks
    sub2_id = client.post(
        f"/api/tasks/{task_id}/subtasks", headers=headers, json={"title": "Проверить Docker"}
    ).json()["id"]
    sub3_id = client.post(
        f"/api/tasks/{task_id}/subtasks", headers=headers, json={"title": "Прогнать pytest"}
    ).json()["id"]
    assert client.delete(f"/api/tasks/{task_id}", headers=headers).status_code == 204
    assert client.get(f"/api/tasks/{task_id}", headers=headers).status_code == 404
    assert client.patch(f"/api/subtasks/{sub2_id}/toggle", headers=headers).status_code == 404
    assert client.delete(f"/api/subtasks/{sub3_id}", headers=headers).status_code == 404

    with sessionmaker(bind=app_main.engine)() as db:
        remaining = db.execute(select(Subtask).where(Subtask.task_id == task_id)).scalars().all()
        assert remaining == []


def test_user_data_isolation_and_validation(client: TestClient):
    h1 = _register_and_headers(client, "user_one", "one@example.com")
    h2 = _register_and_headers(client, "user_two", "two@example.com")

    cat1_id = client.get("/api/categories", headers=h1).json()[0]["id"]
    task1_id = client.post("/api/tasks", headers=h1, json={"title": "Секретная задача"}).json()["id"]
    sub1_id = client.post(
        f"/api/tasks/{task1_id}/subtasks", headers=h1, json={"title": "Внутренний шаг"}
    ).json()["id"]

    # User 2 cannot view, edit, toggle, or delete User 1's task, category, or subtask
    assert client.get(f"/api/tasks/{task1_id}", headers=h2).status_code == 404
    assert client.put(f"/api/tasks/{task1_id}", headers=h2, json={"title": "Взлом"}).status_code == 404
    assert client.patch(f"/api/tasks/{task1_id}", headers=h2, json={"title": "Взлом"}).status_code == 404
    assert client.patch(f"/api/tasks/{task1_id}/toggle", headers=h2).status_code == 404
    assert client.delete(f"/api/tasks/{task1_id}", headers=h2).status_code == 404
    assert client.put(f"/api/categories/{cat1_id}", headers=h2, json={"name": "Чужая"}).status_code == 404
    assert client.patch(f"/api/categories/{cat1_id}", headers=h2, json={"name": "Чужая"}).status_code == 404
    assert client.delete(f"/api/categories/{cat1_id}", headers=h2).status_code == 404
    assert client.patch(f"/api/subtasks/{sub1_id}/toggle", headers=h2).status_code == 404
    assert client.delete(f"/api/subtasks/{sub1_id}", headers=h2).status_code == 404

    # User 2 cannot attach User 1's category to their task
    bad_cat_task = client.post(
        "/api/tasks",
        headers=h2,
        json={"title": "Чужая категория", "category_id": cat1_id},
    )
    assert bad_cat_task.status_code == 404

    # Blank title, explicit null on non-nullable fields, and out-of-range IDs rejected with 422 (never 500)
    assert client.post("/api/tasks", headers=h1, json={"title": "   "}).status_code == 422
    assert client.patch(f"/api/tasks/{task1_id}", headers=h1, json={"title": None}).status_code == 422
    assert client.patch(f"/api/tasks/{task1_id}", headers=h1, json={"priority": None}).status_code == 422
    assert client.get("/api/tasks/0", headers=h1).status_code == 422
    assert client.get("/api/tasks/-5", headers=h1).status_code == 422
    assert client.get("/api/tasks/99999999999999999999", headers=h1).status_code == 422
    assert client.get("/api/tasks?category_id=99999999999999999999", headers=h1).status_code == 422
    assert client.get("/api/tasks?offset=99999999999999999999", headers=h1).status_code == 422
    assert client.post("/api/tasks", headers=h1, json={"title": "Переполнение", "category_id": 9999999999999}).status_code == 422

    # Non-ASCII digits or oversized numeric sub claims must return 401 (never 500)
    future_exp = int((datetime.now(timezone.utc) + timedelta(minutes=15)).timestamp())
    for bad_sub in ("١٢٣", "99999999999999999999", "0"):
        bad_token = jwt.encode(
            {"sub": bad_sub, "exp": future_exp},
            settings.jwt_secret,
            algorithm=settings.jwt_algorithm,
        )
        assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {bad_token}"}).status_code == 401

    # Unicode username where .lower() != .casefold() logs in consistently on SQLite and PostgreSQL
    _register_and_headers(client, "Straße", "strasse@example.com", password="secret123")
    assert (
        client.post("/api/auth/login", json={"login": "straße", "password": "secret123"}).status_code
        == 200
    )


def test_edge_cases_password_bytes_search_escaping_and_status_conflict(client: TestClient):
    # 42 Cyrillic chars = 84 UTF-8 bytes (> bcrypt 72-byte limit) -> clean 422 on register
    long_cyrillic = "пароль" * 7
    resp = client.post(
        "/api/auth/register",
        json={"username": "cyr_user", "email": "cyr@example.com", "password": long_cyrillic},
    )
    assert resp.status_code == 422

    headers = _register_and_headers(client, "edge_user", "edge@example.com")
    client.post("/api/tasks", headers=headers, json={"title": "Готовность 100%"})
    client.post("/api/tasks", headers=headers, json={"title": "Готовность 1000"})
    client.post("/api/tasks", headers=headers, json={"title": "Отчёт_2026"})
    client.post("/api/tasks", headers=headers, json={"title": "ОтчётX2026"})

    # Searching "100%" and "_" must match literally, not treat "%" or "_" as SQL wildcards
    matched = client.get("/api/tasks?search=100%25", headers=headers)
    assert matched.status_code == 200
    assert [t["title"] for t in matched.json()] == ["Готовность 100%"]

    matched_underscore = client.get("/api/tasks?search=Отчёт_2026", headers=headers)
    assert matched_underscore.status_code == 200
    assert [t["title"] for t in matched_underscore.json()] == ["Отчёт_2026"]

    # Contradictory status and is_completed must fail with 422
    task_id = matched.json()[0]["id"]
    conflict = client.patch(
        f"/api/tasks/{task_id}",
        headers=headers,
        json={"status": "done", "is_completed": False},
    )
    assert conflict.status_code == 422

    # Expired JWT token rejected with 401
    expired = jwt.encode(
        {"sub": "1", "exp": int((datetime.now(timezone.utc) - timedelta(minutes=5)).timestamp())},
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {expired}"}).status_code == 401


def test_category_rename_conflict_task_null_clear_and_long_login(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
):
    headers = _register_and_headers(client, "qa_user", "qa@example.com")

    # Login with >72 UTF-8 bytes (Cyrillic or ASCII) returns 401 consistently
    exact_72_bytes = "п" * 36
    _register_and_headers(client, "exact72_user", "exact72@example.com", password=exact_72_bytes)
    assert (
        client.post("/api/auth/login", json={"login": "exact72_user", "password": exact_72_bytes}).status_code
        == 200
    )
    assert (
        client.post(
            "/api/auth/login",
            json={"login": "exact72_user", "password": f"{exact_72_bytes}а"},
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/api/auth/login",
            json={"login": "qa_user", "password": "a" * 73},
        ).status_code
        == 401
    )

    long_login = client.post(
        "/api/auth/login",
        json={"login": "qa_user", "password": "пароль" * 7},
    )
    assert long_login.status_code == 401

    cats = client.get("/api/categories", headers=headers).json()
    c1_id = cats[0]["id"]
    c2_name = cats[1]["name"]

    # Renaming category to an existing category name (different Cyrillic case) -> 409
    dup_rename = client.put(
        f"/api/categories/{c1_id}",
        headers=headers,
        json={"name": c2_name.upper()},
    )
    assert dup_rename.status_code == 409

    fixed_today = _pin_today(monkeypatch, date(2026, 11, 26))

    # Clearing nullable fields category_id and due_date via PATCH -> null persisted
    created = client.post(
        "/api/tasks",
        headers=headers,
        json={"title": "Задача с категорией и сроком", "category_id": c1_id, "due_date": fixed_today.isoformat()},
    ).json()
    assert created["is_overdue"] is False
    assert client.get("/api/tasks/stats", headers=headers).json()["overdue"] == 0
    cleared = client.patch(
        f"/api/tasks/{created['id']}",
        headers=headers,
        json={"category_id": None, "due_date": None},
    )
    assert cleared.status_code == 200
    assert cleared.json()["category_id"] is None
    assert cleared.json()["due_date"] is None

    # Full PUT requires required fields (empty body -> 422)
    assert client.put(f"/api/tasks/{created['id']}", headers=headers, json={}).status_code == 422
    assert client.put(f"/api/categories/{c1_id}", headers=headers, json={}).status_code == 422


def test_openapi_schema_contract(client: TestClient):
    resp = client.get("/openapi.json")
    assert resp.status_code == 200
    spec = resp.json()
    assert Settings.model_fields["app_version"].default == "1.2.1"
    assert app_schemas.HealthOut.model_fields["version"].examples == ["1.2.1"]
    assert spec["info"]["version"] == settings.app_version
    assert [tag["name"] for tag in spec["tags"]] == [
        "Система",
        "Аутентификация",
        "Категории",
        "Задачи",
        "Подзадачи",
    ]
    assert len(spec["paths"]) == 14
    http_methods = {"get", "post", "put", "patch", "delete"}
    operation_count = sum(
        sum(1 for method in ops if method.lower() in http_methods)
        for ops in spec["paths"].values()
    )
    assert operation_count == 21
    assert spec["components"]["schemas"]["HealthOut"]["properties"]["version"]["examples"] == ["1.2.1"]
    assert "Неверный логин или пароль" in spec["paths"]["/api/auth/login"]["post"]["responses"]["401"]["description"]
    assert "post" in spec["paths"]["/api/auth/logout"]
    assert "409" in spec["paths"]["/api/auth/register"]["post"]["responses"]
    assert "email" in spec["paths"]["/api/auth/register"]["post"]["responses"]["409"]["description"]
    assert "Категория" in spec["paths"]["/api/categories"]["post"]["responses"]["409"]["description"]
    assert "BearerAuth" in spec["components"]["securitySchemes"]
    assert "HealthOut" in spec["components"]["schemas"]
    assert "ErrorOut" in spec["components"]["schemas"]

    health_ops = spec["paths"]["/api/health"]["get"]
    assert "503" in health_ops["responses"]

    tasks_get = spec["paths"]["/api/tasks"]["get"]
    param_names = {p["name"] for p in tasks_get["parameters"]}
    assert {
        "completed",
        "overdue",
        "status",
        "priority",
        "category_id",
        "search",
        "sort",
        "today",
        "limit",
        "offset",
    } <= param_names

    assert "patch" in spec["paths"]["/api/tasks/{task_id}"]
    assert "patch" in spec["paths"]["/api/categories/{category_id}"]

    # Optional non-nullable update fields must not advertise null in OpenAPI schema
    cat_update_schema = spec["components"]["schemas"]["CategoryUpdate"]
    assert "required" not in cat_update_schema
    for field_name in ("name", "color"):
        prop = cat_update_schema["properties"][field_name]
        assert prop.get("type") == "string"
        assert "anyOf" not in prop

    task_update_schema = spec["components"]["schemas"]["TaskUpdate"]
    assert "required" not in task_update_schema
    for field_name in ("title", "priority", "status", "is_completed"):
        prop = task_update_schema["properties"][field_name]
        assert "anyOf" not in prop
        assert prop.get("type") != "null"


def test_nul_byte_rejection_password_sanitization_and_db_url(client: TestClient):
    # Validation errors on auth must never echo back the rejected password
    secret_pw = "MyRejectedSecretPassword!9876543210" + ("x" * 60)
    bad_reg = client.post(
        "/api/auth/register",
        json={"username": "no_echo_user", "email": "noecho@example.com", "password": secret_pw},
    )
    assert bad_reg.status_code == 422
    assert secret_pw not in bad_reg.text
    for item in bad_reg.json()["detail"]:
        assert "input" not in item

    headers = _register_and_headers(client, "nul_user", "nul@example.com")

    # NUL bytes in persisted fields or search must return 422 (never PostgreSQL 500)
    assert client.post("/api/categories", headers=headers, json={"name": "Bad\x00Cat"}).status_code == 422
    assert client.post("/api/tasks", headers=headers, json={"title": "Bad\x00Task"}).status_code == 422
    assert (
        client.post(
            "/api/tasks",
            headers=headers,
            json={"title": "Valid", "description": "Desc\x00Bad"},
        ).status_code
        == 422
    )
    task_id = client.post("/api/tasks", headers=headers, json={"title": "Clean task"}).json()["id"]
    assert (
        client.post(f"/api/tasks/{task_id}/subtasks", headers=headers, json={"title": "Sub\x00Bad"}).status_code
        == 422
    )
    nul_search = client.get("/api/tasks", headers=headers, params={"search": "abc\x00def"})
    assert nul_search.status_code == 422
    assert isinstance(nul_search.json()["detail"], list)

    # URL.create safely handles special characters in POSTGRES_PASSWORD
    cfg = Settings(
        database_url=None,
        postgres_host="db",
        postgres_port=5432,
        postgres_user="taskuser",
        postgres_password="p@ss#word/123?%",
        postgres_db="taskplanner",
    )
    url = cfg.resolved_database_url
    assert url.password == "p@ss#word/123?%"
    assert url.host == "db"
    assert url.database == "taskplanner"


def test_strict_validation_unicode_logout_pagination_and_security(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
):
    # Whitespace-only password and invalid email must be rejected with localized Russian 422 messages
    ws_pw = client.post(
        "/api/auth/register",
        json={"username": "ws_pass_user", "email": "ws@example.com", "password": "      "},
    )
    assert ws_pw.status_code == 422
    assert "пробел" in ws_pw.json()["detail"][0]["msg"].lower()

    bad_email = client.post(
        "/api/auth/register",
        json={"username": "bad_mail_user", "email": "not-an-email", "password": "password123"},
    )
    assert bad_email.status_code == 422
    assert "электронной почты" in bad_email.json()["detail"][0]["msg"].lower()

    # Unicode dotted capital I (U+0130) registers and logs in cleanly on both SQLite and PostgreSQL
    reg_tr = client.post(
        "/api/auth/register",
        json={"username": "İstanbul_proof", "email": "istanbul@example.com", "password": "password123"},
    )
    assert reg_tr.status_code == 201
    login_tr = client.post(
        "/api/auth/login",
        json={"login": "İstanbul_proof", "password": "password123"},
    )
    assert login_tr.status_code == 200
    tr_headers = {"Authorization": f"Bearer {login_tr.json()['access_token']}"}

    # Strict payload typing: reject booleans as int, ints as date, string as bool, unknown extra fields
    assert (
        client.post("/api/tasks", headers=tr_headers, json={"title": "T", "category_id": True}).status_code
        == 422
    )
    assert (
        client.post("/api/tasks", headers=tr_headers, json={"title": "T", "due_date": 0}).status_code
        == 422
    )
    assert (
        client.post("/api/tasks", headers=tr_headers, json={"title": "T", "is_completed": "yes"}).status_code
        == 422
    )
    assert (
        client.post("/api/tasks", headers=tr_headers, json={"title": "T", "unknown_field": 1}).status_code
        == 422
    )

    # POST /api/tasks accepts is_completed: true and syncs status -> done
    done_task = client.post(
        "/api/tasks",
        headers=tr_headers,
        json={"title": "Сразу готовая задача", "is_completed": True},
    )
    assert done_task.status_code == 201
    assert done_task.json()["is_completed"] is True
    assert done_task.json()["status"] == "done"

    # Client-provided `today` parameter controls overdue consistently in tasks and stats
    dated_task = client.post(
        "/api/tasks",
        headers=tr_headers,
        json={"title": "Дедлайн 15 декабря", "due_date": "2026-12-15"},
    )
    assert dated_task.status_code == 201
    dated_id = dated_task.json()["id"]
    before_deadline = client.get("/api/tasks?today=2026-12-15", headers=tr_headers)
    assert before_deadline.status_code == 200
    assert before_deadline.headers.get("x-total-count") == "2"
    assert next(t for t in before_deadline.json() if t["id"] == dated_id)["is_overdue"] is False
    assert client.get("/api/tasks/stats?today=2026-12-15", headers=tr_headers).json()["overdue"] == 0

    after_deadline = client.get("/api/tasks?today=2026-12-16", headers=tr_headers)
    assert after_deadline.status_code == 200
    assert next(t for t in after_deadline.json() if t["id"] == dated_id)["is_overdue"] is True
    assert client.get("/api/tasks/stats?today=2026-12-16", headers=tr_headers).json()["overdue"] == 1
    assert client.get(f"/api/tasks/{dated_id}?today=2026-12-16", headers=tr_headers).json()["is_overdue"] is True

    # Strict date query validation: numeric timestamps like today=0 must be rejected with 422
    assert client.get("/api/tasks?today=0", headers=tr_headers).status_code == 422
    assert client.get("/api/tasks/stats?today=0", headers=tr_headers).status_code == 422
    assert client.get(f"/api/tasks/{dated_id}?today=0", headers=tr_headers).status_code == 422

    # Tokens missing jti claim must be rejected with 401
    future_exp = int((datetime.now(timezone.utc) + timedelta(minutes=15)).timestamp())
    no_jti = jwt.encode({"sub": "1", "exp": future_exp}, settings.jwt_secret, algorithm=settings.jwt_algorithm)
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {no_jti}"}).status_code == 401

    # Server-side logout revokes the JWT immediately
    assert client.post("/api/auth/logout", headers=tr_headers).status_code == 204
    assert client.get("/api/auth/me", headers=tr_headers).status_code == 401
    assert client.post("/api/auth/logout", headers=tr_headers).status_code == 401

    # Custom /docs page uses pinned Swagger UI with SRI and external init script
    docs_html = client.get("/docs")
    assert docs_html.status_code == 200
    assert "swagger-ui-dist@5.36.0" in docs_html.text
    assert 'integrity="sha384-' in docs_html.text
    assert 'src="/docs/init.js"' in docs_html.text
    docs_js = client.get("/docs/init.js")
    assert docs_js.status_code == 200
    assert "SwaggerUIBundle" in docs_js.text
    assert "validatorUrl: null" in docs_js.text

    # Auth rate limiter returns 429 with Retry-After once threshold is exceeded
    monkeypatch.setattr(app_main.settings, "auth_rate_limit_per_minute", 3)
    app_main._reset_rate_limiter()
    for _ in range(3):
        res = client.post("/api/auth/login", json={"login": "nobody", "password": "wrong"})
        assert res.status_code == 401
    limited = client.post("/api/auth/login", json={"login": "nobody", "password": "wrong"})
    assert limited.status_code == 429
    assert int(limited.headers.get("retry-after", "0")) >= 1

    # X-Real-IP is only trusted from private/loopback proxies (never public direct peers)
    class _FakeClient:
        def __init__(self, host: str):
            self.host = host

    class _FakeReq:
        def __init__(self, host: str, headers: dict[str, str]):
            self.client = _FakeClient(host)
            self.headers = headers

    assert app_main._resolve_rate_limit_key(_FakeReq("172.18.0.3", {"x-real-ip": "203.0.113.5"})) == "203.0.113.5"
    assert app_main._resolve_rate_limit_key(_FakeReq("198.51.100.7", {"x-real-ip": "203.0.113.5"})) == "198.51.100.7"

    # Production config guard rejects default/whitespace JWT_SECRET and default/empty POSTGRES_PASSWORD
    for bad_secret in ("dev-secret-change-in-production-32bytes", " " * 32, " dev-secret-change-in-production-32bytes "):
        monkeypatch.setattr(
            app_main,
            "settings",
            Settings(
                environment="prod",
                jwt_secret=bad_secret,
                database_url=None,
                postgres_host="db",
            ),
        )
        with pytest.raises(RuntimeError, match="JWT_SECRET"):
            app_main._validate_production_config()

    for bad_pg_pw in ("taskpass_change_me", "", "   "):
        monkeypatch.setattr(
            app_main,
            "settings",
            Settings(
                environment="production",
                jwt_secret="x" * 40,
                database_url=None,
                postgres_host="db",
                postgres_password=bad_pg_pw,
            ),
        )
        with pytest.raises(RuntimeError, match="POSTGRES_PASSWORD"):
            app_main._validate_production_config()

    monkeypatch.setattr(
        app_main,
        "settings",
        Settings(
            environment="production",
            jwt_secret="x" * 40,
            database_url="postgresql+psycopg://taskuser:taskpass_change_me@db:5432/taskplanner",
        ),
    )
    with pytest.raises(RuntimeError, match="POSTGRES_PASSWORD"):
        app_main._validate_production_config()

    monkeypatch.setattr(
        app_main,
        "settings",
        Settings(
            environment="production",
            jwt_secret="x" * 40,
            database_url=None,
            postgres_host="db",
            postgres_password="UniqueStrongProdPassword!2026",
        ),
    )
    app_main._validate_production_config()
