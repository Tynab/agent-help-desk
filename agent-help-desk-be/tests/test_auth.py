from uuid import uuid4

import jwt
from fastapi.testclient import TestClient

from conftest import register_employee


def test_health(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "mode": "demo", "model": "gpt-4.1-mini"}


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
