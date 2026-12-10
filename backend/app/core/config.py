
import os
from pathlib import Path
from dotenv import load_dotenv


ROOT_DIR = Path(__file__).resolve().parents[3]

load_dotenv(ROOT_DIR / ".env")

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

GEMINI_MODEL = os.getenv(
    "GEMINI_MODEL",
    "gemini-3.5-flash-lite"
)
MAX_CONTEXT_CHARS = 18000
MAX_OUTPUT_TOKENS = 4096
DEFAULT_TOP_K = 5
RERANKER_MODEL = "cross-encoder/ms-marco-MiniLM-L6-v2"

RERANK_CANDIDATES = 20

MAX_HISTORY_TURNS = 3

MAX_HISTORY_ANSWER_CHARS = 2000

MAX_REWRITTEN_QUERY_CHARS = 500