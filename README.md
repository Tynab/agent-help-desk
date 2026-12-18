# agent-help-desk

**NexaDesk** là một Service Desk nội bộ có AI: nhân viên gửi yêu cầu (IT, HR, tài chính, bảo mật...), một workflow **LangGraph** phân loại, tra chính sách, lập kế hoạch xử lý, và **dừng lại chờ người phê duyệt** trước mọi hành động rủi ro cao. Toàn bộ trạng thái workflow và lịch sử phê duyệt được lưu trong PostgreSQL.

| Thư mục | Nội dung |
| --- | --- |
| [`agent-help-desk-be`](agent-help-desk-be) | API FastAPI + LangGraph + SQLAlchemy (Python 3.12+) |
| [`agent-help-desk-fe`](agent-help-desk-fe) | Giao diện Next.js 16 + React 19 (Node 22) |
| [`docker-compose.yml`](docker-compose.yml) | Chạy cả PostgreSQL, backend và frontend bằng một lệnh |

## Workflow

```mermaid
flowchart LR
    A[classify_request] --> B[retrieve_policy] --> C[create_action_plan] --> D{assess_risk}
    D -- rủi ro thấp --> F[execute_actions]
    D -- security, critical<br/>hoặc hành động nhạy cảm --> E[[human_approval<br/>interrupt]]
    E -- phê duyệt --> F
    E -- từ chối --> G[finalize_response]
    F --> G
```

- **Demo mode** (`DEMO_MODE=true`, mặc định): phân loại bằng từ khoá, không gọi OpenAI, không tốn phí.
- **OpenAI mode** (`DEMO_MODE=false` và có `OPENAI_API_KEY`): các node phân loại, lập kế hoạch và trả lời dùng `OPENAI_MODEL`.
- **Cổng duyệt không phụ thuộc vào AI**: yêu cầu phải qua người duyệt nếu AI *hoặc* luật từ khoá xếp nó vào nhóm security/critical, hoặc nếu kế hoạch xử lý có hành động nhạy cảm (khoá thiết bị, thu hồi quyền, chuyển tiền...). Câu chữ của người gửi được bọc riêng trong prompt và AI được dặn không làm theo chỉ dẫn nằm trong đó, nên người gửi không thể "dụ" AI bỏ qua bước duyệt.
- Các hành động "thực thi" (khoá thiết bị, tạo ticket...) đều là **mô phỏng**; cần nối API doanh nghiệp thật trước khi dùng thật.

### Xử lý bất đồng bộ

Gửi yêu cầu (`POST /cases`), phê duyệt và chạy lại đều trả về ngay với trạng thái `processing`; workflow chạy ở nền, không giữ kết nối database trong lúc chờ AI. Giao diện tự làm mới (vài giây một lần khi có case đang chạy, chậm hơn khi không có, và chỉ khi tab đang mở).

- Mỗi lần gọi OpenAI có timeout (`OPENAI_TIMEOUT_SECONDS`) và số lần thử lại giới hạn.
- Nếu workflow lỗi, case chuyển sang `failed` với thông báo đúng sự thật: nói rõ hành động **đã** hay **chưa** được thực thi. Nút **Chạy lại** (`POST /cases/{id}/retry`) tiếp tục từ đúng bước bị lỗi, không thực thi lại hành động đã chạy.
- Hai người duyệt bấm cùng lúc: chỉ một quyết định được ghi, người còn lại nhận `409`. Người duyệt không thể tự duyệt yêu cầu của chính mình, và phải ghi lý do khi từ chối.
- Nếu backend bị tắt giữa chừng, lần khởi động sau sẽ đối chiếu các case còn `processing` với checkpoint LangGraph và đưa chúng về đúng trạng thái.

## Chạy nhanh bằng Docker

```bash
docker compose up --build
```

- Giao diện: http://localhost:3000
- API docs (Swagger): http://localhost:8000/docs
- Tài khoản duyệt mẫu: `approver@nexadesk.local` / `ChangeMe123!`

Muốn đổi cấu hình (khoá OpenAI, mật khẩu...), tạo file `.env` ở thư mục gốc với các biến dùng trong `docker-compose.yml`. Cổng PostgreSQL chỉ mở trên `127.0.0.1` của máy bạn.

## Chạy từng phần trên máy

**1. PostgreSQL** (hoặc bỏ qua bước này và để trống `DATABASE_URL` để dùng SQLite):

```bash
docker compose up -d db
```

**2. Backend**

```bash
cd agent-help-desk-be
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt -c constraints.txt
cp .env.example .env
uvicorn app.main:app --reload
```

**3. Frontend**

```bash
cd agent-help-desk-fe
npm ci
cp .env.example .env.local
npm run dev
```

## Cấu hình backend

| Biến | Mặc định | Ý nghĩa |
| --- | --- | --- |
| `ENVIRONMENT` | `development` | Ngoài `development`/`test`, API **từ chối khởi động** nếu `JWT_SECRET` yếu hoặc còn mật khẩu duyệt mẫu |
| `DATABASE_URL` | `sqlite:///./servicedesk.db` | Chuỗi kết nối SQLAlchemy, ví dụ `postgresql+psycopg://...` |
| `LANGGRAPH_DATABASE_URL` | trống | CSDL riêng cho checkpoint LangGraph; trống thì dùng `DATABASE_URL` |
| `JWT_SECRET` | giá trị demo | Khoá ký token, tối thiểu 32 ký tự ngẫu nhiên |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `480` | Thời hạn token (8 giờ) |
| `DEMO_MODE`, `OPENAI_API_KEY`, `OPENAI_MODEL` | `true`, trống, `gpt-4.1-mini` | Chọn demo hay OpenAI |
| `OPENAI_TIMEOUT_SECONDS`, `OPENAI_MAX_RETRIES` | `30`, `2` | Giới hạn thời gian và số lần thử lại mỗi lần gọi OpenAI |
| `FRONTEND_ORIGIN` | `http://localhost:3000,...` | Danh sách origin được phép (CORS), cách nhau bởi dấu phẩy |
| `SEED_APPROVER_*` | tài khoản mẫu | Người duyệt được tạo khi khởi động. Tài khoản được nhận ra theo `SEED_APPROVER_EMPLOYEE_ID`, nên đổi email hoặc mật khẩu (ngoài môi trường dev) sẽ được cập nhật ở lần khởi động sau |
| `ALLOW_SELF_REGISTRATION` | `true` | Đặt `false` để tắt tự đăng ký (khi đó giao diện ẩn tab Đăng ký) |
| `REGISTRATION_EMAIL_DOMAINS` | trống | Chỉ cho đăng ký bằng các tên miền này, ví dụ `company.com,company.vn` |
| `LOGIN_MAX_FAILURES`, `LOGIN_MAX_FAILURES_PER_IP`, `LOGIN_WINDOW_SECONDS` | `5`, `50`, `900` | Đăng nhập sai quá số lần này trong khoảng thời gian trên thì bị chặn tạm (`429`) |
| `WORKFLOW_STALE_AFTER_SECONDS` | `600` | Case `processing` lâu hơn mức này khi khởi động lại sẽ được đối chiếu với checkpoint |

Tạo `JWT_SECRET`: `python -c "import secrets; print(secrets.token_urlsafe(48))"`

Cấu hình frontend (`agent-help-desk-fe/.env.example`): `NEXT_PUBLIC_API_URL`, `NEXT_PUBLIC_DOCS_URL` (tuỳ chọn), `NEXT_PUBLIC_SHOW_DEMO_ACCOUNT` (chỉ đặt `true` cho bản demo; mặc định ẩn). Các biến `NEXT_PUBLIC_*` được nhúng vào bundle lúc build, và origin của API được đưa vào Content-Security-Policy.

### Database và migration

Bảng được tạo và nâng cấp bằng **Alembic** mỗi khi backend khởi động (`agent-help-desk-be/migrations`). Database tạo bởi phiên bản cũ (dùng `create_all`) được nhận ra và nâng cấp tự động. Thêm migration mới:

```bash
cd agent-help-desk-be
alembic revision --autogenerate -m "mo ta thay doi"
```

`constraints.txt` khoá phiên bản mọi thư viện Python (kể cả thư viện gián tiếp) để CI và Docker cài giống hệt nhau; Dependabot đề xuất cập nhật hằng tuần.

## API chính

Tất cả endpoint (trừ `/health`, đăng ký, đăng nhập) cần header `Authorization: Bearer <token>`.

| Method | Đường dẫn | Mô tả |
| --- | --- | --- |
| `GET` | `/health`, `/api/v1/health` | Trạng thái, chế độ (demo/openai) và kết nối database; trả `503` nếu database lỗi |
| `GET` | `/api/v1/auth/config` | Có cho tự đăng ký hay không |
| `POST` | `/api/v1/auth/register` | Tạo tài khoản nhân viên |
| `POST` | `/api/v1/auth/login` | Đăng nhập, trả về access token |
| `GET` | `/api/v1/auth/me` | Hồ sơ người dùng hiện tại |
| `POST` | `/api/v1/cases` | Gửi yêu cầu vào workflow (`201`, trạng thái `processing`) |
| `GET` | `/api/v1/cases` | Danh sách yêu cầu (nhân viên thấy của mình, người duyệt thấy tất cả). Hỗ trợ `status`, `limit` (tối đa 200), `offset`; tổng số nằm ở header `X-Total-Count` |
| `GET` | `/api/v1/cases/{id}` | Chi tiết một yêu cầu |
| `POST` | `/api/v1/cases/{id}/approval` | Người duyệt phê duyệt hoặc từ chối (`{"approved": false, "note": "lý do"}`); `202`, `403` nếu tự duyệt, `409` nếu đã có người quyết định |
| `POST` | `/api/v1/cases/{id}/retry` | Chạy lại một case `failed` từ bước bị lỗi (`202`) |
| `GET` | `/api/v1/stats` | Số liệu tổng quan |

## Kiểm thử và CI

```bash
# Backend
cd agent-help-desk-be && ruff check . && pytest
# Chạy cùng bộ test trên PostgreSQL
TEST_DATABASE_URL=postgresql+psycopg://nexadesk:nexadesk_dev_password@localhost:5432/nexadesk pytest

# Frontend
cd agent-help-desk-fe && npm run lint && npm run typecheck && npm test && npm run build
```

GitHub Actions ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)) chạy cho mỗi pull request và mỗi lần push lên `main`: ruff + pytest trên Python 3.12 và 3.13 với SQLite, pytest trên PostgreSQL 16, lint + kiểm tra kiểu + test (Vitest) + build frontend, và build hai Docker image.

Mỗi request backend có header `X-Request-ID` (nhận từ client hoặc tự tạo) và được ghi vào log cùng thời gian xử lý, để lần theo một lỗi từ giao diện tới log.

## Lưu ý khi triển khai thật

- Đặt `ENVIRONMENT=production`, `JWT_SECRET` ngẫu nhiên, mật khẩu người duyệt riêng, `POSTGRES_PASSWORD` riêng; giữ `NEXT_PUBLIC_SHOW_DEMO_ACCOUNT` ở mặc định (ẩn).
- Tắt `ALLOW_SELF_REGISTRATION` hoặc giới hạn `REGISTRATION_EMAIL_DOMAINS`. Mã nhân viên khi tự đăng ký là do người dùng tự khai; muốn chắc chắn nên nối với SSO/danh bạ công ty.
- Giới hạn đăng nhập sai được đếm trong bộ nhớ của từng tiến trình; chạy nhiều bản backend sau load balancer thì nên chuyển sang Redis hoặc giới hạn ở gateway.
- Token được lưu trong `localStorage` của trình duyệt cho đơn giản (đã có CSP và thời hạn 8 giờ để giảm rủi ro); môi trường nhạy cảm nên chuyển sang cookie `HttpOnly`.
