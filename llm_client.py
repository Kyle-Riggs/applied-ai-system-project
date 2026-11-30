"""Single entry point for LLM calls (Google Gemini), with logging and a mock mode."""

import logging
from pathlib import Path

import config

LOG_DIR = config.ROOT / "logs"
LOG_DIR.mkdir(exist_ok=True)
logging.basicConfig(
    filename=LOG_DIR / "pawpal.log",
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger("pawpal.llm")
TIMEOUT_SECONDS = 30


class LLMUnavailableError(RuntimeError):
    """Raised when the model can't be reached (no key, network error, API error)."""


def generate(prompt: str, system: str | None = None, json_output: bool = False) -> str:
    """Send a prompt to Gemini and return the text reply.

    Raises LLMUnavailableError on any failure so callers can degrade safely.
    In mock mode (PAWPAL_MOCK_LLM=1) returns a canned empty-suggestion JSON.
    """
    if config.use_mock():
        log.info("mock LLM used")
        return '{"suggestions": []}'

    key = config.get_api_key()
    if key is None:
        raise LLMUnavailableError("GEMINI_API_KEY is not set. Add it to your .env file.")

    try:
        from google import genai
        from google.genai import types

        client = genai.Client(
            api_key=key, http_options=types.HttpOptions(timeout=TIMEOUT_SECONDS * 1000)
        )
        cfg = types.GenerateContentConfig(
            system_instruction=system,
            response_mime_type="application/json" if json_output else None,
            temperature=0.2,
        )
        response = client.models.generate_content(
            model=config.get_model(), contents=prompt, config=cfg
        )
        log.info("LLM call ok (model=%s, prompt_chars=%d)", config.get_model(), len(prompt))
        return response.text or ""
    except Exception as exc:  # SDK raises many types; surface one safe error
        log.error("LLM call failed: %s", exc)
        raise LLMUnavailableError(f"Gemini call failed: {exc}") from exc
