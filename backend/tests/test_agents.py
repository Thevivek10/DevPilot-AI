
import json

from unittest.mock import patch

import pytest

from app.agents.supervisor import (
    parse_plan,
    supervisor_node
)

from app.agents.tools import execute_tool

from app.agents.graph import run_agent_workflow


MOCK_TASKS = [
    {
        "agent": "code_analyst",
        "tool": "hybrid_code_search",
        "query": "Explain authentication"
    },
    {
        "agent": "test_generator",
        "tool": "semantic_code_search",
        "query": "Test authentication"
    }
]


MOCK_SOURCE = {
    "source_id": 1,
    "file_path": "auth.py",
    "start_line": 1,
    "end_line": 10,
    "similarity": 0.9,
    "content": "def authenticate(): pass"
}


def test_parse_valid_plan():

    raw = json.dumps({
        "tasks": MOCK_TASKS
    })

    result = parse_plan(raw)

    assert len(result) == 2

    assert result[0]["agent"] == (
        "code_analyst"
    )


def test_parse_unsupported_agent():

    raw = json.dumps({
        "tasks": [
            {
                "agent": "unknown_agent",
                "tool": "hybrid_code_search",
                "query": "Explain authentication"
            }
        ]
    })

    with pytest.raises(ValueError):

        parse_plan(raw)


def test_reject_duplicate_agents():

    raw = json.dumps({
        "tasks": [
            MOCK_TASKS[0],
            MOCK_TASKS[0]
        ]
    })

    with pytest.raises(ValueError):

        parse_plan(raw)


@patch(
    "app.agents.supervisor.generate_response"
)
def test_supervisor_fallback(mock_generate):

    mock_generate.return_value = {
        "answer": "Invalid JSON response"
    }

    result = supervisor_node({
        "owner": "owner",
        "repo": "repo",
        "request": "Explain authentication"
    })

    assert result["planning_status"] == (
        "fallback"
    )

    assert len(result["tasks"]) == 1

    assert result["tasks"][0]["agent"] == (
        "code_analyst"
    )


def test_reject_unknown_tool():

    with pytest.raises(ValueError):

        execute_tool(
            "unknown_tool",
            "owner",
            "repo",
            "Explain authentication"
        )


@patch("app.agents.tools.retrieve_context")
def test_tool_repository_scope(mock_retrieve):

    mock_retrieve.return_value = [
        MOCK_SOURCE
    ]

    result = execute_tool(
        "semantic_code_search",
        "owner",
        "repo",
        "Explain authentication",
        5
    )

    assert len(result) == 1

    mock_retrieve.assert_called_once_with(
        "owner",
        "repo",
        "Explain authentication",
        5
    )


@patch("app.agents.workers.execute_tool")
@patch("app.agents.workers.generate_response")
@patch("app.agents.supervisor.generate_response")
def test_multi_agent_workflow(
    mock_supervisor,
    mock_worker,
    mock_tool
):

    mock_supervisor.return_value = {
        "answer": json.dumps({
            "tasks": MOCK_TASKS
        }),
        "total_tokens": 100
    }

    mock_worker.side_effect = [
        {
            "answer": "Authentication is defined in [1].",
            "total_tokens": 100
        },
        {
            "answer": "Draft a test for authentication [2].",
            "total_tokens": 120
        }
    ]

    mock_tool.return_value = [
        MOCK_SOURCE
    ]

    result = run_agent_workflow(
        "owner",
        "repo",
        "Explain authentication and generate tests"
    )

    assert result["status"] == "success"

    assert result["agents_used"] == [
        "code_analyst",
        "test_generator"
    ]

    assert len(result["results"]) == 2

    assert result["metrics"]["agent_count"] == 2

    assert mock_tool.call_count == 2

    assert mock_worker.call_count == 2

    assert [
        source["source_id"]
        for source in result["sources"]
    ] == [1, 2]

    assert all(
        item["citations_valid"]
        for item in result["results"]
    )

    assert [
        trace["node"]
        for trace in result["execution_trace"]
    ] == [
        "supervisor",
        "code_analyst",
        "test_generator",
        "finalize"
    ]


@patch("app.agents.workers.execute_tool")
@patch("app.agents.workers.generate_response")
@patch("app.agents.supervisor.generate_response")
def test_agent_without_context(
    mock_supervisor,
    mock_worker,
    mock_tool
):

    mock_supervisor.return_value = {
        "answer": json.dumps({
            "tasks": [MOCK_TASKS[0]]
        })
    }

    mock_tool.return_value = []

    result = run_agent_workflow(
        "owner",
        "repo",
        "Explain unknown functionality"
    )

    assert result["status"] == "no_context"

    assert result["sources"] == []

    mock_worker.assert_not_called()
