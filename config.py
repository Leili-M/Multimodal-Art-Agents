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

# Two OpenAI-compatible endpoints serve the same model (Gemma 4 31B). Pick one in .env with
# MODEL_PROVIDER=bedrock (course replacement endpoint, default) or MODEL_PROVIDER=lehmus.
PROVIDERS = {
    "bedrock": {
        "api_base": "https://bedrock-mantle.eu-central-1.api.aws/openai/v1",
        "model_id": "google.gemma-4-31b",
        "key_var": "AWS_BEARER_TOKEN_BEDROCK",
    },
    "lehmus": {
        "api_base": "https://api.lehmus-ai.oulu.fi/v1",  # university network / VPN only
        "model_id": "jwwqblcgkizlhxjjbkcp",
        "key_var": "LEHMUS_API_KEY",
    },
}

PROVIDER = os.environ.get("MODEL_PROVIDER", "bedrock").strip().lower()
if PROVIDER not in PROVIDERS:
    raise RuntimeError(f"MODEL_PROVIDER must be one of {list(PROVIDERS)}, not '{PROVIDER}'.")

API_BASE = PROVIDERS[PROVIDER]["api_base"]
MODEL_ID = PROVIDERS[PROVIDER]["model_id"]
API_KEY = os.environ.get(PROVIDERS[PROVIDER]["key_var"])

if not API_KEY:
    raise RuntimeError(f"{PROVIDERS[PROVIDER]['key_var']} is missing. Create a .env file (see .env.example).")

# Reach the model API directly, even if a system-wide proxy is active.
_api_host = API_BASE.split("//")[-1].split("/")[0]
for _var in ("NO_PROXY", "no_proxy"):
    _current = os.environ.get(_var, "")
    if _api_host not in _current:
        os.environ[_var] = f"{_current},{_api_host}".strip(",")

# Use LiteLLM's bundled model list instead of downloading it at startup.
os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")

REQUEST_TIMEOUT = 180  # seconds per model call
NUM_RETRIES = 3        # retry a model call that fails or times out (the server is sometimes slow)

# Run settings
OUTPUT_DIR = Path(__file__).parent / "output"
MAX_ROUNDS = 30  # hard limit from the assignment
MIN_ROUNDS = 5   # the Critic may not stop before this round


def make_model():
    """Gemma 4 31B via LiteLLM's OpenAI-compatible route ("openai/" prefix)."""
    # Imported here so the environment settings above apply before LiteLLM loads.
    from google.adk.models.lite_llm import LiteLlm

    return LiteLlm(
        model=f"openai/{MODEL_ID}",
        api_base=API_BASE,
        api_key=API_KEY,
        timeout=REQUEST_TIMEOUT,
        num_retries=NUM_RETRIES,
    )
