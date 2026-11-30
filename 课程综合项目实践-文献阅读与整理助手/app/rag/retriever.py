"""BM25 retrieval with Chinese-term expansion."""
import math
from collections import Counter

from .. import config
from .indexer import tokenize

TERM_MAP = {
    "方法": ["method", "approach"],
    "模型": ["model"],
    "框架": ["framework"],
    "数据集": ["dataset", "corpus", "benchmark"],
    "数据": ["data", "dataset"],
    "指标": ["metric", "accuracy", "f1", "recall", "precision"],
    "结论": ["conclusion", "result"],
    "结果": ["result", "finding"],
    "局限": ["limitation", "future"],
    "实验": ["experiment", "evaluation"],
    "评估": ["evaluation", "benchmark"],
    "检索": ["retrieval", "retrieve"],
    "生成": ["generation", "generate"],
    "问答": ["question", "answering", "qa"],
    "长上下文": ["long", "context"],
    "上下文": ["context"],
    "幻觉": ["hallucination"],
    "引用": ["citation", "cite", "provenance"],
    "出处": ["provenance", "citation"],
    "性能": ["performance"],
    "准确率": ["accuracy"],
    "召回率": ["recall"],
    "训练": ["training"],
    "论文": ["paper", "article"],
    "文章": ["paper", "article"],
    "研究": ["study", "research"],
    "问题": ["question", "problem"],
    "作者": ["author"],
    "年份": ["year"],
    "发表": ["venue", "published"],
    "机器人": ["robot", "robotics"],
    "机械臂": ["manipulation", "manipulator", "arm"],
    "强化学习": ["reinforcement", "learning", "rl"],
    "策略": ["policy"],
    "奖励": ["reward"],
    "环境": ["environment"],
    "仿真": ["simulation", "sim"],
    "迁移": ["transfer", "sim-to-real"],
    "连续控制": ["continuous", "control"],
    "控制": ["control"],
    "步态": ["gait", "walking", "locomotion"],
    "四足": ["quadruped", "legged"],
    "关节": ["joint"],
    "轨迹": ["trajectory"],
    "场景": ["scene"],
    "布局": ["layout"],
    "房间": ["room"],
    "家具": ["furniture", "asset"],
    "具身": ["embodied"],
    "视觉语言": ["vision", "language"],
    "空间": ["spatial"],
    "规划": ["planning"],
    "约束": ["constraint"],
    "三维": ["3d", "three-dimensional"],
}

_CACHE = {}


SECTION_WEIGHT = {
    "Abstract": 1.1,
    "Introduction": 1.0,
    "Related Work": 0.85,
    "Method": 1.25,
    "Experiments": 1.15,
    "Results": 1.2,
    "Discussion": 1.05,
    "Conclusion": 1.1,
    "Limitations": 1.0,
    "Front Matter": 0.85,
    "Appendix": 0.5,
}


def _tf_and_length(chunk):
    key = chunk["chunk_id"]
    cached = _CACHE.get(key)
    if cached is None:
        tokens = tokenize(chunk["text"])
        cached = (Counter(tokens), len(tokens))
        _CACHE[key] = cached
    return cached


def clear_cache():
    """Clear the per-chunk token-frequency cache (used after re-indexing)."""
    _CACHE.clear()


def expand_query(query):
    """Combine English tokens with mapped terms for Chinese keywords."""
    tokens = []
    for token in tokenize(query):
        tokens.append(token)

    for chinese, english_terms in TERM_MAP.items():
        if chinese in (query or ""):
            tokens.extend(english_terms)

    seen = set()
    ordered = []
    for token in tokens:
        if token not in seen:
            seen.add(token)
            ordered.append(token)
    return ordered


def _bm25(index, chunk, tokens, idf_map):
    term_frequency, length = _tf_and_length(chunk)
    average_length = index.get("avgdl") or 1.0
    k1 = config.BM25_K1
    b = config.BM25_B
    score = 0.0
    for token in tokens:
        frequency = term_frequency.get(token, 0)
        if not frequency:
            continue
        denominator = frequency + k1 * (1 - b + b * length / average_length)
        score += idf_map.get(token, 0.0) * frequency * (k1 + 1) / denominator
    return score


def search(index, query, paper_ids=None, top_k=None):
    """Return scored chunks for a query, optionally restricted to given paper IDs."""
    tokens = expand_query(query)
    if not tokens or not index or not index.get("chunks"):
        return []

    wanted = set(paper_ids) if paper_ids else None
    idf_map = {
        token: math.log(1 + (index["n_chunks"] - index["df"].get(token, 0) + 0.5) / (index["df"].get(token, 0) + 0.5))
        if index["df"].get(token, 0)
        else 0.0
        for token in tokens
    }

    scored = []
    for chunk in index["chunks"]:
        if wanted and chunk["paper_id"] not in wanted:
            continue
        if chunk.get("is_reference"):
            continue
        score = _bm25(index, chunk, tokens, idf_map)
        score *= SECTION_WEIGHT.get(chunk.get("section"), 0.9)
        if chunk.get("is_table"):
            score *= 0.3
        if score <= 0:
            continue
        scored.append({
            "chunk_id": chunk["chunk_id"],
            "paper_id": chunk["paper_id"],
            "paper_title": chunk["paper_title"],
            "page": chunk["page"],
            "section": chunk["section"],
            "text": chunk["text"],
            "score": round(score, 4),
            "is_table": bool(chunk.get("is_table")),
            "is_reference": bool(chunk.get("is_reference")),
        })

    scored.sort(key=lambda item: item["score"], reverse=True)
    limit = top_k or config.TOP_K
    return scored[:limit]