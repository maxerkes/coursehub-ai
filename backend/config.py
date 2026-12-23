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
