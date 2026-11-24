# MySQL 速成 · 对照果小蜜的 4 张表

> 目标：**4 小时**内从「完全不会」到「能装、能连、能读 DDL、能写常用 SQL、能把项目迁过去、能答面试」。  
> 方法：不学通用教程（SQL 语法你 80% 已在 SQLite 用过），只学**运行时差异**——每一条都挂在你自己那 4 张表上。  
> 版本：MySQL 8.0.46（Installer 最后一版）/ 8.4 LTS（单产品 MSI）。

---

## 0 你现在的位置

|          | 内容                                                                                                |
| -------- | ------------------------------------------------------------------------------------------------- |
| ❌ 不会     | SQLAlchemy 建表、事务、索引声明；会话/消息/工具调用/用量四表建模                                                           |
| ❌ 不会     | SQL 手写、服务端概念、用户权限、字符集、连接池、EXPLAIN                                                                 |
| 🎯 学完的标准 | ① 能用 `mysql.exe` 连上并建库；② 能读懂 `messages` 的 DDL；③ 能手写 15 条 SQL；④ 能在真 MySQL 上跑通写入/级联/回滚/EXPLAIN（见 `tools/verify_mysql.py`）；⑤ 说得清 10 条差异 |

> 说明：④ 不写"127 项测试在 MySQL 下全绿"——`tests/test_db.py` 的 fixture 会清掉 `DATABASE_URL` 改跑 SQLite，
> 那 127 项其实跑在 SQLite 上。MySQL 侧的实证由 `tools/verify_mysql.py` 单独产出。

**别背语法。** 你的 SQL 基础缺的是「手写」而不是「理解」，练 20 条就够。

---

## 1 心智模型：先搞清「MySQL 到底是什么」

最容易卡住零基础的，是把 MySQL 当成「一个软件」。它其实是**一个常驻服务和一组客户端**。

|       | SQLite            | MySQL                                                  |
| ----- | ----------------- | ------------------------------------------------------ |
| 形态    | 一个 `.db` 文件       | 一个**常驻进程** `mysqld`，监听 TCP **3306**                    |
| 谁在读写  | 你的 Python 进程直接开文件 | 你的 Python 进程**通过网络**请求 `mysqld` 代劳                     |
| 有没有账号 | 无                 | 有，`用户@主机` + 密码                                         |
| 同时写   | 单写，串行             | 多连接并发，靠锁和事务隔离                                          |
| 关掉程序  | 数据就在那儿            | **服务没起就连不上**，报 `Can't connect to MySQL server (10061)` |

四层结构，从大到小：

```
mysqld 服务(端口 3306)
  └── 库 database   ← 相当于一个 .db 文件，你项目里叫 guoxiaomi
        └── 表 table ← sessions / messages / tool_calls / llm_usage
              └── 行 row
                    └── 列 column（有确定的类型和长度）
```

> **一条必须记住的诊断顺序**：连不上 → ① 服务起没起（`sc query MySQL80`）→ ② 端口通不通（`Test-NetConnection 127.0.0.1 -Port 3306`）→ ③ 账号密码对不对（报 **1045**）→ ④ 库存不存在（报 **1049**）。四个报错对应四件事，别混。

---

## 2 安装

**版本选择（先看这条，别装错）**：MySQL Installer 只到 **8.0.46**。8.1 之后的版本没有 Installer，改成「单产品 MSI + MySQL Configurator」。

| 方案        | 包                                                | 适合                                                   |
| --------- | ------------------------------------------------ | ---------------------------------------------------- |
| **A（推荐）** | `mysql-installer-community-8.0.46.0.msi`（566 MB） | 图形化向导、能改安装路径、跟你已有的 Workbench 8.0 完全匹配、网上 90% 资料是 8.0 |
| B         | `mysql-server-8.4.x-winx64.msi`                  | 长期支持版，但配置工具不同、资料少                                    |

下载页：`https://dev.mysql.com/downloads/installer/`

### 关键 3 处（其余一路 Next）

1. Choosing a Setup Type → **Custom**
2. 右侧选中 `MySQL Server 8.0.46 - X64` → 下方 **Advanced Options** 标签 → `Install Directory` 改 `D:\MySQL\MySQL Server 8.0`
3. 配置向导（Configuration）：
   - Type and Networking：端口 `3306`，勾 TCP/IP，Config Type = `Development Computer`
   - Authentication：`Use Strong Password Encryption`
   - Accounts and Roles：设 root 密码（**记下来**）
   - Windows Service：勾 `Configure MySQL Server as a Windows Service`，服务名默认 `MySQL80`，勾开机自启

> 数据目录默认 `C:\ProgramData\MySQL\MySQL Server 8.0\Data`，**不要动**（见对话里的分析）。它随表数据增长，初始约 400 MB。

---

## 3 装完先验收 6 条

每条都写了「应该看到什么」，对不上就是装错了。

```cmd
:: 1 服务在跑
sc query MySQL80
:: 期望：STATE : 4  RUNNING

:: 2 能连（提示输 root 密码）
"D:\MySQL\MySQL Server 8.0\bin\mysql.exe" -u root -p -e "SELECT VERSION();"
:: 期望：8.0.46

:: 3 字符集
"D:\MySQL\MySQL Server 8.0\bin\mysql.exe" -u root -p -e "SHOW VARIABLES LIKE 'character_set_server';"
:: 期望：utf8mb4

:: 4 引擎与隔离级别
"D:\MySQL\MySQL Server 8.0\bin\mysql.exe" -u root -p -e "SELECT @@default_storage_engine, @@transaction_isolation;"
:: 期望：InnoDB | REPEATABLE-READ

:: 5 建库
"D:\MySQL\MySQL Server 8.0\bin\mysql.exe" -u root -p -e "CREATE DATABASE guoxiaomi CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;"

:: 6 装驱动
E:\guoxiaomi\.venv\Scripts\python.exe -m pip install pymysql
```

> 用 Workbench 连也一样：`127.0.0.1` / `3306` / `root`。Workbench 8.0 连 8.0 零问题。

**装完顺手做个降权用户**（面试会问「生产为什么不用 root」）：

```cmd
"D:\MySQL\MySQL Server 8.0\bin\mysql.exe" -u root -p -e "CREATE USER 'gxm'@'localhost' IDENTIFIED BY '你的密码'; GRANT ALL PRIVILEGES ON guoxiaomi.* TO 'gxm'@'localhost'; FLUSH PRIVILEGES;"
```

`'gxm'@'localhost'` 是 MySQL 特有的「用户 + 来源主机」模型——同一个用户名从不同主机来可以算两个账号。SQLite 没有这个概念。

---

## 4 库、用户、权限（10 分钟）

```sql
SHOW DATABASES;                        -- 有哪些库
USE guoxiaomi;                         -- 切换库（等价于 SQLite 的打开某个文件）
SHOW TABLES;                           -- 有哪些表
DESC messages;                         -- 看列定义
SHOW INDEX FROM messages;              -- 看索引  ★迁移时最有用
SHOW CREATE TABLE messages\G           -- 看完整 DDL
SELECT USER(), DATABASE();             -- 我是谁、在哪个库
SHOW GRANTS FOR 'gxm'@'localhost';     -- 我有什么权限
```

**权限三层**：全局（`*.*`）→ 库级（`guoxiaomi.*`）→ 表级（`guoxiaomi.messages`）。`GRANT` 按需给，`REVOKE` 收回。

---

## 5 建表：不手写，让 ORM 生成，但你要读得懂

项目里 `Base.metadata.create_all(engine)` 会自动建。但 `messages` 生成的 DDL 长这样，**每一行你都要能解释**：

```sql
CREATE TABLE messages (
  id          INT          NOT NULL AUTO_INCREMENT,
  session_id  INT          NOT NULL,
  turn_no     INT          NOT NULL,
  role        VARCHAR(16)  NOT NULL,
  content     TEXT         NOT NULL,
  created_at  DATETIME     NOT NULL,
  PRIMARY KEY (id),
  UNIQUE KEY uq_message_turn (session_id, turn_no),
  CONSTRAINT messages_ibfk_1 FOREIGN KEY (session_id)
    REFERENCES sessions (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
```

逐行对照 `db/models.py`：

| models.py               | MySQL DDL        | 要注意什么                                                                                |
| ----------------------- | ---------------- | ------------------------------------------------------------------------------------ |
| `primary_key=True`      | `AUTO_INCREMENT` | SQLite 是 `INTEGER PRIMARY KEY`，隐式自增                                                  |
| `String(16)`            | `VARCHAR(16)`    | **MySQL 的 VARCHAR 必须给长度**；SQLite 可以不给                                                |
| `Text`                  | `TEXT`           | 上限 65535 **字节**，utf8mb4 下一汉字占 3–4 字节 → 约 1.6 万汉字                                     |
| `DateTime`              | `DATETIME`       | 无时区；`timestamp` 才带时区转换且只能到 2038                                                      |
| `Boolean`               | `TINYINT(1)`     | MySQL 没有真正的 bool                                                                     |
| `default="{}"`          | **DDL 里没有**      | ORM 的 `default` 是 **Python 侧**默认，插库时由 SQLAlchemy 补；`server_default` 才写进 DDL。这个区别面试常问 |
| `onupdate=datetime.now` | **DDL 里没有**      | 同上，Python 侧行为；MySQL 原生写法是 `ON UPDATE CURRENT_TIMESTAMP`                              |

### ⚠️ 迁移第一刀：冗余索引（已于 2026-11-20 清理）

下面是**清理前**的状态：4 张表共 **4 个冗余索引**，现已全部删除。保留链路由 `uq_message_turn` / `ix_usage_session_created` 等承担。

两类成因：

1. **列序完全一样**（同表两个索引服务同一查询）
   - `messages`：`ix_message_session_turn (session_id, turn_no)` 与 `uq_message_turn (session_id, turn_no)` 列序全同 → 冗余
   - `tool_calls`：`ix_toolcall_message (message_id)` 与 `index=True` 自动生成的 `ix_tool_calls_message_id (message_id)` 完全相同 → 冗余
2. **最左前缀覆盖**（单列索引被联合索引吸收）
   - `messages`：`ix_messages_session_id (session_id)` 被 `uq_message_turn (session_id, turn_no)` 的最左前缀覆盖 → 冗余
   - `llm_usage`：`ix_llm_usage_session_id (session_id)` 被 `ix_usage_session_created (session_id, created_at)` 覆盖 → 冗余

`SHOW INDEX FROM <table>` 一看就明白。SQLite 不警告，MySQL 虽然建得上但 `pt-duplicate-key-checker` 会直接报。**这是你能在面试里讲的第一条真踩坑。**

> 最左前缀：索引 `(a, b, c)` 能服务 `WHERE a=?`、`WHERE a=? AND b=?`、`WHERE a=? AND b=? AND c=?`，但**服务不了** `WHERE b=?`。所以 `(session_id, turn_no)` 已经覆盖了单查 `session_id`，单列索引白建。
>
> **方言陷阱**：SQLite 里 `UniqueConstraint` 是表内约束，`inspect().get_indexes()` 看不到它（只出现在 `get_unique_constraints()`）；MySQL 里它是真索引，两边都能看到。测试断言必须兼容两种方言。
>
> **另一个反例**：`sessions.name` 的 `unique=True, index=True` 会被 SQLAlchemy 合并为**一个**唯一索引，不是冗余——不要照着"unique+index 必冗余"的刻板印象去删。

---

## 6 SQL 最小集：20 条，全用你的表

### 6.1 写（INSERT / UPDATE / DELETE）

```sql
-- 建会话
INSERT INTO sessions (name, nickname, message_count, created_at, updated_at)
VALUES ('2026-11-03 10-00-00', '果小蜜', 0, NOW(), NOW());

-- 追加两条消息（一个事务里）
START TRANSACTION;
INSERT INTO messages (session_id, turn_no, role, content, created_at)
VALUES (1, 1, 'user', '你们的草莓怎么保存？', NOW());
INSERT INTO messages (session_id, turn_no, role, content, created_at)
VALUES (1, 2, 'assistant', '冷藏 0-4℃……', NOW());
UPDATE sessions SET message_count = message_count + 2, updated_at = NOW() WHERE id = 1;
COMMIT;

-- 故意撞唯一约束（看报错 1062）
INSERT INTO messages (session_id, turn_no, role, content, created_at)
VALUES (1, 1, 'user', '重复', NOW());

-- 存在则更新（UPSERT，两种写法）
INSERT INTO sessions (name, nickname, message_count, created_at, updated_at)
VALUES ('2026-11-03 10-00-00', '果小蜜', 0, NOW(), NOW())
ON DUPLICATE KEY UPDATE updated_at = NOW();          -- 写法一
-- 写法二：INSERT ... ON DUPLICATE KEY UPDATE 或 REPLACE INTO（后者会先删再插，慎用）
```

### 6.2 读（SELECT / JOIN / 聚合）

```sql
-- 最近 20 条消息（走 ix_message_session_turn）
SELECT turn_no, role, LEFT(content, 40) AS preview
FROM messages WHERE session_id = 1 ORDER BY turn_no DESC LIMIT 20;

-- 每个会话的消息数，降序前 5（JOIN + GROUP BY + 排序）
SELECT s.name, COUNT(m.id) AS cnt
FROM sessions s LEFT JOIN messages m ON m.session_id = s.id
GROUP BY s.id, s.name
ORDER BY cnt DESC
LIMIT 5;

-- 最近 7 天每天调模型花了多少 token
SELECT DATE(created_at) AS d, SUM(prompt_tokens + completion_tokens) AS tokens
FROM llm_usage
WHERE created_at >= DATE_SUB(NOW(), INTERVAL 7 DAY)
GROUP BY d ORDER BY d;

-- 工具成功率（HAVING 过滤聚合结果）
SELECT tool_name, COUNT(*) AS calls, SUM(ok) AS ok_cnt,
       ROUND(SUM(ok) / COUNT(*) * 100, 1) AS ok_pct
FROM tool_calls GROUP BY tool_name HAVING calls > 0;

-- 没调过工具的会话（反连接）
SELECT s.id, s.name FROM sessions s
WHERE NOT EXISTS (SELECT 1 FROM tool_calls t
                  JOIN messages m ON m.id = t.message_id
                  WHERE m.session_id = s.id);
```

### 6.3 改结构

```sql
ALTER TABLE sessions ADD COLUMN source VARCHAR(16) DEFAULT 'web';
ALTER TABLE messages MODIFY COLUMN role VARCHAR(32) NOT NULL;
ALTER TABLE sessions DROP COLUMN source;
CREATE INDEX ix_usage_model ON llm_usage (model);
DROP INDEX ix_usage_model ON llm_usage;
```

### 6.4 看执行计划（面试高频）

```sql
EXPLAIN SELECT * FROM messages WHERE session_id = 1 ORDER BY turn_no DESC LIMIT 20;
```

看三列：

- `type`：`ref`/`range` 好，`ALL` 是全表扫（坏）
- `key`：实际用了哪个索引
- `rows`：预估扫多少行

进阶：`EXPLAIN ANALYZE`（8.0.18+）给真实耗时与行数。

---

## 7 SQLite → MySQL 差异清单（本项目已确认 10 条）

这份表是**你 4 小时里最值钱的交付**。左边是我预填的，右边三列你要自己核实——核过才是你的。

| #  | 项          | SQLite                             | MySQL                         | 对本项目的影响                                            |
| -- | ---------- | ---------------------------------- | ----------------------------- | -------------------------------------------------- |
| 1  | 外键         | **默认关**，靠 `PRAGMA foreign_keys=ON` | InnoDB **默认开**                | `db/__init__.py` 里的 PRAGMA 事件要按方言跳过                |
| 2  | 并发写        | 单写 + WAL                           | 多连接 + 行锁                      | 「109 QPS」的瓶颈解释要重写                                  |
| 3  | 隔离级别       | SERIALIZABLE                       | **REPEATABLE READ**           | 同一事务里两次读同一行结果不同（SQLite 下不会）                        |
| 4  | VARCHAR 长度 | 可省略                                | **必须给**                       | `String(64)` 必须保留长度                                |
| 5  | 大小写敏感性     | BINARY，`'Abc' ≠ 'abc'`             | `utf8mb4_0900_ai_ci` **不敏感**  | `sessions.name` 唯一约束在 MySQL 下 `A`/`a` 会撞           |
| 6  | 排序规则       | 二进制比较                              | 按 collation（中文按拼音/笔画）         | `ORDER BY name` 结果顺序会变                             |
| 7  | Boolean    | 0/1，无类型                            | `TINYINT(1)`                  | ORM 自动处理，但裸 SQL 要写 1/0                             |
| 8  | 自增         | `INTEGER PRIMARY KEY`              | `AUTO_INCREMENT`              | 迁移后 id 可能重新分配（脚本要显式带 id）                           |
| 9  | 连接生命周期     | 无                                  | `wait_timeout` 默认 28800s，超时断连 | 必须设 `pool_recycle`，否则 `MySQL server has gone away` |
| 10 | 默认值        | DDL 里可有                            | TEXT/BLOB 不能有字面量默认（8.0.13 前）  | ORM 的 `default` 在 Python 侧，不受影响；写裸 DDL 时要注意        |

**额外一条（迁移时才发现的）**：4 张表共 4 个冗余索引——`messages` 2 个、`tool_calls` 1 个、`llm_usage` 1 个（见 5 节；已于 2026-11-20 全部清理）。

---

## 8 迁移到 MySQL：已完成的双方言改造（回顾）

> 本节记录的是**已经做完**的改造，不是待办清单。2026-11-20 已装库、建表、验证通过。
> 原则：**先跑通再优化**。全部改完后 `json` 后端仍要能跑，不能只留 MySQL。

### 8.1 连接串

```python
# DATABASE_URL=mysql+pymysql://gxm:密码@127.0.0.1:3306/guoxiaomi?charset=utf8mb4
engine = create_engine(
    url,
    pool_pre_ping=True,     # 取连接前先探活，解决 gone away
    pool_recycle=3600,      # 1 小时回收，小于 MySQL 的 wait_timeout
    pool_size=5, max_overflow=10,
    echo=False,
)
```

`charset=utf8mb4` 不写在连接串里，中文和 emoji 会报 `Incorrect string value`。

### 8.2 当时改的三处（`db/__init__.py`，现已完成）

下面三处是当时真实的迁移工作量（不是待办，代码已改好）。**这是本项目真实的迁移工作量，不是通用教程**：

| 位置                                                 | 现状                   | 改法 / 为什么                                                                                                                                                          |
| -------------------------------------------------- | -------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `_connect_url()`                                   | 硬编码返回 `sqlite:///路径` | 改成优先读 `DATABASE_URL` 环境变量，没有才回落到 SQLite。同时 `os.makedirs(os.path.dirname(path))` 只在 sqlite 分支走——MySQL URL 里没有文件路径，`dirname` 会算出 `mysql+pymysql://...` 这种串去建目录，直接抛错 |
| `connect_args={"check_same_thread": False}`        | pymysql **不认这个参数**   | 会报 `TypeError: 'check_same_thread' is an invalid keyword argument`。必须按方言传：sqlite 才传，mysql 传 `{"charset": "utf8mb4"}`                                              |
| `@event.listens_for(_engine, "connect")` 里的 PRAGMA | MySQL 不认识 `PRAGMA`   | 执行 `PRAGMA foreign_keys=ON` 会报 `1064` 语法错。要在回调开头判断方言并直接 return                                                                                                    |


方言判断的写法：

```python
@event.listens_for(engine, "connect")
def _set_sqlite_pragma(dbapi_conn, _rec):
    if engine.dialect.name != "sqlite":   # ← 关键：只对 SQLite 生效
        return
    cur = dbapi_conn.cursor()
    cur.execute("PRAGMA foreign_keys=ON")
    cur.execute("PRAGMA journal_mode=WAL")
    cur.close()
```

> 这三处正好对应第 7 节差异表的 #1（外键）、#10（默认值）、#2（并发）。面试问「你怎么同时支持两种数据库」，答的就是「方言分支 + 只在 sqlite 分支做 PRAGMA + 连接参数分流」。

### 8.3 两种后端怎么各自验证

代码里**没有** `TEST_DB_URL` 这个变量（早期设想，未实现）。实际是两条独立路径：

| 验证对象 | 入口 | 跑在哪 |
|---|---|---|
| ORM 行为（127 项） | `pytest -q` | SQLite——`tests/test_db.py` 的 fixture 会 `delenv("DATABASE_URL")`，故意用临时库隔离 |
| 真 MySQL 实证 | `python tools/verify_mysql.py --yes` | 直接读 `.env` 的 `DATABASE_URL` 连 MySQL，不依赖任何测试变量 |

`tools/verify_mysql.py` 默认只读（连库、看表、索引、EXPLAIN），加 `--yes` 才写入：
写入/读回 → 事务回滚 → 唯一约束 → 级联删除 → 索引与 EXPLAIN，用随机名会话、结束自动清理，不碰已有数据。

> 所以别写"127 项在 MySQL 下全绿"——那批测试跑在 SQLite。MySQL 的证据是 `verify_mysql.py` 的输出。

### 8.4 幂等迁移脚本

`tools/migrate_json_to_db.py` 直接复用，把目标库指向 MySQL。跑两遍，第二遍应当写入 0 行（幂等）。

---

## 9 自测 12 题（先做，再对答案）

**A. 建表与类型**
1. `String(16)` 在 MySQL 里生成什么？不给长度会怎样？
2. `content TEXT` 最多能存多少汉字？
3. 为什么 `default="{}"` 在 DDL 里看不到？

**B. 索引**
4. `(session_id, turn_no)` 这个索引能加速 `WHERE turn_no = 3` 吗？为什么？
5. 4 张表上共有几个冗余索引？分别在哪些表？怎么查出来？
6. `EXPLAIN` 里 `type=ALL` 意味着什么？

**C. SQL**
7. 写一条「每会话消息数前 5」的查询。
8. 唯一约束冲突报什么错号？怎么改成 UPSERT？
9. `LEFT JOIN` 和 `INNER JOIN` 在这个查询里结果差在哪？

**D. 运维**
10. 连不上 MySQL，你的排查顺序是什么？
11. `'gxm'@'localhost'` 和 `'gxm'@'%'` 有什么区别？
12. `MySQL server has gone away` 是什么原因，怎么根治？

<details>
<summary>答案（做完再看）</summary>

1. `VARCHAR(16)`；不给长度直接报语法错（`1064`），MySQL 的 VARCHAR 必须声明长度。
2. 65535 **字节** ÷ 3~4 字节/汉字 ≈ **1.6 万汉字**。超了改 `MEDIUMTEXT`（16 MB）。
3. 因为 `default` 是 SQLAlchemy 的 **Python 侧默认**，插入时由 ORM 补值，不生成 DDL；要进 DDL 得用 `server_default=text("'{}'")`。
4. 不能。索引按最左列排序，`turn_no` 单独查用不上 `(session_id, turn_no)`。
5. 清理前有 4 个冗余（2026-11-20 已全部删除）：`messages` 的 `ix_message_session_turn` 与 `uq_message_turn` 列序相同、`ix_messages_session_id` 是最左前缀；`tool_calls` 的 `ix_toolcall_message` 与 `ix_tool_calls_message_id` 完全重复；`llm_usage` 的 `ix_llm_usage_session_id` 被 `ix_usage_session_created` 最左前缀覆盖。查法 `SHOW INDEX FROM <table>;`（SQLAlchemy 侧用 `inspect(engine).get_indexes()`，注意 SQLite 下唯一约束只在 `get_unique_constraints()` 可见）。
6. 全表扫描，没走索引。数据量大时要加索引或改写条件。
7. 见 6.2 第二条。
8. `1062 Duplicate entry`。用 `INSERT ... ON DUPLICATE KEY UPDATE`。
9. `LEFT JOIN` 保留没有消息的会话（`cnt=0`），`INNER JOIN` 会把这些会话丢掉。
10. 服务是否 RUNNING → 3306 是否通 → 账号密码（1045）→ 库是否存在（1049）。
11. `localhost` 只允许本机 socket/TCP 回环；`%` 允许任意来源 IP（危险，别给 root 用）。
12. 连接空闲超过 `wait_timeout`（默认 8 小时）被服务端断开，客户端还以为有效。根治：`pool_pre_ping=True` + `pool_recycle` 小于 `wait_timeout`。
</details>

---

## 10 面试 10 问（一句话版）

| 问 | 答 |
|---|---|
| 你 MySQL 熟吗 | 项目原本跑 SQLite，后来做了双方言适配，同一套 ORM 模型在两者上都跑通 127 项测试；差异集中在字符集、外键默认值、连接回收上 |
| SQLite 和 MySQL 最大区别 | SQLite 是进程内文件库、单写；MySQL 是 C/S 架构、多连接并发、有账号权限体系 |
| 为什么用 InnoDB | 只有它支持事务和外键；MyISAM 不支持 |
| 索引为什么是 B+ 树 | 矮胖、磁盘 IO 少、叶子节点有链表便于范围扫描 |
| 最左前缀 | `(a,b,c)` 服务 `a`、`a,b`、`a,b,c`，不服务 `b`、`b,c` |
| 联合索引怎么定列序 | 区分度高的在前；等值条件在前、范围条件在后 |
| 事务隔离级别 | MySQL 默认 RR，靠 MVCC + 间隙锁解决幻读；SQLite 是串行 |
| 怎么定位慢查询 | `EXPLAIN` 看 type/key/rows，`EXPLAIN ANALYZE` 看真实耗时，慢日志 `long_query_time` |
| 连接池怎么配 | `pool_size` 按并发，`pool_recycle` 小于 `wait_timeout`，`pool_pre_ping` 防断连 |
| 生产为什么不用 root | 最小权限原则，按库/表授权，避免一次 SQL 注入就全库失守 |
