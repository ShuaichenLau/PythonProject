# 调用工具错误处理是指当智能体调用外部工具（如API、数据库查询等）遇到异常时，
# 系统能够优雅地捕获、处理这些错误，并向大模型返回有意义的错误信息，而不是让未处理的异常直接中断整个流程。
from asyncio import log

from langchain.agents import create_agent
from langchain.agents.middleware import wrap_tool_call
from langchain.messages import ToolMessage
from langchain_core.tools import tool

from langchain_demo.my_llm import deepseek_llm


@tool
def get_weather(city: str) -> str:
    """获取当地天气情况。

    Args:
        city: 城市名称，例如 "北京"、"上海"
    """
    # 👇 只要 city 命中这些词就抛异常，用来测试错误处理
    if city.lower() in {"error", "boom", "err", "fail", "500"}:
        raise ValueError(f"天气服务不可用：无法解析城市「{city}」")
    if city.lower() == "timeout":
        raise TimeoutError("上游天气 API 超时（10s）")
    if city.lower() == "keyerror":
        return {}["temp"]                # 模拟数据结构不符
    return f"查询{city}的天气晴朗, 25摄氏度"


RETRYABLE = (TimeoutError, ConnectionError)          # 换个时间可能成
PARAM_ERROR = (ValueError, KeyError, TypeError)      # 改参数能成
OTHER = (Exception,)                                 # 改什么都成不了


@wrap_tool_call
def handle_tool_errors(request, handler):
    """使用自定义消息处理工具执行错误"""
    tool_name = request.tool_call.get("name")
    tool_id = request.tool_call.get("id")

    try:
        return handler(request)

    except PARAM_ERROR as e:
        # 参数类：鼓励重试，但要给方向
        return ToolMessage(
            content=(
                f"[工具错误] {tool_name} 参数无效：{e}\n"
                f"处理方式：修正参数后最多重试 1 次；仍失败则直接告知用户。"
            ),
            tool_call_id=tool_id, name=tool_name, status="error",
        )

    except RETRYABLE as e:
        # 服务类：明确说"不是参数的错"
        return ToolMessage(
            content=(
                f"[工具错误] {tool_name} 依赖的外部服务暂时不可用"
                f"（{type(e).__name__}），与传入参数无关。\n"
                f"处理方式：可以原样重试 1 次；仍失败请停止调用，"
                f"直接告知用户服务暂时不可用。"
            ),
            tool_call_id=tool_id, name=tool_name, status="error",
        )

    except Exception as e:
        # 未知类：让模型停手，别赌
        log.exception("工具 %s 未知异常", tool_name)
        return ToolMessage(
            content=(
                f"[工具错误] {tool_name} 发生未知错误（{type(e).__name__}）。\n"
                f"处理方式：不要再调用该工具。"
                f"请告知用户该功能暂时不可用，禁止推测或编造数据。"
            ),
            tool_call_id=tool_id, name=tool_name, status="error",
        )


agent = create_agent(
    model=deepseek_llm,
    tools=[get_weather],
    middleware=[handle_tool_errors]
)


for q in ["北京天气", "error 的天气", "查一下 timeout"]:
    print("=" * 60)
    print("用户：", q)
    resp = agent.invoke({"messages": [{"role": "user", "content": q}]})
    print("回答：", resp["messages"][-1].content)


# resp = agent.invoke(
#     {"messages":[{"role":"user","content":"帮我未知天气"}]}
# )
#
# print(resp)
#
# for msg in resp["messages"]:
#     msg.pretty_print()
#     reasoning = (msg.additional_kwargs or {}).get("reasoning_content")
#     if reasoning:
#         print("   💭", reasoning)