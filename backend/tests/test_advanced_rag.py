
from unittest.mock import patch

import pytest

from fastapi import HTTPException

from app.rag.query_rewriter import rewrite_question

from app.rag.reranker import rerank_candidates

from app.rag.advanced_retriever import (
    retrieve_ranked_chunks
)

from app.rag.advanced_pipeline import (
    answer_advanced_question
)

from evaluation.retrieval_metrics import (
    calculate_metrics,
    chunk_key
)


CHUNK_A = {
    "file_path": "auth.py",
    "start_line": 1,
    "end_line": 10,
    "content": "def authenticate(): pass",
    "similarity": 0.9
}


CHUNK_B = {
    "file_path": "database.py",
    "start_line": 1,
    "end_line": 10,
    "content": "def connect(): pass",
    "similarity": 0.7
}


HISTORY = [
    {
        "question": "How does authentication work?",
        "answer": "Authentication uses JWT."
    }
]


@patch("app.rag.query_rewriter.generate_response")
def test_query_rewriting(mock_generate):

    mock_generate.return_value = {
        "answer": "How does JWT authentication fail?",
        "total_tokens": 100
    }

    result = rewrite_question(
        "What happens if it fails?",
        HISTORY
    )

    assert result["status"] == "rewritten"
    assert "JWT" in result["query"]

    assert "authentication" in (
        mock_generate.call_args.args[0]
    )


@patch("app.rag.query_rewriter.generate_response")
def test_rewrite_fallback(mock_generate):

    mock_generate.side_effect = HTTPException(
        status_code=503,
        detail="Gemini unavailable"
    )

    result = rewrite_question(
        "Explain authentication"
    )

    assert result["status"] == "fallback"

    assert result["query"] == (
        "Explain authentication"
    )


@patch("app.rag.reranker.get_reranker")
def test_reranking(mock_model):

    mock_model.return_value.predict.return_value = [
        1.5,
        8.2
    ]

    results = rerank_candidates(
        "Explain database connectivity",
        [CHUNK_A, CHUNK_B],
        top_k=1
    )

    assert len(results) == 1

    assert results[0]["file_path"] == (
        "database.py"
    )

    assert results[0]["rerank_score"] == 8.2


@patch(
    "app.rag.advanced_retriever.rerank_candidates"
)
@patch(
    "app.rag.advanced_retriever.hybrid_search"
)
def test_advanced_retrieval(
    mock_search,
    mock_rerank
):

    mock_search.return_value = [
        CHUNK_A,
        CHUNK_B
    ]

    mock_rerank.return_value = [
        CHUNK_A
    ]

    result = retrieve_ranked_chunks(
        "owner",
        "repo",
        "Explain authentication",
        top_k=1
    )

    assert len(result) == 1

    assert (
        mock_search.call_args.kwargs["limit"] >= 20
    )

    mock_rerank.assert_called_once()


@patch("app.rag.advanced_pipeline.answer_question")
@patch("app.rag.advanced_pipeline.rewrite_question")
def test_conversation_memory(
    mock_rewrite,
    mock_answer
):

    mock_rewrite.return_value = {
        "query": "Explain JWT authentication failures",
        "status": "rewritten"
    }

    mock_answer.return_value = {
        "answer": "Invalid JWT tokens are rejected.",
        "status": "success",
        "metrics": {}
    }

    result = answer_advanced_question(
        "owner",
        "repo",
        "What happens if it fails?",
        history=HISTORY * 3
    )

    assert result["retrieval_mode"] == "advanced"

    assert len(result["history"]) == 3

    assert result["history"][-1]["question"] == (
        "What happens if it fails?"
    )

    assert "JWT" in result["rewritten_query"]


@patch("app.rag.advanced_pipeline.answer_question")
@patch("app.rag.advanced_pipeline.rewrite_question")
def test_no_context_memory(
    mock_rewrite,
    mock_answer
):

    mock_rewrite.return_value = {
        "query": "Unknown feature",
        "status": "rewritten"
    }

    mock_answer.return_value = {
        "answer": "No context found.",
        "status": "no_context"
    }

    result = answer_advanced_question(
        "owner",
        "repo",
        "Unknown feature",
        history=HISTORY
    )

    assert result["history"] == HISTORY

    assert result["status"] == "no_context"


def test_retrieval_metrics():

    relevant = {
        chunk_key(CHUNK_A)
    }

    result = calculate_metrics(
        retrieved=[CHUNK_B, CHUNK_A],
        relevant=relevant,
        k=2
    )

    assert result["precision_at_k"] == (
        pytest.approx(0.5)
    )

    assert result["recall_at_k"] == 1.0

    assert result["reciprocal_rank"] == 0.5


def test_empty_retrieval_metrics():

    result = calculate_metrics(
        retrieved=[],
        relevant={chunk_key(CHUNK_A)},
        k=5
    )

    assert result["precision_at_k"] == 0

    assert result["recall_at_k"] == 0

    assert result["reciprocal_rank"] == 0
