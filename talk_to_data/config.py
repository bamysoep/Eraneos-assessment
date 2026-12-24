import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "olist.duckdb"
DATA_NOTES_PATH = Path(__file__).parent / "data_notes.md"
KAGGLE_DATASET = "olistbr/brazilian-ecommerce"

# Which implementation the factories build (see talk_to_data/factory.py).
LLM_PROVIDER = os.environ.get("LLM_PROVIDER", "anthropic")
DB_BACKEND = os.environ.get("DB_BACKEND", "duckdb")

# LLM_MODEL in .env overrides the default for the chosen provider.
DEFAULT_MODELS = {"anthropic": "claude-sonnet-5-5", "zai": "glm-4.7-flash"}
LLM_MODEL = os.environ.get("LLM_MODEL") or DEFAULT_MODELS.get(LLM_PROVIDER, "")

# Only used by the zai provider; the Anthropic SDK reads ANTHROPIC_API_KEY itself.
LLM_API_KEY = os.environ.get("LLM_API_KEY", "")

# Thinking tokens count towards max_tokens, so leave room beyond the JSON reply.
LLM_MAX_TOKENS = 16000

ROW_LIMIT = 1000
QUERY_TIMEOUT_S = 10.0
MAX_SQL_RETRIES = 2
RESULT_ROWS_FOR_EXPLAIN = 50
