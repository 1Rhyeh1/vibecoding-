"""PDF parsing utilities: page-preserving text extraction."""
import json
import re

import pdfplumber

from .. import config

NOISE_PATTERNS = [
    re.compile(r"^arxiv:\s*\S+", re.IGNORECASE),
    re.compile(r"^\d{1,4}$"),
    re.compile(r"^page\s+\d+(\s+of\s+\d+)?$", re.IGNORECASE),
]


def load_metadata():
    """Load paper metadata records from data/metadata.json."""
    with open(config.METADATA_FILE, "r", encoding="utf-8") as handle:
        return json.load(handle)


def _clean_page_text(text):
    """Remove headers, bare page numbers and arXiv watermarks while keeping blank lines."""
    lines = []
    for raw_line in (text or "").splitlines():
        line = raw_line.strip()
        if not line:
            lines.append("")
            continue
        if any(pattern.search(line) for pattern in NOISE_PATTERNS):
            continue
        lines.append(line)
    return "\n".join(lines)


def parse_pdf(path):
    """Parse a PDF into pages with 1-based page numbers and cleaned text."""
    pages = []
    with pdfplumber.open(path) as pdf:
        for index, page in enumerate(pdf.pages):
            text = page.extract_text(x_tolerance=1.2, y_tolerance=3) or ""
            pages.append({"page": index + 1, "text": _clean_page_text(text)})
    return pages


def parse_all_papers():
    """Parse every PDF listed in metadata and attach the page count."""
    metadata = load_metadata()
    documents = []
    for record in metadata["papers"]:
        path = config.PAPERS_DIR / record["file"]
        if not path.exists():
            documents.append({
                "paper_id": record["id"],
                "title": record["title"],
                "file": record["file"],
                "pages": [],
                "page_count": 0,
                "missing": True,
            })
            continue
        pages = parse_pdf(path)
        documents.append({
            "paper_id": record["id"],
            "title": record["title"],
            "file": record["file"],
            "pages": pages,
            "page_count": len(pages),
        })
    return documents