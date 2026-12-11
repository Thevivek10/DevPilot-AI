
from pydantic import BaseModel, Field


class TestGenerationRequest(BaseModel):

    file_path: str = Field(
        min_length=4,
        max_length=500,
        pattern=r"\.py$"
    )

    source_code: str = Field(
        min_length=1,
        max_length=12000
    )

    max_tests: int = Field(
        default=12,
        ge=1,
        le=20
    )


class GeneratedTests(BaseModel):

    test_code: str = Field(
        min_length=1,
        max_length=20000
    )
