from langchain.agents import create_agent
from langchain_core.messages import SystemMessage

from langchain_demo.my_llm import deepseek_llm


def add_numbers(a: int, b: int) -> str:
    """计算a+b两个数之和"""
    return f"{a} + {b} 相加等于 {a + b}"


if __name__ == '__main__':
    agent = create_agent(
        model=deepseek_llm,
        tools=[add_numbers],
        system_prompt=SystemMessage(content="你是一个数学助手，只能使用add_numbers工具来计算两个数之和。")
    )
    resp = agent.invoke({
        "messages": [{
            "role": "user",
            "content": "10加上20再加上30是多少？"
        }]

    })

    print(resp)

    # 格式化输出所有消息
    for msg in resp["messages"]:
        msg.pretty_print()
        reasoning = (msg.additional_kwargs or {}).get("reasoning_content")
        if reasoning:
            print("   💭", reasoning)
