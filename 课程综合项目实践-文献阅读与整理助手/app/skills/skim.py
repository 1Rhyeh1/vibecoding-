"""Literature skim skill: structured reading card with page-level evidence."""
import re
import time

from ..rag import pipeline
from ..rag.chunker import split_sentences

NOISY_HEAD = re.compile(r"^(table|figure|algorithm)\s*\d+", re.IGNORECASE)
FINDINGS_EXCLUDE = ("lastly", "note that", "we thank", "in this section we measure")

FIELD_SPECS = [
    {
        "key": "research_question",
        "label": "研究问题",
        "sections": ["Abstract", "Introduction"],
        "keywords": ["we study", "we investigate", "we address", "we ask", "this paper", "we present", "we propose", "aim", "question", "problem", "goal"],
        "first_sentence": True,
    },
    {
        "key": "method",
        "label": "方法",
        "sections": ["Method", "Introduction", "Abstract"],
        "keywords": ["we propose", "we introduce", "we present", "framework", "method", "approach", "architecture", "agent", "model"],
        "first_sentence": False,
    },
    {
        "key": "data",
        "label": "数据",
        "sections": ["Experiments", "Method", "Results", "Introduction"],
        "keywords": ["dataset", "datasets", "corpus", "benchmark", "training data", "we use", "evaluated on", "data"],
        "first_sentence": False,
    },
    {
        "key": "metrics",
        "label": "指标",
        "sections": ["Experiments", "Results", "Method", "Abstract"],
        "keywords": ["accuracy", "exact match", "f1", "recall", "precision", "perplexity", "rouge", "pass@", "bleu", "metric"],
        "first_sentence": False,
    },
    {
        "key": "findings",
        "label": "主要结论",
        "sections": ["Results", "Conclusion", "Abstract", "Discussion"],
        "keywords": ["results show", "we find", "outperform", "improve", "achieve", "performance", "significantly", "better", "demonstrate"],
        "first_sentence": True,
    },
    {
        "key": "limitations",
        "label": "局限",
        "sections": ["Limitations", "Conclusion", "Discussion"],
        "keywords": ["limitation", "limitations", "future work", "fail", "cannot", "restrict", "drawback", "weakness", "not robust"],
        "first_sentence": False,
    },
]


def _is_noisy(sentence):
    numeric_ratio = sum(char.isdigit() for char in sentence) / max(1, len(sentence))
    if numeric_ratio > 0.22:
        return True
    tokens = sentence.split()
    if tokens and sum(1 for token in tokens if len(token.strip(".,;:()[]")) <= 1) / len(tokens) > 0.25:
        return True
    if sentence.rstrip().endswith("?"):
        return True
    if sentence.count("%") >= 2 and "(" in sentence:
        return True
    if NOISY_HEAD.match(sentence.strip()):
        return True
    lowered = sentence.strip().lower()
    if "notice that" in lowered:
        return True
    return lowered.startswith(("we thank", "references", "how does", "what is", "which ", "that ", "notice that"))


def _score_sentence(sentence, section, spec):
    lowered = sentence.lower()
    hits = sum(1 for keyword in spec["keywords"] if keyword in lowered)
    if hits == 0:
        return 0.0
    if section in spec["sections"]:
        rank = len(spec["sections"]) - spec["sections"].index(section)
    else:
        rank = 0
    length_bonus = min(len(sentence), 320) / 320
    return hits * 2.0 + rank * 1.0 + length_bonus


def _collect_candidates(chunks, spec, sections, used_quotes):
    candidates = []
    for chunk in chunks:
        if chunk.get("is_reference") or chunk.get("is_table"):
            continue
        if chunk["section"] not in sections:
            continue
        for sentence in split_sentences(chunk["text"]):
            if not (40 <= len(sentence) <= 700):
                continue
            if _is_noisy(sentence):
                continue
            if sentence in used_quotes:
                continue
            if spec["key"] == "findings" and any(phrase in sentence.lower() for phrase in FINDINGS_EXCLUDE):
                continue
            score = _score_sentence(sentence, chunk["section"], spec)
            if score > 0:
                candidates.append((score, sentence, chunk))
    return candidates


def _pick_field(chunks, spec, used_quotes=None):
    used_quotes = used_quotes or set()
    candidates = _collect_candidates(chunks, spec, set(spec["sections"]), used_quotes)

    if not candidates and spec["key"] in {"method", "data", "findings", "metrics"}:
        candidates = _collect_candidates(chunks, spec, {"Front Matter"}, used_quotes)

    if candidates:
        score, sentence, chunk = max(candidates, key=lambda item: item[0])
        return {
            "key": spec["key"],
            "label": spec["label"],
            "found": True,
            "quote": sentence[:600],
            "page": chunk["page"],
            "section": chunk["section"],
            "chunk_id": chunk["chunk_id"],
            "score": round(score, 3),
        }

    if spec.get("first_sentence"):
        for chunk in chunks:
            if chunk.get("is_reference") or chunk.get("is_table"):
                continue
            if chunk["section"] not in spec["sections"]:
                continue
            for sentence in split_sentences(chunk["text"]):
                if 60 <= len(sentence) <= 700 and sentence not in used_quotes:
                    return {
                        "key": spec["key"],
                        "label": spec["label"],
                        "found": True,
                        "quote": sentence[:600],
                        "page": chunk["page"],
                        "section": chunk["section"],
                        "chunk_id": chunk["chunk_id"],
                        "score": 0.5,
                        "note": "章节首句自动摘录",
                    }

    return {
        "key": spec["key"],
        "label": spec["label"],
        "found": False,
        "quote": "未在原文中明确给出",
        "page": None,
        "section": None,
        "chunk_id": None,
        "score": 0,
    }


def build_skim(paper_id):
    """Build a six-field reading card for one paper."""
    paper = pipeline.get_paper(paper_id)
    if not paper:
        return {"error": f"未找到论文 {paper_id}"}

    chunks = pipeline.get_chunks(paper_id)
    if not chunks:
        return {"error": f"论文 {paper_id} 没有可检索文本"}

    used_quotes = set()
    fields = []
    for spec in FIELD_SPECS:
        field = _pick_field(chunks, spec, used_quotes)
        if field["found"]:
            used_quotes.add(field["quote"])
        fields.append(field)

    return {
        "paper": {
            "id": paper["id"],
            "title": paper["title"],
            "authors": paper.get("authors", []),
            "year": paper.get("year"),
            "venue": paper.get("venue"),
            "url": paper.get("url"),
            "page_count": paper.get("page_count"),
        },
        "fields": fields,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }