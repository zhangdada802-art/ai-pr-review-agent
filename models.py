from __future__ import annotations

import os
from dataclasses import dataclass


def _bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "y", "on"}


def _int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    openai_model: str = os.getenv("OPENAI_MODEL", "gpt-5.5")

    github_token: str = os.getenv("GITHUB_TOKEN", "")
    github_webhook_secret: str = os.getenv("GITHUB_WEBHOOK_SECRET", "")

    dry_run: bool = _bool("DRY_RUN", False)
    max_diff_chars: int = _int("MAX_DIFF_CHARS", 70_000)
    max_comment_chars: int = _int("MAX_COMMENT_CHARS", 60_000)
    skip_draft_prs: bool = _bool("SKIP_DRAFT_PRS", True)
    post_as_pr_review: bool = _bool("POST_AS_PR_REVIEW", False)

    github_api_base: str = os.getenv("GITHUB_API_BASE", "https://api.github.com")


settings = Settings()
