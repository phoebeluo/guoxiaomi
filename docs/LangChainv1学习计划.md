# 主流 Agent 框架学习计划（LangGraph 深入 + LangChain + AgentScope）

> 版本：2026-11-24（重写）
> 目标口径：对齐 JD「深入掌握 LangGraph，理解 StateGraph / MessageGraph / 并行执行 / 条件分支，有实际项目落地经验；熟悉 langchain、langgraph、agentscope 等主流框架」。
> 前提：**先学习，学完再进行项目**。本计划全部验收通过后，才执行 `果小蜜-LangChainv1主线计划.md`。
> 排期：里程碑驱动，不按时间。每步有验收，没达标不进下一步。

---

## 0. 先划清边界：JD 的哪些话能靠学习兑现

**必须诚实区分，否则简历会写假话。**

| JD 原文 | 学习计划能给什么 | 不能给什么 |
|---|---|---|
| 深入掌握 LangGraph（StateGraph / 并行 / 条件分支） | S2–S6 全部概念 + toy 图实操，验收靠"不看文档能画出来" | 「深入」不是看完文档，是能解释 super-step、reducer 冲突、interrupt 恢复 |
| 理解 MessageGraph | S6 专题：概念 + 等价写法 + **v1 已弃用**的事实与原因 | 不能声称"我用 MessageGraph 做过项目"——v1 里它已弃用 |
| 熟悉 langchain / langgraph / agentscope | S7 + S8 三框架都跑通，能讲选型差异 | 「熟悉」不等于「精通」，不写精通 |
| **有实际项目落地经验** | **学习计划给不了** | 只能由果小蜜主线 M-LC1–M-LC4 的真实代码 + A/B 报告兑现 |

**结论**：学完本计划你能达到"框架层面能讲清、能独立搭图"，但 JD 里的"实际项目落地经验"必须在果小蜜上补完才能写。这一条我会在第 4 节给出衔接路径。

---

## 1. 环境与资料

### 1.1 环境（两个，互不污染）

```bash
D:/mini-conda3/Scripts/conda.exe create -n gxm-learn python=3.12 -y
D:/mini-conda3/Scripts/conda.exe activate gxm-learn
pip install -U langgraph langchain langchain-core langchain-openai

:: AgentScope 单独环境，避免依赖冲突
D:/mini-conda3/Scripts/conda.exe create -n gxm-as python=3.12 -y
D:/mini-conda3/Scripts/conda.exe activate gxm-as
pip install -U agentscope
```

**版本约束（已核实，装前再 `pip index versions` 确认）**：
- LangGraph v1 要求 Python ≥ 3.10；AgentScope 2.x 要求 Python ≥ 3.11 → 3.12 通用。
- AgentScope **2.x 与 1.x 不兼容**，API 全变。装完先看 `pip show agentscope`，版本是 1.x 就重装 2.x。
- 现有果小蜜 `.venv`（3.14.7）**不动**。

**验收**：
```bash
python -c "from langgraph.graph import StateGraph, START, END; from langgraph.types import Send, Command; from langchain.agents import create_agent; print('ok')"
```
另一个环境：`python -c "import agentscope; print(agentscope.__version__)"` → 必须 2.x。

### 1.2 官方资料（只认这些）

- `docs.langchain.com/oss/python/langgraph/graph-api` —— **核心**：StateGraph / reducer / Send / Command / super-step
- `docs.langchain.com/oss/python/migrate/langgraph-v1` —— **MessageGraph 弃用说明**、迁移对照
- `docs.langchain.com/oss/python/langgraph/add-memory` —— checkpointer / `thread_id`
- `docs.langchain.com/oss/python/langchain/agents` —— `create_agent`
- `docs.langchain.com/oss/python/langchain/middleware` —— 内置中间件
- `docs.agentscope.io` —— AgentScope 2.x（选对文档版本，1.x 文档别看）

**看到这些词立刻关页面**：`create_react_agent`（v1 弃用）、`AgentState` 旧位置、`initialize_agent`、`LLMChain`、`RetrievalQA`。

### 1.3 练习目录

`E:\Temporary Files\langchain-learning\`（一次性，学完即弃；正式代码在果小蜜重写）。

---

## 2. 阶段

### S0 · 一次调用的消息结构（零 API）

**为什么**：所有框架的公共地基。不懂 messages 怎么拼，后面调试全靠猜。

**做**：`ChatOpenAI` 接百炼（OpenAI 兼容端点，key 从环境变量读）；手工构造 `messages`，分别 `invoke` / `stream`；打印 `AIMessage` 的 `content` / `tool_calls`。

**验收**：不看代码画出一次 invoke 的消息序列；说清 system / user / assistant / tool 各是什么。

---

### S1 · StateGraph 状态模型（零 API，纯 Python）

**为什么**：这是"深入掌握 LangGraph"的地基，也是 JD 第一个关键词。核心是 state channels 和 reducer——90% 的并行 bug 都出在这里。

**做**：
- 用 `TypedDict` 定义 state；观察默认 reducer 是 last-write-wins。
- 给一个字段挂 `Annotated[list, operator.add]`，看两次更新如何从覆盖变成追加。
- 用 `add_messages` 和 `MessagesState` 跑一轮消息追加，观察按 ID 更新与去重。
- 故意让两个并行节点写同一个**没挂 reducer**的键，抓 `InvalidUpdateError`。

**最小骨架**（自己填）：
```python
from typing import Annotated
from typing_extensions import TypedDict
from operator import add
from langgraph.graph import StateGraph, START, END

class State(TypedDict):
    foo: int
    bar: Annotated[list[str], add]   # 追加而非覆盖
```

**验收**：能说清 channel / reducer / 默认覆盖语义；能解释为什么并行写必须挂 reducer；能解释 `add_messages` 比裸 list 多做了什么。

**不过怎么办**：先打印每一步 state 快照，别猜。

---

### S2 · 节点、边与条件分支（零 API）

**为什么**：JD 关键词"条件分支"。这是图区别于线性链的地方。

**做**：
- `add_edge` 固定边、`add_conditional_edges` 路由函数 + 映射字典。
- 条件入口点（从 `START` 加条件边）。
- 用 `Command(update=..., goto=...)` 在一个节点里同时改状态 + 路由。
- 造一个循环：条件边指回上游节点，设终止条件防死循环。

**验收**：不看文档能画出"条件分支 + 回环"的图；能说清 `Command` 与 `add_conditional_edges` 各适合什么场景。

---

### S3 · 并行执行与 Send（零 API）

**为什么**：JD 关键词"并行执行"。LangGraph 的并行有两种，面试常考区别。

**做**：
- **固定并行边**：一个节点有多条出边 → 下一 superstep 并行执行。
- **Send 动态 fan-out**：`from langgraph.types import Send`，条件边返回 `Send` 列表，实现 map-reduce（运行时才知道几个分支）。
- 结果字段挂 `operator.add` reducer 收集并行写入，打印结果（注意顺序不定）。
- 去掉 reducer 再跑一次，抓错误并归因。

**最小骨架**：
```python
from langgraph.types import Send

def fan_out(state):
    return [Send("square", {"item": i}) for i in state["items"]]

builder.add_conditional_edges(START, fan_out, ["square"])
```

**验收**：能说清 super-step（并行节点同一步，串行节点不同步）；能说清"并行边 vs Send"的适用差异（固定集合 vs 运行时数量）；能解释结果顺序为什么不保证。

---

### S4 · 持久化、thread_id 与中断恢复（少量 API）

**为什么**：LangGraph 与"能聊天的 demo"的分界线，也是果小蜜主线 M-LC3 要用的。

**做**：
- `InMemorySaver` 配到 `compile(checkpointer=...)`；`config={"configurable": {"thread_id": "..."}}` 跑多轮。
- 换 `thread_id` 验证不串线。
- `interrupt_before` / `interrupt_after` 设断点，`Command(resume=...)` 恢复。
- **记录边界**：内存检查点进程重启即丢。

**注意**：`Command(resume=...)` 的准确字段以本地版本官方文档为准，装完查、写进笔记，不凭记忆。

**验收**：换 `thread_id` 不串线；同 `thread_id` 多轮续上；中断后能恢复；能说清 checkpointer 与 store（长期记忆）的区别。

---

### S5 · MessageGraph 专题（零 API，JD 点名）

**为什么**：JD 写了 MessageGraph，但它在 **LangGraph v1 已弃用**。必须学，但学的是"概念 + 等价写法 + 弃用原因"，不是拿它做项目。

**做**：
- 读官方 `langgraph-v1` 迁移页的 deprecation 表，确认 `MessageGraph → StateGraph with a messages key`。
- 用 `StateGraph(MessagesState)` 重写一个消息图，验证功能等价。
- 对比：MessageGraph 只有 messages 通道；StateGraph 可带任意业务字段（如 `user_id` / `context`）。

**面试话术（自己背熟，不要照抄）**：
> MessageGraph 本质是把 state 固定成 messages 列表的 StateGraph。v1 把它弃用了，因为真实 Agent 需要的不只是消息——还要带业务字段、自定义 reducer、条件路由。现在统一用 `StateGraph` 加 `messages` 键配 `add_messages`，能力是 MessageGraph 的超集。我知道它弃用，但理解它的状态演进语义。

**验收**：能说清 MessageGraph 与 MessagesState 的关系；能说清弃用原因；**不声称用它做过项目**。

---

### S6 · LangChain 上层：create_agent / @tool / middleware（少量 API）

**为什么**：LangChain 1.0 的 `create_agent` 底层就是 LangGraph。先学完 S1–S5 再看这层，能看懂它在内部搭了什么图。

**做**：
- `@tool` 包装两个 toy 函数；`create_agent(model=llm, tools=[...], system_prompt=..., middleware=[...])`。
- 打印 `result["messages"]`，逐轮数消息条数。
- 试 `HumanInTheLoopMiddleware` / `SummarizationMiddleware`，观察挂点。
- 用 Pydantic + `ToolStrategy` 做结构化输出。

**验收**：能说清 `create_agent` 内部的模型→工具→回灌循环；能说清 middleware 挂在循环哪一步；结构化输出不靠提示词碰运气。

---

### S7 · AgentScope 2.x（独立环境，少量 API）

**为什么**：JD 点名"熟悉 agentscope"。当前是 2.x，与 1.x 全部不兼容，很多中文教程还是 1.x。

**做**（按官方 2.x 文档）：
- SDK 基元：Model / Agent / Toolkit / Message / Memory / Workspace / Middleware / Permission。
- 建一个 Agent，配 DashScope 模型 + 一个 Python 工具，跑 `reply` / `reply_stream`。
- Toolkit 接一个 MCP server（STDIO 或 HTTP，按 2.x 文档的生命周期要求）。
- 结构化输出：`structured_schema` 传 Pydantic 模型。
- 权限 + HITL：让一个工具调用触发审批。
- Agent Team：leader + worker 多智能体协作跑一轮。
- 可选了解：RAG、长期记忆（ReMe / Mem0）、Agent Service + WebUI、沙箱执行。

**验收**：能独立跑通"单 Agent + 工具 + HITL + 多 Agent"；能说出 AgentScope 2.x 与 LangGraph 的定位差异——**LangGraph 是低层图编排运行时，AgentScope 2.0 是带服务化 / 权限 / 沙箱的 Agent Harness**。这条是"熟悉多个框架"的关键证据。

**不过怎么办**：文档版本选错是最常见失败；先确认 `pip show agentscope` 是 2.x，再看对应版本文档。

---

### S8 · 综合落地练习（少量 API）

**为什么**：检验"会用"而不是"看过"，同时为真正的落地经验做预演。

**做**：
- 用 toy 数据搭一个完整应用：StateGraph 图（条件分支 + Send 并行 + checkpointer + 中断恢复）+ LangChain 工具 + 一个对比用的 AgentScope Agent。
- 固定 5 题跑一遍，逐题记录结果与失败归因。
- 写一页 README：环境命令、运行命令、预期输出、三框架各自适合什么场景。

**验收**：别人照 README 能跑起来；5 题能逐题解释；至少抓到一次真实失败并归因。

**重要**：这是 **toy 落地练习，不是 JD 说的"实际项目落地经验"**。简历上不能把它写成项目经验。

---

## 3. 三框架定位对照（学完必须自己能讲）

| 框架 | 定位 | 强项 | 代价 |
|---|---|---|---|
| LangGraph 1.x | 低层图编排 + 运行时 | 精确控制流、durable state、并行 / 分支、HITL | 学习曲线陡，要自己搭图 |
| LangChain 1.x | 高层 Agent 入口 | `create_agent` 上手快、middleware、provider 无关 | 定制超出默认循环时要下沉到 LangGraph |
| AgentScope 2.x | Agent Harness | 服务化、权限、沙箱、多 Agent Team、WebUI | 2.x 与 1.x 不兼容，生态仍在演进 |

---

## 4. 学完衔接：怎么拿到"实际项目落地经验"

全部验收通过后：

1. 打开 `果小蜜-LangChainv1主线计划.md`，从 M-LC0 开始。
2. S0 → M-LC1（模型层）；S6 → M-LC2（工具层）；S4 → M-LC3（状态层）；S5 的 MessageGraph 结论 → 面试问答。
3. 完成 M-LC4 的 12 题 A/B 报告后，才**第一次具备**写"有实际项目落地经验"的证据：真实语料 + 真实评测 + 可复现数字。
4. toy 目录 `E:\Temporary Files\langchain-learning\` 学完即弃，不把 toy 代码搬进果小蜜。

**简历措辞纪律**：学完本计划、未完成主线时，技能栏写「熟悉 LangGraph（StateGraph / 条件分支 / 并行）· LangChain · AgentScope」；**项目经验栏不写"落地经验"**。主线完成后再按实测更新。

---

## 5. 红线

1. 学习阶段不碰 `data/docs/` 冻结语料和 `eval/cases.jsonl`。
2. 不把 0.x API（`create_react_agent` 等）写进任何练习代码。
3. API 调用先算 token 再跑，超预算减题数并标分母；S1–S3、S5 零成本，优先在这些阶段打磨概念。
4. 没通过验收的阶段，不进下一阶段。
5. `Command(resume=...)` 字段、AgentScope 版本号等，装完以本地版本官方文档为准；不确定写"待核实"，不编。
6. 不把 toy 练习包装成项目经验；不写"精通"。

---

**创建**：2026-11-24
**依据**：LangGraph v1 官方迁移页与 Graph API 文档；LangChain 1.0 发布公告（2025-10）；AgentScope 2.0 FAQ / release notes（2026-09）；`果小蜜-LangChainv1主线计划.md`。
