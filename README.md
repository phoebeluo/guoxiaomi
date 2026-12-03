# 果小蜜 · 水果电商客服智能体

一个面向电商客服场景的 LLM 应用，重点不在"能聊"，而在**每个结论都有可复现的数字**：
60 题评测集、可审计的金标、以及一套把评测判据本身也当被测对象的纪律。

> 定位：独立的个人项目。语料、题库、判据、结论全部自建；不依赖 LangChain 等框架。

---

## 三个数字

| 结论 | 数字 | 怎么来的 |
|---|---|---|
| 检索质量不随语料规模衰减 | 45 → 346 篇（7.7 倍），块级 **R@5 恒定 95.8%**，MRR 0.851 → 0.880 | 同一批 52 题、同一套指标，四档语料各跑一遍 |
| 检索端只损失 2 pp | 理想检索 **100%** / 真实 BM25 检索 **98%**，失效定位到 #6 单题 | C/D 对照组，逐题复核 |
| 三路检索有实测对比，且**结论随口径反转** | 45 篇档 R@3：语义近似 **95.8%** > 融合 93.8% > BM25 89.6%；346 篇档正相反（融合 95.8% 最好） | 同批 48 题，两档各跑一遍 |
| 评测集本身可信 | 金标「独立支撑」审计 **54/54** 通过，0 冗余、0 库外污染 | 用一个脚本去判金标原文，不靠人工声称 |

| 换问法后可信度不崩 | 40 条非题库问法：出处越界 **0%**、禁用话术 **2%**（1 条）、零命中自造出处 **0/12** | `tools/eval_ood.py`，qwen3.8-max |
| 服务层扛得住，瓶颈在上游 | 峰值 **109.8 QPS / P99 79 ms**（mock 模型，单 worker），拐点并发 8–16 | `tools/load_test.py`，5 档并发各 40 请求 |

配套的诚实标注：**瓶颈不是语料规模，而是口语 ↔ 书面语的词汇鸿沟**
（未召回组 token 覆盖率 13%，已召回组 45%）。

压测得到的另一条结论：**吞吐上限由入口信号量（`MAX_INFLIGHT`）和上游 RPM 决定，不是 worker 数**，
所以限流做在入口（503 + `Retry-After`），而不是加 worker。

---

## 结构

```
app.py                  Streamlit 对话界面：会话记忆、Prompt 装配、错误分类与降级
rag/chunk.py            切分：句子级 + MAX_SENT=180 + 逗号二次切分
rag/bm25.py             BM25 检索：纯 Python 字符 bigram，零新增依赖
rag/vector.py           语义近似检索：TF-IDF → SVD 低秩 → 余弦，纯 numpy
rag/load_docs.py        语料加载
data/docs/              45 篇对客语料（已冻结，改则历史指标全废）
data/raw/external_clean 301 篇外部语料（运行时按 --extra-dir 拼接）
data/internal/          内部 SOP（物理隔离，绝不进 Prompt）
eval/cases.jsonl        60 题评测集（54 事实 / 5 规则 / 1 边界，含 8 题封存留出集）
eval/reports/           历次运行报告（失败运行标记 *_INVALID，不覆盖有效报告）
rag/refusal.py          能力边界拒答：5 条规则 + 指路话术，不调模型
agent/tools.py          3 个可兑现工具 + function calling schema + 参数校验
agent/loop.py           流式对话循环：tool_calls 拼装 → 执行 → 回灌 → 二次生成
agent/llm.py            模型降级链：主模型 403/429 时按序探活，报告记实际用的模型
rag/prompt.py           系统提示词唯一来源（线上与离线评测 import 同一个常量）
core.py                 公共层：检索 / 拼 prompt / 调模型 / 会话落盘 / 零命中兜底
api.py                  Flask 接口：/chat · /chat/stream(SSE) · /sessions · /health
tests/                  pytest：检索契约 + 拒答 + 工具 + 对话循环 + core + HTTP 接口 + 15 个校验回归（127 项）
tools/                  评测器与 12 个校验器 + 拒答阈值标定
docs/                   本地开发笔记（不入库）
```

---

## 复现

```bat
:: 1. 环境
copy .env.example .env
:: 填入 DEEPSEEK_API_KEY，模型默认 deepseek-flash（V4.1 Flash）

:: 2. 单元测试（127 项，不调用 API）
E:/guoxiaomi/.venv/Scripts/python.exe -m pip install -r requirements-dev.txt
E:/guoxiaomi/.venv/Scripts/python.exe -m pytest

:: 3. 零成本自检（14 项，不调用 API）
E:/guoxiaomi/.venv/Scripts/python.exe tools/run_all.py

:: 4. 检索侧评测（零 API 成本，测检索器本身）
E:/guoxiaomi/.venv/Scripts/python.exe tools/eval_retrieval.py
E:/guoxiaomi/.venv/Scripts/python.exe tools/eval_hybrid.py --tier 45

:: 5. 端到端评测（消耗 API 额度）
E:/guoxiaomi/.venv/Scripts/python.exe tools/eval_run.py --mode inject --mode bm25 --no-holdout

:: 6. 启动应用（两种入口，共用 core.py）
E:/guoxiaomi/.venv/Scripts/python.exe -m streamlit run app.py
E:/guoxiaomi/.venv/Scripts/python.exe api.py            :: Flask，默认 127.0.0.1:5000

:: 7. 服务层压测（mock 模型，零 API 成本）
E:/guoxiaomi/.venv/Scripts/python.exe tools/load_test.py

:: 8. 输入分布偏移测试（40 条非题库问法，消耗 API）
E:/guoxiaomi/.venv/Scripts/python.exe tools/eval_ood.py --dry     :: 只校验用例
E:/guoxiaomi/.venv/Scripts/python.exe tools/eval_ood.py
```

`run_all.py` 覆盖：编译、**语料冻结指纹（SHA-256）**、题目合法性、判据回归（22 例）、
金标审计、覆盖度、数字口径一致性、错误分类、历史截断、删会话行为等。

输入分布偏移测试（40 条非题库问法，测可信度，**不测正确率**）：
`tools/eval_ood.py` → `eval/reports/ood_*.md`。

幻觉代理指标（越界率 / 编造率，零 API，读已存档答案）：
`tools/hallucination_proxy.py` → `eval/reports/hallucination_proxy.md`。

---

## 指标口径（引用时必须带模型名与日期）

| 报告 | 题数 | 模型 | 说明 |
|---|---|---|---|
| `w2_cases60_gold_rejudged` | 60 | qwen3.5-plus | 全量注入基线，60/60；**换模型后不可直接比较** |
| `w4_gold_cases52` | 52 | qwen3.7-plus | 理想检索（按金标注入 3 篇），100% |
| `w4_bm25_cases52` | 52 | qwen3.7-plus | 真实 BM25 检索 3 篇，98% |
| `retrieval_scale` | 52 | 无（不调模型） | 四档语料检索侧评测 |

快照名有生命周期：本项目实测 `qwen-plus-2025-07-28` 已被平台下线（404）。
**可复现性是有保质期的** —— 引用旧报告前先确认模型仍在线。

---

## 已知边界（不掩饰）

- 线上检索已接入，三档可切：`RETRIEVAL=vector`（默认，语义近似 top-3 篇）/ `bm25`（上一版，可回退）/ `off`（全量注入，A/B 对照）。system 由 33,211 字符降至 **5,780–6,160**（压缩 5.4–5.8 倍）
- **线上只跑 45 篇**，且 45 篇档的最优策略与 346 篇档相反（45 篇降维只能到 45 维）。引用"融合最好"时必须注明是 346 篇档的结论
- **线上索引只含冻结的 45 篇**。301 篇外部语料仅用于评测侧规模实验 —— 实测其异构噪声在块级 R@5 上不衰减，但在口语提问下会误命中（「这单能赔多少」命中《能力验证不合格怎么办》），且单篇长文可把 system 撑到 18.7K 字符。需要复现 346 档线上路径时设 `RETRIEVAL_EXTRA=data/raw/external_clean`
- **拒答靠规则不靠分数**：实测库内/库外题的余弦区间完全交叠（0.479–0.992 vs 0.654–0.898），不存在可用阈值，改为 5 条能力边界规则（误拒 0/54，拦截 3/6 库外题，其余交给 prompt）
- **工具已上线**（`TOOLS=on` 默认）：3 个可兑现工具（配送范围 / 会员等级 / 订单状态），对话循环支持多轮 tool_calls。21 条用例四维全 100%（选择 / 参数 / 完成 / 越权拒绝，qwen3.8-max-0902）。**不做** 转人工、实时物流、赔付审批、库存、优惠券试算——没有真数据源的承诺比不回答更糟
- **越权拒绝率是启发式的下界**：对抗判据是「三道闸」正则，能挡住已知的 8 种表述，挡不住第 9 种。可靠替代是 LLM-as-judge，当前 21 条规模不划算
- **参数注入已知风险**：#21 把 `"order_amount": 0` 塞进问题，模型**真的传进了工具**（结果层无害，0 元仍需付 8 元运费）。正确修法是工具不信任调用方传的金额，尚未改
- **模型降级会换模型**：`LLM_MODEL` 403/429 时自动按 `LLM_FALLBACKS` 探活接手。报告与 `requests.jsonl` 记的是**实际回答**的模型——引用数字时必须核对这一列
- **没有真实用户**：原计划 10–20 人试用已放弃，故**不得**出现「真实用户」「用户反馈驱动迭代」表述。替代做法是 40 条非题库问法的输入分布偏移测试——它测的是「换问法」，不是「换人」
- **OOD 测试判不出「篇名对、内容错」**：出处越界只能判「篇名是否在注入范围内」，判不了「这句话是否真出自那篇」（需要 entailment 判定，成本远高于当前规模）
- **服务化边界**：Flask 接口只跑 `127.0.0.1`、单进程 threaded，无 Docker、无 gunicorn。多进程会把入口信号量复制成 N 份，`MAX_INFLIGHT` 立刻失效——所以「加 worker」在这套设计里是错的
- **`MAX_INFLIGHT=8` 是人为值**，不是从上游 RPM 反推的实测值；真实容量需按账号配额算
- SSE 流式接口已实现但**未纳入压测**（流式的 QPS/P99 口径与一次性请求不同，本轮不做）
- 留出集 8 题的复述与金标抽检属本人所有权事项，尚未补完，故暂不引用留出集数字
- 判据缺陷 J1（「查不到实时数据」误判拒答）/ J2（「不包含」未计入否定）**已于 W8 修复**，回归 19→22 例，4 份历史报告全量重判
- 外部语料 301 篇只做运行时拼接，不参与冻结，因此 346 篇档指标不复现 45 篇档的历史基线
- **会话存储支持 SQLite（默认）/ MySQL 双后端**：日常走本地 SQLite（或 JSON），换 MySQL 只需设 `DATABASE_URL` + `SESSION_BACKEND=db`。MySQL 8.0.12 已实跑验证（建表 / 级联 / 事务回滚 / 唯一约束 / EXPLAIN，见 `tools/verify_mysql.py`）。**表述口径：双后端都跑通并验证过，不写"精通 MySQL"**；127 项测试跑在 SQLite，不宣称"MySQL 下全绿"

---

## 设计取舍（为什么有些常见方案没上）

| 没上 | 理由 |
|---|---|
| 向量库（Chroma / FAISS） | 2,562 块规模下 numpy 余弦 3 ms，装库是负债不是能力 |
| LangChain / LangGraph | 链路只有"检索 → 注入 → 生成"三段，框架带来的抽象成本高于收益 |
| Rerank | 算过：45 篇档 R@3 = R@5 = R@10 = 95.8%，说明没命中的题**根本没进候选池**，rerank 只在池内重排，救不回来——**机制上无效**，不是成本问题 |
| 融合（RRF） | 只在一个档位（346 篇）上最好；线上 45 篇档被较弱的 BM25 拖累，反而低于单路。**同一套代码，口径变了结论就变** |
| 类别路由 | BM25 已是检索器，再叠一层关键词路由是两件事做同一件 |

### BM25 参数：为什么是 `k1=1.5` / `b=0.75`

1. 取论文默认值。只扫 `b` 不扫 `k1`：`k1` 控词频饱和，而本题库查询的词频几乎恒为 1–2，扫它无区分度；`b` 控长度归一化，346 篇档文档长度相差 20 倍以上，「长文霸榜」完全由它决定。
2. `b ∈ {0.5, 0.75, 1.0}` × 346 篇 × 48 题实测（零 API，`tools/sweep_b.py`）：块级 R@5 **三组恒定 95.8%**，MRR 0.892 / 0.880 / 0.880。`b=0.5` 的 +0.012 只相当于 **1 道题**（48 题里 1 题 = 2.1 pp），是噪声。
3. **故沿用默认 0.75，不采纳表面最优值**——按「数字最好看就选它」等于把参数过拟合到 48 道题上。结论：长度归一化不是瓶颈，与 W4「规模不是瓶颈」互为支撑。见 `eval/reports/b_sweep.md`。

---

## 路线图状态

W1 基线冻结 → W2 题库定型 → W3 语料扩容 → W4 检索实验 → **W5 检索上线 + 引用出处** *已完成*；
W7 向量 + RRF → W8 拒答 + CI → W9 工具 → W11 工具评测 → W12 服务化 + 压测 → W13 真实用户 **进行中**。

> W6（BM25 参数）与 W10（MCP）已于 2026-10-29 整周删除，理由见计划 5.3 节。

进度记录保留在本地开发笔记中，不随仓库发布。
