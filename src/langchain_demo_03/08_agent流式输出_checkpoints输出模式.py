from typing import Any, Dict

from langchain.agents import create_agent
from langchain_core.tools import tool
from langgraph.checkpoint.memory import InMemorySaver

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


# stream_mode checkpoints 该模式中，每当检查点（checkpoint）被创建时会触发输出，输出包含检查点中的状态，用于需要状态持久化、工作流恢复或分布式执行跟踪的高级场景。

checkpoint_saver = InMemorySaver()

agent = create_agent(
    model=deepseek_llm,
    system_prompt="你是一个专业的客户服务智能体,负责回答客户关于账户信息、订单历史和促销活动的问题。",
    tools=[query_customer_data, check_order_history, get_current_promotions],
    checkpointer=checkpoint_saver  # 启用检查点
)

# 创建唯一的会话ID
config = {
    "configurable": {"thread_id": "session_01"}
}

# 调用agent
checkpoint_count = 0

resp = agent.stream({
    "messages": [
        # {"role": "user","content": "查询客户张三的订单历史"},
        {"role": "user", "content": "查询客户ID为cust123456的完整信息和可用优惠"},
    ]
}, stream_mode="checkpoints",
    config=config,
)

for chunk in resp:
    checkpoint_count += 1
    print(f"检查点 checkpoint_count: {checkpoint_count}")
    print(chunk)
    print("--" * 30)
