
def chunk_key(chunk: dict):

    return (
        chunk["file_path"],
        chunk["start_line"],
        chunk["end_line"]
    )


def calculate_metrics(
    retrieved: list,
    relevant: set,
    k: int = 5
):

    if k <= 0:
        raise ValueError("K must be positive")

    results = retrieved[:k]

    hits = set()

    reciprocal_rank = 0.0

    for rank, chunk in enumerate(
        results,
        start=1
    ):

        key = chunk_key(chunk)

        if key in relevant:

            hits.add(key)

            if reciprocal_rank == 0:
                reciprocal_rank = 1 / rank

    precision = len(hits) / k

    recall = (
        len(hits) / len(relevant)
        if relevant else 0.0
    )

    return {
        "precision_at_k": precision,
        "recall_at_k": recall,
        "reciprocal_rank": reciprocal_rank
    }
