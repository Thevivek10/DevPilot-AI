
from typing import TypedDict, Literal


AgentName = Literal[
    "code_analyst",
    "code_reviewer",
    "test_generator",
    "documentation_agent"
]


ToolName = Literal[
    "semantic_code_search",
    "hybrid_code_search",
    "advanced_code_search"
]


class AgentTask(TypedDict):

    agent: AgentName
    tool: ToolName
    query: str


class AgentState(TypedDict, total=False):

    owner: str
    repo: str

    request: str
    top_k: int

    tasks: list[AgentTask]

    current_task: int

    planning_status: str
    planning_tokens: int | None

    results: list[dict]
    sources: list[dict]

    execution_trace: list[dict]

    final_answer: str
    status: str
