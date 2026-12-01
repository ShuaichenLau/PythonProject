# main.py
import datetime
import json

from mysql.database_db import ping
from oms_order_dao import (
    insert_order, get_order, find_orders, update_order,
    pay_order, soft_delete_order, count_by_status, )

# from db import ping

print("① 连通性：", ping())

# ---- 增 ----
new_id = insert_order(
    member_id=1,
    member_username="zhangsan",
    order_sn="SN" + datetime.datetime.now().strftime("%Y%m%d%H%M%S"),
    total_amount=199.00,
    pay_amount=189.00,
    freight_amount=10.00,
    status=0,
    pay_type=0,
    source_type=0,
    order_type=0,
    receiver_name="张三",
    receiver_phone="13800138000",
    receiver_province="广东省",
    receiver_city="深圳市",
    receiver_region="南山区",
    receiver_detail_address="科技园路 1 号",
    note="测试订单",
)
print("② 新增 id =", new_id)

# ---- 查单条 ----
print("③ 详情：", json.dumps(get_order(new_id), ensure_ascii=False, indent=2))

# ---- 改 ----
print("④ 更新行数：", update_order(new_id, note="已改成备注", pay_amount=179.00))

# ---- 业务动作：支付 ----
print("⑤ 支付：", pay_order(new_id))

# ---- 分页查 ----
page = find_orders(member_id=1, page=1, size=5)
print(f"⑥ 共 {page['total']} 条，本页 {len(page['items'])} 条")
for it in page["items"]:
    print(f"   {it['id']} | {it['order_sn']} | ¥{it['pay_amount']} | status={it['status']}")

# ---- 统计 ----
print("⑦ 状态分布：", json.dumps(count_by_status(), ensure_ascii=False))

# ---- 软删除 ----
print("⑧ 软删除：", soft_delete_order(new_id))
print("   查不到了吗：", get_order(new_id))          # None