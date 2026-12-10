
import json

from app.services.indexing_service import search_code
from app.core.config import MAX_CONTEXT_CHARS


def pack_context(results):

    context = []

    for result in results:

        source = {
            "source_id": len(context) + 1,
            "file_path": result["file_path"],
            "start_line": result["start_line"],
            "end_line": result["end_line"],
            "similarity": result["similarity"],
            "content": result["content"]
        }

        if "rrf_score" in result:
            source["rrf_score"] = result["rrf_score"]
        if "rerank_score" in result:
            source["rerank_score"] = result["rerank_score"]

        candidate = context + [source]

        serialized = json.dumps(
            candidate,
            ensure_ascii=False
        )

        if len(serialized) > MAX_CONTEXT_CHARS:
            continue

        context.append(source)

    return context


def retrieve_context(
    owner: str,
    repo: str,
    question: str,
    top_k: int = 5
):

    results = search_code(
        owner,
        repo,
        question,
        limit=top_k
    )

    return pack_context(results)
