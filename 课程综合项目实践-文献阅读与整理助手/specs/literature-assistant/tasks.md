# 编码任务规划书：文献阅读与整理助手

| 项目 | 内容 |
| --- | --- |
| 对应规格 | SPEC-LIT-2026-01 v1.0 |
| 对应方案 | DESIGN-LIT-2026-01 |
| 归档路径 | `specs/literature-assistant/tasks.md` |

---

## 一、任务总览

| 主任务 | 子任务数 | 产出 |
| --- | --- | --- |
| T1 语料与元数据 | 3 | 5 篇 PDF、`metadata.json` |
| T2 PDF 解析 | 4 | `pdf_parser.py` |
| T3 切分与章节 | 4 | `chunker.py`、`sections.py` |
| T4 索引与检索 | 5 | `indexer.py`、`retriever.py` |
| T5 抽取式回答 | 4 | `answerer.py` |
| T6 速读卡技能 | 4 | `skills/skim.py`、SKILL.md |
| T7 对比表技能 | 3 | `skills/compare.py`、SKILL.md |
| T8 元数据工具与 MCP | 3 | `tools/metadata.py`、`mcp_server/` |
| T9 Agent 与 trace | 5 | `agent/*`、`traces/` |
| T10 Web API 与前端 | 6 | `server.py`、`static/*` |
| T11 索引构建与预跑 | 3 | `data/index/index.json`、3 条 trace |
| T12 文档与测试 | 5 | README、docs、tests |
| **合计** | **49** | |

---

## 二、任务明细

### T1 语料与元数据（3）

| 子任务 | 状态 |
| --- | --- |
| 1.1 下载 5 篇同主题 arXiv 论文 PDF | 完成 |
| 1.2 抓取 arXiv 元数据生成 `data/metadata.json` | 完成 |
| 1.3 确认 PDF 可提取文本、页数与标题 | 完成 |

### T2 PDF 解析（4）

| 子任务 | 状态 |
| --- | --- |
| 2.1 按页解析并保留页码 | 完成 |
| 2.2 `x_tolerance=1.2` 修复英文单词粘连 | 完成 |
| 2.3 清理页码/水印等噪声行 | 完成 |
| 2.4 输出 PaperDocument 结构 | 完成 |

### T3 切分与章节（4）

| 子任务 | 状态 |
| --- | --- |
| 3.1 识别 Abstract/Introduction/Method/Experiments/Results/Conclusion/Limitations | 完成 |
| 3.2 段落与句子切分 | 完成 |
| 3.3 140–220 词窗口、40 词重叠 | 完成 |
| 3.4 chunk 记录 paper/page/section | 完成 |

### T4 索引与检索（5）

| 子任务 | 状态 |
| --- | --- |
| 4.1 英文 tokenize 与停用词 | 完成 |
| 4.2 BM25 索引结构与打分 | 完成 |
| 4.3 索引持久化与指纹校验 | 完成 |
| 4.4 中文术语到英文映射 | 完成 |
| 4.5 Top-K 与按论文过滤 | 完成 |

### T5 抽取式回答（4）

| 子任务 | 状态 |
| --- | --- |
| 5.1 chunk 分句与句子打分 | 完成 |
| 5.2 每篇取最高分句、最多 3 条引用 | 完成 |
| 5.3 中文答案模板 + 原文摘录 | 完成 |
| 5.4 低分拒答与可选 LLM 回退 | 完成 |

### T6 速读卡技能（4）

| 子任务 | 状态 |
| --- | --- |
| 6.1 六字段关键词与位置权重 | 完成 |
| 6.2 抽取句 + 页码 + 章节 | 完成 |
| 6.3 缺失字段标注 | 完成 |
| 6.4 `skills/literature-skim/SKILL.md` | 完成 |

### T7 对比表技能（3）

| 子任务 | 状态 |
| --- | --- |
| 7.1 2–5 篇数量校验 | 完成 |
| 7.2 复用速读卡抽取生成四列 | 完成 |
| 7.3 `skills/literature-compare/SKILL.md` | 完成 |

### T8 元数据工具与 MCP（3）

| 子任务 | 状态 |
| --- | --- |
| 8.1 按 ID / 关键词查询 | 完成 |
| 8.2 格式化输出与调用日志 | 完成 |
| 8.3 MCP stdio server 与配置示例 | 完成 |

### T9 Agent 与 trace（5）

| 子任务 | 状态 |
| --- | --- |
| 9.1 意图路由 | 完成 |
| 9.2 能力选择与执行 | 完成 |
| 9.3 终止条件与兜底 | 完成 |
| 9.4 trace 落盘与索引 | 完成 |
| 9.5 至少 3 次真实运行记录 | 完成 |

### T10 Web API 与前端（6）

| 子任务 | 状态 |
| --- | --- |
| 10.1 `/api/health`、`/api/papers` | 完成 |
| 10.2 `/api/ask` | 完成 |
| 10.3 `/api/skim`、`/api/compare` | 完成 |
| 10.4 `/api/metadata`、`/api/traces`、`/api/trace` | 完成 |
| 10.5 单页前端五个工作区 | 完成 |
| 10.6 移动端适配与引用卡片 | 完成 |

### T11 索引构建与预跑（3）

| 子任务 | 状态 |
| --- | --- |
| 11.1 首次启动自动构建索引 | 完成 |
| 11.2 预跑 qa/skim/compare 三条 trace | 完成 |
| 11.3 校验引用页码可回溯 | 完成 |

### T12 文档与测试（5）

| 子任务 | 状态 |
| --- | --- |
| 12.1 README 与 requirements | 完成 |
| 12.2 `docs/验收证据.md` | 完成 |
| 12.3 `docs/演示脚本.md` | 完成 |
| 12.4 `docs/AI使用日志.md` | 完成 |
| 12.5 unittest 测试全部通过 | 完成 |

---

## 三、规格到代码映射

| 规格 | 代码 | 验收方式 |
| --- | --- | --- |
| FR-1 PDF 解析 | `app/rag/pdf_parser.py` | 解析 5 篇，页码/文本完整 |
| FR-2 检索 | `app/rag/indexer.py`、`retriever.py` | `/api/search` 返回片段与分数 |
| FR-3 概念问答 | `app/rag/answerer.py` | `/api/ask` 返回 citations |
| FR-4 速读卡 | `app/skills/skim.py` | `/api/skim` 六字段 |
| FR-5 对比表 | `app/skills/compare.py` | `/api/compare` 四列 |
| FR-6 元数据 | `app/tools/metadata.py` | `/api/metadata` |
| FR-7 SKILL | `skills/*/SKILL.md` | 文件存在 + trace 触发记录 |
| FR-7 工具/MCP | `mcp_server/metadata_server.py` | initialize/tools/list/tools/call |
| FR-8 Agent | `app/agent/executor.py` | 意图、终止、拒答 |
| FR-9 trace | `app/agent/tracer.py` | `traces/*.json` ≥3 |
| FR-10 界面 | `static/*` | 浏览器操作全流程 |

---

## 四、执行顺序

1. T1 → T2 → T3 → T4：先把语料变成可检索索引。
2. T5 → T6 → T7 → T8：能力层实现。
3. T9：把能力接入单 Agent 与 trace。
4. T10：API 与前端。
5. T11：构建与预跑。
6. T12：文档、测试、验收。

> 依赖原则：解析与索引未稳定前不做回答层；引用不可回溯前不做前端。