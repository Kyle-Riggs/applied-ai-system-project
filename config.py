"""Central settings: loads .env once so every module reads config from one place."""

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).parent
load_dotenv(ROOT / ".env")

DEFAULT_MODEL = "gemini-3.5-flash-lite"


def get_api_key() -> str | None:
    """Return the Gemini API key, or None if it is missing or still the placeholder."""
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if not key or key == "your-key-here":
        return None
    return key


def get_model() -> str:
    """Return the Gemini model name (override with GEMINI_MODEL)."""
    return os.getenv("GEMINI_MODEL", DEFAULT_MODEL)


def use_mock() -> bool:
    """True when PAWPAL_MOCK_LLM=1, so no network call is made."""
    return os.getenv("PAWPAL_MOCK_LLM", "") == "1"
