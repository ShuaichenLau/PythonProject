from langchain_core.tools import tool

from langchain_demo.my_llm import zenmux_gemini_llm


# 1 创建工具
@tool
def get_weather(local: str) -> str:
    "获取{local}天气信息"
    return f"{local}天气非常晴朗...."

# 2. 工具告诉大模型
model_with_tools = zenmux_gemini_llm.bind_tools([get_weather])
# 3.模型调用句返回工具结果
resp = model_with_tools.invoke("北京天气是什么?")

# 4.模型返回结构
# <class 'langchain_core.messages.ai.AIMessage'>
print(type(resp))
# tool_calls=[{'name': 'get_weather', 'args': {'local': '北京'},
resp.pretty_print()


