
import json
import re

from pathlib import PurePosixPath
from time import perf_counter
from typing import TypedDict

from fastapi import HTTPException

from langgraph.graph import StateGraph, START, END

from pydantic import ValidationError

from app.core.config import (
    MAX_PR_REVIEW_FILES,
    MAX_PATCH_CHARS,
    MAX_REVIEW_CONTEXT_CHARS
)

from app.services.pull_request_service import (
    get_pull_request
)

from app.services.gemini_service import (
    generate_response
)

from app.rag.advanced_retriever import (
    retrieve_advanced_context
)

from app.review.diff_parser import parse_patch

from app.review.schemas import (
    ReviewDraft,
    ReviewFinding
)

from app.review.prompts import PR_REVIEW_PROMPT


SUPPORTED_EXTENSIONS = {
    ".py", ".java", ".js", ".jsx",
    ".ts", ".tsx", ".go", ".rs",
    ".cpp", ".c", ".h", ".cs",
    ".rb", ".php", ".sql", ".kt",
    ".sh", ".css", ".html"
}


class ReviewState(TypedDict, total=False):

    owner: str
    repo: str
    number: int

    max_files: int
    use_rag: bool

    pr: dict

    review_files: list[dict]
    skipped_files: list[dict]

    findings: list[dict]
    rejected_findings: int

    model: str | None
    total_tokens: int | None

    execution_trace: list[dict]
    report: dict


def is_reviewable_file(file_path: str):

    path = PurePosixPath(file_path.lower())

    blocked = (
        ".env",
        "secret",
        "credential",
        "private_key"
    )

    if any(
        value in path.name
        for value in blocked
    ):
        return False

    if any(
        part in {
            "node_modules",
            "vendor",
            "dist",
            "build",
            "__pycache__"
        }
        for part in path.parts
    ):
        return False

    return path.suffix in SUPPORTED_EXTENSIONS


# NODE 1: Fetch the pull request.

def fetch_node(state: ReviewState):

    pr = get_pull_request(
        state["owner"],
        state["repo"],
        state["number"]
    )

    return {
        "pr": pr,
        "execution_trace": [
            {
                "node": "fetch_pull_request",
                "fetched_files": pr["fetched_files"]
            }
        ]
    }


# NODE 2: Prepare diffs and RAG context.

def prepare_node(state: ReviewState):

    review_files = []
    skipped_files = []

    limit = min(
        state["max_files"],
        MAX_PR_REVIEW_FILES
    )

    for item in state["pr"]["files"]:

        path = item["filename"]
        patch = item.get("patch")

        def skip(reason):

            skipped_files.append({
                "file_path": path,
                "reason": reason
            })

        if not is_reviewable_file(path):

            skip("unsupported_or_sensitive_path")
            continue

        if not patch:

            skip("missing_patch")
            continue

        if len(patch) > MAX_PATCH_CHARS:

            skip("patch_too_large")
            continue

        if len(review_files) >= limit:

            skip("review_file_limit")
            continue

        try:

            changes = parse_patch(patch)

        except ValueError:

            skip("invalid_or_incomplete_patch")
            continue

        additions = sum(
            line["type"] == "added"
            for line in changes
        )

        deletions = sum(
            line["type"] == "deleted"
            for line in changes
        )

        # Check coverage against GitHub metadata.

        if (
            additions != item["additions"]
            or deletions != item["deletions"]
        ):

            skip("incomplete_patch")
            continue

        if not changes:

            skip("no_changed_lines")
            continue

        repository_context = []

        # Retrieve relevant existing code.

        if state["use_rag"]:

            changed_code = " ".join(
                line["content"].strip()
                for line in changes[:10]
            )

            query = (
                f"{path} {changed_code}"
            )[:500]

            context = retrieve_advanced_context(
                state["owner"],
                state["repo"],
                query,
                top_k=2
            )

            for source in context:

                if not is_reviewable_file(
                    source["file_path"]
                ):
                    continue

                candidate = (
                    repository_context + [source]
                )

                if len(json.dumps(
                    candidate,
                    ensure_ascii=False
                )) <= MAX_REVIEW_CONTEXT_CHARS:

                    repository_context.append(
                        source
                    )

        review_files.append({
            "file_path": path,
            "status": item["status"],
            "patch": patch,
            "changed_lines": changes,
            "repository_context": (
                repository_context
            )
        })

    return {
        "review_files": review_files,
        "skipped_files": skipped_files,
        "execution_trace": (
            state["execution_trace"] + [
                {
                    "node": "prepare_context",
                    "reviewable_files": len(
                        review_files
                    ),
                    "skipped_files": len(
                        skipped_files
                    )
                }
            ]
        )
    }


# Validate AI-generated findings.

def validate_findings(
    findings: list,
    review_files: list
):

    allowed_lines = {}

    for file in review_files:

        for change in file["changed_lines"]:

            key = (
                file["file_path"],
                change["side"],
                change["line"]
            )

            allowed_lines[key] = (
                change["content"].strip()
            )

    valid_findings = []

    rejected = 0
    seen = set()

    for raw in findings:

        try:

            finding = ReviewFinding.model_validate(
                raw
            )

        except ValidationError:

            rejected += 1
            continue

        key = (
            finding.file_path,
            finding.side,
            finding.line
        )

        expected = allowed_lines.get(key)

        if (
            not expected
            or finding.evidence.strip() != expected
        ):

            rejected += 1
            continue

        duplicate_key = (
            *key,
            finding.category,
            finding.title.lower().strip()
        )

        if duplicate_key in seen:

            rejected += 1
            continue

        seen.add(duplicate_key)

        valid_findings.append(
            finding.model_dump()
        )

    severity_order = {
        "critical": 0,
        "high": 1,
        "medium": 2,
        "low": 3
    }

    valid_findings.sort(
        key=lambda item: severity_order[
            item["severity"]
        ]
    )

    return valid_findings, rejected


# NODE 3: Generate the AI review.

def review_node(state: ReviewState):

    pr = state["pr"]

    payload = {
        "pull_request": {
            "number": pr["number"],
            "title": pr["title"][:500],
            "description": pr["body"]
        },
        "files": state["review_files"],
        "context_warning": (
            "Retrieved repository context is "
            "not pinned to the PR base commit."
        )
    }

    response = generate_response(
        json.dumps(
            payload,
            ensure_ascii=False
        ),
        PR_REVIEW_PROMPT
    )

    raw = response["answer"].strip()

    match = re.fullmatch(
        r"```(?:json)?\s*(.*?)\s*```",
        raw,
        flags=re.DOTALL | re.IGNORECASE
    )

    if match:
        raw = match.group(1)

    try:

        draft = ReviewDraft.model_validate(
            json.loads(raw)
        )

    except (ValueError, ValidationError) as error:

        raise HTTPException(
            status_code=502,
            detail="AI returned an invalid review report"
        ) from error

    findings, rejected = validate_findings(
        draft.findings,
        state["review_files"]
    )

    return {
        "findings": findings,
        "rejected_findings": rejected,
        "model": response.get("model"),
        "total_tokens": response.get(
            "total_tokens"
        ),
        "execution_trace": (
            state["execution_trace"] + [
                {
                    "node": "ai_review",
                    "valid_findings": len(findings),
                    "rejected_findings": rejected
                }
            ]
        )
    }


# Conditional routing.

def route_review(state: ReviewState):

    if state["review_files"]:
        return "review"

    return "finalize"


# NODE 4: Build the final review report.

def finalize_node(state: ReviewState):

    pr = state["pr"]

    findings = state.get("findings", [])

    reviewed = len(state["review_files"])

    rejected = state.get(
        "rejected_findings", 0
    )

    severity_counts = {
        "critical": 0,
        "high": 0,
        "medium": 0,
        "low": 0
    }

    for finding in findings:

        severity_counts[
            finding["severity"]
        ] += 1

    total_files = pr["changed_files"]

    coverage = (
        round(reviewed / total_files * 100, 2)
        if total_files else 0.0
    )

    if reviewed == 0:

        status = "no_reviewable_changes"

    elif reviewed < total_files or rejected:

        status = "partial"

    else:

        status = "success"

    report = {
        "repository": (
            f"{state['owner']}/{state['repo']}"
        ),
        "pull_request": {
            "number": pr["number"],
            "title": pr["title"],
            "url": pr["url"],
            "base_sha": pr["base_sha"],
            "head_sha": pr["head_sha"]
        },
        "status": status,
        "model": state.get("model"),
        "summary": {
            "total_findings": len(findings),
            **severity_counts
        },
        "coverage": {
            "changed_files": total_files,
            "fetched_files": pr["fetched_files"],
            "reviewed_files": reviewed,
            "unfetched_files": max(
                total_files - pr["fetched_files"],
                0
            ),
            "coverage_percent": coverage,
            "skipped_files": state[
                "skipped_files"
            ],
            "rejected_findings": rejected
        },
        "findings": findings,
        "execution_trace": (
            state["execution_trace"] + [
                {
                    "node": "finalize",
                    "status": status
                }
            ]
        ),
        "metrics": {
            "total_tokens": state.get(
                "total_tokens"
            )
        },
        "disclaimer": (
            "AI-generated review. Findings "
            "require human verification. "
            "No tests were executed."
        )
    }

    return {"report": report}


def build_review_graph():

    workflow = StateGraph(ReviewState)

    workflow.add_node(
        "fetch",
        fetch_node
    )

    workflow.add_node(
        "prepare",
        prepare_node
    )

    workflow.add_node(
        "review",
        review_node
    )

    workflow.add_node(
        "finalize",
        finalize_node
    )

    workflow.add_edge(START, "fetch")

    workflow.add_edge("fetch", "prepare")

    workflow.add_conditional_edges(
        "prepare",
        route_review,
        {
            "review": "review",
            "finalize": "finalize"
        }
    )

    workflow.add_edge("review", "finalize")

    workflow.add_edge("finalize", END)

    return workflow.compile()


review_graph = build_review_graph()


def run_pr_review(
    owner: str,
    repo: str,
    number: int,
    max_files: int = 3,
    use_rag: bool = True
):

    started_at = perf_counter()

    result = review_graph.invoke(
        {
            "owner": owner,
            "repo": repo,
            "number": number,
            "max_files": max_files,
            "use_rag": use_rag
        },
        config={
            "recursion_limit": 15
        }
    )

    report = result["report"]

    report["metrics"]["total_latency_ms"] = round(
        (perf_counter() - started_at) * 1000,
        2
    )

    return report
