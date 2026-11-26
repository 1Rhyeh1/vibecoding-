"""Rule-based intent routing for the single agent."""
import re

from . import guard

COMPARE_PATTERN = re.compile(r"对比|比较|差异|区别|compare|comparison|contrast", re.IGNORECASE)
SKIM_PATTERN = re.compile(r"速读|速读卡|阅读卡|摘要卡|skim|reading card|summary card", re.IGNORECASE)
METADATA_PATTERN = re.compile(r"元数据|作者|年份|发表|期刊|出版|venue|author|year|metadata|published", re.IGNORECASE)


def classify(question, selected_ids=None):
    """Return intent plus a human-readable routing reason."""
    selected_ids = selected_ids or []

    refusal = guard.detect_refusal(question)
    if refusal:
        return {"intent": "refuse", "reason": f"命中边界规则：{refusal['type']}"}

    if COMPARE_PATTERN.search(question):
        return {"intent": "compare", "reason": "出现对比类词汇"}

    if SKIM_PATTERN.search(question):
        return {"intent": "skim", "reason": "出现速读卡类词汇"}

    if METADATA_PATTERN.search(question):
        return {"intent": "metadata", "reason": "出现元数据类词汇"}

    if len(selected_ids) >= 4 and re.search(r"这几篇|这些论文|all papers|these papers", question, re.IGNORECASE):
        return {"intent": "compare", "reason": "选中多篇并询问整体差异"}

    return {"intent": "qa", "reason": "默认走检索问答"}