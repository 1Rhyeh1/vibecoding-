# 文献阅读与整理助手

给定 5 篇同一主题的学术论文 PDF，提供**带出处的概念问答、结构化速读卡、2–5 篇横向对比表、文献元数据查询**。全程离线运行，不接入搜索、不爬取、不生成论文正文。

> 课程综合项目实践 · 单 Agent + RAG + 两个技能包 + 元数据工具/MCP

---

## 一、功能

| 能力 | 说明 | 入口 |
| --- | --- | --- |
| 概念问答 | 检索原文，回答只摘录原句，标注论文、页码、章节 | 问答页 / `POST /api/ask` |
| 速读卡 | 研究问题 / 方法 / 数据 / 指标 / 主要结论 / 局限，每项带原文与页码 | 速读卡页 / `POST /api/skim` |
| 对比表 | 2–5 篇论文的方法、数据、指标、结论横向对比 | 对比表页 / `POST /api/compare` |
| 元数据 | 标题、作者、年份、发表信息、摘要 | 元数据页 / `GET /api/metadata` |
| Agent Trace | 意图、能力选择、检索命中、终止原因、完整调用链 | Trace 页 / `GET /api/trace` |
| 边界拒答 | 改写正文、全文翻译、联网找论文、10 篇以上批量处理 | 自动识别 |

两个技能包：

- [`skills/literature-skim/SKILL.md`](skills/literature-skim/SKILL.md)
- [`skills/literature-compare/SKILL.md`](skills/literature-compare/SKILL.md)

---

## 二、快速开始

### 1. 安装依赖

```bash
python -m pip install -r requirements.txt
```

至少需要 Python 3.10+，运行必需依赖只有 `pdfplumber`。

### 2. 启动

```bash
python run.py
```

打开 <http://127.0.0.1:8000>。

首次启动会自动解析 `data/papers/` 下的 PDF 并构建索引，之后直接加载 `data/index/index.json`。

```bash
# 修改论文或排查索引问题时强制重建
python run.py --rebuild

# 换端口
python run.py --port 8080
```

### 3. 可选：启用 LLM 增强

默认是**离线抽取式**回答，不依赖任何大模型。若要启用 OpenAI 兼容接口（例如 DeepSeek）：

**方式 A：双击 `run-llm.bat`（Windows 最简单）**

运行后按提示粘贴 API Key 即可，Key 只存在当前进程，不写入文件。

**方式 B：手动设置环境变量**

```bash
# Windows PowerShell
$env:LIT_LLM_BASE_URL="https://api.deepseek.com/v1"
$env:LIT_LLM_API_KEY="你的 Key"
$env:LIT_LLM_MODEL="deepseek-flash"

# Git Bash / Linux
export LIT_LLM_BASE_URL="https://api.deepseek.com/v1"
export LIT_LLM_API_KEY="你的 Key"
export LIT_LLM_MODEL="deepseek-flash"

python run.py
```

启用后回答为生成式中文，但**只能依据检索到的原文片段作答**，下方仍保留逐条原文引用；LLM 不可用或超时会自动回退到抽取式回答。Key 只从环境变量读取，不写入代码或仓库。

---

## 三、语料

`data/papers/` 下 5 篇课程素材论文，主题为 **3D 室内场景生成与语言引导布局**：

| 论文 ID | 论文 | 年份 |
| --- | --- | --- |
| global-local-tree-search | Global-Local Tree Search in VLMs for 3D Indoor Scene Generation | 2025 |
| layoutgpt | LayoutGPT: Compositional Visual Planning and Generation with Large Language Models | 2023 |
| sage | SAGE: Scalable Agentic 3D Scene Generation for Embodied AI | 2026 |
| layoutvlm | LayoutVLM: Differentiable Optimization of 3D Layout via Vision-Language Models | 2025 |
| holodeck | Holodeck: Language Guided Generation of 3D Embodied AI Environments | 2024 |

论文 PDF 由课程提供，元数据（标题、作者、年份、发表信息、摘要）整理在 `data/metadata.json`。

---

## 四、架构

```
static/            单页前端（原生 ES6，无框架）
app/server.py      标准库 HTTP API + 静态资源
app/agent/         单 Agent：意图 → 能力 → 执行 → 终止 → 兜底
app/skills/        速读卡、对比表
app/tools/         元数据查询
app/rag/           PDF 解析 → 切分 → BM25 索引 → 检索 → 抽取式回答
mcp_server/        MCP stdio 工具（元数据查询）
data/              PDF、元数据、索引
traces/            每次运行的调用链 JSON
specs/             SDD 规格、方案、任务
docs/              验收证据、演示脚本、AI 使用日志
tests/             单元测试
```

RAG 关键设计：

- 解析：`pdfplumber` 按页提取，`x_tolerance=1.2` 修复英文单词粘连。
- 切分：段落/句子切分，140–220 词窗口，40 词重叠，保留页码与章节。
- 索引：BM25（`k1=1.5, b=0.75`），过滤参考文献，表格片段降权。
- 回答：抽取原文句子，中文模板 + 英文摘录，引用可回溯到 `chunk_id → 页码`。

---

## 五、API

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/health` | 语料与索引状态 |
| GET | `/api/papers` | 5 篇论文元数据 |
| POST | `/api/ask` | `{question, paper_ids?}` |
| POST | `/api/skim` | `{paper_id}` |
| POST | `/api/compare` | `{paper_ids}` |
| GET | `/api/metadata?id=` | 单篇元数据 |
| GET | `/api/traces` | 最近 20 条 trace |
| GET | `/api/trace?id=` | 完整 trace |
| GET | `/api/search?q=` | 检索片段（调试/证据） |

示例：

```bash
curl -X POST http://127.0.0.1:8000/api/ask \
  -H "Content-Type: application/json" \
  -d '{"question":"What is the core method of LayoutGPT?","paper_ids":[]}'
```

---

## 六、MCP 工具

`mcp_server/metadata_server.py` 是一个不依赖第三方 SDK 的 MCP stdio 服务，提供 `lookup_paper_metadata` 工具。

接入配置示例见 [`mcp_server/mcp_settings.example.json`](mcp_server/mcp_settings.example.json)，复制到 CodeArts 的 `mcp_settings.json` 后即可调用。

本地工具实现：`app/tools/metadata.py`，每次查询写入 `traces/metadata_calls.jsonl`。

---

## 七、Trace

每次问答/技能/工具调用都会在 `traces/` 写入一条 JSON，包含：

- 问题、意图、路由原因
- 技能触发（`literature-skim` / `literature-compare` / `rag-qa` / `metadata-lookup`）
- 步骤时间线
- 检索命中片段与分数
- 引用与页码
- 终止原因（`answer_found` / `refused` / `error`）
- 耗时

前端 Trace 页可直接查看时间线与原始 JSON。

---

## 八、测试

```bash
python -m unittest discover -s tests -v
```

测试覆盖：PDF 解析、切分、BM25 检索、引用页码、意图路由、拒答、速读卡、对比表、元数据、trace 落盘。

---

## 九、边界

- 不生成论文正文、不改写/续写原文。
- 不接入搜索或网络爬虫。
- 不处理 10 篇以上批量任务。
- 不做多 Agent 协作、不做模型微调。
- 语料固定为当前 5 篇，不接收外部上传。

---

## 十、验收与演示

- 验收证据：`docs/验收证据.md`
- 3 分钟演示视频：[`docs/演示视频-3分钟.mp4`](docs/演示视频-3分钟.mp4)
- 3 分钟演示脚本：`docs/演示脚本.md`
- AI 使用日志：`docs/AI使用日志.md`
- SDD 规格：`specs/literature-assistant/spec.md`、`design.md`、`tasks.md`

---

## 十一、说明

论文 PDF 由课程提供，版权归原作者所有，仅用于课程学习与本地演示。演示视频由使用者按 `docs/演示脚本.md` 录制。