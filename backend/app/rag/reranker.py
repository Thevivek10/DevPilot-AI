
from functools import lru_cache

from sentence_transformers import CrossEncoder

from app.core.config import RERANKER_MODEL


@lru_cache(maxsize=1)
def get_reranker():

    return CrossEncoder(
        RERANKER_MODEL,
        device="cpu",
        max_length=512
    )


def rerank_candidates(
    question: str,
    candidates: list,
    top_k: int = 5
):

    if not candidates:
        return []

    model = get_reranker()

    pairs = [
        (
            question,
            candidate["file_path"]
            + "\n"
            + candidate["content"]
        )
        for candidate in candidates
    ]

    scores = model.predict(
        pairs,
        batch_size=16,
        show_progress_bar=False
    )

    ranked = []

    for candidate, score in zip(
        candidates,
        scores
    ):

        ranked.append({
            **candidate,
            "rerank_score": float(score)
        })

    ranked.sort(
        key=lambda item: item["rerank_score"],
        reverse=True
    )

    return ranked[:top_k]
