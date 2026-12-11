
import json
import re

from pydantic import BaseModel, Field, ValidationError

from app.agents.state import (
    AgentState,
    AgentName,
    ToolName
)

from app.agents.prompts import SUPERVISOR_PROMPT

from app.services.gemini_service import (
    generate_response
)


class PlannedTask(BaseModel):

    agent: AgentName

    tool: ToolName

    query: str = Field(
        min_length=1,
        max_length=500
    )


class ExecutionPlan(BaseModel):

    tasks: list[PlannedTask] = Field(
        min_length=1,
        max_length=4
    )


def parse_plan(raw_response: str):

    cleaned = raw_response.strip()

    # Handle optional Markdown JSON fences.

    match = re.fullmatch(
        r"```(?:json)?\s*(.*?)\s*```",
        cleaned,
        flags=re.DOTALL | re.IGNORECASE
    )

    if match:
        cleaned = match.group(1)

    payload = json.loads(cleaned)

    plan = ExecutionPlan.model_validate(
        payload
    )

    agents = [
        task.agent
        for task in plan.tasks
    ]

    if len(agents) != len(set(agents)):
        raise ValueError("Duplicate agents")

    if any(
        not task.query.strip()
        for task in plan.tasks
    ):
        raise ValueError("Empty tool query")

    return [
        task.model_dump()
        for task in plan.tasks
    ]


def supervisor_node(state: AgentState):

    payload = {
        "repository": (
            f"{state['owner']}/{state['repo']}"
        ),
        "request": state["request"]
    }

    response = generate_response(
        json.dumps(
            payload,
            ensure_ascii=False
        ),
        SUPERVISOR_PROMPT
    )

    try:

        tasks = parse_plan(
            response["answer"]
        )

        planning_status = "planned"

    except (
        ValueError,
        ValidationError
    ):

        # Safe fallback for malformed AI plans.

        tasks = [
            {
                "agent": "code_analyst",
                "tool": "hybrid_code_search",
                "query": state["request"].strip()[:500]
            }
        ]

        planning_status = "fallback"

    return {
        "tasks": tasks,
        "current_task": 0,
        "planning_status": planning_status,
        "planning_tokens": response.get(
            "total_tokens"
        ),
        "results": [],
        "sources": [],
        "execution_trace": [
            {
                "node": "supervisor",
                "status": planning_status,
                "tasks_planned": len(tasks)
            }
        ]
    }
