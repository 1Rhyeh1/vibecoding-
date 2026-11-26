"""Optional OpenAI-compatible LLM enhancement. Disabled when env vars are absent."""
import requests

from . import config

PROMPT_TEMPLATE = """你是一个严谨的学术文献阅读助手。
只能依据下面给出的原文片段回答问题，不得补充片段之外的信息，不得改写或续写论文原文。
回答使用简体中文，并在句末标注引用编号，例如 [1][2]。
如果片段不足以回答，请直接说明“给定片段不足以回答”。

问题：{question}

原文片段：
{context}
"""


def is_enabled():
    """Return True only when base URL, API key and model are all provided."""
    return bool(config.LLM_BASE_URL and config.LLM_API_KEY and config.LLM_MODEL)


def generate(question, contexts):
    """Generate an answer from retrieved chunks. Returns '' on any failure."""
    if not is_enabled() or not contexts:
        return ""

    context_text = "\n\n".join(
        f"[{index + 1}] {item['paper_title']} 第 {item['page']} 页：{item['text'][:1200]}"
        for index, item in enumerate(contexts[:6])
    )
    payload = {
        "model": config.LLM_MODEL,
        "temperature": 0.2,
        "messages": [
            {"role": "system", "content": "你只依据给定片段作答，不编造，不改写原文。"},
            {"role": "user", "content": PROMPT_TEMPLATE.format(question=question, context=context_text)},
        ],
    }
    try:
        response = requests.post(
            f"{config.LLM_BASE_URL}/chat/completions",
            headers={
                "Authorization": f"Bearer {config.LLM_API_KEY}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=config.LLM_TIMEOUT,
        )
        response.raise_for_status()
        data = response.json()
        content = data["choices"][0]["message"]["content"].strip()
        return content[:4000]
    except (requests.RequestException, KeyError, IndexError, ValueError):
        return ""