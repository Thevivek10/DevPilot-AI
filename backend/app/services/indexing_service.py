
from sqlalchemy import select, delete
from sqlalchemy.dialects.postgresql import insert

from app.database.session import SessionLocal
from app.models.repository import Repository, CodeChunk
from app.rag.chunking import chunk_code

from app.rag.embeddings import (
    generate_embedding,
    generate_embeddings
)


def index_file(owner, repo, file_path, content):
    owner = owner.lower()
    repo = repo.lower()

    chunks = chunk_code(
        content,
        file_path,
        chunk_size=12,
        overlap=3
    )

    texts = [
        chunk["content"] for chunk in chunks
    ]

    embeddings = generate_embeddings(texts)

    with SessionLocal.begin() as db:

        # Create or retrieve the repository
        statement = insert(Repository).values(
            owner=owner,
            name=repo
        )

        statement = statement.on_conflict_do_update(
            index_elements=["owner", "name"],
            set_={"name": statement.excluded.name}
        ).returning(Repository.id)

        repository_id = db.execute(
            statement
        ).scalar_one()

        # Remove older chunks for this file
        db.execute(
            delete(CodeChunk).where(
                CodeChunk.repository_id == repository_id,
                CodeChunk.file_path == file_path
            )
        )

        # Store new chunks and embeddings
        for chunk, embedding in zip(chunks, embeddings):
            db.add(
                CodeChunk(
                    repository_id=repository_id,
                    file_path=file_path,
                    chunk_id=chunk["chunk_id"],
                    start_line=chunk["start_line"],
                    end_line=chunk["end_line"],
                    content=chunk["content"],
                    embedding=embedding
                )
            )

    return {
        "repository": f"{owner}/{repo}",
        "file_path": file_path,
        "indexed_chunks": len(chunks),
        "status": "indexed"
    }


def search_code(owner, repo, query, limit=5):
    query_embedding = generate_embedding(query)

    with SessionLocal() as db:

        distance = CodeChunk.embedding.cosine_distance(
            query_embedding
        )

        statement = (
            select(
                CodeChunk,
                distance.label("distance")
            )
            .join(
                Repository,
                Repository.id == CodeChunk.repository_id
            )
            .where(
                Repository.owner == owner.lower(),
                Repository.name == repo.lower()
            )
            .order_by(distance)
            .limit(limit)
        )

        rows = db.execute(statement).all()

        results = []

        for chunk, score in rows:
            results.append({
                "file_path": chunk.file_path,
                "start_line": chunk.start_line,
                "end_line": chunk.end_line,
                "content": chunk.content,
                "similarity": round(
                    1 - float(score), 4
                )
            })

        return results
