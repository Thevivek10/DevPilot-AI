
from langchain_core.runnables import RunnableLambda

from app.core.config import RERANK_CANDIDATES

from app.services.hybrid_search_service import (
    hybrid_search
)

from app.rag.reranker import rerank_candidates

from app.rag.retriever import pack_context


def retrieve_ranked_chunks(
    owner: str,
    repo: str,
    question: str,
    top_k: int = 5
):

    candidate_limit = max(
        RERANK_CANDIDATES,
        top_k * 3
    )

    candidates = hybrid_search(
        owner=owner,
        repo=repo,
        query=question,
        limit=candidate_limit
    )

    return rerank_candidates(
        question=question,
        candidates=candidates,
        top_k=top_k
    )


def retrieve_candidates(request: dict):

    return retrieve_ranked_chunks(
        owner=request["owner"],
        repo=request["repo"],
        question=request["question"],
        top_k=request["top_k"]
    )


advanced_retrieval_chain = (
    RunnableLambda(retrieve_candidates)
    |
    RunnableLambda(pack_context)
)


def retrieve_advanced_context(
    owner: str,
    repo: str,
    question: str,
    top_k: int = 5
):

    return advanced_retrieval_chain.invoke({
        "owner": owner,
        "repo": repo,
        "question": question,
        "top_k": top_k
    })
