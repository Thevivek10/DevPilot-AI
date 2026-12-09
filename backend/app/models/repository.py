
from sqlalchemy import (
    Column,
    Integer,
    String,
    Text,
    ForeignKey,
    UniqueConstraint
)

from pgvector.sqlalchemy import Vector
from app.database.session import Base


class Repository(Base):
    __tablename__ = "repositories"

    id = Column(Integer, primary_key=True)

    owner = Column(String(255), nullable=False)
    name = Column(String(255), nullable=False)

    __table_args__ = (
        UniqueConstraint("owner", "name"),
    )


class CodeChunk(Base):
    __tablename__ = "code_chunks"

    id = Column(Integer, primary_key=True)

    repository_id = Column(
        Integer,
        ForeignKey(
            "repositories.id",
            ondelete="CASCADE"
        ),
        nullable=False,
        index=True
    )

    file_path = Column(Text, nullable=False)
    chunk_id = Column(Integer, nullable=False)

    start_line = Column(Integer, nullable=False)
    end_line = Column(Integer, nullable=False)

    content = Column(Text, nullable=False)

    embedding = Column(
        Vector(384),
        nullable=False
    )

    __table_args__ = (
        UniqueConstraint(
            "repository_id",
            "file_path",
            "chunk_id"
        ),
    )
