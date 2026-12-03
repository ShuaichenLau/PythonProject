import asyncio
from typing import Any, Dict

from langchain.agents import create_agent
from langchain.agents.middleware import wrap_tool_call
from langchain_core.messages import ToolMessage
from langchain_core.tools import tool
from langgraph.graph.state import CompiledStateGraph

from demo.out_resp import analyze_state
from langchain_demo.my_llm import deepseek_llm


# 智能旅行规划助手Agent，可以查询多个城市的天气、交通和景点信息。
@tool
def get_weather(city: str) -> str:
    """获取指定城市的天气信息.
    Args:
         city (str): 要查询天气的城市名称
    Returns:
         str: 包含当前城市天气信息的字符串
    """
    weather_data = {
        "北京": "晴朗，25摄氏度",
        "上海": "多云，22摄氏度",
        "广州": "阴天，28摄氏度",
        "深圳": "晴朗，26摄氏度",
        "杭州": "晴朗，24摄氏度",
        "武汉": "多云，26摄氏度",
        "西安": "阴天，22摄氏度",
        "南京": "晴朗，28摄氏度",
        "成都": "晴朗，26摄氏度"
    }

    return f"{city}的天气是{weather_data.get(city, '未知')}"


@tool
def get_transport_info(from_city: str, to_city: str) -> str:
    """获取指定城市之间的交通信息.
    Args:
         from_city (str): 出发城市名称
         to_city (str): 目的城市名称
    Returns:
         str: 包含出发城市和目标城市之间交通信息的字符串
    """
    transport_data = {
        "北京-上海": "高铁约4.5小时，航班约2小时",
        "上海-广州": "高铁约7小时，航班约2.5小时",
        "广州-深圳": "高铁约0.5小时，驾车约1.5小时"
    }
    key = f"{from_city}-{to_city}"
    return f"{from_city}到{to_city}的交通方式是{transport_data.get(key, '没有当前班次')}"


@tool
def get_scenic_spots(city: str, interest_type: str = "通用") -> str:
    """获取指定城市和兴趣点的景点信息.
    Args:
         city (str): 城市名称
         interest_type (str, optional): 兴趣点，可选值有"通用"、"历史"、"文化"、"自然"、"美食"、"购物"、"娱乐"、"交通"、"住宿"、"景点"
    Returns:
         str: 包含指定城市和兴趣点的景点信息的字符串
    """
    try:
        scenic_spots_data = {"北京": {"历史": "推荐：故宫、天坛、长城",
                                      "美食": "推荐：全聚德烤鸭、王府井小吃街",
                                      "通用": "推荐：故宫、长城、颐和园、天坛"},
                             "上海": {"现代": "推荐：外滩、东方明珠、陆家嘴",
                                      "文化": "推荐：博物馆、艺术馆、田子坊",
                                      "通用": "推荐：外滩、迪士尼、南京路"}}
        city_scenic_spots = scenic_spots_data.get(city, {})
        recommendation = city_scenic_spots.get(interest_type, city_scenic_spots.get("通用", "暂无推荐,欢迎后续补充"))
        return f"{city}的{interest_type}景点是{recommendation}"
    except Exception as e:
        return f"获取{city}的{interest_type}景点时出错：{e}"


@wrap_tool_call
async def handle_tool_errors(request, handler):
    try:
        return await handler(request)
    except Exception as e:
        return ToolMessage(
            content=f"工具失败：{type(e).__name__}: {e}",
            tool_call_id=request.tool_call["id"],
            name=request.tool_call.get("name"),
            status="error",  # ⭐ 显式标记，draw_flow 就能 100% 判对
        )


# 创建智能体
def create_travel_agent() -> CompiledStateGraph:
    """创建旅行规划智能体"""
    return create_agent(model=deepseek_llm,
                        tools=[get_weather, get_transport_info, get_scenic_spots],
                        middleware=[handle_tool_errors],
                        system_prompt="你是一个旅行规划助手，可以查询多个城市的天气、交通和景点信息。"
                                      "请根据用户输入，返回相应的天气、交通或景点信息。"
                                      "拒绝回答与天气、交通或景点信息无关的问题。"
                        )


# 顺序异步查询函数
async def async_sequential_query() -> Dict[str, Any]:
    agent = create_travel_agent()
    resp = await agent.ainvoke(
        {"messages": [
            {"role": "user", "content": "请帮我查询北京的天气信息,并且推荐一些历史类型的景点"},
            {"role": "user", "content": "我要从北京出发到上海,并且推荐一些文化类型的景点"},
            {"role": "user", "content": "我要从北京出发到上海,并且介绍当地有哪些大学"},
            {"role": "user", "content": "我要从北京出发到深圳,并且介绍当地有哪些大学"},
            {"role": "user", "content": "给我一首歌的时间,台词是什么"},
        ]}
    )
    return resp

if __name__ == '__main__':
    resp = asyncio.run(async_sequential_query())
    print(resp)
    # print(resp["messages"][-1].content)

    analyze_state(resp)

    # draw_flow(resp)  # 简洁版
    # draw_flow(resp, show_reasoning=True)  # 带上模型的思考独白
