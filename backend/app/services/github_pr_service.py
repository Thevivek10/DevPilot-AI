
import re

import httpx

from fastapi import HTTPException

from app.core.config import (
    GITHUB_API_URL,
    PR_FETCH_LIMIT
)


def repository_path(owner: str, repo: str):

    valid_name = r"[A-Za-z0-9_.-]+"

    if (
        not re.fullmatch(valid_name, owner)
        or not re.fullmatch(valid_name, repo)
        or owner in (".", "..")
        or repo in (".", "..")
    ):
        raise HTTPException(
            status_code=422,
            detail="Invalid repository name"
        )

    return f"/repos/{owner}/{repo}"


def github_get(client, path, params=None):

    try:

        response = client.get(
            path,
            params=params
        )

    except httpx.TimeoutException as error:

        raise HTTPException(
            status_code=504,
            detail="GitHub API timed out"
        ) from error

    except httpx.RequestError as error:

        raise HTTPException(
            status_code=502,
            detail="Could not connect to GitHub"
        ) from error

    if response.status_code == 404:

        raise HTTPException(
            status_code=404,
            detail="Repository or pull request not found"
        )

    if response.status_code == 429 or (
        response.status_code == 403
        and (
            response.headers.get(
                "X-RateLimit-Remaining"
            ) == "0"
            or "Retry-After" in response.headers
        )
    ):

        raise HTTPException(
            status_code=429,
            detail="GitHub API rate limit exceeded"
        )

    if response.status_code == 403:

        raise HTTPException(
            status_code=403,
            detail="GitHub API access denied"
        )

    if not response.is_success:

        raise HTTPException(
            status_code=502,
            detail="GitHub API request failed"
        )

    return response.json()


def get_github_client():

    return httpx.Client(
        base_url=GITHUB_API_URL,
        timeout=30.0,
        headers={
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2026-03-10",
            "User-Agent": "DevPilot-AI"
        }
    )


def list_pull_requests(
    owner: str,
    repo: str,
    state: str = "open",
    limit: int = 10
):

    path = repository_path(owner, repo)

    with get_github_client() as client:

        pulls = github_get(
            client,
            f"{path}/pulls",
            params={
                "state": state,
                "per_page": limit
            }
        )

    return [
        {
            "number": pr["number"],
            "title": pr["title"],
            "state": pr["state"],
            "author": (
                pr.get("user") or {}
            ).get("login"),
            "url": pr["html_url"],
            "created_at": pr["created_at"]
        }
        for pr in pulls
    ]


def get_pull_request(
    owner: str,
    repo: str,
    pr_number: int
):

    path = repository_path(owner, repo)

    pr_path = f"{path}/pulls/{pr_number}"

    with get_github_client() as client:

        pr = github_get(
            client,
            pr_path
        )

        files = github_get(
            client,
            f"{pr_path}/files",
            params={
                "per_page": PR_FETCH_LIMIT,
                "page": 1
            }
        )

        # Check that the PR was not updated
        # while we were fetching its files.

        latest_pr = github_get(
            client,
            pr_path
        )

    if (
        pr["head"]["sha"]
        != latest_pr["head"]["sha"]
        or pr["base"]["sha"]
        != latest_pr["base"]["sha"]
    ):

        raise HTTPException(
            status_code=409,
            detail="Pull request changed. Retry review."
        )

    changed_files = pr["changed_files"]

    return {
        "repository": f"{owner}/{repo}",
        "number": pr["number"],
        "title": pr["title"],
        "state": pr["state"],
        "author": (
            pr.get("user") or {}
        ).get("login"),
        "url": pr["html_url"],
        "base_branch": pr["base"]["ref"],
        "head_branch": pr["head"]["ref"],
        "base_sha": pr["base"]["sha"],
        "head_sha": pr["head"]["sha"],
        "additions": pr["additions"],
        "deletions": pr["deletions"],
        "changed_files": changed_files,
        "files_fetched": len(files),
        "files_truncated": (
            changed_files > len(files)
        ),
        "files": [
            {
                "file_path": item["filename"],
                "status": item["status"],
                "additions": item["additions"],
                "deletions": item["deletions"],
                "patch": item.get("patch")
            }
            for item in files
        ]
    }
