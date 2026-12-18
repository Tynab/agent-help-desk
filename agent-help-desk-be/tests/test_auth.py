from uuid import uuid4

import jwt
import pytest
from fastapi.testclient import TestClient

from conftest import register_employee


def test_health(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "mode": "demo", "model": "gpt-4.1-mini", "database": "ok"}
    assert client.get("/api/v1/health").json()["database"] == "ok"
    assert response.headers["X-Request-ID"]
    echoed = client.get("/health", headers={"X-Request-ID": "trace-123"})
    assert echoed.headers["X-Request-ID"] == "trace-123"


def test_register_login_and_me(client: TestClient) -> None:
    payload, headers = register_employee(client)
    profile = client.get("/api/v1/auth/me", headers=headers)
    assert profile.status_code == 200
    assert profile.json()["employee_id"] == payload["employee_id"].upper()
    assert profile.json()["role"] == "employee"

    login = client.post(
        "/api/v1/auth/login",
        json={"email": payload["email"].upper(), "password": payload["password"]},
    )
    assert login.status_code == 200
    assert login.json()["user"]["email"] == payload["email"]


def test_register_normalises_and_trims_fields(client: TestClient) -> None:
    suffix = uuid4().hex[:8]
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": f"Mixed.Case-{suffix}@Example.com",
            "employee_id": f" emp-{suffix} ",
            "full_name": "  Trần Thị Bình  ",
            "department": " Finance ",
            "password": "SecurePass123!",
        },
    )
    assert response.status_code == 201, response.text
    user = response.json()["user"]
    assert user["email"] == f"mixed.case-{suffix}@example.com"
    assert user["employee_id"] == f"EMP-{suffix}".upper()
    assert user["full_name"] == "Trần Thị Bình"
    assert user["department"] == "Finance"


def test_duplicate_email_or_employee_id_is_rejected(client: TestClient) -> None:
    payload, _ = register_employee(client)
    same_email = {**payload, "employee_id": f"EMP-{uuid4().hex[:8]}", "email": payload["email"].upper()}
    assert client.post("/api/v1/auth/register", json=same_email).status_code == 409
    same_employee = {**payload, "email": f"other-{uuid4().hex[:8]}@example.com"}
    assert client.post("/api/v1/auth/register", json=same_employee).status_code == 409


def test_register_rejects_blank_fields_and_overlong_password(client: TestClient) -> None:
    suffix = uuid4().hex[:8]
    base = {
        "email": f"blank-{suffix}@example.com",
        "employee_id": f"EMP-{suffix}",
        "full_name": "Nguyễn Minh An",
        "department": "Sales",
        "password": "SecurePass123!",
    }
    assert client.post("/api/v1/auth/register", json={**base, "full_name": "    "}).status_code == 422
    # 30 Vietnamese characters are 90 bytes in UTF-8, past bcrypt's 72-byte limit.
    assert client.post("/api/v1/auth/register", json={**base, "password": "ạ" * 30}).status_code == 422
    assert client.post("/api/v1/auth/register", json={**base, "email": "not-an-email"}).status_code == 422


def test_login_failures_return_401(client: TestClient) -> None:
    payload, _ = register_employee(client)
    wrong_password = client.post(
        "/api/v1/auth/login", json={"email": payload["email"], "password": "WrongPass123!"}
    )
    assert wrong_password.status_code == 401
    unknown = client.post(
        "/api/v1/auth/login", json={"email": "nobody@example.com", "password": "WrongPass123!"}
    )
    assert unknown.status_code == 401
    assert unknown.json()["detail"] == wrong_password.json()["detail"]
    too_long = client.post(
        "/api/v1/auth/login", json={"email": payload["email"], "password": "ạ" * 40}
    )
    assert too_long.status_code == 401


def test_protected_endpoints_reject_missing_or_bad_tokens(client: TestClient) -> None:
    assert client.get("/api/v1/auth/me").status_code == 401
    assert client.get("/api/v1/auth/me", headers={"Authorization": "Bearer not-a-jwt"}).status_code == 401
    forged = jwt.encode({"sub": "someone", "exp": 9999999999}, "a-different-secret-that-is-long-enough", algorithm="HS256")
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {forged}"}).status_code == 401
    expired = jwt.encode({"sub": "someone", "exp": 1}, "unit-test-secret-at-least-32-bytes-long", algorithm="HS256")
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {expired}"}).status_code == 401


def test_timestamps_are_utc(client: TestClient) -> None:
    _, headers = register_employee(client)
    created_at = client.get("/api/v1/auth/me", headers=headers).json()["created_at"]
    assert created_at.endswith("Z") or created_at.endswith("+00:00")


def test_repeated_login_failures_are_throttled(client: TestClient) -> None:
    payload, _ = register_employee(client)
    for _ in range(5):
        wrong = client.post("/api/v1/auth/login", json={"email": payload["email"], "password": "WrongPass123!"})
        assert wrong.status_code == 401
    blocked = client.post("/api/v1/auth/login", json={"email": payload["email"], "password": payload["password"]})
    assert blocked.status_code == 429
    assert int(blocked.headers["Retry-After"]) > 0


def test_registration_can_be_closed_or_limited_to_company_domains(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.config import settings

    suffix = uuid4().hex[:8]
    payload = {
        "email": f"new-{suffix}@gmail.com",
        "employee_id": f"EMP-{suffix}",
        "full_name": "Lê Văn Cường",
        "department": "IT",
        "password": "SecurePass123!",
    }
    monkeypatch.setattr(settings, "registration_email_domains", "nexadesk.local, example.com")
    assert client.post("/api/v1/auth/register", json=payload).status_code == 403
    monkeypatch.setattr(settings, "allow_self_registration", False)
    assert client.get("/api/v1/auth/config").json() == {"allow_registration": False}
    assert client.post(
        "/api/v1/auth/register", json={**payload, "email": f"new-{suffix}@example.com"}
    ).status_code == 403


def test_seed_approver_follows_settings_changes(client: TestClient) -> None:
    from app.auth import seed_approver
    from app.config import DEV_APPROVER_PASSWORD, Settings
    from app.database import SessionLocal
    from app.database_access import DatabaseAccess
    from app.security import hash_password, verify_password

    production = Settings(
        _env_file=None,
        environment="production",
        jwt_secret="p" * 48,
        seed_approver_email="security-lead@nexadesk.local",
        seed_approver_password="Rotated-Approver-Pass-1",
    )
    with SessionLocal() as session:
        data = DatabaseAccess(session)
        approver = data.get_user_by_employee_id("SEC-APPROVER")
        try:
            seed_approver(production, data)
            session.refresh(approver)
            assert approver.email == "security-lead@nexadesk.local"
            assert verify_password("Rotated-Approver-Pass-1", approver.password_hash)
            assert data.get_user_by_email("approver@nexadesk.local") is None
        finally:
            approver.email = "approver@nexadesk.local"
            approver.password_hash = hash_password(DEV_APPROVER_PASSWORD)
            data.save_user(approver)
