"""Project-wide configuration and paths."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

DATA_DIR = ROOT / "data"
PAPERS_DIR = DATA_DIR / "papers"
INDEX_DIR = DATA_DIR / "index"
INDEX_FILE = INDEX_DIR / "index.json"
METADATA_FILE = DATA_DIR / "metadata.json"

TRACES_DIR = ROOT / "traces"
STATIC_DIR = ROOT / "static"
SKILLS_DIR = ROOT / "skills"

HOST = os.environ.get("LIT_HOST", "127.0.0.1")
PORT = int(os.environ.get("LIT_PORT", "8000"))

TOP_K = 6
BM25_K1 = 1.5
BM25_B = 0.75
MIN_SCORE = 0.8

CHUNK_TARGET_WORDS = 180
CHUNK_OVERLAP_WORDS = 40
MAX_COMPARE_PAPERS = 5
MIN_COMPARE_PAPERS = 2

LLM_BASE_URL = os.environ.get("LIT_LLM_BASE_URL", "").rstrip("/")
LLM_API_KEY = os.environ.get("LIT_LLM_API_KEY", "")
LLM_MODEL = os.environ.get("LIT_LLM_MODEL", "")
LLM_TIMEOUT = int(os.environ.get("LIT_LLM_TIMEOUT", "20"))

INDEX_VERSION = 1