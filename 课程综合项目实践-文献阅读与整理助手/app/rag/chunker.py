"""Paragraph/sentence chunking with page and section provenance."""
import re

from .. import config
from .sections import detect_section

SENTENCE_SPLIT = re.compile(
    r'(?<!et al)(?<!e\.g)(?<!i\.e)(?<!Fig\.)(?<!Eq\.)(?<!vs\.)(?<=[.!?])\s+(?=[A-Z0-9"“(\[])'
)
SPACE = re.compile(r"\s+")
TABLE_HEAD = re.compile(r"^(table|figure)\s*\d+", re.IGNORECASE)
REFERENCE_HEAD = re.compile(r"^\[\d+\]")


def split_sentences(text):
    """Split English text into sentences while protecting common abbreviations."""
    parts = SENTENCE_SPLIT.split(text or "")
    sentences = [SPACE.sub(" ", part).strip() for part in parts]
    return [sentence for sentence in sentences if sentence]


def _paragraphs_for_page(page_no, text):
    """Yield (page, section, paragraph) tuples for one page."""
    section = "Front Matter"
    buffer = []
    blocks = []

    def flush():
        if not buffer:
            return
        paragraph = SPACE.sub(" ", " ".join(buffer)).strip()
        if paragraph:
            blocks.append((page_no, section, paragraph))
        buffer.clear()

    for raw_line in (text or "").splitlines():
        line = raw_line.strip()
        if not line:
            flush()
            continue
        heading = detect_section(line)
        if heading:
            flush()
            section = heading
            continue
        buffer.append(line)
    flush()
    return blocks


def _make_chunk(paper_id, title, page_no, section, text, index):
    numeric_ratio = sum(char.isdigit() for char in text) / max(1, len(text))
    is_reference = (
        section in ("References", "Appendix")
        or bool(REFERENCE_HEAD.match(text) and len(text) < 700)
    )
    is_table = bool(TABLE_HEAD.match(text)) or numeric_ratio > 0.22
    return {
        "chunk_id": f"{paper_id}:p{page_no}:c{index}",
        "paper_id": paper_id,
        "paper_title": title,
        "page": page_no,
        "section": section,
        "text": text,
        "position": index,
        "token_count": len(text.split()),
        "numeric_ratio": round(numeric_ratio, 3),
        "is_table": is_table,
        "is_reference": is_reference,
    }


def _pack_sentences(paper_id, title, page_no, section, sentences, start_index):
    """Pack sentences into overlapping chunks of CHUNK_TARGET_WORDS."""
    chunks = []
    index = start_index
    current = []
    word_count = 0

    for sentence in sentences:
        sentence_words = len(sentence.split())
        if current and word_count + sentence_words > config.CHUNK_TARGET_WORDS:
            chunks.append(_make_chunk(
                paper_id, title, page_no, section, " ".join(current), index
            ))
            index += 1

            overlap = []
            overlap_words = 0
            for previous in reversed(current):
                previous_words = len(previous.split())
                if overlap_words + previous_words > config.CHUNK_OVERLAP_WORDS:
                    break
                overlap.insert(0, previous)
                overlap_words += previous_words
            current = overlap + [sentence]
            word_count = overlap_words + sentence_words
        else:
            current.append(sentence)
            word_count += sentence_words

    if current:
        chunks.append(_make_chunk(paper_id, title, page_no, section, " ".join(current), index))
    return chunks


def build_chunks(paper_id, title, pages):
    """Build all chunks for one paper, preserving page and section provenance."""
    chunks = []
    counter = 0
    total_pages = len(pages) or 1
    back_matter_start = total_pages * 0.65
    for page in pages:
        for page_no, section, paragraph in _paragraphs_for_page(page["page"], page["text"]):
            sentences = split_sentences(paragraph)
            if not sentences:
                continue
            packed = _pack_sentences(paper_id, title, page_no, section, sentences, counter)
            for chunk in packed:
                if page_no > back_matter_start and section not in ("Conclusion", "Limitations"):
                    chunk["is_reference"] = True
            chunks.extend(packed)
            counter += len(packed)
    return chunks