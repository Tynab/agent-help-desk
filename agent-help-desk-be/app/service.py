from __future__ import annotations

import logging
from datetime import UTC, datetime
from uuid import uuid4

from app.checkpoint import CheckpointerHandle, create_checkpointer
from app.config import Settings
from app.database_access import DatabaseAccess
from app.graph import ServiceDeskState, ServiceDeskWorkflow
from app.models import APPROVER_ROLES, CaseRecord, User
from app.schemas import ApprovalRequest, CaseCreate, CaseResponse, CaseStatus, DashboardStats

logger = logging.getLogger(__name__)
WORKFLOW_FAILED_MESSAGE = (
    "Workflow AI gặp lỗi khi xử lý yêu cầu này nên đã dừng lại. "
    "Không có hành động nào được thực thi. Vui lòng thử lại hoặc liên hệ Service Desk."
)


class CaseNotFoundError(KeyError):
    pass


class InvalidCaseStateError(ValueError):
    pass


class ServiceDeskService:
    def __init__(self, settings: Settings):
        self.checkpointer: CheckpointerHandle = create_checkpointer(settings)
        self.workflow = ServiceDeskWorkflow(settings, self.checkpointer.saver)

    def close(self) -> None:
        self.checkpointer.close()

    def create_case(self, payload: CaseCreate, owner: User, data: DatabaseAccess) -> CaseResponse:
        case_id = str(uuid4())
        now = datetime.now(UTC)
        state: ServiceDeskState = {
            "employee_id": owner.employee_id,
            "employee_name": owner.full_name,
            "department": owner.department,
            **payload.model_dump(),
            "status": "processing",
            "approval_status": "not_required",
            "trace": ["intake"],
        }
        try:
            result = self.workflow.start(state, case_id)
        except Exception:
            # The request is still recorded so the employee and approvers can see it failed.
            logger.exception("Workflow failed while creating case %s", case_id)
            result = {**state, "status": CaseStatus.FAILED.value, "final_response": WORKFLOW_FAILED_MESSAGE}
        response = self._build_response(case_id, now, now, result)
        data.create_case(
            CaseRecord(
                id=case_id,
                owner_id=owner.id,
                payload=self._payload_from_response(response),
                created_at=now,
                updated_at=now,
            )
        )
        return response

    def approve_case(
        self,
        case_id: str,
        payload: ApprovalRequest,
        reviewer: User,
        data: DatabaseAccess,
    ) -> CaseResponse:
        # Lock the row so two approvers cannot resume the same workflow at once.
        record = self._get_record(case_id, reviewer, data, for_update=True)
        current = self._response_from_record(record)
        if current.status != CaseStatus.PENDING_APPROVAL:
            data.rollback()
            raise InvalidCaseStateError("Case is not waiting for approval")
        decision = {**payload.model_dump(), "reviewer": reviewer.full_name}
        try:
            result = self.workflow.resume(case_id, decision)
        except Exception:
            logger.exception("Workflow failed while resuming case %s", case_id)
            result = {
                **current.model_dump(mode="json", exclude={"id", "created_at", "updated_at", "interrupt_payload"}),
                "approval_status": "approved" if payload.approved else "rejected",
                "reviewer": reviewer.full_name,
                "approval_note": payload.note,
                "status": CaseStatus.FAILED.value,
                "final_response": WORKFLOW_FAILED_MESSAGE,
            }
        updated_at = datetime.now(UTC)
        response = self._build_response(case_id, record.created_at, updated_at, result)
        record.payload = self._payload_from_response(response)
        record.updated_at = updated_at
        data.update_case(record)
        return response

    def get_case(self, case_id: str, current_user: User, data: DatabaseAccess) -> CaseResponse:
        return self._response_from_record(self._get_record(case_id, current_user, data))

    def list_cases(self, current_user: User, data: DatabaseAccess) -> list[CaseResponse]:
        return [self._response_from_record(record) for record in data.list_cases_for(current_user)]

    def stats(self, current_user: User, data: DatabaseAccess) -> DashboardStats:
        cases = self.list_cases(current_user, data)
        completed = sum(case.status == CaseStatus.COMPLETED for case in cases)
        pending = sum(case.status == CaseStatus.PENDING_APPROVAL for case in cases)
        critical = sum(case.urgency == "critical" for case in cases)
        resolved = completed + sum(case.status == CaseStatus.REJECTED for case in cases)
        automated = sum(
            case.status == CaseStatus.COMPLETED and not case.approval_required for case in cases
        )
        return DashboardStats(
            total=len(cases),
            completed=completed,
            pending_approval=pending,
            critical=critical,
            automation_rate=round(automated / resolved * 100) if resolved else 0,
        )

    def _get_record(
        self,
        case_id: str,
        current_user: User,
        data: DatabaseAccess,
        *,
        for_update: bool = False,
    ) -> CaseRecord:
        record = data.get_case(case_id, for_update=for_update)
        can_access_all = current_user.role in APPROVER_ROLES
        if not record or (record.owner_id != current_user.id and not can_access_all):
            raise CaseNotFoundError(case_id)
        return record

    def _build_response(
        self,
        case_id: str,
        created_at: datetime,
        updated_at: datetime,
        state: dict,
    ) -> CaseResponse:
        interrupts = state.get("__interrupt__", ())
        interrupt_payload = None
        if interrupts:
            first = interrupts[0]
            interrupt_payload = first.value if hasattr(first, "value") else first
            status = CaseStatus.PENDING_APPROVAL
        else:
            status = CaseStatus(state.get("status", "completed"))
        allowed = set(CaseResponse.model_fields) - {"id", "created_at", "updated_at", "interrupt_payload"}
        values = {key: value for key, value in state.items() if key in allowed}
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
    def _payload_from_response(response: CaseResponse) -> dict:
        return response.model_dump(mode="json", exclude={"id", "created_at", "updated_at"})

    @staticmethod
    def _response_from_record(record: CaseRecord) -> CaseResponse:
        return CaseResponse.model_validate(
            {
                **record.payload,
                "id": record.id,
                "created_at": record.created_at,
                "updated_at": record.updated_at,
            }
        )
