import time

from langchain.chat_models import init_chat_model
from langchain_core.language_models import BaseChatModel
from langchain_core.rate_limiters import InMemoryRateLimiter

from langchain_demo.env_utils import DEEPSEEK_API_KEY, DEEPSEEK_BASE_URL

# 限制速率

# 初始化速率限制器
rate_limiter = InMemoryRateLimiter(
    requests_per_second=0.1,  # 每10s 允许1个请求
    check_every_n_seconds=0.1,  # 每100毫秒检查一次，控制更精细
    max_bucket_size=5,  # 允许短时间突发5个请求，应对流量小高峰
)

# 限制器绑定到模型
deepseek_llm : BaseChatModel = init_chat_model(
    model="deepseek-flash",
    model_provider="deepseek",
    rate_limiter=rate_limiter,
    api_key=DEEPSEEK_API_KEY,
    base_url=DEEPSEEK_BASE_URL,
)

t0 = time.time()
for i in range(3):
    response = deepseek_llm.invoke("hello 你好")
    print(response.content)

    num_tokens = (response.usage_metadata or {}).get("total_tokens", "未知")
    reasoning = (response.usage_metadata or {}).get("output_token_details", {}).get("reasoning", 0)

    print(f"[第 {i+1} 次 | t={time.time()-t0:.1f}s] tokens={num_tokens}"
          f"（其中思考 {reasoning}）")

    print("=="*10)
    print(time.time())

