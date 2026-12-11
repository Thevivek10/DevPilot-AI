
import ast
import hashlib
import json
import re

from time import perf_counter
from typing import TypedDict

from fastapi import HTTPException

from langgraph.graph import StateGraph, START, END

from app.testing.analyzer import analyze_source
from app.testing.prompts import TEST_GENERATION_PROMPT
from app.testing.schemas import GeneratedTests

from app.services.gemini_service import (
    generate_response
)


class TestState(TypedDict, total=False):

    file_path: str
    source_code: str
    max_tests: int

    analysis: dict
    test_code: str
    test_names: list[str]

    model: str
    total_tokens: int | None


def analyze_node(state: TestState):

    try:

        analysis = analyze_source(
            state["source_code"]
        )

    except (SyntaxError, ValueError) as error:

        raise HTTPException(
            status_code=422,
            detail="Invalid Python source code"
        ) from error

    if not analysis["functions"] and not analysis["classes"]:

        raise HTTPException(
            status_code=422,
            detail="No testable functions or classes found"
        )

    return {"analysis": analysis}


def generate_node(state: TestState):

    payload = {
        "file_path": state["file_path"],
        "source_code": state["source_code"],
        "analysis": state["analysis"],
        "max_tests": state["max_tests"]
    }

    response = generate_response(
        json.dumps(payload, ensure_ascii=False),
        TEST_GENERATION_PROMPT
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

        draft = GeneratedTests.model_validate(
            json.loads(raw)
        )

    except ValueError as error:

        raise HTTPException(
            status_code=502,
            detail="AI returned an invalid test artifact"
        ) from error

    return {
        "test_code": draft.test_code,
        "model": response["model"],
        "total_tokens": response.get("total_tokens")
    }


def validate_generated_tests(
    test_code: str,
    max_tests: int = 20
):

    compile(test_code, "test_generated.py", "exec")

    tree = ast.parse(test_code)

    test_names = [
        node.name
        for node in tree.body
        if isinstance(node, ast.FunctionDef)
        and node.name.startswith("test_")
    ]

    if not test_names:

        raise ValueError(
            "No top-level test functions found"
        )

    if len(test_names) > max_tests:

        raise ValueError(
            "Generated test limit exceeded"
        )

    if len(test_names) != len(set(test_names)):

        raise ValueError(
            "Duplicate test names found"
        )

    has_target_import = any(

        (
            isinstance(node, ast.ImportFrom)
            and node.module == "target_module"
            and node.level == 0
        )

        or

        (
            isinstance(node, ast.Import)
            and any(
                alias.name == "target_module"
                for alias in node.names
            )
        )

        for node in tree.body
    )

    if not has_target_import:

        raise ValueError(
            "Tests must import target_module"
        )

    return test_names


def validate_node(state: TestState):

    try:

        test_names = validate_generated_tests(
            state["test_code"],
            state["max_tests"]
        )

    except (SyntaxError, ValueError) as error:

        raise HTTPException(
            status_code=502,
            detail="Generated tests failed structural validation"
        ) from error

    return {"test_names": test_names}


def build_test_graph():

    workflow = StateGraph(TestState)

    workflow.add_node("analyze", analyze_node)

    workflow.add_node("generate", generate_node)

    workflow.add_node("validate", validate_node)

    workflow.add_edge(START, "analyze")
    workflow.add_edge("analyze", "generate")
    workflow.add_edge("generate", "validate")
    workflow.add_edge("validate", END)

    return workflow.compile()


test_graph = build_test_graph()


def generate_tests(
    file_path: str,
    source_code: str,
    max_tests: int = 12
):

    started_at = perf_counter()

    result = test_graph.invoke({
        "file_path": file_path,
        "source_code": source_code,
        "max_tests": max_tests
    })

    source_hash = hashlib.sha256(
        source_code.encode("utf-8")
    ).hexdigest()

    return {
        "file_path": file_path,
        "status": "generated",
        "execution_status": "not_executed",
        "model": result["model"],
        "analysis": result["analysis"],
        "source_code": source_code,
        "source_sha256": source_hash,
        "test_code": result["test_code"],
        "test_names": result["test_names"],
        "generated_test_count": len(
            result["test_names"]
        ),
        "metrics": {
            "total_tokens": result.get("total_tokens"),
            "latency_ms": round(
                (perf_counter() - started_at) * 1000,
                2
            )
        }
    }
