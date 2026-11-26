"""Literature comparison skill: 2-5 paper comparison table."""
from .. import config
from .skim import build_skim

COMPARE_FIELDS = {
    "method": "方法",
    "data": "数据集/数据",
    "metrics": "指标",
    "findings": "主要结论",
}


def build_compare(paper_ids):
    """Build a comparison table for 2-5 papers, reusing skim extraction."""
    unique_ids = []
    for paper_id in paper_ids or []:
        if paper_id and paper_id not in unique_ids:
            unique_ids.append(paper_id)

    if len(unique_ids) < config.MIN_COMPARE_PAPERS:
        return {
            "error": f"对比至少需要 {config.MIN_COMPARE_PAPERS} 篇论文，请勾选 2-5 篇。",
            "papers": [],
            "rows": [],
        }
    if len(unique_ids) > config.MAX_COMPARE_PAPERS:
        return {
            "error": f"一次最多对比 {config.MAX_COMPARE_PAPERS} 篇论文，请减少勾选数量。",
            "papers": [],
            "rows": [],
        }

    papers = []
    rows = []
    for paper_id in unique_ids:
        card = build_skim(paper_id)
        if "error" in card:
            continue
        paper = card["paper"]
        field_map = {field["key"]: field for field in card["fields"]}
        papers.append(paper)
        row = {
            "paper_id": paper["id"],
            "title": paper["title"],
            "year": paper.get("year"),
            "venue": paper.get("venue"),
            "cells": {},
        }
        for key in COMPARE_FIELDS:
            field = field_map.get(key, {})
            row["cells"][key] = {
                "quote": field.get("quote", "未在原文中明确给出"),
                "page": field.get("page"),
                "found": field.get("found", False),
            }
        rows.append(row)

    if len(rows) < config.MIN_COMPARE_PAPERS:
        return {"error": "可对比的论文不足 2 篇，请检查论文是否解析成功。", "papers": papers, "rows": rows}

    return {
        "papers": papers,
        "columns": [
            {"key": "title", "label": "论文"},
            {"key": "method", "label": COMPARE_FIELDS["method"]},
            {"key": "data", "label": COMPARE_FIELDS["data"]},
            {"key": "metrics", "label": COMPARE_FIELDS["metrics"]},
            {"key": "findings", "label": COMPARE_FIELDS["findings"]},
        ],
        "rows": rows,
    }