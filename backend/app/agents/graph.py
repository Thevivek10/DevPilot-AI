
from time import perf_counter

from langgraph.graph import (
    StateGraph,
    START,
    END
)

from app.agents.state import AgentState

from app.agents.supervisor import (
    supervisor_node
)

from app.agents.workers import (
    code_analyst_node,
    code_reviewer_node,
    test_generator_node,
    documentation_agent_node
)


def route_next_agent(state: AgentState):

    index = state["current_task"]

    tasks = state["tasks"]

    if index >= len(tasks):
        return "finalize"

    return tasks[index]["agent"]


def finalize_node(state: AgentState):

    sections = []

    for result in state["results"]:

        title = (
            result["agent"]
            .replace("_", " ")
            .title()
        )

        sections.append(
            f"## {title}\n\n"
            f"{result['answer']}"
        )

    successful = sum(
        result["status"] == "success"
        for result in state["results"]
    )

    if successful == 0:

        status = "no_context"

    elif successful < len(state["results"]):

        status = "partial"

    else:

        status = "success"

    return {
        "final_answer": "\n\n".join(sections),
        "status": status,
        "execution_trace": (
            state["execution_trace"] + [
                {
                    "node": "finalize",
                    "status": status,
                    "agents_completed": len(
                        state["results"]
                    )
                }
            ]
        )
    }


def build_agent_graph():

    workflow = StateGraph(AgentState)

    # Register all workflow nodes.

    workflow.add_node(
        "supervisor",
        supervisor_node
    )

    workflow.add_node(
        "code_analyst",
        code_analyst_node
    )

    workflow.add_node(
        "code_reviewer",
        code_reviewer_node
    )

    workflow.add_node(
        "test_generator",
        test_generator_node
    )

    workflow.add_node(
        "documentation_agent",
        documentation_agent_node
    )

    workflow.add_node(
        "finalize",
        finalize_node
    )

    # Set the workflow entry point.

    workflow.add_edge(
        START,
        "supervisor"
    )

    # Define valid routing destinations.

    destinations = {
        "code_analyst": "code_analyst",
        "code_reviewer": "code_reviewer",
        "test_generator": "test_generator",
        "documentation_agent": "documentation_agent",
        "finalize": "finalize"
    }

    # Supervisor selects the first agent.

    workflow.add_conditional_edges(
        "supervisor",
        route_next_agent,
        destinations
    )

    # After each agent, execute the next task
    # or finalize if all tasks are complete.

    for agent_name in [
        "code_analyst",
        "code_reviewer",
        "test_generator",
        "documentation_agent"
    ]:

        workflow.add_conditional_edges(
            agent_name,
            route_next_agent,
            destinations
        )

    workflow.add_edge(
        "finalize",
        END
    )

    return workflow.compile()


agent_graph = build_agent_graph()


def run_agent_workflow(
    owner: str,
    repo: str,
    request: str,
    top_k: int = 5
):

    started_at = perf_counter()

    result = agent_graph.invoke(
        {
            "owner": owner,
            "repo": repo,
            "request": request,
            "top_k": top_k
        },
        config={
            "recursion_limit": 20
        }
    )

    return {
        "repository": f"{owner}/{repo}",
        "request": request,
        "status": result["status"],
        "planning_status": result[
            "planning_status"
        ],
        "agents_used": [
            item["agent"]
            for item in result["results"]
        ],
        "tasks": result["tasks"],
        "answer": result["final_answer"],
        "results": result["results"],
        "sources": result["sources"],
        "execution_trace": result[
            "execution_trace"
        ],
        "metrics": {
            "total_latency_ms": round(
                (perf_counter() - started_at)
                * 1000,
                2
            ),
            "agent_count": len(
                result["results"]
            ),
            "planning_tokens": result.get(
                "planning_tokens"
            )
        }
    }
