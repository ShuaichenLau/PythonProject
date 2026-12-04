from langchain.agents import create_agent, AgentState
from langgraph.checkpoint.memory import InMemorySaver

from demo.out_resp import analyze_state
from langchain_demo.my_llm import deepseek_llm


# 扩展agentState类 自定义状态
class CustomAgentState(AgentState):
    user_id: str
    age: int
    hobby: list
    other_info: dict


# 创建agent, 通过state_schema参数指定自定义状态
agent = create_agent(
    model=deepseek_llm,
    checkpointer=InMemorySaver(),
    tools=[],
    state_schema=CustomAgentState,
)

config = {"configurable": {"thread_id": "user_001"}}

# 携带自定义状态state_schema
resp = agent.invoke({
    "messages": [{"role": "user", "content": "Hello,我是张三"}],
    "user_id": "user_001",
    "hobby": ["旅游、看电影、读书"],
    "other_info": {"age": 18, "gender": "男"}
}, config)


print("$$AI回复:",resp["messages"][-1].content)
print("$$当前状态:", agent.get_state(config))

print("////==="*20)
# 后续调用自动携带状态
agent.invoke({
    "messages": [{"role": "user", "content": "Hello, 介绍一下我"}],
}, config)

print("==AI回复:",resp["messages"][-1].content)
print("==当前状态:", agent.get_state(config))
print("////==="*20)
analyze_state(resp)

# create_agent时，通过state_schema参数指定自定义记忆状态的类即可，类中参数一定要包含所有自定义状态，否则该传入的状态参数不会被作为状态管理。
# 自定义记忆状态与默认的“messages”key同级，对应的记忆状态key为继承AgentState类后自定义字段，value为对应invoke传入的值。
# create_agent时，需要指定checkpointer将对话记忆进行保存，只需要在首次invoke调用agent时指定自定义记忆状态，后续所有对话都能获取到对应的自定义记忆内容。