---
name: literature-compare
description: 文献比较技能，对 2-5 篇论文生成方法、数据集、指标、主要结论的横向对比表，每个单元格附原文摘录与页码
---

# 文献比较技能（literature-compare）

## 功能概述

对 2–5 篇论文做横向对比，输出“方法 / 数据集 / 指标 / 主要结论”四列。每列内容复用速读卡抽取结果，全部为原文摘录。

## 触发条件

满足以下任一条：

1. 用户消息包含“对比”“比较”“差异”“区别”“compare”“comparison”“contrast”。
2. 前端“对比表”工作区点击“生成对比表”。
3. Agent 意图识别为 `compare`。

## 输入

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `paper_ids` | string[] | 是 | 2–5 个 arXiv ID，自动去重 |

## 输出

```json
{
  "papers": [{ "id": "...", "title": "...", "year": "..." }],
  "columns": [
    { "key": "title", "label": "论文" },
    { "key": "method", "label": "方法" },
    { "key": "data", "label": "数据集/数据" },
    { "key": "metrics", "label": "指标" },
    { "key": "findings", "label": "主要结论" }
  ],
  "rows": [
    {
      "paper_id": "...",
      "title": "...",
      "cells": {
        "method": { "quote": "...", "page": 4, "found": true }
      }
    }
  ]
}
```

## 执行流程

1. 校验论文数量：少于 2 篇或多于 5 篇时拒绝，并提示正确范围。
2. 对每篇调用速读技能，取 `method`、`data`、`metrics`、`findings` 四个字段。
3. 组装表格行，缺失字段标注“未在原文中明确给出”。
4. 返回结构化结果，同时写入 trace。

## 边界

- 最少 2 篇，最多 5 篇，不做 10 篇以上批量处理。
- 不引入外部论文、不联网。
- 单元格只放原文摘录，不做改写或总结式润色。
- 字段缺失不臆造。

## 实现映射

| 内容 | 位置 |
| --- | --- |
| 技能逻辑 | `app/skills/compare.py`（复用 `app/skills/skim.py`） |
| API | `POST /api/compare` |
| Agent 入口 | `app/agent/executor.py`（intent=`compare`） |
| trace 字段 | `skill_triggered = "literature-compare"` |

## 调用示例

```bash
curl -X POST http://127.0.0.1:8000/api/compare \
  -H "Content-Type: application/json" \
  -d '{"paper_ids":["2312.07559","2004.04906"]}'
```

## 与速读技能的关系

对比技能不重复实现抽取逻辑，直接复用 `build_skim()` 的字段结果，保证同一篇论文在速读卡与对比表中的摘录一致。