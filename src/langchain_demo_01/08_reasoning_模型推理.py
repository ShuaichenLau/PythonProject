from langchain.chat_models import init_chat_model

from langchain_demo.env_utils import DEEPSEEK_API_KEY, DEEPSEEK_BASE_URL

# 大模型的推理能力,指的是处理复杂问题时, 模拟人类思维过程,进行逻辑链式思考和多步骤分析
# 而不仅仅是依赖模式匹配或简单检索来给出答案

# 需要模型支持推理


deepseek_chat_llm = init_chat_model(
    model="deepseek-chat",
    model_provider="deepseek",
    api_key=DEEPSEEK_API_KEY,
    base_url=DEEPSEEK_BASE_URL,
)


deepseek_reasoner_llm = init_chat_model(
    # model="deepseek-reasoner",
    model="deepseek-v4-pro",
    model_provider="deepseek",
    api_key=DEEPSEEK_API_KEY,
    base_url=DEEPSEEK_BASE_URL,
)



print(deepseek_chat_llm.invoke("我有5个苹果,吃掉了3个,还剩下几个?"))

print('=='*10)

print(deepseek_reasoner_llm.invoke("我有5个苹果,吃掉了3个,还剩下几个?"))

print('=='*10)

response = deepseek_reasoner_llm.invoke("我有5个苹果,吃掉了3个,还剩下几个?")
print(response.content_blocks)
# 只取推理块
reasoning_blocks = [b for b in response.content_blocks if b.get("type") == "reasoning"]
reasoning_text = "".join(b.get("reasoning", "") for b in reasoning_blocks)

# 只取文本块
text_blocks = [b for b in response.content_blocks if b.get("type") == "text"]
final_text = "".join(b.get("text", "") for b in text_blocks)

print("推理：", reasoning_text)
print("答案：", final_text)
