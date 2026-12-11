
import os

from pathlib import Path
from dotenv import load_dotenv


# Project root configuration

ROOT_DIR = Path(__file__).resolve().parents[3]

load_dotenv(ROOT_DIR / ".env")


# Gemini configuration — Day 4

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

GEMINI_MODEL = os.getenv(
    "GEMINI_MODEL",
    "gemini-3.5-flash-lite"
)

MAX_CONTEXT_CHARS = 18000

MAX_OUTPUT_TOKENS = 4096

DEFAULT_TOP_K = 5


# Advanced RAG configuration — Day 5

RERANKER_MODEL = "cross-encoder/ms-marco-MiniLM-L6-v2"

RERANK_CANDIDATES = 20

MAX_HISTORY_TURNS = 3

MAX_HISTORY_ANSWER_CHARS = 2000

MAX_REWRITTEN_QUERY_CHARS = 500


# Pull request review configuration — Day 7

MAX_PR_FILES_FETCHED = 100

MAX_PR_REVIEW_FILES = 5

MAX_PATCH_CHARS = 6000

MAX_REVIEW_CONTEXT_CHARS = 1800

MAX_REVIEW_FINDINGS = 20
