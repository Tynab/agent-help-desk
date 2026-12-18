"""Shared test setup.

Settings are read once at import time, so the environment must be prepared before
``app.main`` is imported. Tests use a throwaway SQLite database by default; set
TEST_DATABASE_URL (e.g. postgresql+psycopg://...) to run the same suite on PostgreSQL.
"""

import os
import tempfile
from collections.abc import Iterator
from pathlib import Path
from uuid import uuid4

import pytest

_TEST_ROOT = Path(tempfile.mkdtemp(prefix="agent-help-desk-tests-"))
_RUN_ID = uuid4().hex

os.environ["ENVIRONMENT"] = "test"
os.environ["DATABASE_URL"] = os.environ.get(
    "TEST_DATABASE_URL", f"sqlite:///{_TEST_ROOT / f'{_RUN_ID}.db'}"
)
os.environ["LANGGRAPH_DATABASE_URL"] = ""
os.environ["LANGGRAPH_DB_PATH"] = str(_TEST_ROOT / f"{_RUN_ID}-checkpoints.db")
os.environ["JWT_SECRET"] = "unit-test-secret-at-least-32-bytes-long"
os.environ["DEMO_MODE"] = "true"
os.environ["OPENAI_API_KEY"] = ""
os.environ["SEED_APPROVER_EMAIL"] = "approver@nexadesk.local"
os.environ["SEED_APPROVER_PASSWORD"] = "ChangeMe123!"

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

APPROVER_EMAIL = "approver@nexadesk.local"
APPROVER_PASSWORD = "ChangeMe123!"


@pytest.fixture(scope="session")
def client() -> Iterator[TestClient]:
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
    assert response.status_code == 201, response.text
    auth = response.json()
    return payload, {"Authorization": f"Bearer {auth['access_token']}"}


def approver_headers(client: TestClient) -> dict:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": APPROVER_EMAIL, "password": APPROVER_PASSWORD},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def create_case(client: TestClient, headers: dict, request: str, asset_id: str | None = None) -> dict:
    response = client.post("/api/v1/cases", json={"request": request, "asset_id": asset_id}, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


SECURITY_REQUEST = "Tôi vừa làm mất laptop có dữ liệu khách hàng, cần xử lý khẩn cấp."
IT_REQUEST = "Tôi không đăng nhập được VPN từ sáng nay."
