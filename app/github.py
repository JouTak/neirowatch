import hashlib
import hmac
import logging
from typing import Optional

import httpx
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential

from .config import settings

log = logging.getLogger(__name__)

_GITHUB_HEADERS = {
    "Authorization": f"Bearer {settings.github_token}",
    "X-GitHub-Api-Version": "2022-11-28",
}


def _is_retryable(exc: BaseException) -> bool:
    if isinstance(exc, httpx.HTTPStatusError):
        return exc.response.status_code in {429, 500, 502, 503, 504}
    return isinstance(exc, (httpx.TimeoutException, httpx.NetworkError))


_retry = retry(
    retry=retry_if_exception(_is_retryable),
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=2, max=10),
    reraise=True,
)


class GitHubClient:
    def __init__(self, http: httpx.AsyncClient) -> None:
        self._http = http

    @_retry
    async def get_diff(self, owner: str, repo: str, pull_number: int) -> str:
        url = f"/repos/{owner}/{repo}/pulls/{pull_number}"
        r = await self._http.get(
            url,
            headers={**_GITHUB_HEADERS, "Accept": "application/vnd.github.v3.diff"},
            timeout=30,
        )
        r.raise_for_status()
        return r.text

    @_retry
    async def find_existing_review(
        self, owner: str, repo: str, pull_number: int
    ) -> Optional[int]:
        url = f"/repos/{owner}/{repo}/issues/{pull_number}/comments"
        r = await self._http.get(
            url,
            headers={**_GITHUB_HEADERS, "Accept": "application/vnd.github+json"},
            params={"per_page": 100},
            timeout=15,
        )
        r.raise_for_status()
        for comment in r.json():
            if settings.bot_comment_marker in comment.get("body", ""):
                return comment["id"]
        return None

    @_retry
    async def post_comment(
        self, owner: str, repo: str, pull_number: int, body: str
    ) -> int:
        url = f"/repos/{owner}/{repo}/issues/{pull_number}/comments"
        r = await self._http.post(
            url,
            headers={**_GITHUB_HEADERS, "Accept": "application/vnd.github+json"},
            json={"body": body},
            timeout=15,
        )
        r.raise_for_status()
        return r.json()["id"]

    @_retry
    async def update_comment(
        self, owner: str, repo: str, comment_id: int, body: str
    ) -> None:
        url = f"/repos/{owner}/{repo}/issues/comments/{comment_id}"
        r = await self._http.patch(
            url,
            headers={**_GITHUB_HEADERS, "Accept": "application/vnd.github+json"},
            json={"body": body},
            timeout=15,
        )
        r.raise_for_status()


def verify_signature(body: bytes, signature_header: str, secret: str) -> bool:
    expected = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature_header)


def format_review_body(review_text: str, model: str, marker: str) -> str:
    return f"{marker}\n🤖 **AI Code Review** (neirowatch / {model})\n\n{review_text}"
