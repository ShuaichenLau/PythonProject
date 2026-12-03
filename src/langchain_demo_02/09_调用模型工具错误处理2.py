import requests
from langchain.agents import create_agent
from langchain.agents.middleware import wrap_tool_call
from langchain_core.messages import ToolMessage
from langchain_core.tools import tool

from langchain_demo.my_llm import deepseek_llm


@tool
def get_stock_price(symbol: str) -> str:
    """获取股票价格
    Args:
        symbol: 股票代码，例如 "AAPL"、"MSFT"、"TCEHY"
     Returns:
         股票当前价格，例如 "TCEHY当前价格是150.75"
    """
    print(f"获取股票价格：{symbol}")

    try:
        response = requests.get(f"https://api.example.com/stock/{symbol}", timeout=1)
        return f"股票{symbol} 当前价格是 {response['price']}"
    except Exception as e:
        print(
            f"获取股票价格出现异常：{str(e)}")  # 类型转换  类型转换 / 构造（conversion / construction），Python 官方文档的说法是 "convert to string"。
        raise Exception(f"获取股票价格出现异常：{str(e)}")


@wrap_tool_call
def handle_tool_errors(request, handler):
    """使用自定义消息处理工具执行错误"""
    try:
        return handler(request)
    except Exception as e:
        print(f"工具执行出现错误Error：{str(e)}")
        return ToolMessage(
            content=f"工具执行出现错误Error：{str(e)},请检查股票代码是否正确或稍后重试",
            tool_call_id=request.tool_call['id']  # 从请求中获取工具调用ID
        )


agent = create_agent(
    model=deepseek_llm,
    middleware=[handle_tool_errors],
    tools=[get_stock_price],
    system_prompt="你是一个金融专家，能够回答与股票价格相关的问题。"
)

resp = agent.invoke(
    {"messages": [{"role": "user", "content": "查询TCEHY股票价格"}]}
)

print("***"*20)
print(resp["messages"][-1].content)
print("***"*20)

for msg in resp["messages"]:
    msg.pretty_print()
    reasoning = (msg.additional_kwargs or {}).get("reasoning_content")
    if reasoning:
        print("   💭", reasoning)
