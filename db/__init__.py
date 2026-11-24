"""数据库连接与建表（2026-11-02 · M14-A）。

## 入口只有三个

| 名字 | 用途 |
|---|---|
| `get_engine()` | 取（并缓存）连接池；测试通过 `GUOXIAOMI_DB` 换库文件 |
| `init_db()` | 建表；可重复调用 |
| `session_scope()` | 事务上下文：正常提交、异常回滚、结束关连接 |

## 为什么每次开连接都设 PRAGMA

SQLite 的 `PRAGMA foreign_keys` 是**连接级**开关，不是库级。
连接池复用的每一条新连接都得重新打开，否则「删会话不连带删消息」的 bug
只会在池子换连接之后才出现——本地测不出来，线上跑几天才暴露。
同理 WAL 也在这里设，保证任何入口拿到的连接行为一致。
"""

import os

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session as OrmSession
from sqlalchemy.orm import sessionmaker

PROJECT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_DB_PATH = os.path.join(PROJECT, "data", "guoxiaomi.db")

_engine = None
_SessionFactory = None


def db_path():
    """库文件路径。测试用 `GUOXIAOMI_DB=:memory:` 或临时文件覆盖。"""
    return os.environ.get("GUOXIAOMI_DB") or DEFAULT_DB_PATH


def _connect_url():
    """连接串。优先 `DATABASE_URL`（可指 MySQL 等任意方言），否则回落 SQLite。

    双方言的关键在这里：SQLite 走「文件路径 → sqlite:///」，
    MySQL 走「DATABASE_URL 整串透传」。`os.makedirs` 只对 SQLite 有意义——
    MySQL 的 URL 里没有文件路径，硬套 dirname 会在 mysql+pymysql:// 这种串上建目录。
    """
    url = os.environ.get("DATABASE_URL")
    if url:
        return url
    path = db_path()
    if path == ":memory:":
        return "sqlite://"
    os.makedirs(os.path.dirname(path), exist_ok=True)
    return f"sqlite:///{path}"


def get_engine():
    global _engine, _SessionFactory
    if _engine is None:
        url = _connect_url()
        # sqlite 与 mysql 需要不同的连接参数，不能写死一套。
        # check_same_thread 是 sqlite3 专属；pymysql 不认识，传了直接 TypeError。
        connect_args = {}
        if url.startswith("sqlite"):
            # Streamlit 与 Flask 可能在不同线程里用同一个引擎，
            # sqlite3 默认禁止跨线程复用连接
            connect_args["check_same_thread"] = False
        else:
            # MySQL：charset 必须显式指定，否则中文/emoji 报 Incorrect string value
            connect_args["charset"] = "utf8mb4"

        kwargs = {"future": True, "connect_args": connect_args}
        # 只有 MySQL 这类「网络连接」才需要防断连：空闲超过服务端 wait_timeout
        # （默认 8 小时）连接会被悄悄断开，再取出来用就报 "server has gone away"。
        # SQLite 是文件库，不存在这个问题，加 pool_recycle 反而多余。
        if not url.startswith("sqlite"):
            kwargs["pool_pre_ping"] = True
            kwargs["pool_recycle"] = 3600

        _engine = create_engine(url, **kwargs)

        @event.listens_for(_engine, "connect")
        def _set_pragma(dbapi_conn, _rec):
            # PRAGMA 是 SQLite 专有语法，MySQL 不认识（报 1064）。
            # 而 MySQL 的 FK 默认就是开的，无需在这里做任何事。
            if _engine.dialect.name != "sqlite":
                return
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA foreign_keys=ON")  # 默认是 OFF，不设等于没建 FK
            cur.execute("PRAGMA journal_mode=WAL")  # 读写不互斥
            cur.close()

        _SessionFactory = sessionmaker(bind=_engine, expire_on_commit=False, future=True)
    return _engine


def init_db():
    """建表。已经存在就跳过，所以可以每次启动都调。"""
    from db.models import Base

    Base.metadata.create_all(get_engine())
    return get_engine()


def session_scope():
    """事务上下文管理器：`with session_scope() as s:`，异常自动回滚。"""
    get_engine()
    return _SessionFactory()
