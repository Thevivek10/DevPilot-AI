
from statistics import mean
from time import perf_counter

from sqlalchemy import text

from app.database.session import SessionLocal

from app.services.indexing_service import (
    search_code
)

from app.services.hybrid_search_service import (
    hybrid_search
)

from app.rag.advanced_retriever import (
    retrieve_ranked_chunks
)

from evaluation.retrieval_metrics import (
    calculate_metrics,
    chunk_key
)


OWNER = "pallets"

REPO = "flask"

TOP_K = 5


DATASET = [
    {
        "question": "How does Flask dispatch a request?",
        "anchor": "def dispatch_request("
    },
    {
        "question": "Explain full_dispatch_request.",
        "anchor": "def full_dispatch_request("
    },
    {
        "question": "How does Flask handle exceptions?",
        "anchor": "def handle_exception("
    },
    {
        "question": "How does Flask preprocess requests?",
        "anchor": "def preprocess_request("
    },
    {
        "question": "Explain how Flask finalizes requests.",
        "anchor": "def finalize_request("
    }
]


def get_relevant_chunks(anchor: str):

    statement = text("""
        SELECT
            c.file_path,
            c.start_line,
            c.end_line
        FROM code_chunks c
        JOIN repositories r
            ON r.id = c.repository_id
        WHERE r.owner = :owner
            AND r.name = :repo
            AND c.file_path = :file_path
            AND strpos(c.content, :anchor) > 0
    """)

    with SessionLocal() as db:

        rows = db.execute(
            statement,
            {
                "owner": OWNER,
                "repo": REPO,
                "file_path": "src/flask/app.py",
                "anchor": anchor
            }
        ).mappings().all()

    return {
        chunk_key(dict(row))
        for row in rows
    }


def run_benchmark():

    strategies = {
        "semantic": search_code,
        "hybrid": hybrid_search,
        "reranked": retrieve_ranked_chunks
    }

    dataset = []

    for item in DATASET:

        relevant = get_relevant_chunks(
            item["anchor"]
        )

        if not relevant:
            print(
                "Skipping missing label:",
                item["anchor"]
            )
            continue

        dataset.append({
            **item,
            "relevant": relevant
        })

    if not dataset:
        print(
            "No benchmark labels found. "
            "Index src/flask/app.py first."
        )
        return

    # Warm up embedding and reranking models

    for strategy in strategies.values():

        strategy(
            OWNER,
            REPO,
            dataset[0]["question"],
            TOP_K
        )

    print("\nQuestions:", len(dataset))

    for name, strategy in strategies.items():

        measurements = []

        for item in dataset:

            started_at = perf_counter()

            results = strategy(
                OWNER,
                REPO,
                item["question"],
                TOP_K
            )

            latency_ms = (
                perf_counter() - started_at
            ) * 1000

            metrics = calculate_metrics(
                retrieved=results,
                relevant=item["relevant"],
                k=TOP_K
            )

            metrics["latency_ms"] = latency_ms

            measurements.append(metrics)

        print(f"\nStrategy: {name}")

        print(
            "Precision@5:",
            round(mean(
                m["precision_at_k"]
                for m in measurements
            ), 4)
        )

        print(
            "Recall@5:",
            round(mean(
                m["recall_at_k"]
                for m in measurements
            ), 4)
        )

        print(
            "MRR@5:",
            round(mean(
                m["reciprocal_rank"]
                for m in measurements
            ), 4)
        )

        print(
            "Mean latency (ms):",
            round(mean(
                m["latency_ms"]
                for m in measurements
            ), 2)
        )


if __name__ == "__main__":

    run_benchmark()
