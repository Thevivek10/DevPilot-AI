
from typing import Annotated

from fastapi import APIRouter

from pydantic import (
    BaseModel,
    Field,
    StringConstraints
)

from app.agents.graph import (
    run_agent_workflow
)


router = APIRouter(
    prefix="/repositories",
    tags=["AI Agents"]
)


class AgentRequest(BaseModel):

    request: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True,
            min_length=3,
            max_length=2000
        )
    ]

    top_k: int = Field(
        default=5,
        ge=1,
        le=10
    )


@router.post("/{owner}/{repo}/agent")
def execute_agent_workflow(
    owner: str,
    repo: str,
    body: AgentRequest
):

    return run_agent_workflow(
        owner=owner,
        repo=repo,
        request=body.request,
        top_k=body.top_k
    )
