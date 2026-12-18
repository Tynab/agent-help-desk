from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from conftest import IT_REQUEST, SECURITY_REQUEST, approver_headers, create_case, register_employee


def test_case_endpoints_require_authentication(client: TestClient) -> None:
    assert client.get("/api/v1/cases").status_code == 401
    assert client.get("/api/v1/stats").status_code == 401
    assert client.post("/api/v1/cases", json={"request": "VPN không thể kết nối từ sáng nay"}).status_code == 401


def test_it_case_is_completed_and_persisted_for_owner(client: TestClient) -> None:
    _, headers = register_employee(client)
    body = create_case(client, headers, IT_REQUEST, "LT-1024")
    assert body["category"] == "it"
    assert body["status"] == "completed"
    assert body["approval_required"] is False
    assert body["trace"] == [
        "intake",
        "classify_request",
        "retrieve_policy",
        "create_action_plan",
        "assess_risk",
        "execute_actions",
        "finalize_response",
    ]
    listed = client.get("/api/v1/cases", headers=headers).json()
    assert [item["id"] for item in listed] == [body["id"]]
    fetched = client.get(f"/api/v1/cases/{body['id']}", headers=headers).json()
    assert fetched["final_response"] == body["final_response"]


def test_case_request_is_validated(client: TestClient) -> None:
    _, headers = register_employee(client)
    blank = client.post("/api/v1/cases", json={"request": " " * 20}, headers=headers)
    assert blank.status_code == 422
    too_long = client.post("/api/v1/cases", json={"request": "x" * 4001}, headers=headers)
    assert too_long.status_code == 422
    body = create_case(client, headers, IT_REQUEST, "   ")
    assert body["asset_id"] is None


def test_case_isolation_and_approver_resume(client: TestClient) -> None:
    _, owner_headers = register_employee(client)
    _, other_headers = register_employee(client)
    case = create_case(client, owner_headers, SECURITY_REQUEST, "LT-8842")
    assert case["status"] == "pending_approval"
    assert case["interrupt_payload"]["type"] == "human_approval"
    assert client.get(f"/api/v1/cases/{case['id']}", headers=other_headers).status_code == 404
    assert case["id"] not in [item["id"] for item in client.get("/api/v1/cases", headers=other_headers).json()]
    assert client.post(
        f"/api/v1/cases/{case['id']}/approval",
        json={"approved": True, "note": "Employee cannot approve"},
        headers=owner_headers,
    ).status_code == 403

    reviewer = approver_headers(client)
    assert case["id"] in [item["id"] for item in client.get("/api/v1/cases", headers=reviewer).json()]
    approved = client.post(
        f"/api/v1/cases/{case['id']}/approval",
        json={"approved": True, "note": "Approved for containment"},
        headers=reviewer,
    )
    assert approved.status_code == 200
    body = approved.json()
    assert body["status"] == "completed"
    assert body["approval_status"] == "approved"
    assert body["reviewer"] == "Security Approver"
    assert body["approval_note"] == "Approved for containment"
    assert body["interrupt_payload"] is None
    assert "human_approval" in body["trace"] and "execute_actions" in body["trace"]

    # The owner sees the same persisted outcome.
    owner_view = client.get(f"/api/v1/cases/{case['id']}", headers=owner_headers).json()
    assert owner_view["status"] == "completed"
    assert owner_view["reviewer"] == "Security Approver"


def test_rejected_case_skips_execution(client: TestClient) -> None:
    _, owner_headers = register_employee(client)
    case = create_case(client, owner_headers, SECURITY_REQUEST)
    rejected = client.post(
        f"/api/v1/cases/{case['id']}/approval",
        json={"approved": False, "note": "Need more information"},
        headers=approver_headers(client),
    )
    assert rejected.status_code == 200
    body = rejected.json()
    assert body["status"] == "rejected"
    assert body["approval_status"] == "rejected"
    assert body["approval_note"] == "Need more information"
    assert "execute_actions" not in body["trace"]
    assert body["execution_result"] == ""


def test_approval_only_for_pending_cases(client: TestClient) -> None:
    _, owner_headers = register_employee(client)
    reviewer = approver_headers(client)
    completed = create_case(client, owner_headers, IT_REQUEST)
    conflict = client.post(
        f"/api/v1/cases/{completed['id']}/approval", json={"approved": True}, headers=reviewer
    )
    assert conflict.status_code == 409

    pending = create_case(client, owner_headers, SECURITY_REQUEST)
    first = client.post(f"/api/v1/cases/{pending['id']}/approval", json={"approved": True}, headers=reviewer)
    assert first.status_code == 200
    second = client.post(f"/api/v1/cases/{pending['id']}/approval", json={"approved": False}, headers=reviewer)
    assert second.status_code == 409
    assert client.get(f"/api/v1/cases/{pending['id']}", headers=owner_headers).json()["approval_status"] == "approved"

    missing = client.post(f"/api/v1/cases/{uuid4()}/approval", json={"approved": True}, headers=reviewer)
    assert missing.status_code == 404


def test_stats_are_scoped_to_the_user(client: TestClient) -> None:
    _, headers = register_employee(client)
    create_case(client, headers, IT_REQUEST)
    create_case(client, headers, SECURITY_REQUEST)
    stats = client.get("/api/v1/stats", headers=headers).json()
    assert stats == {
        "total": 2,
        "completed": 1,
        "pending_approval": 1,
        "critical": 1,
        "automation_rate": 100,
    }


def test_workflow_failure_is_recorded_as_failed_case(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    _, headers = register_employee(client)

    def boom(*_args, **_kwargs):
        raise RuntimeError("LLM provider unavailable")

    monkeypatch.setattr(client.app.state.service.workflow, "start", boom)
    response = client.post("/api/v1/cases", json={"request": IT_REQUEST}, headers=headers)
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "failed"
    assert "LLM provider unavailable" not in body["final_response"]
    listed = client.get("/api/v1/cases", headers=headers).json()
    assert listed[0]["status"] == "failed"


def test_failed_resume_keeps_the_decision_and_marks_failed(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, owner_headers = register_employee(client)
    case = create_case(client, owner_headers, SECURITY_REQUEST)

    def boom(*_args, **_kwargs):
        raise RuntimeError("checkpoint store down")

    monkeypatch.setattr(client.app.state.service.workflow, "resume", boom)
    response = client.post(
        f"/api/v1/cases/{case['id']}/approval",
        json={"approved": True, "note": "ok"},
        headers=approver_headers(client),
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "failed"
    assert body["approval_status"] == "approved"
    assert body["reviewer"] == "Security Approver"
