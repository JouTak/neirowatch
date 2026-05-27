import json
import logging

from fastapi import APIRouter, Header, HTTPException, Request

from .config import settings
from .github import GitHubClient, format_review_body, verify_signature
from .ai import AIClient

log = logging.getLogger(__name__)

router = APIRouter()

_REVIEWED_ACTIONS = frozenset({"opened", "synchronize", "reopened"})


@router.post("/webhook")
async def handle_webhook(
    request: Request,
    x_github_event: str = Header(default=""),
    x_hub_signature_256: str = Header(default=""),
):
    body = await request.body()

    if not verify_signature(body, x_hub_signature_256, settings.webhook_secret):
        raise HTTPException(status_code=401, detail="Invalid signature")

    if x_github_event != "pull_request":
        return {"status": "ignored", "event": x_github_event}

    payload = json.loads(body)
    action = payload.get("action", "")

    if action not in _REVIEWED_ACTIONS:
        return {"status": "ignored", "action": action}

    pr = payload["pull_request"]
    repo_data = payload["repository"]
    owner: str = repo_data["owner"]["login"]
    repo_name: str = repo_data["name"]
    pull_number: int = pr["number"]
    pr_title: str = pr["title"]
    pr_body: str = pr.get("body") or ""

    log.info("Reviewing PR #%d in %s/%s (action=%s)", pull_number, owner, repo_name, action)

    gh: GitHubClient = request.app.state.github
    ai: AIClient = request.app.state.ai

    try:
        diff = await gh.get_diff(owner, repo_name, pull_number)
        if not diff.strip():
            log.info("PR #%d has empty diff, skipping", pull_number)
            return {"status": "skipped", "reason": "empty diff"}

        review_text = await ai.review_diff(diff, pr_title, pr_body)
        comment_body = format_review_body(
            review_text, settings.onlysq_model, settings.bot_comment_marker
        )

        existing_id = await gh.find_existing_review(owner, repo_name, pull_number)
        if existing_id is not None:
            await gh.update_comment(owner, repo_name, existing_id, comment_body)
            log.info("Updated existing review comment %d on PR #%d", existing_id, pull_number)
        else:
            await gh.post_comment(owner, repo_name, pull_number, comment_body)
            log.info("Posted new review comment on PR #%d", pull_number)

        return {"status": "ok"}

    except Exception as e:
        log.exception("Error reviewing PR #%d: %s", pull_number, e)
        raise HTTPException(status_code=502, detail=str(e))
