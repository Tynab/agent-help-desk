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
os.environ["ALLOW_SELF_REGISTRATION"] = "true"
os.environ["REGISTRATION_EMAIL_DOMAINS"] = ""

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


def get_case(client: TestClient, headers: dict, case_id: str) -> dict:
    response = client.get(f"/api/v1/cases/{case_id}", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def create_case(client: TestClient, headers: dict, request: str, asset_id: str | None = None) -> dict:
    """Create a case and return it after its background workflow has run.

    TestClient only returns once the response's background tasks have finished, so the
    stored case already holds the workflow outcome.
    """
    response = client.post("/api/v1/cases", json={"request": request, "asset_id": asset_id}, headers=headers)
    assert response.status_code == 201, response.text
    assert response.json()["status"] == "processing"
    return get_case(client, headers, response.json()["id"])


def decide(client: TestClient, headers: dict, case_id: str, approved: bool, note: str = "Đã kiểm tra") -> dict:
    response = client.post(
        f"/api/v1/cases/{case_id}/approval", json={"approved": approved, "note": note}, headers=headers
    )
    assert response.status_code == 202, response.text
    assert response.json()["status"] == "processing"
    return get_case(client, headers, case_id)


class FakeLLM:
    """Stands in for ChatOpenAI: structured output for classify/plan, free text for finalize."""

    def __init__(self, category="general", urgency="low", steps=None, final="Đã xử lý yêu cầu.", fail_on=None):
        self.category = category
        self.urgency = urgency
        self.steps = steps or ["Tra cứu knowledge base nội bộ", "Gửi hướng dẫn cho nhân viên"]
        self.final = final
        self.fail_on = fail_on
        self.prompts: list[list] = []

    def with_structured_output(self, schema):
        from app.graph import ActionPlan, Classification

        outer = self

        class _Runner:
            def invoke(self, messages):
                outer.prompts.append(messages)
                if schema is Classification:
                    if outer.fail_on == "classify":
                        raise RuntimeError("classifier unavailable")
                    return Classification(category=outer.category, urgency=outer.urgency, confidence=0.9)
                assert schema is ActionPlan
                return ActionPlan(steps=outer.steps)

        return _Runner()

    def invoke(self, messages):
        from langchain_core.messages import AIMessage

        self.prompts.append(messages)
        if self.fail_on == "finalize":
            raise RuntimeError("model timed out")
        return AIMessage(content=[{"type": "text", "text": self.final}])


SECURITY_REQUEST = "Tôi vừa làm mất laptop có dữ liệu khách hàng, cần xử lý khẩn cấp."
IT_REQUEST = "Tôi không đăng nhập được VPN từ sáng nay."
