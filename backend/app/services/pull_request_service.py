
import re

from urllib.parse import quote

import httpx

from fastapi import HTTPException

from app.core.config import MAX_PR_FILES_FETCHED


GITHUB_API_URL = "https://api.github.com"


def repository_path(owner: str, repo: str):

    for value in (owner, repo):

        if (
            not re.fullmatch(
                r"[A-Za-z0-9_.-]+", value
            )
            or value in (".", "..")
        ):
            raise HTTPException(
                status_code=400,
                detail="Invalid repository identifier"
            )

    return (
        f"/repos/{quote(owner, safe='')}"
        f"/{quote(repo, safe='')}"
    )


def get_client():

    return httpx.Client(
        base_url=GITHUB_API_URL,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "DevPilot-AI"
        },
        timeout=30.0,
        follow_redirects=False
    )


def github_get(client, path, params=None):

    try:

        response = client.get(
            path,
            params=params
        )

    except httpx.TimeoutException as error:

        raise HTTPException(
            status_code=504,
            detail="GitHub API request timed out"
        ) from error

    except httpx.RequestError as error:

        raise HTTPException(
            status_code=502,
            detail="Unable to connect to GitHub"
        ) from error

    if response.status_code in (403, 429):

        if (
            response.status_code == 429
            or response.headers.get(
                "x-ratelimit-remaining"
            ) == "0"
            or "retry-after" in response.headers
            or "rate limit" in response.text.lower()
        ):

            raise HTTPException(
                status_code=429,
                detail="GitHub API rate limit exceeded"
            )

        raise HTTPException(
            status_code=403,
            detail="GitHub denied access"
        )

    if response.status_code == 404:

        raise HTTPException(
            status_code=404,
            detail="Repository or pull request not found"
        )

    if response.status_code != 200:

        raise HTTPException(
            status_code=502,
            detail="GitHub API request failed"
        )

    return response.json()


def summarize_pr(pr: dict):

    return {
        "number": pr["number"],
        "title": pr["title"],
        "state": pr["state"],
        "author": pr["user"]["login"],
        "url": pr["html_url"],
        "base_branch": pr["base"]["ref"],
        "head_branch": pr["head"]["ref"],
        "base_sha": pr["base"]["sha"],
        "head_sha": pr["head"]["sha"]
    }


def list_pull_requests(
    owner: str,
    repo: str,
    state: str = "open",
    limit: int = 10
):

    path = repository_path(owner, repo)

    with get_client() as client:

        pulls = github_get(
            client,
            f"{path}/pulls",
            params={
                "state": state,
                "per_page": limit,
                "sort": "updated",
                "direction": "desc"
            }
        )

    return [
        summarize_pr(pr)
        for pr in pulls
    ]


def get_pull_request(
    owner: str,
    repo: str,
    number: int
):

    if number < 1:

        raise HTTPException(
            status_code=400,
            detail="Invalid pull request number"
        )

    path = repository_path(owner, repo)

    with get_client() as client:

        pr = github_get(
            client,
            f"{path}/pulls/{number}"
        )

        files = []
        page = 1
        page_size = 25

        # Fetch changed files using pagination.

        while len(files) < MAX_PR_FILES_FETCHED:

            batch = github_get(
                client,
                f"{path}/pulls/{number}/files",
                params={
                    "per_page": page_size,
                    "page": page
                }
            )

            files.extend(batch)

            if (
                len(batch) < page_size
                or len(files) >= pr["changed_files"]
            ):
                break

            page += 1

        files = files[:MAX_PR_FILES_FETCHED]

        # Detect a PR update during retrieval.

        latest = github_get(
            client,
            f"{path}/pulls/{number}"
        )

        if (
            latest["head"]["sha"] != pr["head"]["sha"]
            or latest["base"]["sha"] != pr["base"]["sha"]
        ):

            raise HTTPException(
                status_code=409,
                detail=(
                    "Pull request changed during "
                    "retrieval. Retry the request."
                )
            )

    return {
        **summarize_pr(pr),
        "body": (pr.get("body") or "")[:2000],
        "additions": pr["additions"],
        "deletions": pr["deletions"],
        "changed_files": pr["changed_files"],
        "fetched_files": len(files),
        "fetch_truncated": (
            len(files) < pr["changed_files"]
        ),
        "files": [
            {
                "filename": item["filename"],
                "status": item["status"],
                "additions": item["additions"],
                "deletions": item["deletions"],
                "changes": item["changes"],
                "previous_filename": item.get(
                    "previous_filename"
                ),
                "patch": item.get("patch")
            }
            for item in files
        ]
    }
