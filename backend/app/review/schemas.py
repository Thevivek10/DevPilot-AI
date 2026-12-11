
from typing import Literal

from pydantic import BaseModel, Field

from app.core.config import MAX_REVIEW_FINDINGS


class ReviewRequest(BaseModel):

    max_files: int = Field(
        default=3,
        ge=1,
        le=5
    )

    use_rag: bool = True


class ReviewFinding(BaseModel):

    file_path: str = Field(
        min_length=1,
        max_length=500
    )

    side: Literal["LEFT", "RIGHT"]

    line: int = Field(gt=0)

    severity: Literal[
        "critical",
        "high",
        "medium",
        "low"
    ]

    category: Literal[
        "bug",
        "security",
        "performance",
        "reliability",
        "maintainability",
        "testing"
    ]

    title: str = Field(
        min_length=3,
        max_length=200
    )

    description: str = Field(
        min_length=3,
        max_length=1500
    )

    evidence: str = Field(
        min_length=1,
        max_length=2000
    )

    recommendation: str = Field(
        min_length=3,
        max_length=1500
    )


class ReviewDraft(BaseModel):

    findings: list[dict] = Field(
        max_length=MAX_REVIEW_FINDINGS
    )
