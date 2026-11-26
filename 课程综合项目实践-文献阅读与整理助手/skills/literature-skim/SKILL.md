---
name: literature-skim
description: 文献速读技能，对单篇论文生成结构化速读卡（研究问题、方法、数据、指标、主要结论、局限），每项附原文摘录与页码
---

# 文献速读技能（literature-skim）

## 功能概述

对 `data/papers/` 中的一篇论文生成结构化速读卡，帮助用户在 1 分钟内建立对论文的整体认知。所有字段都来自论文原文，不做改写、不做扩写。

## 触发条件

满足以下任一条：

1. 用户消息包含“速读”“速读卡”“阅读卡”“摘要卡”“skim”“reading card”“summary card”。
2. 前端“速读卡”工作区点击“生成速读卡”。
3. Agent 意图识别为 `skim`。

## 输入

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `paper_id` | string | 是 | arXiv ID，例如 `2312.07559` |

## 输出

```json
{
  "paper": { "id": "...", "title": "...", "authors": [], "year": "...", "venue": "..." },
  "fields": [
    {
      "key": "research_question",
      "label": "研究问题",
      "found": true,
      "quote": "原文句子",
      "page": 1,
      "section": "Abstract",
      "chunk_id": "2312.07559:p1:c0",
      "score": 4.2
    }
  ]
}
```

固定六个字段：

1. 研究问题（research_question）
2. 方法（method）
3. 数据（data）
4. 指标（metrics）
5. 主要结论（findings）
6. 局限（limitations）

字段缺失时 `found=false`，`quote` 为“未在原文中明确给出”，不得编造。

## 执行流程

1. 通过 `pipeline.get_chunks(paper_id)` 取出该论文全部 chunk。
2. 按字段的 `sections` 限定候选章节（如“方法”只从 Method / Introduction / Abstract 取）。
3. 句子打分 = 关键词命中数 × 2 + 章节位置权重 × 0.5 + 长度归一化。
4. 过滤噪声句：表格/图注、问句、数字占比过高、参考文献、页眉声明。
5. 取最高分句，记录页码、章节、chunk_id。
6. 无命中且字段允许时，取指定章节首句，标注“章节首句自动摘录”。
7. 仍无结果则标记“未在原文中明确给出”。

## 推荐理由与字段规则

| 字段 | 候选章节 | 关键词示例 |
| --- | --- | --- |
| 研究问题 | Abstract / Introduction | we study, we investigate, we address, aim, question |
| 方法 | Method / Introduction / Abstract | we propose, framework, approach, architecture, agent |
| 数据 | Experiments / Method / Results / Introduction | dataset, corpus, benchmark, training data |
| 指标 | Experiments / Results / Method | accuracy, exact match, F1, recall, precision |
| 主要结论 | Results / Conclusion / Abstract / Discussion | results show, outperform, improve, demonstrate |
| 局限 | Limitations / Conclusion / Discussion | limitation, future work, cannot, drawback |

## 边界

- 只处理当前 5 篇语料，不接受外部 PDF。
- 不生成论文正文、不翻译全文、不改写原文。
- 字段找不到时明确标注缺失，不猜测。
- 单次只处理一篇；多篇请使用 `literature-compare`。

## 实现映射

| 内容 | 位置 |
| --- | --- |
| 技能逻辑 | `app/skills/skim.py` |
| API | `POST /api/skim` |
| Agent 入口 | `app/agent/executor.py`（intent=`skim`） |
| trace 字段 | `skill_triggered = "literature-skim"` |

## 调用示例

```bash
curl -X POST http://127.0.0.1:8000/api/skim \
  -H "Content-Type: application/json" \
  -d '{"paper_id":"2312.07559"}'
```