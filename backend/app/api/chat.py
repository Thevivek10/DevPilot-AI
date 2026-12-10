
from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.rag.pipeline import answer_question


router = APIRouter(
    prefix="/repositories",
    tags=["AI Code Assistant"]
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


@router.post("/{owner}/{repo}/chat")
def chat_with_repository(
    owner: str,
    repo: str,
    request: ChatRequest
):

    return answer_question(
        owner,
        repo,
        request.question,
        request.top_k
    )
