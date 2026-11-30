# 实现方案设计书：文献阅读与整理助手

| 项目 | 内容 |
| --- | --- |
| 对应规格 | SPEC-LIT-2026-01 v1.0 |
| 技术栈 | Python 3.10+、标准库 HTTP 服务、pdfplumber、原生 ES6 |
| 运行方式 | `python run.py` → `http://localhost:8000` |
| 归档路径 | `specs/literature-assistant/design.md` |

---

## 一、总体架构

```
┌──────────────────────────── Web 前端（static/） ────────────────────────────┐
│ 对话问答 │ 速读卡 │ 对比表 │ 元数据 │ Trace 时间线                          │
└──────────────────────────────────┬──────────────────────────────────────────┘
                                   │ JSON API
┌──────────────────────────────────▼──────────────────────────────────────────┐
│ app/server.py（http.server + ThreadingHTTPServer）                          │
└──────────────────────────────────┬──────────────────────────────────────────┘
                                   │
┌──────────────────────────────────▼──────────────────────────────────────────┐
│ app/agent/executor.py  单 Agent 状态机                                      │
│   判意图 → 选能力 → 执行 → 终止 → 兜底                                      │
│   ├── router.py       意图识别                                              │
│   ├── tracer.py       trace 记录与落盘                                      │
│   └── guard.py        边界与拒答规则                                        │
└───────┬───────────────────┬──────────────────────┬──────────────────────────┘
        │                   │                      │
┌───────▼────────┐  ┌───────▼────────┐   ┌─────────▼─────────┐
│ skills/skim.py │  │skills/compare.py│   │ tools/metadata.py │
└───────┬────────┘  └───────┬────────┘   └─────────┬─────────┘
        │                   │                      │
┌───────▼───────────────────▼──────────────────────▼─────────────────────────┐
│ RAG 层                                                                     │
│ pdf_parser.py → chunker.py → indexer.py(BM25) → retriever.py → answerer.py │
│ sections.py 章节识别          pipeline.py 构建/加载索引                     │
└──────────────────────────────────┬──────────────────────────────────────────┘
                                   │
┌──────────────────────────────────▼──────────────────────────────────────────┐
│ 数据：data/papers/*.pdf  data/metadata.json  data/index/index.json          │
│ 输出：traces/*.json                                                         │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 二、模块职责

| 模块 | 职责 | 对应规格 |
| --- | --- | --- |
| `app/config.py` | 路径、端口、检索参数、LLM 环境变量 | NFR-1/6 |
| `app/rag/pdf_parser.py` | PDF 按页解析，保留页码 | FR-1 |
| `app/rag/sections.py` | 识别 Abstract/Method/Experiments/Results/Conclusion/Limitations | FR-4/5 |
| `app/rag/chunker.py` | 段落 + 句子切分，重叠窗口，记录页码/章节 | FR-2 |
| `app/rag/indexer.py` | BM25 索引构建、持久化、加载 | FR-2 |
| `app/rag/retriever.py` | 查询检索、Top-K、中文关键词映射 | FR-2/3 |
| `app/rag/answerer.py` | 抽取式答案与引用；可选 LLM 生成 | FR-3 |
| `app/rag/pipeline.py` | 首次启动构建索引、单例缓存 | NFR-2 |
| `app/agent/router.py` | 意图识别与能力选择 | FR-8 |
| `app/agent/executor.py` | 状态机、终止条件、兜底、trace | FR-8/9 |
| `app/agent/tracer.py` | trace 写盘、列表、读取 | FR-9 |
| `app/agent/guard.py` | 超范围请求识别与拒答文案 | 边界 |
| `app/skills/skim.py` | 速读卡抽取 | FR-4/7 |
| `app/skills/compare.py` | 对比表抽取 | FR-5/7 |
| `app/tools/metadata.py` | 元数据查询 | FR-6/7 |
| `app/llm.py` | OpenAI 兼容接口（可选） | NFR-6 |
| `app/server.py` | HTTP API 与静态资源 | FR-10 |
| `mcp_server/metadata_server.py` | MCP stdio 工具服务 | FR-7 |
| `static/*` | 单页前端 | FR-10 |

---

## 三、数据模型

### 3.1 Paper

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `id` | string | 论文 ID，如 `layoutgpt` |
| `file` | string | PDF 文件名 |
| `title` | string | 标题 |
| `authors` | string[] | 作者 |
| `year` | string | 年份 |
| `venue` | string | 发表信息 |
| `category` | string | 领域分类（如 `cs.CV`） |
| `abstract` | string | 摘要 |
| `url` / `pdf_url` | string | 原文链接（素材未提供时为空的字符串） |
| `pages` | number | 页数（解析后补充） |

### 3.2 Chunk

```json
{
  "chunk_id": "layoutgpt:p4:c2",
  "paper_id": "layoutgpt",
  "paper_title": "LayoutGPT: ...",
  "page": 4,
  "section": "Method",
  "text": "...",
  "position": 2,
  "token_count": 176
}
```

### 3.3 Citation

```json
{
  "paper_id": "layoutgpt",
  "paper_title": "LayoutGPT: ...",
  "page": 4,
  "chunk_id": "layoutgpt:p4:c2",
  "quote": "We propose LayoutGPT, a program-guided method ...",
  "score": 14.82
}
```

### 3.4 Trace

见 `spec.md` FR-9。文件名为 `{yyyymmdd-HHMMSS}-{intent}-{seq}.json`，同时写入 `traces/index.json` 供列表查询。

---

## 四、RAG 设计

### 4.1 解析

- `pdfplumber.open(path)` 逐页 `extract_text(x_tolerance=1.2, y_tolerance=3)`。
- 清理页眉页脚：去掉纯页码行、水印/版权行、单行重复标题。
- 保留页码 `page = index + 1`。

### 4.2 切分

1. 按空行拆段落。
2. 段落超过 220 词时按句子切分（`.!?` 边界，避免缩写误切）。
3. 组合句子到 140–220 词，窗口重叠 40 词。
4. 每个 chunk 继承当前章节标签。
5. `chunk_id = {paper_id}:p{page}:c{index}`。

### 4.3 索引（BM25）

- Tokenize：小写、`[a-z0-9]+`、去停用词、去单字符。
- 参数：`k1=1.5`, `b=0.75`。
- 索引结构：`chunks`、`df`、`N`、`avgdl`。
- 持久化 `data/index/index.json`；语料变化时重建。

### 4.4 检索

- 中文查询：内置术语映射（方法→method、数据集→dataset、指标→metric、结论→conclusion、局限→limitation、检索→retrieval、生成→generation、长上下文→long context 等），再拼接问题中的英文 token。
- 无有效 token：返回空结果，由 Agent 兜底。
- 可选按 `paper_ids` 过滤。
- 返回 Top-K 与分数。

### 4.5 抽取式回答

1. Top-K chunk 分句。
2. 句子评分 = 查询词覆盖率 0.6 + 句子 BM25 0.4。
3. 每篇论文取最高分 1 句，最多 3 句。
4. 输出模板：

```
根据《{title}》第 {page} 页：
“{quote}”

（共检索 {n} 个片段，引用 {m} 条）
```

5. 最低分阈值 `0.8`，低于阈值返回“未在所选论文中找到可靠依据”。

### 4.6 可选 LLM

- 环境变量：`LIT_LLM_BASE_URL`、`LIT_LLM_API_KEY`、`LIT_LLM_MODEL`。
- 请求 `/chat/completions`，上下文为 Top-K chunks，要求只依据上下文、输出引用编号。
- 失败或超时（20s）自动回退抽取式。

---

## 五、技能设计

### 5.1 literature-skim（速读卡）

- 输入：单篇 `paper_id`。
- 步骤：
  1. 取论文全部 chunk，按章节分组。
  2. 六类字段（研究问题/方法/数据/指标/结论/局限）各用关键词 + 位置权重给句子打分。
  3. 取最高分句子，附页码、章节、原文。
  4. 缺失字段标注“未在原文中明确给出”。
- 输出：`{paper, fields[], generated_at}`。

### 5.2 literature-compare（对比表）

- 输入：2–5 个 `paper_id`。
- 步骤：对每篇复用 skim 抽取 method/data/metrics/findings → 组装表格。
- 约束：数量不在 2–5 时拒绝。

---

## 六、Agent 状态机

```
START
  → classify_intent(question)          # 记录 intent 与置信依据
  → select_capability(intent)          # qa/skim/compare/metadata/refuse
  → execute(capability)                # 调用 RAG / skill / tool
  → check_termination(result)          # answer_found / no_evidence / refused / max_steps
  → fallback(if needed)                # 统一拒答文案
  → save_trace
END
```

- 最大步数 3；超出直接兜底。
- 任何异常捕获后写入 `termination=error`，返回可读错误。
- trace 的 `steps` 记录每步名称、状态、耗时、摘要。

### 6.1 意图规则

| 意图 | 触发 |
| --- | --- |
| `compare` | 含“对比/比较/差异/compare/comparison”，且选中 ≥2 篇 |
| `skim` | 含“速读/速读卡/摘要卡/skim/reading card”，且选中 1 篇 |
| `metadata` | 含“元数据/作者/年份/发表/期刊/venue/author/year” |
| `refuse` | 含“写/改写/续写/翻译全文/爬取/搜索更多/10 篇/translate/rewrite” |
| `qa` | 其余 |

---

## 七、元数据工具与 MCP

### 7.1 本地工具

- `lookup_metadata(paper_id=None, keyword=None)`。
- 先按 ID 精确匹配，再按标题/作者模糊匹配。
- 返回结构化记录与格式化文本。

### 7.2 MCP Server

- `mcp_server/metadata_server.py` 通过 stdio 实现 JSON-RPC：
  - `initialize` → 返回协议版本与 serverInfo
  - `tools/list` → 返回 `lookup_paper_metadata`
  - `tools/call` → 返回元数据结果
- `mcp_server/mcp_settings.example.json` 给出 CodeArts 接入配置。
- 不依赖第三方 MCP SDK。

---

## 八、Web API

| 方法 | 路径 | 请求 | 响应 |
| --- | --- | --- | --- |
| GET | `/api/health` | - | `{ok, papers, index}` |
| GET | `/api/papers` | - | 5 篇论文元数据 |
| POST | `/api/ask` | `{question, paper_ids?}` | `{answer, citations, trace_id, intent, skill}` |
| POST | `/api/skim` | `{paper_id}` | `{paper, fields}` |
| POST | `/api/compare` | `{paper_ids}` | `{papers, columns, rows}` |
| GET | `/api/metadata?id=` | - | `{paper}` |
| GET | `/api/traces` | - | 最近 20 条摘要 |
| GET | `/api/trace?id=` | - | 完整 trace |
| GET | `/api/search?q=` | - | 检索片段（调试/证据） |

静态资源由同一服务提供，默认端口 8000，可用 `--port` 覆盖。

---

## 九、前端设计

- 浅色玻璃拟态 + 学术蓝紫渐变，圆角卡片，无外部资源。
- 布局：顶栏（品牌 + 健康状态）→ 左侧论文库（5 篇，可勾选）→ 右侧工作区。
- 工作区 Tab：对话 / 速读卡 / 对比表 / 元数据 / Trace。
- 对话区：
  - 消息气泡、示例问题、发送中状态。
  - 引用卡片展示论文、页码、原文，可展开。
  - 显示 intent、skill、trace 链接。
- 速读卡：六张字段卡，标注“原文摘录”与页码。
- 对比表：横向滚动表格，首列固定。
- Trace：时间线 + 步骤状态 + 检索命中 + 原始 JSON。
- 移动端 940px 以下上下布局。

---

## 十、目录结构

```
课程综合项目实践-文献阅读与整理助手/
├── run.py
├── requirements.txt
├── README.md
├── app/
│   ├── config.py
│   ├── server.py
│   ├── llm.py
│   ├── rag/{pdf_parser, sections, chunker, indexer, retriever, answerer, pipeline}.py
│   ├── agent/{router, executor, tracer, guard}.py
│   ├── skills/{skim, compare}.py
│   └── tools/metadata.py
├── mcp_server/{metadata_server.py, mcp_settings.example.json}
├── skills/
│   ├── literature-skim/SKILL.md
│   └── literature-compare/SKILL.md
├── data/
│   ├── papers/*.pdf
│   ├── metadata.json
│   └── index/index.json
├── specs/literature-assistant/{spec,design,tasks}.md
├── traces/*.json
├── docs/{验收证据,演示脚本,AI使用日志}.md
├── static/{index.html, style.css, app.js}
└── tests/{test_rag.py, test_agent.py}
```

---

## 十一、关键决策与风险

| 决策 | 理由 |
| --- | --- |
| 用 BM25 而非向量模型 | 零下载、离线可跑、5 篇语料足够；引用可回溯 |
| 用 pdfplumber `x_tolerance=1.2` | 默认参数会把英文单词粘连，1.2 能恢复空格 |
| 抽取式回答而非纯生成 | 满足“不生成正文、不改写原文”的边界，引用可核对 |
| 标准库 HTTP 服务 | 无 Web 框架依赖，学生环境直接运行 |
| 本地 metadata.json | 运行时不联网，满足“不接入搜索/爬虫” |

| 风险 | 应对 |
| --- | --- |
| 双栏 PDF 阅读顺序交错 | 按页切分，chunk 保留页码；引用可回原文核对 |
| 中文查询与英文语料不匹配 | 术语映射 + 前端提示使用英文关键词；无命中则拒答 |
| 首次构建索引慢 | 缓存 `data/index/index.json`，启动时校验文件指纹 |
| LLM 不可用 | 自动回退抽取式 |
| 引用页码偏移 | 页码来自 PDF 页对象索引，不依赖文本中的页码 |

---

## 十二、测试策略

| 层 | 用例 |
| --- | --- |
| 解析 | 5 篇 PDF 均能提取文本、页数 > 0、单词间有空格 |
| 切分 | chunk 有 paper_id/page/section/text；无空 chunk |
| 索引 | df 非空、avgdl > 0、Top-K 命中相关术语 |
| 问答 | 问题命中引用；引用页码与 chunk 一致；低分拒答 |
| 速读 | 五要素字段存在，缺失标注 |
| 对比 | 2 篇生成四列；1 篇或 6 篇拒绝 |
| 元数据 | 按 ID 与关键词均可查到 |
| Agent | 意图路由正确；越界请求拒答；trace 落盘 |
| MCP | initialize / tools/list / tools/call 可交互 |