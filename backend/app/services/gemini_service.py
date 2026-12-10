
from functools import lru_cache

from google import genai
from google.genai import types
from fastapi import HTTPException

from app.core.config import (
    GEMINI_API_KEY,
    GEMINI_MODEL,
    MAX_OUTPUT_TOKENS
)


@lru_cache(maxsize=1)
def get_client():

    if not GEMINI_API_KEY:
        raise HTTPException(
            status_code=503,
            detail="Gemini API key is missing"
        )

    return genai.Client(
        api_key=GEMINI_API_KEY,
        http_options=types.HttpOptions(
            timeout=60000
        )
    )


def generate_response(
    prompt: str,
    system_instruction: str
):

    client = get_client()

    try:

        interaction = client.interactions.create(
            model=GEMINI_MODEL,
            input=prompt,
            system_instruction=system_instruction,
            store=False,
            generation_config={
                "max_output_tokens": MAX_OUTPUT_TOKENS
            }
        )

    except Exception as error:

        status = getattr(error, "status_code", None)

        if status is None:
            status = getattr(error, "code", None)

        if status == 503:
            raise HTTPException(
                status_code=503,
                detail="Gemini is temporarily overloaded. Please retry."
            ) from error

        if status == 429:
            raise HTTPException(
                status_code=429,
                detail="Gemini API quota exceeded"
            ) from error

        if status in (401, 403, 404):
            raise HTTPException(
                status_code=503,
                detail="Check API key and model availability"
            ) from error

        if status == 504:
            raise HTTPException(
                status_code=504,
                detail="Gemini API request timed out"
            ) from error

        raise HTTPException(
            status_code=502,
            detail="Gemini API request failed"
        ) from error

    answer = interaction.output_text

    if not answer:
        raise HTTPException(
            status_code=502,
            detail="Gemini returned an empty response"
        )

    usage = interaction.usage

    return {
        "answer": answer,
        "model": GEMINI_MODEL,
        "input_tokens": getattr(
            usage, "total_input_tokens", None
        ),
        "output_tokens": getattr(
            usage, "total_output_tokens", None
        ),
        "total_tokens": getattr(
            usage, "total_tokens", None
        )
    }
