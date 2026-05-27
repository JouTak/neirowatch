import hashlib
import hmac

import httpx
import pytest
import respx

from app.github import GitHubClient, format_review_body, verify_signature

SECRET = "a-test-secret-that-is-long-enough-32c"


def _sign(body: bytes, secret: str = SECRET) -> str:
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def test_verify_signature_valid():
    body = b'{"action": "opened"}'
    assert verify_signature(body, _sign(body), SECRET) is True


def test_verify_signature_invalid_sig():
    assert verify_signature(b"body", "sha256=bad", SECRET) is False


def test_verify_signature_wrong_secret():
    body = b"payload"
    sig = _sign(body, "other-secret-long-enough-12345")
    assert verify_signature(body, sig, SECRET) is False


def test_format_review_body_contains_marker():
    marker = "<!-- neirowatch-review -->"
    result = format_review_body("great PR", "test-model", marker)
    assert marker in result
    assert "great PR" in result
    assert "test-model" in result


@pytest.mark.asyncio
@respx.mock
async def test_get_diff_success():
    respx.get("https://api.github.com/repos/org/repo/pulls/1").mock(
        return_value=httpx.Response(200, text="diff content here")
    )
    async with httpx.AsyncClient(base_url="https://api.github.com") as http:
        client = GitHubClient(http)
        result = await client.get_diff("org", "repo", 1)
    assert result == "diff content here"


@pytest.mark.asyncio
@respx.mock
async def test_find_existing_review_finds_marker():
    marker = "<!-- neirowatch-review -->"
    respx.get("https://api.github.com/repos/org/repo/issues/1/comments").mock(
        return_value=httpx.Response(
            200,
            json=[
                {"id": 99, "body": f"{marker}\n🤖 old review"},
                {"id": 100, "body": "unrelated comment"},
            ],
        )
    )
    async with httpx.AsyncClient(base_url="https://api.github.com") as http:
        client = GitHubClient(http)
        result = await client.find_existing_review("org", "repo", 1)
    assert result == 99


@pytest.mark.asyncio
@respx.mock
async def test_find_existing_review_returns_none():
    respx.get("https://api.github.com/repos/org/repo/issues/1/comments").mock(
        return_value=httpx.Response(200, json=[{"id": 1, "body": "regular comment"}])
    )
    async with httpx.AsyncClient(base_url="https://api.github.com") as http:
        client = GitHubClient(http)
        result = await client.find_existing_review("org", "repo", 1)
    assert result is None
