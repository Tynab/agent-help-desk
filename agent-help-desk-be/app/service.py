from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any, Literal
from uuid import uuid4

from sqlalchemy.orm import Session

from app.checkpoint import CheckpointerHandle, create_checkpointer
from app.config import Settings
from app.database_access import DatabaseAccess
from app.graph import RunState, ServiceDeskState, ServiceDeskWorkflow
from app.models import APPROVER_ROLES, CaseRecord, User
from app.schemas import ApprovalRequest, CaseCreate, CaseResponse, CaseStatus, DashboardStats

logger = logging.getLogger(__name__)

WORKFLOW_FAILED_MESSAGE = (
    "Workflow AI gặp lỗi khi xử lý yêu cầu này nên đã dừng lại. "
    "Không có hành động nào được thực thi. Bạn có thể bấm Thử lại hoặc liên hệ Service Desk."
)
WORKFLOW_FAILED_AFTER_EXECUTION_MESSAGE = (
    "Các hành động trong kế hoạch đã được thực thi, nhưng workflow AI gặp lỗi ở bước tổng hợp kết quả. "
    "Bạn có thể bấm Thử lại để hoàn tất phản hồi hoặc liên hệ Service Desk."
)
TERMINAL_STATUSES = {CaseStatus.COMPLETED, CaseStatus.REJECTED}
APPROVAL_KEYS = ("approval_status", "reviewer", "approval_note")

RunMode = Literal["start", "resume", "continue"]
Schedule = Callable[..., Any]


class CaseNotFoundError(KeyError):
    pass


class InvalidCaseStateError(ValueError):
    pass


class SelfApprovalError(PermissionError):
    pass


def _utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value


class ServiceDeskService:
    """Case lifecycle.

    Requests only record intent and return at once; the LangGraph workflow (which may call an
    LLM for tens of seconds) runs afterwards in a background task with its own database session.
    Status changes that must happen once (approve, retry) are claimed with a conditional UPDATE.
    """

    def __init__(
        self,
        settings: Settings,
        session_factory: Callable[[], Session],
        workflow: ServiceDeskWorkflow | None = None,
    ):
        self.settings = settings
        self.session_factory = session_factory
        self.checkpointer: CheckpointerHandle | None = None
        if workflow is None:
            self.checkpointer = create_checkpointer(settings)
            workflow = ServiceDeskWorkflow(settings, self.checkpointer.saver)
        self.workflow = workflow

    def close(self) -> None:
        if self.checkpointer:
            self.checkpointer.close()

    # -- requests ----------------------------------------------------------------------
    def create_case(self, payload: CaseCreate, owner: User, data: DatabaseAccess, schedule: Schedule) -> CaseResponse:
        case_id = str(uuid4())
        now = datetime.now(UTC)
        state = self._initial_state(owner.employee_id, owner.full_name, owner.department, payload.model_dump())
        response = self._build_response(case_id, now, now, state)
        record = CaseRecord(id=case_id, owner_id=owner.id, created_at=now, updated_at=now, payload={})
        self._apply(record, response)
        data.create_case(record)
        schedule(self.run_case, case_id, "start", state)
        return response

    def approve_case(
        self,
        case_id: str,
        payload: ApprovalRequest,
        reviewer: User,
        data: DatabaseAccess,
        schedule: Schedule,
    ) -> CaseResponse:
        record = self._get_record(case_id, reviewer, data)
        if record.owner_id == reviewer.id:
            raise SelfApprovalError("Approvers cannot decide on their own requests")
        if record.status != CaseStatus.PENDING_APPROVAL:
            raise InvalidCaseStateError("Case is not waiting for approval")
        now = datetime.now(UTC)
        data.release()
        if not data.claim_case(case_id, [CaseStatus.PENDING_APPROVAL], CaseStatus.PROCESSING, now):
            raise InvalidCaseStateError("Case was already decided by another approver")

        record = self._require(data.get_case(case_id), case_id)
        current = self._response_from_record(record)
        decided = current.model_copy(
            update={
                "status": CaseStatus.PROCESSING,
                "approval_status": "approved" if payload.approved else "rejected",
                "reviewer": reviewer.full_name,
                "approval_note": payload.note,
                "interrupt_payload": None,
                "updated_at": now,
            }
        )
        self._apply(record, decided, reviewer_id=reviewer.id)
        data.update_case(record)
        decision = {"approved": payload.approved, "note": payload.note, "reviewer": reviewer.full_name}
        schedule(self.run_case, case_id, "resume", decision)
        return decided

    def retry_case(self, case_id: str, current_user: User, data: DatabaseAccess, schedule: Schedule) -> CaseResponse:
        record = self._get_record(case_id, current_user, data)
        if record.status != CaseStatus.FAILED:
            raise InvalidCaseStateError("Only failed cases can be retried")
        now = datetime.now(UTC)
        data.release()
        if not data.claim_case(case_id, [CaseStatus.FAILED], CaseStatus.PROCESSING, now):
            raise InvalidCaseStateError("Case is already being retried")
        record = self._require(data.get_case(case_id), case_id)
        current = self._response_from_record(record)
        retrying = current.model_copy(update={"status": CaseStatus.PROCESSING, "final_response": "", "updated_at": now})
        self._apply(record, retrying, reviewer_id=record.reviewer_id)
        data.update_case(record)
        initial = self._initial_state(current.employee_id, current.employee_name, current.department, {
            "request": current.request,
            "asset_id": current.asset_id,
        })
        schedule(self.run_case, case_id, "continue", initial)
        return retrying

    def get_case(self, case_id: str, current_user: User, data: DatabaseAccess) -> CaseResponse:
        return self._response_from_record(self._get_record(case_id, current_user, data))

    def list_cases(
        self,
        current_user: User,
        data: DatabaseAccess,
        *,
        status: CaseStatus | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> tuple[list[CaseResponse], int]:
        records, total = data.list_cases_for(
            current_user, status=status.value if status else None, limit=limit, offset=offset
        )
        return [self._response_from_record(record) for record in records], total

    def stats(self, current_user: User, data: DatabaseAccess) -> DashboardStats:
        counts = data.count_cases_for(current_user)
        resolved = counts.completed + counts.rejected
        return DashboardStats(
            total=counts.total,
            completed=counts.completed,
            pending_approval=counts.pending_approval,
            critical=counts.critical,
            automation_rate=round(counts.automated / resolved * 100) if resolved else 0,
        )

    # -- background work -----------------------------------------------------------------
    def run_case(self, case_id: str, mode: RunMode, payload: dict) -> None:
        """Run (or resume) the workflow for one case and store the outcome. Never raises."""
        try:
            if mode == "start":
                result = self.workflow.start(payload, case_id)
            elif mode == "resume":
                result = self.workflow.resume(case_id, payload)
            else:
                result = self.workflow.continue_run(case_id, payload)
        except Exception:
            logger.exception("Workflow %s failed for case %s", mode, case_id)
            result = None
        try:
            with self.session_factory() as session:
                self._store_outcome(DatabaseAccess(session), case_id, result)
        except Exception:
            # The case stays "processing"; recover_stale_cases() picks it up later.
            logger.exception("Could not store the workflow outcome for case %s", case_id)

    def recover_stale_cases(self) -> int:
        """Settle cases left "processing" by a crash or restart, using the checkpoint store."""
        cutoff = datetime.now(UTC) - timedelta(seconds=self.settings.workflow_stale_after_seconds)
        recovered = 0
        with self.session_factory() as session:
            data = DatabaseAccess(session)
            for record in data.list_cases_with_status(CaseStatus.PROCESSING):
                if _utc(record.updated_at) > cutoff:
                    continue
                state = self._inspect(record.id)
                result = state.as_result() if state.finished or state.interrupts else None
                self._store_outcome(data, record.id, result)
                recovered += 1
        if recovered:
            logger.warning("Recovered %d case(s) left in processing", recovered)
        return recovered

    def _store_outcome(self, data: DatabaseAccess, case_id: str, result: dict | None) -> None:
        record = data.get_case(case_id)
        if record is None:
            return
        current = self._response_from_record(record)
        if result is None:
            result = self._failure_state(case_id, current)
        else:
            result = {**current.model_dump(mode="json"), **result}
        response = self._build_response(case_id, record.created_at, datetime.now(UTC), result)
        reviewer_id = record.reviewer_id if response.approval_status in ("approved", "rejected") else None
        self._apply(record, response, reviewer_id=reviewer_id)
        data.update_case(record)
        if response.status in TERMINAL_STATUSES:
            self._forget_thread(case_id)

    def _failure_state(self, case_id: str, current: CaseResponse) -> dict:
        state = self._inspect(case_id)
        merged = {**current.model_dump(mode="json"), **state.values}
        if current.approval_status in ("approved", "rejected"):
            # Keep the human decision that was recorded when the approval was claimed.
            merged.update({key: getattr(current, key) for key in APPROVAL_KEYS})
        merged.pop("__interrupt__", None)
        merged["status"] = CaseStatus.FAILED.value
        merged["final_response"] = (
            WORKFLOW_FAILED_AFTER_EXECUTION_MESSAGE if state.executed_actions else WORKFLOW_FAILED_MESSAGE
        )
        return merged

    def _inspect(self, case_id: str) -> RunState:
        try:
            return self.workflow.inspect(case_id)
        except Exception:
            logger.exception("Could not read the checkpoint for case %s", case_id)
            return RunState()

    def _forget_thread(self, case_id: str) -> None:
        try:
            self.workflow.delete_thread(case_id)
        except Exception:
            logger.warning("Could not delete the checkpoint thread for case %s", case_id, exc_info=True)

    # -- helpers -------------------------------------------------------------------------
    @staticmethod
    def _initial_state(employee_id: str, name: str, department: str, request: dict) -> ServiceDeskState:
        return {
            "employee_id": employee_id,
            "employee_name": name,
            "department": department,
            **request,
            "status": CaseStatus.PROCESSING.value,
            "approval_status": "not_required",
            "trace": ["intake"],
        }

    @staticmethod
    def _require(record: CaseRecord | None, case_id: str) -> CaseRecord:
        if record is None:
            raise CaseNotFoundError(case_id)
        return record

    def _get_record(self, case_id: str, current_user: User, data: DatabaseAccess) -> CaseRecord:
        record = data.get_case(case_id)
        can_access_all = current_user.role in APPROVER_ROLES
        if not record or (record.owner_id != current_user.id and not can_access_all):
            raise CaseNotFoundError(case_id)
        return record

    def _build_response(self, case_id: str, created_at: datetime, updated_at: datetime, state: dict) -> CaseResponse:
        interrupts = state.get("__interrupt__") or ()
        interrupt_payload = None
        if interrupts:
            first = interrupts[0]
            interrupt_payload = first.value if hasattr(first, "value") else first
            status = CaseStatus.PENDING_APPROVAL
        else:
            status = CaseStatus(state.get("status") or CaseStatus.COMPLETED.value)
        allowed = set(CaseResponse.model_fields) - {"id", "created_at", "updated_at", "interrupt_payload", "status"}
        values = {key: value for key, value in state.items() if key in allowed}
        if status == CaseStatus.PENDING_APPROVAL:
            # A fresh approval gate: no decision has been made on it yet.
            values.update({"approval_status": "pending", "reviewer": "", "approval_note": ""})
        return CaseResponse.model_validate(
            {
                **values,
                "id": case_id,
                "created_at": created_at,
                "updated_at": updated_at,
                "status": status,
                "interrupt_payload": interrupt_payload,
            }
        )

    @staticmethod
    def _apply(record: CaseRecord, response: CaseResponse, reviewer_id: str | None = None) -> None:
        record.payload = response.model_dump(mode="json", exclude={"id", "created_at", "updated_at"})
        record.status = response.status.value
        record.category = response.category.value if response.category else None
        record.urgency = response.urgency.value if response.urgency else None
        record.approval_required = response.approval_required
        record.reviewer_id = reviewer_id
        record.updated_at = response.updated_at

    @staticmethod
    def _response_from_record(record: CaseRecord) -> CaseResponse:
        return CaseResponse.model_validate(
            {
                **record.payload,
                "id": record.id,
                "status": record.status,
                "created_at": record.created_at,
                "updated_at": record.updated_at,
            }
        )
