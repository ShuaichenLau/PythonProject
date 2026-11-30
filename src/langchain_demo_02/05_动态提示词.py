from typing import TypedDict

from langchain.agents import create_agent
from langchain.agents.middleware import dynamic_prompt, ModelRequest
from langchain_core.tools import tool

from langchain_demo.my_llm import deepseek_llm


# 对于需要根据运行时上下文或Agent状态调整提示词的高级场景，可以使用中间件（Middleware）实现动态提示词。
# 例如通过@dynamic_prompt装饰器创建的中间件，根据用户角色生成不同的系统提示


# 构建客户问题处理的Agent，对于普通用户和VIP用户采用不同的提示词。


@tool
def query_order_info(order_id: str) -> str:
    """根据订单ID查询订单的详细信息，包括状态、商品列表和创建时间。"""
    order_database = {
        "ORD123456": {"status": "已发货", "items": ["iPhone18"], "create_time": "2026-11-30"},
        "ORD987654": {"status": "待付款", "items": ["iPhone18 Pro Max"], "create_time": "2026-11-29"}
    }

    order_data = order_database.get(order_id)
    if order_data:
        return f"订单{order_id}的详细信息是：{order_data}"
    else:
        return f"未找到订单{order_id}"


@tool
def search_faq(keyword: str) -> str:
    """根据关键词从知识库中检索相关的政策条款或者解决方案"""
    faq_knowledge_base = {
        "退货": "支持七天无理由退货,但是商品不能影响二次出售,商品须完好且包装齐全",
        "发货": "下单后48小时内发货,偏远地区需要额外5-7天",
        "保修": "电子产品享受1年免费保修服务",
        "包装破损": "未签收情况下，商品包装破损，可联系物流进行索赔"
    }

    # 关键词匹配器
    for topic,answer in faq_knowledge_base.items():
        if keyword in topic:
            return f"{topic}的FAQ是：{answer}"
        else:
            return f"未找到与{keyword}相关的FAQ"

class AgentContext(TypedDict):
    # 用于动态判断问题类型, 例如"normal"(普通用户) 或者 "vip"(VIP用户)
    query_type: str  # 定义一个名为 query_type，类型为字符串的字段
    # user_id: int # 可以继续扩展其他字段，例如用户ID


@dynamic_prompt
def dynamic_support_prompt(request: ModelRequest) -> str:
    """根据[query_type]生成不同的系统提示"""
    print("request===>>>",request)
    query_type = request.runtime.context.get("query_type","normal")
    base_instruction="你是一名专业的电商客服助手。请根据工具查询结果，准确、清晰地回答用户的问题。"

    if query_type == "vip":
        # 针对复杂或需要升级处理的问题
        return f"""{base_instruction}
                当前角色：高级支持专员
                工作要求：
                1.深度分析：仔细分析用户描述，识别潜在的根本问题。
                2.精准分类：将问题明确归类（如“物流问题”、“产品质量”、“售后申请”）。
                3.方案规划：若工具能解决，提供具体步骤；若需人工，明确告知后续流程。
                4.请使用更专业、严谨的语言。
                """
    else:
        # 针对常规客服问题
        return f"""{base_instruction}
                当前角色：一线客服助手
                工作要求：
                1.快速响应：优先使用工具获取订单/政策信息。
                2.直接解答：对于明确问题（如退货、物流），直接给出基于知识的答案。
                3.简洁友好：回复要简单明了，避免复杂术语。
                4.保持友好和高效的沟通风格。
                """

def exec():
    # 在create_agent时通过context_schema参数告知Agent你所定义的上下文结构，最后在调用agent.invoke时，通过context参数传入符合该结构的实际数据：
    agent = create_agent(tools=[query_order_info, search_faq],
                 model=deepseek_llm,
                 middleware=[dynamic_support_prompt],
                 context_schema=AgentContext,
                 )
    user_query="我的订单ORD123456还没有收到, 包装破损了怎么办?"
    print("user_query+++>>>>",user_query)
    # print("场景1:普通客服模式 (query_type=normal)")
    normal_resp = agent.invoke({"messages":[{
        "role":"user","content":user_query
    }]},
        context = {"query_type":"normal"}
    )

    # print("normal_resp",normal_resp)
    # 格式化输出所有消息
    for msg in normal_resp["messages"]:
        msg.pretty_print()
        reasoning = (msg.additional_kwargs or {}).get("reasoning_content")
        if reasoning:
            print("   💭", reasoning)


    final_response_normal = normal_resp["messages"][-1].content
    print(final_response_normal)


    print("\n" + "="*50)

    print("场景二：VIP模式 (query_type: 'vip')")
    result_vip = agent.invoke(
        {"messages": [{"role": "user", "content": user_query}]},
        context={"query_type": "vip"}
    )
    # print("result_vip:", result_vip)
    # 提取Agent的最后一条回复
    final_response_vip = result_vip["messages"][-1].content
    print(final_response_vip)


if __name__ == '__main__':
    exec()










