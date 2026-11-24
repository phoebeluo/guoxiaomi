"""在真实 MySQL 上验证会话库的 5 个关键行为（为求职面试准备证据）。

用法：
    python tools/verify_mysql.py          # 只读：连库、看表、看索引、看查询计划
    python tools/verify_mysql.py --yes    # 写入：跑 5 个场景，用随机名会话，结束自动删

设计纪律：
- 默认只读。只有显式给 --yes 才写，防止误跑污染数据。
- 写入用随机名会话（__verify_xxx__），结束在 finally 里删掉自己建的，
  绝不碰库里已有会话（哪怕它们是上次测试留下的）。
- 不打印连接串、不回显密码；errno/异常信息里若含连接串会先脱敏。
- 这是"能力实证"脚本，不是测试套件：test_db.py 的 fixture 故意清掉
  DATABASE_URL 跑 SQLite，本脚本反过来直连 .env 里的 MySQL。

 MySQL 8.0.12（phpStudy）· 2026-11-20
"""

import os
import sys
import uuid

# 脚本在 tools/ 下，Python 默认只把 tools/ 放进 sys.path；
# 手动把项目根目录加进去才能 import db（与其他 tools/*.py 一致）。
PROJECT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT not in sys.path:
    sys.path.insert(0, PROJECT)

from dotenv import load_dotenv

load_dotenv(os.path.join(PROJECT, ".env"))

import db
from db import get_engine, session_scope
from db import store
from db.models import Message, Session
from sqlalchemy import inspect, select, text
from sqlalchemy.exc import IntegrityError

PASS = "[PASS]"
FAIL = "[FAIL]"


def _check(cond, label):
    if not cond:
        raise AssertionError(label)
    print(f"  {PASS} {label}")


def _baseline():
    return dict(store.stats())


def read_only_checks():
    """只读部分：连得上、表齐全、索引对、查询走索引。"""
    engine = get_engine()
    print(f"1. 数据库方言: {engine.dialect.name}")
    _check(engine.dialect.name == "mysql", "确实连的是 MySQL，不是 SQLite")

    tables = sorted(inspect(engine).get_table_names())
    print(f"2. 表清单: {tables}")
    _check(
        tables == ["llm_usage", "messages", "sessions", "tool_calls"],
        "4 张表齐全",
    )

    print(f"3. 当前行数: {_baseline()}")
    print("   注：这些是库里已有的会话，本脚本只读它们，不修改。")

    with engine.connect() as c:
        # SHOW INDEX 返回具名列（Table, Non_unique, Key_name, ...），用列名访问
        keys = {r["Key_name"] for r in c.execute(text("SHOW INDEX FROM messages")).mappings()}
    print(f"4. messages 索引: {sorted(keys)}")
    _check("uq_message_turn" in keys, "uq_message_turn 唯一索引存在")
    _check("ix_message_session_turn" not in keys, "冗余索引 ix_message_session_turn 已清理")
    _check("ix_messages_session_id" not in keys, "冗余索引 ix_messages_session_id 已清理")

    with engine.connect() as c:
        row = c.execute(text("EXPLAIN SELECT * FROM messages WHERE session_id > 0")).mappings().first()
        forced = c.execute(text(
            "EXPLAIN SELECT * FROM messages FORCE INDEX (uq_message_turn) WHERE session_id > 0"
        )).mappings().first()
    print(f"5. EXPLAIN 自然: type={row['type']} possible_keys={row['possible_keys']} key={row['key']}")
    print(f"   EXPLAIN 强制: type={forced['type']} key={forced['key']}")
    _check(
        row["possible_keys"] is not None and "uq_message_turn" in row["possible_keys"],
        "uq_message_turn 在候选索引里（查询可用它）",
    )
    _check(
        forced["key"] == "uq_message_turn",
        "FORCE INDEX 下确实走 uq_message_turn（索引结构有效）",
    )
    # 诚实说明：数据只有 10 行时优化器可能选全表扫（key=None），这是小表的正常选择，
    # 不是索引失效——possible_keys 有它、FORCE INDEX 能走，就证明索引可用。


def write_checks():
    """写入部分：5 个场景。所有写入都在随机名会话上，结束清理。"""
    name = "__verify_mysql_" + uuid.uuid4().hex[:8] + "__"
    print(f"本次临时会话名: {name}（结束会自动删除）")
    base = _baseline()
    print(f"起点行数: {base}")

    created = False
    try:
        # --- 场景 1：写入 → 读回 ---
        store.upsert_session(name, [{"role": "user", "content": "种子"}])
        created = True
        store.append_turn(
            name, "满多少免运费", "满 99 免运费",
            tool_calls=[{"tool_name": "query_order", "arguments": {}, "result": "{}", "ok": True}],
            usage={"model": "qwen", "prompt_tokens": 10, "completion_tokens": 5},
        )
        got = store.get_session_dict(name)
        roles = [m["role"] for m in got["messages"]]
        print(f"6. 写入后读回: 消息角色 {roles}")
        _check(roles == ["user", "user", "assistant"], "写入 3 条消息，读回顺序正确")
        after_write = _baseline()
        _check(
            after_write["messages"] == base["messages"] + 3
            and after_write["tool_calls"] == base["tool_calls"] + 1
            and after_write["llm_usage"] == base["llm_usage"] + 1,
            "工具调用与用量记录也一起落库",
        )

        # --- 场景 2：事务原子性（工具写失败 → 整轮回滚）---
        before_atomic = _baseline()
        raised = False
        try:
            store.append_turn(name, "q", "a", tool_calls=[{"tool_name": None}])
        except IntegrityError:
            raised = True
        _check(raised, "工具字段违反非空约束时抛 IntegrityError")
        _check(_baseline() == before_atomic, "回滚后行数不变，没留『有问没答』的半条")

        # --- 场景 3：同一会话同一轮次不能写两遍 ---
        s = session_scope()
        try:
            obj = s.execute(select(Session).where(Session.name == name)).scalar_one()
            s.add(Message(session_id=obj.id, turn_no=1, role="user", content="dup"))
            dup_raised = False
            try:
                s.commit()
            except IntegrityError:
                dup_raised = True
            s.rollback()
        finally:
            s.close()
        _check(dup_raised, "重复 turn_no 触发唯一约束，重试不会悄悄多一条")

        # --- 场景 4：级联删除（会话删掉，子表跟着没）---
        before_delete = _baseline()
        _check(store.delete_session(name) is True, "删会话返回成功")
        created = False
        after_delete = _baseline()
        print(f"7. 删除后行数: {after_delete}")
        _check(after_delete == base, "消息/工具调用/用量级联删除，行数回到起点")

        # --- 场景 5：不存在的会话删除返回 False ---
        _check(store.delete_session(name) is False, "删不存在的会话返回 False，不报错")
    finally:
        # 兜底：任何场景异常都确保清掉自己建的会话
        if created:
            store.delete_session(name)
            print(f"  [cleanup] 已删除临时会话 {name}")
        end = _baseline()
        print(f"8. 结束行数: {end}")
        if end != base:
            print(f"  {FAIL} 结束行数与起点不一致，请手动检查！")
            sys.exit(1)
        print(f"  {PASS} 库回到起点，未污染任何已有数据")


def main():
    yes = "--yes" in sys.argv[1:]
    print("=" * 60)
    print("MySQL 实证脚本" + ("（只读模式）" if not yes else "（写入模式）"))
    print("=" * 60)
    try:
        read_only_checks()
        if yes:
            print("-" * 60)
            print("写入验证开始")
            write_checks()
        else:
            print("\n只读检查完成。要跑写入验证，加 --yes：")
            print("  python tools/verify_mysql.py --yes")
    except Exception as e:
        # 脱敏：万一异常信息里带了连接串，把密码部分抹掉
        msg = str(e)
        import os
        pwd = os.environ.get("MYSQL_PWD", "")
        if pwd:
            msg = msg.replace(pwd, "***")
        print(f"\n{FAIL} {type(e).__name__}: {msg}")
        sys.exit(1)
    print("\n" + "=" * 60)
    print("全部检查通过。")
    print("=" * 60)


if __name__ == "__main__":
    main()
