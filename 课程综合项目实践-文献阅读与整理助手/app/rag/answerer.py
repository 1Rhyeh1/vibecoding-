"""Extractive answering with traceable citations; optional LLM enhancement."""
import re

from .. import config, llm
from . import pipeline, retriever
from .chunker import split_sentences
from .indexer import tokenize

MAX_CITATIONS = 4
MAX_QUOTE_CHARS = 600
NOISY_HEAD = re.compile(r"^(table|figure|algorithm)\s*\d+", re.IGNORECASE)

INTENT_TERMS = {
    "method": ["we propose", "we introduce", "our method", "our approach", "framework", "architecture", "agent"],
    "dataset": ["dataset", "corpus", "benchmark", "training data"],
    "result": ["results show", "we find", "outperform", "improve", "achieve"],
    "limitation": ["limitation", "future work", "drawback"],
}


def _is_noisy_sentence(sentence):
    numeric_ratio = sum(char.isdigit() for char in sentence) / max(1, len(sentence))
    if numeric_ratio > 0.25:
        return True
    tokens = sentence.split()
    if tokens and sum(1 for token in tokens if len(token.strip(".,;:()[]")) <= 1) / len(tokens) > 0.25:
        return True
    if sentence.rstrip().endswith("?"):
        return True
    if NOISY_HEAD.match(sentence.strip()):
        return True
    lowered = sentence.strip().lower()
    if lowered.startswith(("we thank", "references", "appendix", "how does", "what is", "which ", "that ", "and ", "but ", "notice that")):
        return True
    if sentence.count("%") >= 2 and "(" in sentence:
        return True
    return False


def _intent_bonus(sentence, query_tokens, question):
    lowered = sentence.lower()
    bonus = 0.0
    for key, terms in INTENT_TERMS.items():
        if key in query_tokens:
            if any(term in lowered for term in terms):
                bonus += 0.2
    if "?" in (question or "") and any(term in lowered for term in INTENT_TERMS["method"] + INTENT_TERMS["dataset"]):
        bonus += 0.05
    return bonus


def _best_sentence(chunk, query_tokens, question=""):
    """Pick the sentence with the highest query coverage and term density."""
    sentences = [
        sentence for sentence in split_sentences(chunk["text"])
        if len(sentence) >= 30 and not _is_noisy_sentence(sentence)
    ]
    if not sentences:
        return ""

    best = ""
    best_score = -1.0
    for sentence in sentences:
        sentence_tokens = set(tokenize(sentence))
        if not sentence_tokens:
            continue
        overlap = len(sentence_tokens & query_tokens)
        if not overlap:
            continue
        coverage = overlap / max(1, len(query_tokens))
        density = overlap / len(sentence_tokens)
        score = coverage * 0.6 + density * 0.25 + _intent_bonus(sentence, query_tokens, question)
        if score > best_score:
            best_score = score
            best = sentence
    return (best or max(sentences, key=len))[:MAX_QUOTE_CHARS]


def answer(question, paper_ids=None):
    """Answer a question with extractive quotes and page-level citations."""
    index = pipeline.get_index()
    results = retriever.search(index, question, paper_ids)
    query_tokens = set(retriever.expand_query(question))

    if not results or results[0]["score"] < config.MIN_SCORE:
        return {
            "status": "no_evidence",
            "answer": (
                "未在所选论文中找到可靠依据。可以尝试换用论文中的英文术语"
                "（如 retrieval、dataset、limitation），或先在左侧勾选相关论文。"
            ),
            "citations": [],
            "retrieved": results,
            "mode": "extractive",
        }

    citations = []
    per_paper = {}
    used_chunks = set()
    for result in results:
        if per_paper.get(result["paper_id"], 0) >= 2:
            continue
        if result["chunk_id"] in used_chunks:
            continue
        quote = _best_sentence(result, query_tokens, question)
        if not quote:
            continue
        citations.append({
            "paper_id": result["paper_id"],
            "paper_title": result["paper_title"],
            "page": result["page"],
            "section": result["section"],
            "chunk_id": result["chunk_id"],
            "quote": quote,
            "score": result["score"],
        })
        per_paper[result["paper_id"]] = per_paper.get(result["paper_id"], 0) + 1
        used_chunks.add(result["chunk_id"])
        if len(citations) >= MAX_CITATIONS:
            break

    if not citations:
        return {
            "status": "no_evidence",
            "answer": "检索到了片段，但无法抽取可引用的完整句子。请换一个更具体的问题。",
            "citations": [],
            "retrieved": results,
            "mode": "extractive",
        }

    lines = ["以下为论文原文摘录（未改写）：", ""]
    for citation in citations:
        lines.append(f"根据《{citation['paper_title']}》第 {citation['page']} 页（{citation['section']}）：")
        lines.append(f"“{citation['quote']}”")
        lines.append("")
    answer_text = "\n".join(lines).strip()

    mode = "extractive"
    if llm.is_enabled():
        context_items = results[:6]
        generated = llm.generate(question, context_items)
        if generated:
            answer_text = f"{generated}\n\n引用来源见下方原文片段。"
            citations = [
                {
                    "paper_id": item["paper_id"],
                    "paper_title": item["paper_title"],
                    "page": item["page"],
                    "section": item["section"],
                    "chunk_id": item["chunk_id"],
                    "quote": item["text"][:MAX_QUOTE_CHARS],
                    "score": item["score"],
                }
                for item in context_items
            ]
            mode = "llm"

    return {
        "status": "answered",
        "answer": answer_text,
        "citations": citations,
        "retrieved": results,
        "mode": mode,
    }