
import math
import pytest

from app.rag.embeddings import (
    generate_embedding,
    generate_embeddings
)


def test_embedding_dimension():
    embedding = generate_embedding(
        "User authentication"
    )

    assert len(embedding) == 384


def test_embedding_normalization():
    embedding = generate_embedding(
        "REST API development"
    )

    magnitude = math.sqrt(
        sum(value ** 2 for value in embedding)
    )

    assert magnitude == pytest.approx(
        1.0,
        abs=0.001
    )


def test_batch_embeddings():
    embeddings = generate_embeddings([
        "Authentication",
        "Database connection",
        "HTTP request"
    ])

    assert len(embeddings) == 3

    assert all(
        len(vector) == 384
        for vector in embeddings
    )


def test_empty_batch():
    assert generate_embeddings([]) == []
