from datetime import date
from pathlib import Path
import os

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
SHOP_DATE = date(2026, 12, 15)
DB_PATH = ROOT / "data" / "shop.db"
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "http://127.0.0.1:1235/v1")
LLM_MODEL = os.getenv("LLM_MODEL", "qwen4-35b-a3b")
LLM_TIMEOUT = float(os.getenv("LLM_TIMEOUT") or "60")
LLM_API_KEY = os.getenv("LLM_API_KEY") or "local"
MAX_LLM_CALLS = int(os.getenv("MAX_LLM_CALLS", "6"))
MAX_TOOL_CALLS = int(os.getenv("MAX_TOOL_CALLS", "10"))
MAX_TOKENS = int(os.getenv("MAX_TOKENS", "1024"))
RUN_TIMEOUT = float(os.getenv("RUN_TIMEOUT", "180"))
CONTEXT_WINDOW = int(os.getenv("CONTEXT_WINDOW", "16384"))
TRACE_PATH = ROOT / "logs" / "runs.jsonl"
CONFIRMATION_TTL = int(os.getenv("CONFIRMATION_TTL", "300"))
if CONFIRMATION_TTL <= 0:
    raise ValueError("CONFIRMATION_TTL must be positive")
DOC_MODE = os.getenv("DOC_MODE", "full_context")
if DOC_MODE not in ("full_context", "rag"):
    raise ValueError("DOC_MODE must be full_context or rag")
