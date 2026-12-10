
import re
from time import perf_counter

from app.rag.retriever import retrieve_context

from app.rag.prompts import (
    SYSTEM_PROMPT,
    build_prompt
)

from app.services.gemini_service import (
    generate_response
)


def answer_question(
    owner: str,
    repo: str,
    question: str,
    top_k: int = 5,
    *,
    retriever=None
):

    start_time = perf_counter()

    # Select the retrieval strategy

    selected_retriever = (
        retriever or retrieve_context
    )

    # Step 1: Retrieve relevant source code

    context = selected_retriever(
        owner,
        repo,
        question,
        top_k
    )

    retrieval_ms = round(
        (perf_counter() - start_time) * 1000,
        2
    )

    # Step 2: Handle missing context

    if not context:

        return {
            "repository": f"{owner}/{repo}",
            "question": question,
            "answer": (
                "No usable source code context was found. "
                "Please index relevant repository files first."
            ),
            "sources": [],
            "status": "no_context"
        }

    # Step 3: Build contextual prompt

    prompt = build_prompt(
        question,
        context
    )

    # Step 4: Generate AI response

    generation_start = perf_counter()

    response = generate_response(
        prompt,
        SYSTEM_PROMPT
    )

    generation_ms = round(
        (perf_counter() - generation_start) * 1000,
        2
    )

    answer = response["answer"]

    # Step 5: Validate citation IDs

    valid_ids = {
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
        and cited_ids.issubset(valid_ids)
    )

    # Step 6: Prepare source references

    sources = []

    for source in context:

        reference = {
            "source_id": source["source_id"],
            "file_path": source["file_path"],
            "start_line": source["start_line"],
            "end_line": source["end_line"],
            "similarity": source["similarity"]
        }

        if "rrf_score" in source:
            reference["rrf_score"] = source["rrf_score"]
        if "rerank_score" in source:
            reference["rerank_score"] = source["rerank_score"]
        sources.append(reference)

    # Step 7: Return answer and metrics

    return {
        "repository": f"{owner}/{repo}",
        "question": question,
        "answer": answer,
        "model": response["model"],
        "sources": sources,
        "citations_valid": citations_valid,
        "status": "success",
        "metrics": {
            "retrieval_ms": retrieval_ms,
            "generation_ms": generation_ms,
            "total_latency_ms": round(
                (perf_counter() - start_time) * 1000,
                2
            ),
            "retrieved_chunks": len(context),
            "input_tokens": response["input_tokens"],
            "output_tokens": response["output_tokens"],
            "total_tokens": response["total_tokens"]
        }
    }
