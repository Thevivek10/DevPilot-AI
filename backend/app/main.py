
from fastapi import FastAPI, HTTPException
from app.api.repositories import router as repository_router
from app.api.search import router as search_router
from app.api.chat import router as chat_router
from app.api.agents import router as agent_router
from app.api.pull_requests import router as pull_request_router
from app.api.testing import router as testing_router
import httpx

app = FastAPI(
    title="DevPilot AI",
    description="Agentic AI Software Engineering Platform",
    version="0.1.0"
)


@app.get("/")
def home():
    return {
        "message": "Welcome to DevPilot AI",
        "version": "0.1.0"
    }


@app.get("/health")
def health_check():
    return {"status": "healthy"}


@app.get("/repositories/{owner}/{repo}")
async def get_repository(owner: str, repo: str):
    url = f"https://api.github.com/repos/{owner}/{repo}"

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(url)
    except httpx.RequestError:
        raise HTTPException(
            status_code=502,
            detail="Unable to connect to GitHub"
        )

    if response.status_code == 404:
        raise HTTPException(
            status_code=404,
            detail="Repository not found"
        )

    if response.status_code != 200:
        raise HTTPException(
            status_code=502,
            detail="GitHub API request failed"
        )

    data = response.json()

    return {
        "name": data["name"],
        "full_name": data["full_name"],
        "description": data["description"],
        "language": data["language"],
        "stars": data["stargazers_count"],
        "forks": data["forks_count"],
        "default_branch": data["default_branch"],
        "url": data["html_url"]
    }
app.include_router(repository_router)
app.include_router(search_router)
app.include_router(chat_router)
app.include_router(agent_router)
app.include_router(pull_request_router)
app.include_router(testing_router)