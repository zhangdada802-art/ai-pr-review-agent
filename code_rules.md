from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from fastapi import BackgroundTasks, FastAPI, Header, HTTPException, Request

load_dotenv()

from app.github_client import GitHubClient
from app.openai_reviewer import OpenAIReviewAgent
from app.report import format_review_markdown
from app.security import SignatureError, verify_github_signature
from app.settings import settings


app = FastAPI(title="AI PR Review Agent", version="1.0.0")


def load_local_rules() -> str:
    path = Path("config/code_rules.md")
    if path.exists():
        return path.read_text(encoding="utf-8")
    return "无额外团队规范。"


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/github/webhook")
async def github_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    x_github_event: str | None = Header(default=None),
    x_hub_signature_256: str | None = Header(default=None),
) -> dict[str, Any]:
    body = await request.body()

    try:
        verify_github_signature(body, x_hub_signature_256, settings.github_webhook_secret)
    except SignatureError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc

    if x_github_event != "pull_request":
        return {"ignored": True, "reason": f"unsupported event {x_github_event}"}

    payload = json.loads(body)
    action = payload.get("action")
    if action not in {"opened", "synchronize", "reopened", "ready_for_review"}:
        return {"ignored": True, "reason": f"unsupported action {action}"}

    pr = payload.get("pull_request") or {}
    if settings.skip_draft_prs and pr.get("draft"):
        return {"ignored": True, "reason": "draft PR"}

    background_tasks.add_task(process_pull_request, payload)
    return {"accepted": True, "action": action, "pull_request": pr.get("number")}


def process_pull_request(payload: dict[str, Any]) -> None:
    repo = payload["repository"]
    pr = payload["pull_request"]

    owner = repo["owner"]["login"]
    repo_name = repo["name"]
    repo_full_name = repo["full_name"]
    pull_number = int(pr["number"])

    gh = GitHubClient(settings.github_token, settings.github_api_base)
    diff_text = gh.get_pull_diff(owner, repo_name, pull_number)

    rules = load_local_rules()

    # 可选：读取仓库自己的评审规范。不存在就跳过。
    repo_rules = gh.get_repo_text_file(
        owner,
        repo_name,
        "CODE_REVIEW_GUIDELINES.md",
        ref=pr.get("base", {}).get("ref"),
    )
    if repo_rules:
        rules += "\n\n---\n\n# Repository CODE_REVIEW_GUIDELINES.md\n\n" + repo_rules

    reviewer = OpenAIReviewAgent(
        api_key=settings.openai_api_key,
        model=settings.openai_model,
        max_diff_chars=settings.max_diff_chars,
    )

    result = reviewer.review_pr(
        diff_text=diff_text,
        rules=rules,
        repo_full_name=repo_full_name,
        pull_number=pull_number,
        title=pr.get("title", ""),
        author=pr.get("user", {}).get("login", "unknown"),
        base_branch=pr.get("base", {}).get("ref", ""),
        head_branch=pr.get("head", {}).get("ref", ""),
    )

    body = format_review_markdown(result, max_chars=settings.max_comment_chars)

    if settings.dry_run:
        print(body)
        return

    if settings.post_as_pr_review:
        gh.create_pull_review(owner, repo_name, pull_number, body=body, event="COMMENT")
    else:
        gh.create_issue_comment(owner, repo_name, pull_number, body=body)
