from langchain.agents import create_agent
from langchain.agents.middleware import ModelRequest, wrap_model_call
from langchain.chat_models import init_chat_model
from langchain_core.tools import tool
from langgraph.graph.state import CompiledStateGraph

from langchain_demo.env_utils import DEEPSEEK_BASE_URL, DEEPSEEK_API_KEY

# 低级模型
low_llm = init_chat_model(
    model_provider="deepseek",
    model="deepseek-flash",
    api_key=DEEPSEEK_API_KEY,
    base_url=DEEPSEEK_BASE_URL
)

# 高级模型
hight_llm = init_chat_model(
    model_provider="deepseek",
    model="deepseek-v4-pro",
    api_key=DEEPSEEK_API_KEY,
    base_url=DEEPSEEK_BASE_URL
)


@tool
def get_current_location() -> str:
    """获取当前位置。"""
    return "当前位置是北京市海淀区"


@tool
def get_weather(city: str) -> str:
    """获取当前位置的天气情况"""
    return f"查询{city}的天气晴朗, 25摄氏度"


# 定义动态模型选择中间件
@wrap_model_call
def dynamic_model_seelction(request: ModelRequest, handler) -> ModelRequest:
    message_count = len(request.state["messages"])
    print(f"Message count: {message_count}")

    if message_count > 5:
        model = hight_llm
    else:
        model = low_llm
    return handler(request.override(model=model))


agent: CompiledStateGraph = create_agent(
    model=low_llm,
    tools=[get_current_location, get_weather],
    system_prompt="你是一个助手,可以回答用户的各种问题",
    middleware=[dynamic_model_seelction])

# invoke中传入的 {"messages": [{"role": "user", "content": "查询北京的天气"}]}对应的是 invoke方法中的 input参数，
# 这种写法在基于消息（Message）的LangChain Agent中是一种标准且常见的输入格式，其核心输入就是一系列消息（messages），
# 每条消息通常包含 role（如 "user", "assistant", "system", "tool"）和 "content"。
resp = agent.invoke({"messages": [
    {"role": "system","content": "你是一个天气查询助手，只回答天气相关的问题，其他问题请回答：我不清楚这问题答案。"},
    {"role": "user","content": "告诉我我在哪里,天气怎么样? 另外也帮我计算一下 50*50等于多少"}
]})

print(type(resp))

print(resp)

print("==" * 30)

for m in resp["messages"]:
    print(type(m).__name__, "|", m.content)
    reasoning = (m.additional_kwargs or {}).get("reasoning_content")
    if reasoning:
        print("   💭", reasoning)

print("==" * 30)

# 格式化输出所有消息
for msg in resp["messages"]:
    msg.pretty_print()
    reasoning = (msg.additional_kwargs or {}).get("reasoning_content")
    if reasoning:
        print("   💭", reasoning)
print("==" * 30)

print(agent.get_graph().draw_mermaid())
