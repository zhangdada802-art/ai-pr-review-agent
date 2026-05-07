from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field, ConfigDict


Severity = Literal["critical", "high", "medium", "low", "info"]
Category = Literal[
    "bug",
    "security",
    "performance",
    "maintainability",
    "style",
    "test",
    "architecture",
    "documentation",
]


class ReviewFinding(BaseModel):
    model_config = ConfigDict(extra="ignore")

    file: str = Field(..., description="Affected file path. Use 'unknown' if not available.")
    line: int | None = Field(None, description="Approximate changed line number if available.")
    severity: Severity
    category: Category
    title: str = Field(..., max_length=120)
    description: str = Field(..., description="Explain the issue and impact.")
    evidence: str = Field(..., description="Relevant code evidence from the diff.")
    recommendation: str = Field(..., description="Concrete fix recommendation.")
    low_risk: bool = Field(
        False,
        description="True only if fix is simple, local, and unlikely to change behavior unexpectedly.",
    )
    patch: str | None = Field(
        None,
        description="Optional unified diff patch or GitHub suggestion for low-risk fixes.",
    )


class ReviewMetrics(BaseModel):
    model_config = ConfigDict(extra="ignore")

    estimated_tokens: int = 0
    files_reviewed: int = 0
    findings_count: int = 0


class ReviewResult(BaseModel):
    model_config = ConfigDict(extra="ignore")

    summary: str = Field(..., description="Concise PR review summary.")
    risk_score: int = Field(..., ge=0, le=100, description="0 means safe, 100 means very risky.")
    needs_human_attention: bool = Field(..., description="Whether senior engineer review is needed.")
    findings: list[ReviewFinding] = Field(default_factory=list)
    metrics: ReviewMetrics = Field(default_factory=ReviewMetrics)
