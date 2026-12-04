from langchain.agents import create_agent, AgentState
from langchain.agents.middleware import wrap_model_call
from langchain_core.tools import tool
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.prebuilt import ToolRuntime

from demo.out_resp import analyze_state
from langchain_demo.my_llm import deepseek_llm

config = {"configurable": {"thread_id": "session_001"}}


@tool
def get_info(runtime: ToolRuntime) -> str:
    """查询用户会员等级
    Args:
        runtime (ToolRuntime): tool 包含当前状态的运行时环境
    Returns:
        str: 用户会员等级信息
    """

    print("runtime:", runtime)
    user_level = runtime.state["user_level"]
    if user_level == "VIP":
        return "用户会员等级为：VIP,支持免费退换货、专属客服通道等福利"
    else:
        return "用户会员等级为：普通用户,你有积分翻倍活动等福利"


def get_user_id(runtime: ToolRuntime) -> str:
    """查询用户ID唯一标识
    Args:
        runtime (ToolRuntime): tool 包含当前状态的运行时环境
    Returns:
        str: 用户ID唯一标识
    """
    print("runtime:", runtime)
    # 从状态中读取用户唯一标识
    user_id = runtime.state["user_id"]
    return "用户ID为：{}".format(user_id)


# 短期记忆中 自定义状态的模板 继承AgentState   state_schema=CustomerState,
class CustomerState(AgentState):
    user_id: str  # 用户ID唯一标识
    user_level: str  # 会员等级
    other_info: str  # 其他信息


@wrap_model_call
def inject_profile(request, handler):
    """把自定义状态拼进 system prompt"""
    st = request.state or {}
    if not st.get("hobby"):
        return handler(request)

    extra = (
        f"\n\n[当前用户画像]\n"
        f"- user_id: {st.get('user_id')}\n"
        f"- 会员等级: {st.get('user_level')}\n"
        f"- 其他: {st.get('other_info')}\n"
        f"回答时可适当结合这些信息，但不要主动复述全部。"
    )
    new_request = request.override(system_prompt=(request.system_prompt or "") + extra)
    return handler(new_request)


agent = create_agent(model=deepseek_llm,
                     tools=[get_info, get_user_id],
                     state_schema=CustomerState,
                     middleware=[inject_profile],
                     checkpointer=InMemorySaver())

resp = agent.invoke(
    {"messages": [{
        "role": "user", "content": "我的会员等级是什么?"
    }],
        "user_id": "user_123",
        "user_level": "VIP"}, config)

print(resp["messages"][-1].content)

resp = agent.invoke(
    {"messages": [{
        "role": "user", "content": "查看我的用户ID唯一标识"
    }]}, config, )

print(resp["messages"][-1].content)
print("//=" * 20)

analyze_state(resp)

# 1.在工具中通过ToolRuntime获取短期记忆（包括用户自定义记忆状态），
# 2.ToolRuntime是隐藏参数，不会出现在工具的签名中，因此 LLM 不会知道工具如何访问状态，只会看到工具的描述。
# 3.创建Agent时指定checkpointer，只需要首次agent.invoke时传入自定义状态参数，同一thread_id后续多次对话都能携带该状态。
