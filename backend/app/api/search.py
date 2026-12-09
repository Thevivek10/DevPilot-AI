
from fastapi import APIRouter, Query
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from app.services.github_service import get_file_content

from app.services.indexing_service import (
    index_file,
    search_code
)


router = APIRouter(
    prefix="/repositories",
    tags=["AI Vector Search"]
)


class IndexRequest(BaseModel):
    path: str = Field(
        min_length=1,
        max_length=1024
    )


@router.post("/{owner}/{repo}/index")
async def index_repository_file(
    owner: str,
    repo: str,
    request: IndexRequest
):
    content = await get_file_content(
        owner,
        repo,
        request.path
    )

    result = await run_in_threadpool(
        index_file,
        owner,
        repo,
        request.path,
        content
    )

    return result


@router.get("/{owner}/{repo}/search")
def semantic_search(
    owner: str,
    repo: str,
    query: str = Query(
        ...,
        min_length=2,
        max_length=500
    ),
    limit: int = Query(
        default=5,
        ge=1,
        le=20
    )
):
    results = search_code(
        owner,
        repo,
        query,
        limit
    )

    return {
        "repository": f"{owner}/{repo}",
        "query": query,
        "total_results": len(results),
        "results": results
    }
