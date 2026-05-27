import pytest
from pydantic import ValidationError


def test_weak_secret_rejected():
    from app.config import Settings
    with pytest.raises(ValidationError, match="too short"):
        Settings(github_token="tok", onlysq_token="tok", webhook_secret="6969")


def test_empty_secret_rejected():
    from app.config import Settings
    with pytest.raises(ValidationError):
        Settings(github_token="tok", onlysq_token="tok", webhook_secret="")


def test_empty_github_token_rejected():
    from app.config import Settings
    with pytest.raises(ValidationError):
        Settings(github_token="", onlysq_token="tok", webhook_secret="a" * 20)


def test_valid_settings():
    from app.config import Settings
    s = Settings(
        github_token="ghp_valid",
        onlysq_token="sq-valid",
        webhook_secret="a" * 32,
    )
    assert s.onlysq_model == "qwen2.5-coder-32b-instruct"
    assert s.max_diff_chars == 12_000
    assert "neirowatch-review" in s.bot_comment_marker
