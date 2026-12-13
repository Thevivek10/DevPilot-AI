
import json

from unittest.mock import patch

import pytest

from app.review.diff_parser import parse_patch

from app.review.graph import (
    validate_findings,
    run_pr_review
)


MOCK_PATCH = (
    "@@ -10,2 +10,3 @@\n"
    " def authenticate(token):\n"
    "-    return False\n"
    "+    validate(token)\n"
    "+    return True"
)


MOCK_FINDING = {
    "file_path": "auth.py",
    "side": "RIGHT",
    "line": 11,
    "severity": "medium",
    "category": "reliability",
    "title": "Validation errors need handling",
    "description": (
        "The validation operation may raise "
        "an exception."
    ),
    "evidence": "validate(token)",
    "recommendation": (
        "Handle expected validation exceptions."
    )
}


MOCK_FILE = {
    "file_path": "auth.py",
    "changed_lines": parse_patch(MOCK_PATCH)
}


def mock_pull_request(include_patch=True):

    return {
        "number": 1,
        "title": "Update authentication",
        "body": "Example PR",
        "url": "https://github.com/example/repo/pull/1",
        "base_sha": "base123",
        "head_sha": "head456",
        "changed_files": 1,
        "fetched_files": 1,
        "files": [
            {
                "filename": "auth.py",
                "status": "modified",
                "additions": 2,
                "deletions": 1,
                "patch": (
                    MOCK_PATCH
                    if include_patch
                    else None
                )
            }
        ]
    }


def test_parse_added_and_removed_lines():

    changes = parse_patch(MOCK_PATCH)

    assert len(changes) == 3

    assert changes[0]["side"] == "LEFT"

    assert changes[0]["line"] == 11

    assert changes[1]["side"] == "RIGHT"

    assert changes[1]["line"] == 11

    assert changes[2]["line"] == 12


def test_parse_multiple_hunks():

    diff = (
        "@@ -1 +1 @@\n"
        "-old\n"
        "+new\n"
        "@@ -20 +20 @@\n"
        "-before\n"
        "+after"
    )

    changes = parse_patch(diff)

    assert len(changes) == 4

    assert changes[-1]["line"] == 20

    assert changes[-1]["content"] == "after"


def test_reject_incomplete_patch():

    diff = (
        "@@ -1,2 +1,2 @@\n"
        "-old\n"
        "+new"
    )

    with pytest.raises(ValueError):

        parse_patch(diff)


def test_valid_review_finding():

    findings, rejected = validate_findings(
        [MOCK_FINDING],
        [MOCK_FILE]
    )

    assert len(findings) == 1

    assert rejected == 0

    assert findings[0]["line"] == 11


def test_reject_invalid_line_number():

    invalid = {
        **MOCK_FINDING,
        "line": 999
    }

    findings, rejected = validate_findings(
        [invalid],
        [MOCK_FILE]
    )

    assert findings == []

    assert rejected == 1


def test_reject_incorrect_evidence():

    invalid = {
        **MOCK_FINDING,
        "evidence": "invented source code"
    }

    findings, rejected = validate_findings(
        [invalid],
        [MOCK_FILE]
    )

    assert findings == []

    assert rejected == 1


@patch("app.review.graph.generate_response")
@patch("app.review.graph.get_pull_request")
def test_complete_review_workflow(
    mock_fetch,
    mock_generate
):

    mock_fetch.return_value = (
        mock_pull_request()
    )

    mock_generate.return_value = {
        "answer": json.dumps({
            "findings": [MOCK_FINDING]
        }),
        "model": "mock-model",
        "total_tokens": 100
    }

    result = run_pr_review(
        "owner",
        "repo",
        1,
        use_rag=False
    )

    assert result["status"] == "success"

    assert result["summary"][
        "total_findings"
    ] == 1

    assert result["summary"]["medium"] == 1

    assert result["coverage"][
        "coverage_percent"
    ] == 100.0

    assert result["findings"][0][
        "file_path"
    ] == "auth.py"

    mock_generate.assert_called_once()


@patch("app.review.graph.generate_response")
@patch("app.review.graph.get_pull_request")
def test_no_reviewable_changes(
    mock_fetch,
    mock_generate
):

    mock_fetch.return_value = (
        mock_pull_request(include_patch=False)
    )

    result = run_pr_review(
        "owner",
        "repo",
        1,
        use_rag=False
    )

    assert result["status"] == (
        "no_reviewable_changes"
    )

    assert result["findings"] == []

    assert result["coverage"][
        "reviewed_files"
    ] == 0

    mock_generate.assert_not_called()
