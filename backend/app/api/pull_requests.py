
from typing import Literal, Annotated

from fastapi import APIRouter, Query, Path

from app.services.pull_request_service import (
    list_pull_requests,
    get_pull_request
)

from app.review.graph import run_pr_review

from app.review.schemas import ReviewRequest


router = APIRouter(
    prefix="/repositories",
    tags=["AI Pull Request Reviewer"]
)


@router.get("/{owner}/{repo}/pulls")
def get_pulls(
    owner: str,
    repo: str,
    state: Literal[
        "open",
        "closed",
        "all"
    ] = "open",
    limit: int = Query(
        default=10,
        ge=1,
        le=30
    )
):

    pulls = list_pull_requests(
        owner,
        repo,
        state,
        limit
    )

    return {
        "repository": f"{owner}/{repo}",
        "total_results": len(pulls),
        "pull_requests": pulls
    }


@router.get("/{owner}/{repo}/pulls/{number}")
def get_pull(
    owner: str,
    repo: str,
    number: Annotated[int, Path(ge=1)]
):

    return get_pull_request(
        owner,
        repo,
        number
    )


@router.post(
    "/{owner}/{repo}/pulls/{number}/review"
)
def review_pull_request(
    owner: str,
    repo: str,
    number: Annotated[int, Path(ge=1)],
    body: ReviewRequest
):

    return run_pr_review(
        owner=owner,
        repo=repo,
        number=number,
        max_files=body.max_files,
        use_rag=body.use_rag
    )
