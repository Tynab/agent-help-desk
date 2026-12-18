import os
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient


TEST_ROOT = Path("/private/tmp/nexadesk-api-tests")
TEST_ROOT.mkdir(parents=True, exist_ok=True)
run_id = uuid4().hex
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_ROOT / f'{run_id}.db'}"
os.environ["LANGGRAPH_DATABASE_URL"] = ""
os.environ["LANGGRAPH_DB_PATH"] = str(TEST_ROOT / f"{run_id}-checkpoints.db")
os.environ["JWT_SECRET"] = "unit-test-secret-at-least-32-bytes-long"
os.environ["DEMO_MODE"] = "true"

from app.main import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as test_client:
        yield test_client


def register_employee(client: TestClient, suffix: str | None = None) -> tuple[dict, dict]:
    suffix = suffix or uuid4().hex[:8]
    payload = {
        "email": f"employee-{suffix}@example.com",
        "employee_id": f"EMP-{suffix}",
        "full_name": "Nguyễn Minh An",
        "department": "Sales",
        "password": "SecurePass123!",
    }
    response = client.post("/api/v1/auth/register", json=payload)
    assert response.status_code == 201
    auth = response.json()
    return payload, {"Authorization": f"Bearer {auth['access_token']}"}


def test_health(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_register_login_and_me(client: TestClient) -> None:
    payload, headers = register_employee(client)
    profile = client.get("/api/v1/auth/me", headers=headers)
    assert profile.status_code == 200
    assert profile.json()["employee_id"] == payload["employee_id"].upper()
    assert profile.json()["role"] == "employee"

    login = client.post(
        "/api/v1/auth/login",
        json={"email": payload["email"], "password": payload["password"]},
    )
    assert login.status_code == 200
    assert login.json()["user"]["email"] == payload["email"]


def test_case_endpoints_require_authentication(client: TestClient) -> None:
    assert client.get("/api/v1/cases").status_code == 401
    assert client.post("/api/v1/cases", json={"request": "VPN không thể kết nối từ sáng nay"}).status_code == 401


def test_it_case_is_persisted_for_owner(client: TestClient) -> None:
    _, headers = register_employee(client)
    response = client.post(
        "/api/v1/cases",
        json={"request": "Tôi không đăng nhập được VPN từ sáng nay.", "asset_id": "LT-1024"},
        headers=headers,
    )
    assert response.status_code == 201
    body = response.json()
    assert body["category"] == "it"
    assert body["status"] == "completed"
    listed = client.get("/api/v1/cases", headers=headers).json()
    assert [item["id"] for item in listed] == [body["id"]]


def test_case_isolation_and_approver_resume(client: TestClient) -> None:
    _, owner_headers = register_employee(client)
    _, other_headers = register_employee(client)
    created = client.post(
        "/api/v1/cases",
        json={
            "request": "Tôi vừa làm mất laptop có dữ liệu khách hàng, cần xử lý khẩn cấp.",
            "asset_id": "LT-8842",
        },
        headers=owner_headers,
    )
    case = created.json()
    assert case["status"] == "pending_approval"
    assert client.get(f"/api/v1/cases/{case['id']}", headers=other_headers).status_code == 404
    assert client.post(
        f"/api/v1/cases/{case['id']}/approval",
        json={"approved": True, "note": "Employee cannot approve"},
        headers=owner_headers,
    ).status_code == 403

    approver_login = client.post(
        "/api/v1/auth/login",
        json={"email": "approver@nexadesk.local", "password": "ChangeMe123!"},
    )
    approver_headers = {"Authorization": f"Bearer {approver_login.json()['access_token']}"}
    approved = client.post(
        f"/api/v1/cases/{case['id']}/approval",
        json={"approved": True, "note": "Approved for containment"},
        headers=approver_headers,
    )
    assert approved.status_code == 200
    assert approved.json()["status"] == "completed"
    assert approved.json()["approval_status"] == "approved"
