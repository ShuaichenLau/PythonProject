from typing import Union

from langchain.agents import create_agent
from langchain.agents.structured_output import ToolStrategy
from pydantic import BaseModel, Field

from langchain_demo.my_llm import deepseek_llm


# LangChain 中 ToolStrategy的错误处理机制可以提升Agent生成结构化输出时的可靠性,通过智能重试自动处理模型输出中的常见错误，确保最终能得到符合预定格式的有效数据。

# ToolStrategy通过其 handle_errors参数提供了结构化过程错误处理策略，以下是主要的几种方式及其用途：

# 策略	适用场景
# handle_errors=True	默认方式，捕获所有异常，并使用LangChain 内置的、信息明确的错误消息模板提示模型重试。适用于大多数希望自动处理错误的通用场景。
# handle_errors=False	关闭自动重试机制，任何异常都会直接抛出，会中断程序运行。
# handle_errors="自定义字符串"	捕获所有异常，但使用开发者预设的固定字符串作为错误消息。适用于需要统一、友好的用户提示，或进行特定业务引导的场景。
# handle_errors=ExceptionType	仅捕获指定类型（如ValueError）或元组中的异常类型并进行重试，其他异常直接抛出。适用于需要精准控制，只对特定错误进行重试的场景。
# handle_errors=callable	灵活性最高的方式。使用开发者自定义的函数来处理异常，可根据不同的异常类型返回差异化的提示信息。适用于需要复杂、精细化错误处理的场景。

# 案例一：当指定多个输出类型时，handle_errors设置为True/False/固定字符串效果。

class ContactInfo(BaseModel):
    """ 个人联系信息"""
    name: str = Field(description="姓名")
    email: str = Field(description="邮箱")


class EventDetails(BaseModel):
    """活动详情"""
    event_name: str = Field(description="活动名称")
    event_date: str = Field(description="活动日期")


agent = create_agent(
    # model=deepseek_llm_no_think,
    model=deepseek_llm,
    tools=[],
    response_format=ToolStrategy(
        Union[ContactInfo, EventDetails],
        tool_message_content="提取完成!",
        # handle_errors=True,
        handle_errors=(
            "错误：一次只能返回一个结构化结果。"
            "请只调用 ContactInfo 或 EventDetails 中的一个，不要同时调用两个。"
        )
    ))
# ToolStrategy允许指定多个类型“Union[ContactInfo, EventDetails]”这种写法，LLM能够根据输入文本的内容，智能地选择最合适的一个数据模型（Schema）来生成结构化输出，但是最终会只有一种类型输出，适用于根据不同输入内容，生成不同的结构化输出的场景,但是底层工具转换结构化输出只会转换成一种结构化类型输出。
# 当ToolStrategy通过“Union[ContactInfo, EventDetails]”指定多个类型时，在内部调用生成结构化类型工具可能会报错，此时，handle_errors=True（默认值）开始发挥作用,系统会生成一个ToolMessage，明确告诉LLM“Error: Model incorrectly returned multiple structured responses (ContactInfo, EventDetails) when only one is expected.”，大模型收到这个精准的反馈后，会重新进行推理，最终选择并输出一个最符合要求的Schema。如果handle_errors 设置为False，执行代码过程直接报错。


resp = agent.invoke({
    "messages": [{"role": "user",
                  "content": f"请提取以下文本中内容：姓名：张三，电子邮箱：zhangsan@example.com，活动名称：公司年会，活动日期：2024-08-15"}]
})

print(resp)

for message in resp["messages"]:
    message.pretty_print()
