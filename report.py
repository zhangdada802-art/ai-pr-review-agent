from __future__ import annotations

import json
from typing import Any

from openai import OpenAI
from pydantic import ValidationError

from app.agent_prompts import REVIEW_SYSTEM_PROMPT, REVIEW_USER_TEMPLATE
from app.diff_utils import chunk_diff, estimate_tokens, parse_unified_diff, filter_diff_files
from app.models import ReviewResult, ReviewMetrics


class OpenAIReviewAgent:
    def __init__(self, api_key: str, model: str, max_diff_chars: int = 70_000) -> None:
        if not api_key:
            raise ValueError("OPENAI_API_KEY is required.")
        self.client = OpenAI(api_key=api_key)
        self.model = model
        self.max_diff_chars = max_diff_chars

    def review_pr(
        self,
        *,
        diff_text: str,
        rules: str,
        repo_full_name: str,
        pull_number: int,
        title: str,
        author: str,
        base_branch: str,
        head_branch: str,
    ) -> ReviewResult:
        chunks = chunk_diff(diff_text, self.max_diff_chars)
        all_results: list[ReviewResult] = []

        for idx, diff_chunk in enumerate(chunks, start=1):
            result = self._review_chunk(
                diff_chunk=diff_chunk,
                rules=rules,
                repo_full_name=repo_full_name,
                pull_number=pull_number,
                title=title,
                author=author,
                base_branch=base_branch,
                head_branch=head_branch,
                chunk_index=idx,
                chunk_count=len(chunks),
            )
            all_results.append(result)

        return self._merge_results(all_results, diff_text)

    def _review_chunk(
        self,
        *,
        diff_chunk: str,
        rules: str,
        repo_full_name: str,
        pull_number: int,
        title: str,
        author: str,
        base_branch: str,
        head_branch: str,
        chunk_index: int,
        chunk_count: int,
    ) -> ReviewResult:
        schema = ReviewResult.model_json_schema()

        user_prompt = REVIEW_USER_TEMPLATE.format(
            rules=rules[:20_000],
            repo_full_name=repo_full_name,
            pull_number=pull_number,
            title=title,
            author=author,
            base_branch=base_branch,
            head_branch=head_branch,
            diff_chunk=diff_chunk,
        )
        if chunk_count > 1:
            user_prompt += f"\n\n这是第 {chunk_index}/{chunk_count} 个 diff chunk。请只评审本 chunk。"

        response = self.client.responses.create(
            model=self.model,
            input=[
                {"role": "system", "content": REVIEW_SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            text={
                "format": {
                    "type": "json_schema",
                    "name": "pr_code_review",
                    "schema": schema,
                    "strict": True,
                }
            },
        )

        raw = response.output_text
        data = json.loads(raw)
        try:
            return ReviewResult.model_validate(data)
        except ValidationError as exc:
            raise RuntimeError(f"OpenAI response did not match schema: {exc}") from exc

    def _merge_results(self, results: list[ReviewResult], diff_text: str) -> ReviewResult:
        if not results:
            return ReviewResult(
                summary="没有可评审的 diff。",
                risk_score=0,
                needs_human_attention=False,
                findings=[],
                metrics=ReviewMetrics(),
            )

        findings = []
        seen = set()
        for result in results:
            for f in result.findings:
                key = (f.file, f.line, f.title)
                if key in seen:
                    continue
                seen.add(key)
                findings.append(f)

        risk_score = max((r.risk_score for r in results), default=0)
        needs_human_attention = any(r.needs_human_attention for r in results)
        files_reviewed = len(filter_diff_files(parse_unified_diff(diff_text)))
        estimated = estimate_tokens(diff_text)

        if findings:
            top = sorted(findings, key=lambda f: ["info", "low", "medium", "high", "critical"].index(f.severity), reverse=True)[:3]
            summary = "发现 " + str(len(findings)) + " 个潜在问题。重点关注：" + "；".join(
                f"[{f.severity}] {f.file}: {f.title}" for f in top
            )
        else:
            summary = "未发现明显阻塞合并的问题。建议仍由负责人确认业务逻辑与测试覆盖。"

        return ReviewResult(
            summary=summary,
            risk_score=risk_score,
            needs_human_attention=needs_human_attention,
            findings=findings,
            metrics=ReviewMetrics(
                estimated_tokens=estimated,
                files_reviewed=files_reviewed,
                findings_count=len(findings),
            ),
        )
