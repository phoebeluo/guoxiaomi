# 果小蜜 · LangChain v1 主线计划

> 版本：2026-11-24
> **前置条件：先完成 `LangChainv1学习计划.md` 的全部阶段（S0–S8）验收，再执行本计划。** 用户明确要求「先学习，学完再进行项目」；本计划不是学习材料。
> 学习目标已对齐 JD：LangGraph 深入（StateGraph / 条件分支 / 并行 / 持久化 / MessageGraph 弃用）、LangChain、AgentScope 2.x。JD 的「实际项目落地经验」只能由本主线 M-LC1–M-LC4 兑现。
> 决定：**LangChain v1 + LangGraph 是果小蜜主线的默认实现**。项目定位、README、面试话术全部按「用了 LangChain」重写。
> 排期方式：里程碑驱动，不按时间。每步有验收，没达标不进下一步。
> 工程决策：保留 `AGENT_IMPL=legacy` 作为**可回退对照**，但默认走 langchain。这是工程保险，不是立场犹豫。

---

## 0. 定位重写

果小蜜的新定位：

> 一个基于 **LangChain v1 + LangGraph**、阿里云百炼的水果电商客服智能体。重点不在「能聊」，而在**每个结论都有可复现的数字**：60 题评测集、可审计的金标、把判据本身也当被测对象的纪律。框架层做了 legacy / langchain 同口径对照，让「用框架」这件事本身也有数字支撑。

### 0.1 双实现开关（默认 langchain）

```
AGENT_IMPL=langchain   默认，主线实现（LangChain v1 + LangGraph）
AGENT_IMPL=legacy      原自研循环，保留作回退与同口径对照
```

两套共用：`core.retrieve`、`rag.prompt.SYSTEM_PROMPT`、`agent.tools` 的三个业务函数、`eval/cases.jsonl`、判据 `judge()`、冻结语料指纹。
**只换模型接口与编排层**，评测资产、语料、题库一个字不动。

**为什么保留 legacy 开关**：不是因为不敢换，而是因为果小蜜最值钱的是「数字可复现」。留一个开关就能在同一套题上同时跑两套实现，得到一条别人没有的结论——「框架到底带来了什么、代价是什么」。这本身就是简历素材。

### 0.2 三层接入（按顺序，不要跳）

| 层 | 加什么 | 验收点 |
|---|---|---|
| **L1 模型层** | `ChatOpenAI` 替代原生 openai client | 同题 system 字符数差 ≤ 1%、注入篇名一致、答案通过率与 legacy 一致或差异有归因 |
| **L2 编排层** | `create_agent` + `@tool` 替换 `agent/loop.py` 的两轮工具循环 | `eval/tool_cases.jsonl` 六错误码全保留；必调/不该调判定一致 |
| **L3 状态层** | `InMemorySaver` + `thread_id` + `HumanInTheLoopMiddleware` | 换 `thread_id` 不串线；中断可恢复；进程重启丢数据写明边界 |

### 0.3 必须同步改的文档（代码落地后再改，不要先改）

| 位置 | 现状 | 改成 |
|---|---|---|
| `README.md:6` | 「不依赖 LangChain 等框架」 | 「基于 LangChain v1 + LangGraph，保留 legacy 开关做同口径对照」 |
| `README.md:142` | 「LangChain：抽象成本高于收益」 | 改为「为什么保留 legacy 开关：同口径对照 + 可回退；框架层的实测结论见报告」 |
| `README.md` 结构 | 无 langchain 入口 | `langchain_agent/` 目录说明 + `AGENT_IMPL` 切换命令 |
| `README.md` 路线图状态 | 无框架层 | 加一行「LangChain 主线接入（进行中）」 |
| 面试问答 A1 | 「和 LangChain RAG 项目有什么不同」 | 补一句「我现在也用了 LangChain，区别依然在证据和口径」 |
| 面试问答 E1【必背】 | 「为什么不用 LangChain」 | 改为「为什么主线用 LangChain、为什么还留 legacy 开关」 |
| 面试问答第四节红线 | 「精通 LangChain / 没用过」 | 删掉「没用过」；改为「不写精通；实现了 L1–L3，能讲清每层的代价」 |
| 面试问答 5 分钟版 | 取舍段落 | 加「框架层对照」成为第四个可讲的点 |

---

## 1. 目标状态：做完能写什么

### 1.1 简历可写（占位符必须换成实测值）

- LangChain v1 + LangGraph 重构果小蜜编排层：`ChatOpenAI` 百炼接入 + `create_agent/@tool` 工具编排 + `InMemorySaver/thread_id` 会话隔离 + HITL 人工确认；legacy 同口径 A/B，60 题通过率 XX% / XX%（待实测）。
- 自建 function calling 循环迁移至 v1 `create_agent`：保留 6 个工具错误码统计，工具选择/参数/完成率口径迁移前后一致；三维 A/B 报告落 `eval/reports/`，失败标 `_INVALID`。

> 压缩原则：一条 bullet = 一个技术动作 + 一个数字证据。删掉的是「替代已废弃 API」「写入报告」这类过程说明——面试官看的是结果，过程留到 §1.4 详细版和面试口述。

### 1.2 技能栏白名单

| 可以写 | 不可以写 |
|---|---|
| LangChain v1（`create_agent` / `@tool` / `ChatOpenAI`） | 精通 LangChain |
| LangGraph（`InMemorySaver` / `thread_id` / middleware） | 生产级 Agent 平台经验 |
| 阿里云百炼 OpenAI 兼容模式接入 | 多 Agent 协同 / 大规模编排 |
| Function Calling 工具编排与错误码设计 | LangSmith 深度使用（除非真接了并留下报告） |

### 1.3 完成判据

1. 默认（`AGENT_IMPL=langchain`）一条命令跑通闭环，不依赖 Streamlit / Flask。
2. 127 项 pytest 仍全绿，语料 SHA-256 指纹不变（legacy 与 langchain 两套都要测）。
3. L1 的答案通过率与 legacy 一致；若不一致必须归因，不许含糊过去。
4. 至少抓到一次真实的框架层失败并归因（错误码丢失 / 消息结构变化 / token 膨胀均可）。
5. README 与面试话术同步，红线表里不再出现「没用过 LangChain」，E1 变成「为什么用」。

### 1.4 简历落位三分法（2026-11-24 补充）

**原则：项目涉及的技术一个都不丢，但分三个位置写。§1.2 是「能不能写」的白名单，本节决定「写在哪里」。**

| 位置 | 写什么 | 数量 | 判定标准 |
|---|---|---|---|
| **技能栏** | 能力域（如「信息检索」「RAG 全链路」「评测体系」） | 6–8 项 | 能讲原理、能改代码、能解释取舍 |
| **项目描述** | 具体技术名 + 实测数字 | 越全越好 | 仓库里有证据（代码 / 报告 / 测试） |
| **不写** | 没做、没证据、没亲手接过的 | 0 | 写了就会被追问，答不上来是净扣分 |

因果：面试官按技能栏提问，不按项目描述提问。技能栏一个词 = 一个追问入口；项目描述一条证据 = 一个加分项。两者的最优长度相反。

**技能栏建议（LangChain 项待 M-LC3 做完再写入）**

> Python · 信息检索（BM25 / 向量检索）· RAG · Function Calling / 工具编排 · LLM 应用评测 · 服务化（Flask / SSE）· LangChain v1 + LangGraph*

**项目描述模板 · 数字密集版（2026-11-24 改）**

> 所有数字均出自 `README.md` / `eval/reports/`，无一编造。口径统一沉到脚注，不塞在每行括号里破坏密度；**脚注不可删**。

**果小蜜 · 水果电商客服智能体** ｜ Python · RAG · LangChain v1 + LangGraph

**RAG 检索**
45 → 346 篇（7.7×）四档对照 · 块级 R@5 恒定 95.8% · MRR 0.851 → 0.880
理想检索 100% vs 真实 BM25 98% · 失效收敛至 1/52 题（#6）
2,562 块 · numpy 余弦 3 ms · 零向量库依赖
三路检索 × 48 题：45 篇档语义 95.8% > RRF 93.8% > BM25 89.6%；346 篇档反转，RRF 95.8% 最优
BM25 `b ∈ {0.5, 0.75, 1.0}` × 346 篇 × 48 题 = 9 组：R@5 恒定 95.8%，MRR 0.892 / 0.880 / 0.880 → 否决表面最优
R@3 = R@5 = R@10 = 95.8% → rerank 机制无效，非成本问题

**Prompt 与拒答**
system 33,211 → 5,780 字符 · 压缩 5.4–5.8× · 线上离线单一常量
未召回组 token 覆盖率 13% vs 已召回组 45% → 瓶颈是词汇鸿沟，不是语料规模
5 条能力边界规则 · 误拒 0/54 · 库外拦截 3/6 · 余弦区间 0.479–0.992 与 0.654–0.898 完全交叠 → 阈值法不可行
40 条 OOD：出处越界 0% · 禁用话术 2%（1/40）· 零命中自造出处 0/12

**工具与 Agent**
3 个可兑现工具 · 六错误码 · 多轮 tool_calls 回灌 · 21 条用例 × 4 维 = 100%
403/429 降级链 · 实际回答模型逐条留痕 · `qwen-plus-2025-07-28` 下线 404 已复现
LangChain v1 三层接入：ChatOpenAI → create_agent + @tool → InMemorySaver + thread_id + HITL
legacy / langchain 同口径 A/B：XX% / XX% · system 字符数差 ≤ 1% 门槛（待 M-LC4 实测）

**评测与服务**
60 题（54 事实 / 5 规则 / 1 边界）· 8 题封存留出集 · 金标审计 54/54 · 0 冗余 / 0 污染
22 例判据回归 · J1/J2 修复后 4 份历史报告全量重判 · 127 项 pytest · 14 项零成本自检 · 12 个校验器
Flask REST / SSE · 5 档并发 × 40 请求 · 109.8 QPS / P99 79 ms（mock，单 worker）· 拐点 8–16
MAX_INFLIGHT=8 入口信号量 · 503 + Retry-After · MySQL 8.0.12 双后端实跑

**口径脚注（必带，不可删）**
数据截至 2026-11；检索类零 API 成本；端到端模型 qwen3.7-plus（52 题）/ qwen3.8-max-0902（21 条工具、40 条 OOD）；system 压缩与 QPS 为 mock / 离线口径；跨模型、跨题数不可直接比较；完整报告见 `eval/reports/`。

**落位纪律**：`create_agent` / `@tool` / `ChatOpenAI` / `InMemorySaver` 这类 API 名写进项目描述，不写进技能栏；技能栏只保留能覆盖它们的能力域名称。不把「没用过」写进任何一栏——改用「做完 L1–L3 并能讲清每层代价」作为写入条件。

---

## 2. 环境：备份已完成，下一步装包

现有 `.venv`：Python 3.14.7，pip 26.2.1。conda 在 `D:/mini-conda3/Scripts/conda`。
**依赖清单已备份**：`docs/requirements-backup-20261124.txt`（59 行），2026-11-24 完成。

### 2.1 装包顺序（不要跳）

1. ✅ **备份依赖清单** —— 已完成。
2. 在现有 `.venv` 增量安装：`pip install -U langchain langgraph langchain-openai`，装完跑 §2.2 验证，再跑 127 项 pytest。
3. 若 Python 3.14 下依赖冲突 / 装不上 / pytest 挂了无法恢复 → 用 conda 建 Python 3.12 全量环境：
   ```bash
   conda create -n gxm-langchain python=3.12 -y
   conda activate gxm-langchain
   pip install -r requirements.txt -r requirements-dev.txt
   pip install -U langchain langgraph langchain-openai
   ```
   这套环境同时能跑 legacy 和 langchain 两个分支。
4. **把实际生效的版本号写进 `langchain_agent/README.md`**。只要求 `langchain>=1.0`，不抄教程里的固定版本号。

> 环境名 `gxm-langchain` 是建议值，可按你的命名习惯改。

### 2.2 装完立刻验证

```bash
pip show langchain langgraph langchain-openai
python -c "from langchain.agents import create_agent; from langchain_core.tools import tool; from langchain_openai import ChatOpenAI; from langgraph.checkpoint.memory import InMemorySaver; from langchain.agents.middleware import HumanInTheLoopMiddleware; print('ok')"
E:/Projects/guoxiaomi/.venv/Scripts/python.exe -m pytest
```

### 2.3 百炼接入（阿里云官方文档口径，已核实）

```python
import os
from langchain_openai import ChatOpenAI

llm = ChatOpenAI(
    api_key=os.getenv("DASHSCOPE_API_KEY"),
    base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
    model=os.environ["LLM_MODEL"],
    temperature=0,
)
```

模型名**不写死**（主轨踩过 `qwen-plus-2025-07-28` 下线 404 的坑）；报告里记「实际回答的模型」，沿用 `agent/llm.py` 的降级留痕纪律。

### 2.4 v0 教程 API 对照（看到左边就关掉）

| 旧写法 | v1 写法 |
|---|---|
| `LLMChain` / `RetrievalQA` | `model.invoke()` 或显式三段 |
| `initialize_agent` / `create_react_agent` | `from langchain.agents import create_agent` |
| `ConversationBufferMemory` | `InMemorySaver` + `config={"configurable": {"thread_id": ...}}` |
| `PromptTemplate` | `from langchain_core.prompts import ChatPromptTemplate` |
| 前/后处理 hook | `from langchain.agents.middleware import ...` |

网上有 `create_agent(llm=..., prompt=..., memory=True, max_iterations=3)` 这种写法，**不是 v1 签名**。v1 是 `create_agent(model=..., tools=[...], system_prompt=..., middleware=[...])`。装完以实际版本文档为准。

---

## 3. 目录与文件清单

```
guoxiaomi/
  langchain_agent/            ← 新增：所有 LangChain 代码只在这里
    __init__.py
    config.py                 读 .env，锁模型名 / 版本 / TOPK=3 / AGENT_IMPL
    model.py                  ChatOpenAI 百炼接入 + 实际模型留痕
    tools.py                  用 @tool 包 agent.tools 三个函数，保留六错误码
    graph.py                  create_agent + middleware + InMemorySaver
    cli.py                    命令行驱动单题 / 子集（不依赖 UI）
    README.md                 版本、复现命令、与 legacy 的关系
    tests/                    自己的 pytest，不混进主轨 127 项
  core.py                     ← 只加一处：按 AGENT_IMPL 分发，默认 langchain
  agent/loop.py               ← 不动（legacy 实现）
  agent/tools.py              ← 不动（业务函数被 @tool 包装复用）
  rag/prompt.py               ← 不动（唯一 prompt 常量，两套共用）
  tools/eval_langchain_ab.py  ← 新增 A/B 评测器，不改 eval_run.py
  eval/reports/langchain_ab_YYYYMMDD.md / .json
  docs/requirements-backup-20261124.txt  ← 已完成的环境备份
```

**`core.py` 的改动只有一处**：`call_llm()` 内部按 `AGENT_IMPL` 分发，默认 langchain。`app.py` / `api.py` 一行不用改。

---

## 4. 里程碑

### M-LC0 · 装包与版本锁定
- 做：§2.1 第 2–4 步 + §2.2 验证；版本号写进 README。
- 验收：import 全过；**现有 127 项 pytest 全绿**。
- 不过：退 conda 3.12 全量环境，不删现有 `.venv`。

### M-LC1 · L1 模型层
- 做：`langchain_agent/model.py` 用 `ChatOpenAI`；`core.call_llm` 加分发开关（默认 langchain）；先只跑单题。
- 验收：同题 legacy / langchain 的 system 字符数差 ≤ 1%、注入篇名一致、模型名一致；答案通过率一致。
- 不过：token 系统性偏高就查 `ChatOpenAI` 是否多传参数，记录差异。

### M-LC2 · L2 编排层
- 做：三个业务函数用 `@tool` 包装；`create_agent(model=llm, tools=[...], system_prompt=SYSTEM_PROMPT)`；替换两轮工具循环。
- 最小骨架（自己敲，不要整段复制）：
  ```python
  from langchain.agents import create_agent
  from langchain_core.tools import tool

  @tool
  def check_delivery(district: str) -> str:
      """查询配送范围、时效与运费"""
      ...

  agent = create_agent(model=llm, tools=[check_delivery], system_prompt=SYSTEM_PROMPT)
  r = agent.invoke({"messages": [{"role": "user", "content": "武侯区能送吗"}]})
  ```
- 验收：`eval/tool_cases.jsonl` 六错误码全保留；必调/不该调判定一致；打印 `r["messages"]` 能说清每轮模型收到几条。
- 不过：错误码被吞就是一次真失败，**写进报告**，别悄悄改判据。

### M-LC3 · L3 状态与人工确认
- 做：`InMemorySaver` 在 `compile(checkpointer=...)` 时接入；`thread_id` 走 `config={"configurable": {"thread_id": "..."}}`；`HumanInTheLoopMiddleware(interrupt_on={...})`；恢复字段**装完查对应版本官方文档**，不凭记忆写。
- 验收：换 `thread_id` 不串线；同 `thread_id` 多轮续上；中断可恢复；进程重启丢数据写明边界。
- 不过：HITL 调不通就砍掉，只留 `thread_id`。不硬堆中间件。

### M-LC4 · 框架层对照评测
- 做：`tools/eval_langchain_ab.py`，复用 `judge()` 与 `tool_cases.jsonl`，跑 12 题冻结子集。
- 验收：报告含三维度数字 + 归因 + 口径锁定清单；失败运行改 `_INVALID`。
- 不过：额度不够降题数并标分母，**不与历史 52 题数字合并**。

### M-LC5 · 对外呈现同步
- 做：按 §0.3 表格逐条改 README 与面试话术。
- 验收：`grep -r "没用过\\|不依赖 LangChain\\|为什么不用" README.md docs/` 无冲突表述。

---

## 5. 评测设计

### 5.1 子集（12 题，冻结）
| 构成 | 数量 | 来源 | 测什么 |
|---|---:|---|---|
| 事实题 `has` + `counted=true` | 8 | `eval/cases.jsonl` 非留出集分层抽 | 答案通过率 |
| 库外题 `none` | 2 | 同上 | 该拒答时是否拒答 |
| 工具用例 | 2 | `eval/tool_cases.jsonl`（1 必调 + 1 不该调） | 工具选择与错误码 |

**先算再跑**：先用 1 题记录 `in_tokens + out_tokens` × 12，与剩余额度比；不够降到 8 题并写分母。账号是 `FreeTierOnly` 不可充值，主轨已因额度把全量降级为 10 题子集，这次不享有特权。

### 5.2 三维度
1. 答案通过率：复用 `tools/eval_run.py` 的 `judge()`，判据和否定语境处理不重写。
2. 工具调用正确率：选择 / 参数 / 错误码，复用主轨统计口径。
3. 状态行为：`thread_id` 隔离 + 中断恢复，只记行为是否符合预期，不算通过率。

### 5.3 口径锁定清单（报告逐条写）
模型名与实际回答模型 · 日期 · 题集版本与分母 · system 字符数（legacy vs langchain）· 注入篇名集合 · 判据版本（`tools/test_judge.py` 22 例须先全绿）。

### 5.4 失败纪律
报告路径 `eval/reports/langchain_ab_YYYYMMDD.md` + 同名 `.json`（存回答原文供离线重判）；失败改 `*_INVALID`，不覆盖有效报告；判据改了先跑 `tools/test_judge.py` 再离线重判，不必重跑 API。

---

## 6. 风险与红线

| 风险 | 触发 | 处理 |
|---|---|---|
| Python 3.14 装不上 | pip 冲突 | 退 conda 3.12 全量环境；不删现有 `.venv` |
| v0 教程污染 | 抄到 `create_react_agent` | 按 §2.4 对照；装完先 import 验证 |
| prompt 漂移 | system 差 > 1% | 判定口径不可比，不合并引用 |
| 错误码丢失 | `@tool` 吞掉结构化错误 | 记为真失败并归因，这是素材 |
| 额度超支 | 12 题预估 > 剩余 | 降题数并标分母，先算再跑 |
| HITL 调不通 | API 与记忆不符 | 砍 HITL 留 thread_id，不硬堆 |
| 表述过头 | 写「精通」「生产级」 | 按 §1.2 白名单 |
| 误称持久化 | `InMemorySaver` 重启丢数据 | 明确写「内存检查点，未接持久化后端」 |

**三条红线：**
1. 不改 `data/docs/` 任何一个字（冻结指纹）。
2. 不改 `eval/cases.jsonl`（题库定型）。
3. 不把 legacy 与 langchain 两套不同口径的数字放在同一张表里合并引用；报告里必须写清各自口径。

---

## 7. 交付物

**代码**：`langchain_agent/` 全部文件；`core.py` 一处开关；`tools/eval_langchain_ab.py`。
**数字**：框架层对照报告一份（三维度 + 差异归因 + 口径清单）。
**文档**：README（定位/结构/复现/取舍/已知边界/路线图）与面试问答（A1、E1、5 分钟版、红线、文件对照表）同步更新；`docs/requirements-backup-20261124.txt`。

**面试话术（E1 新版骨架，自己填实测）**：

> 现在主线我用的是 LangChain v1 + LangGraph。分三层接的：模型层 `ChatOpenAI` 接百炼；编排层 `create_agent + @tool` 替掉原来手写的 function calling 循环；状态层用 `InMemorySaver + thread_id` 做会话隔离，加了人工确认。
>
> 我保留了原来那套自研实现，用 `AGENT_IMPL` 开关切换。不是为了骑墙，是因为果小蜜最值钱的是数字可复现——留着旧实现，就能在同一套 60 题上回答「框架到底带来了什么、代价是什么」。实测结果是（填数字与归因）。
>
> 我一般在简历里写「用 LangChain 做了编排和状态管理」，不写「精通」——因为我清楚哪几层是我自己接的、哪几层还在框架内部我没读过源码。

---

## 8. 与上一版计划的关系

本文件取代 `果小蜜-LangChainv1旁轨计划.md` 和 `果小蜜-LangChainv1主线接入计划.md`。用户明确要求：**加 LangChain、用 LangChain、定位可以改**。故定位从「不依赖框架」改为「LangChain 主线 + legacy 对照」。上一版文件保留作决策记录，不再执行。

**创建**：2026-11-24
**依据**：`README.md`；`docs/果小蜜-主轨逐日计划.md`；`docs/果小蜜-面试问答准备.md` A1 / E1 / 红线；阿里云百炼 LangChain 接入文档；LangChain v1 官方 middleware / LangGraph persistence 文档。
