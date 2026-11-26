"""Local metadata lookup tool with an append-only call log."""
import json
import time

from .. import config
from ..rag.pdf_parser import load_metadata

CALL_LOG = config.TRACES_DIR / "metadata_calls.jsonl"


def _log_call(query, matches):
    config.TRACES_DIR.mkdir(parents=True, exist_ok=True)
    payload = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "query": query,
        "matched_ids": [item["id"] for item in matches],
    }
    with open(CALL_LOG, "a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, ensure_ascii=False) + "\n")


def lookup(paper_id=None, keyword=None):
    """Look up metadata by arXiv ID or by title/author/year keyword."""
    papers = load_metadata()["papers"]

    if paper_id:
        matches = [item for item in papers if item["id"].lower() == paper_id.strip().lower()]
        _log_call({"paper_id": paper_id}, matches)
        return matches

    if keyword:
        term = keyword.strip().lower()
        matches = [
            item for item in papers
            if term in item["title"].lower()
            or any(term in author.lower() for author in item.get("authors", []))
            or term == str(item.get("year", "")).lower()
            or term in str(item.get("venue", "")).lower()
        ]
        _log_call({"keyword": keyword}, matches)
        return matches

    _log_call({"paper_id": None, "keyword": None}, papers)
    return papers


def lookup_one(paper_id):
    """Return the first metadata record for a paper ID, or None."""
    matches = lookup(paper_id=paper_id)
    return matches[0] if matches else None


def format_paper(paper):
    """Format one metadata record as readable Chinese text."""
    authors = ", ".join(paper.get("authors", []))
    return (
        f"标题：{paper['title']}\n"
        f"作者：{authors}\n"
        f"年份：{paper.get('year', '未知')}\n"
        f"发表：{paper.get('venue', '未知')}\n"
        f"分类：{paper.get('category', '未知')}\n"
        f"arXiv：{paper.get('url', '')}"
    )