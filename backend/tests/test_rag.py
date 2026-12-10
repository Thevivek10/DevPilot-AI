
from unittest.mock import patch

from app.rag.prompts import build_prompt
from app.rag.pipeline import answer_question
from app.rag.retriever import retrieve_context


MOCK_CONTEXT = [
    {
        "source_id": 1,
        "file_path": "auth.py",
        "start_line": 1,
        "end_line": 10,
        "similarity": 0.92,
        "content": "def authenticate(): pass"
    }
]


MOCK_RESPONSE = {
    "answer": "Authentication is defined in [1].",
    "model": "mock-model",
    "input_tokens": 100,
    "output_tokens": 20,
    "total_tokens": 120
}


def test_prompt_builder():

    prompt = build_prompt(
        "Explain authentication",
        MOCK_CONTEXT
    )

    assert "auth.py" in prompt
    assert "Explain authentication" in prompt


@patch("app.rag.pipeline.retrieve_context")
@patch("app.rag.pipeline.generate_response")
def test_rag_pipeline(
    mock_generate,
    mock_retrieve
):

    mock_retrieve.return_value = MOCK_CONTEXT

    mock_generate.return_value = MOCK_RESPONSE

    result = answer_question(
        "test-owner",
        "test-repo",
        "Explain authentication"
    )

    assert result["status"] == "success"
    assert result["citations_valid"] is True
    assert len(result["sources"]) == 1

    mock_generate.assert_called_once()


@patch("app.rag.pipeline.retrieve_context")
@patch("app.rag.pipeline.generate_response")
def test_no_context(
    mock_generate,
    mock_retrieve
):

    mock_retrieve.return_value = []

    result = answer_question(
        "test-owner",
        "test-repo",
        "Explain authentication"
    )

    assert result["status"] == "no_context"
    assert result["sources"] == []

    mock_generate.assert_not_called()


@patch("app.rag.pipeline.retrieve_context")
@patch("app.rag.pipeline.generate_response")
def test_invalid_citation(
    mock_generate,
    mock_retrieve
):

    mock_retrieve.return_value = MOCK_CONTEXT

    mock_generate.return_value = {
        **MOCK_RESPONSE,
        "answer": "Authentication is defined in [99]."
    }

    result = answer_question(
        "test-owner",
        "test-repo",
        "Explain authentication"
    )

    assert result["citations_valid"] is False


@patch("app.rag.retriever.search_code")
def test_context_limit(mock_search):

    mock_search.return_value = [
        {
            "file_path": "large.py",
            "start_line": 1,
            "end_line": 10,
            "similarity": 0.9,
            "content": "x" * 20000
        }
    ]

    result = retrieve_context(
        "test-owner",
        "test-repo",
        "Explain authentication"
    )

    assert result == []
