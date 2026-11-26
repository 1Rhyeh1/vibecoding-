"""BM25 index construction, persistence and tokenization."""
import hashlib
import json
import re
import time
from collections import Counter

from .. import config

TOKEN_PATTERN = re.compile(r"[a-z0-9]+")

STOPWORDS = {
    "a", "an", "the", "and", "or", "but", "if", "then", "than", "that", "this", "these", "those",
    "is", "are", "was", "were", "be", "been", "being", "to", "of", "in", "on", "at", "for", "with",
    "by", "from", "as", "into", "about", "over", "after", "before", "between", "during", "through",
    "we", "our", "us", "they", "their", "it", "its", "he", "she", "his", "her", "you", "your",
    "i", "me", "my", "can", "could", "should", "would", "may", "might", "will", "shall", "do",
    "does", "did", "have", "has", "had", "not", "no", "nor", "so", "such", "also", "more", "most",
    "some", "any", "all", "each", "both", "either", "neither", "which", "who", "whom", "whose",
    "when", "where", "why", "how", "what", "while", "because", "however", "therefore", "thus",
    "there", "here", "up", "down", "out", "off", "very", "just", "only", "own", "same", "other",
    "one", "two", "three", "first", "second", "third", "new", "used", "use", "using", "based",
}


def tokenize(text):
    """Lowercase, split on non-alphanumerics, drop stopwords and single characters."""
    return [
        token
        for token in TOKEN_PATTERN.findall((text or "").lower())
        if len(token) > 1 and token not in STOPWORDS
    ]


def compute_fingerprint():
    """Fingerprint metadata plus PDF names, sizes and mtimes."""
    digest = hashlib.sha1()
    digest.update(config.METADATA_FILE.read_bytes())
    for path in sorted(config.PAPERS_DIR.glob("*.pdf")):
        stat = path.stat()
        digest.update(path.name.encode("utf-8"))
        digest.update(str(stat.st_size).encode("ascii"))
        digest.update(str(int(stat.st_mtime)).encode("ascii"))
    return digest.hexdigest()


def build_index(chunks):
    """Build an inverted document-frequency table and chunk store for BM25."""
    document_frequency = Counter()
    total_length = 0
    for chunk in chunks:
        tokens = tokenize(chunk["text"])
        total_length += len(tokens)
        for token in set(tokens):
            document_frequency[token] += 1

    chunk_count = len(chunks)
    return {
        "version": config.INDEX_VERSION,
        "fingerprint": compute_fingerprint(),
        "built_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "n_chunks": chunk_count,
        "avgdl": (total_length / chunk_count) if chunk_count else 0.0,
        "df": dict(document_frequency),
        "chunks": chunks,
    }


def save_index(index):
    """Persist the index to data/index/index.json."""
    config.INDEX_DIR.mkdir(parents=True, exist_ok=True)
    with open(config.INDEX_FILE, "w", encoding="utf-8") as handle:
        json.dump(index, handle, ensure_ascii=False)
    return config.INDEX_FILE


def load_index():
    """Load a persisted index, or return None when missing/incompatible."""
    if not config.INDEX_FILE.exists():
        return None
    try:
        with open(config.INDEX_FILE, "r", encoding="utf-8") as handle:
            index = json.load(handle)
    except (OSError, json.JSONDecodeError):
        return None
    if index.get("version") != config.INDEX_VERSION:
        return None
    if index.get("fingerprint") != compute_fingerprint():
        return None
    return index


def idf(index, token):
    """BM25 inverse document frequency with a non-negative smoothing term."""
    n_chunks = index.get("n_chunks", 0)
    frequency = index.get("df", {}).get(token, 0)
    if not n_chunks or not frequency:
        return 0.0
    value = (n_chunks - frequency + 0.5) / (frequency + 0.5)
    import math
    return math.log(1 + value)