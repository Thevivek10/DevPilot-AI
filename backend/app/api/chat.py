
from typing import Literal

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

from app.rag.pipeline import answer_question

from app.rag.hybrid_retriever import (
    retrieve_hybrid_context
)

from app.rag.advanced_pipeline import (
    answer_advanced_question
)

from app.services.hybrid_search_service import (
    hybrid_search
)

from app.core.config import MAX_HISTORY_TURNS


router = APIRouter(
    prefix="/repositories",
    tags=["AI Code Assistant"]
)


class ConversationTurn(BaseModel):

    question: str = Field(
        min_length=3,
        max_length=2000
    )

    answer: str = Field(
        min_length=1,
        max_length=2000
    )


class ChatRequest(BaseModel):

    question: str = Field(
        min_length=3,
        max_length=2000
    )

    top_k: int = Field(
        default=5,
        ge=1,
        le=10
    )

    retrieval_mode: Literal[
        "semantic",
        "hybrid",
        "advanced"
    ] = "semantic"

    history: list[ConversationTurn] = Field(
        default_factory=list,
        max_length=MAX_HISTORY_TURNS
    )


@router.get("/{owner}/{repo}/hybrid-search")
def search_repository(
    owner: str,
    repo: str,
    query: str = Query(
        ...,
        min_length=2,
        max_length=500
    ),
    limit: int = Query(
        default=5,
        ge=1,
        le=20
    )
):

    results = hybrid_search(
        owner,
        repo,
        query,
        limit
    )

    return {
        "repository": f"{owner}/{repo}",
        "query": query,
        "retrieval_mode": "hybrid",
        "total_results": len(results),
        "results": results
    }


@router.post("/{owner}/{repo}/chat")
def chat_with_repository(
    owner: str,
    repo: str,
    request: ChatRequest
):

    # Advanced RAG

    if request.retrieval_mode == "advanced":

        history = [
            turn.model_dump()
            for turn in request.history
        ]

        return answer_advanced_question(
            owner=owner,
            repo=repo,
            question=request.question,
            top_k=request.top_k,
            history=history
        )

    # Semantic and hybrid RAG

    retriever = None

    if request.retrieval_mode == "hybrid":

        retriever = retrieve_hybrid_context

    result = answer_question(
        owner,
        repo,
        request.question,
        request.top_k,
        retriever=retriever
    )

    result["retrieval_mode"] = (
        request.retrieval_mode
    )

    return result
