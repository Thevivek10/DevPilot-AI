
import json
import re

from collections import defaultdict
from sqlalchemy import text

from app.database.session import SessionLocal
from app.rag.embeddings import generate_embedding


STOP_WORDS = {
    "how", "does", "the", "is", "a", "an",
    "what", "where", "why", "can", "you",
    "in", "of", "to", "for", "and", "with",
    "explain", "me", "about", "this"
}


def extract_keywords(query: str):

    words = re.findall(
        r"[A-Za-z0-9_]+",
        query.lower()
    )

    keywords = [
        word for word in words
        if word not in STOP_WORDS
        and len(word) >= 2
    ]

    # Remove duplicates while preserving order
    return list(dict.fromkeys(keywords))[:20]


def reciprocal_rank_fusion(
    semantic_results,
    keyword_results,
    limit=5,
    k=60
):

    scores = defaultdict(float)
    documents = {}

    for results in [
        semantic_results,
        keyword_results
    ]:

        seen = set()

        for rank, result in enumerate(
            results, start=1
        ):

            key = (
                result["file_path"],
                result["start_line"],
                result["end_line"]
            )

            if key in seen:
                continue

            seen.add(key)

            scores[key] += 1 / (k + rank)

            documents[key] = dict(result)

    ranked_keys = sorted(
        scores,
        key=lambda key: (-scores[key], key)
    )

    return [
        {
            **documents[key],
            "rrf_score": round(scores[key], 6)
        }
        for key in ranked_keys[:limit]
    ]


def hybrid_search(
    owner: str,
    repo: str,
    query: str,
    limit: int = 5
):

    # Generate the query embedding only once
    embedding = generate_embedding(query)

    candidate_limit = max(20, limit * 3)

    params = {
        "owner": owner.lower(),
        "repo": repo.lower(),
        "embedding": json.dumps(embedding),
        "candidate_limit": candidate_limit
    }

    semantic_sql = text("""
        SELECT
            c.file_path,
            c.start_line,
            c.end_line,
            c.content,
            1 - (
                c.embedding <=>
                CAST(:embedding AS vector)
            ) AS similarity
        FROM code_chunks c
        JOIN repositories r
            ON r.id = c.repository_id
        WHERE r.owner = :owner
            AND r.name = :repo
        ORDER BY
            c.embedding <=>
            CAST(:embedding AS vector),
            c.id
        LIMIT :candidate_limit
    """)

    keyword_sql = text("""
        SELECT
            c.file_path,
            c.start_line,
            c.end_line,
            c.content,
            1 - (
                c.embedding <=>
                CAST(:embedding AS vector)
            ) AS similarity,
            ts_rank_cd(
                to_tsvector(
                    'simple',
                    c.file_path || ' ' || c.content
                ),
                to_tsquery('simple', :keywords)
            ) AS keyword_score
        FROM code_chunks c
        JOIN repositories r
            ON r.id = c.repository_id
        WHERE r.owner = :owner
            AND r.name = :repo
            AND to_tsvector(
                'simple',
                c.file_path || ' ' || c.content
            ) @@ to_tsquery('simple', :keywords)
        ORDER BY keyword_score DESC, c.id
        LIMIT :candidate_limit
    """)

    with SessionLocal() as db:

        # Step 1: Semantic vector search

        semantic_results = [
            dict(row)
            for row in db.execute(
                semantic_sql,
                params
            ).mappings().all()
        ]

        # Step 2: Keyword search

        keywords = extract_keywords(query)

        keyword_results = []

        if keywords:

            keyword_params = {
                **params,
                "keywords": " | ".join(keywords)
            }

            keyword_results = [
                dict(row)
                for row in db.execute(
                    keyword_sql,
                    keyword_params
                ).mappings().all()
            ]

    # Step 3: Combine both rankings

    results = reciprocal_rank_fusion(
        semantic_results,
        keyword_results,
        limit=limit
    )

    for result in results:

        result["similarity"] = round(
            float(result["similarity"]),
            4
        )

    return results
