"""数据库连接与通用工具"""
import datetime
import decimal
from contextlib import contextmanager

import pymysql
from pymysql.cursors import DictCursor

DB_CONFIG = dict(
    host="127.0.0.1",
    port=33306,
    user="root",
    password="root",          # 你给的是 admin；若还改过就同步修改
    database="mall",
    charset="utf8mb4",         # 连接用 utf8mb4（超集），见末尾"坑位"第 1 条
    cursorclass=DictCursor,    # 让查询结果直接是 dict，可读性好
    autocommit=False,
)


@contextmanager
def get_cursor(commit: bool = False):
    """获取游标：异常自动回滚，commit=True 时成功自动提交。"""
    conn = pymysql.connect(**DB_CONFIG)
    cur = conn.cursor()
    try:
        yield cur
        if commit:
            conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
        conn.close()


def ping() -> str:
    """连通性自检，返回版本和大小写设置"""
    with get_cursor() as cur:
        cur.execute("SELECT VERSION() AS v, @@lower_case_table_names AS lc")
        row = cur.fetchone()
    return f"MySQL {row['v']} | lower_case_table_names={row['lc']}"


def to_jsonable(row: dict) -> dict:
    """把 Decimal / datetime 转成可 json.dumps 的类型"""
    out = {}
    for k, v in row.items():
        if isinstance(v, decimal.Decimal):
            out[k] = float(v)
        elif isinstance(v, (datetime.datetime, datetime.date)):
            out[k] = v.strftime("%Y-%m-%d %H:%M:%S")
        else:
            out[k] = v
    return out