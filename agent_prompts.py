from __future__ import annotations

import base64
from typing import Any

import httpx


class GitHubClient:
    def __init__(self, token: str, api_base: str = "https://api.github.com") -> None:
        if not token:
            raise ValueError("GITHUB_TOKEN is required.")
        self.token = token
        self.api_base = api_base.rstrip("/")
        self.headers = {
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "ai-pr-review-agent",
        }

    def _request(self, method: str, path: str, **kwargs: Any) -> Any:
        url = f"{self.api_base}{path}"
        with httpx.Client(timeout=60) as client:
            response = client.request(method, url, headers=self.headers, **kwargs)
        response.raise_for_status()
        if response.text:
            return response.json()
        return None

    def get_pull_request(self, owner: str, repo: str, pull_number: int) -> dict[str, Any]:
        return self._request("GET", f"/repos/{owner}/{repo}/pulls/{pull_number}")

    def get_pull_diff(self, owner: str, repo: str, pull_number: int) -> str:
        headers = dict(self.headers)
        headers["Accept"] = "application/vnd.github.v3.diff"
        url = f"{self.api_base}/repos/{owner}/{repo}/pulls/{pull_number}"
        with httpx.Client(timeout=60) as client:
            response = client.get(url, headers=headers)
        response.raise_for_status()
        return response.text

    def list_pull_files(self, owner: str, repo: str, pull_number: int) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        page = 1
        while True:
            data = self._request(
                "GET",
                f"/repos/{owner}/{repo}/pulls/{pull_number}/files",
                params={"per_page": 100, "page": page},
            )
            if not data:
                break
            items.extend(data)
            if len(data) < 100:
                break
            page += 1
        return items

    def create_issue_comment(self, owner: str, repo: str, issue_number: int, body: str) -> dict[str, Any]:
        return self._request(
            "POST",
            f"/repos/{owner}/{repo}/issues/{issue_number}/comments",
            json={"body": body},
        )

    def create_pull_review(
        self,
        owner: str,
        repo: str,
        pull_number: int,
        body: str,
        event: str = "COMMENT",
    ) -> dict[str, Any]:
        return self._request(
            "POST",
            f"/repos/{owner}/{repo}/pulls/{pull_number}/reviews",
            json={"body": body, "event": event},
        )

    def get_repo_text_file(
        self,
        owner: str,
        repo: str,
        path: str,
        ref: str | None = None,
    ) -> str | None:
        params = {"ref": ref} if ref else None
        try:
            data = self._request(
                "GET",
                f"/repos/{owner}/{repo}/contents/{path}",
                params=params,
            )
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code == 404:
                return None
            raise

        if not isinstance(data, dict) or data.get("encoding") != "base64":
            return None
        raw = base64.b64decode(data.get("content", "")).decode("utf-8", errors="replace")
        return raw
