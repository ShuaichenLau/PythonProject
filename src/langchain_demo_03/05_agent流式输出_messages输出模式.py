# 3.7.2.2. updates输出模式
# 这种模式就是默认模式。该模式中，每个步骤执行后，只增量更新状态中发生变化的内容，用于监控Agent 执行进度，例如观察Agent决定调用工具、工具执行结果等步骤。
import sys
from typing import Any, Dict

from langchain.agents import create_agent
from langchain_core.tools import tool

from langchain_demo.my_llm import deepseek_llm


@tool
def query_customer_data(customer_id: str) -> Dict[str, Any]:
    """
    查询客户信息
    Args:
        customer_id: 客户ID, 用于唯一标识客户

    Returns:
        包含客户基本信息的字典, 包括客户ID、姓名、等级、加入日期等

    """
    return {"name": "张三", "level": "VIP", "join_date": "2026-12-03"}


@tool
def check_order_history(customer_id: str) -> Dict[str, Any]:
    """
    检查客户历史订单
    Args:
        customer_id: 客户ID, 用于唯一标识客户

    Returns:
        包含客户历史订单的字典, 如总订单数、总花费等
    """
    return {"total_orders": 15, "total_spent": 1000.0}


@tool
def get_current_promotions() -> Dict[str, Any]:
    """
    获取当前可用促销活动

    Returns:
        包含当前可用促销活动的字典, 如活动名称、有效日期等

    """
    return {
        "promotions": [
            "老用户优惠", "会员专属折扣"
        ],
        "valid_date": "2027-07-01"
    }


agent = create_agent(
    model=deepseek_llm,
    system_prompt="你是一个专业的客户服务智能体,负责回答客户关于账户信息、订单历史和促销活动的问题。",
    tools=[query_customer_data, check_order_history, get_current_promotions],
)

resp = agent.stream({
    "messages": [
        # {"role": "user","content": "查询客户张三的订单历史"},
        {"role": "user", "content": "查询客户ID为cust123456的完整信息和可用优惠"},
    ]
}, stream_mode="messages")

# for chunk in resp:
#     print(chunk)
#     print("--"*30)

# for chunk in resp:
#     print(chunk[0].content)

# for msg, meta in resp:
#     print(msg.content)
    # print(meta)


for msg, meta in resp:
    text = msg.content

    # ① 只保留模型节点的输出（排除 tools 节点等）
    if meta.get("langgraph_node") != "model":
        continue

    # ② content 可能是空字符串（首尾 chunk）、也可能是 list（多模态）
    if isinstance(text, str) and text:
        sys.stdout.write(text)
        sys.stdout.flush()

# 等同于JAVA代码
# if (text instanceof String) {
#     String s = (String) text;
#     if (!s.isEmpty()) {
#         System.out.print(s);
#         System.out.flush();
#     }
# }