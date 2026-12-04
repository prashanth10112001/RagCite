import os
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parents[1]

DATASET_PATH = EVAL_DIR / "datasets" / "questions.json"
RESULTS_DIR = EVAL_DIR / "results"

BASE_URL = os.getenv(
    "EVAL_BASE_URL",
    "http://127.0.0.1:8000",
).rstrip("/")

WORKSPACE_ID = os.getenv(
    "EVAL_WORKSPACE_ID",
    "",
)

EVAL_EMAIL = os.getenv("EVAL_EMAIL", "")
EVAL_PASSWORD = os.getenv("EVAL_PASSWORD", "")

SEARCH_MODES = (
    "semantic",
    "keyword",
    "hybrid",
)

TOP_K = 5

REQUEST_TIMEOUT = 240

REQUEST_DELAY_SECONDS = float(os.getenv("EVAL_REQUEST_DELAY", "2"))

REFUSAL_MESSAGE = (
    "I couldn't find sufficient information "
    "in your uploaded documents to answer this question."
)
