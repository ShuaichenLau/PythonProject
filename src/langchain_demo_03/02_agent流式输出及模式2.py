# 3.7. Agent流式输出及模式
# 3.7.1. Agent流式输出
# LangChain 实现了一套强大的流式传输系统，用于实时显示 Agent 运行过程中的更新。流式传输通过渐进式显示输出（即使在完整响应准备好之前）来显著改善用户体验，特别是在处理 LLM 延迟时尤其有效。
# 流式输出好处：#
# 大型语言模型生成完整响应通常需要几秒钟时间，对于长输出可能达到10-20 秒,用户期望即时反馈，流式传输让等待过程更加可控。
# 相比非流式传输需要用户长时间等待完整响应，流式传输可以立即显示文字逐渐出现的效果，大幅降低用户的等待焦虑。
# Agent中可以通过调用“stream”来启用流式输出结果。如下案例是一个查询客户信息的Agent，该Agent可以调用“query_customer_data”（查询客户基本信息）、“check_order_history”（检查历史订单）、“get_current_promotions”（获取当前促销活动）三个工具进行用户信息查询。具体代码如下：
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

print(f"👤 用户：查询客户ID为cust123456的完整信息和可用优惠\n")
print("🤖 助手：", end="", flush=True)

buf = ""
for mode, chunk in agent.stream(
        {"messages": [{"role": "user", "content": "查询客户ID为cust123456的完整信息和可用优惠"}]},
        stream_mode=["updates", "messages"]):
    if mode != "messages":
        continue
    token, meta = chunk
    if (meta or {}).get("langgraph_node") != "model":
        continue

    text = token.content
    if not isinstance(text, str) or not text:
        continue

    buf += text
    # 攒够 24 字，或遇到标点/换行 → 一次性刷出去
    if len(buf) >= 24 or buf[-1] in "。，！？\n":
        sys.stdout.write(buf)
        sys.stdout.flush()
        buf = ""

if buf:
    sys.stdout.write(buf)
    sys.stdout.flush()
