
import json
import re

from time import perf_counter

from app.agents.state import AgentState

from app.agents.prompts import (
    AGENT_PROMPTS,
    COMMON_RULES
)

from app.agents.tools import execute_tool

from app.services.gemini_service import (
    generate_response
)


def execute_agent(
    state: AgentState,
    agent_name: str
):

    task = state["tasks"][
        state["current_task"]
    ]

    if task["agent"] != agent_name:
        raise ValueError("Agent routing mismatch")

    started_at = perf_counter()

    # Step 1: Retrieve source code.

    retrieval_start = perf_counter()

    retrieved = execute_tool(
        tool_name=task["tool"],
        owner=state["owner"],
        repo=state["repo"],
        query=task["query"],
        top_k=state["top_k"]
    )

    retrieval_ms = round(
        (perf_counter() - retrieval_start) * 1000,
        2
    )

    # Step 2: Assign globally unique source IDs.

    context = []

    source_offset = len(state["sources"])

    for index, source in enumerate(
        retrieved,
        start=1
    ):

        context.append({
            **source,
            "source_id": source_offset + index
        })

    generation_ms = 0.0
    token_usage = None
    citations_valid = False

    # Step 3: Generate agent response.

    if not context:

        answer = (
            "No indexed source code was retrieved "
            "for this task."
        )

        status = "no_context"

    else:

        payload = {
            "developer_request": state["request"],
            "assigned_task": task["query"],
            "sources": context
        }

        prompt = json.dumps(
            payload,
            ensure_ascii=False
        )

        system_prompt = (
            AGENT_PROMPTS[agent_name]
            + "\n"
            + COMMON_RULES
        )

        generation_start = perf_counter()

        response = generate_response(
            prompt,
            system_prompt
        )

        generation_ms = round(
            (perf_counter() - generation_start)
            * 1000,
            2
        )

        answer = response["answer"]

        token_usage = response.get(
            "total_tokens"
        )

        status = "success"

        # Step 4: Validate citation identifiers.

        available_ids = {
            source["source_id"]
            for source in context
        }

        cited_ids = {
            int(value)
            for value in re.findall(
                r"\[(\d+)\]",
                answer
            )
        }

        citations_valid = (
            bool(cited_ids)
            and cited_ids.issubset(available_ids)
        )

    # Step 5: Prepare source metadata.
    # Do not include raw code in the API sources.

    references = []

    for source in context:

        reference = {
            key: value
            for key, value in source.items()
            if key != "content"
        }

        reference["agent"] = agent_name

        references.append(reference)

    # Step 6: Build the agent result.

    result = {
        "agent": agent_name,
        "tool": task["tool"],
        "query": task["query"],
        "answer": answer,
        "status": status,
        "citations_valid": citations_valid,
        "source_ids": [
            source["source_id"]
            for source in context
        ],
        "metrics": {
            "retrieval_ms": retrieval_ms,
            "generation_ms": generation_ms,
            "total_tokens": token_usage
        }
    }

    trace = {
        "node": agent_name,
        "tool": task["tool"],
        "status": status,
        "retrieved_chunks": len(context),
        "latency_ms": round(
            (perf_counter() - started_at) * 1000,
            2
        )
    }

    # Step 7: Return updated graph state.

    return {
        "current_task": (
            state["current_task"] + 1
        ),
        "results": state["results"] + [result],
        "sources": state["sources"] + references,
        "execution_trace": (
            state["execution_trace"] + [trace]
        )
    }


def code_analyst_node(state: AgentState):

    return execute_agent(
        state,
        "code_analyst"
    )


def code_reviewer_node(state: AgentState):

    return execute_agent(
        state,
        "code_reviewer"
    )


def test_generator_node(state: AgentState):

    return execute_agent(
        state,
        "test_generator"
    )


def documentation_agent_node(state: AgentState):

    return execute_agent(
        state,
        "documentation_agent"
    )
