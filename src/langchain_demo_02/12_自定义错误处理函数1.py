# 案例二：自定义错误处理函数，处理结构化输出错误。
from typing import Literal

from langchain.agents import create_agent
from langchain.agents.structured_output import StructuredOutputValidationError, MultipleStructuredOutputsError, \
    ToolStrategy
from langchain_core.messages import SystemMessage
from pydantic import BaseModel, Field

from langchain_demo.my_llm import deepseek_llm


# 自定义输出错误处理函数
def custom_error_handler(error: Exception) -> str:
    """把校验错误翻译成模型能直接执行的修正指令"""
    name = type(error).__name__
    print(f"[错误观测] {name}: {error}")          # 日志留全量，prompt 只留精华
    if isinstance(error, StructuredOutputValidationError):
        # ⭐ 关键：不只说"错了"，还说"该改成什么"
        return (
            "输出不符合要求，请按以下规则修正后重新输出：\n"
            "- rating：必须是 1~5 的整数。用户若说「10分/满分」，请映射为 5。\n"
            "- sentiment：只能是 正面 / 负面 / 中性 三者之一，不要使用其他词。\n"
            "- product_name：不能为空，请从原文提取。\n"
            "只需返回修正后的结构化结果。"
        )
    if isinstance(error, MultipleStructuredOutputsError):
        return ("检测到多个结构化结果。一次只能返回一个，"
                "请选择与用户问题最相关的一个，不要并列输出。")
    # 未知错误：不要让它反复试
    return ("结构化输出失败，可能是输入信息不足。"
            "请只提取原文中明确出现的信息，缺失字段留空，不要猜测。"
            "若仍失败，请直接告知用户无法解析。")

# 定义产品评价schema
class ProductEvaluation(BaseModel):
    """产品评价分析"""
    product_name :str = Field(default="",description="产品名称")
    rating:int=Field(default=1,description="评分",ge=1,le=5)
    sentiment:Literal["正面","负面","中性"]=Field(default="中性",description="情感倾向")

agent = create_agent(
    model=deepseek_llm,
    tools=[],
    system_prompt=SystemMessage(
        content="你是产品评价分析助手.请分析用户提供的产品评价,并结构化输出产品评价分析结果."
                "如果评价中提到10分或者满分,请将rating设置为10."
                "如果评价情感复杂,请尝试使用'复杂'作为 sentiment 的值"
    ),
    response_format=ToolStrategy(
        ProductEvaluation,
        tool_message_content="产品评价分析完成",
        handle_errors=custom_error_handler
    )
)

resp = agent.invoke({
    "messages":[{
        "role":"user","content":"这个产品太好了,我给10分满分,非常满意"
    }]
})

print(resp)

for msg in resp["messages"]:
    msg.pretty_print()
    reasoning = (msg.additional_kwargs or {}).get("reasoning_content")
    if reasoning:
        print("   💭", reasoning)



# ================================= Tool Message =================================
# Name: ProductEvaluation
# 评价数据格式有误,请检查字段是否符合要求.请重新分析评价内容


# ================================= Tool Message =================================
# Name: ProductEvaluation
# Error: Failed to parse structured output for tool 'ProductEvaluation': Failed to parse data to ProductEvaluation: 1 validation error for ProductEvaluation
# rating
#   Input should be less than or equal to 5 [type=less_than_equal, input_value=10, input_type=int]
#     For further information visit https://errors.pydantic.dev/2.14/v/less_than_equal.
#  Please fix your mistakes.
