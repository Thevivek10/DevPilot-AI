
from fastapi import APIRouter

from app.testing.schemas import TestGenerationRequest

from app.testing.graph import generate_tests


router = APIRouter(
    prefix="/testing",
    tags=["AI Test Generator"]
)


@router.post("/generate")
def generate_unit_tests(
    request: TestGenerationRequest
):

    return generate_tests(
        file_path=request.file_path,
        source_code=request.source_code,
        max_tests=request.max_tests
    )
