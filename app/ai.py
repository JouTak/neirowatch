import logging

import httpx
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential

from .config import settings

log = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are an experienced software engineer reviewing a pull request.
Analyse the provided diff and write a concise code review in Russian.

Structure your review as follows:
1. **Краткое резюме** — 1-2 предложения о том, что делает PR.
2. **Проблемы** — баги, потенциальные ошибки, нарушения безопасности (если есть).
3. **Улучшения** — предложения по коду, архитектуре, читаемости.
4. **Итог** — короткое заключение: можно мёржить, нужны правки или есть блокеры.

Be specific: mention file names and line numbers when relevant. Keep it practical, no fluff."""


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


class AIClient:
    def __init__(self, http: httpx.AsyncClient) -> None:
        self._http = http

    @_retry
    async def review_diff(self, diff: str, pr_title: str, pr_body: str) -> str:
        truncated = diff
        if len(diff) > settings.max_diff_chars:
            truncated = (
                diff[: settings.max_diff_chars]
                + f"\n\n[diff truncated at {settings.max_diff_chars} chars]"
            )

        user_content = (
            f"PR title: {pr_title}\n\n"
            f"PR description:\n{pr_body or '(no description)'}\n\n"
            f"Diff:\n```diff\n{truncated}\n```"
        )

        r = await self._http.post(
            "/ai/v2",
            headers={"Authorization": f"Bearer {settings.onlysq_token}"},
            json={
                "model": settings.onlysq_model,
                "request": {
                    "messages": [
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": user_content},
                    ]
                },
            },
            timeout=120,
        )
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"]
