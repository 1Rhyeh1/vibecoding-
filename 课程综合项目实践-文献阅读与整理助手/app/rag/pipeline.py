"""Index lifecycle: load, build, cache and paper lookups."""
import threading
from collections import defaultdict

from .. import config
from . import indexer, retriever
from .chunker import build_chunks
from .pdf_parser import load_metadata, parse_all_papers

_lock = threading.Lock()
_index = None


def ensure_index(force=False):
    """Load the cached index or build it from PDFs on first use."""
    global _index
    with _lock:
        if _index is not None and not force:
            return _index

        if not force:
            loaded = indexer.load_index()
            if loaded:
                _index = loaded
                return _index

        documents = parse_all_papers()
        chunks = []
        for document in documents:
            chunks.extend(build_chunks(document["paper_id"], document["title"], document["pages"]))
        _index = indexer.build_index(chunks)
        indexer.save_index(_index)
        retriever.clear_cache()
        return _index


def get_index():
    """Return the in-memory index, building it if needed."""
    return ensure_index(force=False)


def rebuild_index():
    """Force a full rebuild from PDFs."""
    return ensure_index(force=True)


def get_papers():
    """Return metadata records enriched with page and chunk counts."""
    index = get_index()
    metadata = load_metadata()
    chunk_counts = defaultdict(int)
    page_counts = defaultdict(int)
    for chunk in index["chunks"]:
        chunk_counts[chunk["paper_id"]] += 1
        page_counts[chunk["paper_id"]] = max(page_counts[chunk["paper_id"]], chunk["page"])

    papers = []
    for record in metadata["papers"]:
        papers.append({
            **record,
            "page_count": page_counts[record["id"]],
            "chunk_count": chunk_counts[record["id"]],
        })
    return papers


def get_paper(paper_id):
    """Find one paper metadata record by ID."""
    for paper in get_papers():
        if paper["id"] == paper_id:
            return paper
    return None


def get_chunks(paper_id=None):
    """Return chunks, optionally filtered by paper."""
    index = get_index()
    if not paper_id:
        return index["chunks"]
    return [chunk for chunk in index["chunks"] if chunk["paper_id"] == paper_id]


def index_stats():
    """Return lightweight index statistics for the health endpoint."""
    index = get_index()
    return {
        "n_chunks": index["n_chunks"],
        "n_papers": len({chunk["paper_id"] for chunk in index["chunks"]}),
        "avgdl": round(index["avgdl"], 2),
        "built_at": index.get("built_at"),
        "index_file": str(config.INDEX_FILE),
    }