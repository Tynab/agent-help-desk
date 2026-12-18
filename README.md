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
    D -- security hoặc critical --> E[[human_approval<br/>interrupt]]
    E -- phê duyệt --> F
    E -- từ chối --> G[finalize_response]
    F --> G
```

- **Demo mode** (`DEMO_MODE=true`, mặc định): phân loại bằng từ khoá, không gọi OpenAI, không tốn phí.
- **OpenAI mode** (`DEMO_MODE=false` và có `OPENAI_API_KEY`): các node phân loại, lập kế hoạch và trả lời dùng `OPENAI_MODEL`.
- Các hành động "thực thi" (khoá thiết bị, tạo ticket...) đều là **mô phỏng**; cần nối API doanh nghiệp thật trước khi dùng thật.
- Nếu workflow lỗi (ví dụ OpenAI không phản hồi), yêu cầu vẫn được lưu với trạng thái `failed` để người dùng và người duyệt nhìn thấy.

## Chạy nhanh bằng Docker

```bash
docker compose up --build
```

- Giao diện: http://localhost:3000
- API docs (Swagger): http://localhost:8000/docs
- Tài khoản duyệt mẫu: `approver@nexadesk.local` / `ChangeMe123!`

Muốn đổi cấu hình (khoá OpenAI, mật khẩu...), tạo file `.env` ở thư mục gốc với các biến dùng trong `docker-compose.yml`.

## Chạy từng phần trên máy

**1. PostgreSQL** (hoặc bỏ qua bước này và để trống `DATABASE_URL` để dùng SQLite):

```bash
docker compose up -d db
```

**2. Backend**

```bash
cd agent-help-desk-be
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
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
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `1440` | Thời hạn token |
| `DEMO_MODE`, `OPENAI_API_KEY`, `OPENAI_MODEL` | `true`, trống, `gpt-4.1-mini` | Chọn demo hay OpenAI |
| `FRONTEND_ORIGIN` | `http://localhost:3000,...` | Danh sách origin được phép (CORS), cách nhau bởi dấu phẩy |
| `SEED_APPROVER_*` | tài khoản mẫu | Tài khoản người duyệt được tạo khi khởi động lần đầu |

Tạo `JWT_SECRET`: `python -c "import secrets; print(secrets.token_urlsafe(48))"`

Cấu hình frontend (`agent-help-desk-fe/.env.example`): `NEXT_PUBLIC_API_URL`, `NEXT_PUBLIC_HEALTH_URL`, `NEXT_PUBLIC_SHOW_DEMO_ACCOUNT` (đặt `false` để ẩn dòng gợi ý tài khoản demo). Các biến `NEXT_PUBLIC_*` được nhúng vào bundle lúc build.

## API chính

Tất cả endpoint (trừ `/health`, đăng ký, đăng nhập) cần header `Authorization: Bearer <token>`.

| Method | Đường dẫn | Mô tả |
| --- | --- | --- |
| `GET` | `/health` | Trạng thái và chế độ (demo/openai) |
| `POST` | `/api/v1/auth/register` | Tạo tài khoản nhân viên |
| `POST` | `/api/v1/auth/login` | Đăng nhập, trả về access token |
| `GET` | `/api/v1/auth/me` | Hồ sơ người dùng hiện tại |
| `POST` | `/api/v1/cases` | Gửi yêu cầu vào workflow |
| `GET` | `/api/v1/cases` | Danh sách yêu cầu (nhân viên thấy của mình, người duyệt thấy tất cả) |
| `GET` | `/api/v1/cases/{id}` | Chi tiết một yêu cầu |
| `POST` | `/api/v1/cases/{id}/approval` | Người duyệt phê duyệt hoặc từ chối (`{"approved": true, "note": "..."}`) |
| `GET` | `/api/v1/stats` | Số liệu tổng quan |

## Kiểm thử và CI

```bash
# Backend
cd agent-help-desk-be && ruff check . && pytest
# Chạy cùng bộ test trên PostgreSQL
TEST_DATABASE_URL=postgresql+psycopg://nexadesk:nexadesk_dev_password@localhost:5432/nexadesk pytest

# Frontend
cd agent-help-desk-fe && npm run lint && npm run build
```

GitHub Actions ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)) chạy cho mỗi pull request và mỗi lần push lên `main`: ruff + pytest trên Python 3.12 và 3.13 với SQLite, pytest trên PostgreSQL 16, lint + build frontend, và build hai Docker image.

## Lưu ý khi triển khai thật

- Đặt `ENVIRONMENT=production`, `JWT_SECRET` ngẫu nhiên, mật khẩu người duyệt riêng, và `NEXT_PUBLIC_SHOW_DEMO_ACCOUNT=false`.
- Bảng được tạo bằng `create_all` khi khởi động; nếu đổi schema về sau nên thêm công cụ migration (ví dụ Alembic).
- Token được lưu trong `localStorage` của trình duyệt cho đơn giản; môi trường nhạy cảm nên chuyển sang cookie `HttpOnly`.
