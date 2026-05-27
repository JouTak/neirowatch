import hashlib
import hmac
import json

SECRET = "a-test-secret-that-is-long-enough-32c"


def _sign(body: bytes) -> str:
    return "sha256=" + hmac.new(SECRET.encode(), body, hashlib.sha256).hexdigest()


def _pr_payload(action: str = "opened") -> dict:
    return {
        "action": action,
        "pull_request": {
            "number": 42,
            "title": "Test PR",
            "body": "some description",
        },
        "repository": {
            "name": "myrepo",
            "owner": {"login": "myorg"},
        },
    }


def _post(client, payload: dict, event: str = "pull_request"):
    body = json.dumps(payload).encode()
    return client.post(
        "/webhook",
        content=body,
        headers={
            "x-github-event": event,
            "x-hub-signature-256": _sign(body),
        },
    )


def test_ignores_non_pr_event(test_client):
    body = b'{"action": "push"}'
    r = test_client.post(
        "/webhook",
        content=body,
        headers={"x-github-event": "push", "x-hub-signature-256": _sign(body)},
    )
    assert r.status_code == 200
    assert r.json()["status"] == "ignored"


def test_ignores_pr_closed(test_client):
    r = _post(test_client, _pr_payload("closed"))
    assert r.json()["status"] == "ignored"


def test_ignores_pr_deleted(test_client):
    r = _post(test_client, _pr_payload("deleted"))
    assert r.json()["status"] == "ignored"


def test_rejects_bad_signature(test_client):
    body = json.dumps(_pr_payload()).encode()
    r = test_client.post(
        "/webhook",
        content=body,
        headers={"x-github-event": "pull_request", "x-hub-signature-256": "sha256=bad"},
    )
    assert r.status_code == 401


def test_opened_posts_new_comment(test_client, mock_github, mock_ai):
    r = _post(test_client, _pr_payload("opened"))
    assert r.status_code == 200
    assert r.json()["status"] == "ok"
    mock_github.post_comment.assert_called_once()
    mock_github.update_comment.assert_not_called()


def test_synchronize_updates_existing_comment(test_client, mock_github, mock_ai):
    mock_github.find_existing_review.return_value = 99
    r = _post(test_client, _pr_payload("synchronize"))
    assert r.json()["status"] == "ok"
    mock_github.update_comment.assert_called_once()
    mock_github.post_comment.assert_not_called()


def test_synchronize_posts_new_when_no_existing(test_client, mock_github, mock_ai):
    mock_github.find_existing_review.return_value = None
    r = _post(test_client, _pr_payload("synchronize"))
    assert r.json()["status"] == "ok"
    mock_github.post_comment.assert_called_once()


def test_skips_empty_diff(test_client, mock_github):
    mock_github.get_diff.return_value = "   "
    r = _post(test_client, _pr_payload("opened"))
    assert r.json()["status"] == "skipped"
    assert r.json()["reason"] == "empty diff"


def test_health(test_client):
    r = test_client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"
