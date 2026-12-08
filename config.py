"""Shared configuration: loads .env and builds the LiteLLM model for ADK."""
import os
from pathlib import Path


def load_env(path: str = ".env") -> None:
    """Minimal .env loader (no extra dependency). Existing env vars win."""
    env_file = Path(__file__).parent / path
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


load_env()

API_KEY = os.environ.get("LEHMUS_API_KEY")
API_BASE = os.environ.get("LEHMUS_API_BASE", "https://api.lehmus-ai.oulu.fi/v1")
MODEL_ID = os.environ.get("LEHMUS_MODEL_ID", "jwwqblcgkizlhxjjbkcp")

if not API_KEY:
    raise RuntimeError("LEHMUS_API_KEY is missing. Create a .env file (see .env.example).")

# Reach the Lehmus API directly, even if a system-wide proxy is active.
_api_host = API_BASE.split("//")[-1].split("/")[0]
for _var in ("NO_PROXY", "no_proxy"):
    _current = os.environ.get(_var, "")
    if _api_host not in _current:
        os.environ[_var] = f"{_current},{_api_host}".strip(",")

# Use LiteLLM's bundled model list instead of downloading it at startup.
os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")

REQUEST_TIMEOUT = 180  # seconds per model call

# Run settings
OUTPUT_DIR = Path(__file__).parent / "output"
MAX_ROUNDS = 30  # hard limit from the assignment
MIN_ROUNDS = 3   # the Critic may not stop before this round


def make_model():
    """Gemma 4 31B on Lehmus, via LiteLLM's OpenAI-compatible route."""
    # Imported here so the environment settings above apply before LiteLLM loads.
    from google.adk.models.lite_llm import LiteLlm

    return LiteLlm(
        model=f"openai/{MODEL_ID}",
        api_base=API_BASE,
        api_key=API_KEY,
        timeout=REQUEST_TIMEOUT,
    )
