
from langchain_core.tools import tool

from app.rag.retriever import (
    retrieve_context
)

from app.rag.hybrid_retriever import (
    retrieve_hybrid_context
)

from app.rag.advanced_retriever import (
    retrieve_advanced_context
)


@tool
def semantic_code_search(
    owner: str,
    repo: str,
    query: str,
    top_k: int = 5
) -> list[dict]:
    """Retrieve repository code using semantic search."""

    return retrieve_context(
        owner,
        repo,
        query,
        top_k
    )


@tool
def hybrid_code_search(
    owner: str,
    repo: str,
    query: str,
    top_k: int = 5
) -> list[dict]:
    """Retrieve repository code using hybrid search."""

    return retrieve_hybrid_context(
        owner,
        repo,
        query,
        top_k
    )


@tool
def advanced_code_search(
    owner: str,
    repo: str,
    query: str,
    top_k: int = 5
) -> list[dict]:
    """Retrieve repository code with reranking."""

    return retrieve_advanced_context(
        owner,
        repo,
        query,
        top_k
    )


TOOLS = {
    item.name: item
    for item in [
        semantic_code_search,
        hybrid_code_search,
        advanced_code_search
    ]
}


def execute_tool(
    tool_name: str,
    owner: str,
    repo: str,
    query: str,
    top_k: int = 5
):

    # Only explicitly registered tools are allowed.

    if tool_name not in TOOLS:
        raise ValueError("Unsupported tool")

    if not 1 <= top_k <= 10:
        raise ValueError("Invalid top_k")

    query = query.strip()

    if not query or len(query) > 500:
        raise ValueError("Invalid search query")

    return TOOLS[tool_name].invoke({
        "owner": owner,
        "repo": repo,
        "query": query,
        "top_k": top_k
    })
