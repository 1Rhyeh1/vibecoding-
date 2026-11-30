# AI 使用日志

> 记录本项目从需求到交付的 AI 协作过程，作为 Vibe Coding 的验收证据。
> 工具：华为云码道（CodeArts）代码智能体
> 时间：2026-11-19 ～ 2026-11-30

> 语料说明：当前项目使用课程素材中的 5 篇 3D 场景生成论文（LayoutGPT、LayoutVLM、SAGE、Holodeck、Global-Local Tree Search）。下文“问题与修复记录”里的 Self-RAG / PaperQA 是第一版 RAG 语料时期的技术记录，修复结论（词边界匹配、参考文献过滤、章节权重等）对当前语料仍然适用。

---

## 一、任务拆分

用户给出的原始目标：

> 给定 3–5 篇论文，它能回答关于这些论文的问题、生成结构化速读卡、横向对比多篇论文，并能查询文献元数据。

拆分为 6 条可验收的能力线：

| 编号 | 能力 | 交付物 |
| --- | --- | --- |
| A | PDF 解析与索引 | `app/rag/`、`data/index/index.json` |
| B | 带出处问答 | `app/rag/answerer.py` |
| C | 速读卡技能 | `app/skills/skim.py`、`skills/literature-skim/SKILL.md` |
| D | 对比表技能 | `app/skills/compare.py`、`skills/literature-compare/SKILL.md` |
| E | 元数据工具 / MCP | `app/tools/metadata.py`、`mcp_server/` |
| F | 单 Agent 与 trace | `app/agent/`、`traces/` |

按 SDD 顺序先写：

1. `specs/literature-assistant/spec.md`（需求与验收标准）
2. `specs/literature-assistant/design.md`（架构、数据流、算法）
3. `specs/literature-assistant/tasks.md`（12 个主任务 / 49 个子任务）
4. 再进入编码。

---

## 二、关键决策与理由

| 决策 | 理由 |
| --- | --- |
| 零 Web 框架，用标准库 `http.server` | 本机没有 FastAPI/Flask，标准库零安装、跨机器可跑 |
| BM25 而非向量模型 | 5 篇语料规模足够；不下载模型、离线可跑；引用可回溯 |
| 抽取式回答而非生成式 | 满足“不生成正文、不改写原文”的边界；引用可核对 |
| `pdfplumber` + `x_tolerance=1.2` | 默认参数会把英文单词粘连，1.2 能恢复空格 |
| 本地 `metadata.json` | 运行时不联网，符合“不接入搜索/爬虫” |
| LLM 只做可选增强 | 无 Key 也能完整验收；有 Key 自动升级 |

---

## 三、问题与修复记录

### 1. PDF 单词粘连

现象：`Retrievalinopen-domainQA` 这类粘连文本无法检索。

处理：对比 `pdfplumber` 默认、`x_tolerance=1.2`、`layout=True`、`pypdf` 四种方式，最终选 `x_tolerance=1.2`，与 `pypdf` 质量一致且保留页码。

### 2. 章节标题带大写编号

现象：`2 RELATED WORKS`、`5.1 EXPERIMENTAL DETAILS` 未被识别，大量片段落到 `Front Matter`。

处理：扩展章节别名（related works、experimental details、conclusions、references、appendix 等）。

### 3. 双栏按列解析（已否决）

尝试按页面中线切左右栏提取。结果：行被切碎，标题与正文顺序反而更差。**否决**，保留默认解析。

### 4. Self-RAG 被识别成 RAG

现象：问 `Self-RAG` 时回答来自 RAG 那篇。

原因：别名 `rag` 匹配到了 `self-rag` 中的 `rag`。

处理：改为词边界匹配 `(?<![-a-z0-9])alias(?![-a-z0-9])`，并按别名长度降序优先匹配。修复后回答正确来自 Self-RAG 的 Conclusion。

### 5. 参考文献污染速读卡

现象：PaperQA 的“方法”取到了第 17 页参考文献里被引论文的摘要。

处理：

1. 索引层把论文后 35% 的片段标记为 `is_reference`（Conclusion/Limitations 除外）。
2. 速读卡跳过 `is_reference` 与 `is_table` 片段。
3. 检索层跳过参考文献、表格片段降权 0.3。

### 6. 速读卡“方法”和“结论”重复

现象：两个字段引用同一句话。

处理：`build_skim` 维护 `used_quotes`，字段之间去重；章节权重从 0.5 提高到 1.0，让 Method 章节优先。

### 7. Trace 步骤不足

现象：单测要求至少 3 步，实际只有 2 步。

处理：新增 `select_capability` 步骤；`tracer.complete` 自动补 `check_termination`。

### 8. 拒答正则漏掉“全文翻译”语序

现象：“把这篇论文全文翻译成中文”未被拦截。

处理：正则改为同时匹配“翻译…全文”和“全文…翻译”。

---

## 四、语料切换记录

2026-11-30 用户提供课程素材，要求把语料换成本专业的论文。素材实际包含 5 篇 3D 室内场景生成 / 语言引导布局论文：

1. Global-Local Tree Search in VLMs for 3D Indoor Scene Generation（2025）
2. LayoutGPT（2023）
3. SAGE（CVPR 2026）
4. LayoutVLM（CVPR 2025）
5. Holodeck（CVPR 2024）

同步改动：

- 重新生成 `data/metadata.json`，标题/作者/年份/发表信息从 PDF 首页整理
- 重建索引（331 个片段）
- 更新论文别名、前端示例问题与默认选择
- 更新测试断言（26 项测试重新跑通）
- 重新生成 3 条 trace（qa / skim / compare）

换语料过程中发现 LayoutGPT 的方法句混入公式下标（`j j j j`），增加了“单字母 token 占比过高即视为噪声”的过滤规则。

---

## 五、验收记录

| 验证项 | 结果 |
| --- | --- |
| 5 篇 PDF 解析 | 通过，页数 10–26 |
| 索引构建 | 331 个片段，参考文献 114 个已标记 |
| 单元测试 | 26 项全部通过（`python -m unittest discover -s tests -v`） |
| 概念问答 | LayoutGPT 命中 Introduction / Method |
| 速读卡 | 六字段有值，附页码与章节 |
| 对比表 | 2 篇生成四列 |
| 元数据 | 5 篇均可查 |
| 边界拒答 | 改写、全文翻译、联网、10 篇批量均拦截 |
| Trace | 3 条真实运行记录已归档 |

---

## 六、AI 使用的边界

- AI 负责：规格与方案初稿、代码实现、测试与修复、文档整理。
- 用户负责：确定目标与边界、确认技术路线、最终验收。
- 所有引用均来自论文原文，AI 不生成论文正文、不改写原文。
- 运行时不需要 AI 接口；LLM 仅为可选的回答增强，默认关闭。

---

## 六、Git 提交

提交历史见仓库根目录：

```bash
git log --oneline
```

本项目代码、规格、技能包、trace、测试与文档均随仓库提交。