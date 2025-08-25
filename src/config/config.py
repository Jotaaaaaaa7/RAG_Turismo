
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT.parent / "data"
INDEX_DIR = ROOT.parent / "index"
LOGS_DIR = ROOT.parent / "logs"

for d in (DATA_DIR, INDEX_DIR, LOGS_DIR):
    d.mkdir(parents=True, exist_ok=True)

# LLM y embeddings
LLM_MODEL = os.getenv("LLM_MODEL", "gpt-4o-mini")
LLM_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0.2"))
LLM_TOP_P = float(os.getenv("LLM_TOP_P", "1.0"))
LLM_MAX_TOKENS = int(os.getenv("LLM_MAX_TOKENS", "500"))
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "text-embedding-3-large")

# Guía turística
GUIDE_PATH = os.getenv("GUIDE_PATH", str(DATA_DIR / "guia_turistica.pdf"))
FAISS_INDEX = INDEX_DIR / "faiss_index"

# Presupuesto de historial
MAX_HISTORY_TOKENS = int(os.getenv("MAX_HISTORY_TOKENS", "2200"))

# Logs
WEATHER_LOG = LOGS_DIR / "tool_calls_weather.jsonl"
CONV_LOG = LOGS_DIR / "conversations.jsonl"
DATE_LOG = Path("logs/date_tools.jsonl")

TAVILY_API_KEY = os.getenv("TAVILY_API_KEY", "")

WEB_SEARCH_LOG = LOGS_DIR / "tool_calls_web_search.jsonl"
