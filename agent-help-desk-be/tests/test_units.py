import unicodedata

import pytest

from app.config import DEV_APPROVER_PASSWORD, DEV_JWT_SECRET, Settings
from app.graph import _message_text, _normalise
from app.security import create_access_token, decode_access_token, hash_password, verify_password

STRONG_SECRET = "s" * 48


def make_settings(**overrides) -> Settings:
    return Settings(_env_file=None, **overrides)


def test_development_allows_demo_defaults() -> None:
    settings = make_settings(environment="development", jwt_secret=DEV_JWT_SECRET)
    assert settings.is_development


@pytest.mark.parametrize(
    ("jwt_secret", "approver_password", "message"),
    [
        (DEV_JWT_SECRET, "Strong-Approver-Pass-1", "JWT_SECRET"),
        ("too-short", "Strong-Approver-Pass-1", "JWT_SECRET"),
        (STRONG_SECRET, DEV_APPROVER_PASSWORD, "SEED_APPROVER_PASSWORD"),
    ],
)
def test_production_rejects_demo_secrets(jwt_secret: str, approver_password: str, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        make_settings(
            environment="production",
            jwt_secret=jwt_secret,
            seed_approver_password=approver_password,
        )


def test_production_accepts_strong_secrets() -> None:
    settings = make_settings(
        environment="production",
        jwt_secret=STRONG_SECRET,
        seed_approver_password="Strong-Approver-Pass-1",
    )
    assert not settings.is_development


def test_settings_helpers() -> None:
    settings = make_settings(
        frontend_origin=" http://a.test , ,http://b.test",
        database_url="postgresql+psycopg://u:p@db:5432/app",
    )
    assert settings.cors_origins == ["http://a.test", "http://b.test"]
    assert settings.postgres_checkpoint_url == "postgresql://u:p@db:5432/app"
    assert settings.uses_postgres_checkpoints
    assert not make_settings(database_url="sqlite:///x.db").uses_postgres_checkpoints
    assert not make_settings(demo_mode=False, openai_api_key="").use_openai
    assert make_settings(demo_mode=False, openai_api_key="sk-test").use_openai


def test_password_hashing_round_trip() -> None:
    hashed = hash_password("SecurePass123!")
    assert verify_password("SecurePass123!", hashed)
    assert not verify_password("securepass123!", hashed)
    assert not verify_password("SecurePass123!", None)
    assert not verify_password("ạ" * 40, hashed)
    with pytest.raises(ValueError):
        hash_password("ạ" * 40)


def test_access_token_round_trip() -> None:
    token = create_access_token("user-123")
    assert decode_access_token(token) == "user-123"
    assert decode_access_token(token + "x") is None


def test_normalise_unifies_vietnamese_spellings() -> None:
    nfd = unicodedata.normalize("NFD", "Hóa Đơn")
    assert _normalise(nfd) == _normalise("hoá đơn") == "hóa đơn"


def test_message_text_handles_content_blocks() -> None:
    assert _message_text("xin chào") == "xin chào"
    assert _message_text([{"type": "text", "text": "a"}, {"type": "text", "text": "b"}]) == "ab"


@pytest.mark.parametrize(
    ("request_text", "category", "urgency"),
    [
        ("Tôi vừa làm mất laptop công ty", "security", "critical"),
        ("Hoá đơn công tác chưa được thanh toán", "finance", "medium"),
        ("Tôi muốn hỏi về số ngày nghỉ phép còn lại", "hr", "medium"),
        ("Tài khoản bị khóa, không đăng nhập được", "it", "high"),
        ("Cho tôi hỏi giờ mở cửa căn tin", "general", "medium"),
    ],
)
def test_heuristic_classification(client, request_text: str, category: str, urgency: str) -> None:
    workflow = client.app.state.service.workflow
    result = workflow._heuristic_classification(request_text)
    assert (result.category, result.urgency) == (category, urgency)
