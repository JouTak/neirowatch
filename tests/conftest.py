import pytest
from unittest.mock import AsyncMock, MagicMock
from fastapi.testclient import TestClient

# Override settings before any app module is imported
import os
os.environ.setdefault("GITHUB_TOKEN", "gh-test-token-placeholder")
os.environ.setdefault("ONLYSQ_TOKEN", "ai-test-token-placeholder")
os.environ.setdefault("WEBHOOK_SECRET", "a-test-secret-that-is-long-enough-32c")

from main import create_app
from app import config as config_module

TEST_SECRET = "a-test-secret-that-is-long-enough-32c"


@pytest.fixture(autouse=True)
def patch_settings(monkeypatch):
    from pydantic_settings import BaseSettings
    from app.config import Settings

    test_settings = Settings(
        github_token="gh-test-token",
        onlysq_token="ai-test-token",
        webhook_secret=TEST_SECRET,
        onlysq_model="test-model",
        max_diff_chars=5000,
    )
    monkeypatch.setattr(config_module, "settings", test_settings)

    import app.github as gh_module
    import app.ai as ai_module
    import app.webhook as wh_module
    monkeypatch.setattr(gh_module, "settings", test_settings)
    monkeypatch.setattr(ai_module, "settings", test_settings)
    monkeypatch.setattr(wh_module, "settings", test_settings)
    return test_settings


@pytest.fixture
def mock_github():
    client = MagicMock()
    client.get_diff = AsyncMock(return_value="- old line\n+ new line\n")
    client.find_existing_review = AsyncMock(return_value=None)
    client.post_comment = AsyncMock(return_value=12345)
    client.update_comment = AsyncMock()
    return client


@pytest.fixture
def mock_ai():
    client = MagicMock()
    client.review_diff = AsyncMock(return_value="Выглядит хорошо.")
    return client


@pytest.fixture
def test_client(mock_github, mock_ai):
    app = create_app()
    app.state.github = mock_github
    app.state.ai = mock_ai
    return TestClient(app)
