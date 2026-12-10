
from unittest.mock import patch

from app.services.hybrid_search_service import (
    extract_keywords,
    reciprocal_rank_fusion
)

from app.rag.hybrid_retriever import (
    retrieve_hybrid_context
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
    "content": "def connect_db(): pass",
    "similarity": 0.7
}


def test_keyword_extraction():

    keywords = extract_keywords(
        "How does dispatch_request work?"
    )

    assert "dispatch_request" in keywords
    assert "how" not in keywords
    assert "does" not in keywords


def test_rrf_combines_rankings():

    semantic = [CHUNK_B, CHUNK_A]
    keyword = [CHUNK_A]

    results = reciprocal_rank_fusion(
        semantic,
        keyword
    )

    assert results[0]["file_path"] == "auth.py"
    assert len(results) == 2


def test_rrf_removes_duplicates():

    results = reciprocal_rank_fusion(
        [CHUNK_A],
        [CHUNK_A]
    )

    assert len(results) == 1
    assert results[0]["rrf_score"] > 0


def test_rrf_empty_results():

    results = reciprocal_rank_fusion(
        [],
        []
    )

    assert results == []


@patch(
    "app.rag.hybrid_retriever.hybrid_search"
)
def test_langchain_retriever(mock_search):

    mock_search.return_value = [
        {
            **CHUNK_A,
            "rrf_score": 0.032
        }
    ]

    context = retrieve_hybrid_context(
        "test-owner",
        "test-repo",
        "Explain authentication"
    )

    assert len(context) == 1
    assert context[0]["source_id"] == 1
    assert context[0]["file_path"] == "auth.py"
    assert context[0]["rrf_score"] == 0.032

    mock_search.assert_called_once()
