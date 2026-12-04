from langchain.agents import create_agent
from langgraph.checkpoint.memory import InMemorySaver

from demo.out_resp import analyze_state
from langchain_demo.my_llm import deepseek_llm

# 创建带有短期记忆的智能体
checkpointer = InMemorySaver()

# 使用相同的thread_id维持对话上下文
config = {
    "configurable":{
        "thread_id":"conversation_1"
    }
}

agent = create_agent(
    model=deepseek_llm,
    checkpointer=checkpointer, # 启用短期记忆
    tools=[]
)

resp = agent.invoke({
    "messages":[{
        "role":"user",
        "content":"你好,我是凯迪拉克."
                  "我的座右铭是:所有的伟大,都源自于一个勇敢的开始"
    }]
},config)


# analyze_state(resp)

# print("###"*20)

resp = agent.invoke({
    "messages":[{
        "role":"user",
        "content":"你好, 我叫什名字?我的座右铭是什么?"
    }]
},config)

analyze_state(resp)

state = agent.get_state(config)
print(state)
print(type(state))

# 可以通过agent.get_state(config)来获取当前存储thread_id的状态，获取Agent状态结果是StateSnapshot对象，该对象默认有messages属性存储多轮对话的消息
