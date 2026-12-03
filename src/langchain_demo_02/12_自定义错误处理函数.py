# 案例二：自定义错误处理函数，处理结构化输出错误。
from typing import Literal

from langchain.agents import create_agent
from langchain.agents.structured_output import StructuredOutputValidationError, MultipleStructuredOutputsError, \
    ToolStrategy
from langchain_core.messages import SystemMessage
from pydantic import BaseModel, Field

from demo.out_resp import analyze_state
from langchain_demo.my_llm import deepseek_llm


def custom_error_handler(error:Exception)->str:
    """自定义错误处理器"""
    error_str = str(error)

    print(f"捕获到错误类型:{type(error).__name__}")
    print(f"自定义错误处理器：{error_str}")
    if isinstance(error, StructuredOutputValidationError):
        return "评价数据格式有误，请检查字段是否符合要求。请重新分析评价内容。"
    elif isinstance(error, MultipleStructuredOutputsError):
        return "检测到多个响应,请选择最相关的一个进行返回"
    else:
        return "发生未知错误，请检查输入是否符合要求.请重新输入"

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
        # handle_errors=custom_error_handler
    )
)



resp = agent.invoke({
    "messages":[{
        "role":"user","content":"这个产品太好了,我给10分满分,非常满意"
    }]
})

print(resp)
print("~~~~~~"*10)
analyze_state(resp)
print("~~~~~~"*10)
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
