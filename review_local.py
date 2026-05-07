#!/usr/bin/env python3
from __future__ import annotations

import argparse
from pathlib import Path
import sys

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

load_dotenv(ROOT / ".env")

from app.openai_reviewer import OpenAIReviewAgent
from app.report import format_review_markdown
from app.settings import settings


def main() -> None:
    parser = argparse.ArgumentParser(description="Review a local unified diff using AI PR Review Agent.")
    parser.add_argument("--diff", required=True, help="Path to unified diff file, e.g. pr.diff")
    parser.add_argument("--rules", default="config/code_rules.md", help="Path to team rules markdown")
    parser.add_argument("--output", default="review.md", help="Output markdown report")
    args = parser.parse_args()

    diff_path = Path(args.diff)
    rules_path = Path(args.rules)
    output_path = Path(args.output)

    diff_text = diff_path.read_text(encoding="utf-8")
    rules = rules_path.read_text(encoding="utf-8") if rules_path.exists() else "无额外团队规范。"

    reviewer = OpenAIReviewAgent(
        api_key=settings.openai_api_key,
        model=settings.openai_model,
        max_diff_chars=settings.max_diff_chars,
    )
    result = reviewer.review_pr(
        diff_text=diff_text,
        rules=rules,
        repo_full_name="local/repo",
        pull_number=0,
        title="Local diff review",
        author="local",
        base_branch="main",
        head_branch="HEAD",
    )

    report = format_review_markdown(result, max_chars=settings.max_comment_chars)
    output_path.write_text(report, encoding="utf-8")
    print(f"Wrote {output_path}")


if __name__ == "__main__":
    main()
