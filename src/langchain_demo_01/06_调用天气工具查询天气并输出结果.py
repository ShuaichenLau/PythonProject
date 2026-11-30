
# 大模型根据工具调用结果进行回复,完整的调用流程包括4个步骤
# 1.模型绑定工具,通过model.bind_tools([...])绑定一个或多个工具
# 2.模型生成工具调用请求:用户输入问题,如果调用工具,模型返回工具调用信息(如工具名称和参数)
# 3.开发者手动执行工具:用户从响应中提取工具调用信息并且手动调用对应的工具
# 4.将工具执行结果传递给模型生成最终结果:将之前用户提问内容和手动执行工具结果返回模型,模型最终生成回复
import requests
from langchain_core.messages import HumanMessage
from langchain_core.tools import tool

from langchain_demo.my_llm import deepseek_llm

messages=[]


@tool("get_weather")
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
        f"能见度 {cur['visibility']} km。")


model_with_tools=deepseek_llm.bind_tools([get_weather])

human_message = HumanMessage(content="海南天气如何")
messages.append(human_message)
# 模型生成工具调用拿到的结果
response=model_with_tools.invoke(messages)
print("response:", response)

print("==="*8)

messages.append(response)

for tool_call in response.tool_calls:
    if tool_call['name'] == 'get_weather':
        tool_result=get_weather.invoke(tool_call)
        messages.append(tool_result)

final_response=model_with_tools.invoke(messages)

print("final_response:", final_response)
print("final_response.content:", final_response.content)



print("=== 第二轮请求历史 ===")
for m in messages:
    print(f"{type(m).__name__:12s} | tool_call_id={getattr(m, 'tool_call_id', '-')}"
          f" | content={str(m.content)[:40]!r}")


# C:\Users\Lenovo\miniconda3\envs\langchain_v1.2\python.exe C:\Users\Lenovo\PycharmProjects\PythonProject\src\langchain_demo_01\06_调用天气工具查询天气并输出结果.py
# response: content='我来帮你查一下海南的天气～' additional_kwargs={'refusal': None, 'reasoning_content': 'The user asks about weather in Hainan. I should call get_weather for Hainan. Maybe multiple cities: 海口, 三亚. Let me call both in one block.'} response_metadata={'token_usage': {'completion_tokens': 112, 'prompt_tokens': 293, 'total_tokens': 405, 'completion_tokens_details': {'accepted_prediction_tokens': None, 'audio_tokens': None, 'reasoning_tokens': 37, 'rejected_prediction_tokens': None, 'text_tokens': None}, 'prompt_tokens_details': {'audio_tokens': None, 'cache_write_tokens': None, 'cached_tokens': 128, 'image_tokens': None, 'text_tokens': None}, 'prompt_cache_hit_tokens': 128, 'prompt_cache_miss_tokens': 165}, 'model_provider': 'deepseek', 'model_name': 'deepseek-flash', 'system_fingerprint': 'bc19ba97cbe016479903222bb1578db6', 'id': '15d778ce-8d9f-4b6b-ac85-d0758ce03fb2', 'finish_reason': 'tool_calls', 'logprobs': None} id='lc_run--01a2250b-5d1f-71b7-9df0-d35351d5614d-0' tool_calls=[{'name': 'get_weather', 'args': {'location': '海口'}, 'id': 'call_00_6ZASkzSNJeCDytJ4O5mr9894', 'type': 'tool_call'}, {'name': 'get_weather', 'args': {'location': '三亚'}, 'id': 'call_01_H0vPlCcc9BZ902ihf7eK6492', 'type': 'tool_call'}] invalid_tool_calls=[] usage_metadata={'input_tokens': 293, 'output_tokens': 112, 'total_tokens': 405, 'input_token_details': {'cache_read': 128}, 'output_token_details': {'reasoning': 37}}
# ========================
# final_response: content='海南两座主要城市的实时天气如下：\n\n**海口**\n- 天气：多云（Cloudy）\n- 气温：23°C（体感 22°C）\n- 湿度：70%\n- 风力：21 km/h\n- 能见度：10 km\n\n**三亚**\n- 天气：阴天（Overcast）\n- 气温：23°C（体感 23°C）\n- 湿度：76%\n- 风力：17 km/h\n- 能见度：10 km\n\n整体来看，海南目前比较凉快，气温 23°C 左右，湿度偏高（70%～76%），体感略微闷但不热，天空云量较多，暂时没雨。风力偏轻微到中等，海边活动问题不大，只是不太适合看日出日落或拍照——光线会比较平。\n\n需要我查其他城市（比如儋州、琼海、万宁）或者帮你看看后面几天的趋势吗？' additional_kwargs={'refusal': None, 'reasoning_content': ''} response_metadata={'token_usage': {'completion_tokens': 203, 'prompt_tokens': 497, 'total_tokens': 700, 'completion_tokens_details': {'accepted_prediction_tokens': None, 'audio_tokens': None, 'reasoning_tokens': 0, 'rejected_prediction_tokens': None, 'text_tokens': None}, 'prompt_tokens_details': {'audio_tokens': None, 'cache_write_tokens': None, 'cached_tokens': 256, 'image_tokens': None, 'text_tokens': None}, 'prompt_cache_hit_tokens': 256, 'prompt_cache_miss_tokens': 241}, 'model_provider': 'deepseek', 'model_name': 'deepseek-flash', 'system_fingerprint': 'bc19ba97cbe016479903222bb1578db6', 'id': '35edacb4-8ccc-4c3d-a533-82327a5b5aa7', 'finish_reason': 'stop', 'logprobs': None} id='lc_run--01a2250b-67c9-7398-8251-0e62fbed1561-0' tool_calls=[] invalid_tool_calls=[] usage_metadata={'input_tokens': 497, 'output_tokens': 203, 'total_tokens': 700, 'input_token_details': {'cache_read': 256}, 'output_token_details': {'reasoning': 0}}
# final_response.content: 海南两座主要城市的实时天气如下：
#
# **海口**
# - 天气：多云（Cloudy）
# - 气温：23°C（体感 22°C）
# - 湿度：70%
# - 风力：21 km/h
# - 能见度：10 km
#
# **三亚**
# - 天气：阴天（Overcast）
# - 气温：23°C（体感 23°C）
# - 湿度：76%
# - 风力：17 km/h
# - 能见度：10 km
#
# 整体来看，海南目前比较凉快，气温 23°C 左右，湿度偏高（70%～76%），体感略微闷但不热，天空云量较多，暂时没雨。风力偏轻微到中等，海边活动问题不大，只是不太适合看日出日落或拍照——光线会比较平。
#
# 需要我查其他城市（比如儋州、琼海、万宁）或者帮你看看后面几天的趋势吗？
# === 第二轮请求历史 ===
# HumanMessage | tool_call_id=- | content='海南天气如何'
# AIMessage    | tool_call_id=- | content='我来帮你查一下海南的天气～'
# ToolMessage  | tool_call_id=call_00_6ZASkzSNJeCDytJ4O5mr9894 | content='海口当前天气：Cloudy ，气温 23°C（体感 22°C），湿度 70%，风'
# ToolMessage  | tool_call_id=call_01_H0vPlCcc9BZ902ihf7eK6492 | content='三亚当前天气：Overcast ，气温 23°C（体感 23°C），湿度 76%'
#
# Process finished with exit code 0
