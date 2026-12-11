
import json

from unittest.mock import patch

import pytest

from app.testing.analyzer import analyze_source

from app.testing.graph import (
    validate_generated_tests,
    generate_tests
)


SOURCE = """
def add(a, b):
    return a + b
"""


TEST_CODE = """
from target_module import add

def test_add():
    assert add(2, 3) == 5
"""


def test_source_analysis():

    result = analyze_source(SOURCE)

    assert len(result["functions"]) == 1

    assert result["functions"][0]["name"] == "add"

    assert result["functions"][0]["parameters"] == [
        "a", "b"
    ]


def test_invalid_python_source():

    with pytest.raises(SyntaxError):

        analyze_source("def broken(:")


def test_validate_generated_tests():

    result = validate_generated_tests(TEST_CODE)

    assert result == ["test_add"]


def test_reject_missing_target_import():

    code = """
def test_example():
    assert True
"""

    with pytest.raises(ValueError):

        validate_generated_tests(code)


def test_reject_duplicate_test_names():

    code = TEST_CODE + """
def test_add():
    assert add(1, 1) == 2
"""

    with pytest.raises(ValueError):

        validate_generated_tests(code)


@patch("app.testing.graph.generate_response")
def test_generation_workflow(mock_generate):

    mock_generate.return_value = {
        "answer": json.dumps({
            "test_code": TEST_CODE
        }),
        "model": "mock-model",
        "total_tokens": 150
    }

    result = generate_tests(
        "calculator.py",
        SOURCE,
        max_tests=5
    )

    assert result["status"] == "generated"

    assert result["execution_status"] == (
        "not_executed"
    )

    assert result["generated_test_count"] == 1

    assert result["source_code"] == SOURCE

    assert len(result["source_sha256"]) == 64

    mock_generate.assert_called_once()
