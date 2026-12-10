
from time import perf_counter

from app.core.config import (
    MAX_HISTORY_TURNS,
    MAX_HISTORY_ANSWER_CHARS
)

from app.rag.query_rewriter import rewrite_question

from app.rag.advanced_retriever import (
    retrieve_advanced_context
)

from app.rag.pipeline import answer_question


def answer_advanced_question(
    owner: str,
    repo: str,
    question: str,
    top_k: int = 5,
    history=None
):

    started_at = perf_counter()

    history = (history or [])[-MAX_HISTORY_TURNS:]

    # Step 1: Rewrite the question

    rewrite_started_at = perf_counter()

    rewrite = rewrite_question(
        question,
        history
    )

    rewrite_ms = round(
        (perf_counter() - rewrite_started_at) * 1000,
        2
    )

    rewritten_query = rewrite["query"]

    # Step 2: Create a retrieval strategy

    def advanced_retriever(
        current_owner,
        current_repo,
        current_question,
        current_top_k
    ):

        return retrieve_advanced_context(
            current_owner,
            current_repo,
            rewritten_query,
            current_top_k
        )

    # Step 3: Generate an answer using the
    # original and rewritten question

    resolved_question = (
        f"Original question: {question}\n"
        f"Standalone interpretation: {rewritten_query}"
    )

    result = answer_question(
        owner,
        repo,
        resolved_question,
        top_k,
        retriever=advanced_retriever
    )

    # Step 4: Restore the original question

    result["question"] = question

    result["rewritten_query"] = rewritten_query

    result["rewrite_status"] = rewrite["status"]

    result["retrieval_mode"] = "advanced"

    # Step 5: Update conversation memory

    updated_history = list(history)

    if result["status"] == "success":

        updated_history.append({
            "question": question,
            "answer": result["answer"][
                :MAX_HISTORY_ANSWER_CHARS
            ]
        })

    result["history"] = updated_history[
        -MAX_HISTORY_TURNS:
    ]

    # Step 6: Collect additional metrics

    metrics = result.setdefault("metrics", {})

    metrics["rewrite_ms"] = rewrite_ms

    metrics["rewrite_tokens"] = rewrite.get(
        "total_tokens"
    )

    metrics["total_latency_ms"] = round(
        (perf_counter() - started_at) * 1000,
        2
    )

    return result
