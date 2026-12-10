
from langchain_core.runnables import RunnableLambda

from app.services.hybrid_search_service import (
    hybrid_search
)

from app.rag.retriever import pack_context


def retrieve_candidates(request: dict):

    return hybrid_search(
        owner=request["owner"],
        repo=request["repo"],
        query=request["question"],
        limit=request["top_k"]
    )


# LangChain Expression Language (LCEL)

retrieval_chain = (
    RunnableLambda(retrieve_candidates)
    |
    RunnableLambda(pack_context)
)


def retrieve_hybrid_context(
    owner: str,
    repo: str,
    question: str,
    top_k: int = 5
):

    return retrieval_chain.invoke({
        "owner": owner,
        "repo": repo,
        "question": question,
        "top_k": top_k
    })
