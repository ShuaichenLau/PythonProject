# 静态模型在agent创建时一次性配置,在整个执行过程中保持不变
import requests
from langchain.agents import create_agent
from langchain.chat_models import init_chat_model
from langchain_core.tools import tool
from langgraph.graph.state import CompiledStateGraph

from langchain_demo.env_utils import DEEPSEEK_BASE_URL, DEEPSEEK_API_KEY


# # description / docstring 又是干什么的？
# # 这才叫真正意义上的"引导"，但引导的是「什么时候调用、参数怎么填」，不是"输出什么话"：
@tool
def get_weather(location: str) -> str:
    """获取指定城市的实时天气信息。"""
    try:
        resp = requests.get(
            f"https://wttr.in/{location}",
            params={"format": "j1", "lang": "zh"},
            timeout=10,
            headers={"User-Agent": "curl/8.0"},   # wttr.in 对 UA 敏感，必须带
        )
        resp.raise_for_status()
        data = resp.json()
    except Exception as e:
        return f"查询{location}天气失败：{e}"

    cur = data["current_condition"][0]
    desc = cur["lang_zh"][0]["value"] if cur.get("lang_zh") else cur["weatherDesc"][0]["value"]
    return (
        f"{location}当前天气：{desc}，"
        f"气温 {cur['temp_C']}°C（体感 {cur['FeelsLikeC']}°C），"
        f"湿度 {cur['humidity']}%，"
        f"风速 {cur['windspeedKmph']} km/h，"
        f"能见度 {cur['visibility']} km。"
    )



deepseek_llm = init_chat_model(
    # model="deepseek-chat",
    model="deepseek-flash",
    model_provider="deepseek",
    api_key=DEEPSEEK_API_KEY,
    base_url=DEEPSEEK_BASE_URL
)

# CompiledStateGraph 这个是什么?
# agent: CompiledStateGraph = create_agent(deepseek_llm, tools=[get_weather])
agent: CompiledStateGraph = create_agent(deepseek_llm, [get_weather])
#      ↑ 纯类型注解，运行时不做任何检查

print(type(agent))
# agent.get_graph().print_ascii()   # ← 直接把上面那张图打印出来

print(agent.get_graph().draw_mermaid())   # 生成 mermaid 图, 可以清晰显示状态图


print("----"*20)
resp: dict = agent.invoke({"messages": [{"role": "user", "content": "查询北京的天气"}]})
#                            ↑ 状态字典的 key，固定为 messages

# resp: dict = agent.stream({"messages": [{"role": "user", "content": "查询北京的天气"}]})

# agent.invoke(input)                                    # 同步一次
# agent.stream(input)                                    # 流式（逐节点/逐 token）
# agent.batch([input1, input2])                          # 批量并发
# await agent.ainvoke(input)                             # 异步
# agent.invoke(input, config={"configurable": {"thread_id": "u1"}})  # 带检查点/记忆

print(type(resp))

print(resp)
