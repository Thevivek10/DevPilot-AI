
import base64
from pathlib import PurePosixPath
from urllib.parse import quote

import httpx
from fastapi import HTTPException


GITHUB_API = "https://api.github.com"

ALLOWED_EXTENSIONS = {
    ".py", ".java", ".js", ".jsx", ".ts", ".tsx",
    ".cpp", ".c", ".h", ".go", ".rs", ".rb",
    ".html", ".css", ".sql", ".md", ".json",
    ".yaml", ".yml", ".toml"
}

IGNORED_FOLDERS = {
    "node_modules", ".git", "__pycache__",
    "dist", "build", ".venv", "venv",
    "vendor", "coverage"
}

MAX_FILE_SIZE = 200_000


def is_allowed_file(file):
    path = PurePosixPath(file["path"])
    name = path.name.lower()

    if file.get("type") != "blob":
        return False

    if file.get("mode") == "120000":
        return False

    if any(
        part.lower() in IGNORED_FOLDERS
        for part in path.parts
    ):
        return False

    if (
        name.startswith(".env")
        or "secret" in name
        or "credential" in name
        or name in {
            "package-lock.json",
            "composer.lock",
            "yarn.lock"
        }
    ):
        return False

    if file.get("size", 0) > MAX_FILE_SIZE:
        return False

    return path.suffix.lower() in ALLOWED_EXTENSIONS


async def github_request(endpoint, params=None):
    try:
        async with httpx.AsyncClient(
            timeout=20.0,
            headers={
                "Accept": "application/vnd.github+json"
            }
        ) as client:
            response = await client.get(
                f"{GITHUB_API}{endpoint}",
                params=params
            )
    except httpx.RequestError:
        raise HTTPException(
            status_code=502,
            detail="Unable to connect to GitHub"
        )

    if response.status_code == 404:
        raise HTTPException(
            status_code=404,
            detail="GitHub resource not found"
        )

    if response.status_code in (403, 429):
        raise HTTPException(
            status_code=503,
            detail="GitHub access or rate limit exceeded"
        )

    if response.status_code != 200:
        raise HTTPException(
            status_code=502,
            detail="GitHub API request failed"
        )

    return response.json()


def repository_endpoint(owner, repo):
    return (
        f"/repos/{quote(owner, safe='')}"
        f"/{quote(repo, safe='')}"
    )


async def get_repository_files(owner, repo):
    endpoint = repository_endpoint(owner, repo)

    metadata = await github_request(endpoint)
    branch = quote(
        metadata["default_branch"], safe=""
    )

    data = await github_request(
        f"{endpoint}/git/trees/{branch}",
        params={"recursive": "1"}
    )

    if data.get("truncated"):
        raise HTTPException(
            status_code=422,
            detail="Repository tree is too large"
        )

    files = [
        {
            "path": item["path"],
            "size": item.get("size", 0),
            "sha": item["sha"]
        }
        for item in data["tree"]
        if is_allowed_file(item)
    ]

    return files


async def get_file_content(owner, repo, path):
    files = await get_repository_files(owner, repo)

    selected = next(
        (file for file in files if file["path"] == path),
        None
    )

    if selected is None:
        raise HTTPException(
            status_code=404,
            detail="File not found or excluded"
        )

    endpoint = repository_endpoint(owner, repo)

    data = await github_request(
        f"{endpoint}/git/blobs/{selected['sha']}"
    )

    if data.get("encoding") != "base64":
        raise HTTPException(
            status_code=422,
            detail="Unsupported file encoding"
        )

    try:
        content = base64.b64decode(
            data["content"]
        ).decode("utf-8")
    except (ValueError, UnicodeError):
        raise HTTPException(
            status_code=422,
            detail="Unable to decode source file"
        )

    return content
