
from fastapi import APIRouter, Query

from app.services.github_service import (
    get_repository_files,
    get_file_content
)

from app.rag.chunking import chunk_code


router = APIRouter(
    prefix="/repositories",
    tags=["Repository Ingestion"]
)


@router.get("/{owner}/{repo}/files")
async def list_files(owner: str, repo: str):
    files = await get_repository_files(owner, repo)

    return {
        "repository": f"{owner}/{repo}",
        "total_files": len(files),
        "files": files
    }


@router.get("/{owner}/{repo}/content")
async def read_file(
    owner: str,
    repo: str,
    path: str = Query(..., min_length=1)
):
    content = await get_file_content(
        owner, repo, path
    )

    return {
        "file_path": path,
        "content": content
    }


@router.get("/{owner}/{repo}/chunks")
async def generate_chunks(
    owner: str,
    repo: str,
    path: str = Query(..., min_length=1)
):
    content = await get_file_content(
        owner, repo, path
    )

    chunks = chunk_code(content, path)

    return {
        "repository": f"{owner}/{repo}",
        "file_path": path,
        "total_chunks": len(chunks),
        "chunks": chunks
    }
