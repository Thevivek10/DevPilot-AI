
import pytest

from app.rag.chunking import chunk_code


def test_chunk_creation():
    content = "\n".join(
        f"Line {i}" for i in range(1, 101)
    )

    chunks = chunk_code(content, "test.py")

    assert len(chunks) == 3


def test_chunk_overlap():
    content = "\n".join(
        f"Line {i}" for i in range(1, 101)
    )

    chunks = chunk_code(content, "test.py")

    assert chunks[0]["start_line"] == 1
    assert chunks[0]["end_line"] == 50
    assert chunks[1]["start_line"] == 41
    assert chunks[1]["end_line"] == 90


def test_empty_content():
    assert chunk_code("", "test.py") == []


def test_small_file():
    chunks = chunk_code("print('Hello')", "test.py")

    assert len(chunks) == 1
    assert chunks[0]["start_line"] == 1
    assert chunks[0]["end_line"] == 1


def test_invalid_overlap():
    with pytest.raises(ValueError):
        chunk_code(
            "Hello",
            "test.py",
            chunk_size=10,
            overlap=10
        )
