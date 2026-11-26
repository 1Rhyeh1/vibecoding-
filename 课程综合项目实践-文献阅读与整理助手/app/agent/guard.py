"""Boundary detection and refusal messages."""
import re

REFUSAL_RULES = [
    {
        "type": "generate_text",
        "pattern": re.compile(r"改写|续写|润色|扩写|代写|帮我写.*(正文|摘要|引言|段落|章节)|rewrite|paraphrase|continue writing", re.IGNORECASE),
        "message": "本助手只做文献检索、摘录与结构化整理，不生成或改写论文正文。",
    },
    {
        "type": "translate_all",
        "pattern": re.compile(r"(翻译.*(全文|整篇|整篇论文))|((全文|整篇).*翻译)|translate.*(full|entire|whole) (paper|text)", re.IGNORECASE),
        "message": "本助手不提供全文翻译，只给出带出处的原文摘录与结构化字段。",
    },
    {
        "type": "online_search",
        "pattern": re.compile(r"上网|联网|搜索更多|找更多论文|最新论文|爬取|crawl|scrape|search the web|find more papers", re.IGNORECASE),
        "message": "本助手运行在离线语料上，不接入搜索或网络爬虫。",
    },
    {
        "type": "batch_limit",
        "pattern": re.compile(r"10\s*篇|十篇|more than 10|batch.*10", re.IGNORECASE),
        "message": "本助手只处理当前 5 篇语料，不支持 10 篇以上批量处理。",
    },
]

FALLBACK_MESSAGE = (
    "抱歉，这个问题超出当前能力范围。我可以：\n"
    "1. 基于 5 篇论文做带出处的概念问答；\n"
    "2. 生成单篇速读卡；\n"
    "3. 生成 2-5 篇对比表；\n"
    "4. 查询文献元数据。"
)


def detect_refusal(question):
    """Return a refusal record when the question hits a boundary rule."""
    for rule in REFUSAL_RULES:
        if rule["pattern"].search(question or ""):
            return {"type": rule["type"], "message": rule["message"]}
    return None


def refusal_answer(question):
    """Build a refusal response with the matched rule and alternatives."""
    refusal = detect_refusal(question)
    if not refusal:
        return None
    return {
        "status": "refused",
        "answer": f"{refusal['message']}\n\n{FALLBACK_MESSAGE}",
        "reason": refusal["type"],
    }


def fallback_answer():
    """Generic fallback used when intent or evidence is insufficient."""
    return {"status": "refused", "answer": FALLBACK_MESSAGE, "reason": "fallback"}