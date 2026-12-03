"""oms_order 增删改查"""
import datetime

from mysql.database_db import get_cursor, to_jsonable

# from db import get_cursor, to_jsonable

TABLE = "oms_order"

# ⭐ 字段白名单：既防止 SQL 注入，也防止拼错列名
COLUMNS = {
    "id", "member_id", "coupon_id", "order_sn", "create_time", "member_username",
    "total_amount", "pay_amount", "freight_amount", "promotion_amount",
    "integration_amount", "coupon_amount", "discount_amount",
    "pay_type", "source_type", "status", "order_type",
    "delivery_company", "delivery_sn", "auto_confirm_day",
    "integration", "growth", "promotion_info",
    "bill_type", "bill_header", "bill_content",
    "bill_receiver_phone", "bill_receiver_email",
    "receiver_name", "receiver_phone", "receiver_post_code",
    "receiver_province", "receiver_city", "receiver_region",
    "receiver_detail_address", "note", "confirm_status",
    "delete_status", "use_integration",
    "payment_time", "delivery_time", "receive_time", "comment_time", "modify_time",
}

# 可排序字段（白名单，防止 ORDER BY 注入）
SORTABLE = {"id", "create_time", "total_amount", "pay_amount", "member_id"}


def _check(fields: dict):
    bad = set(fields) - COLUMNS
    if bad:
        raise ValueError(f"非法字段：{sorted(bad)}")


# ============================ 增 ============================
def insert_order(**fields) -> int:
    """插入一条订单，返回自增 id。必填：member_id / receiver_name / receiver_phone"""
    _check(fields)

    # 没传就补默认值，避免 NOT NULL 报错
    fields.setdefault("create_time", datetime.datetime.now())
    fields.setdefault("delete_status", 0)

    for required in ("member_id", "receiver_name", "receiver_phone"):
        if required not in fields:
            raise ValueError(f"缺少必填字段：{required}")

    cols = ", ".join(f"`{c}`" for c in fields)
    marks = ", ".join(["%s"] * len(fields))
    sql = f"INSERT INTO `{TABLE}` ({cols}) VALUES ({marks})"

    with get_cursor(commit=True) as cur:
        cur.execute(sql, list(fields.values()))
        return cur.lastrowid


def batch_insert_orders(rows: list[dict]) -> int:
    """批量插入，返回影响行数"""
    if not rows:
        return 0
    for r in rows:
        _check(r)
    cols = list(rows[0].keys())
    if any(list(r.keys()) != cols for r in rows):
        raise ValueError("批量插入要求所有行的字段顺序完全一致")

    col_sql = ", ".join(f"`{c}`" for c in cols)
    marks = ", ".join(["%s"] * len(cols))
    sql = f"INSERT INTO `{TABLE}` ({col_sql}) VALUES ({marks})"

    with get_cursor(commit=True) as cur:
        return cur.executemany(sql, [[r[c] for c in cols] for r in rows])


# ============================ 查 ============================
def get_order(order_id: int, include_deleted: bool = False) -> dict | None:
    """按 id 查一条"""
    sql = f"SELECT * FROM `{TABLE}` WHERE id = %s"
    if not include_deleted:
        sql += " AND delete_status = 0"
    with get_cursor() as cur:
        cur.execute(sql, (order_id,))
        row = cur.fetchone()
    return to_jsonable(row) if row else None


def find_orders(
    member_id: int | None = None,
    status: int | None = None,
    member_username: str | None = None,
    order_sn: str | None = None,
    min_amount: float | None = None,
    max_amount: float | None = None,
    start_time: datetime.datetime | None = None,
    end_time: datetime.datetime | None = None,
    page: int = 1,
    size: int = 10,
    order_by: str = "id",
    desc: bool = True,
    include_deleted: bool = False,
) -> dict:
    """多条件分页查询，返回 {"total": n, "page": p, "size": s, "items": [...]}"""
    if order_by not in SORTABLE:
        raise ValueError(f"不支持按 {order_by} 排序")
    page = max(1, int(page))
    size = max(1, min(int(size), 200))       # 上限 200，防止一次拉爆

    where, args = [], []
    if not include_deleted:
        where.append("delete_status = 0")
    if member_id is not None:
        where.append("member_id = %s"); args.append(member_id)
    if status is not None:
        where.append("status = %s"); args.append(status)
    if member_username:
        where.append("member_username LIKE %s"); args.append(f"%{member_username}%")
    if order_sn:
        where.append("order_sn = %s"); args.append(order_sn)
    if min_amount is not None:
        where.append("pay_amount >= %s"); args.append(min_amount)
    if max_amount is not None:
        where.append("pay_amount <= %s"); args.append(max_amount)
    if start_time:
        where.append("create_time >= %s"); args.append(start_time)
    if end_time:
        where.append("create_time <= %s"); args.append(end_time)

    where_sql = ("WHERE " + " AND ".join(where)) if where else ""
    direction = "DESC" if desc else "ASC"

    with get_cursor() as cur:
        # 先查总数
        cur.execute(f"SELECT COUNT(*) AS c FROM `{TABLE}` {where_sql}", args)
        total = cur.fetchone()["c"]

        # 再查当页
        sql = (f"SELECT * FROM `{TABLE}` {where_sql} "
               f"ORDER BY `{order_by}` {direction} LIMIT %s OFFSET %s")
        cur.execute(sql, args + [size, (page - 1) * size])
        items = [to_jsonable(r) for r in cur.fetchall()]

    return {"total": total, "page": page, "size": size, "items": items}


def count_by_status() -> list[dict]:
    """按订单状态聚合统计"""
    sql = (f"SELECT status, COUNT(*) AS cnt, SUM(pay_amount) AS amount "
           f"FROM `{TABLE}` WHERE delete_status = 0 GROUP BY status ORDER BY status")
    with get_cursor() as cur:
        cur.execute(sql)
        return [to_jsonable(r) for r in cur.fetchall()]


# ============================ 改 ============================
def update_order(order_id: int, **fields) -> int:
    """按 id 更新，返回受影响行数（0 表示 id 不存在或值没变）"""
    _check(fields)
    fields.pop("id", None)                   # 不允许改主键
    if not fields:
        return 0

    fields["modify_time"] = datetime.datetime.now()
    set_sql = ", ".join(f"`{c}` = %s" for c in fields)
    sql = f"UPDATE `{TABLE}` SET {set_sql} WHERE id = %s"

    with get_cursor(commit=True) as cur:
        return cur.execute(sql, list(fields.values()) + [order_id])


def pay_order(order_id: int) -> int:
    """业务示例：支付成功 → 待付款(0) 改成 待发货(1)"""
    sql = (f"UPDATE `{TABLE}` "
           f"SET status = 1, pay_type = 1, payment_time = %s, modify_time = %s "
           f"WHERE id = %s AND status = 0 AND delete_status = 0")
    now = datetime.datetime.now()
    with get_cursor(commit=True) as cur:
        return cur.execute(sql, (now, now, order_id))


# ============================ 删 ============================
def soft_delete_order(order_id: int) -> int:
    """软删除（推荐）：只打标记，数据可恢复"""
    sql = (f"UPDATE `{TABLE}` SET delete_status = 1, modify_time = %s "
           f"WHERE id = %s AND delete_status = 0")
    with get_cursor(commit=True) as cur:
        return cur.execute(sql, (datetime.datetime.now(), order_id))


def restore_order(order_id: int) -> int:
    """恢复软删除"""
    sql = f"UPDATE `{TABLE}` SET delete_status = 0 WHERE id = %s AND delete_status = 1"
    with get_cursor(commit=True) as cur:
        return cur.execute(sql, (order_id,))


def hard_delete_order(order_id: int) -> int:
    """物理删除（慎用！业务表一般不这么做）"""
    sql = f"DELETE FROM `{TABLE}` WHERE id = %s"
    with get_cursor(commit=True) as cur:
        return cur.execute(sql, (order_id,))