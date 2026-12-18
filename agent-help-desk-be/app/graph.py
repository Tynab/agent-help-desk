from __future__ import annotations

import unicodedata
from typing import Any, Literal, TypedDict

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from pydantic import BaseModel, Field

from app.config import Settings

CategoryName = Literal["it", "hr", "finance", "security", "general"]
UrgencyName = Literal["low", "medium", "high", "critical"]


class ServiceDeskState(TypedDict, total=False):
    employee_id: str
    employee_name: str
    department: str
    request: str
    asset_id: str | None
    category: CategoryName
    urgency: UrgencyName
    confidence: float
    policy_context: str
    action_plan: list[str]
    approval_required: bool
    approval_reason: str
    approval_status: str
    reviewer: str
    approval_note: str
    execution_result: str
    final_response: str
    status: str
    trace: list[str]


class Classification(BaseModel):
    category: CategoryName
    urgency: UrgencyName
    confidence: float = Field(ge=0, le=1)


class ActionPlan(BaseModel):
    steps: list[str] = Field(min_length=2, max_length=6)


POLICIES = {
    "it": "IT-OPS-04: Xác minh danh tính, kiểm tra trạng thái dịch vụ, thu thập log và tạo ticket nếu chưa khắc phục.",
    "hr": "HR-SVC-02: Chỉ cung cấp thông tin nhân sự theo vai trò; thay đổi hồ sơ cần xác nhận của HR Operations.",
    "finance": "FIN-EXP-07: Yêu cầu liên quan chi phí cần chứng từ; điều chỉnh hoặc hoàn tiền phải có người có thẩm quyền duyệt.",
    "security": "SEC-IR-01: Sự cố thiết bị hoặc dữ liệu phải được cô lập ngay, thu hồi phiên đăng nhập và báo Security Operations.",
    "general": "CORP-SVC-01: Cung cấp hướng dẫn chính xác; chuyển chuyên viên khi yêu cầu nằm ngoài knowledge base.",
}


def _append_trace(state: ServiceDeskState, step: str) -> list[str]:
    return [*state.get("trace", []), step]


def _normalise(text: str) -> str:
    """Lower-case NFC text with both Vietnamese tone placements ("hoá"/"hóa") unified."""
    text = unicodedata.normalize("NFC", text).lower()
    for old, new in (("oá", "óa"), ("oà", "òa"), ("oả", "ỏa"), ("oã", "õa"), ("oạ", "ọa"),
                     ("uý", "úy"), ("uỳ", "ùy"), ("uỷ", "ủy"), ("uỹ", "ũy"), ("uỵ", "ụy")):
        text = text.replace(old, new)
    return text


def _message_text(content: Any) -> str:
    """LLM content can be a string or a list of content blocks; return plain text."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = [
            block.get("text", "") if isinstance(block, dict) else str(block)
            for block in content
        ]
        return "".join(parts)
    return str(content)


class ServiceDeskWorkflow:
    def __init__(self, settings: Settings, checkpointer: BaseCheckpointSaver):
        self.settings = settings
        self.llm = (
            ChatOpenAI(
                api_key=settings.openai_api_key,
                model=settings.openai_model,
                temperature=0,
            )
            if settings.use_openai
            else None
        )
        self.checkpointer = checkpointer
        self.graph = self._build_graph()

    def _heuristic_classification(self, request: str) -> Classification:
        text = _normalise(request)
        category: CategoryName = "general"
        groups: list[tuple[CategoryName, tuple[str, ...]]] = [
            ("security", ("mất laptop", "rò rỉ", "lộ dữ liệu", "phishing", "đánh cắp", "lost laptop", "breach")),
            ("finance", ("hóa đơn", "hoàn tiền", "thanh toán", "chi phí", "invoice", "reimburse", "payment")),
            ("hr", ("nghỉ phép", "lương", "bảo hiểm", "hợp đồng", "leave", "payroll", "benefit")),
            ("it", ("vpn", "mật khẩu", "đăng nhập", "laptop", "wifi", "401", "password", "login")),
        ]
        for candidate, keywords in groups:
            if any(_normalise(keyword) in text for keyword in keywords):
                category = candidate
                break

        if any(_normalise(word) in text for word in ("khẩn cấp", "ngay lập tức", "mất laptop", "lộ dữ liệu", "critical", "urgent")):
            urgency: UrgencyName = "critical"
        elif any(_normalise(word) in text for word in ("không làm việc", "bị khóa", "hai lần", "cannot work", "locked")):
            urgency = "high"
        else:
            urgency = "medium"
        return Classification(category=category, urgency=urgency, confidence=0.88)

    def classify_request(self, state: ServiceDeskState) -> dict:
        if self.llm:
            classifier = self.llm.with_structured_output(Classification)
            result = classifier.invoke(
                [
                    SystemMessage(content=(
                        "Classify an internal enterprise service request. Categories: it, hr, finance, security, general. "
                        "Urgency: low, medium, high, critical. A lost device, exposed credential, or data leak is critical."
                    )),
                    HumanMessage(content=state["request"]),
                ]
            )
        else:
            result = self._heuristic_classification(state["request"])
        return {
            "category": result.category,
            "urgency": result.urgency,
            "confidence": result.confidence,
            "status": "processing",
            "trace": _append_trace(state, "classify_request"),
        }

    def retrieve_policy(self, state: ServiceDeskState) -> dict:
        return {
            "policy_context": POLICIES[state["category"]],
            "trace": _append_trace(state, "retrieve_policy"),
        }

    def create_action_plan(self, state: ServiceDeskState) -> dict:
        if self.llm:
            planner = self.llm.with_structured_output(ActionPlan)
            result = planner.invoke(
                [
                    SystemMessage(content=(
                        "Create a safe, concise internal service-desk action plan in Vietnamese. "
                        "Use only the supplied policy. Never claim an action has already happened."
                    )),
                    HumanMessage(content=(
                        f"Request: {state['request']}\nCategory: {state['category']}\n"
                        f"Urgency: {state['urgency']}\nPolicy: {state['policy_context']}"
                    )),
                ]
            )
            steps = result.steps
        else:
            steps = self._demo_plan(state)
        return {"action_plan": steps, "trace": _append_trace(state, "create_action_plan")}

    def _demo_plan(self, state: ServiceDeskState) -> list[str]:
        plans = {
            "security": [
                "Xác minh nhân viên và thiết bị liên quan",
                "Thu hồi phiên đăng nhập và token đang hoạt động",
                "Khóa hoặc cô lập thiết bị qua hệ thống MDM",
                "Tạo security incident và thông báo SOC",
            ],
            "finance": [
                "Đối chiếu mã nhân viên và kỳ thanh toán",
                "Kiểm tra chứng từ hoặc giao dịch liên quan",
                "Chuyển Finance Operations xác nhận điều chỉnh",
            ],
            "hr": [
                "Xác minh phạm vi thông tin nhân sự được yêu cầu",
                "Tra cứu chính sách HR áp dụng",
                "Chuyển HR Operations nếu cần thay đổi hồ sơ",
            ],
            "it": [
                "Kiểm tra trạng thái tài khoản và dịch vụ",
                "Thu thập thông tin lỗi và hướng dẫn bước khắc phục an toàn",
                "Tạo ticket IT nếu lỗi chưa được giải quyết",
            ],
            "general": [
                "Tra cứu knowledge base nội bộ",
                "Cung cấp hướng dẫn hoặc chuyển đúng nhóm phụ trách",
            ],
        }
        return plans[state["category"]]

    def assess_risk(self, state: ServiceDeskState) -> dict:
        needs_approval = state["category"] == "security" or state["urgency"] == "critical"
        reason = (
            "Hành động có thể khóa tài khoản, thiết bị hoặc ảnh hưởng dữ liệu doanh nghiệp."
            if needs_approval
            else "Workflow nằm trong phạm vi tự động hóa an toàn."
        )
        return {
            "approval_required": needs_approval,
            "approval_reason": reason,
            "approval_status": "pending" if needs_approval else "not_required",
            "trace": _append_trace(state, "assess_risk"),
        }

    def route_after_risk(self, state: ServiceDeskState) -> Literal["approval", "execute"]:
        return "approval" if state["approval_required"] else "execute"

    def request_approval(self, state: ServiceDeskState) -> dict:
        decision = interrupt(
            {
                "type": "human_approval",
                "title": "Phê duyệt hành động rủi ro cao",
                "reason": state["approval_reason"],
                "actions": state["action_plan"],
            }
        )
        approved = bool(decision.get("approved"))
        return {
            "approval_status": "approved" if approved else "rejected",
            "reviewer": decision.get("reviewer", "Unknown reviewer"),
            "approval_note": decision.get("note", ""),
            "status": "processing" if approved else "rejected",
            "trace": _append_trace(state, "human_approval"),
        }

    def route_after_approval(self, state: ServiceDeskState) -> Literal["execute", "finalize"]:
        return "execute" if state["approval_status"] == "approved" else "finalize"

    def execute_actions(self, state: ServiceDeskState) -> dict:
        results = {
            "security": "Đã mô phỏng thu hồi phiên đăng nhập, khóa thiết bị qua MDM và tạo incident SEC-2026-0828.",
            "finance": "Đã tạo ticket FIN-2026-0828 và chuyển chứng từ sang hàng đợi Finance Operations.",
            "hr": "Đã tạo yêu cầu HR-2026-0828 trong hàng đợi HR Operations.",
            "it": "Đã chạy kiểm tra tài khoản và tạo ticket IT-2026-0828 với checklist chẩn đoán.",
            "general": "Đã tra cứu knowledge base và ghi nhận yêu cầu để theo dõi.",
        }
        return {
            "execution_result": results[state["category"]],
            "status": "processing",
            "trace": _append_trace(state, "execute_actions"),
        }

    def finalize_response(self, state: ServiceDeskState) -> dict:
        if state.get("approval_status") == "rejected":
            message = (
                "Yêu cầu đã được chuyên viên xem xét nhưng chưa được phê duyệt. "
                "Không có hành động nhạy cảm nào được thực thi. Vui lòng liên hệ Service Desk để bổ sung thông tin."
            )
            status = "rejected"
        elif self.llm:
            response = self.llm.invoke(
                [
                    SystemMessage(content=(
                        "Write a concise Vietnamese service-desk update. Be transparent that connected-system actions are simulated in this demo."
                    )),
                    HumanMessage(content=(
                        f"Request: {state['request']}\nPlan: {state['action_plan']}\n"
                        f"Result: {state.get('execution_result', '')}"
                    )),
                ]
            )
            message = _message_text(response.content)
            status = "completed"
        else:
            message = (
                f"Yêu cầu đã được phân loại vào nhóm {state['category'].upper()} với mức độ "
                f"{state['urgency'].upper()}. {state.get('execution_result', '')} "
                "Đây là môi trường demo; hãy tích hợp API doanh nghiệp trước khi thực thi trên hệ thống thật."
            )
            status = "completed"
        return {
            "final_response": message,
            "status": status,
            "trace": _append_trace(state, "finalize_response"),
        }

    def _build_graph(self):
        builder = StateGraph(ServiceDeskState)
        builder.add_node("classify_request", self.classify_request)
        builder.add_node("retrieve_policy", self.retrieve_policy)
        builder.add_node("create_action_plan", self.create_action_plan)
        builder.add_node("assess_risk", self.assess_risk)
        builder.add_node("human_approval", self.request_approval)
        builder.add_node("execute_actions", self.execute_actions)
        builder.add_node("finalize_response", self.finalize_response)

        builder.add_edge(START, "classify_request")
        builder.add_edge("classify_request", "retrieve_policy")
        builder.add_edge("retrieve_policy", "create_action_plan")
        builder.add_edge("create_action_plan", "assess_risk")
        builder.add_conditional_edges(
            "assess_risk",
            self.route_after_risk,
            {"approval": "human_approval", "execute": "execute_actions"},
        )
        builder.add_conditional_edges(
            "human_approval",
            self.route_after_approval,
            {"execute": "execute_actions", "finalize": "finalize_response"},
        )
        builder.add_edge("execute_actions", "finalize_response")
        builder.add_edge("finalize_response", END)
        return builder.compile(checkpointer=self.checkpointer)

    def start(self, data: ServiceDeskState, thread_id: str) -> ServiceDeskState:
        return self.graph.invoke(data, config={"configurable": {"thread_id": thread_id}})

    def resume(self, thread_id: str, decision: dict) -> ServiceDeskState:
        return self.graph.invoke(
            Command(resume=decision),
            config={"configurable": {"thread_id": thread_id}},
        )
