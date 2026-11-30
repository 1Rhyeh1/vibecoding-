"""Single-agent executor: route -> select -> execute -> terminate -> fallback."""
import re
import time

from ..rag import answerer, pipeline
from ..skills import compare as compare_skill
from ..skills import skim as skim_skill
from ..tools import metadata
from . import guard, router, tracer

PAPER_ALIASES = {
    "global-local-tree-search": ["global-local tree search", "tree search", "global local"],
    "layoutgpt": ["layoutgpt", "layout gpt"],
    "sage": ["sage", "scalable agentic"],
    "layoutvlm": ["layoutvlm", "layout vlm"],
    "holodeck": ["holodeck"],
}

COMPARE_LABELS = {"method": "方法", "data": "数据集/数据", "metrics": "指标", "findings": "主要结论"}


def _all_paper_ids():
    return [paper["id"] for paper in pipeline.get_papers()]


def _valid_ids(paper_ids):
    valid = {paper["id"] for paper in pipeline.get_papers()}
    result = []
    for paper_id in paper_ids or []:
        if paper_id in valid and paper_id not in result:
            result.append(paper_id)
    return result


def _guess_paper_id(question):
    lowered = (question or "").lower()
    matches = []
    for paper_id, aliases in PAPER_ALIASES.items():
        for alias in aliases:
            pattern = rf"(?<![-a-z0-9]){re.escape(alias)}(?![-a-z0-9])"
            if re.search(pattern, lowered):
                matches.append((len(alias), paper_id))
    if matches:
        matches.sort(reverse=True)
        return matches[0][1]
    for paper in pipeline.get_papers():
        title = paper["title"].lower()
        head = title.split(":")[0].strip()
        if head and head in lowered:
            return paper["id"]
    return None


def _format_skim(card):
    if "error" in card:
        return card["error"], [], []
    lines = [f"速读卡：{card['paper']['title']}", ""]
    citations = []
    retrieved = []
    for field in card["fields"]:
        if field["found"]:
            lines.append(f"- {field['label']}（第 {field['page']} 页，{field['section']}）：")
            lines.append(f"  {field['quote']}")
            citations.append({
                "paper_id": card["paper"]["id"],
                "paper_title": card["paper"]["title"],
                "page": field["page"],
                "section": field["section"],
                "chunk_id": field["chunk_id"],
                "quote": field["quote"],
                "score": field.get("score", 0),
            })
            retrieved.append({
                "chunk_id": field["chunk_id"],
                "paper_id": card["paper"]["id"],
                "paper_title": card["paper"]["title"],
                "page": field["page"],
                "section": field["section"],
                "text": field["quote"],
                "score": field.get("score", 0),
            })
        else:
            lines.append(f"- {field['label']}：未在原文中明确给出")
    return "\n".join(lines), citations, retrieved


def _format_compare(result):
    if "error" in result:
        return result["error"], [], []
    lines = [f"对比表（{len(result['rows'])} 篇论文，原文摘录）", ""]
    citations = []
    retrieved = []
    for row in result["rows"]:
        lines.append(f"■ {row['title']}（{row.get('year', '')}）")
        for key, label in COMPARE_LABELS.items():
            cell = row["cells"][key]
            if cell["found"]:
                lines.append(f"  - {label}：{cell['quote']}（第 {cell['page']} 页）")
                citations.append({
                    "paper_id": row["paper_id"],
                    "paper_title": row["title"],
                    "page": cell["page"],
                    "section": COMPARE_LABELS[key],
                    "chunk_id": None,
                    "quote": cell["quote"],
                    "score": 0,
                })
                retrieved.append({
                    "chunk_id": None,
                    "paper_id": row["paper_id"],
                    "paper_title": row["title"],
                    "page": cell["page"],
                    "section": COMPARE_LABELS[key],
                    "text": cell["quote"],
                    "score": 0,
                })
            else:
                lines.append(f"  - {label}：未在原文中明确给出")
        lines.append("")
    return "\n".join(lines).strip(), citations, retrieved


def _result(trace, status, answer, citations=None, retrieved=None, mode="", data=None):
    return {
        "trace_id": trace["trace_id"],
        "intent": trace["intent"],
        "skill": trace["skill_triggered"],
        "status": status,
        "answer": answer,
        "citations": citations or [],
        "retrieved": retrieved or [],
        "mode": mode,
        "data": data or {},
        "duration_ms": trace["duration_ms"],
    }


def handle(question, paper_ids=None, action=None):
    """Run the single-agent pipeline for one request and persist a trace."""
    question = (question or "").strip()
    selected = _valid_ids(paper_ids) or _all_paper_ids()

    routing = router.classify(question, selected)
    intent = action if action in {"qa", "skim", "compare", "metadata"} else routing["intent"]
    trace = tracer.create(question, intent, routing["reason"])
    tracer.add_step(trace, "classify_intent", "ok", f"{routing['intent']}：{routing['reason']}")
    tracer.add_step(trace, "select_capability", "ok", f"intent={intent}")

    if intent == "skim" and not question:
        question = "生成速读卡"
        trace["question"] = question
    if intent == "compare" and not question:
        question = "对比选中的论文"
        trace["question"] = question

    try:
        if intent == "refuse":
            refusal = guard.refusal_answer(question) or guard.fallback_answer()
            tracer.add_step(trace, "guard", "refused", refusal.get("reason", "boundary"))
            tracer.complete(trace, "refused", refusal["answer"], mode="rule-based")
            tracer.save(trace)
            return _result(trace, "refused", refusal["answer"], mode="rule-based")

        if intent == "skim":
            paper_id = _guess_paper_id(question) or (selected[0] if selected else None)
            if not paper_id:
                answer = guard.FALLBACK_MESSAGE
                tracer.add_step(trace, "run_skill", "error", "没有可用论文")
                tracer.complete(trace, "error", answer, mode="skill")
                tracer.save(trace)
                return _result(trace, "error", answer, mode="skill")
            card = skim_skill.build_skim(paper_id)
            answer, citations, retrieved = _format_skim(card)
            trace["skill_triggered"] = "literature-skim"
            status = "error" if "error" in card else "answered"
            tracer.add_step(trace, "run_skill", "ok" if status == "answered" else "error", f"literature-skim · {paper_id}")
            tracer.complete(trace, "answer_found" if status == "answered" else "error", answer, citations, retrieved, mode="skill")
            tracer.save(trace)
            return _result(trace, status, answer, citations, retrieved, mode="skill", data=card)

        if intent == "compare":
            result = compare_skill.build_compare(selected)
            answer, citations, retrieved = _format_compare(result)
            trace["skill_triggered"] = "literature-compare"
            status = "refused" if "error" in result else "answered"
            tracer.add_step(trace, "run_skill", "ok" if status == "answered" else "refused", f"literature-compare · {len(selected)} 篇")
            tracer.complete(trace, "answer_found" if status == "answered" else "refused", answer, citations, retrieved, mode="skill")
            tracer.save(trace)
            return _result(trace, status, answer, citations, retrieved, mode="skill", data=result)

        if intent == "metadata":
            guessed = _guess_paper_id(question)
            record = metadata.lookup_one(guessed) if guessed else None
            if not record:
                matches = metadata.lookup(keyword=question)
                record = matches[0] if matches else (metadata.lookup_one(selected[0]) if selected else None)
            trace["skill_triggered"] = "metadata-lookup"
            if record:
                answer = metadata.format_paper(record)
                tracer.add_step(trace, "run_tool", "ok", f"metadata-lookup · {record['id']}")
                tracer.complete(trace, "answer_found", answer, mode="tool")
                tracer.save(trace)
                return _result(trace, "answered", answer, mode="tool", data=record)
            answer = "未找到对应论文的元数据。请使用论文标题、作者或选择左侧论文后重试。"
            tracer.add_step(trace, "run_tool", "refused", "metadata-lookup 无匹配")
            tracer.complete(trace, "refused", answer, mode="tool")
            tracer.save(trace)
            return _result(trace, "refused", answer, mode="tool")

        guessed = _guess_paper_id(question)
        target_ids = [guessed] if guessed else selected
        result = answerer.answer(question, target_ids)
        status = "answered" if result["status"] == "answered" else "refused"
        trace["skill_triggered"] = "rag-qa"
        tracer.add_step(trace, "retrieve_and_answer", "ok" if status == "answered" else "refused", f"命中 {len(result['retrieved'])} 个片段")
        tracer.complete(trace, "answer_found" if status == "answered" else "refused", result["answer"], result["citations"], result["retrieved"], result.get("mode", ""))
        tracer.save(trace)
        return _result(trace, status, result["answer"], result["citations"], result["retrieved"], result.get("mode", ""))

    except Exception as error:  # noqa: BLE001 - agent must always return a readable result
        tracer.add_step(trace, "execute", "error", str(error))
        tracer.complete(trace, "error", guard.FALLBACK_MESSAGE, mode="fallback")
        tracer.save(trace)
        return _result(trace, "error", guard.FALLBACK_MESSAGE, mode="fallback")